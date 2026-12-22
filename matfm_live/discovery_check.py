"""Preflight full Discovery inputs without constructing a model or starting a run."""
from importlib import import_module
from importlib.metadata import version
from urllib.error import HTTPError

from . import discovery_diatomics as dimers
from . import discovery_md as md
from . import discovery_phonons as ph
from . import wbm_data as wbm
from .discovery_extra import cache_path


def _environment():
    # Import the actual entry points, including binary extensions. A package
    # name alone doesn't establish that the installed wheels work together.
    for module in ("moyopy.interface", "pymatgen.core", "h5py", "phono3py",
                   "phonopy", "pandas", "scipy.stats", "ase.md.nose_hoover_chain"):
        import_module(module)
    from ase.md.velocitydistribution import thermalize_momenta  # noqa: F401
    for name, pin in (("moyopy", "0.22.0"), ("phono3py", "3.31.1"), ("phonopy", "3.5.1")):
        if version(name) != pin:
            raise ValueError(f"{name} {pin} 버전이 필요합니다. 현재 버전은 {version(name)}입니다.")


def _trajectory(cache, offline):
    path = ph.reference(cache, *md.DYNAMAT, offline=offline)
    for key in md.SYSTEMS:
        _, _, pos, stress = md._initial(path, key, 2)
        if len(pos) != 2 or stress is None or len(stress) != 2:
            raise ValueError(f"{key} 기준 좌표 또는 압력을 확인하세요.")


def _curves():
    if len(dimers._dataset(False)) != 87:
        raise ValueError("이원자 분자 기준 곡선의 수를 확인하세요.")


def check_server(*, offline=False):
    root, cache = wbm._cache(None), cache_path()
    print("로컬 파일만 확인합니다." if offline else "없는 기준 파일은 내려받아 저장합니다. 기본 파일은 총 약 333 MB입니다.")
    print(f"WBM  {root}\n추가 과제  {cache}", flush=True)
    checks = [
        ("계산 환경", _environment),
        ("WBM 기준 에너지", lambda: wbm._summary(root, None, offline)),
        ("WBM 초기 구조", lambda: wbm._resolve(root, "wbm_initial_atoms", ("wbm_initial_structures",), None, offline)),
        ("WBM 최적화 구조", lambda: wbm._get(root, "wbm_computed_structure_entries", None, offline)),
        ("원소 기준값", lambda: wbm._get(root, "mp_elemental_ref_entries", None, offline)),
        ("이원자 분자 87종", _curves),
        ("DynaMat 기준 궤적 8개", lambda: _trajectory(cache, offline)),
        ("PhononDB 구조와 열전도도 103개", lambda: ph._references(cache, offline=offline)),
    ]
    failed = []
    for label, check in checks:
        print(f"{label}  ", end="", flush=True)
        try:
            check()
        except FileNotFoundError as exc:
            issue = f"파일 없음  {exc}"
        except HTTPError as exc:
            issue = f"다운로드 실패  HTTP {exc.code}"
        except ImportError as exc:
            issue = f"패키지 확인 필요  {exc}"
        except Exception as exc:
            issue = f"{type(exc).__name__}  {str(exc)[:180]}"
        else:
            print("확인 완료")
            continue
        print(issue)
        failed.append(label)
    if failed:
        print(f"{len(failed)}개 항목을 확인하지 못했습니다.")
        if "계산 환경" in failed:
            print('모델을 실행할 환경에서 python -m pip install -e ".[discovery-all]" 명령으로 설치하세요.')
        if offline:
            print("누락된 파일은 인터넷 연결 후 --offline 없이 다시 실행해 받으세요.")
        return 1
    print("기준 데이터와 계산 환경 확인 완료. 모델, GPU, 수렴 여부는 실제 실행에서 확인하세요.")
    return 0
