"""FIRE relaxations on a 96-oxide WBM preview. See docs/wbm.md for data credits."""
import gzip
import json
import math
from pathlib import Path
from statistics import fmean

DATA = Path(__file__).with_name("data")


def _load(name):
    with gzip.open(DATA / f"wbm_{name}.json.gz", "rt", encoding="utf-8") as handle:
        return json.load(handle)


def _build(factory, device):
    if factory is None:
        import torch
        from chgnet.model.dynamics import CHGNetCalculator

        if device == "cpu":
            torch.set_num_threads(1)
        return CHGNetCalculator(use_device=device), "mp2020"

    result = factory()
    calc, convention = result if isinstance(result, tuple) else (result, None)
    if convention not in (None, "mp2020", "mp_raw"):
        raise ValueError("Use an ASE calculator alone or a pair with 'mp2020' or 'mp_raw'.")
    return calc, convention


def _relax(atoms, calc, steps):
    """Exactly one request for total energy, forces and stress per emitted frame."""
    import numpy as np
    from ase.calculators.calculator import all_changes
    from ase.calculators.singlepoint import SinglePointCalculator
    from ase.filters import FrechetCellFilter
    from ase.optimize import FIRE

    filtered = FrechetCellFilter(atoms)
    props = ("energy", "forces", "stress")
    with FIRE(filtered, logfile=None) as opt:
        for step in range(1, steps + 1):
            # FIRE and the filter can ask twice. Replay one frozen evaluation to both.
            atoms.calc = None
            calc.reset()
            calc.calculate(atoms, properties=list(props), system_changes=list(all_changes))
            missing = set(props).difference(calc.results)
            if missing:
                raise ValueError(f"ASE calculate() must return energy, forces and stress. Missing {sorted(missing)}")
            atoms.calc = SinglePointCalculator(atoms, **{k: calc.results[k] for k in props})
            energy = float(atoms.get_potential_energy()) / len(atoms)
            fmax = float(np.linalg.norm(filtered.get_forces(), axis=1).max())
            if not (math.isfinite(energy) and math.isfinite(fmax)):
                raise ValueError(f"Non-finite energy or force at evaluation {step}")
            yield step, energy, fmax
            if step < steps:
                opt.step()


def _score(atoms, ref, hull, fmax):
    from pymatgen.analysis.structure_matcher import StructureMatcher
    from pymatgen.core import Structure

    dft = Structure.from_dict(ref["structure"])
    pred = Structure(atoms.cell.array, atoms.get_chemical_symbols(), atoms.positions,
                     coords_are_cartesian=True)
    match = StructureMatcher(stol=1.0, scale=False).get_rms_dist(pred, dft)
    rms = float(match[0]) if match is not None else None
    auc = max(0.0, 1.0 - rms / 0.05) if rms is not None else 0.0
    target = 1000 * ref["hull"]
    return dict(target=target, hull=hull, auc=auc, rms=rms, converged=fmax <= 0.05,
                mae=abs(hull - target) if hull is not None else None,
                reference=dict(cell=dft.lattice.matrix.tolist(), xyz=dft.cart_coords.tolist(),
                               symbols=[s.specie.symbol for s in dft]))


def _summary(results):
    auc = fmean(x["auc"] for x in results)
    mae = f1 = None
    if all(x["hull"] is not None for x in results):
        mae = fmean(x["mae"] for x in results)
        actual = {i for i, x in enumerate(results) if x["target"] <= 0}
        predicted = {i for i, x in enumerate(results) if x["hull"] <= 0}
        denom = len(actual) + len(predicted)
        if denom:
            f1 = 2 * len(actual & predicted) / denom
    return dict(auc=auc, mae=mae, f1=f1, n=len(results),
                n_converged=sum(x["converged"] for x in results))


def run(emit, factory=None, limit=3, steps=80, device="cpu"):
    """Custom zero-argument factory returns an ASE calculator or (calc, 'mp2020')."""
    inputs = _load("inputs")
    if not 1 <= limit <= len(inputs) or steps < 1:
        raise ValueError(f"Expected limit in 1..{len(inputs)} and steps >= 1")
    from ase import Atoms

    name = "CHGNet 0.3.0" if factory is None else getattr(factory, "__name__", type(factory).__name__)
    emit("task", task="WBM", total=limit, steps=steps, model=name, scope="preview")
    emit("phase", stage="model")
    calc, convention = _build(factory, device)
    emit("phase", stage="relax", convention=convention)
    refs = _load("references")
    results = []
    for row in inputs[:limit]:
        mid = row["id"]
        atoms = Atoms(numbers=row["numbers"], positions=row["positions"], cell=row["cell"], pbc=True)
        emit("crystal", id=mid, name=row["formula"], symbols=atoms.get_chemical_symbols(),
             energy_convention=convention)
        ref = refs[mid]
        for step, energy, fmax in _relax(atoms, calc, steps):
            # The comparison uses a fixed DFT hull. It never drives the optimizer.
            hull = None
            if convention == "mp2020":
                form = energy - ref["element_ref_per_atom"]
                hull = 1000 * (form - ref["hull_reference"])
            emit("frame", id=mid, step=step, cell=atoms.cell.array.tolist(),
                 xyz=atoms.positions.tolist(), energy=energy, fmax=fmax, hull=hull)
        result = _score(atoms, ref, hull, fmax)
        results.append(result)
        emit("result", id=mid, **result)
    emit("summary", **_summary(results))
