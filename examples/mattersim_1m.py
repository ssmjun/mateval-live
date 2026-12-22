"""Microsoft MatterSim v1.0.0 1M, fixed MIT checkpoint for ASE."""
from .public_mlips import calculator


def make_calculator(*, device="cpu"):
    return calculator(__name__, device)
