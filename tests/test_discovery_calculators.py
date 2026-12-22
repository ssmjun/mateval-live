"""Offline checks for the optional Discovery calculators."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from matfm_live import discovery_diatomics as di, discovery_md as md, discovery_phonons as ph

ASE = importlib.util.find_spec("ase") is not None


class DiscoveryCalculatorTest(TestCase):
    def test_pbe_grid(self):
        self.assertEqual(set(di._dataset(True)), {"Si", "O", "H"})
        self.assertEqual(len(di._dataset(False)), 87)
        for distances, energy in di._dataset(False).values():
            self.assertEqual(len(distances), len(energy))
            self.assertEqual(sorted(distances), distances)
            self.assertTrue(distances[-1] >= 6.)

    def test_cached_reference_verification(self):
        with TemporaryDirectory() as root:
            Path(root, "a").write_bytes(b"abc")
            self.assertEqual(ph.reference(root, "a", 0, "900150983cd24fb0d6963f7d28e17f72"),
                             Path(root, "a"))
            with self.assertRaises(ValueError):
                ph.reference(root, "a", 0, "0"*32)

    def test_cmds_requires_all_systems(self):
        row = dict(vdos_error=0., adf_error=0., pressure_score=1., run_time_sec=10.)
        rows = [row]*8
        self.assertAlmostEqual(md._summary(rows, False)["cmds"], 1)
        self.assertNotIn("cmds", md._summary(rows, True))
        self.assertNotIn("cmds", md._summary(rows[:-1], False))

    @skipUnless(ASE, "requires ASE")
    def test_thermal_mean_and_signed_error(self):
        with patch.object(ph, "_conductivity", return_value=47.9311/2):
            result = ph.run(None, True, None, lambda s: None)
        self.assertAlmostEqual(result["metrics"]["kappa_srd"], -2/3)
        self.assertAlmostEqual(result["metrics"]["kappa_abs_srd"], 2/3)
        self.assertNotIn("kappa_srme", result["metrics"])

    @skipUnless(ASE, "requires ASE")
    def test_dimer_shift_invariance(self):
        from ase.calculators.calculator import Calculator, all_changes

        class Energy(Calculator):
            implemented_properties = ["energy"]

            def calculate(self, atoms=None, properties=None, system_changes=all_changes):
                super().calculate(atoms, properties, system_changes)
                self.results["energy"] = atoms.get_distance(0, 1) + 2

        self.assertAlmostEqual(di._curve(Energy(), "H", [1., 2., 3.], [8., 9., 10.]), 0.)

    @skipUnless(ASE, "requires ASE")
    def test_pair_distributions(self):
        import numpy as np
        from ase.build import bulk

        atoms = bulk("Cu", cubic=True).repeat((2, 2, 2))
        pos = atoms.positions + np.random.default_rng(0).normal(0, .01, (14, len(atoms), 3))
        data = md._distributions(atoms, pos)
        self.assertEqual(md._errors(data, data), dict(rdf_error=0., adf_error=0., vdos_error=0.))

    @skipUnless(ASE, "requires ASE")
    def test_missing_md_reference(self):
        from ase.calculators.emt import EMT
        from ase.md import velocitydistribution
        if not hasattr(velocitydistribution, "thermalize_momenta"):
            self.skipTest("requires ASE 3.30")
        with patch.object(md, "reference", side_effect=OSError("offline")):
            result = md.run(EMT(), True, None, lambda s: None)
        self.assertEqual(result["status"], "partial")
        self.assertGreater(result["metrics"]["temperature_k"], 0.)
        self.assertNotIn("cmds", result["metrics"])
        self.assertNotIn("pressure_mae", result["metrics"])

    @skipUnless(ASE and importlib.util.find_spec("h5py"), "requires ASE and HDF5")
    def test_packed_reference(self):
        import h5py
        import numpy as np
        with TemporaryDirectory() as root:
            path = Path(root, "ref.h5")
            with h5py.File(path, "w") as f:
                group = f.create_group(md.CU)
                group.attrs.update(dt_fs=1, temperature_kelvin=1000)
                group["cell"] = np.repeat(np.eye(3)[None, :, :], 4, axis=0)
                group["pbc"] = np.ones(3, dtype=bool)
                group["atomic_numbers"] = np.array([29])
                group["positions_scaled"] = np.full((4, 1, 3), 12500, dtype=np.float32)
                group["stress"] = np.zeros((4, 6))
            atoms, target, pos, pres = md._initial(path, md.CU, 3)
            self.assertEqual(atoms.get_chemical_formula(), "Cu")
            self.assertEqual(target, 1000)
            self.assertEqual(pos.shape, (3, 1, 3))
            self.assertTrue((pos == .125).all())
            self.assertFalse(pres.any())
