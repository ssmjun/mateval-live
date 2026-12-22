"""Safetensors state dictionaries for models bundled with CHGNet.

The network definition comes from the installed, pinned CHGNet package.
The optional chgnet_version metadata selects an allowed architecture.
It never establishes compatibility with a benchmark's energy reference.
"""
from pathlib import Path

_LIMIT = 8 * 1024 * 1024
_DEFAULT = "0.3.0"
_VERSIONS = {_DEFAULT, "r2scan", "0.2.0"}


def _stock(version: str):
    from chgnet.model.model import CHGNet

    if version not in _VERSIONS:
        raise ValueError("Unsupported CHGNet architecture in chgnet_version")
    return CHGNet.load(model_name=version, use_device="cpu", verbose=False)


def export_stock(version: str = _DEFAULT) -> bytes:
    """Export a bundled state without optimizer state or Python objects."""
    from safetensors.torch import save

    state = _stock(version).state_dict()
    return save({k: v.detach().cpu().contiguous() for k, v in state.items()},
                metadata={"chgnet_version": version})


def make_calculator(*, checkpoint: Path, device: str):
    """Only the exact bundled 0.3.0 state inherits the MP2020 reference."""
    import torch
    from chgnet.model.dynamics import CHGNetCalculator
    from safetensors import safe_open

    if device not in {"cpu", "cuda"} or (device == "cuda" and not torch.cuda.is_available()):
        raise ValueError(f"Unavailable CHGNet device: {device}")
    if device == "cpu":
        torch.set_num_threads(1)

    path = Path(checkpoint)
    if path.suffix.lower() != ".safetensors":
        raise ValueError("Expected a .safetensors CHGNet state dictionary")
    if not 0 < path.stat().st_size <= _LIMIT:
        raise ValueError("Expected CHGNet weights of at most 8 MiB")
    with safe_open(str(path), framework="pt", device="cpu") as source:
        # Earlier exports and custom 0.3.0 fine-tunes have no metadata.
        version = (source.metadata() or {}).get("chgnet_version", _DEFAULT)
        model = _stock(version)
        expected = model.state_dict()
        if set(source.keys()) != expected.keys():
            raise ValueError(f"Tensor names do not match the CHGNet {version} architecture")
        weights = {}
        mp2020 = version == _DEFAULT
        for name, ref in expected.items():
            x = source.get_tensor(name)
            if x.shape != ref.shape or x.dtype != ref.dtype or not torch.isfinite(x).all():
                raise ValueError(f"Invalid CHGNet {version} weight: {name}")
            mp2020 = mp2020 and torch.equal(x, ref)
            weights[name] = x
        model.load_state_dict(weights, strict=True)
    model.eval()
    calc = CHGNetCalculator(model=model, use_device=device)
    return (calc, "mp2020") if mp2020 else calc
