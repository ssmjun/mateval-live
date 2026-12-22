"""Offline replay of official-protocol WBM stability and geometry records.

The full run must reproduce the pinned digest of every reference row. A sample
is checked against its own recorded digest and never asserted to be full WBM.
No dataset, checkpoint, calculator or GPU is loaded during replay.
"""
from __future__ import annotations

import math
import re

from . import wbm_data
from .wbm_eval import MAX_STEPS, RAW_PRESETS, Scores, scope_settings
from .wbm_metrics import predicted_hull, round_formation


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _same(value, expected):
    if isinstance(expected, dict):
        return (isinstance(value, dict) and value.keys() == expected.keys()
                and all(_same(value[k], v) for k, v in expected.items()))
    if type(expected) is float:
        return _number(value) and math.isclose(value, expected, abs_tol=1e-12, rel_tol=1e-11)
    return type(value) is type(expected) and value == expected


def _coordinates(data, size):
    for key, n in (("cell", 3), ("xyz", size)):
        rows = data[key]
        _require(isinstance(rows, list) and len(rows) == n and all(
            isinstance(r, list) and len(r) == 3 and all(map(_number, r)) for r in rows
        ), "WBM 구조 좌표 누락 또는 오류")


def _validate_result(row, crystal, frames, convention, threshold):
    mid = crystal["id"]
    _require(row["type"] == "result" and row["id"] == mid and row["name"] == crystal["name"],
             "WBM 결과 순서 불일치")
    symbols = crystal["symbols"]
    captured = bool(symbols)
    calls = row["steps"]
    failed = "failure" in row
    _require(type(calls) is int and 0 <= calls <= MAX_STEPS + 1, "WBM 평가 횟수 오류")
    _require(type(row["unique_prototype"]) is bool and _number(row["target"])
             and _number(row["dft_formation"])
             and row["target"] == 1000 * round_formation(row["target"] / 1000)
             and row["dft_formation"] == round_formation(row["dft_formation"]),
             "WBM DFT 기준값 또는 구조 원형 누락")
    if failed:
        _require(isinstance(row["failure"], str) and row["failure"].strip()
                 and all(row[k] is None for k in ("formation", "hull", "mae", "rms", "auc"))
                 and "symmetry" not in row and "excluded" not in row, "WBM 계산 실패 기록 오류")
        if row["converged"] is None:
            # A calculation can fail between the ASE request and the emitted frame.
            _require(row["energy"] is None and row["fmax"] is None
                     and (not captured or len(frames) <= calls <= len(frames) + 1)
                     and "n_steps" not in row and "reference" not in row, "WBM 중단 시점 오류")
            return
        _require(convention == "mp_raw", "WBM 보정 실패 기록 오류")
    _require(_number(row["energy"]) and _number(row["fmax"]) and row["fmax"] >= 0
             and type(row["n_steps"]) is int and 0 <= row["n_steps"] == calls - 1
             and row["converged"] is (row["fmax"] < threshold)
             and (row["converged"] or row["n_steps"] == MAX_STEPS), "WBM 최적화 종료 조건 오류")
    if captured:
        _require(len(frames) == calls and frames[-1]["energy"] == row["energy"]
                 and frames[-1]["fmax"] == row["fmax"], "WBM 최종 프레임 오류")
        ref = row["reference"]
        _require(sorted(ref["symbols"]) == sorted(symbols), "WBM DFT 원소 불일치")
        _coordinates(ref, len(symbols))
    else:
        _require("reference" not in row, "WBM 캡처 범위 오류")
    if failed:
        return
    rms = row["rms"]
    _require(rms is None or (_number(rms) and rms >= 0), "WBM RMSD 오류")
    _require(_same(row["auc"], max(1. - rms / .05, 0.) if rms is not None else 0.),
             "WBM RMSD AUC 불일치")
    _require(isinstance(row["symmetry"], list) and len(row["symmetry"]) == 2,
             "WBM 대칭성 기록 누락")
    formation = row["formation"]
    if convention is None:
        _require(formation is None, "WBM 에너지 기준 미확인")
    else:
        _require(_number(formation) and formation == round_formation(formation),
                 "WBM 형성 에너지 오류")
    target = row["target"]
    pred = predicted_hull(formation, target / 1000, row["dft_formation"])
    hull = None if pred is None else 1000 * pred
    _require(row.get("excluded", False) is (formation is not None and pred is None)
             and row["hull"] == hull and (hull is None or _number(row["hull"]))
             and _same(row["mae"], None if hull is None else abs(hull - target)),
             "WBM 안정성 판정 또는 에너지 오차 불일치")
    if captured and convention == "mp2020":
        # Frames are unrounded. Formation energies are submitted to 1 μeV.
        end = 1000 * (formation - row["dft_formation"]) + target
        _require(abs(frames[-1]["hull"] - end) <= .00050001, "WBM 최종 형성 에너지 불일치")


