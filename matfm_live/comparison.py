"""Read-only comparison of two completed Studio jobs with identical evaluation inputs."""
from contextlib import contextmanager
from dataclasses import dataclass
import heapq
from itertools import chain
import json
import math
import os
from pathlib import Path
import re
import stat

from . import audit
from .matbench_runner import CLASSIFICATION, TASKS
from .wbm_audit import _coordinates, audit_wbm

_INVALID = "저장된 점수와 평가 기록을 검증할 수 없습니다."
_MISMATCH = "평가 데이터, 물질 목록 또는 평가 조건이 달라 비교할 수 없습니다."
_COMPLETE = "같은 과제를 끝낸 실행 두 개를 선택하세요."
_METRICS = ("mae", "rocauc", "f1", "convergence", "rmse", "rmsd_auc",
            "accuracy", "balanced_accuracy", "elapsed_s")
_IDENTITY = ("scope", "n", "unit", "steps", "data_sha256", "split_sha256", "reference_sha256")
_BAD_RECORD = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
               ArithmeticError, ImportError, RecursionError)
_ID = re.compile(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{12}")


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


class _Unavailable(ValueError):
    """Comparison messages suitable for the local Studio UI."""


def _require(ok, reason=_INVALID):
    if not ok:
        raise _Unavailable(reason)


@dataclass
class _Current:
    id: str
    report: dict
    points: dict
    metrics: dict
    settings: tuple


@contextmanager
def _artifact(root, run, name):
    """Open a regular file relative to a registered run, never following links."""
    flags = os.O_RDONLY | os.O_NOFOLLOW
    root_fd = os.open(root, flags | os.O_DIRECTORY)
    try:
        folder = os.open(run, flags | os.O_DIRECTORY, dir_fd=root_fd)
    finally:
        os.close(root_fd)
    try:
        with os.fdopen(os.open(name, flags | os.O_NONBLOCK, dir_fd=folder), "rb") as stream:
            info = os.fstat(stream.fileno())
            _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
            if name == "scores.json":
                _require(info.st_size <= 12_000_000)
            yield stream
    finally:
        os.close(folder)


def _saved(root, history, run, task, primary):
    _require(_ID.fullmatch(run) and history.get(run, {}).get("status") == "complete", _COMPLETE)
    with _artifact(root, run, "scores.json") as stream:
        reports = json.load(stream)
    jobs = [k for k, v in reports.items() if v.get("task") == task]
    allowed = ("discovery",) if task == "WBM" else ("matbench", task)
    _require(len(jobs) == 1 and jobs[0] in allowed, _COMPLETE)
    saved = reports[jobs[0]]
    _require(saved.get("status") == "complete", _COMPLETE)
    _require(_number(saved["metrics"].get(primary)), "비교할 최종 점수가 없습니다.")
    fields = (*_IDENTITY, "task", "metrics", "device", "checkpoint_sha256")
    return jobs[0], {key: saved.get(key) for key in fields}


def _replay(root, run, job, saved, point, structures=None):
    """Re-audit the journal. The full WBM auditor consumes a one-pass iterator."""
    task = saved["task"]
    start, summary, relax = {}, {}, {}

    def rows(stream):
        for line in stream:
            row = json.loads(line)
            kind = row["type"]
            _require(line.endswith(b"\n") and row["job"] == job
                     and not summary and kind not in ("skip", "error"))
            if kind == "start":
                _require(not start and row["task"] == task)
                start.update(row)
            elif kind == "phase" and row.get("stage") == "relax":
                _require(not relax)
                relax.update(row)
            elif structures is not None and task == "WBM" and kind == "crystal" and row["symbols"]:
                # A maximum of 96 capture slots, with the latest frame replacing each prior one.
                _require(len(structures) < 96)
                symbols = row["symbols"]
                _require(isinstance(symbols, list) and all(isinstance(v, str) for v in symbols))
                structures[row["id"]] = {"symbols": symbols}
            elif structures is not None and task == "WBM" and kind == "frame":
                structures[row["id"]].update(cell=row["cell"], xyz=row["xyz"])
            elif kind == "summary":
                summary.update(row)
            elif kind == "result" and task == "WBM":
                point(row["id"], None, row["target"], row["hull"])
            yield row

    with _artifact(root, run, job + ".jsonl") as stream:
        records = rows(stream)
        prefix = []
        for row in records:
            prefix.append(row)
            if row["type"] == "task":
                break
            _require(len(prefix) <= 2 and row["type"] in ("queued", "start"))
        header = prefix[-1]
        _require(header["type"] == "task" and header["task"] == task)
        if task == "WBM" and header.get("scope") in ("sample", "full"):
            # rows() populates summary as the auditor reads the terminal record.
            checked = audit_wbm(chain(prefix, records), header, summary)
        else:
            events = prefix + list(records)
            _require(summary and sum(e["type"] == "task" for e in events) == 1)
            if task == "WBM":
                _require(header.get("scope") == "preview", _MISMATCH)
                checked = audit.discovery(events, header, summary)
                # Early preview journals recorded the convention on every crystal only.
                _require(checked["energy_compatible"] and
                         (not relax or relax.get("convention") == "mp2020"), _MISMATCH)
                relax["convention"] = "mp2020"
            else:
                checked = audit.matbench(events, header, summary)
                seen = set()
                for fold in (e for e in events if e["type"] == "fold"):
                    for p in fold["points"]:
                        _require(p["id"] not in seen)
                        seen.add(p["id"])
                        point(p["id"], fold["fold"], p["y"], p["pred"])

    for key in _IDENTITY:
        _require(checked.get(key) == saved.get(key))
    for key in ("device", "checkpoint_sha256"):
        _require(start.get(key) == saved[key])
    metrics = checked["metrics"]
    _require(all(audit.close(saved["metrics"][k], v) for k, v in metrics.items()))
    if "t" in start and "t" in summary:
        elapsed = round(summary["t"] - start["t"], 4)
        if _number(elapsed) and elapsed >= 0:
            metrics = dict(metrics, elapsed_s=elapsed)
    settings = (header.get("dataset"), header.get("protocol"), relax.get("inputs"),
                relax.get("labels"), relax.get("convention"))
    return metrics, settings


def _comparison(root, subject, reference, job, old, primary):
    saved, points, metrics = subject.report, subject.points, subject.metrics
    task = saved["task"]
    for key in _IDENTITY:
        _require(old.get(key) == saved.get(key), _MISMATCH)
    counts = dict(fixed=0, regressed=0, improved=0, worsened=0)
    heaps = {key: [] for key in counts}
    paired = 0

    def match(mid, fold, target, baseline):
        nonlocal paired
        _require(mid in points, _MISMATCH)
        group, label, current = points[mid]
        _require((group, label) == (fold, target), _MISMATCH)
        # WBM missing predictions count as unstable for F1 but are omitted from MAE.
        # Do not silently compare MAEs computed over different sets of valid rows.
        _require((current is None) == (baseline is None), "유효한 예측이 있는 물질 목록이 다릅니다.")
        if baseline is None:
            return
        paired += 1
        delta = abs(current - target) - abs(baseline - target)
        _require(_number(delta))
        changes = []
        if delta:
            changes.append("improved" if delta < 0 else "worsened")
        if task == "WBM" or task in CLASSIFICATION:
            threshold = 0 if task == "WBM" else .5
            if (current <= threshold) != (baseline <= threshold):
                changes.append("fixed" if (current <= threshold) == (target <= threshold) else "regressed")
        for change in changes:
            counts[change] += 1
            heap = heaps[change]
            entry = (abs(delta), mid, fold, target, current, baseline, delta)
            if len(heap) < 5:
                heapq.heappush(heap, entry)
            else:
                heapq.heappushpop(heap, entry)

    structures = {}
    previous, protocol = _replay(root, reference, job, old, match, structures)
    _require(subject.settings == protocol and len(points) == old["n"] and paired > 0, _MISMATCH)
    if saved["device"] != old["device"]:
        previous.pop("elapsed_s", None)
    deltas = {k: dict(current=metrics[k], baseline=previous[k], delta=metrics[k]-previous[k])
              for k in _METRICS if _number(metrics.get(k)) and _number(previous.get(k))}
    examples = {key: [dict(id=mid, fold=fold, target=y, current=c, baseline=b, delta=d)
                      for _, mid, fold, y, c, b, d in sorted(heap, reverse=True)]
                for key, heap in heaps.items()}
    shown = {row["id"] for group in examples.values() for row in group}
    structures = {k: frame for k, frame in structures.items() if k in shown}
    for frame in structures.values():
        _coordinates(frame, len(frame["symbols"]))
    return dict(current_id=subject.id, baseline_id=reference, task=task, n=len(points),
                structures=structures,
                unit=saved["unit"], primary=primary, paired=paired, missing=len(points)-paired,
                metrics=deltas, examples=examples, **counts)


def _candidates(root, history, current, baseline, task, primary):
    if baseline not in ("previous", "best"):
        yield baseline, *_saved(root, history, baseline, task, primary)
        return

    def order(key):
        # Studio uses random suffixes for runs submitted within the same second.
        return key[:15], str(history[key].get("submitted", "")), key

    # Rank saved summaries first. Replay expensive journals only until a valid pair is found.
    ranked = []
    for key in sorted(history, key=order, reverse=True):
        if order(key) >= order(current):
            continue
        try:
            job, saved = _saved(root, history, key, task, primary)
        except _BAD_RECORD:
            continue
        if baseline == "previous":
            yield key, job, saved
        else:
            ranked.append((key, job, saved))
    yield from sorted(ranked, key=lambda x: x[2]["metrics"][primary], reverse=primary == "rocauc")


def compare_runs(root: Path, history: dict, current_id: str, baseline: str, task: str) -> dict:
    """Automatic selection considers earlier compatible runs, newest first on ties."""
    if (not all(type(v) is str for v in (current_id, baseline, task)) or current_id == baseline
            or (task != "WBM" and task not in TASKS)):
        raise ValueError(_COMPLETE)
    primary = "rocauc" if task in CLASSIFICATION else "mae"
    try:
        job, saved = _saved(root, history, current_id, task, primary)
        points = {}

        def collect(mid, fold, target, pred):
            _require(mid not in points)
            points[mid] = (fold, target, pred)

        metrics, settings = _replay(root, current_id, job, saved, collect)
        _require(len(points) == saved["n"])
        subject = _Current(current_id, saved, points, metrics, settings)

        for key, job, old in _candidates(root, history, current_id, baseline, task, primary):
            try:
                return _comparison(root, subject, key, job, old, primary)
            except _BAD_RECORD:
                if baseline not in ("previous", "best"):
                    raise
    except _Unavailable as exc:
        raise ValueError(str(exc)) from exc
    except _BAD_RECORD as exc:
        raise ValueError(_INVALID) from exc
    raise ValueError("조건이 같은 이전 완료 기록이 없습니다.")
