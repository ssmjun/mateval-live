"""Validate adapter inputs and keep local .pt uploads separate from runnable models."""
from concurrent.futures import Future
from contextlib import closing, contextmanager
import errno
from http.client import HTTPSConnection
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Thread
from time import monotonic
from urllib.parse import unquote, urljoin, urlsplit

from . import registry

_FORMATS = {
    "examples.chgnet_probe": (".safetensors", 8 * 1024 * 1024),
    "examples.composition_weights": (".json", 1024 * 1024),
}
_PT_LIMIT = 512 * 1024 * 1024
_UPLOAD_CHUNK = 256 * 1024
_GITHUB = {"github.com", "raw.githubusercontent.com"}
_HF = "huggingface.co"
_CDN = {
    "transfer.xethub.hf.co", "transfer.xethub-eu.hf.co", "cas-bridge.xethub.hf.co",
    "cas-bridge.xethub-eu.hf.co", "cdn-lfs-us-1.hf.co", "cdn-lfs-eu-1.hf.co",
    "cdn-lfs.huggingface.co", "cdn-lfs.hf.co",
}
_PART = r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,159}"
_PATHS = {
    _HF: rf"/{_PART}/{_PART}/resolve/{_PART}/(?:{_PART}/)*{_PART}",
    "github.com": rf"/{_PART}/{_PART}/releases/download/{_PART}/{_PART}",
    "raw.githubusercontent.com": rf"/{_PART}/{_PART}/{_PART}/(?:{_PART}/)*{_PART}",
}
_HF_CACHE = rf"/api/resolve-cache/models/{_PART}/{_PART}/[a-fA-F0-9]{{40}}/(?:{_PART}/)*{_PART}"
_HF_METADATA_LIMIT = 1024 * 1024
_UMA_NAME = re.compile(r"uma(?:[-_](?:s|m|l|xl|small|medium|large)(?:[-_][\w.+-]+)?)?"
                       r"(?: \(\d+\))?\.(?:pt|pth|ckpt|safetensors|bin)", re.I)
_SECONDS = 30
_SLOTS = BoundedSemaphore(2)
_BAD_URL = "공개 Hugging Face 모델 또는 GitHub의 HTTPS 파일 주소를 확인하세요."
_UMA = "UMA는 이 화면에서 등록할 수 없습니다. UMA 전용 모델 연동이 필요합니다."
_AUTH = "인증 정보가 포함된 주소는 사용할 수 없습니다. 토큰이 필요 없는 공개 파일을 선택하세요."
_HF_PAGE = "Hugging Face 모델 페이지입니다. /resolve/가 포함된 공개 파일 주소를 사용하세요."
_HF_ADDRESS = "Hugging Face 모델 주소를 확인하세요. 공개 모델의 기본 페이지나 /tree/main 주소를 사용하세요."
_HF_RESTRICTED = "공개 접근이 제한된 모델입니다. 로그인이나 이용 승인이 필요 없는 모델을 선택하세요."
_HF_METADATA = "모델 파일 목록을 불러올 수 없습니다. 공개 모델 주소와 네트워크를 확인하세요."
_HF_EMPTY = "지원하는 파일이 없습니다. .safetensors 또는 .json 파일이 있는 모델을 선택하세요."
_GH_PAGE = "GitHub 저장소 페이지입니다. Raw 파일 또는 릴리스 첨부 파일 주소를 사용하세요."
_PREVIEW = "파일 미리보기 주소입니다. Hugging Face는 /resolve/, GitHub는 Raw 파일 주소를 사용하세요."
_HTML = "HTML 페이지입니다. 공개 가중치 파일을 직접 선택하세요."
_FAILED = "체크포인트를 가져올 수 없습니다. 네트워크와 저장 폴더 권한을 확인하세요."
_INVALID = "선택한 모델과 파일 형식이 맞지 않습니다. 가중치 내용과 모델 버전을 확인하세요."
_SIZE = "빈 파일이거나 허용 크기를 초과했습니다."
_EXISTS = "같은 이름의 파일이 있습니다. 기존 파일을 보존했습니다."


