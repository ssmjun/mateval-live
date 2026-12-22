"""Temporary, isolated Studio runs for history, metadata and deletion tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from matfm_live.studio import Studio, serve


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.temp / "runs"
        self.root.mkdir()
        self.key = "20261222-123456-f11111222222"
        self.other = "20261222-123455-a11111222222"
        self.meta = self.root / f"{self.key}.studio.json"
        self.folder = self.root / self.key
        self.data = dict(id=self.key, model="baseline", status="complete", elapsed=3.5)
        self.meta.write_text(json.dumps(self.data))
        self.folder.mkdir()
        (self.folder / "scores.csv").write_text("A,B")
        (self.folder / "matbench_steels.jsonl").touch()

    def test_old_sample_replays_rank_without_changing_saved_results(self):
        saved = dict(status="complete", n=96, metrics={"f1": .8}, scope="wbm_subset")
        current = {**saved, "comparison": {"matched": {"rank": 54, "total": 58}}}
        scores = self.folder / "scores.json"
        original = json.dumps({"discovery": saved})
        scores.write_text(original)
        (self.folder / "discovery.jsonl").write_text('{"type":"summary","job":"discovery"}\n')
        studio = Studio(self.root)
        with patch("matfm_live.studio.evaluate", return_value=current):
            data = studio.events(self.key, 0)
            self.assertTrue(data["upgraded"])
            self.assertEqual(data["checks"]["discovery"], current)
            self.assertIn(b'"rank":54', studio.upgraded_html(self.key))
        self.assertEqual(scores.read_text(), original)
        scores.write_text(json.dumps({"discovery": {**saved, "n": 47}}))
        self.assertIsNone(studio.upgraded_html(self.key))

    def test_old_f1_only_table_gains_metrics_even_for_paged_journal(self):
        old = {"commit": "same", "matched": {"models": [{"score": .8}]}}
        new = {"commit": "same", "matched": {"models": [{"score": .8, "mae": 31.57}]}}
        saved = dict(status="complete", n=96, steps=80, metrics={"f1": .8},
                     scope="wbm_subset", comparison=old)
        scores = self.folder / "scores.json"
        original = json.dumps({"discovery": saved})
        scores.write_text(original)
        (self.folder / "discovery.jsonl").write_text(
            '{"type":"frame","job":"discovery"}\n' * 8192 +
            '{"type":"summary","job":"discovery"}\n')
        studio = Studio(self.root)
        with patch("matfm_live.studio.evaluate", return_value={**saved, "comparison": new}):
            self.assertEqual(studio.events(self.key, 0)["checks"], {})
            self.assertEqual(studio.events(self.key, 8192)["checks"]["discovery"]["comparison"], new)
            self.assertIn(b'"mae":31.57', studio.upgraded_html(self.key))
        self.assertEqual(scores.read_text(), original)
        old["commit"] = "different"
        scores.write_text(json.dumps({"discovery": saved}))
        self.assertIsNone(studio.upgraded_html(self.key))

    def test_replay_can_add_mae_reference_without_f1(self):
        saved = dict(status="complete", n=1, metrics={"mae": 19, "f1": None}, scope="wbm_subset")
        ref = dict(as_of="2026-12-22", scope="wbm_subset", n=1, peers=57, score=19, best=4)
        scores = self.folder / "scores.json"
        original = json.dumps({"discovery": saved})
        scores.write_text(original)
        (self.folder / "discovery.jsonl").write_text('{"type":"summary","job":"discovery"}\n')
        studio = Studio(self.root)
        with patch("matfm_live.studio.evaluate", return_value={**saved, "mae_reference": ref}):
            result = studio.events(self.key, 0)
            self.assertTrue(result["upgraded"])
            self.assertEqual(result["checks"]["discovery"]["mae_reference"], ref)
            self.assertEqual(scores.read_text(), original)
            scores.write_text(json.dumps({"discovery": {**saved, "n": 3}}))
            self.assertIsNone(studio.upgraded_html(self.key))

    def test_legacy_metadata_safe_deletion_and_cache(self):
        manifest = dict(suite="auto", task="matbench_steels", steps=80, limit=5,
                        checkpoint="/secret/file.pt", model="/secret/model", token="secret")
        (self.folder / "manifest.json").write_text(json.dumps(manifest))
        (self.root / f"{self.other}.studio.json").write_text(json.dumps({**self.data, "id": self.other}))
        keep = self.root / self.other
        keep.mkdir()
        (keep / "scores.csv").write_text("Other")
        studio = Studio(self.root)
        view = studio.config()["runs"][0]
        self.assertNotIn("secret", json.dumps(view))
        self.assertEqual(view, {**self.data, "checkpoint": None, "suite": "auto",
                                "tasks": ["matbench_steels"], "wbm_scope": "preview",
                                "limit": 5, "steps": 80})
        studio.events(self.key, 0)
        self.assertIn(self.key, studio.cache)
        self.assertEqual(studio.delete_run({"id": self.key}), {"deleted": self.key})
        self.assertNotIn(self.key, studio.cache)
        self.assertNotIn(self.key, studio.history)
        self.assertFalse(self.folder.exists() or self.meta.exists())
        self.assertEqual((keep / "scores.csv").read_text(), "Other")
        self.assertEqual(list(Studio(self.root).history), [self.other])
        with self.assertRaises(ValueError):
            studio.delete_run({"id": self.key})

    def test_reject_links_unknown_content_and_changed_marker_before_removal(self):
        studio = Studio(self.root)
        unrelated = self.temp / "unrelated"
        unrelated.write_text("private")
        try:
            (self.folder / "scores.json").symlink_to(unrelated)
        except OSError:
            self.skipTest("Symlinks unavailable")
        for entry in ("scores.json", "notes.txt", "manifest.json", "report.html"):
            target = self.folder / entry
            if entry == "notes.txt":
                target.write_text("Keep")
            if entry == "manifest.json":
                target.hardlink_to(unrelated)
            if entry == "report.html":
                target.mkdir()
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                studio.delete_run({"id": self.key})
            self.assertTrue(self.meta.exists())
            self.assertTrue((self.folder / "scores.csv").exists())
            self.assertIn(self.key, studio.history)
            target.rmdir() if target.is_dir() else target.unlink()
        self.assertEqual(unrelated.read_text(), "private")
        moved = self.temp / "moved"
        self.folder.rename(moved)
        self.folder.symlink_to(moved, target_is_directory=True)
        with self.assertRaises(ValueError):
            studio.delete_run({"id": self.key})
        self.assertTrue((moved / "scores.csv").exists())
        self.folder.unlink()
        moved.rename(self.folder)
        self.meta.write_text(json.dumps({**self.data, "status": "running"}))
        with self.assertRaises(ValueError):
            studio.delete_run({"id": self.key})
        self.meta.unlink()
        with self.assertRaises(ValueError):
            studio.delete_run({"id": self.key})
        unrelated.write_text(json.dumps(self.data))
        self.meta.symlink_to(unrelated)
        with self.assertRaises(ValueError):
            studio.delete_run({"id": self.key})
        self.assertTrue(self.folder.exists() and unrelated.exists())

    def test_no_checkpoint_paths_or_unvalidated_metadata(self):
        bad = dict(model="secret/path", checkpoint="secret/key.pt", suite="auto",
                   tasks=["secret/path", "matbench_steels"], elapsed="secret", steps="secret",
                   wbm_scope="secret", limit=True, arbitrary="secret")
        self.meta.write_text(json.dumps({**self.data, **bad}))
        row = Studio(self.root).config()["runs"][0]
        self.assertNotIn("secret", json.dumps(row))
        self.assertNotIn("limit", row)
        self.assertEqual(row["tasks"], ["matbench_steels"])

    def test_active_rejected_and_new_history_persisted_without_artifacts(self):
        studio = Studio(self.root)
        finish = threading.Event()
        self.addCleanup(finish.set)
        with patch("matfm_live.studio.subprocess.Popen") as proc:
            proc.return_value.wait.side_effect = lambda: 0 if finish.wait(5) else 1
            rid = studio.start(dict(model="chgnet", wbm_scope="full"))
            current = next(r for r in studio.config()["runs"] if r["id"] == rid)
            self.assertEqual(current["suite"], "discovery")
            self.assertEqual((current["wbm_scope"], current["limit"], current["steps"]),
                             ("full", 256963, 500))
            with self.assertRaises(BlockingIOError):
                studio.delete_run({"id": rid})
            finish.set()
            studio.watcher.join(3)
        loaded = Studio(self.root)
        self.assertEqual(loaded.history[rid]["wbm_scope"], "full")
        self.assertFalse((self.root / rid).exists())
        self.assertEqual(loaded.delete_run({"id": rid}), {"deleted": rid})

    def test_http_authorization_and_strict_body(self):
        server, url = serve(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"X-MatFM": "1", "Content-Type": "application/json",
                   "Origin": "http://" + urlsplit(url).netloc}

        def post(body, route="delete-run", **changes):
            req = Request(url + route, data=json.dumps(body).encode(), headers={**headers, **changes})
            with urlopen(req, timeout=3) as response:
                return json.load(response)

        valid = {"id": self.key}
        for body, kwargs, code in (
            (valid, {"Origin": "https://example.org"}, 403),
            (valid, {"X-MatFM": ""}, 403),
            (valid, {"route": "delete-run?ignore=true"}, 403),
            ({"id": "../" + self.key}, {}, 400),
            ({"id": self.other}, {}, 400),
            ({"id": [self.key]}, {}, 400),
            ({**valid, "path": "."}, {}, 400),
        ):
            with self.subTest(body=body, kwargs=kwargs), self.assertRaises(HTTPError) as caught:
                post(body, **kwargs)
            self.assertEqual(caught.exception.code, code)
            self.assertTrue(self.folder.exists())
        self.assertEqual(post(valid), {"deleted": self.key})
        with urlopen(url + "config") as res:
            self.assertEqual(json.load(res)["runs"], [])
