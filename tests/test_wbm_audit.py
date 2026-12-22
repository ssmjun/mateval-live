"""Replay validation with synthetic streams, without models, cached data or a network."""
import json
from unittest import TestCase
from unittest.mock import patch

from matfm_live import wbm_data
from matfm_live.ranking import compare
from matfm_live.wbm_audit import audit_wbm
from matfm_live.wbm_eval import Scores


def journal(n=2, convention="mp2020", failures=(), outliers=(), unique_ids=None):
    capture = n if n <= 96 else 3
    protocol = dict(optimizer="FIRE", cell_filter="FrechetCellFilter", fmax=.05, max_steps=500)
    events = [
        dict(type="task", task="WBM", model="custom", scope="sample", total=n,
             steps=500, capture=capture, dataset=wbm_data.provenance(n), protocol=protocol),
        dict(type="phase", stage="model"),
        dict(type="phase", stage="dataset", file="2026-11-19-wbm-summary.csv.gz"),
        dict(type="phase", stage="relax", inputs="wbm_initial_atoms",
             labels="wbm_summary", convention=convention),
    ]
    scores = Scores(convention is not None)
    for index in range(n):
        mid = f"wbm-1-{index+1}"
        name = "Si"
        captured = index < capture
        events.append(dict(type="crystal", id=mid, name=name,
                           symbols=[name] if captured else [], energy_convention=convention))
        target = -2. if index % 2 == 0 else 2.
        unique = index % 2 == 0 if unique_ids is None else index in unique_ids
        row = dict(type="result", id=mid, name=name, target=target, dft_formation=-1.,
                   unique_prototype=unique, formation=None, hull=None, mae=None,
                   energy=None, rms=None, fmax=None, auc=None, steps=0, converged=None)
        if index in failures:
            row.update(failure="최적화 · ValueError")
        else:
            excluded = index in outliers
            row.update(energy=1.1 if excluded else -4., fmax=.01, steps=1, n_steps=0,
                       converged=True, auc=.5, rms=.025, symmetry=[[227, 227, 227, 0], None])
            if captured:
                coords = dict(xyz=[[0., 0., 0.]], cell=[[4., 0., 0.], [0., 4., 0.], [0., 0., 4.]])
                row.update(reference=dict(symbols=[name], **coords))
                live = target + (5100 if excluded else 0)
                events.append(dict(type="frame", id=mid, energy=row["energy"], fmax=.01, step=1,
                                   hull=live if convention == "mp2020" else None, **coords))
            if convention is not None:
                if excluded:
                    row.update(formation=4.1, excluded=True)
                else:
                    row.update(formation=-1., hull=target, mae=0.)
        scores.add(row)
        events.append(row)
    report = scores.report()
    metrics = report["metrics"]
    events.append(dict(type="summary", n=n, audit=report, auc=metrics["rmsd_auc"],
                       f1=metrics.get("f1"), mae=metrics.get("mae"),
                       n_converged=metrics["n_converged"]))
    return json.loads(json.dumps(events, allow_nan=False))


def score(events):
    return audit_wbm(events, events[0], events[-1])


