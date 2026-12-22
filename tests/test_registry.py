"""Checkpoint registration, access checks and per-run provenance without any weights."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from matfm_live.__main__ import main, plan
from matfm_live.registry import snapshot
from matfm_live.studio import Studio, _models, _command


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.weights = self.root / "weights"
        self.folder = self.weights / "chem"
        self.folder.mkdir(parents=True)
        self.path = self.folder / "연구 모델 v1.json"
        self.path.write_bytes(b'{"value": 1}')
        self.entry = dict(id="chem", label="Chemical", module="chem.adapter",
                          checkpoint_dir="chem", suites=["matbench"], devices=["cpu"],
                          tasks=["matbench_steels"])
        self.registry = self.root / "models.json"
        self.register()
        self.studio = Studio(self.root / "runs", self.registry, self.weights)
        self.request = dict(model="chem", tasks=["matbench_steels"],
                            checkpoint=self.listed()[0]["id"])

    def register(self, **options):
        self.registry.write_text(json.dumps({"models": [{**self.entry, **options}]}), encoding="utf8")
        return _models(self.registry)

    def listed(self):
        config = self.studio.config()
        self.assertNotIn(str(self.root), json.dumps(config, ensure_ascii=False))
        return config["models"][-1]["checkpoints"]

    def command(self, **changes):
        return _command({**self.request, **changes}, self.studio.models,
                        self.root / "out", self.weights)

    def test_refresh_and_stale_revision(self):
        c = self.listed()[0]
        self.assertEqual(set(c), {"id", "name", "size", "mtime"})
        self.assertEqual((c["size"], c["name"]), (len(self.path.read_bytes()), self.path.name))
        for name in (".hidden.json", "a.json.part", "b.pth", "x.py"):
            (self.folder / name).write_bytes(b"not a checkpoint")
        (self.folder / "empty.json").touch()
        (self.folder / "folder.json").mkdir()
        self.assertEqual(len(self.listed()), 1)
        (self.folder / "new.safetensors").write_bytes(b"metadata only")
        self.assertEqual(len(self.listed()), 2)
        self.assertIn(str(self.path), self.command())
        self.path.write_bytes(b"new content")
        with self.assertRaises(ValueError):
            self.command()
        self.path.unlink()
        self.assertEqual(len(self.listed()), 1)

    def test_directory_and_capability_checks(self):
        for options in [dict(checkpoint_dir=n) for n in
                        ["../escape", "/home", "C:/dir", "other/../chem", "dir\\sub", ""]]+[
                dict(extensions=[".py"]), dict(devices=["gpu"]),
                dict(tasks=["does_not_exist"]), dict(tasks=[])]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.register(**options)
        for opts in (dict(checkpoint=None), dict(checkpoint=str(self.path)),
                     dict(checkpoint="../chem/x.json"), dict(model="baseline"),
                     dict(device="cuda"), dict(tasks=["matbench_glass"]), dict(suite="discovery"),
                     dict(checkpoint_dir="chem"), dict(module="my_model")):
            with self.subTest(options=opts), self.assertRaises(ValueError):
                self.command(**opts)

    def test_symlinks_excluded(self):
        try:
            (self.folder / "linked.json").symlink_to(self.path)
            self.folder.rename(self.weights / "real")
            self.folder.symlink_to(self.weights / "real", target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.assertFalse(self.listed())
        with self.assertRaises(ValueError):
            self.command()
        self.folder.unlink()
        (self.weights / "real").rename(self.folder)
        self.assertEqual(len(self.listed()), 1)

    def test_immutable_snapshot_and_digest(self):
        version = self.request["checkpoint"]
        payload = self.path.read_bytes()
        with snapshot(self.path, "chem", version) as (copy, digest):
            self.path.write_bytes(b"replaced")
            self.assertEqual(copy.name, self.path.name)
            self.assertEqual(copy.read_bytes(), payload)
            self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
        self.assertFalse(copy.exists())
        with self.assertRaises(ValueError), snapshot(self.path, "chem", version):
            pass

    def test_factories_and_manifest(self):
        class Adapter:
            def make_model(self, task, *, checkpoint, device):
                return (task, checkpoint.read_bytes(), device)

            def make_calculator(self, *, checkpoint, device):
                return (checkpoint.read_bytes(), device)

        payload = self.path.read_bytes()
        with patch.dict(sys.modules, {"chem.adapter": Adapter()}):
            p = plan("chem.adapter", "auto", "matbench_steels", checkpoint=self.path, device="cuda")
            self.assertEqual(p["matbench"](), ("matbench_steels", payload, "cuda"))
            self.assertEqual(p["discovery"](), (payload, "cuda"))
            calls = []

            def execute(job, fn, args, emit):
                calls.append(fn())
                raise ValueError("private failure")

            with patch("matfm_live.__main__.execute", execute), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(main(self.command()[3:]), 1)
            self.assertEqual(calls, [("matbench_steels", payload, "cpu")])
            out = self.root / "out"
            meta = json.loads((out / "manifest.json").read_bytes())
            self.assertEqual(meta['checkpoint_sha256'], hashlib.sha256(payload).hexdigest())
            self.assertEqual(meta['checkpoint'], self.path.name)
            self.assertEqual(meta['model_id'], 'chem')
            report = (out / "report.html").read_text(encoding="utf8")
            self.assertNotIn("private failure", report)
            self.assertNotIn(str(self.root), report)

    def test_preflight_failure_recorded(self):
        args = self.command()[3:]
        with patch.dict(sys.modules, {"chem.adapter": SimpleNamespace()}), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(args), 1)
        out = self.root / "out"
        scores = json.loads((out / "scores.json").read_bytes())["matbench"]
        self.assertEqual(scores["status"], "failed")
        self.assertIn("ValueError", scores["reason"])
        self.assertNotIn(str(self.root), scores["reason"])


    def test_worker_exit_removes_temporary_weights(self):
        scratch = []
        def spawn(argv, **kwargs):
            self.assertFalse(kwargs["shell"])
            folder = Path(argv[argv.index("--checkpoint-scratch")+1])
            scratch.append(folder)
            (folder / "data.json").write_bytes(b"private copy")
            return SimpleNamespace(wait=lambda: -9)
        with patch("matfm_live.studio.subprocess.Popen", spawn):
            key = self.studio.start(self.request)
            self.studio.watcher.join(5)
        self.assertFalse(scratch[0].exists())
        self.assertEqual(self.studio.history[key]["status"], "failed")
        self.assertEqual(self.studio.config()["runs"][0]["checkpoint"], self.path.name)