class _Issue(Exception):
    """Only fixed, displayable messages may cross the HTTP boundary."""


def _plain(text):
    if not isinstance(text, str) or not re.fullmatch(r"[!-~]{1,8192}", text) or any(
        char in text for char in ("\\", "#")
    ):
        raise _Issue(_BAD_URL)


def _origin(url, *, redirect=False):
    _plain(url)
    try:
        parsed = urlsplit(url)
    except ValueError:
        raise _Issue(_BAD_URL) from None
    host, path = parsed.hostname, parsed.path
    # Only examine credentials on the pasted URL. Verified redirects can carry
    # signed CDN query strings, which must never be echoed to the browser.
    if not redirect:
        sensitive = re.search(
            r"(?:^|[&;])(?:[\w-]*token|auth|authorization|password|api[_-]?key|sig|[\w-]*signature)=",
            unquote(parsed.query), re.I
        )
        if parsed.username is not None or sensitive:
            raise _Issue(_AUTH)
    if parsed.scheme != "https" or not host or parsed.netloc.lower() != host:
        raise _Issue(_BAD_URL)
    if host == _HF and re.match(r"^/facebook/uma(?:[-_/]|$)", path, re.I):
        raise _Issue(_UMA)
    return parsed


def _parse(url, family=None):
    parsed = _origin(url, redirect=family is not None)
    host, path = parsed.hostname, parsed.path
    if family is None:
        valid = host in _PATHS and re.fullmatch(_PATHS[host], path)
        if not valid and host in {_HF, "github.com"}:
            if re.match(rf"^/{_PART}/{_PART}/blob(?:/|$)", path):
                raise _Issue(_PREVIEW)
            if re.fullmatch(rf"/{_PART}/{_PART}(?:/|/(?:tree|releases)(?:/.*)?)?", path):
                raise _Issue(_HF_PAGE if host == _HF else _GH_PAGE)
        if parsed.query not in {"", "download=true", "download=1"}:
            raise _Issue(_BAD_URL)
    elif family == _HF:
        valid = (host in _CDN and path.startswith("/")) or (
            host == _HF and (re.fullmatch(_PATHS[_HF], path) or re.fullmatch(_HF_CACHE, path))
        )
    else:
        valid = (host == "release-assets.githubusercontent.com" and
                 path.startswith("/github-production-release-asset/")) or (
            host in _GITHUB and re.fullmatch(_PATHS[host], path)
        )
    if not valid or path.startswith("//"):
        raise _Issue(_BAD_URL)
    return parsed


def _remaining(deadline):
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


def _open(host, deadline):
    """Resolve once, refuse non-public addresses, pin the socket and retain TLS SNI."""
    answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    for _, _, _, _, address in answers:
        ip = ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or
                getattr(ip, "ipv4_mapped", None) or getattr(ip, "is_site_local", False)):
            raise _Issue(_BAD_URL)
    family, kind, proto, _, address = min(answers, key=lambda a: a[0] != socket.AF_INET)
    context = ssl.create_default_context()
    conn = HTTPSConnection(host, timeout=_remaining(deadline), context=context)
    with socket.socket(family, kind, proto) as raw:
        raw.settimeout(_remaining(deadline))
        raw.connect(address)
        raw.settimeout(_remaining(deadline))
        conn.sock = context.wrap_socket(raw, server_hostname=host)
    return conn


def _read_body(response, limit, deadline):
    length = response.getheader("Content-Length")
    if length is not None and not 0 < int(length) <= limit:
        raise _Issue(_SIZE)
    data = bytearray()
    while True:
        _remaining(deadline)
        block = response.read1(min(65536, limit + 1 - len(data)))
        if not block:
            break
        data.extend(block)
        if len(data) > limit:
            raise _Issue(_SIZE)
    if not data or (length is not None and len(data) != int(length)):
        raise _Issue("다운로드가 비어 있거나 완료되지 않았습니다.")
    return data


