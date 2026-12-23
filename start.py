"""Start Studio from the checkout. All relative paths use the project root."""
from contextlib import chdir
from pathlib import Path
import sys

from matfm_live import studio
from scripts import prepare_checkpoints

ROOT = Path(__file__).resolve().parent
EXAMPLES = {
    "chgnet": ("chgnet-0.3.0.safetensors", "chgnet-r2scan.safetensors"),
    "composition": ("periodic-pca-3.json", "periodic-pca-6.json"),
}


def prepare_missing():
    for family, names in EXAMPLES.items():
        folder = Path("checkpoints") / family
        if folder.parent.is_symlink() or folder.is_symlink():
            raise OSError(f"체크포인트 폴더에 심볼릭 링크를 사용할 수 없습니다. {folder}")
        if not all((folder / name).is_file() for name in names):
            prepare_checkpoints.main(["--only", family])


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    # Studio accepts both --flag value and --flag=value, including abbreviations.
    flags = [arg.split("=", 1)[0] for arg in args if arg.startswith("--")]
    defaults = []
    custom = False
    for key, value in (("--models", "models.json"), ("--checkpoints", "checkpoints")):
        if any(key.startswith(flag) for flag in flags):
            custom = True
        else:
            defaults.extend([key, value])

    with chdir(ROOT):
        if not custom and "-h" not in args and not any("--help".startswith(f) for f in flags):
            try:
                prepare_missing()
            except ImportError as exc:
                print(f'{exc}\n프로젝트 폴더에서 python -m pip install -e ".[all]"을 실행하세요.',
                      file=sys.stderr)
                return 1
            except OSError as exc:
                print(f"체크포인트를 준비하지 못했습니다. {exc}", file=sys.stderr)
                return 1
        return studio.main(defaults + args)


if __name__ == "__main__":
    raise SystemExit(main())
