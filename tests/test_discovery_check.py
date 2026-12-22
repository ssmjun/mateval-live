import contextlib
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from matfm_live.__main__ import main
from matfm_live import discovery_check as check
from matfm_live import discovery_phonons as ph
from matfm_live import wbm_data as wbm


class DiscoveryCheckTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, MATFM_CACHE=str(self.root)))
        self.enterContext(patch.object(check, "_environment"))
        self.stdout = self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_offline_misses_do_not_request_downloads(self):
        with patch.object(ph, "urlopen") as extra, patch.object(wbm, "urlopen") as main_data:
            self.assertEqual(main(["check-discovery", "--offline"]), 1)
            extra.assert_not_called()
            main_data.assert_not_called()
        self.assertIn("DynaMat", self.stdout.getvalue())
        self.assertIn("PhononDB", self.stdout.getvalue())
        self.assertIn("이원자 분자 87종  확인 완료", self.stdout.getvalue())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_full_cache_no_inference(self):
        with patch.object(wbm, "_summary"), patch.object(wbm, "_resolve"), patch.object(wbm, "_get"), \
             patch.object(check.md, "_initial", return_value=(None, 0, [1, 2], [1, 2])) as initial, \
             patch.object(ph, "reference") as ref, patch.object(ph, "_references") as thermal, \
             patch("matfm_live.discovery_runner._build", side_effect=AssertionError("model loaded")):
            self.assertEqual(main(["check-discovery", "--offline"]), 0)
            self.assertEqual(initial.call_count, 8)
            ref.assert_called_once_with(self.root / "discovery", *check.md.DYNAMAT, offline=True)
            thermal.assert_called_once_with(self.root / "discovery", offline=True)

    def test_reports_http_error_and_checks_next_task(self):
        with patch.object(wbm, "_summary"), patch.object(wbm, "_resolve"), patch.object(wbm, "_get"), \
             patch.object(ph, "reference", side_effect=HTTPError("url", 403, "Forbidden", {}, None)), \
             patch.object(ph, "_references") as thermal:
            self.assertEqual(main(["check-discovery"]), 1)
            thermal.assert_called_once()
        self.assertIn("HTTP 403", self.stdout.getvalue())
        self.assertIn("1개 항목", self.stdout.getvalue())

    def test_fallback_is_verified_and_offline_reuses_file(self):
        md5 = hashlib.md5(b"abc", usedforsecurity=False).hexdigest()
        with patch.object(ph, "urlopen", side_effect=[URLError("blocked"), io.BytesIO(b"abc")]) as get:
            target = ph.reference(self.root, "data", 1, md5)
            self.assertEqual(target.read_bytes(), b"abc")
            self.assertEqual(get.call_count, 2)
            self.assertEqual(ph.reference(self.root, "data", 1, md5, offline=True), target)
            target.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                ph.reference(self.root, "data", 1, md5, offline=True)
            self.assertEqual(get.call_count, 2)