def _download(url, limit, deadline):
    parsed = _parse(url)
    family = parsed.hostname
    for hop in range(5):
        with closing(_open(parsed.hostname, deadline)) as conn:
            # No cookies, credentials, client proxies or implicit redirects.
            target = parsed.path + ("?" + parsed.query if parsed.query else "")
            conn.request("GET", target, headers={"Accept-Encoding": "identity"})
            with conn.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308) and hop < 4:
                    location = response.getheader("Location")
                    _plain(location)
                    url = urljoin(url, location)
                    parsed = _parse(url, family)
                    continue
                if response.status in (401, 403):
                    raise _Issue(f"파일 접근이 거부됐습니다 ({response.status}). 로그인 없이 받을 수 있는 공개 파일을 선택하세요.")
                if response.status == 404:
                    raise _Issue("파일을 찾을 수 없습니다 (404). 저장소와 파일 경로를 확인하세요.")
                if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
                    raise _Issue("공개 원본 파일을 가져올 수 없습니다. 접근 권한과 파일 주소를 확인하세요.")
                content_type = response.getheader("Content-Type", "").partition(";")[0].strip().lower()
                if content_type in ("text/html", "application/xhtml+xml"):
                    raise _Issue(_HTML)
                return _read_body(response, limit, deadline)
    raise _Issue(_BAD_URL)


def _bounded(source):
    """Bound slow DNS, TLS and header reads. The worker cannot publish a late result."""
    if not _SLOTS.acquire(blocking=False):
        raise _Issue("다른 다운로드가 진행 중입니다. 잠시 후 다시 시도하세요.")
    deadline = monotonic() + _SECONDS
    future = Future()

    def worker():
        try:
            future.set_result(source(deadline))
        except Exception as error:
            future.set_exception(error)
        finally:
            _SLOTS.release()

    try:
        Thread(target=worker, daemon=True).start()
    except Exception:
        _SLOTS.release()
        raise
    return future.result(timeout=_remaining(deadline))


def _checked(source, suffix):
    def validate(deadline):
        data = source(deadline)
        if re.match(rb"\s*(?:<!doctype\s+html\b|<html\b)", data[:512], re.I):
            raise _Issue(_HTML)
        with TemporaryDirectory(prefix="matfm-import-") as temp:
            file = Path(temp) / ("weights" + suffix)
            file.write_bytes(data)
            try:
                if suffix == ".safetensors":
                    from examples.chgnet_weights import make_calculator
                    make_calculator(checkpoint=file, device="cpu")
                else:
                    from examples.composition_weights import _read
                    _read(file)
            except ImportError:
                raise _Issue("서버에 모델 검증용 패키지를 설치하세요.") from None
            except Exception:
                raise _Issue(_INVALID) from None
        return data

    return _bounded(validate)


def _model_files(repo, deadline):
    # This endpoint is never supplied by the caller. Neither redirects nor URLs
    # contained in the API response are trusted as download destinations.
    with closing(_open(_HF, deadline)) as conn:
        conn.request("GET", "/api/models/" + repo,
                     headers={"Accept": "application/json", "Accept-Encoding": "identity"})
        with conn.getresponse() as response:
            if response.status in (401, 403):
                raise _Issue(_HF_RESTRICTED)
            if response.status == 404:
                raise _Issue("모델을 찾을 수 없습니다 (404). 모델 주소를 확인하세요.")
            if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
                raise _Issue(_HF_METADATA)
            try:
                body = _read_body(response, _HF_METADATA_LIMIT, deadline)
            except _Issue:
                raise _Issue(_HF_METADATA) from None
    info = json.loads(body)
    if not isinstance(info, dict) or info.get("id", repo) != repo:
        raise _Issue(_HF_METADATA)
    if info.get("private") is not False or info.get("gated") is not False:
        raise _Issue(_HF_RESTRICTED)
    siblings = info.get("siblings")
    if not isinstance(siblings, list):
        raise _Issue(_HF_METADATA)
    base = f"https://{_HF}/{repo}/resolve/main/"
    names = set()
    for item in siblings:
        name = item.get("rfilename") if isinstance(item, dict) else None
        if (not isinstance(name, str) or not name.endswith((".json", ".safetensors"))
                or len(base) + len(name) > 2048 or ".." in name
                or not re.fullmatch(rf"(?:{_PART}/)*{_PART}", name)
                or _UMA_NAME.fullmatch(name.rsplit("/", 1)[-1])):
            continue
        names.add(name)
    if not names:
        raise _Issue(_HF_EMPTY)

    def priority(name):
        likely = re.search(r"chgnet|checkpoint|weight|embedding|element|vector", name, re.I)
        return (not likely, not name.endswith(".safetensors"), name.count("/"), name)

    return [{"name": name, "url": base + name} for name in sorted(names, key=priority)[:30]]


