"""Native archive guards, tested offline without the optional Matbench package."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matfm_live import native_matbench as native


class NativeExportChecks(unittest.TestCase):
    def test_float_probabilities_and_numeric_limits(self):
        for value in (False, 0, 1, 1.001, -0.01, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                native._predictions([dict(id="x", y=0, pred=value)], ["x"], [False], True)
        for value in (0.0, 0.5, 1.0):
            self.assertEqual(native._predictions([dict(id="x", y=0, pred=value)],
                                                 ["x"], [False], True), [value])

    def test_changed_target_and_reordered_samples(self):
        points = [dict(id="a", y=3, pred=4), dict(id="b", y=5, pred=7)]
        self.assertEqual(native._predictions(points, ["a", "b"], [3, 5], False), [4., 7.])
        with self.assertRaises(ValueError):
            native._predictions(points, ["b", "a"], [5, 3], False)
        with self.assertRaises(ValueError):
            native._predictions(points, ["a", "b"], [3, 4], False)
        with self.assertRaises(ValueError):
            native._predictions(points + points, ["a", "b"], [3, 5], False)

    def test_complete_and_ambiguous_logs(self):
        name = "matbench_expt_gap"
        meta = dict(type="task", task=name, benchmark="matbench_v0.1", n=5, total=5,
                    model="test", unit="eV", metric="MAE", data_sha256="test",
                    split_wheel_sha256=native._WHEEL[1])
        folds = [dict(type="fold", fold=i, points=[{}]) for i in range(1, 6)]
        entries = [meta, *folds, dict(type="summary")]
        with TemporaryDirectory() as td, patch.dict(native.TASKS, {name: ("eV", 5, "test")}):
            f = Path(td) / "demo.jsonl"
            def write(rows):
                f.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf8")
            write(entries)
            self.assertEqual(native._load_log(f)[0], name)
            for invalid in (entries[:-1], entries[:3] + entries[4:], [meta, *entries],
                            [*entries, dict(type="error")]):
                write(invalid)
                with self.assertRaises(ValueError):
                    native._load_log(f)
            f.write_text('{"type":"fold","type":"summary"}', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON field"):
                native._load_log(f)
