"""Loopback-only MatEval Live Studio for trusted, locally registered Python models."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from importlib.util import find_spec
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys
import threading
import time
from tempfile import TemporaryDirectory
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .audit import evaluate
from .capabilities import narrow_capabilities
from .comparison import compare_runs
from .diagnostics import ISSUES, issue_fields, safe_kind
from .matbench_runner import TASKS
from .record import encode, page
from .registry import checkpoint_options, scan, select

_BUILTINS = (
    ("baseline", "ExtraTrees", ["matbench"]),
    ("chgnet", "CHGNet 0.3.0", ["discovery"]),
    ("both", "ExtraTrees + CHGNet", ["matbench", "discovery"]),
)
_ID = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")
_MODULE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", re.ASCII)
_RUN = re.compile(r"\d{8}-\d{6}-[a-f0-9]{12}")
_DOWNLOAD = {"report": ("report.html", "text/html"), "scores": ("scores.json", "application/json"),
             "csv": ("scores.csv", "text/csv")}
_EXIT_HINT = "Studio 서버를 종료하려면 이 터미널에서 Ctrl+C를 누르세요."


def _check(condition, message="Invalid request"):
    if not condition:
        raise ValueError(message)


def _json(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 12_000_000:
        return None
    try:
        obj = json.loads(path.read_bytes())
        encode(obj)
        return obj if isinstance(obj, dict) else None
    except (ValueError, OSError, RecursionError):
        return None


def _run_time(value):
    """Accept only absolute timestamps. IDs use the server's local wall clock."""
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        stamp = dt.datetime.fromisoformat(value)
        return stamp.astimezone(dt.timezone.utc).isoformat() if stamp.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


_OPTIONAL = {
    "examples.mace_mpa": "mace", "examples.mace_mp": "mace",
    "examples.mattersim_1m": "mattersim", "examples.mattersim_5m": "mattersim",
}


