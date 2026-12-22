"""Check eligibility, comparison cohorts, tie precision and competition ranks."""
import hashlib
import math
import unittest

from matfm_live.ranking import _data, compare, mae_reference
from matfm_live.wbm_data import FULL_REFERENCE_SHA256, TOTAL


def matbench(task, **metrics):
    return dict(status="complete", scope="five_folds", task=task, metrics=metrics)


def full_report():
    return dict(status="complete", scope="wbm_full", n=TOTAL,
                reference_sha256=FULL_REFERENCE_SHA256,
                discovery={"full_test_set": {"F1": .61044560655},
                           "unique_prototypes": {"F1": .611338714}},
                metrics={"rmsd_auc": .61603})


def oxide_report():
    # Counts from the 96-oxide CHGNet preview.
    return dict(status="complete", kind="discovery", scope="wbm_subset",
                energy_compatible=True, n=96, steps=80, calls=7680,
                metrics=dict(f1=.8, tp=8, fp=2, fn=2, tn=84, rmsd_auc=.60068))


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

    def test_unique_prototype_board_uses_model_card_precision_and_units(self):
        report = full_report()
        # These deliberately differ from the full-test summary and its meV values.
        report["metrics"].update(mae=101., rmse=113., missing_preds=19)
        report["discovery"]["unique_prototypes"].update(
            F1=.94049, MAE=.01649, RMSE=.06451, Precision=.93452,
            Recall=.94606, Accuracy=.98131, missing_preds=7)
        comp = compare(report)
        board, rank = comp["board"], comp["ranks"]["unique_prototypes"]
        self.assertEqual(board["current"], dict(score=.94, mae=16, rmse=65, precision=.935,
                                               recall=.946, accuracy=.981, missing_preds=7))
        peers = board["models"]
        self.assertEqual(len(peers), 57)
        self.assertEqual(board["current"]["score"], rank["score"])
        self.assertEqual(sum(m["score"] == rank["score"] for m in peers), rank["tied"])
        self.assertEqual(peers, sorted(peers, key=lambda m: (-m["score"], m["key"])))
        cards = {m["key"]: m for m in _data("discovery")["models"] if m["has_forces"]}
        self.assertEqual({m["key"] for m in peers}, cards.keys())
        for peer in peers:
            model = cards[peer["key"]]
            group = model["unique_prototypes"]
            self.assertEqual(peer, dict(key=model["key"], name=model["name"], score=group["F1"],
                                        mae=round(1000 * group["MAE"]), rmse=round(1000 * group["RMSE"]),
                                        precision=group["Precision"], recall=group["Recall"],
                                        accuracy=group["Accuracy"], missing_preds=group["missing_preds"]))

    def test_board_requires_ranked_full_wbm_unique_prototypes(self):
        report = full_report()
        report["discovery"]["unique_prototypes"]["F1"] = None
        self.assertNotIn("board", compare(report))
        self.assertNotIn("board", compare(full_report() | {"reference_sha256": "0"*64}))
        self.assertNotIn("board", compare(oxide_report()))
        self.assertNotIn("board", compare(matbench("matbench_steels", mae=78.)))

    def test_oxide_f1_is_contextual_only(self):
        comparison = compare(oxide_report())
        self.assertTrue(comparison["provisional"])
        self.assertEqual(comparison["primary"], "sample_f1")
        self.assertEqual(comparison["sample_n"], 96)
        self.assertEqual(comparison["reference_metric"], "unique_prototypes")
        self.assertEqual(set(comparison["ranks"]), {"sample_f1"})
        rank = comparison["ranks"]["sample_f1"]
        self.assertEqual((rank["score"], rank["rank"], rank["total"]), (.800, 42, 58))
        self.assertEqual((rank["peers"], rank["tied"]), (57, 0))
        tied = oxide_report() | dict(metrics=dict(f1=.94, tp=47, fp=3, fn=3, tn=43))
        top = compare(tied)["ranks"]["sample_f1"]
        self.assertEqual((top["rank"], top["tied"]), (1, 3))
        self.assertNotIn("provisional", compare(full_report()))
        self.assertNotIn("provisional", compare(matbench("matbench_steels", mae=78.)))

    def test_single_oxide_and_zero_are_allowed_when_defined(self):
        one = oxide_report() | dict(n=1, calls=80)
        one["metrics"] = dict(f1=0., tp=0, fp=1, fn=0, tn=0)
        self.assertEqual(compare(one)["ranks"]["sample_f1"]["rank"], 58)
        one["metrics"] = dict(f1=1., tp=1, fp=0, fn=0, tn=0)
        self.assertEqual(compare(one)["ranks"]["sample_f1"]["rank"], 1)

    def test_reject_invalid_preview_context(self):
        for value in (None, math.nan, math.inf, False, -1., 1.1, "0.8"):
            report = oxide_report()
            report["metrics"]["f1"] = value
            self.assertEqual(compare(report), {})
        for update in (dict(n=0), dict(n=97), dict(n=96.), dict(n=True), dict(n=95),
                       dict(calls=0), dict(reference_sha256=FULL_REFERENCE_SHA256),
                       dict(energy_compatible=False), dict(kind="classification"),
                       dict(metrics={"f1": .8}), dict(status="partial")):
            self.assertEqual(compare(oxide_report() | update), {})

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

    def test_full_mae_reference_is_force_only_full_set_at_public_precision(self):
        report = full_report() | dict(task="WBM", kind="discovery", energy_compatible=True,
                                      unit="meV/atom", metrics=dict(mae=19.61))
        report["discovery"] = {"full_test_set": dict(MAE=.01961), "unique_prototypes": dict(MAE=.111)}
        self.assertEqual(mae_reference(report), dict(scope="wbm_full", n=TOTAL, as_of="2026-12-22",
                                                    best=16, score=20, peers=57))
        for update in (dict(status="failed"), dict(energy_compatible=False), dict(n=TOTAL-1),
                       dict(reference_sha256="1"*64), dict(unit="eV/atom"), dict(task="other"),
                       dict(scope="wbm_sample"), dict(comparison=dict(as_of="2020-01-01"))):
            with self.subTest(update=update):
                self.assertIsNone(mae_reference(report | update))
        for mae in (None, False, -1, 20.001, math.inf, math.nan):
            self.assertIsNone(mae_reference(report | dict(metrics=dict(mae=mae))))
