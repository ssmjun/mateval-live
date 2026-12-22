"""WBM stability scoring for row-aligned input, using eV/atom throughout.

Implements the conventions of janosh/matbench-discovery at
d7c6d09395f2267aaf447d645d45e7b22e1b6508, in matbench_discovery/{discovery,
wbm,metrics/discovery}.py. The caller pairs each ID once, including failures.
Model files and submitted metrics stay separate from the official evaluator.
"""
from array import array
import math

ENERGY_SCALE = 1_000_000
MAX_E_FORM_ERROR = 5.0


def round_formation(value: float) -> float:
    """Use the same micro-eV grid as write_discovery_artifacts' pandas.round(6)."""
    return round(float(value) * ENERGY_SCALE) / ENERGY_SCALE


def predicted_hull(e_form_pred: float | None, each_true: float,
                   e_form_dft: float) -> float | None:
    """Distance to the fixed DFT hull, masking invalid formation-energy predictions.

    Apply the outlier test to the submitted value, *before* quantization. For
    new relaxations pass round_formation(raw) as the official artifact writer
    does. Do not round previously submitted predictions before this call.
    """
    if not math.isfinite(each_true) or not math.isfinite(e_form_dft):
        raise ValueError("Non-finite WBM reference energy")
    if e_form_pred is None or not math.isfinite(e_form_pred):
        return None
    if abs(float(e_form_pred) - float(e_form_dft)) > MAX_E_FORM_ERROR:
        return None
    # Subtract in integer micro-eV so a threshold tie cannot drift above zero.
    pred, truth, dft = (round(float(v) * ENERGY_SCALE)
                        for v in (e_form_pred, each_true, e_form_dft))
    return (pred + truth - dft) / ENERGY_SCALE


def _ratio(n, d):
    return n / d if d else None


def _metrics(actual, predicted, *, scorable):
    import numpy as np

    # Missing predictions count as unstable for classification. Regression
    # uses only measured pairs, so its denominator differs from classification.
    positive, chosen = actual <= 0, predicted <= 0
    tp, fp = int((positive & chosen).sum()), int((~positive & chosen).sum())
    fn, tn = int((positive & ~chosen).sum()), int((~positive & ~chosen).sum())
    valid = np.isfinite(predicted)
    n = len(actual)
    out = dict(TP=tp, FP=fp, TN=tn, FN=fn, missing_preds=n - int(valid.sum()),
               F1=None, DAF=None, Precision=None, Recall=None, Accuracy=None,
               MAE=None, RMSE=None, R2=None)
    if not scorable or not n:
        return out
    precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
    out.update(Precision=precision, Recall=recall, Accuracy=(tp + tn) / n)
    if precision is not None and recall is not None:
        out["DAF"] = precision / ((tp + fn) / n)
        out["F1"] = (2 * precision * recall / (precision + recall)
                     if precision + recall else 0.0)
    if valid.any():
        y = actual[valid]
        errors = y - predicted[valid]
        squares = errors ** 2
        out.update(MAE=float(np.abs(errors).mean()), RMSE=float(squares.mean() ** .5))
        if len(y) > 1:
            # sklearn r2_score(force_finite=True), including constant targets.
            sse = float(squares.sum())
            sst = float(((y - y.mean()) ** 2).sum())
            out["R2"] = 1 - sse / sst if sst else float(sse == 0)
    return out


class DiscoveryMetrics:
    """Keep only paired energies and a prototype flag (17 bytes per structure)."""

    def __init__(self):
        self._actual = array("d")
        self._predicted = array("d")
        self._unique = bytearray()

    def add(self, each_true: float, each_pred: float | None, unique_prototype=False):
        """Record one pre-aligned WBM row. A missing prediction is still a row."""
        if not math.isfinite(each_true):
            raise ValueError("Missing WBM reference hull distance")
        if unique_prototype not in (True, False):
            raise ValueError("Missing WBM unique_prototype flag")
        pred = each_pred if each_pred is not None and math.isfinite(each_pred) else math.nan
        self._actual.append(each_true)
        self._predicted.append(pred)
        self._unique.append(int(unique_prototype))

    def summary(self):
        """Return both subsets with JSON null for undefined metrics.

        The official CLI refuses runs with no usable predictions. Keep their
        audit counts for Studio but withhold all scores for such runs.
        """
        import numpy as np

        actual = np.frombuffer(self._actual, dtype=np.float64)
        predicted = np.frombuffer(self._predicted, dtype=np.float64)
        unique = np.frombuffer(self._unique, dtype=np.bool_)
        scorable = np.isfinite(predicted).any()
        return {
            "full_test_set": _metrics(actual, predicted, scorable=scorable),
            "unique_prototypes": _metrics(actual[unique], predicted[unique], scorable=scorable),
        }
