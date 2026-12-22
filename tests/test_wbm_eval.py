"""Local WBM runner checks with tiny synthetic fixtures and the ASE EMT calculator."""
import csv
import gzip
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matfm_live import wbm_data, wbm_eval
from matfm_live.audit import evaluate


class ScopeTests(unittest.TestCase):
    def test_scope_and_step_budgets(self):
        settings = wbm_eval.scope_settings
        self.assertEqual(settings("preview"), (3, 80))
        self.assertEqual(settings("sample", 1), (1, 500))
        self.assertEqual(settings("full"), (wbm_data.TOTAL, 500))
        for args in (("preview", 97), ("sample", 0), ("sample", True),
                     ("sample", wbm_data.TOTAL), ("sample", 2, 80),
                     ("full", 96), ("full", None, 499), ("unknown",)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                settings(*args)


@unittest.skipUnless(all(find_spec(pkg) for pkg in ("ase", "moyopy", "pymatgen", "numpy")),
                     "Install the discovery extra for the local EMT relaxation")
class RelaxationTests(unittest.TestCase):
    def test_emt_relaxes_cell_and_exports_predictions(self):
        from ase.build import bulk
        from ase.calculators.emt import EMT
        from pymatgen.io.ase import AseAtomsAdaptor

        # The four-site copper cell starts under tensile strain. Si is
        # unsupported by EMT and exercises per-material failure handling.
        fixtures = []
        for index, element in enumerate(("Si", "Cu"), 1):
            atoms = bulk(element, "fcc", a=3.75, cubic=True)
            row = dict(id=f"wbm-1-{index}", formula=element, source="wbm_initial_atoms",
                       numbers=atoms.numbers.tolist(), positions=atoms.positions.tolist(),
                       cell=atoms.cell.array.tolist())
            reference = dict(structure=AseAtomsAdaptor.get_structure(atoms).as_dict(),
                             formation=0., hull=0., unique_prototype=index == 2,
                             element_ref_total=0., element_ref_per_atom=0., hull_reference=0.,
                             n_atoms=len(atoms), source="wbm_summary")
            fixtures.append((row, reference))

        def emit(kind, **fields):
            events.append(dict(type=kind, **fields))

        # A synthetic zero reference exercises the energy writer. This does
        # not assign real Materials Project reference energies to EMT.
        events = []
        with TemporaryDirectory() as tmp, patch.object(wbm_data, "iter_wbm", return_value=fixtures):
            wbm_eval.run(emit, lambda: (EMT(), "mp2020"), "cpu", "sample", 2, "emt", tmp)
            with gzip.open(Path(tmp) / "wbm-discovery.csv.gz", "rt") as stream:
                energies = list(csv.DictReader(stream))
            with gzip.open(Path(tmp) / "wbm-geo-opt.jsonl.gz", "rt") as stream:
                structures = [json.loads(line) for line in stream]

        report = evaluate(json.loads(json.dumps(events, allow_nan=False)))
        self.assertEqual(report["status"], "complete", report.get("reason"))
        self.assertEqual(report["scope"], "wbm_sample")
        if report["metrics"]["f1"] is None:
            self.assertNotIn("comparison", report)
        else:
            self.assertTrue(report["comparison"]["provisional"])
            self.assertEqual(set(report["comparison"]["ranks"]), {"sample_f1"})
        self.assertEqual(report["metrics"]["failed"], 1)
        self.assertEqual(report["metrics"]["missing_preds"], 1)
        self.assertEqual(report["metrics"]["matched"], 1)
        self.assertEqual(report["metrics"]["n_converged"], 1)
        self.assertEqual(report["discovery"]["unique_prototypes"]["missing_preds"], 0)
        for sym in report["symmetry"].values():
            self.assertEqual(sym["n_structures"], 1)
            self.assertEqual(sym["symmetry_match"], 1.)
        failed, result = (e for e in events if e["type"] == "result")
        self.assertIn("failure", failed)
        frames = [e for e in events if e["type"] == "frame" and e["id"] == result["id"]]
        self.assertEqual(len(frames), result["n_steps"] + 1)
        self.assertGreater(len(frames), 1)
        self.assertLess(len(frames), 501)
        self.assertLess(result["fmax"], .05)
        self.assertLess(frames[-1]["cell"][0][0], frames[0]["cell"][0][0])
        self.assertEqual(energies[0], {"material_id": failed["id"], "e_form_per_atom": ""})
        self.assertEqual(energies[1]["material_id"], result["id"])
        self.assertEqual(float(energies[1]["e_form_per_atom"]), result["formation"])
        self.assertEqual(len(structures), 1)
        self.assertEqual(structures[0]["material_id"], result["id"])
        self.assertEqual(structures[0]["n_steps"], result["n_steps"])
        self.assertAlmostEqual(structures[0]["energy"], result["energy"] * 4)
