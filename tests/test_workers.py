"""Studio selects a trusted Python by registered module, never by web input."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matfm_live.studio import Studio, main, _worker_python


class WorkerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).absolute()
        self.registry = self.root / "models.json"
        modules = {"alpha": "examples.mace_mp", "beta": "examples.mace_mpa",
                   "gamma": "examples.mattersim_1m", "delta": "examples.mattersim_5m",
                   "mace_mp": "examples.mace_mp_custom"}
        self.registry.write_text(json.dumps({"models": [
            dict(id=k, label=k, module=m, suites=["discovery"]) for k, m in modules.items()
        ]}), encoding="utf8")

    def launch(self, studio, model):
        with patch("matfm_live.studio.subprocess.Popen") as spawn:
            spawn.return_value.wait.return_value = 0
            studio.start({"model": model})
            studio.watcher.join(5)
            self.assertFalse(spawn.call_args.kwargs["shell"])
            return spawn.call_args.args[0][0]

    def test_probe_and_dispatch_by_module(self):
        mace = self.root / "mace env" / "python"
        mattersim = self.root / "mattersim env" / "python"
        for executable in (mace, mattersim):
            executable.parent.mkdir()
            try:
                executable.symlink_to(sys.executable)
            except OSError:
                self.skipTest("Symlinks unavailable")
        # Exercise real Python workers. Discovery checks must not import these modules.
        for mod in ("mace", "mattersim", "ase", "numpy", "pymatgen"):
            (self.root / (mod + ".py")).write_text("raise AssertionError()", encoding="utf8")
        with patch.dict(os.environ, PYTHONPATH=str(self.root)):
            studio = Studio(self.root, self.registry, mace_python=mace, mattersim_python=mattersim)
        with patch("matfm_live.studio.find_spec", return_value=None) as local:
            config = studio.config()
            self.assertNotIn(str(self.root), json.dumps(config))
            models = {m["id"]: m for m in config["models"]}
            for family, ids, path in (("mace", ["alpha", "beta"], mace),
                                      ("mattersim", ["gamma", "delta"], mattersim)):
                for name in ids:
                    self.assertTrue(models[name]["installed"])
                    self.assertEqual(models[name]["preset"], family)
                    self.assertEqual(self.launch(studio, name), str(path))
            local.assert_not_called()
            for name in ("chgnet", "mace_mp"):
                self.assertNotIn("preset", models[name])
                self.assertEqual(self.launch(studio, name), sys.executable)

    def test_local_availability_and_web_boundary(self):
        studio = Studio(self.root, self.registry)
        with patch("matfm_live.studio.find_spec", return_value=None):
            model = next(m for m in studio.config()["models"] if m["id"] == "alpha")
            self.assertFalse(model["installed"])
            with self.assertRaises(ValueError):
                studio.start({"model": "alpha"})
            self.assertEqual(studio.history, {})
        with patch("matfm_live.studio.find_spec", return_value=object()):
            for key in ("python", "mace_python", "mattersim_python", "workers", "preset"):
                with self.assertRaisesRegex(ValueError, "Unknown option"):
                    studio.start({"model": "alpha", key: "untrusted"})
            self.assertEqual(self.launch(studio, "alpha"), sys.executable)

    def test_invalid_workers(self):
        with self.assertRaisesRegex(ValueError, "--mace-python"):
            Studio(self.root, self.registry, mace_python=self.root / "missing")
        with self.assertRaisesRegex(ValueError, "needs Python"):
            _worker_python("missing_matfm_test_dependency", sys.executable)

    def test_cli(self):
        with patch("matfm_live.studio.serve", side_effect=KeyboardInterrupt) as serve:
            with self.assertRaises(KeyboardInterrupt):
                main(["--mace-python", "a/bin/python", "--mattersim-python", "b/bin/python"])
        self.assertEqual(serve.call_args.kwargs,
                         dict(mace_python=Path("a/bin/python"), mattersim_python=Path("b/bin/python")))
