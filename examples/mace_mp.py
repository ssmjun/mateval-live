"""ACEsuit MACE-MP-0b3 medium, fixed MIT checkpoint for ASE."""
from .public_mlips import calculator


def make_calculator(*, device="cpu"):
    return calculator(__name__, device)
