"""Exercise Studio's read-only comparison API with the bundled oxide recording."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from matfm_live.studio import serve


class ComparisonHTTPTest(unittest.TestCase):
    current = "20261222-123456-aaaa11222222"
    baseline = "20261222-123455-bbbb11222222"

    @classmethod
    def setUpClass(cls):
        page = (Path(__file__).resolve().parents[1] / "docs/index.html").read_text(encoding="utf8")

        def data(key):
            return json.loads(re.search(fr'<script id="{key}" type="application/json">(.*?)</script>',
                                        page, re.S).group(1))

        cls.score = data("checks")["0"]
        # The offline report numbers jobs. Studio names each journal after its job.
        cls.journal = "".join(json.dumps(dict(row, job="discovery")) + "\n" for row in data("events"))

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        for key in (self.current, self.baseline):
            self.write_job(key)
            marker = dict(id=key, model="chgnet", status="complete")
            (self.root / f"{key}.studio.json").write_text(json.dumps(marker))
        server, self.url = serve(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.headers = {"X-MatFM": "1", "Content-Type": "application/json",
                        "Origin": "http://" + urlsplit(self.url).netloc}
        self.pair = dict(current=self.current, baseline=self.baseline, task="WBM")

    def write_job(self, key):
        folder = self.root / key
        folder.mkdir()
        (folder / "discovery.jsonl").write_text(self.journal)
        (folder / "scores.json").write_text(json.dumps({"discovery": self.score}))

    def post(self, body, route="compare", **changes):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        req = Request(self.url + route, data=raw, headers={**self.headers, **changes})
        with urlopen(req, timeout=5) as res:
            return json.load(res)

    def snapshot(self):
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}

    def test_oxide_replay_keeps_original_scores_and_logs(self):
        before = self.snapshot()
        result = self.post(self.pair)
        self.assertEqual(result["current_id"], self.current)
        self.assertEqual(result["baseline_id"], self.baseline)
        self.assertEqual((result["paired"], result["missing"]), (3, 0))
        self.assertFalse(any(result["examples"].values()))
        for metric in ("mae", "f1", "convergence", "rmsd_auc"):
            score = self.score["metrics"][metric]
            self.assertEqual(result["metrics"][metric], dict(current=score, baseline=score, delta=0))
        self.assertEqual(self.post(dict(self.pair, baseline="previous")), result)
        self.assertEqual(self.snapshot(), before)

    def test_running_run_is_ineligible_even_after_wbm_finishes(self):
        # Keep the worker alive while its WBM artifacts are already available.
        finish = threading.Event()
        with patch("matfm_live.studio.subprocess.Popen") as process:
            process.return_value.wait.side_effect = lambda: 0 if finish.wait(10) else 1
            try:
                key = self.post({"model": "chgnet", "wbm_scope": "preview"}, route="run")["id"]
                self.write_job(key)
                for side in ("current", "baseline"):
                    with self.subTest(side=side), self.assertRaises(HTTPError) as error:
                        self.post({**self.pair, side: key})
                    self.assertEqual(error.exception.code, 400)
            finally:
                finish.set()

    def test_compare_rejects_malformed_and_unauthorized_requests(self):
        before = self.snapshot()
        for body, opts, status in (
            (b"{", {}, 400),
            ([], {}, 400),
            (dict(self.pair, path="."), {}, 400),
            (dict(self.pair, current=[self.current]), {}, 400),
            (dict(self.pair, baseline="../" + self.baseline), {}, 400),
            (dict(self.pair, task="unknown"), {}, 400),
            (self.pair, {"Origin": "https://example.org"}, 403),
            (self.pair, {"X-MatFM": ""}, 403),
            (self.pair, {"Content-Type": "text/plain"}, 403),
            (self.pair, {"route": "compare?extra=true"}, 403),
        ):
            with self.subTest(body=body, opts=opts), self.assertRaises(HTTPError) as error:
                self.post(body, **opts)
            self.assertEqual(error.exception.code, status)
        self.assertEqual(self.snapshot(), before)
