"""Matched WBM comparisons use exact decisions for the same material IDs."""
import hashlib
import math
import unittest
from unittest.mock import patch

from matfm_live import subset
from matfm_live.discovery_runner import _load
from matfm_live.ranking import compare, mae_reference
from matfm_live.audit import evaluate
from matfm_live.wbm_data import reference_bytes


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
            self.assertEqual(model["missing_preds"], 3 if model["key"] == "eqv2-s-dens-mp" else 0)
            self.assertGreaterEqual(model["rmse"], model["mae"])
            for metric in ("precision", "recall", "accuracy"):
                self.assertTrue(0 <= model[metric] <= 1)

        # Pinned parity rows, independently calculated from the released energies.
        peers = {model["key"]: model for model in models}
        chg = peers["chgnet-0.3.0"]
        self.assertEqual((chg["precision"], chg["recall"], chg["accuracy"]),
                         (8 / 9, 8 / 10, 93 / 96))
        self.assertAlmostEqual(chg["mae"], 31.570666666666668)
        self.assertAlmostEqual(chg["rmse"], 55.40917462087543)
        dpa = peers["dpa-4.0.1-pro-mptrj"]
        self.assertAlmostEqual(dpa["mae"], 22.71335416666667)
        self.assertAlmostEqual(dpa["rmse"], 54.83839767216033)

    def test_arbitrary_ids_use_mev_and_only_available_regression_pairs(self):
        report, _ = preview()
        report.update(scope="wbm_sample", reference_sha256="a"*64,
                      discovery={"full_test_set": {"F1": 2/3}})
        report["metrics"].update(failed=0, excluded=0, missing_preds=0)
        report["comparison"] = compare(report)
        # Last ID, first nine IDs and a masked outlier exercise non-preview
        # indexing and both ends of the decision and error snapshots.
        rows = [
            dict(type="result", id="wbm-5-23308", target=192.635, hull=-1.),
            dict(type="result", id="wbm-1-9", target=-159.192, hull=-2.),
            dict(type="result", id="wbm-5-11353", target=5311.926, hull=3.),
        ]
        result = subset.matched_comparison(report, rows)
        chg = next(m for m in result["models"] if m["key"] == "chgnet-0.3.0")
        self.assertEqual(chg["missing_preds"], 1)
        self.assertEqual(chg["accuracy"], 1.)
        self.assertAlmostEqual(chg["mae"], (176.872 + 80.756) / 2)
        self.assertAlmostEqual(chg["rmse"], math.sqrt((176.872**2 + 80.756**2) / 2))
        ids = subset._decisions()[0]
        masked = subset._regression([ids["wbm-5-11353"], ids["wbm-5-13278"]])
        self.assertEqual(masked["chgnet-0.3.0"], (None, None, 2))

    def test_unavailable_error_files_preserve_classification(self):
        report, rows = preview()
        digests = list(subset._ERROR_SHA256)
        digests[1] = "0" * 64
        with patch.object(subset, "_ERROR_SHA256", digests):
            result = subset.matched_comparison(report, rows)
        self.assertEqual(result["rank"], 52)
        models = result["models"]
        self.assertEqual(sum(m["mae"] is None for m in models), 8)
        with patch.object(subset, "_error_file", side_effect=FileNotFoundError):
            partial = subset.matched_comparison(report, rows)
        self.assertEqual(partial["rank"], 52)
        self.assertTrue(all(m["mae"] is m["rmse"] is m["missing_preds"] is None
                            for m in partial["models"]))
        self.assertEqual([m["accuracy"] for m in partial["models"]],
                         [m["accuracy"] for m in models])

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

    def test_mae_without_stable_predictions_or_f1(self):
        first = _load("inputs")[0]
        mid = first["id"]
        ref = _load("references")[mid]
        target = 1000 * ref["hull"]
        energy = ref["element_ref_per_atom"] + ref["hull_reference"] + ref["hull"]
        events = [
            dict(type="task", task="WBM", total=1, steps=1),
            dict(type="crystal", id=mid, symbols=first["numbers"], energy_convention="mp2020"),
            dict(type="frame", id=mid, step=1, xyz=first["positions"], cell=first["cell"],
                 energy=energy, fmax=0., hull=target),
            dict(type="result", id=mid, target=target, hull=target, converged=True, rms=0.,
                 auc=1., mae=0.),
            dict(type="summary", n=1, n_converged=1, auc=1., mae=0., f1=None),
        ]
        result = evaluate(events)
        self.assertEqual(result["status"], "complete")
        self.assertNotIn("comparison", result)
        self.assertEqual(result["mae_reference"],
                         dict(best=.216, as_of="2026-12-22", scope="wbm_subset", n=1, peers=57, score=0.))
        with patch.object(subset, "_error_file", side_effect=FileNotFoundError):
            missing = evaluate(events)
        self.assertEqual(missing["status"], "complete")
        self.assertNotIn("mae_reference", missing)

    def test_sample_mae_uses_cached_peer_scores_and_checks_ids(self):
        report, rows = preview()
        report.update(task="WBM", unit="meV/atom")
        report["metrics"]["mae"] = 17.89234
        report["comparison"]["matched"] = subset.matched_comparison(report, rows)
        with patch.object(subset, "_regression", side_effect=AssertionError("repeated decoding")):
            result = mae_reference(report, rows)
            self.assertAlmostEqual(result["best"], .8466666666666667)
            self.assertEqual((result["score"], result["peers"]), (17.89234, 57))
            for mid in ("not-wbm", rows[2]["id"], "wbm-5-23308"):
                self.assertIsNone(mae_reference(report, [rows[0] | dict(id=mid), *rows[1:]]))
            report["comparison"]["as_of"] = "2024-01-01"
            self.assertIsNone(mae_reference(report, rows))

    def test_sample_mae_verifies_digest_and_does_not_require_f1(self):
        report, rows = preview()
        row = rows[0] | dict(hull=20., dft_formation=-1., unique_prototype=True)
        digest = hashlib.sha256(reference_bytes(row["id"], -1., row["target"]/1000, True)).hexdigest()
        report.update(task="WBM", unit="meV/atom", n=1, scope="wbm_sample", reference_sha256=digest,
                      discovery={"full_test_set": dict(F1=None)},
                      metrics=dict(mae=.32, tp=0, tn=1, fp=0, fn=0, failed=0, excluded=0, missing_preds=0))
        report.pop("comparison")
        result = mae_reference(report, [row])
        self.assertEqual((result["scope"], result["best"], result["score"]), ("wbm_sample", .216, .32))
        self.assertIsNone(mae_reference(report, [row | dict(id="wbm-5-23308")]))
        with patch.object(subset, "_decisions", side_effect=AssertionError("unexpected lookup")):
            report["metrics"]["mae"] = math.nextafter(20., math.inf)
            self.assertIsNone(mae_reference(report, [row]))
