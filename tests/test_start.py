"""Exercise the local launcher without a real server, ML packages or network."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import start


class LaunchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.enterContext(patch.object(start, "ROOT", self.root))
        self.enterContext(redirect_stdout(StringIO()))
        self.stderr = self.enterContext(redirect_stderr(StringIO()))

    def test_project_root_and_first_launch_only(self):
        outside = self.root / "outside"
        outside.mkdir()
        flags = ["--port", "8765", "--out", "mine", "--no-open", "--mace-python", "other"]
        with (chdir(outside), patch.object(start.studio, "main") as server,
              patch("examples.chgnet_weights.export_stock", return_value=b"model") as chgnet,
              patch("examples.composition_weights.export_periodic_pca", return_value=b"vector") as pca):
            server.side_effect = lambda argv: self.assertEqual(Path.cwd(), self.root) or 0
            self.assertEqual(start.main(flags), 0)
            self.assertEqual(start.main(flags), 0)
            self.assertEqual(Path.cwd(), outside)
            self.assertFalse((outside / "checkpoints").exists())
            server.assert_called_with(["--models", "models.json", "--checkpoints", "checkpoints", *flags])
            self.assertEqual(chgnet.call_count, 2)
            self.assertEqual(pca.call_count, 2)
            folder = self.root / "checkpoints" / "chgnet"
            (folder / "chgnet-0.3.0.safetensors").write_bytes(b"mine")
            (folder / "chgnet-r2scan.safetensors").unlink()
            start.main([])
            self.assertEqual((folder / "chgnet-0.3.0.safetensors").read_bytes(), b"mine")
            self.assertEqual((folder / "chgnet-r2scan.safetensors").read_bytes(), b"model")
            self.assertEqual(pca.call_count, 2)

    def test_custom_config_and_help_never_seed_examples(self):
        with (patch.object(start, "prepare_missing") as prepare,
              patch.object(start.studio, "main") as server):
            start.main(["--models", "custom.json"])
            start.main(["--checkpoints=/private", "--no-open"])
            start.main(["--models=custom.json", "--checkpoints", "/private"])
            start.main(["--help"])
            start.main(["-h"])
            prepare.assert_not_called()
            server.assert_has_calls([
                call(["--checkpoints", "checkpoints", "--models", "custom.json"]),
                call(["--models", "models.json", "--checkpoints=/private", "--no-open"]),
                call(["--models=custom.json", "--checkpoints", "/private"]),
            ])

    def test_missing_dependency_explained_without_auto_install(self):
        with (patch.object(start, "prepare_missing", side_effect=ImportError("chgnet")),
              patch.object(start.studio, "main") as server):
            self.assertEqual(start.main([]), 1)
            self.assertIn('python -m pip install -e ".[all]"', self.stderr.getvalue())
            server.assert_not_called()

    def test_no_seeding_through_symlinks(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        try:
            (self.root / "checkpoints").symlink_to(elsewhere, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with patch.object(start.studio, "main") as server:
            self.assertEqual(start.main([]), 1)
            self.assertFalse(list(elsewhere.iterdir()))
            server.assert_not_called()
