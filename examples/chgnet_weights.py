"""CHGNet 0.3.0 state dictionaries in the Safetensors format.

The network definition comes from the installed, pinned CHGNet package.
Only tensor values come from the selected checkpoint.
"""
from pathlib import Path

_LIMIT = 8 * 1024 * 1024


def _stock():
    from chgnet.model.model import CHGNet

    return CHGNet.load(model_name="0.3.0", use_device="cpu", verbose=False)


def export_stock() -> bytes:
    """Export the bundled 0.3.0 state, without optimizer state or Python objects."""
    from safetensors.torch import save

    return save({k: v.detach().cpu().contiguous() for k, v in _stock().state_dict().items()})


def make_calculator(*, checkpoint: Path, device: str):
    """Load strictly. Only the exact bundled state inherits its energy reference."""
    import torch
    from chgnet.model.dynamics import CHGNetCalculator
    from safetensors.torch import load

    if device not in {"cpu", "cuda"} or (device == "cuda" and not torch.cuda.is_available()):
        raise ValueError(f"Unavailable CHGNet device: {device}")
    if device == "cpu":
        torch.set_num_threads(1)

    path = Path(checkpoint)
    if path.suffix.lower() != ".safetensors":
        raise ValueError("Expected a .safetensors CHGNet 0.3.0 state dictionary")
    with path.open("rb") as stream:
        raw = stream.read(_LIMIT + 1)
    if not 0 < len(raw) <= _LIMIT:
        raise ValueError("Expected CHGNet 0.3.0 weights of at most 8 MiB")
    weights = load(raw)
    model = _stock()
    expected = model.state_dict()
    if weights.keys() != expected.keys():
        raise ValueError("Tensor names do not match the CHGNet 0.3.0 architecture")
    for name, x in weights.items():
        ref = expected[name]
        if x.shape != ref.shape or x.dtype != ref.dtype or not torch.isfinite(x).all():
            raise ValueError(f"Invalid CHGNet 0.3.0 weight: {name}")

    is_stock = all(torch.equal(x, expected[name]) for name, x in weights.items())
    model.load_state_dict(weights, strict=True)
    model.eval()
    calc = CHGNetCalculator(model=model, use_device=device)
    return (calc, "mp2020") if is_stock else calc
