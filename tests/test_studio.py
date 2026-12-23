"""Loopback, model allow-list and progress tests, requiring no installed ML stack."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from matfm_live.studio import _command, _models, Journal, Studio, serve


class StudioTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_model_registry_and_argv(self):
        reg = self.root / "models.json"
        row = dict(id="custom", label="Custom", module="examples.my_model", suites=["discovery"])
        reg.write_text(json.dumps({"models": [row]}), encoding="utf8")
        models = _models(reg)
        argv = _command(dict(model="custom", md_steps=2), models, self.root / "job")
        self.assertIn("examples.my_model", argv)
        self.assertIn("--headless", argv)
        self.assertIn("--md-steps", argv)
        for opts in (dict(model="unknown"), dict(model="custom", tasks=["bad"]),
                     dict(model="custom", steps=True), dict(model="custom", limit=0),
                     dict(model="custom", suite="matbench"), dict(model="custom", out="/tmp")):
            with self.assertRaises(ValueError):
                _command(opts, models, self.root)
        row["module"] = "../untrusted.py"
        reg.write_text(json.dumps({"models": [row]}))
        with self.assertRaises(ValueError):
            _models(reg)

    def test_fixed_device_in_config_and_worker_command(self):
        reg = self.root / "models.json"
        reg.write_text(json.dumps({"models": [
            dict(id="custom", label="Custom", module="custom.gpu", suites=["discovery"],
                 devices=["cpu", "cuda"]),
            dict(id="cpu_only", label="CPU", module="custom.cpu", suites=["discovery"],
                 devices=["cpu"]),
        ]}))
        studio = Studio(self.root / "runs", reg)
        devices = {m["id"]: m["devices"] for m in studio.config()["models"]}
        self.assertEqual(devices, {"chgnet": ["cuda"], "both": ["cuda"], "custom": ["cuda"],
                                   "baseline": ["cpu"], "cpu_only": ["cpu"]})
        for name, (device,) in devices.items():
            req = dict(model=name, suite="discovery")
            if name == "baseline":
                req.update(suite="matbench", tasks=["matbench_steels"])
            with self.subTest(model=name):
                argv = _command(req, studio.models, self.root)
                self.assertEqual(argv[argv.index("--device") + 1], device)
                self.assertEqual(_command(dict(req, device=device), studio.models, self.root), argv)
                other = "cpu" if device == "cuda" else "cuda"
                with self.assertRaises(ValueError):
                    _command(dict(req, device=other), studio.models, self.root)

    def test_only_complete_lines(self):
        f = self.root / "matbench.jsonl"
        f.write_text('{"job":"matbench","type":"task"}\n{"job":"matbench",')
        monitor = Journal(self.root)
        monitor.refresh()
        self.assertEqual(len(monitor.events), 1)
        with f.open("a") as fw:
            fw.write('"type":"train"}\n')
        monitor.refresh()
        monitor.refresh()
        self.assertEqual([e["type"] for e in monitor.events], ["task", "train"])

    def test_http(self):
        server, url = serve(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"X-MatFM": "1", "Content-Type": "application/json",
                   "Origin": "http://" + urlsplit(url).netloc}
        valid = dict(model="baseline", tasks=["matbench_steels"])

        def fetch(route, obj=None, **override):
            body = None if obj is None else json.dumps(obj).encode()
            with urlopen(Request(url+route, data=body, headers={**headers, **override}), timeout=3) as res:
                return json.load(res)

        self.assertEqual(len(fetch("config")["tasks"]), 13)
        link = "https://huggingface.co/lab/model"
        with patch("matfm_live.import_weights.huggingface_files", return_value=[]) as listing:
            self.assertEqual(fetch("list-checkpoints", {"url": link}), {"files": []})
            listing.assert_called_once_with(link)
        for route, body, override, code in (
                ("list-checkpoints", {"url": link}, {"X-MatFM": "0"}, 403),
                ("list-checkpoints", {"url": link}, {"Origin": "https://example.org"}, 403),
                ("list-checkpoints", {"url": link, "token": "test"}, {}, 400),
                ("list-checkpoints", {"url": "x" * 2049}, {}, 400),
                ("list-checkpoints", {"url": "https://127.0.0.1/example"}, {}, 400),
                ("config", None, {"Host": "wrong-host"}, 403),
                ("run", valid, {"Origin": "https://example.org"}, 403),
                ("run", valid, {"X-MatFM": "0"}, 403),
                ("run", dict(model="arbitrary"), {}, 400),
                ("run", dict(model="chgnet", device="cpu"), {}, 400),
                ("report?id=../../README", None, {}, 404)):
            with self.assertRaises(HTTPError) as error:
                fetch(route, body, **override)
            self.assertEqual(error.exception.code, code)

        release = threading.Event()
        self.addCleanup(release.set)
        with patch("matfm_live.studio.subprocess.Popen") as popen:
            popen.return_value.wait.side_effect = lambda: 1 if release.wait(5) else 0
            rid = fetch("run", valid)["id"]
            popen.assert_called_once()
            self.assertFalse(popen.call_args.kwargs["shell"])
            pending = fetch(f"events?id={rid}&after=0")
            self.assertEqual(pending["status"], "running")
            self.assertEqual(pending["total_events"], 0)
            with self.assertRaises(HTTPError) as error:
                fetch("run", valid)
            self.assertEqual(error.exception.code, 409)
            release.set()