def _check(events, task, summary):
    scope, total, steps = task["scope"], task["total"], task["steps"]
    _require(task["task"] == "WBM" and scope in ("sample", "full"), "WBM 범위 오류")
    scope_settings(scope, total, steps)
    capture = total if total <= 96 else 3
    matter = task["model"] == "examples.mattersim_5m"
    threshold = .02 if matter else .05
    protocol = dict(optimizer="FIRE", cell_filter="ExpCellFilter" if matter else "FrechetCellFilter",
                    fmax=threshold, max_steps=MAX_STEPS)
    _require(task["protocol"] == protocol and task["capture"] == capture
             and task["dataset"] == wbm_data.provenance(total), "WBM 프로토콜 또는 데이터 버전 불일치")
    events = iter(events)
    event = next(events)
    for kind in ("queued", "start"):
        if event["type"] == kind:
            _require(event["model"] == task["model"] and event["task"] == "WBM"
                     and event["limit"] == total and event["steps"] == steps
                     and event.get("wbm_scope", scope) == scope, "WBM 실행 설정 불일치")
            event = next(events)
    _require(event == task and event["type"] == "task", "WBM 시작 기록 불일치")
    model = next(events)
    _require(model["type"] == "phase" and model["stage"] == "model", "WBM 모델 준비 기록 오류")
    phase = next(events)
    while phase["type"] == "phase" and phase["stage"] == "dataset":
        phase = next(events)
    _require(phase["type"] == "phase" and phase["stage"] == "relax"
             and phase["inputs"] in ("wbm_initial_atoms", "wbm_initial_structures")
             and phase["labels"] in ("wbm_summary", "official_parity"), "WBM 입력 출처 누락")
    convention = phase["convention"]
    _require(convention in (None, "mp2020", "mp_raw")
             and (task["model"] not in RAW_PRESETS or convention == "mp_raw")
             and (task["model"] not in ("chgnet", "both") or convention == "mp2020"),
             "WBM 에너지 기준 오류")
    scores = Scores(convention is not None)
    previous = (0, 0)
    for index in range(total):
        crystal = next(events)
        _require(crystal["type"] == "crystal" and crystal["energy_convention"] == convention,
                 "WBM 결정 기록 누락 또는 에너지 기준 변경")
        match = re.fullmatch(r"wbm-([1-5])-([1-9][0-9]*)", crystal["id"])
        order = tuple(map(int, match.groups())) if match else ()
        _require(order > previous, "WBM ID 중복 또는 순서 오류")
        previous = order
        symbols = crystal["symbols"]
        _require(isinstance(symbols, list) and bool(symbols) == (index < capture)
                 and all(isinstance(s, str) and s for s in symbols), "WBM 캡처 원소 오류")
        frames = []
        event = next(events)
        while event["type"] == "frame":
            _require(symbols and event["id"] == crystal["id"] and type(event["step"]) is int
                     and event["step"] == len(frames) + 1 <= MAX_STEPS + 1
                     and (not frames or frames[-1]["fmax"] >= threshold),
                     "WBM 프레임 순서 불일치")
            _coordinates(event, len(symbols))
            _require(_number(event["energy"]) and _number(event["fmax"]) and event["fmax"] >= 0,
                     "WBM 프레임 에너지 또는 힘 오류")
            if convention == "mp2020":
                _require(_number(event["hull"]) and (not frames or math.isclose(
                    event["hull"] - frames[0]["hull"],
                    1000 * (event["energy"] - frames[0]["energy"]),
                    abs_tol=1e-7, rel_tol=1e-11)), "WBM 프레임 기준선 오류")
            else:
                _require(event["hull"] is None, "WBM 미보정 프레임 오류")
            frames.append(event)
            event = next(events)
        _validate_result(event, crystal, frames, convention, threshold)
        scores.add(event)
    _require(next(events) == summary and summary["type"] == "summary" and not any(True for _ in events),
             "WBM 종료 기록 불일치")
    _require(scores.failed < total, "모든 WBM 물질 계산 실패")
    report = scores.report()
    metrics = report["metrics"]
    _require(_same(summary["audit"], report) and summary["n"] == total
             and summary["n_converged"] == metrics["n_converged"]
             and all(_same(summary[k], metrics.get(metric))
                     for k, metric in (("auc", "rmsd_auc"), ("f1", "f1"), ("mae", "mae"))),
             "WBM 재산출 점수 또는 기준 데이터 불일치")
    return dict(status="complete", scope="wbm_" + scope, kind="discovery", unit="meV/atom",
                primary="f1" if scores.compatible else "rmsd_auc", steps=steps, **report)


def audit_wbm(events, task, summary):
    """Fail closed on a truncated, malformed, or inconsistent journal."""
    try:
        return _check(events, task, summary)
    except (AttributeError, IndexError, KeyError, OverflowError, StopIteration, TypeError) as exc:
        raise ValueError("WBM 실행 기록 누락 또는 형식 오류") from exc
