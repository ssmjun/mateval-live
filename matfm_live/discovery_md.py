"""DynaMat v1.0 NVT rollouts with paired distribution diagnostics."""
import math
from time import monotonic

from .discovery_phonons import reference

CU = "bulkCu_1000K_Kapil"
SYSTEMS = ("CsSnI3_500K_Ivor_VASP", "TiSe2_400K_Ivor_VASP", "bulkAg_600K_Kapil",
           "bulkAu_1500K_Kapil", CU, "bulkLiMgAlZnSn_600K_J_Schmidt_VASP",
           "bulkLiMgAlZnSn_900K_J_Schmidt_VASP", "bulkMoS2_300K_NO-VdW_J.Kioseoglou_VASP")


DYNAMAT = ("2026-06-29-dynamat-v1.0-reference-trajectories.h5",
           72655123, "9a2c5bb1147ae909ba2ad953a3d5bc6d")


def _initial(path, key, length):
    import h5py
    import numpy as np
    from ase import Atoms, units
    with h5py.File(path, "r") as data:
        group = data[key]
        if not np.allclose(group["cell"][:length], group["cell"][0], atol=1e-7):
            raise ValueError("기준 궤적의 셀 크기가 일정해야 합니다.")
        if group.attrs["dt_fs"] != 1:
            raise ValueError("1 fs 간격의 기준 궤적이 필요합니다.")
        pos = (group["positions"][:length] if "positions" in group else
               group["positions_scaled"][:length].astype(float) / 100_000)
        atoms = Atoms(numbers=group["atomic_numbers"][:], pbc=group["pbc"][:],
                      positions=pos[0], cell=group["cell"][0])
        pres = None
        if "stress" in group:
            pres = -group["stress"][:length, :3].mean(axis=1) / units.GPa
        return atoms, float(group.attrs["temperature_kelvin"]), pos, pres


def _rollout(atoms, key, calculator, target, steps, progress):
    import numpy as np
    from ase import units
    from ase.constraints import FixCom
    from ase.md.nose_hoover_chain import NoseHooverChainNVT
    from ase.md.nvtberendsen import NVTBerendsen
    from ase.md.velocitydistribution import Stationary, thermalize_momenta

    atoms = atoms.copy()
    atoms.calc = calculator
    thermalize_momenta(atoms, temperature_K=target, rng=np.random.default_rng(0))
    Stationary(atoms)
    atoms.set_constraint(FixCom())
    if key.startswith("bulkMoS2"):
        dyn = NVTBerendsen(atoms, units.fs, temperature_K=target, taut=units.fs)
    else:
        dyn = NoseHooverChainNVT(atoms, units.fs, temperature_K=target,
                                 tdamp=40 * units.fs / (np.pi * np.sqrt(2)), tchain=1)
    pos, temp, pres = [], [], []
    stress = "stress" in calculator.implemented_properties
    for _ in dyn.irun(steps):
        pos.append(atoms.positions.copy())
        temp.append(atoms.get_temperature())
        if stress:
            pres.append(-atoms.get_stress()[:3].mean() / units.GPa)
        if not math.isfinite(temp[-1]) or (stress and not math.isfinite(pres[-1])):
            raise ValueError("온도 또는 압력 계산값이 유한하지 않습니다.")
        if dyn.nsteps % (20 if steps == 100 else 500) == 0:
            progress(f"{key} NVT {dyn.nsteps}/{steps}")
    return np.asarray(pos), np.asarray(temp), np.asarray(pres) if stress else None


def _distributions(atoms, positions):
    import numpy as np
    from ase.data import covalent_radii
    from ase.geometry import find_mic, get_distances, minkowski_reduce

    cell, pbc = atoms.cell.array, atoms.pbc
    radius = np.linalg.norm(minkowski_reduce(cell, pbc)[0], axis=1).min() / 2
    cov = covalent_radii[atoms.numbers]
    cutoff = np.minimum(radius, 1.25 * (cov[:, None] + cov[None, :]))
    edges = np.linspace(0, radius, 501)
    rdf, adf = np.zeros(500), np.zeros(180)
    pairs = np.triu_indices(len(atoms), k=1)
    for frame in positions:
        vectors, distances = get_distances(frame, cell=cell, pbc=pbc)
        rdf += np.histogram(distances[pairs], bins=edges)[0]
        angles = []
        for vec, dist, lim in zip(vectors, distances, cutoff):
            mask = (dist > 0) & (dist <= lim)
            unit = vec[mask] / dist[mask, None]
            cos = (unit @ unit.T)[np.triu_indices(len(unit), k=1)]
            angles.extend(np.degrees(np.arccos(np.clip(cos, -1, 1))))
        adf += np.histogram(angles, bins=180, range=(0, 180))[0]
    if adf.sum() == 0:
        raise ValueError("결합각을 계산할 수 없습니다.")
    rdf /= len(positions) * len(atoms)**2 / (2 * atoms.get_volume()) * (4*np.pi/3) * np.diff(edges**3)
    shifts = np.diff(positions, axis=0)
    delta = np.empty_like(shifts)
    for i in range(0, len(shifts), 128):
        chunk = shifts[i:i+128]
        delta[i:i+128] = find_mic(chunk.reshape(-1, 3), cell, pbc)[0].reshape(chunk.shape)
    unwrapped = np.concatenate([np.zeros_like(positions[:1]), delta]).cumsum(axis=0)
    velocity = np.gradient(unwrapped, axis=0)
    power = np.abs(np.fft.rfft(velocity * np.hanning(len(positions))[:, None, None], axis=0))**2
    total = power.sum(axis=0)
    power /= np.where(total > 0, total, 1)
    spectrum = power.sum(axis=(1, 2))
    spectrum[[0, -1]] /= 2
    return rdf, adf, spectrum


