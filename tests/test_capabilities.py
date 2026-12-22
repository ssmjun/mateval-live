"""Do not execute registered adapters to build the Studio task picker."""
from contextlib import chdir
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from matfm_live.matbench_runner import CLASSIFICATION, TASKS
from matfm_live.studio import Studio, _command, _models


class CapabilitiesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "models.json"
        self.adapter = self.root / "custom" / "adapter.py"
        self.adapter.parent.mkdir()
        self.marker = self.root / "imported"
        poison = f"from pathlib import Path\nPath({str(self.marker)!r}).touch()\n"
        (self.adapter.parent / "__init__.py").write_text(poison)
        self.poison = poison

    def register(self, code, **options):
        if code is not None:
            self.adapter.write_text(self.poison + code)
        entry = dict(id="custom", label="Test", module="custom.adapter",
                     suites=["matbench", "discovery"])
        self.path.write_text(json.dumps({"models": [{**entry, **options}]}))
        with chdir(self.root):
            studio = Studio(self.root / "runs", self.path)
            self.row = studio.config()["models"][-1]
        self.assertFalse(self.marker.exists())
        return studio.models

    def test_regression_only_and_authoritative_server(self):
        models = self.register("def make_regressor(): return None")
        self.assertEqual(self.row["suites"], ["matbench"])
        self.assertEqual(self.row["capability_source"], "source")
        self.assertEqual(set(self.row["tasks"]), TASKS.keys() - CLASSIFICATION)
        cmd = _command({"model": "custom", "tasks": ["matbench_steels"]}, models, self.root)
        self.assertEqual(cmd[cmd.index("--suite")+1], "matbench")
        for opts in (dict(tasks=["matbench_glass"]), dict(suite="discovery")):
            with self.assertRaises(ValueError):
                _command({"model": "custom", **opts}, models, self.root)

    def test_classifier_and_registry_intersection(self):
        self.register("def make_classifier(): pass", tasks=["matbench_steels", "matbench_glass"])
        self.assertEqual(self.row["tasks"], ["matbench_glass"])
        self.register("def make_classifier(): pass\ndef make_calculator(): pass",
                      suites=["matbench"])
        self.assertEqual(self.row["suites"], ["matbench"])
        self.assertEqual(set(self.row["tasks"]), CLASSIFICATION)

    def test_calculator_only_and_reexport(self):
        models = self.register("from .other import make_calculator")
        self.assertEqual(self.row["suites"], ["discovery"])
        self.assertEqual(self.row["tasks"], [])
        _command({"model": "custom"}, models, self.root)
        with self.assertRaises(ValueError):
            _command({"model": "custom", "tasks": ["matbench_steels"]}, models, self.root)

    def test_checkpoint_call_and_invalid_factory(self):
        self.register("def make_model(task, *, checkpoint, device): pass\n"
                      "def make_calculator(): pass", checkpoint_dir="my-model")
        self.assertEqual(self.row["suites"], ["matbench"])
        self.assertEqual(self.row["tasks"], list(TASKS))
        for code in ("def make_model(): pass", "def make_classifier(required): pass",
                     "def make_calculator(:", "def unsupported(): pass"):
            with self.subTest(code=code):
                models = self.register(code)
                self.assertTrue(self.row["disabled_reason"])
                self.assertEqual(self.row["suites"], [])
                with self.assertRaises(ValueError):
                    _command({"model": "custom"}, models, self.root)

    def test_dynamic_or_missing_module_respects_registry(self):
        for source in (None, "def __getattr__(name): pass", "from .other import *"):
            self.register(source, tasks=["matbench_steels"])
            self.assertEqual(self.row["capability_source"], "registry")
            self.assertEqual(self.row["suites"], ["matbench", "discovery"])
            self.assertEqual(self.row["tasks"], ["matbench_steels"])

    def test_bundled_model_contracts(self):
        models = _models(Path(__file__).resolve().parents[1] / "models.json")
        for name in ("chgnet_probe", "our_model", "both"):
            self.assertEqual(models[name]["suites"], ["matbench", "discovery"])
        for name in ("chgnet_probe", "composition", "baseline", "our_model", "both"):
            self.assertEqual(models[name]["tasks"], list(TASKS))
        for name in ("mace_mp", "mace_mpa", "mattersim_1m", "mattersim_5m", "chgnet"):
            self.assertEqual(models[name]["suites"], ["discovery"])
            self.assertFalse(models[name]["tasks"])
