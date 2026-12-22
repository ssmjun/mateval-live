"""Verify fixed SDK identifiers and fail-closed loading without a network or GPU."""
from pathlib import Path
from hashlib import sha256
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from examples import mace_mp, mace_mpa, mattersim_1m, mattersim_5m, public_mlips as presets


class PublicPotentialTest(unittest.TestCase):
    def test_matter_sim(self):
        api = ModuleType("mattersim.forcefield")
        api.MatterSimCalculator = Mock()
        with (patch.dict(sys.modules, {"mattersim.forcefield": api}),
              patch.object(presets, "_mattersim_path") as locate,
              patch.object(presets, "_verified") as verify):
            verify.return_value.__enter__.return_value = "private.pth"
            for module, size in [(mattersim_1m, 1), (mattersim_5m, 5)]:
                with self.subTest(size=size):
                    result = module.make_calculator(device="cuda")
                    self.assertIs(result, api.MatterSimCalculator.return_value)
                    locate.assert_called_with(*presets.CHECKPOINTS[module.__name__])
                    self.assertEqual(locate.call_args.args[0], f"mattersim-v1.0.0-{size}M.pth")
                    api.MatterSimCalculator.assert_called_with(
                        load_path="private.pth", device="cuda", compute_stress=True
                    )

    def test_mace(self):
        api = ModuleType("mace.calculators")
        api.mace_mp = Mock()
        sources = ModuleType("mace.calculators.foundations_models")
        sources.download_mace_mp_checkpoint = Mock()
        modules = {api.__name__: api, sources.__name__: sources}
        with (patch.dict(sys.modules, modules),
              patch.object(presets, "_verified") as verify):
            verify.return_value.__enter__.return_value = "private.model"
            for module, name in [(mace_mp, "medium-0b3"), (mace_mpa, "medium-mpa-0")]:
                with self.subTest(name=name):
                    result = module.make_calculator()
                    self.assertIs(result, api.mace_mp.return_value)
                    sources.download_mace_mp_checkpoint.assert_called_with(name)
                    api.mace_mp.assert_called_with(
                        model="private.model", device="cpu", default_dtype="float64"
                    )

    def test_modified_cache_is_never_loaded(self):
        api = ModuleType("mattersim.forcefield")
        api.MatterSimCalculator = Mock()
        with (TemporaryDirectory() as temp, patch.dict(sys.modules, {api.__name__: api}),
              patch.object(presets, "_mattersim_path") as locate):
            file = Path(temp) / "cached.pth"
            file.write_bytes(b"changed")
            locate.return_value = file
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                mattersim_1m.make_calculator()
            api.MatterSimCalculator.assert_not_called()
            self.assertEqual(file.read_bytes(), b"changed")

    def test_matter_sim_download_and_reuse(self):
        sources = ModuleType("mattersim.utils.download_utils")
        sources.download_checkpoint = Mock(
            side_effect=lambda name, save_folder: (Path(save_folder) / name).write_bytes(b"test")
        )
        with (TemporaryDirectory() as temp, patch.object(Path, "home", return_value=Path(temp)),
              patch.dict(sys.modules, {sources.__name__: sources})):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                presets._mattersim_path("example.pth", "wrong")
            self.assertFalse(list(Path(temp).rglob("*.pth")))
            expected = sha256(b"test").hexdigest()
            for _ in range(2):
                cache = presets._mattersim_path("example.pth", expected)
                with presets._verified(cache, "example", expected) as private:
                    self.assertNotEqual(Path(private), cache)
                    self.assertEqual(Path(private).read_bytes(), b"test")
                self.assertFalse(Path(private).exists())
            self.assertEqual(sources.download_checkpoint.call_count, 2)

    def test_no_custom_pickle_or_model_path(self):
        for module in [mace_mp, mace_mpa, mattersim_1m, mattersim_5m]:
            with self.subTest(module=module), self.assertRaises(TypeError):
                module.make_calculator(checkpoint="custom.pth")
