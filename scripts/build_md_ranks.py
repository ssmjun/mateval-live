"""Rebuild the public DynaMat beta leaderboard with the site's default CMDS weights.

    git clone https://github.com/janosh/matbench-discovery.git ../mbd
    git -C ../mbd checkout d7c6d09395f2267aaf447d645d45e7b22e1b6508
    python scripts/build_md_ranks.py ../mbd

Requires PyYAML for reading the upstream model cards. The application reads
the resulting JSON without contacting the network or re-running dynamics.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

COMMIT = "d7c6d09395f2267aaf447d645d45e7b22e1b6508"
COMMITTED_AT = "2026-12-22T13:09:37Z"
SOURCE = "https://github.com/janosh/matbench-discovery"
OUTPUT = Path(__file__).resolve().parents[1] / "matfm_live/data/md_ranks.json"
# site/src/lib/labels.ts DEFAULT_CMDS_WEIGHTS, in DEFAULT_CMDS_CONFIG order.
WEIGHTS = dict(vdos_error=.3, adf_error=.2, run_time_sec=.2, pressure_score=.3)
FLOOR, BASELINE = 800, 55_000


def calculate_cmds(row):
    """site/src/lib/combined-scores.svelte.ts calculate_cmds, using default weights."""
    if not all(type(row[k]) in (float, int) and math.isfinite(row[k]) and row[k] >= 0
               for k in WEIGHTS) or row["pressure_score"] > 1 or row["run_time_sec"] <= 0:
        raise ValueError("Invalid MD metric")
    lo, hi = math.log10(FLOOR), math.log10(BASELINE)
    speed = 1 - (math.log10(row["run_time_sec"]) - lo) / (hi - lo)
    components = dict(vdos_error=max(0, 1 - row["vdos_error"] / 100),
                      adf_error=max(0, 1 - row["adf_error"] / 100),
                      run_time_sec=min(1, max(0, speed)), pressure_score=row["pressure_score"])
    # Mirror the site's sequential additions, including across Python versions.
    score = total = 0.
    for key, weight in WEIGHTS.items():
        score += components[key] * weight
        total += weight
    return score / total


def build(root):
    import yaml

    cards = {}
    for path in sorted((root / "matbench_discovery/models").glob("[!_]*/[!_]*.yml")):
        entry = yaml.safe_load(path.read_bytes())
        # benchmarks/md/+page.svelte: active models that report a vDOS error.
        md = entry.get("metrics", {}).get("md")
        if entry.get("lifecycle") != "active" or not md or md.get("vdos_error") is None:
            continue
        key = entry["model_key"]
        cost = md["cost"]
        if (key in cards or "F" not in entry["targets"].split("_", 1)[0]
                or md["n_systems"] != 8 or cost["source"] not in ("runner", "estimated")):
            raise ValueError(f"Unexpected MD protocol for {key}")
        cards[key] = dict(key=key, name=entry["model_name"], vdos_error=md["vdos_error"],
                          adf_error=md["adf_error"], pressure_score=md["pressure_score"],
                          pressure_mae=md["pressure_mae"], run_time_sec=cost["run_time_sec"],
                          timing_source=cost["source"], hardware=cost["hardware"])
    # Pin all displayed values and timing provenance, independent of libm's log10 rounding.
    digest = hashlib.sha256(json.dumps(cards, sort_keys=True).encode()).hexdigest()
    if digest != "17028fcbe36c3efc26d6355e6363f942f26747d91416716d18024d8629b110a8":
        raise ValueError(f"MD model cards do not match the pinned snapshot: {digest}")
    models = [dict(row, cmds=calculate_cmds(row)) for row in cards.values()]
    models.sort(key=lambda m: (-m["cmds"], m["key"]))
    return dict(as_of=COMMITTED_AT[:10], committed_at=COMMITTED_AT, commit=COMMIT,
                source=f"{SOURCE}/tree/{COMMIT}/matbench_discovery/models",
                scoring=f"{SOURCE}/blob/{COMMIT}/site/src/lib/combined-scores.svelte.ts",
                labels=f"{SOURCE}/blob/{COMMIT}/site/src/lib/labels.ts",
                leaderboard="https://matbench-discovery.materialsproject.org/benchmarks/md",
                benchmark="DynaMat", beta=True, n_systems=8, ensemble="NVT", duration_ps=20,
                weights=WEIGHTS, speed_seconds=dict(floor=FLOOR, baseline=BASELINE),
                models=models)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="Pinned matbench-discovery checkout")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    payload = build(args.upstream)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                      separators=(",", ":")) + "\n", encoding="utf-8")