class WbmReplayTests(TestCase):
    def test_replay_sample_without_local_assets(self):
        with patch.object(wbm_data, "_get", side_effect=AssertionError("network or cache access")):
            report = score(journal())
            self.assertEqual(report["status"], "complete")
            self.assertEqual(report["scope"], "wbm_sample")
            self.assertEqual(report["primary"], "f1")
            self.assertEqual(report["calls"], 2)
            self.assertEqual(report["metrics"]["f1"], 1)
            self.assertEqual(score(journal(convention="mp_raw"))["metrics"]["f1"], 1)
            geometry_only = score(journal(convention=None))
            self.assertEqual(geometry_only["primary"], "rmsd_auc")
            self.assertEqual(geometry_only["discovery"], {})
            self.assertEqual(geometry_only["metrics"]["rmsd_auc"], .5)

    def test_large_sample_captures_only_three_and_keeps_missing(self):
        events = journal(97, failures=(1, 44), outliers=(0, 55))
        report = score(events)
        self.assertEqual(report["n"], 97)
        self.assertEqual(report["metrics"]["failed"], 2)
        self.assertEqual(report["metrics"]["excluded"], 2)
        self.assertEqual(report["discovery"]["full_test_set"]["missing_preds"], 4)
        self.assertEqual(report["discovery"]["unique_prototypes"]["missing_preds"], 2)
        self.assertEqual(report["metrics"]["rmsd_auc"], 95 * .5 / 97)
        self.assertEqual(sum(e["type"] == "frame" for e in events), 2)
        with self.assertRaises(ValueError):
            score(journal(failures=(0, 1)))

    def test_provisional_rank_uses_every_sampled_row(self):
        # A missing second positive reduces F1 only in the all-row cohort.
        report = score(journal(3, failures=(2,), unique_ids=(0,)))
        self.assertEqual(report["discovery"]["unique_prototypes"]["F1"], 1.)
        comp = compare(report)
        self.assertEqual(set(comp["ranks"]), {"sample_f1"})
        self.assertTrue(comp["provisional"])
        self.assertEqual(comp["sample_n"], 3)
        self.assertEqual(comp["ranks"]["sample_f1"]["score"], .667)
        self.assertEqual(compare(score(journal(1, convention=None))), {})
        self.assertEqual(compare(score(journal(1, outliers=(0,)))), {})
        for change in ({"n": 0}, {"n": True}, {"n": wbm_data.TOTAL}, {"n": 3.0},
                       {"reference_sha256": None}, {"reference_sha256": "invalid"},
                       {"reference_sha256": wbm_data.FULL_REFERENCE_SHA256},
                       {"discovery": {}}, {"energy_compatible": False}):
            self.assertEqual(compare(report | change), {})
        for key, value in (("failed", 3), ("missing_preds", 3), ("f1", None)):
            bad = report | {"metrics": report["metrics"] | {key: value}}
            self.assertEqual(compare(bad), {})

    def test_scope_separation_and_full_reference_digest(self):
        events = journal()
        events[0]["scope"] = "full"
        with self.assertRaises(ValueError):
            score(events)
        # Exercise both full-set paths using a tiny stand-in for the pinned reference.
        digest = events[-1]["audit"]["reference_sha256"]
        with patch.object(wbm_data, "TOTAL", 2):
            events[0]["dataset"] = wbm_data.provenance(2)
            with self.assertRaises(ValueError):
                score(events)
            with patch.object(wbm_data, "FULL_REFERENCE_SHA256", digest):
                events[0]["dataset"] = wbm_data.provenance(2)
                self.assertEqual(score(events)["scope"], "wbm_full")

    def test_mismatch_in_any_scoring_input_is_rejected(self):
        for i, field, replacement in [
            (0, "steps", 501), (0, "capture", 1), (0, "dataset", {}),
            (0, "protocol", {}), (3, "convention", None),
            (4, "id", "wbm-1-3"), (4, "energy_convention", None),
            (5, "step", 2), (5, "energy", -3.), (5, "xyz", [[float("nan"), 0., 0.]]),
            (5, "hull", -1.), (5, "cell", [[1., 1., 1.]]),
            (6, "dft_formation", None), (6, "unique_prototype", "False"),
            (6, "formation", -1.001), (6, "target", -2.1), (6, "auc", .1),
            (6, "mae", 1.), (6, "n_steps", 1), (6, "converged", False),
            (6, "reference", {}), (6, "rms", -.1), (6, "failure", "failed"),
            (6, "symmetry", [[0, 227, 227, 0], None]), (6, "excluded", True),
            (-1, "f1", .99), (-1, "audit", {}), (-1, "n", 1),
        ]:
            with self.subTest(i=i, field=field), self.assertRaises(ValueError):
                events = journal()
                events[i][field] = replacement
                score(events)

    def test_summary_and_order_checks(self):
        for key in ("reference_sha256", "metrics", "symmetry", "discovery"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                events = journal()
                events[-1]["audit"][key] = None
                score(events)
        # Optional download progress events do not affect the measured cohort.
        for i, entry in enumerate(journal()):
            if entry.get("stage") == "dataset":
                continue
            with self.subTest(removed=i), self.assertRaises(ValueError):
                events = journal()
                del events[i]
                score(events)
        events = journal()
        events[4:10] = events[7:10] + events[4:7]
        with self.assertRaises(ValueError):
            score(events)
