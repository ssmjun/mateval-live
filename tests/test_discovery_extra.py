"""Selection and score isolation for additional Discovery tasks."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from matfm_live.discovery_extra import FILE, TASKS, read_sidecar, run
from matfm_live.studio import _command, _models


class ExtraTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.meta = dict(created="2026-12-20", model="test", suite="discovery", discovery_tasks="all",
                         wbm_scope="preview", device="cpu", steps=80, limit=3)
        self.report = {"discovery": {"metrics": {"mae": 37.87}}}
        self.log = SimpleNamespace(meta=self.meta, folder=self.folder, extra={}, reports=self.report)

    def test_studio_permits_only_valid_modes(self):
        models = _models(None)
        request = dict(model="chgnet", wbm_scope="sample", limit=2)
        self.assertNotIn("--discovery-tasks", _command(request, models, self.folder))
        args = _command(dict(request, discovery_tasks="all"), models, self.folder)
        self.assertEqual(args[args.index("--discovery-tasks")+1], "all")
        self.assertEqual(args[args.index("--wbm-scope")+1], "sample")
        for bad in (dict(request, discovery_tasks="other"), dict(request, discovery_tasks=[]),
                    dict(model="baseline", discovery_tasks="all", tasks=["matbench_steels"])):
            with self.assertRaises(ValueError):
                _command(bad, models, self.folder)

    def dispatch(self, values):
        def calc(*args):
            args[-1]("running")
            v = next(values)
            if isinstance(v, Exception):
                raise v
            return dict(status="complete", n=1, total=1, metrics=dict(curve_mae_ev=v))

        with patch("matfm_live.discovery_extra.import_module", return_value=SimpleNamespace(run=calc)), redirect_stderr(StringIO()):
            return run(self.log, SimpleNamespace(**self.meta), lambda: object())

    def test_isolated_failure_and_invalid_metrics(self):
        self.assertFalse(self.dispatch(iter([OSError("private path"), float("nan"), 9.])))
        raw = (self.folder / FILE).read_text()
        self.assertNotIn("private path", raw)
        data = json.loads(raw)
        self.assertEqual([data["tasks"][k]["status"] for k in TASKS], ["failed", "failed", "complete"])
        self.assertEqual(data, self.log.extra["extended"])
        self.assertEqual(self.log.reports["discovery"]["metrics"], {"mae": 37.87})

    def test_replay_identity(self):
        self.assertTrue(self.dispatch(iter([99., 100., 101.])))
        row = dict(self.meta, type="start")
        paths = [self.folder / "discovery.jsonl"]
        self.assertTrue(read_sidecar(paths, [row])["preview"])
        for key in ("model", "created", "checkpoint_sha256", "wbm_scope", "discovery_tasks"):
            self.assertIsNone(read_sidecar(paths, [dict(row, **{key: "other"})]))
        self.assertIsNone(read_sidecar(paths, [row, row]))
        self.assertIsNone(read_sidecar([], [row]))

    def test_cli_does_not_accept_matbench_only(self):
        from matfm_live.__main__ import main
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as raised:
            main(["run", "--model", "baseline", "--suite", "matbench", "--discovery-tasks", "all",
                  "--out", str(self.folder/"never"), "--headless"])
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse((self.folder/"never").exists())
