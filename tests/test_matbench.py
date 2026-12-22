"""Offline fixtures for split integrity, model isolation and scoring."""

import gzip
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from matfm_live import matbench_runner as mb

HAS_SKLEARN = importlib.util.find_spec("sklearn") is not None


class MatbenchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "rows.json.gz"
        self.wheel = Path(tmp.name) / "splits.whl"
        self.task = "matbench_expt_gap"
        self.ids = [f"mb-expt-gap-{i + 1}" for i in range(5)]
        self.folds = {f"fold_{i}": {"train": [k for k in self.ids if k != held],
                                    "test": [held]}
                      for i, held in enumerate(self.ids)}
        table = {"index": list(range(5)), "data": [[f"X{i}", i] for i in range(5)]}
        self.data.write_bytes(gzip.compress(json.dumps(table).encode()))
        for override in (
            patch.dict(mb.TASKS, {self.task: ("eV", 5, "test")}),
            patch.object(mb, "_fetch", lambda url, sha: self.wheel if url.endswith(".whl") else self.data),
        ):
            override.start()
            self.addCleanup(override.stop)

    def load_fixture(self):
        with ZipFile(self.wheel, "w") as z:
            z.writestr("matbench/matbench_v0.1_validation.json",
                       json.dumps({"splits": {self.task: self.folds}}))
        return mb._load(self.task)

    def test_ids_survive_split_lookup(self):
        rows, splits = self.load_fixture()
        self.assertEqual(list(rows), self.ids)
        self.assertEqual([held[0] for _, held in splits], self.ids)

    def test_reused_test_id_fails(self):
        self.folds["fold_4"] = self.folds["fold_0"]
        with self.assertRaises(ValueError):
            self.load_fixture()

    def test_train_test_overlap_fails(self):
        self.folds["fold_1"]["train"][0] = self.ids[1]
        with self.assertRaises(ValueError):
            self.load_fixture()

    @unittest.skipUnless(HAS_SKLEARN, "requires Matbench dependencies")
    def test_factories_fit_on_train_only(self):
        self.load_fixture()
        fits, events = [], []

        class Spy:
            def fit(self, X, y):
                fits.append((self, X, y))

            def predict(self, X):
                return [0.0 for _ in X]

        mb.run(lambda kind, **kw: events.append((kind, kw)), Spy, self.task)
        self.assertEqual(len({model for model, *_ in fits}), 5)
        for held, (_, X, y) in enumerate(fits):
            self.assertNotIn(f"X{held}", X)
            self.assertNotIn(held, y)
            self.assertEqual(len(y), 4)
        self.assertEqual(events[-1][0], "summary")
        self.assertEqual(events[-1][1]["score"], 2.0)
        self.assertAlmostEqual(events[-1][1]["std"], 2 ** 0.5)

    @unittest.skipUnless(HAS_SKLEARN, "requires Matbench dependencies")
    def test_probability_order_and_invalid_predictions(self):
        class Classifier:
            classes_ = [1, 0]

            def predict_proba(self, X):
                return [[0.9, 0.1]]

        self.assertEqual(mb._predict(Classifier(), ["X"], True)[0], 0.9)
        with self.assertRaises(ValueError):
            mb._predict(Classifier(), ["X", "Y"], True)

        class Regressor:
            def predict(self, X):
                return [float("nan")]

        with self.assertRaises(ValueError):
            mb._predict(Regressor(), ["X"], False)


if __name__ == "__main__":
    unittest.main()
