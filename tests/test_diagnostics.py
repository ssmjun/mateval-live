"""Run failure hints are fixed codes, never local paths or remote response text."""
from contextlib import redirect_stderr, redirect_stdout
import errno
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from matfm_live.__main__ import main
from matfm_live.diagnostics import issue_fields
from matfm_live.studio import Studio, serve


class DiagnosticTest(unittest.TestCase):
    def test_local_issues(self):
        cases = [
            (OSError(errno.ENOSPC, "secret"), "disk_full"),
            (PermissionError("secret"), "permission"),
            (MemoryError("secret"), "memory"),
            (RuntimeError("CUDA out of memory. secret"), "gpu_memory"),
            (AssertionError("Torch not compiled with CUDA enabled"), "gpu_unavailable"),
            (ModuleNotFoundError("No module named secret"), "missing_dependency"),
            (FileNotFoundError(errno.ENOENT, "secret", "/secret/model.pt"), "checkpoint_missing"),
            (ValueError("secret: unexpected checkpoint SHA-256."), "checkpoint_invalid"),
            (ValueError("WBM md5 mismatch: private.csv.gz"), "wbm_checksum"),
            (ValueError("WBM sha256 mismatch: private.json.gz"), "wbm_checksum"),
            (URLError("secret"), "network"),
        ]
        for exc, code in cases:
            with self.subTest(code):
                self.assertEqual(issue_fields(exc), {"issue": code})
        self.assertEqual(issue_fields(FileNotFoundError("dataset.csv")), {})
        self.assertEqual(issue_fields(RuntimeError("CUDA kernel failed")), {})
        self.assertEqual(issue_fields(ValueError("secret")), {})

    def test_download_errors_and_wrappers(self):
        for status, code in ((401, "hf_auth"), (403, "hf_forbidden")):
            exc = HTTPError("https://huggingface.co/private?token=secret", status, "secret", {}, None)
            self.assertEqual(issue_fields(exc), {"issue": code})
        other = HTTPError("https://example.com/", 403, "secret", {}, None)
        self.assertEqual(issue_fields(other), {"issue": "network"})
        GatedRepoError = type("GatedRepoError", (Exception,), {})
        inner = GatedRepoError("secret")
        inner.response = SimpleNamespace(status_code=403)
        wrapper = RuntimeError("secret")
        wrapper.__cause__ = inner
        self.assertEqual(issue_fields(wrapper), {"issue": "hf_gated"})
        wrapper.__cause__ = wrapper
        self.assertEqual(issue_fields(wrapper), {})
        implicit = RuntimeError("private_string")
        implicit.__context__ = inner
        self.assertEqual(issue_fields(implicit), {"issue": "hf_gated"})
        implicit.__suppress_context__ = True
        self.assertEqual(issue_fields(implicit), {})

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "20261222-101010-123456abcdef"
        self.argv = ["run", "--model", "chgnet", "--model-id", "local", "--suite", "discovery",
                     "--headless", "--out", str(self.out)]

    def last_event(self):
        for path in self.out.iterdir():
            self.assertNotIn(b"private_string", path.read_bytes(), path.name)
        return json.loads((self.out / "discovery.jsonl").read_text().splitlines()[-1])

    def test_preflight_error(self):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(self.argv + ["--checkpoint", str(self.root / "gone.pt")]), 1)
        event = self.last_event()
        self.assertEqual((event["type"], event["issue"]), ("error", "checkpoint_missing"))
        self.assertIn("FileNotFoundError", event["message"])

    def test_runtime_and_md_history(self):
        with (patch("matfm_live.__main__.execute", side_effect=RuntimeError("CUDA out of memory. private_string")),
              patch("matfm_live.__main__.md_session", side_effect=ModuleNotFoundError("private_string")),
              redirect_stdout(StringIO()), redirect_stderr(StringIO())):
            self.assertEqual(main(self.argv + ["--md-steps", "1"]), 1)
        event = self.last_event()
        self.assertEqual((event["type"], event["issue"]), ("error", "gpu_memory"))
        path = self.out / "md-error.json"
        self.assertEqual(json.loads(path.read_bytes()), {"kind": "ModuleNotFoundError", "issue": "missing_dependency"})
        studio = Studio(self.root)
        studio.history[self.out.name] = dict(status="failed")
        def restored():
            return studio.events(self.out.name, 0)["extra"]
        self.assertEqual(restored()["md_issue"], "missing_dependency")
        path.write_text('{"kind":"ValueError"}')
        self.assertEqual(restored()["md_error"], "ValueError")
        self.assertNotIn("md_issue", restored())
        path.write_text('{"kind":"/private_string","issue":["secret"]}')
        self.assertNotIn("md_issue", restored())
        self.assertEqual(restored()["md_error"], "Error")

    def test_studio_disk_error(self):
        server, url = serve(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with patch.object(Studio, "config", side_effect=OSError(errno.ENOSPC, "private_string")):
            with self.assertRaises(HTTPError) as caught:
                urlopen(url + "config", timeout=3)
            self.assertEqual(caught.exception.code, 500)
            with caught.exception as response:
                data = json.load(response)
            self.assertEqual(data["issue"], "disk_full")
            self.assertNotIn("private_string", data["error"])
