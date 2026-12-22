"""Server-approved checkpoint directories. Scans metadata without loading weights."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
from tempfile import TemporaryDirectory
from contextlib import contextmanager

_DEFAULT_TYPES = (".safetensors", ".json")
_KNOWN_TYPES = frozenset((*_DEFAULT_TYPES, ".pt", ".pth", ".ckpt", ".npz"))
_STALE = "체크포인트가 변경되었거나 사용할 수 없습니다. 목록을 새로고침하고 다시 선택하세요."


def checkpoint_options(entry):
    """Validate the server-side registry once. No client-submitted paths."""
    if "checkpoint_dir" not in entry:
        if "extensions" in entry:
            raise ValueError("extensions requires checkpoint_dir")
        return dict(checkpoint_dir=None, extensions=())
    subdir = entry["checkpoint_dir"]
    if (not isinstance(subdir, str) or not subdir or not subdir.isprintable()
            or "\\" in subdir or ":" in subdir or PureWindowsPath(subdir).drive
            or any(not part or part.startswith(".") or part.strip() != part
                   for part in subdir.split("/"))):
        raise ValueError("checkpoint_dir must be a relative folder below the checkpoint root")
    exts = entry.get("extensions", list(_DEFAULT_TYPES))
    if not (isinstance(exts, list) and exts and
            all(isinstance(s, str) and s in _KNOWN_TYPES for s in exts)):
        raise ValueError("Use explicit extensions such as .safetensors or .json")
    return dict(checkpoint_dir=subdir, extensions=tuple(exts))


def _revision(model, name, st):
    # A cheap revision identifier for polling. The worker hashes the actual bytes.
    data = [model, name, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
    return hashlib.sha256(json.dumps(data).encode("ascii")).hexdigest()


def _valid(st):
    return stat.S_ISREG(st.st_mode) and st.st_size > 0 and st.st_nlink == 1


def _absolute(root):
    return Path(os.path.abspath(Path(root).expanduser()))


def _directory(root, model):
    return _absolute(root) / model["checkpoint_dir"]


def scan(root, model):
    """Return flat metadata. Ignore hidden, partial, linked and out-of-tree files."""
    if not model["checkpoint_dir"]:
        return []
    directory = _directory(root, model)
    try:
        if directory.resolve(strict=True) != directory:
            return []
        paths = list(directory.iterdir())
    except (OSError, RuntimeError):
        return []
    found = []
    for path in paths:
        name = path.name
        if (not name.isprintable() or name.startswith(".") or "\\" in name or ":" in name
                or path.suffix not in model["extensions"]):
            continue
        try:
            st = path.lstat()
            if not _valid(st) or path.resolve(strict=True) != path:
                continue
        except (OSError, RuntimeError):
            continue
        found.append(dict(id=_revision(model["id"], name, st), name=name,
                          size=st.st_size, mtime=st.st_mtime))
    return sorted(found, key=lambda row: (-row["mtime"], row["name"]))


def select(root, model, checkpoint_id):
    if not model["checkpoint_dir"]:
        if checkpoint_id is not None:
            raise ValueError("이 모델에는 체크포인트를 지정할 수 없습니다.")
        return None
    if not isinstance(checkpoint_id, str) or not checkpoint_id:
        raise ValueError("체크포인트를 선택하세요.")
    for row in scan(root, model):
        if row["id"] == checkpoint_id:
            return _directory(root, model) / row["name"]
    raise ValueError(_STALE)


@contextmanager
def snapshot(path, model_id, revision=None, *, parent=None):
    """Pin one private copy across all folds. Reject stale files and replacement races."""
    if path is None:
        if revision is not None:
            raise ValueError("Missing checkpoint")
        yield None, None
        return
    path = _absolute(path)
    if path.resolve(strict=True) != path:
        raise ValueError("Checkpoint must not use symlinks")
    st = path.lstat()
    if not _valid(st):
        raise ValueError(_STALE)
    revision = revision or _revision(model_id, path.name, st)
    with TemporaryDirectory(prefix="matfm-weights-", dir=parent) as scratch:
        copy = Path(scratch) / path.name
        digest = hashlib.sha256()
        flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(os.open(path, flags), "rb") as src, copy.open("xb") as out:
            def check_file():
                actual = os.fstat(src.fileno())
                if (not _valid(actual) or _revision(model_id, path.name, actual) != revision
                        or path.resolve(strict=True) != path
                        or _revision(model_id, path.name, path.lstat()) != revision):
                    raise ValueError(_STALE)
            check_file()
            for chunk in iter(lambda: src.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
                out.write(chunk)
            check_file()
        yield copy, digest.hexdigest()


def bind_device(factory, device):
    """Allow fixed-weight ASE factories to opt in with a keyword-only device."""
    import inspect
    from functools import partial, update_wrapper

    if factory is None:
        return None
    try:
        param = inspect.signature(factory).parameters.get("device")
    except (TypeError, ValueError):
        return factory
    if param and param.kind is inspect.Parameter.KEYWORD_ONLY:
        return update_wrapper(partial(factory, device=device), factory)
    return factory
