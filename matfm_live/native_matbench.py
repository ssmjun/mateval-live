"""Verify complete per-task JSONL logs with Matbench and write a native archive.

The optional Matbench dependency is imported only by export(). See docs/native.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile

from .matbench_runner import CLASSIFICATION, TASKS, _DATA, _WHEEL, _digest, _fetch


def _unique(fields):
    record = {}
    for key, value in fields:
        if key in record:
            raise ValueError(f"Duplicate JSON field {key!r}")
        record[key] = value
    return record


def _load_log(path):
    raw = Path(path).read_bytes()
    rows = [json.loads(s, object_pairs_hook=_unique) for s in raw.splitlines() if s.strip()]
    if not rows or not all(isinstance(e, dict) for e in rows):
        raise ValueError(f"{path}: expected a nonempty JSONL journal")
    types = [e.get("type") for e in rows]
    if (types.count("task") != 1 or types.count("summary") != 1 or
            "error" in types or types[-1] != "summary"):
        raise ValueError(f"{path}: one successful Matbench task per log is required")
    meta = rows[types.index("task")]
    name = meta.get("task")
    if name not in TASKS:
        raise ValueError(f"{path}: unsupported Matbench task {name!r}")
    unit, n, sha = TASKS[name]
    expected = dict(benchmark="matbench_v0.1", total=5, n=n, data_sha256=sha,
                    split_wheel_sha256=_WHEEL[1], unit=unit,
                    metric="ROC AUC" if name in CLASSIFICATION else "MAE")
    for k, v in expected.items():
        if meta.get(k) != v:
            raise ValueError(f"{path}: incorrect {k} for {name}")
    folds = [e for e in rows if e["type"] == "fold"]
    if [f.get("fold") for f in folds] != list(range(1, 6)):
        raise ValueError(f"{path}: need five complete ordered folds numbered 1–5")
    if sum(len(f["points"]) for f in folds) != n:
        raise ValueError(f"{name}: incomplete prediction coverage")
    params = {"model": meta["model"], "data_sha256": sha,
              "source_jsonl_sha256": hashlib.sha256(raw).hexdigest()}
    if "start" in types:
        params["model_argument"] = str(rows[types.index("start")].get("model", ""))
    return name, folds, rows[-1], params


def _same(observed, expected, field):
    if (type(observed) not in (float, int) or not math.isfinite(observed)
            or not math.isclose(observed, float(expected), rel_tol=1e-10, abs_tol=1e-12)):
        raise ValueError(f"{field}: {observed!r} does not match Matbench {expected!r}")


def _predictions(points, ids, targets, classification):
    if [p["id"] for p in points] != list(ids):
        raise ValueError("Test IDs or their order differ from the official fold")
    out = []
    for p, label in zip(points, targets, strict=True):
        _same(p.get("y"), label, p["id"] + " target")
        pred = p.get("pred")
        if type(pred) not in (int, float) or not math.isfinite(pred):
            raise ValueError(f"{p['id']}: expected finite numeric prediction")
        if classification and (type(pred) is not float or not 0 <= pred <= 1):
            raise ValueError(f"{p['id']}: expected a floating-point probability in [0, 1]")
        out.append(float(pred))
    return out


def _record_task(task, folds, summary, params):
    name = task.dataset_name
    classifier = name in CLASSIFICATION
    metric = "rocauc" if classifier else "mae"
    task.load()
    try:
        for i, fold in enumerate(folds):
            _, targets = task.get_test_data(i, include_target=True)
            preds = _predictions(fold["points"], targets.index, targets, classifier)
            task.record(i, preds, params=params)
            native = task.results[task.folds_map[i]]["scores"]
            _same(fold["score"], native[metric], f"{name} fold {i + 1} {metric}")
            if classifier:
                _same(fold["balanced_accuracy"], native["balanced_accuracy"],
                      f"{name} fold {i + 1} balanced_accuracy")
        task.validate()
        scores = task.scores
        _same(summary["score"], scores[metric]["mean"], name + " mean")
        _same(summary["std"], scores[metric]["std"], name + " std")
        if classifier:
            from matbench.leaderboard import probability_eligibility
            eligible, reason = probability_eligibility(task)
            if not eligible:
                raise ValueError(f"{name}: {reason}")
            _same(summary["balanced_accuracy"], scores["balanced_accuracy"]["mean"],
                  name + " balanced_accuracy")
        print(f"{name}: {metric} {summary['score']:.8f} ± {summary['std']:.8f}", flush=True)
    finally:
        task.unload()


def export(logs, output):
    """Export only after checking individual IDs, targets, scores and a native reload."""
    from matbench.bench import MatbenchBenchmark
    from matbench.data_ops import score_array

    # The original PyPI 0.6 release overwrites probabilities while computing AUC.
    probe = score_array([False, True, False, True], [0.1, 0.4, 0.3, 0.8], "classification")
    if not (probe["rocauc"] == 1 and probe["balanced_accuracy"] == 0.75):
        raise RuntimeError("The installed Matbench scores hard labels. See docs/native.md.")
    output = Path(output)
    if not output.name.endswith(".json.gz") or output.exists():
        raise ValueError("Choose a new .json.gz output path")
    paths = {}
    for log in logs:
        name = _load_log(log)[0]
        if name in paths:
            raise ValueError(f"Duplicate task {name}")
        paths[name] = log
    if not paths:
        raise ValueError("No Matbench logs supplied")
    mb = MatbenchBenchmark(autoload=False, subset=list(paths))
    mb.add_metadata({
        "origin": "MatEval Live, offline conversion of held-out predictions",
        "scope": "Local verification only. Training data and model provenance require separate review.",
    })
    previous = os.environ.get("MATMINER_DATA")
    try:
        for task in mb.tasks:
            name = task.dataset_name
            _, folds, summary, params = _load_log(paths[name])
            if previous:
                source = Path(previous).expanduser() / (name + ".json.gz")
            else:
                source = _fetch(_DATA + name + ".json.gz", TASKS[name][2])
            if not source.exists() or _digest(source) != TASKS[name][2]:
                raise ValueError(f"Missing or modified dataset: {source}")
            os.environ["MATMINER_DATA"] = str(source.parent.resolve())
            _record_task(task, folds, summary, params)
            del folds
    finally:
        if previous is None:
            os.environ.pop("MATMINER_DATA", None)
        else:
            os.environ["MATMINER_DATA"] = previous

    if mb.validate():
        raise ValueError("Native Matbench validation failed")
    with tempfile.TemporaryDirectory(dir=output.parent) as td:
        temp = Path(td) / "results.json.gz"
        mb.to_file(str(temp))
        restored = MatbenchBenchmark.from_file(str(temp))
        if restored.validate() or restored.scores != mb.scores:
            raise ValueError("Native archive did not round-trip")
        with temp.open("rb") as source, output.open("xb") as dest:
            shutil.copyfileobj(source, dest)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+", help="One complete Matbench task per JSONL file")
    parser.add_argument("-o", "--out", type=Path, required=True, help="New native .json.gz file")
    args = parser.parse_args(argv)
    try:
        print(export(args.logs, args.out))
    except ImportError as exc:
        parser.error(f"{exc}. Install the optional Matbench dependencies in docs/native.md.")
    except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
