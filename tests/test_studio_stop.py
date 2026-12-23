"""Stop one evaluation without closing Studio or losing the run's files."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from subprocess import DEVNULL, Popen
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from matfm_live.studio import Studio, main, serve


class StudioStopTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_terminal_explains_how_to_exit_and_confirms_shutdown(self):
        server, output = Mock(), StringIO()
        url = "http://127.0.0.1:12345/example/"
        with (patch("matfm_live.studio.serve", return_value=(server, url)),
              patch("matfm_live.studio.threading.Event") as event, redirect_stdout(output)):
            event.return_value.wait.side_effect = KeyboardInterrupt
            self.assertEqual(main(["--no-open"]), 0)
        lines = output.getvalue().splitlines()
        self.assertEqual(lines[0], "MatEval Live Studio " + url)
        self.assertIn("브라우저를 닫아도", output.getvalue())
        self.assertIn("Ctrl+C", output.getvalue())
        self.assertIn("서버를 종료했습니다", lines[-1])
        server.shutdown.assert_called_once_with()
        server.server_close.assert_called_once_with()

    def test_worker_exit_does_not_announce_server_shutdown(self):
        studio = Studio(self.root)
        self.addCleanup(studio.stop)
        for code, message in [(0, "평가 완료"), (1, "평가 실패")]:
            with (self.subTest(code=code), redirect_stdout(StringIO()) as output,
                  patch("matfm_live.studio.subprocess.Popen") as spawn):
                spawn.return_value.wait.return_value = code
                studio.start({"model": "chgnet"})
                studio.watcher.join(5)
                self.assertFalse(studio.watcher.is_alive())
                self.assertIn(message, output.getvalue())
                self.assertIn("Ctrl+C", output.getvalue())
                self.assertNotIn("서버를 종료했습니다", output.getvalue())
                self.assertNotIn("리포트 저장 완료", output.getvalue())

    def test_stop_endpoint_is_scoped_and_idempotent_while_worker_exits(self):
        previous = "20261222-123456-aaaaaaaaaaaa"
        (self.root / f"{previous}.studio.json").write_text(json.dumps(
            {"id": previous, "status": "complete", "model": "chgnet"}))
        server, url = serve(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"X-MatFM": "1", "Content-Type": "application/json",
                   "Origin": "http://" + urlsplit(url).netloc}

        def fetch(route, body=None, **changes):
            data = json.dumps(body).encode() if body is not None else None
            request = Request(url + route, data=data, headers={**headers, **changes})
            with urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 200)
                return json.load(response)

        # Keep the worker alive after the signal so both requests see the same run.
        release = threading.Event()
        self.addCleanup(release.set)
        with patch("matfm_live.studio.subprocess.Popen") as spawn:
            proc = spawn.return_value
            proc.poll.return_value = None
            proc.wait.side_effect = lambda timeout=15: -2 if release.wait(timeout) else 1
            launch = {"model": "chgnet", "wbm_scope": "full"}
            run = fetch("run", launch)
            key = run["id"]
            events = f"events?id={key}&after=0"
            for route, body, overrides, status in (
                    ("stop-run", run, {"Origin": "https://example.org"}, 403),
                    ("stop-run", run, {"X-MatFM": ""}, 403),
                    ("stop-run", run, {"Content-Type": "text/plain"}, 403),
                    ("stop-run?extra=true", run, {}, 403),
                    ("stop-run", [], {}, 400),
                    ("stop-run", {"id": [key]}, {}, 400),
                    ("stop-run", {"id": "../" + key}, {}, 400),
                    ("stop-run", {"id": previous}, {}, 400),
                    ("stop-run", {"id": "20261222-123456-bbbbbbbbbbbb"}, {}, 400),
                    ("stop-run", {**run, "pid": 1}, {}, 400)):
                with self.subTest(body=body, overrides=overrides), self.assertRaises(HTTPError) as exc:
                    fetch(route, body, **overrides)
                self.assertEqual(exc.exception.code, status)
            self.assertFalse(fetch(events).get("stopping"))
            with ThreadPoolExecutor(max_workers=2) as pool:
                requests = [pool.submit(fetch, "stop-run", run) for _ in range(2)]
                for response in requests:
                    self.assertEqual(response.result(), {"id": key})
            self.assertEqual(proc.send_signal.call_count + proc.terminate.call_count, 1)
            runs = {row["id"]: row for row in fetch("config")["runs"]}
            self.assertEqual(runs[previous]["status"], "complete")
            self.assertFalse(runs[previous].get("stopping"))
            for row in (runs[key], fetch(events)):
                self.assertEqual(row["status"], "running")
                self.assertIs(row["stopping"], True)
            for route, body in (("run", launch), ("delete-run", run)):
                with self.assertRaises(HTTPError) as exc:
                    fetch(route, body)
                self.assertEqual(exc.exception.code, 409)

    def test_interrupt_preserves_output_and_allows_a_new_run(self):
        studio = Studio(self.root)
        self.addCleanup(studio.stop)
        # Substitute only the benchmark command. Let real child processes exit
        # and Studio's watcher persist their final statuses.
        scripts = iter(("import time; time.sleep(60)", "pass"))

        def start_child(cmd, **kwargs):
            return Popen([sys.executable, "-c", next(scripts)], stderr=DEVNULL, **kwargs)

        with patch("matfm_live.studio.subprocess.Popen", side_effect=start_child):
            key = studio.start({"model": "chgnet", "discovery_tasks": "all"})
            folder = self.root / key
            folder.mkdir()
            scores = folder / "scores.json"
            scores.write_text('{"discovery":{"status":"complete"}}')
            self.assertEqual(studio.stop_run({"id": key}), {"id": key})
            studio.watcher.join(5)
            self.assertFalse(studio.watcher.is_alive())
            ended = studio.events(key, 0)
            self.assertTrue(ended["done"])
            self.assertFalse(ended.get("stopping"))
            self.assertEqual(ended["status"], "interrupted")
            self.assertEqual(scores.read_text(), '{"discovery":{"status":"complete"}}')
            other = studio.start({"model": "baseline", "tasks": ["matbench_steels"]})
            studio.watcher.join(5)
            self.assertEqual(studio.events(other, 0)["status"], "complete")
            with self.assertRaises(ValueError):
                studio.stop_run({"id": other})
        self.assertEqual(Studio(self.root).history[key]["status"], "interrupted")
