"""Build the offline WBM comparison snapshot from official model cards.

    git clone https://github.com/janosh/matbench-discovery.git ../mbd
    git -C ../mbd checkout d7c6d09395f2267aaf447d645d45e7b22e1b6508
    python scripts/build_discovery_ranks.py ../mbd

Requires PyYAML. Follow the active-model cohort in the upstream model pages
and site/src/lib/rankings.ts. Keep all active model cards for provenance.
ranking.compare applies the landing page's default require-forces filter.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

COMMIT = "d7c6d09395f2267aaf447d645d45e7b22e1b6508"
COMMITTED_AT = "2026-12-22T13:09:37Z"
SOURCE = "https://github.com/janosh/matbench-discovery"
OUTPUT = Path(__file__).resolve().parents[1] / "matfm_live/data/discovery_ranks.json"
SUBSETS = {"full_test_set": 256_963, "unique_prototypes": 215_488}
METRICS = ("F1", "DAF", "Precision", "Recall", "Accuracy", "TP", "FP", "TN", "FN",
           "MAE", "RMSE", "R2", "missing_preds")


def _valid_score(value, upper):
    return type(value) in (int, float) and 0 <= value <= upper


def calculate_cps(f1, rmsd_auc, kappa_srme):
    """Match DEFAULT_CPS_CONFIG in site/src/lib/combined-scores.svelte.ts."""
    if not (_valid_score(f1, 1) and _valid_score(rmsd_auc, 1) and _valid_score(kappa_srme, 2)):
        return None
    return 0.5 * f1 + 0.1 * rmsd_auc + 0.4 * (1 - kappa_srme / 2)


def build(root):
    import yaml

    package = root / "matbench_discovery"
    roster = root / "site/src/lib/parity/energy-parity-manifest.json"
    expected = set(json.loads(roster.read_text(encoding="utf-8"))["model_assets"])
    datasets = yaml.safe_load((package / "datasets.yml").read_bytes())
    cards = {}
    for path in sorted((package / "models").glob("[!_]*/[!_]*.yml")):
        entry = yaml.safe_load(path.read_bytes())
        if entry.get("lifecycle") != "active":
            continue
        key = entry["model_key"]
        data = entry["metrics"]
        if key in cards:
            raise ValueError(f"Duplicate model {key}")
        training = entry["training_sets"]
        # This is the dataset flag only. It does not determine leaderboard
        # eligibility or assert that the model had no test-set exposure.
        row = {
            "key": key,
            "name": entry["model_name"],
            "has_forces": "F" in entry["targets"].split("_", 1)[0],
            "compliant": bool(training) and all(
                datasets[name].get("compliant") is True for name in training
            ),
        }
        for subset, size in SUBSETS.items():
            published = data["discovery"][subset]
            scores = {name: published[name] for name in METRICS}
            if (not all(math.isfinite(v) for v in scores.values())
                    or not 0 <= scores["F1"] <= 1
                    or sum(scores[c] for c in ("TP", "TN", "FP", "FN")) != size):
                raise ValueError(f"Invalid {subset} scores for {key}")
            row[subset] = scores
        geo = data.get("geo_opt")
        auc = geo.get("rmsd_auc") if isinstance(geo, dict) else None
        if auc is not None and not 0 <= auc <= 1:
            raise ValueError(f"Invalid RMSD AUC for {key}")
        row["rmsd_auc"] = auc
        phonons = data.get("phonons")
        kappa = phonons.get("kappa_103") if isinstance(phonons, dict) else None
        srme = kappa.get("κ_SRME") if isinstance(kappa, dict) else None
        row["kappa_srme"] = srme if _valid_score(srme, 2) else None
        # Upstream models.svelte.ts always uses the unique-prototype F1,
        # including when the user is viewing scores for another cohort.
        row["cps"] = calculate_cps(row["unique_prototypes"]["F1"], auc, srme)
        cards[key] = row
    if not expected or cards.keys() != expected:
        raise ValueError(f"Unexpected WBM roster: {sorted(expected ^ cards.keys())}")
    models = [cards[key] for key in sorted(cards)]
    # Check the projected data even for a source archive without .git. A new
    # roster or value requires an explicit source commit + date + digest update.
    digest = hashlib.sha256(json.dumps(models, sort_keys=True).encode()).hexdigest()
    if digest != "abec46607148d835fb097fece5d5d07bfc5fe4fe0016b394e4826ee150b7cf81":
        raise ValueError(f"Comparison data differ from the pinned snapshot: {digest}")
    return {
        "as_of": COMMITTED_AT[:10],
        "committed_at": COMMITTED_AT,
        "commit": COMMIT,
        "source": f"{SOURCE}/tree/{COMMIT}/matbench_discovery/models",
        "criteria": "Active force-predicting models with the metric, matching the default Discovery table. Ties share the best rank.",
        "compliant": "All training datasets explicitly flagged compliant. Training set is not a rank filter.",
        "decimals": {"F1": 3, "rmsd_auc": 4},
        "sizes": SUBSETS,
        "models": models,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="Pinned matbench-discovery checkout")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    payload = build(args.upstream)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                      separators=(",", ":")) + "\n", encoding="utf-8")
