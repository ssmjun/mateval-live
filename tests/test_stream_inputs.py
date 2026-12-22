"""Offline smoke tests for the large Matbench task loader."""
from importlib.util import find_spec
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from matfm_live import stream_inputs

@unittest.skipUnless(find_spec("ijson") and find_spec("pymatgen"), "install [matbench] for streaming checks")
class StreamingTest(unittest.TestCase):
    def test_baseline_and_custom(self):
        from pymatgen.core import Lattice, Structure
        from matfm_live.matbench_runner import _fractions, _inputs

        st = Structure(Lattice.cubic(4), ["Fe", "O"], [[0,0,0], [.5,.5,.5]])
        d = {"index":[0,1], "data":[[st.as_dict(), 2.5], [st.as_dict(), 1.0]]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'data.json.gz'
            path.write_bytes(gzip.compress(json.dumps(d).encode()))
            for composition_only in (True, False):
                rows = stream_inputs.load_rows(path, "matbench_test", 2, composition_only, root)
                ids = ["mb-test-2", "mb-test-1"]
                self.assertEqual([rows[k][1] for k in ids], [1.0, 2.5])
                xs = _inputs(rows, ids)
                self.assertEqual(list(_fractions(xs)), list(_fractions([st,st])))
                if not composition_only:
                    self.assertEqual(xs[0], st)
                    self.assertEqual(xs[-1], st)
                    self.assertEqual(list(xs[:1]), [st])
                    touched = xs[0]
                    touched.translate_sites(0, [.1,0,0])
                    self.assertEqual(xs[0], st)

    def test_rejects_bad_index_or_count(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'data.json.gz'
            for payload in ({"index":[1],"data":[["NaCl",0]]}, {"index":[0],"data":[]}):
                path.write_bytes(gzip.compress(json.dumps(payload).encode()))
                with self.assertRaises(ValueError):
                    stream_inputs.load_rows(path,"matbench_test",1,True,root)
