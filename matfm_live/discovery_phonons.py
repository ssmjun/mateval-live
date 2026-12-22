"""Finite-displacement thermal transport for the Discovery selection."""
import gzip
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen


STRUCTURES = ("2024-11-09-phononDB-PBE-103-structures.extxyz",
              52179965, "0b149802835e260aa3ab0c7e3c88625b")
CONDUCTIVITY = ("2024-11-09-kappas-phononDB-PBE-noNAC.json.gz",
                68221426, "e9a0addbe4d0c163fd66736e40f0408a")


def reference(cache, name, file_id, md5, *, offline=False):
    """Download immutable reference data once. Verify cached data on each use."""
    path = Path(cache) / name

    def check(file):
        with file.open("rb") as stream:
            if hashlib.file_digest(stream, "md5").hexdigest() != md5:
                raise ValueError(f"{name} 기준 파일의 체크섬이 다릅니다.")

    if path.exists():
        check(path)
        return path
    if offline:
        raise FileNotFoundError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        stream = urlopen(f"https://ndownloader.figshare.com/files/{file_id}", timeout=120)
    except (URLError, TimeoutError):
        stream = urlopen(f"https://figshare.com/files/{file_id}", timeout=120)
    with stream as response:
        with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            pending = Path(tmp.name)
            try:
                while chunk := response.read(1 << 20):
                    if tmp.tell() + len(chunk) > 4 * 1024**3:
                        raise ValueError("기준 파일의 크기가 제한을 초과했습니다.")
                    tmp.write(chunk)
                tmp.close()
                check(pending)
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)
    return path


def _references(cache, *, offline=False):
    import pandas as pd
    from ase.io import read

    path = reference(cache, *STRUCTURES, offline=offline)
    kappa = reference(cache, *CONDUCTIVITY, offline=offline)
    structures = read(path, index=":", format="extxyz")
    with gzip.open(kappa) as f:
        df = pd.read_json(f).set_index("material_id", verify_integrity=True)
    ids = [s.info["material_id"] for s in structures]
    if len(set(ids)) != 103 or len(ids) != 103 or set(df.index) != set(ids):
        raise ValueError("PhononDB 구조와 기준 열전도도 ID가 일치하지 않습니다.")
    return [(s, _average(df.at[mid, "kappa_tot_avg"])) for mid, s in zip(ids, structures)]


def _average(kappa):
    import numpy as np
    values = np.asarray(kappa, dtype=float).ravel()
    if len(values) not in (1, 3, 6) or not np.isfinite(values).all():
        raise ValueError("열전도도 값의 형태나 범위를 확인하세요.")
    return float(values[:3].mean())


def _sample():
    from ase.build import bulk
    atoms = bulk("MgO", "rocksalt", a=4.212)
    atoms.info.update(material_id="mp-1265", fc3_supercell=[2]*3,
                      fc2_supercell=[2]*3, q_point_mesh=[4]*3)
    return [(atoms, 47.9311)]


def _conductivity(atoms, calculator, progress):
    import numpy as np
    from ase import Atoms
    from phono3py import Phono3py
    from phonopy.structure.atoms import PhonopyAtoms

    unit = PhonopyAtoms(symbols=atoms.get_chemical_symbols(),
                        positions=atoms.positions, cell=atoms.cell.array)
    info = atoms.info
    ph = Phono3py(unit, supercell_matrix=info["fc3_supercell"],
                  phonon_supercell_matrix=info["fc2_supercell"], primitive_matrix="auto")
    ph.mesh_numbers = np.asarray(info["q_point_mesh"], dtype=int).tolist()
    ph.generate_displacements(distance=0.03)

    def forces(cells, size, label):
        result = np.zeros((len(cells), size, 3))
        for idx, cell in enumerate(cells):
            if cell is None:
                continue
            if not idx % 25:
                progress(f"{label} 변위 {idx+1}/{len(cells)}")
            displaced = Atoms(cell.symbols, cell=cell.cell, positions=cell.positions,
                              pbc=True, calculator=calculator)
            result[idx] = displaced.get_forces()
            if not np.isfinite(result[idx]).all():
                raise ValueError("원자에 작용하는 힘이 유한하지 않습니다.")
        return result

    ph.phonon_forces = forces(ph.phonon_supercells_with_displacements, len(ph.phonon_supercell), "FC2")
    ph.produce_fc2(symmetrize_fc2=True)
    ph.init_phph_interaction()
    ph.run_phonon_solver()
    frequencies = ph.get_phonon_data()[0]
    if not np.isfinite(frequencies).all() or frequencies.min() < -0.01:
        raise ValueError("허수 진동수 또는 유효하지 않은 진동수가 나타났습니다.")
    ph.forces = forces(ph.supercells_with_displacements, len(ph.supercell), "FC3")
    ph.produce_fc3(symmetrize_fc3r=True)
    ph.init_phph_interaction()
    ph.run_thermal_conductivity(temperatures=[300], is_isotope=True,
                                transport_type="MS-SMM19", boundary_mfp=1e6)
    result = ph.thermal_conductivity.get_extra_kappa_output()
    return _average(result["kappa_TOT_RTA"][0])


def run(calculator, preview, cache, progress):
    progress("300 K 격자 열전도도 기준값 준비")
    systems = _sample() if preview else _references(cache)
    rows, errors = [], []
    for index, (atoms, dft) in enumerate(systems, 1):
        mid = atoms.info["material_id"]
        progress(f"{mid} 열전도도 {index}/{len(systems)}")
        try:
            model = _conductivity(atoms, calculator, progress)
            if model < 0 or dft <= 0:
                raise ValueError("열전도도 값을 비교할 수 없습니다.")
            srd = 2 * (model - dft) / (model + dft)
            rows.append(dict(id=mid, kappa_model=model, kappa_dft=dft, kappa_srd=srd,
                             kappa_abs_srd=abs(srd)))
        except ImportError:
            raise
        except Exception as exc:
            errors.append(dict(id=mid, error=str(exc)[:220]))
    metrics = {}
    if rows:
        for key in ("kappa_model", "kappa_dft", "kappa_srd", "kappa_abs_srd"):
            metrics[key] = sum(row[key] for row in rows) / len(rows)
    return dict(status="partial" if errors else "complete", n=len(rows), total=len(systems),
                metrics=metrics, rows=rows, errors=errors,
                note=("MgO 예시 구조와 축소한 격자로 계산한 300 K 열전도도입니다." if preview else
                      "PhononDB 기준 구조에서 계산한 300 K 열전도도입니다. 비교할 수 있는 시료만 평균에 포함합니다."))
