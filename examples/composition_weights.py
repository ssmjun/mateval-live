"""A data-only element embedding and a fresh supervised readout on each fold."""
from functools import partial
import json
from pathlib import Path

_FORMAT = "element-embedding-v1"
_LIMIT = 1_048_576


def export_periodic_pca(dimensions: int) -> bytes:
    """Fit on the periodic table only. The result contains no Matbench data."""
    import numpy as np
    from pymatgen.core import Element
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    descriptors = [[e.Z, e.row, e.group, *(e.block == b for b in "spdf")]
                   for e in (Element.from_Z(z) for z in range(1, 119))]
    scaled = StandardScaler().fit_transform(np.asarray(descriptors, dtype=float))
    vectors = PCA(n_components=dimensions, svd_solver="full").fit_transform(scaled)
    obj = {"format": _FORMAT, "vectors": np.round(vectors, 10).tolist()}
    return (json.dumps(obj, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _read(checkpoint):
    import numpy as np

    path = Path(checkpoint)
    if path.suffix.lower() != ".json":
        raise ValueError("Expected a JSON element embedding")
    with path.open("rb") as stream:
        raw = stream.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise ValueError("Element embedding must fit in 1 MiB")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or obj.get("format") != _FORMAT or set(obj) != {"format", "vectors"}:
        raise ValueError(f"Expected {_FORMAT}")
    rows = obj["vectors"]
    if (not isinstance(rows, list) or len(rows) != 118 or not isinstance(rows[0], list)
            or not 1 <= len(rows[0]) <= 64 or
            any(not isinstance(row, list) or len(row) != len(rows[0]) or
                any(type(v) not in (int, float) or not abs(v) <= 1e6 for v in row)
                for row in rows)):
        raise ValueError("Expected 118 element vectors of 1..64 finite numbers with |x| <= 1e6")
    return np.asarray(rows, dtype=float)


def _encode(samples, *, vectors):
    """Pool element vectors by atomic fraction, retaining mean and spread."""
    import numpy as np
    from pymatgen.core import Composition

    width = vectors.shape[1]
    out = np.empty((len(samples), 2 * width))
    for i, sample in enumerate(samples):
        comp = Composition(sample) if isinstance(sample, str) else sample.composition
        fractions = comp.element_composition.fractional_composition
        matrix = vectors[[el.Z - 1 for el in fractions]]
        weights = np.fromiter(fractions.values(), dtype=float)
        average = weights @ matrix
        out[i, :width] = average
        out[i, width:] = np.sqrt(weights @ ((matrix - average) ** 2))
    return out


def make_model(task: str, *, checkpoint: Path, device: str):
    """A new estimator per fold. Only the selected element vectors are frozen."""
    from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor

    from matfm_live.matbench_runner import CLASSIFICATION, TASKS

    if device != "cpu":
        raise ValueError("The example ExtraTrees readout runs on CPU only")
    if task not in TASKS:
        raise ValueError(f"Unknown Matbench task: {task}")
    estimator = ExtraTreesClassifier if task in CLASSIFICATION else ExtraTreesRegressor
    readout = estimator(n_estimators=32, max_depth=16, random_state=42, n_jobs=1)
    vectors = _read(checkpoint)
    readout.feature_method = f"Element vectors ({vectors.shape[1]}D) · mean and standard deviation"
    readout.head_method = type(readout).__name__
    readout.build_frozen_encoder = lambda: partial(_encode, vectors=vectors)
    return readout
