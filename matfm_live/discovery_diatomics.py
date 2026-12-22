"""Homonuclear dissociation curves on the Matbench Discovery PBE grid."""
import gzip
import json
import math
from pathlib import Path


def _dataset(preview):
    with gzip.open(Path(__file__).with_name("data") / "diatomic_pbe.json.gz") as stream:
        pbe = json.load(stream)
    keys = ("H", "O", "Si") if preview else sorted(set(pbe) - {"Po", "At", "Rn", "Fr", "Ra"})
    return {key: pbe[key] for key in keys}


def _curve(calculator, symbol, distances, energies):
    import numpy as np
    from ase import Atoms

    x, y = np.array(distances), np.array(energies)
    start = np.flatnonzero(y <= y[-1] + 5)[0]
    x, y = x[start:], y[start:]
    grid = [x[0]]
    for a, b in zip(x, x[1:]):
        grid.extend(np.linspace(a, b, 1 + math.ceil((b - a) / 0.2))[1:])
    pair = Atoms([symbol, symbol], cell=[50] * 3, pbc=True, calculator=calculator)
    predicted = []
    for r in grid:
        pair.positions[:] = [[25 - r / 2, 25, 25], [25 + r / 2, 25, 25]]
        predicted.append(pair.get_potential_energy())
    if not np.isfinite(predicted).all():
        raise ValueError("계산한 에너지에 유한하지 않은 값이 있습니다.")
    sample = np.linspace(x[0], x[-1], 200)
    delta = np.interp(sample, grid, predicted) - np.interp(sample, x, y)
    return float(np.abs(delta - delta[-1]).mean())


def run(calculator, preview, cache, progress):
    dataset = _dataset(preview)
    rows, errors = [], []
    for index, (symbol, curve) in enumerate(dataset.items(), 1):
        progress(f"{symbol}₂ 에너지 곡선 {index}/{len(dataset)}")
        try:
            error = _curve(calculator, symbol, *curve)
        except ImportError:
            raise
        except Exception as exc:
            errors.append({"id": symbol, "error": str(exc)[:220]})
        else:
            rows.append({"id": symbol, "curve_mae_ev": error})
    metrics = {}
    if rows:
        metrics["curve_mae_ev"] = sum(row["curve_mae_ev"] for row in rows) / len(rows)
    return dict(status="partial" if errors else "complete", n=len(rows), total=len(dataset),
                rows=rows, errors=errors, metrics=metrics,
                note="원자 간 거리에 따른 에너지 곡선을 PBE 기준과 비교합니다. 계산 가능한 분자의 평균입니다.")