def _worker_python(family, path):
    """Probe each trusted interpreter once, without importing a potential or its weights."""
    # Resolving a venv's symlink can silently select the base Python instead.
    python = str(Path(path).expanduser().absolute())
    probe = ("import sys; from importlib.util import find_spec; "
             "print('ready' if sys.version_info >= (3, 11) and "
             "all(find_spec(name) is not None for name in sys.argv[1:]) else 'missing')")
    try:
        result = subprocess.run(
            [python, "-c", probe, "matfm_live", "ase", "numpy", "pymatgen", family],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=15, shell=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Cannot run --{family}-python. Check the Python executable.") from exc
    _check(result.returncode == 0 and result.stdout.strip() == b"ready",
           f"--{family}-python needs Python 3.11+ with .[discovery,{family}] installed.")
    return python


def _availability(model, workers=None):
    family = _OPTIONAL.get(model["module"])
    if family is None:
        return {}
    return {"preset": family, "installed": family in (workers or {}) or find_spec(family) is not None}


def _models(path):
    models = {k: dict(id=k, label=s, suites=v, module=k, capability_source="builtin",
                      tasks=list(TASKS) if "matbench" in v else [],
                      devices=["cuda"] if "discovery" in v else ["cpu"],
                      **checkpoint_options({}))
              for k, s, v in _BUILTINS}
    if path is not None:
        data = _json(Path(path))
        _check(data and isinstance(data.get("models"), list), "Expected models.json with a models array")
        for entry in data["models"]:
            _check(isinstance(entry, dict), "Invalid model entry")
            key, label, module, suites = (entry.get(k) for k in ("id", "label", "module", "suites"))
            _check(type(key) is str and _ID.fullmatch(key) and key not in models,
                   "Choose a unique model ID")
            _check(type(label) is str and label.strip() and len(label) <= 100 and label.isprintable(),
                   "Expected a short model label")
            _check(type(module) is str and _MODULE.fullmatch(module) and module not in models,
                   "Expected a dotted Python module, e.g. examples.my_model")
            _check(isinstance(suites, list) and 1 <= len(suites) <= 2
                   and all(s in ("matbench", "discovery") for s in suites)
                   and len(set(suites)) == len(suites), "Invalid model suites")
            tasks = entry.get("tasks", list(TASKS) if "matbench" in suites else [])
            _check(type(tasks) is list and all(type(t) is str and t in TASKS for t in tasks)
                   and len(set(tasks)) == len(tasks) and bool(tasks) == ("matbench" in suites),
                   "tasks must list supported Matbench IDs for Matbench models")
            devices = entry.get("devices", ["cpu", "cuda"] if "checkpoint_dir" in entry else ["cpu"])
            _check(isinstance(devices, list) and devices and all(d in ("cpu", "cuda") for d in devices)
                   and len(set(devices)) == len(devices), "devices must be a list of cpu and/or cuda")
            # Studio fixes the device even when the adapter supports both. Only
            # the worker can check CUDA in the model's own Python environment.
            models[key] = dict(id=key, label=label, suites=suites, module=module,
                               devices=["cuda" if "cuda" in devices else "cpu"],
                               tasks=tasks, **checkpoint_options(entry))
            narrow_capabilities(models[key], path)
    return models


def _command(req, models, folder, checkpoints=Path("checkpoints")):
    allowed = {"model", "checkpoint", "suite", "tasks", "limit", "steps", "wbm_scope", "discovery_tasks", "device", "md_steps", "dt_fs"}
    _check(type(req) is dict and set(req) <= allowed, "Unknown option")
    key = req.get("model")
    _check(type(key) is str and key in models, "등록된 모델을 선택하세요.")
    model = models[key]
    _check(model["suites"], model.get("disabled_reason", "사용 가능한 모델을 선택하세요."))
    suite = req.get("suite", "auto")
    _check(suite == "auto" or suite in model["suites"], "선택한 모델이 지원하지 않는 평가입니다.")
    if suite == "auto" and len(model["suites"]) == 1:
        suite = model["suites"][0]
    tasks = req.get("tasks", [])
    _check(type(tasks) is list and all(type(t) is str and t in TASKS for t in tasks)
           and len(tasks) == len(set(tasks)), "과제 목록을 확인하세요.")
    _check(suite == "discovery" or tasks, "Matbench 과제를 하나 이상 선택하세요.")
    _check(not tasks if suite == "discovery" else set(tasks) <= set(model["tasks"]),
           "이 모델이 지원하는 과제를 선택하세요.")
    device = model["devices"][0]
    _check(req.get("device", device) == device, "장치 설정이 변경됐어요. 화면을 새로고침하세요.")
    from .wbm_eval import scope_settings
    scope = req.get("wbm_scope", "preview")
    mode = req.get("discovery_tasks", "wbm")
    _check(mode in ("wbm", "all") and (mode == "wbm" or suite != "matbench"),
           "Discovery 과제 선택을 확인하세요.")
    _check(suite != "matbench" or scope == "preview", "WBM 평가에는 Discovery가 필요합니다.")
    limit, steps = scope_settings(scope, req.get("limit"), req.get("steps"))
    md, timestep = req.get("md_steps", 0), req.get("dt_fs", 1)
    _check(type(md) is int and 0 <= md <= 1_000_000 and (not md or suite != "matbench"),
           "MD 단계 수는 Discovery에서만 0~1000000으로 지정하세요.")
    _check(type(timestep) in (int, float) and 0 < timestep <= 10000, "시간 간격은 0 초과 10000 fs 이하입니다.")
    args = [sys.executable, "-m", "matfm_live", "run", "--headless", "--model", model["module"],
            "--suite", suite, "--out", str(folder), "--limit", str(limit),
            "--steps", str(steps), "--wbm-scope", scope, "--device", device, "--model-id", key]
    if mode == "all":
        args += ["--discovery-tasks", "all"]
    chosen = select(checkpoints, model, req.get("checkpoint"))
    if chosen is not None:
        args += ["--checkpoint", str(chosen), "--checkpoint-revision", req["checkpoint"]]
    if tasks and suite != "discovery":
        args += ["--task", ",".join(tasks)]
    if md:
        args += ["--md-steps", str(md), "--dt-fs", str(timestep)]
    return args


class Journal:
    """Incrementally read complete JSONL rows. Leave a partial last line unread."""

    def __init__(self, folder):
        self.folder = folder
        self.offsets = {}
        self.events = []
        self.checks = {}
        self.by_job = {}

    def refresh(self):
        _check(not self.folder.is_symlink())
        batch = []
        for file in sorted(self.folder.glob("*.jsonl")):
            key = file.stem
            if key not in ("matbench", "discovery", *TASKS) or file.is_symlink() or not file.is_file():
                continue
            with file.open("rb") as fp:
                fp.seek(self.offsets.get(key, 0))
                while line := fp.readline():
                    if not line.endswith(b"\n"):
                        break
                    item = json.loads(line)
                    _check(isinstance(item, dict) and item.get("job") == key)
                    batch.append(item)
                    self.offsets[key] = fp.tell()
        # Across tasks, preserve the order in which already returned rows appeared.
        for row in sorted(batch, key=lambda e: e.get("t", 0)):
            self.events.append(row)
            job = row["job"]
            rows = self.by_job.setdefault(job, [])
            rows.append(row)
            if row.get("type") in ("summary", "error", "skip"):
                self.checks[job] = evaluate(rows)


class Studio:
    def __init__(self, root, registry=None, checkpoints=Path("checkpoints"), *,
                 mace_python=None, mattersim_python=None):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.cwd = Path.cwd().resolve()
        self.models = _models(registry)
        self.workers = {family: _worker_python(family, path)
                        for family, path in (("mace", mace_python), ("mattersim", mattersim_python))
                        if path is not None}
        self.checkpoints = Path(checkpoints).expanduser().absolute()
        self.lock = threading.RLock()
        self.import_lock = threading.Lock()
        self.comparison_lock = threading.Lock()
        self.active = self.process = self.watcher = None
        self.stopping = False
        self.history = {}
        self.cache = {}
        self.closed = False
        for file in self.root.glob("*.studio.json"):
            run_id = file.name.removesuffix(".studio.json")
            if not _RUN.fullmatch(run_id):
                continue
            record = _json(file)
            if not record or record.get("id") != run_id or not isinstance(record.get("model"), str):
                continue
            if record.get("status") not in ("complete", "failed", "partial", "interrupted"):
                record["status"] = "interrupted"
            self.history[run_id] = record

    def _save(self, run_id):
        path = self.root / (run_id + ".studio.json")
        tmp = self.root / (run_id + "-" + secrets.token_hex(5) + ".tmp")
        with tmp.open("x", encoding="utf8") as fp:
            fp.write(encode(self.history[run_id]))
        tmp.replace(path)

    def _history_view(self, run_id, row):
        """Expose only validated display fields. Older records lack the request."""
        model = row["model"] if _ID.fullmatch(row["model"]) else "unknown"
        name = row.get("checkpoint")
        if not (isinstance(name, str) and name.isprintable() and len(name) <= 255
                and "/" not in name and "\\" not in name):
            name = None
        item = dict(id=run_id, model=model, status=row["status"], checkpoint=name)
        if run_id == self.active and self.stopping:
            item["stopping"] = True
        elapsed = row.get("elapsed")
        if run_id == self.active:
            elapsed = round(time.monotonic()-self.started, 3)
        if type(elapsed) in (int, float) and 0 <= elapsed < 1e10:
            item["elapsed"] = elapsed
        folder = self.root / run_id
        manifest = {}
        if ("suite" not in row or "created" not in row) and not folder.is_symlink():
            manifest = _json(folder / "manifest.json") or {}
        # The worker's start event and manifest share the same timestamp.
        # Before it exists (or if launch failed), show the submission time.
        created = _run_time(manifest.get("created")) or _run_time(row.get("created"))
        stamp = created or _run_time(row.get("submitted"))
        if stamp:
            item["created"] = stamp
        if "suite" not in row:
            row = manifest
        suite = row.get("suite")
        if suite not in ("auto", "matbench", "discovery"):
            return item
        item["suite"] = suite
        if suite != "discovery":
            tasks = row.get("tasks", row.get("task", []))
            if isinstance(tasks, str):
                tasks = list(TASKS) if tasks == "all" else tasks.split(",")
            if isinstance(tasks, list) and len(tasks) <= len(TASKS):
                item["tasks"] = [t for t in tasks if isinstance(t, str) and t in TASKS]
        if suite != "matbench":
            if row.get("discovery_tasks") == "all":
                item["discovery_tasks"] = "all"
            scope = row.get("wbm_scope", "preview")
            if scope in ("preview", "sample", "full"):
                item["wbm_scope"] = scope
            for k, maximum in (("limit", 256_963), ("steps", 10_000)):
                if type(row.get(k)) is int and 0 < row[k] <= maximum:
                    item[k] = row[k]
        return item

    def config(self):
        with self.lock:
            runs = [self._history_view(key, row)
                    for key, row in sorted(self.history.items(), reverse=True)]
        models = [dict(id=m["id"], label=m["label"], suites=m["suites"], tasks=m["tasks"],
                       capability_source=m["capability_source"], disabled_reason=m.get("disabled_reason"),
                       devices=m["devices"], checkpoint_dir=m["checkpoint_dir"],
                       requires_checkpoint=bool(m["checkpoint_dir"]),
                       can_import=bool(m["suites"] and m["checkpoint_dir"]) and m["module"] in (
                           "examples.chgnet_probe", "examples.composition_weights"),
                       checkpoints=scan(self.checkpoints, m), **_availability(m, self.workers))
                  for m in self.models.values()]
        leaf = self.checkpoints.name
        if not leaf or not leaf.isprintable() or leaf in (".", "..") or "\\" in leaf or ":" in leaf:
            leaf = "checkpoints"
        return dict(models=models, tasks=list(TASKS), runs=runs, checkpoint_root=leaf)

    def compare(self, req):
        """Audit completed journals off the polling lock, at most one pair at a time."""
        _check(isinstance(req, dict) and set(req) == {"current", "baseline", "task"}
               and all(isinstance(v, str) and 0 < len(v) <= 80 for v in req.values()))
        if not self.comparison_lock.acquire(blocking=False):
            raise ValueError("다른 비교를 처리 중입니다. 잠시 후 다시 시도하세요.")
        try:
            with self.lock:
                history = {key: dict(row) for key, row in self.history.items()}
            return compare_runs(self.root, history, req["current"], req["baseline"], req["task"])
        finally:
            self.comparison_lock.release()

    def delete_run(self, req):
        """Delete one registered, inactive run. Never recurse or follow symlinks."""
        _check(type(req) is dict and set(req) == {"id"} and type(req["id"]) is str
               and req["id"].isascii() and _RUN.fullmatch(req["id"]), "실행 ID를 확인하세요.")
        run_id = req["id"]
        with self.lock:
            row = self.history.get(run_id)
            _check(row is not None, "실행 기록을 찾을 수 없습니다.")
            if self.active == run_id or row["status"] == "running":
                raise BlockingIOError("Run still active")
            _check(self.root.resolve() == self.root, "실행 폴더를 확인하세요.")
            meta = self.root / (run_id + ".studio.json")
            stored = _json(meta)
            _check(stored and stored == row and meta.lstat().st_nlink == 1
                   and stored.get("status") in ("complete", "failed", "partial", "interrupted"),
                   "기록 파일이 없거나 변경되었습니다. 실행 폴더를 확인하세요.")
            allowed = {"manifest.json", "scores.csv", "scores.json", "timing.csv", "report.html",
                       "md-progress.json", "md-timing.json", "md-error.json", "md-progress.tmp",
                       "discovery-tasks.json", "discovery-tasks.tmp", "md-timing.tmp", "wbm-discovery.csv.gz", "wbm-geo-opt.jsonl.gz",
                       "matbench.jsonl", "discovery.jsonl", *(t + ".jsonl" for t in TASKS)}
            # Pin directories while inspecting entries and unlinking relative names.
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            root = os.open(self.root, flags)
            try:
                if run_id in os.listdir(root):
                    _check(stat.S_ISDIR(os.lstat(run_id, dir_fd=root).st_mode),
                           "실행 폴더가 변경되었습니다.")
                    folder = os.open(run_id, flags, dir_fd=root)
                    try:
                        names = os.listdir(folder)
                        for name in names:
                            info = os.lstat(name, dir_fd=folder)
                            _check(name in allowed and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                                   "실행 폴더에 별도 파일이나 링크가 있어 삭제하지 않았습니다.")
                        for name in names:
                            os.unlink(name, dir_fd=folder)
                    finally:
                        os.close(folder)
                    os.rmdir(run_id, dir_fd=root)
                os.unlink(meta.name, dir_fd=root)
            finally:
                os.close(root)
            self.cache.pop(run_id, None)
            del self.history[run_id]
            return {"deleted": run_id}

    def list_checkpoints(self, req):
        from .import_weights import huggingface_files
        _check(type(req) is dict and set(req) == {"url"} and type(req["url"]) is str
               and 1 <= len(req["url"]) <= 2048, "Hugging Face 모델 주소를 확인하세요.")
        if not self.import_lock.acquire(blocking=False):
            raise ValueError("다른 파일을 받고 있어요. 잠시 후 다시 시도하세요.")
        try:
            return {"files": huggingface_files(req["url"])}
        finally:
            self.import_lock.release()

    def add_checkpoint(self, req):
        from .import_weights import import_checkpoint
        _check(type(req) is dict and set(req) == {"model", "url"}
               and type(req["model"]) is str and type(req["url"]) is str
               and 1 <= len(req["url"]) <= 2048, "공개 가중치 링크를 확인하세요.")
        model = self.models.get(req["model"])
        _check(model and model["suites"] and model["checkpoint_dir"] and model["module"] in (
            "examples.chgnet_probe", "examples.composition_weights"),
            "이 모델은 링크로 가중치를 추가할 수 없습니다.")
        if not self.import_lock.acquire(blocking=False):
            raise ValueError("다른 파일을 받는 중입니다. 잠시 후 다시 시도하세요.")
        try:
            return import_checkpoint(self.checkpoints, model, req["url"])
        finally:
            self.import_lock.release()

    def upload_checkpoint(self, query, stream, size):
        from .import_weights import store_pt_upload, upload_checkpoint
        _check(len(query) <= 2048, "파일 이름이 너무 깁니다.")
        params = parse_qs(query, keep_blank_values=True, errors="strict", max_num_fields=2)
        _check(set(params) == {"model", "name"}, "모델과 파일 이름을 확인하세요.")
        key, name = params["model"][0], params["name"][0]
        model = self.models.get(key)
        _check(key == "__storage__" or model and model["suites"], "사용 가능한 모델을 선택하세요.")
        if not self.import_lock.acquire(blocking=False):
            raise ValueError("다른 파일을 받는 중입니다. 잠시 후 다시 시도하세요.")
        try:
            if key == "__storage__":
                _check(not any((m["checkpoint_dir"] or "").casefold() == "uploads"
                               and ".pt" in m["extensions"] for m in self.models.values()),
                       "uploads 폴더가 실행 모델에 연결되어 있어 파일을 보관할 수 없습니다.")
                return store_pt_upload(self.checkpoints, name, stream, size)
            return upload_checkpoint(self.checkpoints, model, name, stream, size)
        finally:
            self.import_lock.release()

    def start(self, req):
        with self.lock:
            if self.closed or self.active:
                raise BlockingIOError("An evaluation is already running")
            submitted = dt.datetime.now(dt.timezone.utc)
            run_id = submitted.astimezone().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(6)
            cmd = _command(req, self.models, self.root / run_id, self.checkpoints)
            preset = _availability(self.models[req["model"]], self.workers)
            if preset:
                _check(preset["installed"], "모델 패키지를 설치하거나 전용 Python 환경을 지정하세요.")
                cmd[0] = self.workers.get(preset["preset"], sys.executable)
            name = Path(cmd[cmd.index("--checkpoint")+1]).name if "--checkpoint" in cmd else None
            self.history[run_id] = dict(
                id=run_id, model=req["model"], checkpoint=name, status="running", elapsed=0,
                submitted=submitted.isoformat(),
                suite=cmd[cmd.index("--suite")+1], tasks=list(req.get("tasks", [])),
                discovery_tasks=req.get("discovery_tasks", "wbm"),
                wbm_scope=req.get("wbm_scope", "preview"), limit=int(cmd[cmd.index("--limit")+1]),
                steps=int(cmd[cmd.index("--steps")+1]))
            self._save(run_id)
            self.started = time.monotonic()
            self.active = run_id
            scratch = None
            try:
                if name:
                    # The parent also cleans up private weight snapshots if a worker
                    # is killed before it can run its own finally block.
                    scratch = TemporaryDirectory(prefix="matfm-worker-", ignore_cleanup_errors=True)
                    cmd.extend(["--checkpoint-scratch", scratch.name])
                self.process = subprocess.Popen(cmd, cwd=self.cwd, stdin=subprocess.DEVNULL, shell=False)
            except OSError:
                if scratch:
                    scratch.cleanup()
                self.active = None
                self.history[run_id]["status"] = "failed"
                self._save(run_id)
                raise
            self.watcher = threading.Thread(target=self._watch, args=(run_id, self.process, scratch), daemon=True)
            self.watcher.start()
            return run_id

    def stop_run(self, req):
        """Interrupt exactly the selected worker. The watcher owns finalization."""
        _check(type(req) is dict and set(req) == {"id"} and type(req["id"]) is str
               and req["id"].isascii() and _RUN.fullmatch(req["id"]), "실행 ID를 확인하세요.")
        run_id = req["id"]
        with self.lock:
            proc = self.process
            _check(not self.closed and run_id == self.active and proc is not None,
                   "현재 진행 중인 평가만 중지할 수 있습니다.")
            if self.stopping:
                return {"id": run_id}
            _check(proc.poll() is None, "이미 종료된 평가입니다.")
            # The CLI handles Ctrl+C by closing writers and saving a partial report.
            if os.name == "posix":
                proc.send_signal(signal.SIGINT)
            else:
                proc.terminate()
            self.stopping = True
            threading.Thread(target=self._ensure_stopped, args=(proc, self.watcher),
                             daemon=True).start()
            return {"id": run_id}

    def _ensure_stopped(self, proc, watcher):
        # A native calculator may not yield to Python's interrupt handler.
        # Never wait under the polling lock or signal a subsequent worker.
        for timeout, action in ((5, proc.terminate), (2, proc.kill)):
            watcher.join(timeout)
            with self.lock:
                if self.process is not proc or proc.poll() is not None:
                    return
                action()

    def _watch(self, run_id, proc, scratch):
        code = proc.wait()
        if scratch:
            scratch.cleanup()
        with self.lock:
            status = "interrupted" if (self.closed or self.stopping) and code else ("complete" if code == 0 else "failed")
            if status == "failed" and self.history[run_id].get("discovery_tasks") == "all":
                scores = _json(self.root / run_id / "scores.json") or {}
                extended = _json(self.root / run_id / "discovery-tasks.json") or {}
                if any(s.get("status") == "complete" for s in scores.values()) or any(
                        t.get("n") for t in extended.get("tasks", {}).values()):
                    status = "partial"
            self.history[run_id].update(status=status, elapsed=round(time.monotonic()-self.started, 3))
            self.active = self.process = None
            self.stopping = False
            self._save(run_id)
        # Even an interrupted or failed worker may have saved a report.
        if not self.closed:
            outcome = {"complete": "평가 완료", "partial": "일부 과제만 완료",
                       "failed": "평가 실패", "interrupted": "평가 중단"}[status]
            print(f"{outcome}  {_EXIT_HINT}", flush=True)

    def events(self, run_id, after, *, all_checks=False):
        with self.lock:
            _check(run_id in self.history)
            rec = self.history[run_id]
            run = self.root / run_id
            if run_id not in self.cache:
                if len(self.cache) >= 2:
                    self.cache.pop(next(k for k in self.cache if k != self.active))
                self.cache[run_id] = Journal(run)
            log = self.cache[run_id]
            log.refresh()
            done = rec["status"] != "running"
            elapsed = rec.get("elapsed", 0) if done else round(time.monotonic()-self.started, 3)
            checks = (_json(run / "scores.json") if done else None) or dict(log.checks)
            # Older runs have no comparison or only an F1 table. Enrich the
            # view from its audited journal, preserving the original files.
            upgraded = False
            if done:
                for key, current in log.checks.items():
                    saved = checks.get(key)
                    if not isinstance(saved, dict):
                        continue
                    old, new = saved.get("comparison") or {}, current.get("comparison") or {}
                    same_run = (current.get("scope") in ("wbm_subset", "wbm_sample", "wbm_full")
                            and saved.get("scope") == current["scope"]
                            and saved.get("status") == current.get("status") == "complete"
                            and all(saved.get(k) == current.get(k) for k in
                                    ("metrics", "n", "steps", "reference_sha256", "discovery")))
                    if (not same_run or not isinstance(old, dict)
                            or (old and old.get("commit") != new.get("commit"))):
                        continue
                    if new and new != old and (not old or new.get("matched") or new.get("board")):
                        checks[key] = {**saved, "comparison": new}
                        upgraded = True
                    if current.get("mae_reference") and "mae_reference" not in saved:
                        checks[key] = {**checks[key], "mae_reference": current["mae_reference"]}
                        upgraded = True
            extra = dict(md=_json(run / "md-timing.json"), measuring=_json(run / "md-progress.json"))
            if rec.get("discovery_tasks") == "all":
                ext = _json(run / "discovery-tasks.json")
                if ext:
                    extra["extended"] = ext
            if done:
                md_error = _json(run / "md-error.json")
                if md_error:
                    extra["md_error"] = safe_kind(md_error.get("kind"))
                    issue = md_error.get("issue")
                    if isinstance(issue, str) and issue in ISSUES:
                        extra["md_issue"] = issue
            if extra["md"] or done:
                extra["measuring"] = None
            end = after + 8192
            more = len(log.events) > end
            result = dict(rows=log.events[after:end], checks={} if more and not all_checks else checks,
                          more=more, total_events=len(log.events), done=done and not more, elapsed=elapsed, upgraded=upgraded,
                          status=rec["status"], extra=extra,
                          report_available=done and (run / "report.html").is_file())
            if run_id == self.active and self.stopping:
                result["stopping"] = True
            if rec["status"] in ("failed", "interrupted"):
                result["error"] = "실행이 중단되었거나 일부 과제가 실패했습니다. 로컬 터미널의 기록을 확인하세요."
            return result

    def upgraded_html(self, run_id):
        """Rebuild older HTML only when its journal supports the new comparison."""
        with self.lock:
            events = self.events(run_id, 0, all_checks=True)
            if not events['upgraded']:
                return None
            # The API pages events. Use the entire journal for the portable report.
            rows = self.cache[run_id].events[:]
            checks = dict(self.cache[run_id].checks)
        if not all(checks.get(k, {}).get("status") == r.get("status")
                   and checks[k].get("metrics") == r.get("metrics")
                   for k, r in events["checks"].items() if isinstance(r, dict)):
            return None
        return page(rows, reports=events['checks'], reference=events['extra']).encode()

    def stop(self):
        with self.lock:
            self.closed = True
            proc = self.process
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if self.watcher is not None:
            self.watcher.join(timeout=2)


def serve(root, registry=None, port=0, checkpoints=Path("checkpoints"), *,
          mace_python=None, mattersim_python=None):
    studio = Studio(root, registry, checkpoints,
                    mace_python=mace_python, mattersim_python=mattersim_python)
    prefix = "/" + secrets.token_urlsafe(24) + "/"

    class Server(ThreadingHTTPServer):
        def server_close(self):
            studio.stop()
            super().server_close()

    class Handler(BaseHTTPRequestHandler):
        def send_data(self, code, obj, kind="application/json", filename=None):
            raw = obj if isinstance(obj, bytes) else encode(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; img-src data:; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(raw)

        def dispatch(self):
            host = f"127.0.0.1:{self.server.server_port}"
            path = urlsplit(self.path)
            if self.headers.get_all("Host") != [host] or not path.path.startswith(prefix):
                return self.send_data(403, {"error": "Forbidden"})
            endpoint = path.path[len(prefix):]
            if self.command == "POST":
                upload = endpoint == "upload-checkpoint"
                expected = "application/octet-stream" if upload else "application/json"
                if (self.headers.get_all("Origin") != ["http://" + host]
                        or self.headers.get_all("X-MatFM") != ["1"]
                        or len(self.headers.get_all("Content-Type", [])) != 1
                        or self.headers.get_content_type() != expected
                        or self.headers.get("Content-Encoding") is not None
                        or self.headers.get("Transfer-Encoding") is not None
                        or len(self.headers.get_all("Content-Length", [])) != 1
                        or (not upload and (endpoint not in ("run", "stop-run", "list-checkpoints", "import-checkpoint", "delete-run", "compare")
                                            or path.query))):
                    return self.send_data(403, {"error": "Forbidden"})
                length = self.headers.get("Content-Length", "0")
                _check(re.fullmatch(r"[0-9]{1,9}", length))
                size = int(length)
                if upload:
                    self.connection.settimeout(15)
                    return self.send_data(200, studio.upload_checkpoint(path.query, self.rfile, size))
                _check(0 < size <= 16384)
                self.connection.settimeout(5)
                req = json.loads(self.rfile.read(size))
                if endpoint == "list-checkpoints":
                    return self.send_data(200, studio.list_checkpoints(req))
                if endpoint == "import-checkpoint":
                    return self.send_data(200, studio.add_checkpoint(req))
                if endpoint == "delete-run":
                    return self.send_data(200, studio.delete_run(req))
                if endpoint == "stop-run":
                    return self.send_data(200, studio.stop_run(req))
                if endpoint == "compare":
                    return self.send_data(200, studio.compare(req))
                return self.send_data(200, {"id": studio.start(req)})
            if endpoint == "":
                html = page([], live=True, reference={"studio": True})
                return self.send_data(200, html.encode(), "text/html")
            if endpoint == "config":
                return self.send_data(200, studio.config())
            params = parse_qs(path.query, max_num_fields=3)
            run_id = params.get("id", [""])[0]
            if run_id not in studio.history:
                return self.send_data(404, {"error": "Unknown run"})
            if endpoint == "events":
                after = params.get("after", ["0"])[0]
                _check(after.isdecimal() and len(after) <= 10)
                return self.send_data(200, studio.events(run_id, int(after)))
            if endpoint in _DOWNLOAD and studio.history[run_id]["status"] != "running":
                name, mime = _DOWNLOAD[endpoint]
                file = studio.root / run_id / name
                if not file.parent.is_symlink() and not file.is_symlink() and file.is_file():
                    upgraded = studio.upgraded_html(run_id) if endpoint == "report" else None
                    return self.send_data(200, upgraded or file.read_bytes(), mime, run_id + "-" + name)
            return self.send_data(404, {"error": "Not available"})

        def handle_request(self):
            try:
                self.dispatch()
            except BlockingIOError:
                self.send_data(409, {"error": "실행 중인 평가가 끝날 때까지 기다려 주세요."})
            except (ConnectionError, TimeoutError):
                return
            except (ValueError, RecursionError, OverflowError, TypeError, KeyError) as exc:
                self.send_data(400, {"error": str(exc)[:130] if type(exc) is ValueError else "Invalid request"})
            except OSError as exc:
                self.send_data(500, {"error": "로컬 실행 파일을 읽거나 생성할 수 없습니다.", **issue_fields(exc)})

        do_GET = do_POST = handle_request

        def log_message(self, *args):
            pass

    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{prefix}"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="matfm-live studio", description=__doc__)
    parser.add_argument("--models", type=Path)
    parser.add_argument("--checkpoints", type=Path, default=Path("checkpoints"),
                        help="Server-side root for registered checkpoint directories")
    parser.add_argument("--mace-python", type=Path,
                        help="Trusted Python executable for MACE presets (install .[discovery,mace])")
    parser.add_argument("--mattersim-python", type=Path,
                        help="Trusted Python executable for MatterSim presets (install .[discovery,mattersim])")
    parser.add_argument("--out", type=Path, default=Path("studio-runs"))
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args(argv)
    try:
        server, url = serve(args.out, args.models, args.port, args.checkpoints,
                            mace_python=args.mace_python, mattersim_python=args.mattersim_python)
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    print("MatEval Live Studio", url, flush=True)
    print("브라우저를 닫아도 Studio와 진행 중인 평가는 계속 실행됩니다.", flush=True)
    print(f"{_EXIT_HINT} 진행 중인 평가도 중단됩니다.", flush=True)
    try:
        if not args.no_open:
            webbrowser.open(url)
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    print("Studio 서버를 종료했습니다.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
