"""Re-score the published force models on the exact WBM IDs of an audited run."""
import base64
import gzip
import hashlib
import json
import math
import statistics
import zlib
from array import array
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from .ranking import _data, _sample_eligible
from .wbm_data import TOTAL, reference_bytes

_DATA = Path(__file__).with_name("data")
_FILE = _DATA / "wbm_decisions.json.gz"
_SHA256 = "1077c6c20d8631584e6971840eb73e3f540d961d2c720c5380ee54c9fd1096f1"
_BYTES = (TOTAL + 7) // 8
_ERROR_SHA256 = (
    "f7648b95fe046423b33931bc43696a6c40477d4e1d5416a7af11980744f55bad",
    "f2ca0cd9cf0a49fb534f63fa195ce6c7110ec75b28da33ec4bff8c32ae646c7b",
    "9ca6db523c06cfbee1090a20280774a6f578d4787c8b2a718551a66f6ba2a796",
    "b00059b9badf8958e66ad281b04a5833a8c487100cc7cf05fab40176ec4e77ef",
    "b9b38c76f8a69081e62fdb8d2d492c58d27527618ba2d40d3e8039d26b3d18f4",
    "425c6b4394e748afbe496db265e0c1397827d3bb84f62a14ff2b31793058086b",
    "3e48d7efdcb64f4e0965eafc94122ed5d1f802016384e9f8fab985ff26c7d196",
    "2379674717b14f33f819b0cdacd7b9a580ac45425092f001e47e08d05b8478d3",
    "c42cd0ce255f5708d7f61d73a3c8cb6d21be146849e30646b23d01ab4dfbcd02",
)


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


def _error_file(index):
    path = _DATA / f"wbm_errors_{index:02d}.gz"
    with path.open("rb") as source:
        raw = source.read(5 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != _ERROR_SHA256[index]:
        raise ValueError("WBM error snapshot mismatch")
    return gzip.GzipFile(fileobj=BytesIO(raw), mode="rb")


def _errors(block, positions, remainder):
    """MAE and RMSE in meV/atom from exact integer micro-eV errors."""
    if len(block) != 3 * TOTAL:
        raise ValueError("Incomplete WBM error block")
    planes = memoryview(block)
    low, middle, high = planes[:TOTAL], planes[TOTAL:2 * TOTAL], planes[2 * TOTAL:]
    count = total = squared = 0
    for i in positions:
        code = low[i] | middle[i] << 8 | high[i] << 16
        if code == 0xffffff:
            continue
        error = abs((code - 50000) * 100 - remainder[i]) if remainder is not None else code
        total += error
        squared += error * error
        count += 1
    if not count:
        return None, None, len(positions)
    return total / count / 1000, math.sqrt(squared / count) / 1000, len(positions) - count


def _regression(positions):
    """Stream one model at a time. An unavailable shard cannot invalidate F1."""
    result = {}
    try:
        with _error_file(0) as stream:
            remainder = stream.read()
        if len(remainder) != TOTAL:
            return result
    except (OSError, EOFError, ValueError, zlib.error):
        return result
    for index in range(1, len(_ERROR_SHA256)):
        try:
            with _error_file(index) as stream:
                while header := stream.readline():
                    key, mode = header.decode("ascii").split()
                    if mode not in ("delta", "abs"):
                        raise ValueError("Unknown WBM error encoding")
                    result[key] = _errors(stream.read(3 * TOTAL), positions,
                                          remainder if mode == "delta" else None)
        except (OSError, EOFError, ValueError, zlib.error):
            continue
    return result


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _cohort(report, events, *, verify_reference=False):
    """Match every result to a distinct pinned material and verify its DFT class."""
    ids, stable, masks = _decisions()
    digest = expected = None
    if verify_reference and report["scope"] == "wbm_subset":
        from .discovery_runner import _load
        expected = {r["id"] for r in _load("inputs")[:report["n"]]}
    elif verify_reference:
        digest = hashlib.sha256()
    selected = bytearray(_BYTES)
    positions = array("I")
    n = tp = predicted = missing = 0
    for row in events:
        if row["type"] != "result":
            continue
        index = ids[row["id"]]
        byte, offset = divmod(index, 8)
        bit = 1 << offset
        target, hull = row["target"], row["hull"]
        if (selected[byte] & bit or not _finite(target)
                or (target <= 0) != bool(stable[byte] & bit)):
            return None
        if expected is not None and row["id"] not in expected:
            return None
        if digest is not None:
            digest.update(reference_bytes(row["id"], row["dft_formation"], target / 1000,
                                          row["unique_prototype"]))
        selected[byte] |= bit
        positions.append(index)
        n += 1
        # The official classification counts failed/excluded predictions as unstable.
        if hull is None:
            missing += 1
        elif not _finite(hull):
            return None
        elif hull <= 0:
            predicted += 1
            tp += target <= 0

    if digest is not None and digest.hexdigest() != report["reference_sha256"]:
        return None
    sample = int.from_bytes(selected, "little")
    truth = sample & int.from_bytes(stable, "little")
    positives = truth.bit_count()
    metrics = report["metrics"]
    if (n != report["n"] or missing != metrics.get("missing_preds", 0)
            or (tp, predicted - tp, positives - tp) !=
            (metrics["tp"], metrics["fp"], metrics["fn"])):
        return None

    return masks, positions, sample, truth, positives, predicted, tp


def sample_maes(report, events):
    """Use the audited IDs even when F1 is undefined for a model or the entire sample."""
    try:
        selected = _cohort(report, events, verify_reference=True)
        if selected is None:
            return ()
        masks, positions, *_ = selected
        comp = report.get("comparison", {})
        matched = comp.get("matched")
        if matched is not None:
            if comp.get("sample_n") != report["n"]:
                return ()
            by_key = {m["key"]: m["mae"] for m in matched["models"]}
            return [by_key[key] for key, _, _ in masks]
        errors = _regression(positions)
        return [errors[key][0] for key, _, _ in masks if key in errors]
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError, OSError, EOFError, zlib.error):
        return ()


def matched_comparison(report, events) -> dict | None:
    """Return a competition ranking, or None if the whole cohort cannot be matched."""
    try:
        comp = report["comparison"]
        if (report["status"] != "complete" or report["scope"] not in ("wbm_subset", "wbm_sample")
                or not _sample_eligible(report) or comp.get("provisional") is not True
                or comp["sample_n"] != report["n"] or "sample_f1" not in comp["ranks"]):
            return None
        selected = _cohort(report, events)
        if selected is None:
            return None
        masks, positions, sample, truth, positives, predicted, tp = selected
        n = len(positions)
        # Use the same arithmetic on both sides. Precision/recall aggregation
        # can differ from count-based F1 by an ulp, incorrectly breaking ties.
        score = 2 * tp / (positives + predicted)
        models = []
        for key, name, mask in masks:
            chosen = mask & sample
            hits, picks = (chosen & truth).bit_count(), chosen.bit_count()
            denom = positives + picks
            if not denom:
                return None
            models.append(dict(key=key, name=name, score=2 * hits / denom,
                               precision=hits / picks if picks else None,
                               recall=hits / positives if positives else None,
                               accuracy=(n - positives - picks + 2 * hits) / n))
        regression = _regression(positions)
        for model in models:
            mae, rmse, absent = regression.get(model["key"], (None, None, None))
            model.update(mae=mae, rmse=rmse, missing_preds=absent)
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
