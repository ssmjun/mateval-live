"""A frozen sample-local transform may be reused, fitted estimators may not."""
import importlib.util
import unittest
from unittest.mock import patch

from matfm_live import matbench_runner as mb


@unittest.skipUnless(importlib.util.find_spec("sklearn"), "requires Matbench dependencies")
class FrozenFeatures(unittest.TestCase):
    def test_one_pass_and_new_heads(self):
        ids = [str(k) for k in range(5)]
        rows = {k:(str(int(k)+10), float(k)) for k in ids}
        splits = [([i for i in ids if i!=k],[k]) for k in ids]
        seen, heads, events = [], [], []

        class Probe:
            feature_method = 'fixture'
            head_method = 'mean'

            def build_frozen_encoder(self):
                def encode(inputs):
                    seen.extend(inputs)
                    return [[int(k)] for k in inputs]
                return encode

            def fit(self, x, y):
                heads.append((self, list(x[:,0]), y))
                x[:,0] = -1
                self.mean = sum(y)/len(y)

            def predict(self, x):
                assert x[0,0]>=10
                return [self.mean]

        with patch.object(mb,'_load',return_value=(rows,splits)):
            mb.run(lambda kind,**data:events.append((kind,data)),Probe,'matbench_steels')
        self.assertEqual(seen,[str(i+10) for i in range(5)])
        self.assertEqual(len({id(h) for h,x,y in heads}),5)
        for i,(_,x,y) in enumerate(heads):
            self.assertNotIn(i+10,x)
            self.assertNotIn(i,y)
        self.assertEqual(events[-1][0],'summary')
