"""Re-score the published force models on the exact WBM IDs of an audited run."""
import base64
import gzip
import hashlib
import json
import math
import statistics
import zlib
from functools import lru_cache
from pathlib import Path

from .ranking import _data, _sample_eligible
from .wbm_data import TOTAL

_FILE = Path(__file__).with_name("data") / "wbm_decisions.json.gz"
_SHA256 = "1077c6c20d8631584e6971840eb73e3f540d961d2c720c5380ee54c9fd1096f1"
_BYTES = (TOTAL + 7) // 8


def _decode(encoded):
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) != _BYTES or int.from_bytes(raw, "little").bit_length() > TOTAL:
        raise ValueError("Invalid WBM decision mask")
    return raw


@lru_cache(maxsize=1)
def _decisions():
    raw = _FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SHA256:
        raise ValueError("WBM decision snapshot mismatch")
    data = json.loads(gzip.decompress(raw))
    board = _data("discovery")
    models = {m["key"]: m["name"] for m in board["models"] if m["has_forces"]}
    ids = {mid: i for i, mid in enumerate(data["ids"])}
    if (len(ids) != TOTAL or len(data["ids"]) != TOTAL or not models
            or models.keys() != data["models"].keys()
            or any(data[k] != board[k] for k in ("as_of", "commit"))):
        raise ValueError("WBM decision snapshot does not match the leaderboard")
    masks = [(key, name, int.from_bytes(_decode(data["models"][key]), "little"))
             for key, name in models.items()]
    return ids, _decode(data["stable"]), masks


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def matched_comparison(report, events) -> dict | None:
    """Return a competition ranking, or None if the whole cohort cannot be matched."""
    try:
        comp = report["comparison"]
        if (report["status"] != "complete" or report["scope"] not in ("wbm_subset", "wbm_sample")
                or not _sample_eligible(report) or comp.get("provisional") is not True
                or comp["sample_n"] != report["n"] or "sample_f1" not in comp["ranks"]):
            return None
        ids, stable, masks = _decisions()
        selected = bytearray(_BYTES)
        n = tp = predicted = missing = 0
        for row in events:
            if row["type"] != "result":
                continue
            byte, offset = divmod(ids[row["id"]], 8)
            bit = 1 << offset
            target, hull = row["target"], row["hull"]
            if (selected[byte] & bit or not _finite(target)
                    or (target <= 0) != bool(stable[byte] & bit)):
                return None
            selected[byte] |= bit
            n += 1
            # The official classification counts failed/excluded predictions as unstable.
            if hull is None:
                missing += 1
            elif not _finite(hull):
                return None
            elif hull <= 0:
                predicted += 1
                tp += target <= 0

        sample = int.from_bytes(selected, "little")
        truth = sample & int.from_bytes(stable, "little")
        positives = truth.bit_count()
        metrics = report["metrics"]
        if (n != report["n"] or missing != metrics.get("missing_preds", 0)
                or (tp, predicted - tp, positives - tp) !=
                (metrics["tp"], metrics["fp"], metrics["fn"])):
            return None
        # Use the same arithmetic on both sides. Precision/recall aggregation
        # can differ from count-based F1 by an ulp, incorrectly breaking ties.
        score = 2 * tp / (positives + predicted)
        models = []
        for key, name, mask in masks:
            chosen = mask & sample
            denom = positives + chosen.bit_count()
            if not denom:
                return None
            models.append(dict(key=key, name=name, score=2 * (chosen & truth).bit_count() / denom))
        models.sort(key=lambda m: (-m["score"], m["key"]))
        scores = [m["score"] for m in models]
        ranks = {}
        for i, value in enumerate(sorted(scores + [score], reverse=True), 1):
            ranks.setdefault(value, i)
        total = len(scores) + 1
        for model in models:
            model["rank"] = ranks[model["score"]]
        return dict(rank=ranks[score], total=total, peers=len(scores),
                    tied=scores.count(score), score=score, median=statistics.median(scores),
                    models=models)
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError, OSError, EOFError, zlib.error):
        return None
