"""Offline tests using the periodic table and, optionally, bundled CHGNet state."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from examples.chgnet_weights import export_stock, make_calculator
from examples.composition_weights import export_periodic_pca, make_model
from scripts.prepare_checkpoints import _write, main as prepare


def available(*modules):
    return all(importlib.util.find_spec(name) is not None for name in modules)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_never_overwrite(self):
        path = self.root / "folder" / "weights.json"
        _write(path, b"original")
        _write(path, b"other")
        self.assertEqual(path.read_bytes(), b"original")
        self.assertEqual(list(path.parent.iterdir()), [path])

    @unittest.skipUnless(available("pymatgen", "numpy", "sklearn"), "requires matbench extra")
    def test_frozen_encoder_fresh_readout(self):
        import numpy as np
        from pymatgen.core import Lattice, Structure

        path = self.root / "periodic.json"
        path.write_bytes(export_periodic_pca(3))
        a = make_model("matbench_steels", checkpoint=path, device="cpu")
        b = make_model("matbench_steels", checkpoint=path, device="cpu")
        self.assertIsNot(a, b)
        x = ["Fe", "NaCl", "Al2O3", "Si"]
        encode_a = a.build_frozen_encoder()
        a.fit(encode_a(x), [2, 4, 6, 8])
        self.assertEqual(a.predict(encode_a(x)).shape, (4,))
        cell = Structure(Lattice.cubic(5.), ["Na", "Cl"], [[0, 0, 0], [0.5] * 3])
        np.testing.assert_allclose(encode_a([cell]), encode_a(["NaCl"]))
        path.write_bytes(export_periodic_pca(6))
        c = make_model("matbench_glass", checkpoint=path, device="cpu")
        encode_c = c.build_frozen_encoder()
        c.fit(encode_c(x), [True, False, False, True])
        self.assertEqual(c.predict_proba(encode_c(x)).shape, (4, 2))
        self.assertEqual(encode_a(x).shape, (4, 6))
        self.assertEqual(encode_c(x).shape, (4, 12))

    @unittest.skipUnless(available("numpy", "sklearn"), "requires matbench extra")
    def test_fail_closed_on_bad_embeddings(self):
        path = self.root / "table.json"
        for table in ([[1]] * 117, [[float("nan")]] * 118, [[False]] * 118,
                      [[1, 2]] + [[0]] * 117, [[1e9]] * 118):
            path.write_text(json.dumps(dict(format="element-embedding-v1", vectors=table)))
            with self.assertRaises(ValueError):
                make_model("matbench_steels", checkpoint=path, device="cpu")

    @unittest.skipUnless(available("chgnet", "torch", "safetensors"), "requires chgnet extra")
    def test_chgnet_bundles_and_energy_reference(self):
        import numpy as np
        from ase.build import bulk
        from safetensors.torch import load, save

        args = ["--only", "chgnet", "--out", str(self.root)]
        prepare(args)
        folder = self.root / "chgnet"
        self.assertEqual({p.name for p in folder.glob("*.safetensors")},
                         {"chgnet-r2scan.safetensors", "chgnet-0.3.0.safetensors"})
        prepare(args + ["--include-legacy"])
        for version in ("r2scan", "0.2.0"):
            with self.subTest(version=version):
                path = folder / f"chgnet-{version}.safetensors"
                calc = make_calculator(checkpoint=path, device="cpu")
                self.assertNotIsInstance(calc, tuple)
                self.assertEqual(calc.model.version, version)
                atoms = bulk("Si", "diamond", a=5.43)
                atoms.calc = calc
                self.assertTrue(np.isfinite(atoms.get_potential_energy()))
                self.assertTrue(np.isfinite(atoms.get_forces()).all())
                self.assertTrue(np.isfinite(atoms.get_stress()).all())

        # Neither the file name nor a forged version tag can unlock stability scores.
        forged = folder / "chgnet-0.3.0.safetensors"
        state = load((folder / "chgnet-r2scan.safetensors").read_bytes())
        forged.write_bytes(save(state, metadata={"chgnet_version": "0.3.0"}))
        self.assertNotIsInstance(make_calculator(checkpoint=forged, device="cpu"), tuple)
        for version in ("0.2.0", "unknown"):
            forged.write_bytes(save(state, metadata={"chgnet_version": version}))
            with self.assertRaises(ValueError):
                make_calculator(checkpoint=forged, device="cpu")

    @unittest.skipUnless(available("chgnet", "torch", "safetensors"), "requires chgnet extra")
    def test_chgnet_reference_is_not_assumed_for_modified_state(self):
        from safetensors.torch import load, save
        import torch

        path = self.root / "model.safetensors"
        raw = export_stock()
        path.write_bytes(raw)
        _, reference = make_calculator(checkpoint=path, device="cpu")
        self.assertEqual(reference, "mp2020")
        state = load(raw)
        path.write_bytes(save(state))  # Legacy 0.3.0 export without metadata.
        self.assertEqual(make_calculator(checkpoint=path, device="cpu")[1], "mp2020")
        key = "composition_model.fc.weight"
        state[key][0, 0] += 0.25
        path.write_bytes(save(state))
        calc = make_calculator(checkpoint=path, device="cpu")
        self.assertNotIsInstance(calc, tuple)
        self.assertTrue(torch.equal(calc.model.state_dict()[key], state[key]))
        state[key][0, 0] = float("nan")
        path.write_bytes(save(state))
        with self.assertRaises(ValueError):
            make_calculator(checkpoint=path, device="cpu")
        del state[key]
        path.write_bytes(save(state))
        with self.assertRaises(ValueError):
            make_calculator(checkpoint=path, device="cpu")
