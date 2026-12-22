"""True velocity-Verlet integration smoke tests without weights or network."""
import importlib.util
import json
import unittest

from matfm_live.md_speed import _numbers, benchmark

HAVE_ASE = all(importlib.util.find_spec(m) for m in ('ase', 'numpy'))


class MdTimingTest(unittest.TestCase):
    def test_speed_arithmetic(self):
        a = _numbers([0.1, 0.3, 0.4, 0.2], 2.0)
        self.assertAlmostEqual(a['mean_s'], 0.25)
        self.assertAlmostEqual(a['median_s'], 0.25)
        self.assertAlmostEqual(a['steps_per_s'], 4.)
        self.assertAlmostEqual(a['p90_s'], 0.37)
        self.assertAlmostEqual(a['eta_1ps_s'], 125.)
        self.assertAlmostEqual(a['eta_10ps_s'], 1250.)
        self.assertAlmostEqual(_numbers([.25], 3.)['eta_1ps_s'], 83.5)

    def test_invalid_protocol(self):
        for kwargs in (dict(steps=0), dict(warmup=-1), dict(dt_fs=float('nan')),
                       dict(temperature_K=0), dict(repeats=[(0,1,1)])):
            with self.assertRaises(ValueError):
                benchmark(**kwargs)
        with self.assertRaises(ValueError):
            _numbers([float('inf')], 1.0)

    @unittest.skipUnless(HAVE_ASE, 'requires ASE')
    def test_actual_timesteps_calls_and_callback(self):
        import numpy as np
        from ase.calculators.calculator import Calculator

        class Free(Calculator):
            implemented_properties = ['forces']

            def __init__(self):
                super().__init__()
                self.frames = []

            def calculate(self, atoms, properties, system_changes):
                super().calculate(atoms, properties, system_changes)
                self.frames.append(atoms.get_positions())
                self.results['forces'] = np.zeros((len(atoms),3))

        calc = Free()
        calls, warm = [], []
        data = benchmark(factory=lambda: (calc, 'mp2020'), model='Free', steps=5, warmup=2,
                         on_step=lambda *args: calls.append(args), on_warmup=lambda *args: warm.append(args))
        self.assertEqual(warm, [(i,n,2) for i in range(2) for n in range(3)])
        json.dumps(data, allow_nan=False)
        self.assertEqual(data['force_calls'], 16)
        self.assertEqual(len(calc.frames), 16)
        self.assertEqual([c['atoms'] for c in data['cases']], [10, 80])
        self.assertEqual([(i,n) for i,n,_,_ in calls], [(i,n) for i in range(2) for n in range(1,6)])
        for i, case in enumerate(data['cases']):
            self.assertAlmostEqual(case['temperature_start_K'], 300.)
            self.assertAlmostEqual(case['temperature_end_K'], 300.)
            self.assertEqual(len(case['times_s']), 5)
            self.assertEqual(len(case['warmup_times_s']), 2)
            self.assertAlmostEqual(case['mean_s'], calls[(i+1)*5-1][3])
            delta = np.diff(np.asarray(calc.frames[i*8:(i+1)*8]), axis=0)
            self.assertGreater(np.linalg.norm(delta[0]), 0)
            self.assertLess(np.max(np.abs(delta-delta[0])), 1e-12)


class MdImportTest(unittest.TestCase):
    def read(self, data):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from matfm_live.timing import read_timing

        with TemporaryDirectory() as td:
            p = Path(td) / 'timing.json'
            p.write_text(json.dumps(data))
            return read_timing(p)

    def test_different_lengths_and_timesteps(self):
        cases = [dict(atoms=10, times_s=[.1]*1000), dict(atoms=80, times_s=[1., 2.], dt_fs=.5)]
        result = self.read(dict(model='test', cases=cases, dt_fs=1.))
        a,b = result['cases']
        self.assertEqual([a['steps'],b['steps']], [1000,2])
        self.assertAlmostEqual(a['eta_1ps_s'], 100.)
        self.assertAlmostEqual(b['eta_1ps_s'], 3000.)
        self.assertAlmostEqual(b['median_s'], 1.5)

    def test_inconsistent_metrics(self):
        case = dict(atoms=10, times_s=[.1,.2], dt_fs=1.)
        for update in (dict(atoms=0), dict(mean_s=.9), dict(steps=5), dict(dt_fs=0),
                       dict(times_s=[]), dict(times_s=[float('inf')]), dict(times_s=[-1.])):
            with self.assertRaises(ValueError):
                self.read(dict(model='test', cases=[case | update]))
