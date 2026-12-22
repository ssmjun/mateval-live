"""Small offline checks. No model checkpoint, GPU or downloads required."""
import importlib.util
import json
import unittest

from matfm_live.discovery_runner import _load, _score, _summary, run

HAS_DISCOVERY = all(importlib.util.find_spec(mod) for mod in ("ase", "pymatgen"))


class DiscoveryTest(unittest.TestCase):
    def test_preview_pairs(self):
        rows = _load("inputs")
        refs = _load("references")
        self.assertEqual(len(rows), 96)
        self.assertEqual({row["id"] for row in rows}, set(refs))
        for row in rows:
            ref = refs[row["id"]]
            self.assertAlmostEqual(ref["formation"] - ref["hull_reference"], ref["hull"])
            self.assertEqual(len(row["positions"]), len(ref["structure"]["sites"]))

    def test_undefined_f1(self):
        row = dict(auc=0.8, mae=1, target=5, hull=4, converged=True)
        self.assertIsNone(_summary([row])["f1"])

    @unittest.skipUnless(HAS_DISCOVERY, "requires Discovery dependencies")
    def test_dft_self_match(self):
        from ase import Atoms
        from pymatgen.core import Structure

        ref = _load("references")["wbm-4-26499"]
        st = Structure.from_dict(ref["structure"])
        atoms = Atoms(symbols=[s.specie.symbol for s in st], positions=st.cart_coords,
                      cell=st.lattice.matrix, pbc=True)
        result = _score(atoms, ref, hull=None, fmax=0.05)
        self.assertAlmostEqual(result["auc"], 1)
        self.assertAlmostEqual(result["rms"], 0)
        self.assertTrue(result["converged"])
        self.assertIsNone(result["mae"])

    @unittest.skipUnless(HAS_DISCOVERY, "requires Discovery dependencies")
    def test_budget_and_energy_conventions(self):
        import numpy as np
        from ase.calculators.calculator import Calculator

        class Static(Calculator):
            calls = 0

            def calculate(self, atoms, properties, system_changes):
                self.calls += 1
                self.results = dict(energy=-7.0 * len(atoms), forces=np.zeros((len(atoms), 3)),
                                    stress=np.zeros(6))

        for compatible in (False, True):
            model = Static()
            events = []
            run(lambda kind, **kw: events.append(dict(type=kind, **kw)),
                factory=lambda: (model, "mp2020") if compatible else model,
                limit=2, steps=3)
            json.dumps(events, allow_nan=False)
            self.assertEqual(model.calls, 6)
            self.assertEqual(sum(e["type"] == "frame" for e in events), 6)
            self.assertEqual(events[-1]["mae"] is not None, compatible)
            if not compatible:
                self.assertTrue(all(e.get("hull") is None for e in events))
                self.assertIsNone(events[-1]["f1"])
