"""Keep non-WBM results isolated from audited WBM scores and the WBM denominator."""
from importlib import import_module
import json
import math
import os
from pathlib import Path
import time
import traceback

TASKS = ("diatomics", "md", "phonons")
FILE = "discovery-tasks.json"


def identity(meta):
    return {k: meta.get(k) for k in ("created", "model", "checkpoint_sha256", "device", "wbm_scope", "steps", "limit")}


def _checked(result):
    n, total = result["n"], result["total"]
    if type(n) is not int or type(total) is not int or not 0 <= n <= total or total <= 0:
        raise ValueError("Invalid sample count")
    if result["status"] not in ("partial", "complete") or (result["status"] == "complete" and n != total):
        raise ValueError("Invalid task status")
    metrics = result["metrics"]
    if not isinstance(metrics, dict) or (n and not metrics) or any(
        type(v) not in (int, float) or not math.isfinite(v) for v in metrics.values()
    ):
        raise ValueError("Invalid measurements")
    if not n:
        result.update(status="failed", note="비교 가능한 계산값이 없습니다. 모델 지원 범위와 실행 기록을 확인하세요.")
    # External libraries can include paths and model data in their messages.
    result["errors"] = [{"id": str(r["id"])[:60]} for r in result.get("errors", [])]
    json.dumps(result, allow_nan=False)
    return result


def read_sidecar(paths, events):
    files = [Path(p) for p in paths if Path(p).name == "discovery.jsonl"]
    starts = [e for e in events if e.get("type") == "start" and e.get("suite") == "discovery"]
    if len(files) != 1 or len(starts) != 1 or starts[0].get("discovery_tasks") != "all":
        return None
    path = files[0].with_name(FILE)
    if not path.exists() or path.is_symlink() or path.stat().st_size > 12_000_000:
        return None
    data = json.loads(path.read_bytes())
    if not starts[0].get("created") or data.get("run") != identity(starts[0]) or set(data["tasks"]) != set(TASKS):
        return None
    for task in data["tasks"].values():
        if task["status"] in ("complete", "partial"):
            _checked(task)
        elif task["status"] != "failed":
            return None
    json.dumps(data, allow_nan=False)
    return data


def _save(log, data):
    out = log.folder / FILE
    temp = out.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temp.replace(out)
    log.extra["extended"] = data


def interrupt(log):
    data = log.extra["extended"]
    tasks = {name: dict(status="failed", n=0, metrics={}, note="실행이 중단되었습니다.")
             if t["status"] in ("queued", "running") else t for name, t in data["tasks"].items()}
    _save(log, {**data, "tasks": tasks})


def cache_path():
    return Path(os.environ.get("MATFM_CACHE", "~/.cache/matfm_live")).expanduser() / "discovery"


def run(log, args, factory):
    from .discovery_runner import _build
    cache = cache_path()
    preview = args.wbm_scope == "preview"
    tasks = {k: {"status": "queued"} for k in TASKS}

    def save():
        _save(log, dict(run=identity(log.meta), preview=preview, tasks=tasks.copy()))

    calc = None
    for key in TASKS:
        start = time.monotonic()

        def progress(message):
            tasks[key] = dict(status="running", note=message)
            save()

        progress("모델과 기준 데이터를 준비합니다.")
        try:
            if calc is None:
                calc, _ = _build(factory, args.device)
            module = import_module(f".discovery_{key}", __package__)
            task = _checked(module.run(calc, preview, cache, progress))
        except Exception as exc:
            traceback.print_exc()
            note = ("추가 계산 환경을 설치하세요. pip install '.[discovery-all]'" if isinstance(exc, ImportError) else
                    "기준 데이터를 불러오지 못했습니다. 다운로드와 캐시를 확인하세요." if isinstance(exc, OSError) else
                    "과제를 계산하지 못했습니다. 로컬 실행 기록을 확인하세요.")
            task = dict(status="failed", note=note, metrics={}, n=0)
        task["elapsed_s"] = round(time.monotonic() - start, 4)
        tasks[key] = task
        save()
        print(key, task["status"], task["metrics"], flush=True)
    return all(t["status"] == "complete" for t in tasks.values())
