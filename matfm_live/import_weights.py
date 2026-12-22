"""Validate uploads and public downloads for two specific data-only adapters."""
from concurrent.futures import Future
from contextlib import closing
from http.client import HTTPSConnection
from ipaddress import ip_address
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Thread
from time import monotonic
from urllib.parse import urljoin, urlsplit

from . import registry

_FORMATS = {
    "examples.chgnet_probe": (".safetensors", 8 * 1024 * 1024),
    "examples.composition_weights": (".json", 1024 * 1024),
}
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
_SECONDS = 30
_SLOTS = BoundedSemaphore(2)
_BAD_URL = "공개 Hugging Face 모델 또는 GitHub의 HTTPS 파일 주소를 확인하세요."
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


def _parse(url, family=None):
    _plain(url)
    parsed = urlsplit(url)
    host, path = parsed.hostname, parsed.path
    if parsed.scheme != "https" or not host or parsed.netloc.lower() != host:
        raise _Issue(_BAD_URL)
    if family is None:
        if parsed.query not in {"", "download=true", "download=1"}:
            raise _Issue(_BAD_URL)
        valid = host in _PATHS and re.fullmatch(_PATHS[host], path)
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
                if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
                    raise _Issue("공개 원본 파일을 가져올 수 없습니다. 접근 권한과 파일 주소를 확인하세요.")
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
    raise _Issue(_BAD_URL)


def _checked(source, suffix):
    """Bound slow DNS, TLS and header reads. The worker cannot publish a late result."""
    if not _SLOTS.acquire(blocking=False):
        raise _Issue("다른 다운로드가 진행 중입니다. 잠시 후 다시 시도하세요.")
    deadline = monotonic() + _SECONDS
    future = Future()

    def worker():
        try:
            data = source(deadline)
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
            future.set_result(data)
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


def _publish(folder, name, data):
    """Create the destination atomically without clobbering an existing filename."""
    if folder.resolve() != folder:
        raise _Issue("체크포인트 경로에 링크가 포함되어 있습니다.")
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
                output.write(data)
            os.link(source, dest, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(source, dir_fd=fd)
    finally:
        if fd is not None:
            os.close(fd)


def import_checkpoint(root: Path, model: dict, url: str) -> dict:
    """Download, validate and return exactly one registry row. No URL is persisted."""
    return _register(root, model, url=url)


def upload_checkpoint(root: Path, model: dict, name: str, stream, size: int) -> dict:
    """Validate a bounded raw request body without interpreting it as Python."""
    if (not isinstance(name, str) or not re.fullmatch(r"\w[\w ().+-]{0,159}", name)
            or ".." in name or len(name.encode("utf8")) > 255
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", name.split(".")[0].strip(), re.I)):
        raise ValueError("경로 없이 파일 이름만 사용하세요. 문자, 숫자, 공백, 괄호, +, -, _, .을 허용합니다.")
    return _register(root, model, name=name, stream=stream, size=size)


def _register(root, model, *, url=None, name=None, stream=None, size=None):
    try:
        if model.get("module") not in _FORMATS or not model.get("checkpoint_dir"):
            raise _Issue("이 모델은 가중치를 직접 등록할 수 없습니다.")
        suffix, limit = _FORMATS[model["module"]]
        registry.checkpoint_options({"checkpoint_dir": model["checkpoint_dir"]})
        if stream is None:
            name = _parse(url).path.rsplit("/", 1)[-1]
        elif type(size) is not int or not 0 < size <= limit:
            raise _Issue(_SIZE)
        if suffix not in model["extensions"] or Path(name).suffix != suffix:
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
    except _Issue as error:
        raise ValueError(str(error)) from None
    except FileExistsError:
        raise ValueError(_EXISTS) from None
    except TimeoutError:
        raise ValueError("등록 시간이 30초를 초과했습니다. 잠시 후 다시 시도하세요.") from None
    except Exception:
        raise ValueError("체크포인트를 가져올 수 없습니다. 네트워크와 저장 폴더 권한을 확인하세요.") from None
