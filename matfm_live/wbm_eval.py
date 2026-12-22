"""Local WBM runs following Matbench Discovery v1.4.0 (see wbm_data.UPSTREAM).

One ASE calculator per job. The optimizer only sees the unrelaxed crystal.
DFT labels and MP metadata are used after the model call for scoring.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
from contextlib import ExitStack
from pathlib import Path

from . import wbm_data
from .diagnostics import issue_fields, safe_kind
from .wbm_metrics import DiscoveryMetrics, predicted_hull, round_formation

MAX_STEPS = 500
SYMPRECS = (1e-2, 1e-5)
# These two named checkpoints use uncorrected energies in upstream cards.
RAW_PRESETS = {"examples.mace_mpa", "examples.mattersim_5m"}


def scope_settings(scope, limit=None, steps=None):
    if scope not in ("preview", "sample", "full"):
        raise ValueError("WBM 평가 범위를 확인하세요.")
    if limit is None:
        limit = wbm_data.TOTAL if scope == "full" else 3
    if steps is None:
        steps = 80 if scope == "preview" else MAX_STEPS
    if type(limit) is not int or type(steps) is not int:
        raise ValueError("물질 수와 최적화 횟수는 정수로 입력하세요.")
    if scope == "preview":
        if not (1 <= limit <= 96 and 1 <= steps <= 10000):
            raise ValueError("산화물 예제는 1~96개와 구조당 1~10,000회 평가를 지원합니다.")
    elif steps != MAX_STEPS or not (1 <= limit <= wbm_data.TOTAL and
                                   (scope == "full") == (limit == wbm_data.TOTAL)):
        raise ValueError("WBM 표본은 1~256,962개, 전체는 256,963개입니다. 최대 500스텝입니다.")
    return limit, steps


def _symmetry(structure, symprec):
    import moyopy
    from moyopy.interface import MoyoAdapter

    data = moyopy.MoyoDataset(MoyoAdapter.from_py_obj(structure), symprec=symprec,
                              angle_tolerance=None, setting=moyopy.Setting.spglib())
    return int(data.number), int(data.operations.num_operations)


def _geometry(initial, predicted, dft):
    from pymatgen.analysis.structure_matcher import StructureMatcher

    try:
        pair = StructureMatcher(stol=1.0, scale=False).get_rms_dist(predicted, dft)
        rms = float(pair[0]) if pair and math.isfinite(pair[0]) else None
    except (ValueError, ArithmeticError, RuntimeError):
        rms = None
    symmetry = []
    for tol in SYMPRECS:
        try:
            start, _ = _symmetry(initial, tol)
            ref, operations = _symmetry(dft, tol)
            group, n = _symmetry(predicted, tol)
            symmetry.append([start, ref, group, n - operations])
        except (ValueError, ArithmeticError, RuntimeError):
            symmetry.append(None)
    return rms, symmetry


class Symmetry:
    def __init__(self):
        self.n = self.changes = self.recovered = self.same = self.delta = 0
        self.inc = self.dec = self.lateral = 0

    def add(self, values):
        if values is None:
            return
        start, ref, pred, diff = values
        if not all(type(v) is int for v in values) or not all(
                1 <= v <= 230 for v in (start, ref, pred)):
            raise ValueError("Invalid space group result")
        self.n += 1
        self.changes += start != ref
        self.delta += abs(diff)
        if ref == pred:
            self.same += 1
            self.recovered += start != ref
        else:
            self.inc += diff > 0
            self.dec += diff < 0
            self.lateral += diff == 0

    def scores(self):
        n = self.n
        return dict(n_structures=n, n_symmetry_changes=self.changes,
                    symmetry_match=self.same/n if n else None,
                    symmetry_increase=self.inc/n if n else None,
                    symmetry_decrease=self.dec/n if n else None,
                    symmetry_lateral=self.lateral/n if n else None,
                    n_sym_ops_mae=self.delta/n if n else None,
                    symmetry_recovery=self.recovered/self.changes if self.changes else None,
                    symmetry_preservation=(self.same-self.recovered)/(n-self.changes)
                    if n > self.changes else None)


class Scores:
    """Accumulate the two official stability cohorts plus geometry statistics."""
    def __init__(self, compatible):
        self.compatible = compatible
        self.discovery = DiscoveryMetrics()
        self.symmetry = [Symmetry(), Symmetry()]
        self.digest = hashlib.sha256()
        self.n = self.failed = self.excluded = self.calls = self.matched = self.converged = 0
        self.auc = 0.0

    def add(self, item):
        self.n += 1
        actual = item['target'] / 1000
        self.digest.update(wbm_data.reference_bytes(
            item['id'], item['dft_formation'], actual, item['unique_prototype']))
        pred = predicted_hull(item['formation'], actual, item['dft_formation'])
        self.discovery.add(actual, pred, item['unique_prototype'])
        self.failed += bool(item.get('failure'))
        self.excluded += bool(item.get('excluded'))
        self.calls += item['steps']
        self.matched += item['rms'] is not None
        self.auc += item['auc'] or 0
        self.converged += bool(item['converged'])
        for group, row in zip(self.symmetry, item.get('symmetry', [None, None]), strict=True):
            group.add(row)

    def report(self):
        if not self.n:
            raise ValueError("No WBM results")
        digest = self.digest.hexdigest()
        if self.n == wbm_data.TOTAL and digest != wbm_data.FULL_REFERENCE_SHA256:
            raise ValueError("WBM ID 또는 정답 불일치")
        groups = self.discovery.summary() if self.compatible else {}
        metrics = dict(rmsd_auc=self.auc/self.n if self.matched else None,
                       n_converged=self.converged, matched=self.matched,
                       convergence=self.converged/self.n, failed=self.failed, excluded=self.excluded)
        if groups:
            for key, score in groups["full_test_set"].items():
                if key in ("MAE", "RMSE") and score is not None:
                    score *= 1000
                metrics[key.lower()] = score
        return dict(n=self.n, calls=self.calls, metrics=metrics, reference_sha256=digest,
                    energy_compatible=self.compatible, discovery=groups,
                    symmetry={key: group.scores() for key, group in
                              zip(('symprec=1e-2','symprec=1e-5'), self.symmetry, strict=True)})


def _material(row, ref, calc, convention, compat, protocol, capture, emit):
    from ase import Atoms
    from ase.filters import ExpCellFilter, FrechetCellFilter
    from ase.optimize import FIRE
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    initial = Atoms(numbers=row["numbers"], positions=row["positions"], cell=row["cell"], pbc=True)
    atoms = initial.copy()
    mid = row["id"]
    result = dict(id=mid, name=row['formula'], target=1000*ref['hull'],
                  dft_formation=ref['formation'], unique_prototype=ref['unique_prototype'],
                  formation=None, hull=None, mae=None, auc=None, rms=None, steps=0,
                  energy=None, fmax=None, converged=None)
    emit("crystal", id=mid, name=row["formula"], symbols=atoms.get_chemical_symbols() if capture else [],
         energy_convention=convention)
    step = '최적화'
    try:
        atoms.calc = calc
        cell = (ExpCellFilter if protocol['cell_filter']=='ExpCellFilter' else FrechetCellFilter)(atoms)
        with FIRE(cell, logfile=None) as opt:
            for converged in opt.irun(fmax=protocol['fmax'], steps=MAX_STEPS):
                n = opt.get_number_of_steps()
                result['steps'] = n + 1
                if not capture and not converged and n < MAX_STEPS:
                    continue
                total = float(atoms.get_potential_energy())
                fmax = float(opt.optimizable.gradient_norm(opt.optimizable.get_gradient()))
                if not math.isfinite(total) or not math.isfinite(fmax):
                    raise ValueError('Non-finite prediction')
                energy = total / len(atoms)
                if capture:
                    live = None
                    if convention == 'mp2020':
                        live = 1000 * (energy - ref['element_ref_per_atom'] - ref['hull_reference'])
                    emit("frame", id=mid, step=n+1, cell=atoms.cell.array.tolist(),
                         xyz=atoms.positions.tolist(), energy=energy, fmax=fmax, hull=live)
        step = '최종 구조 변환'
        predicted = AseAtomsAdaptor.get_structure(atoms.copy())
    except (MemoryError, OSError, ImportError):
        raise
    except Exception as exc:
        # Keep the exception message, which may contain local paths, out of exports.
        result['failure'] = f"{step} · {safe_kind(type(exc).__name__)}"
        result.update(issue_fields(exc))
        return result, None

    result.update(converged=bool(converged), energy=energy, fmax=fmax, n_steps=n)
    dft = Structure.from_dict(ref['structure'])
    if capture:
        result['reference'] = dict(cell=dft.lattice.matrix.tolist(), xyz=dft.cart_coords.tolist(),
                                   symbols=[s.specie.symbol for s in dft])
    if convention is not None:
        corrected = total
        if convention == 'mp_raw':
            from pymatgen.entries.computed_entries import ComputedStructureEntry
            entry = ComputedStructureEntry.from_dict(ref['entry'])
            # Use WBM run metadata but replace the DFT energy and geometry, and
            # clear original adjustments just as the official artifact writer does.
            entry._energy, entry._structure = total, predicted
            processed = compat.process_entry(entry, clean=True)
            if processed is None:
                result['failure'] = 'MP2020 보정 거부'
                return result, None
            corrected = float(processed.energy)
        formation = round_formation((corrected-ref['element_ref_total'])/ref['n_atoms'])
        result['formation'] = formation
        hull = predicted_hull(formation, ref['hull'], ref['formation'])
        if hull is None:
            result['excluded'] = True
        else:
            result.update(hull=1000*hull, mae=abs(1000*hull-result['target']))
    rms, symmetry = _geometry(initial, predicted, dft)
    result.update(rms=rms, symmetry=symmetry, auc=max(0., 1-rms/.05) if rms is not None else 0.)
    geo = dict(material_id=mid, structure=predicted.as_dict(verbosity=0),
               energy=total, converged=bool(converged), n_steps=n)
    return result, geo


def run(emit, factory, device, scope, limit, model='', output=None):
    from .discovery_runner import _build
    from moyopy.interface import MoyoAdapter  # noqa: F401 -- check dependency before downloading
    scope_settings(scope, limit)
    mattersim = model == 'examples.mattersim_5m'
    protocol = dict(optimizer="FIRE", cell_filter="ExpCellFilter" if mattersim else "FrechetCellFilter",
                    fmax=.02 if mattersim else .05, max_steps=MAX_STEPS)
    capture = limit if limit <= 96 else 3
    emit('task', task='WBM', model=model or 'CHGNet 0.3.0', scope=scope, total=limit,
         steps=MAX_STEPS, capture=capture, protocol=protocol, dataset=wbm_data.provenance(limit))
    emit('phase', stage='model')
    calc, convention = _build(factory, device)
    if model in RAW_PRESETS and convention is None:
        convention = 'mp_raw'
    compat = None
    if convention == 'mp_raw':
        from pymatgen.entries.compatibility import MaterialsProject2020Compatibility
        compat = MaterialsProject2020Compatibility(strict_anions="require_bound")
    scores = Scores(convention is not None)
    with ExitStack() as stack:
        writer = structs = None
        if output is not None:
            if convention:
                writer = csv.writer(stack.enter_context(gzip.open(
                    Path(output)/'wbm-discovery.csv.gz','wt',encoding='utf8',newline='')))
                writer.writerow(['material_id','e_form_per_atom'])
            structs = stack.enter_context(gzip.open(
                Path(output)/'wbm-geo-opt.jsonl.gz','wt',encoding='utf8',compresslevel=4))
        def progress(filename):
            emit("phase", stage="dataset", file=filename)
        def transfer(filename, received, total, verifying=False):
            emit("phase", stage="dataset", file=filename, received=received,
                 file_size=total, verifying=verifying)
        for i, (row, ref) in enumerate(wbm_data.iter_wbm(limit, progress=progress, transfer=transfer)):
            if i == 0:
                emit('phase', stage='relax', convention=convention, inputs=row['source'], labels=ref['source'])
            item, geometry = _material(row, ref, calc, convention, compat, protocol, i<capture, emit)
            scores.add(item)
            if writer:
                writer.writerow([item['id'],item['formation']])
            if structs and geometry:
                structs.write(json.dumps(geometry, separators=(',',':'), allow_nan=False)+'\n')
            emit('result', **item)
    if scores.n != limit:
        raise ValueError("Incomplete WBM iteration")
    full = scores.report()
    v = full['metrics']
    emit('summary', n=limit, auc=v['rmsd_auc'], f1=v.get('f1'), mae=v.get('mae'),
         n_converged=v['n_converged'], audit=full)
