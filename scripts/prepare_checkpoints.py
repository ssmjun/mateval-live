"""Prepare private, data-only examples from the installed model and the periodic table."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

# Support running "python scripts/prepare_checkpoints.py" from the repository.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _write(path: Path, raw: bytes):
    """Publish only a completed file, without overwriting an existing checkpoint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile(dir=path.parent, prefix=".preparing-", delete=False)
    try:
        with tmp:
            tmp.write(raw)
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            print("Already present, left unchanged:", path)
        else:
            print("Ready:", path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("checkpoints"))
    parser.add_argument("--only", choices=("composition", "chgnet"))
    parser.add_argument("--include-legacy", action="store_true",
                        help="Also export deprecated CHGNet 0.2.0 for reproducibility")
    args = parser.parse_args(argv)
    if args.only in (None, "composition"):
        from examples.composition_weights import export_periodic_pca

        for width in (3, 6):
            _write(args.out / "composition" / f"periodic-pca-{width}.json", export_periodic_pca(width))
    if args.only in (None, "chgnet"):
        from examples.chgnet_weights import export_stock

        versions = ["r2scan", "0.3.0"]
        if args.include_legacy:
            versions.insert(0, "0.2.0")
        for version in versions:
            _write(args.out / "chgnet" / f"chgnet-{version}.safetensors", export_stock(version))


if __name__ == "__main__":
    main()
