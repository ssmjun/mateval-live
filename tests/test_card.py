"""Tests of an optional, read-only Discovery card import."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from matfm_live.discovery_import import read_card


@unittest.skipUnless(importlib.util.find_spec("yaml"), "requires PyYAML")
class ReportedCardTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "card.yml"

    def test_scopes_and_units(self):
        text = """model_name: Example
model_version: v1
authors: [Private Author]
metrics:
  discovery:
    full_test_set: {F1: 0.5, MAE: 0.3}
    unique_prototypes: {F1: 0, missing_preds: 2}
  geo_opt: {rmsd_auc: 0.9}
  phonons:
    kappa_103: {κ_SRME: 1.2, κ_SRD: -0.6}
  md: {energy_rmse: 16.0, rdf_error: 13.4}
  diatomics: {pbe_energy_mae: 2.3, pbe_force_mae: null}
"""
        self.path.write_bytes(text.encode())
        card = read_card(self.path)
        self.assertEqual(len(card["groups"]), 6)
        self.assertEqual(card["sha256"], hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual(card["scope"], "reported_reference")
        self.assertEqual(card["groups"][0]["metrics"][1]["unit"], "eV/atom")
        self.assertEqual(card["groups"][1]["metrics"][0]["value"], 0)
        self.assertEqual(card["groups"][4]["metrics"][1]["unit"], "%")
        self.assertNotIn("Private Author", json.dumps(card))

    def test_invalid(self):
        for body in ("{}", "md: {n_systems: false}", "geo_opt: {rmsd_auc: 12}",
                     "md: {energy_rmse: .nan}", "md: {energy_rmse: 1, energy_rmse: 2}",
                     "md: &x [*x]", "md: !!python/object:example.Object {}"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.path.write_text("model_name: Test\nmetrics:\n  " + body, encoding="utf8")
                read_card(self.path)

    def test_missing_and_oversize(self):
        with self.assertRaises(ValueError):
            read_card(self.path)
        self.path.write_bytes(b"- " * 300000)
        with self.assertRaisesRegex(ValueError, "512 KiB"):
            read_card(self.path)
