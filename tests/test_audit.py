"""Independent score audits and checks on measured timings."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from matfm_live.audit import evaluate, fold_scores, signature
from matfm_live.timing import read_timing


class AuditTests(unittest.TestCase):
    def test_threshold_and_ties(self):
        pts = [dict(y=0, pred=.5), dict(y=1, pred=.5), dict(y=1, pred=.75)]
        s = fold_scores(pts, True)
        self.assertEqual(s['rocauc'], .75)
        self.assertEqual(s['balanced_accuracy'], .75)
        self.assertAlmostEqual(s['accuracy'], 2/3)
        with self.assertRaises(ValueError):
            fold_scores(pts + [dict(y=0, pred=1.1)], True)

    def test_regression_and_signature(self):
        pts = [dict(id='x', y=0., pred=.2), dict(id='y', y=-2., pred=-1.)]
        s = fold_scores(pts, False)
        self.assertAlmostEqual(s['mape'], .5)
        self.assertAlmostEqual(s['mae'], .6)
        self.assertEqual(signature(pts), signature(reversed(pts)))
        self.assertNotEqual(signature(pts), signature([pts[0], dict(pts[1], y=-3.)]))

    def test_no_incomplete_final_scores(self):
        events = [dict(type='task', task='matbench_steels', n=1)]
        self.assertEqual(evaluate(events)['status'], 'partial')
        result = evaluate(events + [dict(type='summary', score=0., std=0.)])
        self.assertEqual(result['status'], 'invalid')
        self.assertEqual(result['metrics'], {})

    def test_wall_time(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / 'md.json'
            case = dict(atoms=10, times_s=[.10, .18], dt_fs=1.)
            data = dict(model='test', cases=[case])
            file.write_text(json.dumps(data))
            result = read_timing(file)['cases'][0]
            self.assertAlmostEqual(result['measured_wall_s'], .28)
            self.assertAlmostEqual(result['eta_1ps_s'], 140)
            case['measured_wall_s'] = 42
            file.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                read_timing(file)
