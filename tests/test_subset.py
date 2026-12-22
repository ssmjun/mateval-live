"""Matched WBM comparisons use exact decisions for the same material IDs."""
import math
import unittest
from unittest.mock import patch

from matfm_live import subset
from matfm_live.discovery_runner import _load
from matfm_live.ranking import compare


def preview(n=3):
    # Signs from the 80-step CHGNet run on the packaged preview.
    chosen = {"wbm-4-26499", "wbm-1-40871", "wbm-4-26843", "wbm-4-27730", "wbm-4-26848",
              "wbm-3-53334", "wbm-3-54725", "wbm-4-27785", "wbm-3-54177", "wbm-3-53500"}
    refs = _load("references")
    rows = [dict(type="result", id=mid, target=1000 * refs[mid]["hull"],
                 hull=-1. if mid in chosen else 1.) for mid in [s["id"] for s in _load("inputs")[:n]]]
    metrics = (dict(f1=.8, tp=8, fp=2, fn=2, tn=84) if n == 96
               else dict(f1=2/3, tp=1, fp=1, fn=0, tn=1))
    report = dict(status="complete", kind="discovery", scope="wbm_subset", energy_compatible=True,
                  n=n, steps=80, calls=n*80, metrics=metrics)
    report["comparison"] = compare(report)
    return report, rows


class MatchedComparisonTests(unittest.TestCase):
    def test_preview(self):
        report, rows = preview(96)
        result = subset.matched_comparison(report, [{"type": "frame"}, *reversed(rows)])
        self.assertEqual((result["rank"], result["total"], result["tied"]), (54, 58, 0))
        self.assertEqual((result["peers"], result["score"], result["median"]), (57, .8, 18/19))
        models = result["models"]
        self.assertEqual(len({m["key"] for m in models}), 57)
        scores = [m["score"] for m in models]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for model in models:
            self.assertTrue(model["name"])
            self.assertEqual(model["rank"], 1 + sum(s > model["score"] for s in scores + [.8]))

    def test_ties_are_not_broken_by_floating_point_roundoff(self):
        report, rows = preview()
        report["metrics"]["f1"] = math.nextafter(2/3, 0.)
        result = subset.matched_comparison(report, rows)
        self.assertEqual((result["rank"], result["total"], result["tied"]), (52, 58, 1))
        self.assertEqual(result["score"], 2/3)
        self.assertEqual(result["models"][51]["rank"], 52)
        self.assertEqual(result["models"][52]["rank"], 54)

    def test_sample_preserves_failed_predictions_as_unstable(self):
        report, rows = preview()
        report.update(scope="wbm_sample", reference_sha256="a"*64,
                      discovery={"full_test_set": {"F1": 2/3}})
        report["metrics"].update(failed=1, excluded=0, missing_preds=1)
        rows[2].update(hull=None, failure="optimizer")
        report["comparison"] = compare(report)
        self.assertEqual(subset.matched_comparison(report, rows)["rank"], 52)
        report["metrics"].update(failed=0, missing_preds=0)
        self.assertIsNone(subset.matched_comparison(report, rows))

    def test_zero_is_defined_with_false_positives_and_false_negatives(self):
        report, rows = preview()
        report["metrics"].update(tp=0, fn=1, f1=0.)
        rows[1]["hull"] = 2.
        report["comparison"] = compare(report)
        self.assertEqual(subset.matched_comparison(report, rows)["score"], 0.)

    def test_invalid_materials_labels_or_scores_fail_closed(self):
        report, rows = preview()
        for change in (dict(id="unknown"), dict(id=rows[2]["id"]), dict(target=-1),
                       dict(target=math.nan), dict(hull=math.inf), dict(hull=1.), dict(hull=None)):
            with self.subTest(change=change):
                self.assertIsNone(subset.matched_comparison(report, [rows[0] | change, *rows[1:]]))
        self.assertIsNone(subset.matched_comparison(report, rows[:-1]))
        for change in (dict(scope="wbm_full"), dict(status="partial"), dict(energy_compatible=False),
                       dict(comparison={}), dict(metrics=report["metrics"] | {"f1": math.nan})):
            self.assertIsNone(subset.matched_comparison(report | change, rows))

    def test_snapshot_integrity_and_cached_reads(self):
        report, rows = preview()
        subset._decisions.cache_clear()
        with patch.object(subset, "_SHA256", "a"*64):
            self.assertIsNone(subset.matched_comparison(report, rows))
        self.assertIsNotNone(subset.matched_comparison(report, rows))
        with patch.object(subset, "_FILE") as path:
            self.assertIsNotNone(subset.matched_comparison(report, rows))
            path.read_bytes.assert_not_called()
