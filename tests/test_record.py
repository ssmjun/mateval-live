"""Self-contained recordings, CLI routing, and browser transport checks."""
import base64
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.request import urlopen

from matfm_live.__main__ import main, plan
from matfm_live.record import Recorder, _pack, page, read_logs, serve


class TestRecord(unittest.TestCase):
    def test_product_name_in_live_and_saved_reports(self):
        for live in (True, False):
            with self.subTest(live=live):
                html = page([], live=live)
                self.assertIn("<title>MatEval Live", html)
                self.assertIn("MatEval <b>Live</b>", html)
                self.assertIn("<footer><span>MatEval Live", html)

    def test_offline_and_truncated(self):
        with TemporaryDirectory() as td:
            p = Path(td)
            bad_label = '</script><script>console.log(123)</script>'
            a = Recorder(p, {})
            emit = a.emit_for('matbench')
            emit('task', model=bad_label, total=5)
            emit('summary', score=0.1, std=0)
            html = a.finish().read_text(encoding='utf8')
            self.assertNotIn(bad_label, html)
            self.assertNotIn('%%EVENTS%%', html)
            self.assertNotIn('%%crystal.js%%', html)
            self.assertNotIn('%%alignment.js%%', html)
            self.assertIn('function alignCrystal(', html)
            self.assertIn('const LIVE=false;', html)
            with (p / 'matbench.jsonl').open('a') as fp:
                fp.write('{"partial":')
            rows = read_logs([p / 'matbench.jsonl'])
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['model'], bad_label)
            self.assertIn('const LIVE=false;', page(rows))

    def test_poll_only_delta(self):
        with TemporaryDirectory() as td:
            a = Recorder(Path(td), {})
            server, url = serve(a)
            try:
                emit = a.emit_for('discovery')
                emit('task', task='WBM', total=3, steps=10)
                emit('crystal', name='AB')
                with urlopen(url, timeout=3) as response:
                    self.assertIn('const LIVE=true;', response.read().decode())
                with urlopen(url+'events?1', timeout=3) as response:
                    body = json.load(response)
                self.assertFalse(body['done'])
                self.assertEqual(body['total_events'], 2)
                self.assertEqual([e['type'] for e in body['rows']], ['crystal'])
                a.finish()
                with urlopen(url+'events?2', timeout=3) as response:
                    self.assertEqual(json.load(response), dict(done=True, rows=[], total_events=2))
            finally:
                server.shutdown()
                server.server_close()

    def test_large_recording_paging_and_offline_replay(self):
        rows = [dict(i=i, name="산화물") for i in range(8195)]
        packed = _pack(rows)
        self.assertTrue(packed.startswith("gz:"))
        self.assertEqual(json.loads(gzip.decompress(base64.b64decode(packed[3:]))), rows)
        with TemporaryDirectory() as td:
            a = Recorder(Path(td), {})
            a.events = rows
            a.finished = True
            server, url = serve(a)
            try:
                with urlopen(url+'events?0', timeout=3) as response:
                    first = json.load(response)
                self.assertFalse(first["done"])
                self.assertTrue(first["more"])
                self.assertEqual(first["total_events"], len(rows))
                with urlopen(url+'events?8192', timeout=3) as response:
                    last = json.load(response)
                self.assertTrue(last["done"])
                self.assertEqual(last["total_events"], len(rows))
                self.assertEqual(first["rows"] + last["rows"], rows)
            finally:
                server.shutdown()
                server.server_close()

    def test_routes_by_capability(self):
        self.assertEqual(list(plan('chgnet', 'auto')), ['discovery'])
        self.assertEqual(list(plan('baseline', 'auto')), ['matbench'])
        self.assertEqual(plan('examples.my_model', 'auto')['matbench'].__name__, 'make_regressor')
        self.assertEqual(plan('examples.my_model', 'matbench',
                              'matbench_glass')['matbench'].__name__, 'make_classifier')
        self.assertTrue(callable(plan('examples.my_model:make_calculator',
                                      'discovery')['discovery']))
        with self.assertRaises(ValueError):
            plan('chgnet', 'matbench')

    def test_rebuild_distinct_jobs(self):
        with TemporaryDirectory() as td:
            p = Path(td)
            files = [p / f'{i}.jsonl' for i in range(2)]
            for f in files:
                f.write_text('{"type":"task","task":"WBM","job":"discovery"}\n')
            output = p / 'rerun.html'
            self.assertEqual(main(['report', *map(str, files), '-o', str(output)]), 1)
            text = output.read_text(encoding='utf8')
            self.assertIn('"job":"1"', text)
            self.assertIn('"job":"0"', text)
