"""Use a single CHGNet state for WBM, timing and frozen Matbench probes.

The Matbench runner supplies inputs only to the fixed, sample-local transform.
A new standardizer and linear model are fitted on each official train fold.
"""
from .chgnet_weights import make_calculator
from matfm_live.matbench_runner import CLASSIFICATION


def make_model(task, *, checkpoint, device):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression, Ridge
    from matfm_live.audit import catalog

    classification = task in CLASSIFICATION
    by_formula = catalog()[task]['input_type'] == 'composition'
    head = LogisticRegression(max_iter=2000, random_state=42) if classification else Ridge(alpha=1.)
    probe = make_pipeline(StandardScaler(), head)
    probe.feature_method = "CHGNet element mean" if by_formula else "CHGNet crystal_fea"
    probe.head_method = type(head).__name__

    def frozen_batches():
        import numpy as np
        import torch
        from pymatgen.core import Composition, Element

        result = make_calculator(checkpoint=checkpoint, device=device)
        calc = result[0] if isinstance(result, tuple) else result
        encoder = calc.model.eval()
        if by_formula:
            # The embedding in this architecture uses Z - 1 as the row index.
            weights = encoder.atom_embedding.embedding.weight.detach().cpu().numpy()

            def encode(batch):
                rows = []
                for formula in batch:
                    ratios = Composition(formula).fractional_composition.get_el_amt_dict()
                    rows.append(sum(weights[Element(symbol).Z-1] * f for symbol, f in ratios.items()))
                return np.stack(rows)
        else:
            def encode(batch):
                with torch.no_grad():
                    pred = encoder.predict_structure(batch, task='e', return_crystal_feas=True,
                                                     batch_size=8)
                return np.stack([x['crystal_fea'] for x in ([pred] if isinstance(pred, dict) else pred)])
        return encode

    probe.build_frozen_encoder = frozen_batches
    return probe
