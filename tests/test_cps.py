"""Validate the pinned Discovery site's default CPS and its inputs."""
import hashlib
import json
import math
import unittest

from scripts.build_discovery_ranks import OUTPUT, calculate_cps


class DiscoveryCpsTests(unittest.TestCase):
    def test_default_weights_and_missing_inputs(self):
        self.assertEqual(calculate_cps(1, 1, 0), 1)
        self.assertEqual(calculate_cps(0, 0, 2), 0)
        self.assertEqual(calculate_cps(1, 0, 2), .5)
        self.assertEqual(calculate_cps(0, 1, 2), .1)
        self.assertEqual(calculate_cps(0, 0, 0), .4)
        for index, maximum in enumerate((1, 1, 2)):
            for invalid in (None, False, "0.5", math.nan, math.inf, -.01, maximum + .01):
                with self.subTest(index=index, invalid=invalid):
                    scores = [.9, .7, .25]
                    scores[index] = invalid
                    self.assertIsNone(calculate_cps(*scores))

    def test_published_thermal_errors_and_unique_prototype_scores(self):
        snapshot = json.loads(OUTPUT.read_bytes())
        models = {m["key"]: m for m in snapshot["models"]}
        self.assertEqual(len(models), 66)
        self.assertEqual(sum(m["cps"] is not None for m in models.values()), 57)
        for key, row in models.items():
            with self.subTest(model=key):
                self.assertEqual(row["cps"], calculate_cps(
                    row["unique_prototypes"]["F1"], row["rmsd_auc"], row["kappa_srme"]))
        chgnet = models["chgnet-0.3.0"]
        self.assertEqual((chgnet["kappa_srme"], chgnet["cps"]), (1.7167, .42376))
        self.assertIsNone(models["bowsr"]["kappa_srme"])
        self.assertIsNone(models["bowsr"]["cps"])
        # Rounding to four places would make these distinct scores a tie.
        self.assertEqual(models["hyff-mat-pro-v1.5"]["cps"], .93728)
        self.assertEqual(models["dpa-4.1-max-oam-pft"]["cps"], .93726)

    def test_all_prior_snapshot_fields_unchanged(self):
        snapshot = json.loads(OUTPUT.read_bytes())
        for model in snapshot["models"]:
            del model["kappa_srme"], model["cps"]
        previous = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n"
        self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(),
                         "2664e2c1610dba0dbadbc3656540624749fc78fb11d05deab8d9835a086ff07f")
