"""Check eligibility, comparison cohorts, tie precision and competition ranks."""
import hashlib
import math
import unittest

from matfm_live.ranking import _data, compare
from matfm_live.wbm_data import FULL_REFERENCE_SHA256, TOTAL


def matbench(task, **metrics):
    return dict(status="complete", scope="five_folds", task=task, metrics=metrics)


def full_report():
    return dict(status="complete", scope="wbm_full", n=TOTAL,
                reference_sha256=FULL_REFERENCE_SHA256,
                discovery={"full_test_set": {"F1": .61044560655},
                           "unique_prototypes": {"F1": .611338714}},
                metrics={"rmsd_auc": .61603})


class RankingTests(unittest.TestCase):
    def test_matbench_lower_is_better_and_rounding_preserves_ties(self):
        comp = compare(matbench("matbench_steels", mae=78.95991))
        self.assertEqual(comp["as_of"], "2026-12-22")
        self.assertIn(comp["commit"], comp["source"])
        rank = comp["ranks"]["mae"]
        self.assertEqual((rank["rank"], rank["peers"], rank["total"]), (3, 16, 17))
        self.assertTrue(rank["lower_better"])
        # The first published MAE is 75.5426. Do not rank a tiny difference
        # below the published precision as a separate place.
        tied = compare(matbench("matbench_steels", mae=75.54264))["ranks"]["mae"]
        self.assertEqual((tied["rank"], tied["tied"], tied["score"]), (1, 1, 75.5426))

    def test_classification_uses_independent_pools(self):
        report = matbench("matbench_expt_is_metal", rocauc=1., balanced_accuracy=0.)
        ranks = compare(report)["ranks"]
        self.assertEqual((ranks["rocauc"]["rank"], ranks["rocauc"]["total"]), (1, 5))
        ba = ranks["balanced_accuracy"]
        self.assertEqual((ba["rank"], ba["total"]), (10, 10))
        self.assertFalse(ba["lower_better"])
        report["metrics"]["rocauc"] = None
        self.assertEqual(set(compare(report)["ranks"]), {"balanced_accuracy"})

    def test_wbm_reports_the_three_distinct_scores(self):
        comp = compare(full_report())
        self.assertEqual(comp["as_of"], "2026-12-22")
        self.assertIn(comp["commit"], comp["source"])
        ranks = comp["ranks"]
        self.assertEqual(set(ranks), {"full_test_set", "unique_prototypes", "rmsd_auc"})
        for metric, digits, total in [("full_test_set", 3, 58),
                                      ("unique_prototypes", 3, 58), ("rmsd_auc", 4, 58)]:
            self.assertEqual(ranks[metric]["digits"], digits)
            self.assertEqual(ranks[metric]["total"], total)
            self.assertEqual(ranks[metric]["rank"], 56)
            self.assertGreaterEqual(ranks[metric]["tied"], 1)
        report = full_report()
        report["discovery"] = {}
        self.assertEqual(set(compare(report)["ranks"]), {"rmsd_auc"})
        report["metrics"]["rmsd_auc"] = math.nan
        self.assertEqual(compare(report), {})

    def test_default_discovery_table_matches_visible_f1_column(self):
        comp = compare(full_report())
        self.assertEqual(comp["leaderboard"], "https://matbench-discovery.materialsproject.org/?sort=-F1")
        self.assertTrue(comp["require_forces"])
        self.assertEqual((comp["eligible"], comp["filtered"]), (66, 57))
        scores = sorted((model[comp["primary"]][comp["metric"]]
                         for model in _data("discovery")["models"] if model["has_forces"]),
                        reverse=True)
        # The descending F1 column of all 57 visible rows on 2026-12-22.
        column = ",".join(f"{v:.3f}" for v in scores)
        self.assertEqual(hashlib.sha256(column.encode()).hexdigest(),
                         "48bccc7e56123f161e8c4a79b1a728cfb2fd5c8aeb321b93199633b3cd35aa1b")
        self.assertEqual(scores[55], .611)
        report = full_report()
        report["discovery"]["unique_prototypes"]["F1"] = .94
        tied = compare(report)["ranks"]["unique_prototypes"]
        self.assertEqual((tied["rank"], tied["tied"]), (1, 3))

    def test_no_rank_for_partial_or_unverified_reports(self):
        for status in ("partial", "failed", "invalid", "skipped"):
            self.assertEqual(compare(full_report() | {"status": status}), {})
            mb = matbench("matbench_steels", mae=78.)
            self.assertEqual(compare(mb | {"status": status}), {})
        for change in ({"scope": "wbm_sample"}, {"scope": "wbm_subset"},
                       {"n": TOTAL - 1}, {"reference_sha256": "wrong"}):
            self.assertEqual(compare(full_report() | change), {})
        self.assertEqual(compare(matbench("matbench_unknown", mae=0)), {})
        self.assertEqual(compare(matbench("matbench_steels", mae=math.inf)), {})
