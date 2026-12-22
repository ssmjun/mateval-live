"""Fixed MIT-weight presets. Verify the exact bytes before either SDK loads a model."""
from contextlib import contextmanager
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

from matfm_live.registry import snapshot

# SHA-256 of the Microsoft pretrained_models download and ACEsuit release assets
# resolved by mattersim 1.2.5 and mace-torch 0.3.17. Never accept a caller's URL.
CHECKPOINTS = {
    "examples.mattersim_1m": (
        "mattersim-v1.0.0-1M.pth",
        "28b0b0b0f13efefee06b47ea4c9105a26bd3e2c8396da193430da96b3b49a8be",
    ),
    "examples.mattersim_5m": (
        "mattersim-v1.0.0-5M.pth",
        "e3df9fa708725e3d453140646c7d1838324b347a3d1214cf1440522146f872b5",
    ),
    "examples.mace_mp": (
        "medium-0b3",
        "2f2be696351ac9e94fbe01cdfb6f017679acdbd2db7645209ef55fec9826b012",
    ),
    "examples.mace_mpa": (
        "medium-mpa-0",
        "75428afe3a1d7d8062e19bcaabd5c433623cabf308242ec9fb493e38604fb638",
    ),
}


@contextmanager
def _verified(path, name, expected):
    # SDKs may deserialize Python objects. Use the hashed private copy even
    # when the SDK cache is replaced during model construction.
    with snapshot(path, name) as (private, digest):
        if digest != expected:
            raise ValueError(f"{name}: unexpected checkpoint SHA-256. Check the SDK cache at {path}")
        yield str(private)


def _mattersim_path(name, expected):
    from mattersim.utils.download_utils import download_checkpoint

    cache = Path.home() / ".local" / "mattersim" / "pretrained_models"
    target = cache / name
    if not target.exists():
        # MatterSim otherwise writes into the final cache path while downloading.
        cache.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cache) as temp:
            download_checkpoint(name, save_folder=temp)
            source = Path(temp) / name
            with source.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"{name}: unexpected download SHA-256")
            try:
                target.hardlink_to(source)
            except FileExistsError:
                pass
    return target


def calculator(module, device):
    """Return a bare ASE calculator. These presets do not assert MP2020 compatibility."""
    name, expected = CHECKPOINTS[module]
    if module.startswith("examples.mattersim_"):
        from mattersim.forcefield import MatterSimCalculator

        with _verified(_mattersim_path(name, expected), name, expected) as file:
            return MatterSimCalculator(load_path=file, device=device, compute_stress=True)

    from mace.calculators import mace_mp
    from mace.calculators.foundations_models import download_mace_mp_checkpoint

    with _verified(download_mace_mp_checkpoint(name), name, expected) as file:
        return mace_mp(model=file, device=device, default_dtype="float64")
