"""Build the offline, same-ID WBM classification masks and energy errors (requires NumPy).

Use the checkout from build_discovery_ranks.py and an empty asset directory:

    python scripts/build_wbm_decisions.py \
        ../mbd/site/src/lib/parity/energy-parity-manifest.json ../parity --download --errors-dir matfm_live/data

Omit --download to rebuild from cached release assets. The base file may also
be supplied separately via --base. Source files are verified before decoding.
The optional error files share the decision masks' provenance, license and row
order. Their printed checksums must match matfm_live/subset.py after regeneration.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np

COMMIT = "d7c6d09395f2267aaf447d645d45e7b22e1b6508"
MANIFEST_SHA256 = "8265768cee5eb0c9baded3ebb58033eb433fb28dd3c846f9e407cd0df796fb1a"
REPO = "https://github.com/janosh/matbench-discovery"
RELEASE = f"{REPO}/releases/download/v1.0.0/"
MANIFEST = f"{REPO}/blob/{COMMIT}/site/src/lib/parity/energy-parity-manifest.json"
DATA = Path(__file__).resolve().parents[1] / "matfm_live/data"
TOTAL = 256_963


def asset(path, entry, download):
    if path.exists():
        raw = path.read_bytes()
    elif download:
        with urlopen(RELEASE + entry["asset"], timeout=120) as f:
            raw = f.read(8 * 1024 * 1024)
    else:
        raise FileNotFoundError(path)
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError(f"Invalid WBM asset digest: {path}")
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
    return json.loads(gzip.decompress(raw))


def pack(mask):
    return base64.b64encode(np.packbits(mask, bitorder="little")).decode("ascii")


def micro_ev(values):
    arr = np.asarray(values, dtype=np.float64)
    if arr.shape != (TOTAL,):
        raise ValueError("Wrong WBM energy vector shape")
    return np.rint(arr * 1_000_000)


def error_block(key, pred, formation, expected):
    """Store exact errors as three byte planes. Reserve 0xffffff for missing."""
    valid = np.isfinite(pred)
    diff = pred[valid] - formation[valid]
    mae = round(float(np.abs(diff).mean()) / 1e6, 3)
    rmse = round(float(np.sqrt(np.mean(diff ** 2))) / 1e6, 3)
    if (mae, rmse) != (expected["MAE"], expected["RMSE"]) or np.max(np.abs(diff)) > 5e6:
        raise ValueError(f"Full WBM errors differ for {key}")
    codes = np.full(TOTAL, 0xffffff, dtype="<u4")
    if np.all(pred[valid] % 100 == 0):
        # Four-decimal predictions share the same last two error digits up
        # to sign. Store signed quotients with a bias, plus one shared DFT
        # remainder vector. Reconstruction: (code - 50000)*100 - remainder.
        mode = "delta"
        codes[valid] = (diff + formation[valid] % 100) / 100 + 50000
    else:
        mode = "abs"
        codes[valid] = np.abs(diff)
    planes = codes.view(np.uint8).reshape(TOTAL, 4).T[:3]
    return f"{key} {mode}\n".encode("ascii") + planes.tobytes()


def write_errors(directory, formation, blocks):
    """Write bounded-size reproducible gzip shards, eight models per file."""
    directory.mkdir(exist_ok=True, parents=True)
    parts = [(formation % 100).astype(np.uint8).tobytes()]
    parts.extend(b"".join(blocks[i:i+8]) for i in range(0, len(blocks), 8))
    for index, part in enumerate(parts):
        path = directory / f"wbm_errors_{index:02d}.gz"
        with path.open("wb") as out, gzip.GzipFile(
                filename="", fileobj=out, mode="wb", mtime=0, compresslevel=6) as gz:
            gz.write(part)
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())


def build(manifest, assets, base=None, download=False, errors_dir=None):
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Expected the pinned energy parity manifest")
    meta = json.loads(raw)
    ranks = json.loads((DATA / "discovery_ranks.json").read_bytes())
    peers = [r for r in ranks["models"] if r["has_forces"]]
    if ranks["commit"] != COMMIT or len({r["key"] for r in peers}) != 57:
        raise ValueError("Rebuild the pinned discovery_ranks.json first")
    truth = asset(base or assets / meta["base"]["asset"], meta["base"], download)
    ids = truth["material_ids"]
    id_digest = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    if (len(ids) != TOTAL or len(set(ids)) != TOTAL or
            id_digest != meta["material_ids_sha256"]):
        raise ValueError("WBM row order differs from the manifest")
    hull = micro_ev(truth["each_true"])
    formation = micro_ev(truth["e_form_true"])
    if not (np.isfinite(hull).all() and np.isfinite(formation).all()):
        raise ValueError("Missing reference energies")
    stable = hull <= 0
    models, sources = {}, {}
    blocks = []
    for peer in peers:
        key = peer["key"]
        entry = meta["model_assets"][key]["parity"]
        sources[key] = entry
        model = asset(assets / entry["asset"], entry, download)["model"]
        if model["model_key"] != key:
            raise ValueError(f"Unexpected parity model for {key}")
        # load_wbm_preds already masks >5 eV/atom outliers before parity export.
        # Integer-valued micro-eV arithmetic preserves ties at the stability cutoff.
        pred = micro_ev(model["e_form_pred"])
        positive = pred + hull - formation <= 0  # null -> NaN -> unstable
        tp = int((positive & stable).sum())
        fp = int((positive & ~stable).sum())
        fn = int((~positive & stable).sum())
        counts = dict(TP=tp, FP=fp, FN=fn, TN=TOTAL - tp - fp - fn,
                      missing_preds=int(np.isnan(pred).sum()),
                      F1=round(2 * tp / (2 * tp + fp + fn), 3))
        if any(peer["full_test_set"][k] != v for k, v in counts.items()):
            raise ValueError(f"Full WBM results differ for {key}: {counts}")
        models[key] = pack(positive)
        if errors_dir is not None:
            blocks.append(error_block(key, pred, formation, peer["full_test_set"]))
    if errors_dir is not None:
        write_errors(errors_dir, formation, blocks)
    return {
        "commit": COMMIT, "as_of": ranks["as_of"],
        "source": MANIFEST, "manifest_sha256": MANIFEST_SHA256,
        "release": RELEASE, "base": meta["base"], "model_assets": sources,
        "material_ids_sha256": id_digest,
        "attribution": "Janosh Riebesell et al., Matbench Discovery and model contributors",
        "data": "https://doi.org/10.6084/m9.figshare.22715158",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "derivation": "DFT and predicted hull <= 0 eV/atom by WBM ID. Missing predictions "
                      "count as unstable. Each bitset is base64, least significant bit first.",
        "ids": ids, "stable": pack(stable), "models": models,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("assets", type=Path, help="Directory of official .json.gz files")
    parser.add_argument("--base", type=Path, help="Override location of parity base .json.gz")
    parser.add_argument("--download", action="store_true", help="Fetch missing release files")
    parser.add_argument("--output", type=Path, default=DATA / "wbm_decisions.json.gz")
    parser.add_argument("--errors-dir", type=Path, help="Also build energy-error shards")
    args = parser.parse_args()
    payload = build(args.manifest, args.assets, args.base, args.download, args.errors_dir)
    with args.output.open("wb") as out, gzip.GzipFile(
            filename="", fileobj=out, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
