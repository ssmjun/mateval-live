"""Small, dependency-free error hints for shareable reports and Studio."""
from __future__ import annotations

import errno
import re
import socket
from urllib.error import URLError
from urllib.parse import urlsplit


ISSUES = frozenset({
    "hf_gated", "hf_auth", "hf_forbidden", "disk_full", "gpu_memory", "gpu_unavailable",
    "memory", "missing_dependency", "checkpoint_missing", "checkpoint_invalid",
    "network", "permission", "wbm_checksum", "torch_no_cuda",
})


def safe_kind(name):
    """Preserve normal exception class names, including those in old MD runs."""
    return name if isinstance(name, str) and re.fullmatch(r"[A-Za-z_]\w{0,79}", name, re.ASCII) else "Error"


def _hub_issue(exc, kind, text):
    if kind == "GatedRepoError":
        return "hf_gated"
    if kind == "LocalTokenNotFoundError":
        return "hf_auth"
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None) or getattr(exc, "code", None)
    url = getattr(response, "url", None) or getattr(exc, "url", None)
    host = urlsplit(url).hostname if isinstance(url, str) else ""
    if (type(exc).__module__.startswith("huggingface_hub.") or kind == "HfHubHTTPError"
            or host in ("huggingface.co", "hf.co") or "https://huggingface.co/" in text):
        if "gated repo" in text or "gated model" in text:
            return "hf_gated"
        if status == 401 or text.startswith("401 client error"):
            return "hf_auth"
        if status == 403 or text.startswith("403 client error"):
            return "hf_forbidden"
    return None


def _classify(exc, checkpoint):
    kind = type(exc).__name__
    # Match a bounded local string only. Never serialize exception args, URLs or responses.
    text = exc.args[0][:2048].lower() if exc.args and isinstance(exc.args[0], str) else ""
    if isinstance(exc, ValueError) and text.startswith(("wbm md5 mismatch:", "wbm sha256 mismatch:")):
        return "wbm_checksum"
    hub = _hub_issue(exc, kind, text)
    if hub:
        return hub
    if ((isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)))
            or "no space left on device" in text or "disk quota exceeded" in text):
        return "disk_full"
    if isinstance(exc, PermissionError):
        return "permission"
    if isinstance(exc, FileNotFoundError):
        if checkpoint or str(exc.filename or text).lower().endswith((".safetensors", ".pth", ".pt", ".ckpt")):
            return "checkpoint_missing"
    if (kind == "OutOfMemoryError" and type(exc).__module__.startswith("torch")) or any(
            part in text for part in ("cuda out of memory", "cuda error: out of memory",
                                      "hip out of memory", "cublas_status_alloc_failed")):
        return "gpu_memory"
    if "torch not compiled with cuda" in text:
        return "torch_no_cuda"
    if any(part in text for part in ("cuda is not available", "cuda is unavailable",
                                     "no cuda gpus are available", "found no nvidia driver",
                                     "unavailable chgnet device: cuda", "invalid device ordinal",
                                     "cuda driver version is insufficient")):
        return "gpu_unavailable"
    if isinstance(exc, MemoryError) or (isinstance(exc, OSError) and exc.errno == errno.ENOMEM):
        return "memory"
    if isinstance(exc, ImportError):
        return "missing_dependency"
    if "missing checkpoint" in text:
        return "checkpoint_missing"
    if (kind == "SafetensorError" or (checkpoint and isinstance(exc, ValueError))
            or any(part in text for part in ("unexpected checkpoint sha-256", "unexpected download sha-256",
                                             "error(s) in loading state_dict", "pytorchstreamreader failed",
                                             "expected a .safetensors", "expected chgnet weights",
                                             "tensor names do not match the chgnet", "invalid chgnet",
                                             "unsupported chgnet architecture"))):
        return "checkpoint_invalid"
    if (isinstance(exc, (ConnectionError, TimeoutError, URLError, socket.gaierror))
            or kind in ("ConnectTimeout", "ReadTimeout", "ConnectError", "ConnectionError",
                                      "ProxyError", "MaxRetryError", "SSLError", "HTTPError", "HTTPStatusError")):
        return "network"
    return None


def issue_fields(exc, *, checkpoint=False):
    """Only emit known codes. Broken adapter exceptions must not mask the original error."""
    seen = set()
    fallback = {}
    while exc is not None and id(exc) not in seen and len(seen) < 12:
        seen.add(id(exc))
        try:
            code = _classify(exc, checkpoint)
        except Exception:
            code = None
        if code == "network":
            fallback = {"issue": code}  # A wrapped download error may have a more specific cause.
        elif code in ISSUES:
            return {"issue": code}
        try:
            cause = exc.__cause__
            exc = cause if cause is not None else (None if exc.__suppress_context__ else exc.__context__)
        except Exception:
            break
    return fallback