def huggingface_files(url: str) -> list[dict]:
    """List public model files only. Import still requires a separate user selection."""
    try:
        parsed = _origin(url)
        match = re.fullmatch(rf"/({_PART}/{_PART})(?:/tree/main)?/?", parsed.path)
        if parsed.hostname != _HF or not match or "?" in url or ".." in parsed.path:
            raise _Issue(_HF_ADDRESS)
        return _bounded(lambda deadline: _model_files(match[1], deadline))
    except _Issue as error:
        raise ValueError(_HF_ADDRESS if str(error) == _BAD_URL else str(error)) from None
    except TimeoutError:
        raise ValueError("모델 파일 목록을 불러오는 시간이 초과됐습니다. 잠시 후 다시 시도하세요.") from None
    except Exception:
        raise ValueError(_HF_METADATA) from None


def _open_folder(folder):
    """Pin each path component separately so concurrent renames cannot introduce links."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    current = os.open(folder.anchor, flags)
    try:
        for part in folder.parts[1:]:
            try:
                child = os.open(part, flags, dir_fd=current)
            except FileNotFoundError:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=current)
                except FileExistsError:
                    pass
                child = os.open(part, flags, dir_fd=current)
            os.close(current)
            current = child
        return current
    except Exception:
        os.close(current)
        raise


def _copy_body(stream, size, output):
    """Consume exactly one Content-Length, even when individual reads are short."""
    while size:
        count = min(size, _UPLOAD_CHUNK)
        block = stream.read(count)
        if not block or len(block) > count:
            raise _Issue("전송이 완료되지 않았습니다. 파일을 다시 선택하세요.")
        output.write(block)
        size -= len(block)


def _publish(folder, name, data, *, size=None):
    """Publish validated bytes or a size-limited stream atomically, without overwrites."""
    if folder.resolve() != folder:
        raise _Issue("체크포인트 경로에 링크가 포함되어 있습니다.")
    if os.path.lexists(folder / name):
        raise FileExistsError
    staging = ".matfm-" + secrets.token_hex(16) + ".part"
    fd = None
    if os.name == "posix":
        fd = _open_folder(folder)
        source, dest = staging, name
    else:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        if folder.resolve(strict=True) != folder:
            raise _Issue("체크포인트 경로에 링크가 포함되어 있습니다.")
        source, dest = folder / staging, folder / name
    try:
        raw = os.open(source, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                      mode=0o600, dir_fd=fd)
        try:
            with os.fdopen(raw, "wb") as output:
                if size is None:
                    output.write(data)
                else:
                    _copy_body(data, size, output)
                staged = os.fstat(output.fileno())
            # A long-running upload must still refer to the original file and directory.
            current = os.stat(source, dir_fd=fd, follow_symlinks=False)
            if (staged.st_nlink != 1 or not os.path.samestat(staged, current)
                    or folder.resolve(strict=True) != folder
                    or fd is not None and not os.path.samestat(os.fstat(fd), folder.stat())):
                raise _Issue(_FAILED)
            os.link(source, dest, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(source, dir_fd=fd)
    finally:
        if fd is not None:
            os.close(fd)


def import_checkpoint(root: Path, model: dict, url: str) -> dict:
    """Download, validate and return exactly one registry row. No URL is persisted."""
    return _register(root, model, url=url)


def _check_upload_name(name):
    if (not isinstance(name, str) or not re.fullmatch(r"\w[\w ().+-]{0,159}", name)
            or ".." in name or len(name.encode("utf8")) > 255
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", name.split(".")[0].strip(), re.I)):
        raise ValueError("경로 없이 파일 이름만 사용하세요. 문자, 숫자, 공백, 괄호, +, -, _, .을 허용합니다.")


def store_pt_upload(root: Path, name: str, stream, size: int) -> dict:
    """Store local bytes only. Never inspect, deserialize or register the file."""
    _check_upload_name(name)
    if re.match(r"uma[-_. ]", name, re.I):
        raise ValueError(_UMA)
    if Path(name).suffix != ".pt":
        raise ValueError("파일 보관은 .pt 파일만 지원합니다.")
    if type(size) is not int or not 0 < size <= _PT_LIMIT:
        raise ValueError("비어 있지 않은 512 MiB 이하의 .pt 파일을 선택하세요.")
    with _registration_errors(storage=True):
        folder = registry._absolute(root) / "uploads"
        _publish(folder, name, stream, size=size)
    return dict(stored_only=True, name=name, size=size)


def upload_checkpoint(root: Path, model: dict, name: str, stream, size: int) -> dict:
    """Validate a bounded raw request body without interpreting it as Python."""
    _check_upload_name(name)
    return _register(root, model, name=name, stream=stream, size=size)


def _register(root, model, *, url=None, name=None, stream=None, size=None):
    with _registration_errors():
        if model.get("module") not in _FORMATS or not model.get("checkpoint_dir"):
            raise _Issue("이 모델은 가중치를 직접 등록할 수 없습니다.")
        suffix, limit = _FORMATS[model["module"]]
        registry.checkpoint_options({"checkpoint_dir": model["checkpoint_dir"]})
        if stream is None:
            name = _parse(url).path.rsplit("/", 1)[-1]
        if _UMA_NAME.fullmatch(name):
            raise _Issue(_UMA)
        if Path(name).suffix.lower() in (".html", ".htm"):
            raise _Issue(_HTML)
        if Path(name).suffix != suffix:
            raise _Issue(f"지원하지 않는 확장자입니다. 선택한 모델은 {suffix} 파일만 받습니다.")
        if stream is not None and (type(size) is not int or not 0 < size <= limit):
            raise _Issue(_SIZE)
        if suffix not in model["extensions"]:
            raise _Issue(_INVALID)
        folder = registry._directory(root, model)
        if folder.resolve() != folder:
            raise _Issue("체크포인트 경로에 링크가 포함되어 있습니다.")
        if os.path.lexists(folder / name):
            raise _Issue(_EXISTS)
        def source(deadline):
            if stream is None:
                return _download(url, limit, deadline)
            raw = stream.read(size)
            if len(raw) != size:
                raise _Issue("전송이 완료되지 않았습니다. 파일을 다시 선택하세요.")
            return raw

        data = _checked(source, suffix)
        _publish(folder, name, data)
        return next(item for item in registry.scan(root, model) if item["name"] == name)


@contextmanager
def _registration_errors(*, storage=False):
    """Only expose actionable messages, never server paths or raw exception text."""
    try:
        yield
    except _Issue as error:
        raise ValueError(str(error)) from None
    except FileExistsError:
        raise ValueError(_EXISTS) from None
    except TimeoutError:
        if storage:
            raise ValueError("파일 전송 시간이 초과됐습니다. 다시 시도하세요.") from None
        raise ValueError("등록 시간이 30초를 초과했습니다. 잠시 후 다시 시도하세요.") from None
    except OSError as error:
        if error.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)):
            raise ValueError("저장 공간이 부족합니다. 서버의 남은 용량과 계정 할당량을 확인하세요.") from None
        if error.errno in (errno.EROFS, errno.EACCES, errno.EPERM):
            raise ValueError("저장 폴더에 쓸 수 없습니다. 서버의 폴더 권한을 확인하세요.") from None
        raise ValueError(_FAILED) from None
    except Exception:
        raise ValueError(_FAILED) from None
