"""Small Matbench v0.1 adapter. Inputs are raw formulas or pymatgen Structures."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

# Read *only* the official split JSON from the pinned PyPI wheel. No wheel execution.
_WHEEL = (
    "https://files.pythonhosted.org/packages/14/3c/45bd8b7bc2614dd1cb0780b47050ed6ac8a6786b91e8efe841c8ad56e3f3/matbench-0.6-py3-none-any.whl",
    "90b131032c3c2afe37c57b8891efefca05efe2d14296ae1f22445f7ddfb14c01",
)
_DATA = "https://ml.materialsproject.org/projects/"
# task -> (unit, sample count, matminer SHA-256)
TASKS = {
    "matbench_dielectric": ("unitless", 4764, "83befa09bc2ec2f4b6143afc413157827a90e5e2e42c1eb507ccfa01bf26a1d6"),
    "matbench_expt_gap": ("eV", 4604, "783e7d1461eb83b00b2f2942da4b95fda5e58a0d1ae26b581c24cf8a82ca75b2"),
    "matbench_expt_is_metal": ("", 4921, "8f2a4f9bacdcbc5c2c73615629ee7986f09d39bed40ba7db52b61b2889730887"),
    "matbench_glass": ("", 5680, "36beb654e2a463ee2a6572105bea0ca2961eee7c7b26a25377bff2c3b338e53a"),
    "matbench_jdft2d": ("meV/atom", 636, "26057dc4524e193e32abffb296ce819b58b6e11d1278cae329a2f97817a4eddf"),
    "matbench_log_gvrh": ("log10(GPa)", 10987, "098af941f4c663270f1fe21abf20ffad6fb85ecbfcba5786ceac03983ac29da7"),
    "matbench_log_kvrh": ("log10(GPa)", 10987, "44b113ddb7e23aa18731a62c74afa7e5aa654199e0db5f951c8248a00955c9cd"),
    "matbench_mp_e_form": ("eV/atom", 132752, "dedcb1d4ba2e3e50dbdd45ba5bc647a00e9c2bcf8f8bf556dc8e92caa39eb21f"),
    "matbench_mp_gap": ("eV", 106113, "58b65746bd88329986ed66031a2ac1369c7c522f7bc9f9081528e07097c2c057"),
    "matbench_mp_is_metal": ("", 106113, "9a028ed5750a4c76ca36e9f3c8d48fe0bf3fb21b76ec2289e58ae7048d527919"),
    "matbench_perovskites": ("eV/unit cell", 18928, "4641e2417f8ec8b50096d2230864468dfa08278dc9d257c327f65d0305278483"),
    "matbench_phonons": ("cm^-1", 1265, "4db551f21ec5f577e6202725f10e34dfc509aa7df3a6bdaac497da7f6dbbb9b3"),
    "matbench_steels": ("MPa", 312, "473bc4957b2ea5e6465aef84bc29bb48ac34db27d69ea4ec5f508745c6fae252"),
}
CLASSIFICATION = {"matbench_glass", "matbench_expt_is_metal", "matbench_mp_is_metal"}


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            digest.update(part)
    return digest.hexdigest()


def _fetch(url, expected):
    cache = Path(os.environ.get("MATFM_CACHE", "~/.cache/matfm_live")).expanduser()
    cache.mkdir(exist_ok=True, parents=True)
    path = cache / url.rsplit("/", 1)[1]
    if path.exists() and _digest(path) == expected:
        return path
    request = Request(url, headers={"User-Agent": "MatFM-Live/0.3 (scientific benchmark client)"})
    stream = NamedTemporaryFile(dir=cache, delete=False)
    tmp = Path(stream.name)
    try:
        with stream, urlopen(request, timeout=120) as res:
            shutil.copyfileobj(res, stream)
        if _digest(tmp) != expected:
            raise ValueError(f"SHA-256 mismatch for {url}")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def _load(task, stream_dir=None, composition_only=False):
    _, n, expected = TASKS[task]
    with ZipFile(_fetch(*_WHEEL)) as wheel:
        with wheel.open("matbench/matbench_v0.1_validation.json") as fp:
            folds = json.load(fp)["splits"][task]
    if stream_dir is not None:
        from .stream_inputs import load_rows
        path = _fetch(_DATA + task + ".json.gz", expected)
        rows = load_rows(path, task, n, composition_only, stream_dir)
    else:
        with gzip.open(_fetch(_DATA + task + ".json.gz", expected)) as fp:
            table = json.load(fp)
        if table["index"] != list(range(n)) or len(table["data"]) != n:
            raise ValueError("Matbench row indices do not match official order")
        prefix = task.replace("matbench", "mb").replace("_", "-")
        rows = {f"{prefix}-{i:0{len(str(n))}d}": row
                for i, row in enumerate(table["data"], 1)}
        del table
    seen = set()
    splits = []
    for i in range(5):
        fold = folds[f"fold_{i}"]
        train, test = fold["train"], fold["test"]
        if (len(train) + len(test) != n or set(train).union(test) != rows.keys()
                or seen.intersection(test)):
            raise ValueError("Invalid, overlapping or incomplete Matbench split")
        seen.update(test)
        splits.append((train, test))
    if seen != rows.keys():
        raise ValueError("Incomplete test set coverage")
    return rows, splits


def _fractions(items):
    from pymatgen.core import Composition

    for item in items:
        comp = Composition(item) if isinstance(item, str) else item.composition
        yield comp.fractional_composition.get_el_amt_dict()


def baseline(classification=False):
    """Simple elemental-fraction baseline, deliberately blind to atomic positions."""
    from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer

    estimator = ExtraTreesClassifier if classification else ExtraTreesRegressor
    return make_pipeline(
        FunctionTransformer(_fractions),
        DictVectorizer(sparse=False),
        estimator(n_estimators=64, random_state=42, n_jobs=1),
    )


def _inputs(rows, ids):
    from .stream_inputs import BaselineInput, Location, select_inputs
    if isinstance(rows[ids[0]][0], (BaselineInput, Location)):
        return select_inputs(rows, ids)
    if isinstance(rows[ids[0]][0], str):
        return [rows[k][0] for k in ids]
    from pymatgen.core import Structure

    # Fresh copies for each fit protect other folds from in-place preprocessing.
    return [Structure.from_dict(rows[k][0]) for k in ids]


def _predict(model, X, classification):
    import numpy as np

    if classification:
        raw = np.asarray(model.predict_proba(X))
        if raw.dtype.kind != "f":
            raise ValueError("predict_proba must return floating-point probabilities, not labels.")
        proba = raw.astype(float, copy=False)
        labels = list(getattr(model, "classes_", [False, True]))
        if (proba.shape != (len(X), 2) or sorted(labels) != [0, 1]
                or not np.all((proba >= 0) & (proba <= 1))
                or not np.allclose(proba.sum(axis=1), 1.0)):
            raise ValueError("predict_proba must give two probabilities per row for classes 0/1.")
        return proba[:, labels.index(1)]
    result = np.asarray(model.predict(X), dtype=float)
    if result.shape != (len(X),) or not np.isfinite(result).all():
        raise ValueError("predict must give a finite 1-D vector matching the test IDs.")
    return result


def run(emit, factory=None, task="matbench_expt_gap"):
    """Fit fresh estimators on all official train splits and emit held-out predictions."""
    if task in TASKS and TASKS[task][1] >= 50000:
        with TemporaryDirectory(prefix="matfm-mb-") as workdir:
            return _evaluate(emit, factory, task, workdir)
    return _evaluate(emit, factory, task, None)


def _encode(emit, model, rows):
    """Cache fixed, sample-local, label-free embeddings once per task.

    No learned preprocessing or dataset statistics belong in this operation.
    Fresh copies of cached features are provided to each fold.
    """
    import numpy as np

    keys = list(rows)
    mode = model.feature_method
    emit('features', done=0, n=len(keys), method=mode, head=model.head_method)
    encoder = model.build_frozen_encoder()
    vectors, names = {}, {}
    batch = 128 if isinstance(rows[keys[0]][0], str) else 8
    for i in range(0, len(keys), batch):
        part = keys[i:i+batch]
        try:
            items = list(_inputs(rows, part))
            values = np.asarray(encoder(items))
            if values.ndim != 2 or len(values) != len(part) or not np.isfinite(values).all():
                raise ValueError("A finite vector per input is required")
            for k, val, x in zip(part, values, items, strict=True):
                names[k] = x if isinstance(x,str) else x.composition.reduced_formula
                vectors[k] = val
        except Exception:
            emit('batch_error', ids=part, stage='features')
            raise
        if i % max(batch, 64) == 0 or len(vectors) == len(rows):
            emit('features', done=len(vectors), n=len(keys), method=mode, head=model.head_method)
    return vectors, names


def _evaluate(emit, factory, task, workdir):
    if task not in TASKS:
        raise ValueError(f"Unknown Matbench task {task!r}. Options: {', '.join(TASKS)}")
    import numpy as np
    import sklearn
    from sklearn.metrics import balanced_accuracy_score, mean_absolute_error, roc_auc_score

    unit, n, sha = TASKS[task]
    clf = task in CLASSIFICATION
    model_name = "ExtraTrees" if factory is None else getattr(factory, "__name__", type(factory).__name__)
    emit("task", task=task, total=5, unit=unit, n=n, metric="ROC AUC" if clf else "MAE",
         model=model_name, benchmark="matbench_v0.1", data_sha256=sha,
         split_wheel_sha256=_WHEEL[1], sklearn=sklearn.__version__)
    emit("phase", stage="dataset")
    rows, folds = _load(task, workdir, factory is None)
    emit("phase", stage="verified", n=n)
    frozen = None
    scores, balances = [], []
    for i, (train, test) in enumerate(folds, start=1):
        emit("phase", stage="model", fold=i)
        model = baseline(clf) if factory is None else factory()
        if i == 1 and hasattr(model, 'build_frozen_encoder'):
            frozen = _encode(emit, model, rows)
        emit("train", fold=i, ntrain=len(train), ntest=len(test))
        if workdir and factory is None:
            # Only the built-in baseline is allowed to skip atomic positions.
            model.steps[-1][1].set_params(n_jobs=2)
        train_x = np.stack([frozen[0][k] for k in train]) if frozen else _inputs(rows, train)
        model.fit(train_x, [rows[k][1] for k in train])
        del train_x
        emit("phase", stage="predict", fold=i)
        if workdir and factory is None:
            # Predict in tree order for deterministic floating-point reductions.
            model.steps[-1][1].set_params(n_jobs=1)
        if frozen:
            X = np.stack([frozen[0][k] for k in test])
            names = [frozen[1][k] for k in test]
        else:
            X = _inputs(rows, test)
            names = [x if isinstance(x, str) else x.composition.reduced_formula for x in X]
        pred = _predict(model, X, clf)
        y = [rows[k][1] for k in test]
        score = float((roc_auc_score if clf else mean_absolute_error)(y, pred))
        scores.append(score)
        extra = {}
        if clf:
            balances.append(float(balanced_accuracy_score(y, pred > 0.5)))
            extra["balanced_accuracy"] = balances[-1]
        points = [dict(id=k, name=name, y=float(t), pred=float(p))
                  for k, name, t, p in zip(test, names, y, pred, strict=True)]
        emit("fold", fold=i, score=score, points=points, **extra)
        del model, X
    extra = {"balanced_accuracy": float(np.mean(balances))} if clf else {}
    emit("summary", score=float(np.mean(scores)), std=float(np.std(scores)), **extra)
