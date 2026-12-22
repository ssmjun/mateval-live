"""The DynaMat beta snapshot is separate from WBM stability and geometry metrics."""
import hashlib
import math
import unittest
from collections import Counter

from matfm_live.ranking import _data
from scripts.build_md_ranks import calculate_cmds


class MdRanksTests(unittest.TestCase):
    def test_snapshot_cohort(self):
        md = _data("md")
        discovery = _data("discovery")
        self.assertEqual(md["commit"], discovery["commit"])
        self.assertEqual(md["as_of"], "2026-12-22")
        for source in ("source", "labels", "scoring"):
            self.assertIn(md["commit"], md[source])
        self.assertEqual((md["benchmark"], md["n_systems"], md["duration_ps"], md["ensemble"]),
                         ("DynaMat", 8, 20, "NVT"))
        self.assertTrue(md["beta"])
        force_models = {m["key"]: m["name"] for m in discovery["models"] if m["has_forces"]}
        models = md["models"]
        self.assertEqual(len(models), 54)
        self.assertEqual(set(force_models) - {m["key"] for m in models},
                         {"alignn-ff-mptrj", "gxtnet-s-oam", "mobius-oam"})
        self.assertEqual(Counter(m["timing_source"] for m in models), {"runner": 44, "estimated": 10})
        for m in models:
            self.assertEqual(force_models[m["key"]], m["name"])
            self.assertTrue(m["hardware"])
            self.assertTrue(0 <= m["pressure_mae"] < math.inf)
            self.assertFalse(any("rmse" in key for key in m))

    def test_all_published_components_and_default_scores(self):
        models = _data("md")["models"]
        self.assertEqual(models, sorted(models, key=lambda m: (-m["cmds"], m["key"])))
        for row in models:
            self.assertAlmostEqual(calculate_cmds(row), row["cmds"], places=14)
        # Fingerprint score order at the site's three displayed decimal places.
        column = ",".join(f"{m['key']}={m['cmds']:.3f}" for m in models)
        self.assertEqual(hashlib.sha256(column.encode()).hexdigest(),
                         "db58aaabdd63578cfc762300c3f668da182baea7550200feb6c928c5ac939214")
        self.assertEqual(models[0]["key"], "ilmlip-xl-oam-mpa")
        self.assertAlmostEqual(models[0]["cmds"], .8450139031800205)
        chgnet = next(m for m in models if m["key"] == "chgnet-0.3.0")
        self.assertEqual([chgnet[k] for k in ("vdos_error", "adf_error", "pressure_score",
                                               "pressure_mae", "run_time_sec")],
                         [23.6341, 8.7387, .4497, .933, 15780.56])
        self.assertAlmostEqual(chgnet["cmds"], .6055569516158258)

    def test_log_speed_clipping_and_weights(self):
        row = dict(vdos_error=0., adf_error=0., pressure_score=1., run_time_sec=500)
        self.assertAlmostEqual(calculate_cmds(row), 1.)
        self.assertAlmostEqual(calculate_cmds(row | dict(vdos_error=100)), .7)
        self.assertAlmostEqual(calculate_cmds(row | dict(adf_error=100)), .8)
        self.assertAlmostEqual(calculate_cmds(row | dict(pressure_score=0)), .7)
        self.assertAlmostEqual(calculate_cmds(row | dict(run_time_sec=math.sqrt(800*55000))), .9)
        self.assertAlmostEqual(calculate_cmds(row | dict(run_time_sec=100000)), .8)
        for change in (dict(pressure_score=1.1), dict(vdos_error=-1), dict(adf_error=math.nan),
                       dict(run_time_sec=0), dict(run_time_sec=None)):
            with self.assertRaises(ValueError):
                calculate_cmds(row | change)
