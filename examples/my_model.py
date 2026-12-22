"""Runnable template. Replace only the factories for capabilities you support."""
from matfm_live.matbench_runner import baseline


def make_regressor():
    # Called once per training fold. Returns fit(X, y) and predict(X).
    return baseline().set_params(extratreesregressor__n_estimators=32)


def make_classifier():
    # Called once per training fold. Returns fit(X, y) and predict_proba(X).
    return baseline(classification=True)


def make_calculator():
    # Called once per WBM run. Import the MLIP only if needed.
    import torch
    from chgnet.model.dynamics import CHGNetCalculator

    torch.set_num_threads(1)

    # For an MLIP without verified MP2020 energies, return the calculator alone.
    return CHGNetCalculator(use_device="cpu"), "mp2020"