def _errors(reference_data, predicted):
    import numpy as np
    from scipy.stats import wasserstein_distance as w1
    from scipy.integrate import trapezoid
    (r, a, v), (rp, ap, vp) = reference_data, predicted

    def ratio(diff, scale):
        return 100 * min(1., float(diff / scale)) if scale > 0 else 100.

    rdf = ratio(trapezoid(abs(r - rp)), trapezoid(abs(r - 1)))
    x = np.arange(len(a)) + 0.5
    adf = ratio(w1(x, x, a, ap), w1(x, x, a, np.sin(np.radians(x))))
    stop = np.searchsorted(v.cumsum(), v.sum()*0.999) + 1
    freq = np.arange(stop)
    v, vp = v[:stop], vp[:stop]
    mean = np.average(freq, weights=v)
    sigma = np.sqrt(np.average((freq - mean)**2, weights=v))
    vdos = ratio(w1(freq, freq, v, vp), sigma) if vp.sum() else 100.
    return dict(rdf_error=rdf, adf_error=adf, vdos_error=vdos)


def _one(key, path, calculator, steps, progress):
    from ase.build import bulk
    from scipy.stats import wasserstein_distance
    if path is None:
        atoms, target, pos_ref, pres_ref = bulk("Cu", cubic=True).repeat((2, 2, 2)), 1000., None, None
    else:
        atoms, target, pos_ref, pres_ref = _initial(path, key, steps + 1)
    start = monotonic()
    pos, temp, pressure = _rollout(atoms, key, calculator, target, steps, progress)
    elapsed = monotonic() - start
    row = dict(id=key if path else "Cu", run_time_sec=elapsed, temperature_k=float(temp.mean()))
    if pressure is not None:
        row["pressure_gpa"] = float(pressure.mean())
    if pos_ref is not None:
        size = len(pos_ref)
        window = slice(min(1000, (size - 1)//4), size)
        progress(f"{key} 거리, 각도, 진동 분포 비교")
        row.update(_errors(_distributions(atoms, pos_ref[window]), _distributions(atoms, pos[window])))
        if pressure is not None and pres_ref is not None:
            a, b = pres_ref[window], pressure[window]
            row.update(pressure_mae=float(abs(a.mean() - b.mean())),
                       pressure_score=float(.292112 / (.292112 + wasserstein_distance(a, b))))
    return row


def _summary(rows, preview):
    if not rows:
        return {}
    keys = set.intersection(*(set(row) for row in rows)) - {"id"}
    summary = {k: sum(r[k] for r in rows) / len(rows) for k in sorted(keys)}
    elapsed = sum(r["run_time_sec"] for r in rows)
    summary["run_time_sec"] = elapsed
    if not preview and len(rows) == len(SYSTEMS) and "pressure_score" in keys:
        speed = min(1., max(0., math.log(55000 / elapsed) / math.log(55000 / 800)))
        summary["cmds"] = (.3 * (1 - summary["vdos_error"] / 100) +
                           .2 * (1 - summary["adf_error"] / 100) +
                           .3 * summary["pressure_score"] + .2 * speed)
    return summary


def run(calculator, preview, cache, progress):
    progress("DynaMat 기준 궤적 확인")
    rows, errors = [], []
    systems = [CU] if preview else SYSTEMS
    try:
        path = reference(cache, *DYNAMAT)
    except (OSError, ValueError) as exc:
        if not preview:
            raise
        path = None
        errors.append(dict(id="DynaMat", error=str(exc)[:220]))
    for key in systems:
        try:
            rows.append(_one(key, path, calculator, 100 if preview else 20_000, progress))
        except ImportError:
            raise
        except Exception as exc:
            errors.append(dict(id=key, error=str(exc)[:220]))
    metrics = _summary(rows, preview)
    if path is None:
        note = "DynaMat 기준 궤적을 가져오지 못해 구리 예제의 모델 계산값만 표시합니다."
    elif preview:
        note = "구리 NVT 100단계 예제입니다. CMDS는 8개 시스템을 모두 비교한 경우에만 표시합니다."
    else:
        note = "시스템별 NVT 20 ps를 계산합니다. CMDS에는 이 장비의 실행 시간이 반영됩니다."
        if "cmds" not in metrics:
            errors.append(dict(id="CMDS", error="전체 궤적과 압력 비교가 필요합니다."))
    return dict(status="partial" if errors else "complete", n=len(rows), total=len(systems),
                metrics=metrics, rows=rows, errors=errors, note=note)
