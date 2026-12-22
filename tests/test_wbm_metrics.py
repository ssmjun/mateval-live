"""Frozen comparisons against matbench-discovery d7c6d09395f2267aaf447d645d45e7b22e1b6508.

To also run a direct comparison, include that checkout on PYTHONPATH with
its scoring dependencies. No network access or model downloads are needed.
"""
from importlib.util import find_spec
import json
import math
from pathlib import Path
import unittest

from matfm_live.wbm_metrics import DiscoveryMetrics, predicted_hull, round_formation


class DiscoveryScoreTests(unittest.TestCase):
    def test_reference_grid_and_outliers(self):
        self.assertEqual(predicted_hull(-.3, .1, -.2), 0.0)
        self.assertEqual(predicted_hull(-.2999994, .1, -.2), .000001)
        self.assertEqual(round_formation(.0000025), .000002)
        self.assertEqual(round_formation(.0000035), .000004)
        # Existing prediction files are masked before quantization. The
        # upstream generator writes new relaxations to six decimals first.
        self.assertEqual(predicted_hull(-6, 0, -1), -5)
        self.assertIsNone(predicted_hull(-6.0000001, 0, -1))
        self.assertEqual(predicted_hull(round_formation(-6.0000001), 0, -1), -5)
        for bad in (None, math.nan, math.inf, -math.inf):
            self.assertIsNone(predicted_hull(bad, 0, -1))
        with self.assertRaises(ValueError):
            predicted_hull(0, math.nan, 0)

    def test_score_both_cohorts_against_upstream(self):
        # True hull, true formation energy, unique prototype, model formation
        # energy. Includes a zero tie, an outlier and missing predictions.
        rows = [
            (.000001, -1, True, -1.000001), (-.12, -1, True, -.89),
            (.1, -1, True, -.97), (0, -1, True, -1.001),
            (.26, -1, False, None), (-.34, -1, False, 4.00000001),
            (.24, -1, False, 4), (.35, -1, False, -1.4),
            (-.25, -1, True, None),
        ]
        metrics = DiscoveryMetrics()
        for target, formation, unique, prediction in rows:
            metrics.add(target, predicted_hull(prediction, target, formation), unique)
        actual = metrics.summary()
        # Recorded with the unmodified upstream calc_discovery_metrics.
        expected = {
            "full_test_set": dict(
                TP=2, FP=2, TN=3, FN=2, missing_preds=3, F1=.5, DAF=1.125,
                Precision=.5, Recall=.5, Accuracy=5/9, MAE=.9235001666666668,
                RMSE=2.048292012059519, R2=-166.42954979365442,
            ),
            "unique_prototypes": dict(
                TP=2, FP=1, TN=1, FN=1, missing_preds=1, F1=2/3, DAF=10/9,
                Precision=2/3, Recall=2/3, Accuracy=.6, MAE=.03525025,
                RMSE=.0570109638600331, R2=.4649796440166595,
            ),
        }
        self.assert_metrics(actual, expected)
        if find_spec("matbench_discovery") is not None:
            import pandas as pd
            from matbench_discovery.enums import Key
            from matbench_discovery.metrics.discovery import calc_discovery_metrics

            ref = pd.DataFrame(rows, columns=[Key.each_true, Key.e_form_dft,
                                              Key.uniq_proto, Key.e_form_pred])
            preds = ref.pop(Key.e_form_pred)
            self.assert_metrics(actual, calc_discovery_metrics(ref, preds))

    def assert_metrics(self, actual, expected):
        self.assertEqual(set(actual), set(expected))
        for subset, scores in expected.items():
            self.assertEqual(set(actual[subset]), set(scores))
            for key, value in scores.items():
                with self.subTest(subset=subset, metric=key):
                    self.assertAlmostEqual(actual[subset][key], value, places=12)

    def test_missing_predictions_never_fabricate_a_successful_run(self):
        metrics = DiscoveryMetrics()
        metrics.add(0, None, True)
        metrics.add(.032, math.nan)
        scores = metrics.summary()
        self.assertEqual(scores["full_test_set"]["FN"], 1)
        self.assertEqual(scores["full_test_set"]["TN"], 1)
        self.assertEqual(scores["full_test_set"]["missing_preds"], 2)
        self.assertEqual(scores["unique_prototypes"]["missing_preds"], 1)
        for cohort in scores.values():
            for key in ("Accuracy", "F1", "Recall", "MAE", "RMSE", "R2"):
                self.assertIsNone(cohort[key])
        json.dumps(scores, allow_nan=False)
        with self.assertRaises(ValueError):
            metrics.add(0, .1, None)
        with self.assertRaises(ValueError):
            metrics.add(float("nan"), .1)

    def test_undefined_and_zero_scores_are_distinct(self):
        metrics = DiscoveryMetrics()
        metrics.add(-1, 1)
        scores = metrics.summary()["full_test_set"]
        self.assertIsNone(scores["F1"])
        self.assertIsNone(scores["R2"])
        self.assertEqual(scores["Recall"], 0)
        metrics.add(1, -1)
        self.assertEqual(metrics.summary()["full_test_set"]["F1"], 0)
        for pred, expected in ((.2, 1.), (.3, 0.)):
            metrics = DiscoveryMetrics()
            metrics.add(.2, pred)
            metrics.add(.2, pred)
            self.assertEqual(metrics.summary()["full_test_set"]["R2"], expected)

    def test_published_comparison_cohort(self):
        path = Path(__file__).resolve().parents[1] / "matfm_live/data/discovery_ranks.json"
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        models = snapshot["models"]
        self.assertEqual(len(models), 66)
        self.assertEqual(len({m["key"] for m in models}), len(models))
        self.assertEqual(sum(m["rmsd_auc"] is not None for m in models), 58)
        for m in models:
            for cohort, n in snapshot["sizes"].items():
                self.assertEqual(sum(m[cohort][k] for k in ("TP", "FP", "TN", "FN")), n)
        chg = next(m for m in models if m["key"] == "chgnet-0.3.0")
        self.assertEqual(chg["full_test_set"]["F1"], .610)
        self.assertEqual(chg["unique_prototypes"]["F1"], .611)
        self.assertEqual(chg["rmsd_auc"], .6160)
