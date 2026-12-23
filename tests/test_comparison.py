"""Compare completed Studio runs offline, including protocol and cohort rejection."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matfm_live import audit, discovery_runner as preview
from matfm_live.comparison import compare_runs
from matfm_live.matbench_runner import TASKS, _WHEEL


def oxides(predictions, steps=2):
    inputs, refs = preview._load("inputs"), preview._load("references")
    rows = [dict(type="start", task="WBM", t=0),
            dict(type="task", task="WBM", total=len(predictions), steps=steps, scope="preview"),
            dict(type="phase", stage="relax", convention="mp2020")]
    results = []
    for material, prediction in zip(inputs, predictions):
        mid = material["id"]
        ref = refs[mid]
        target = ref["hull"] * 1000
        energy = prediction / 1000 + ref["element_ref_per_atom"] + ref["hull_reference"]
        rows.append(dict(type="crystal", id=mid, symbols=["O"], energy_convention="mp2020"))
        for step in range(1, steps+1):
            rows.append(dict(type="frame", id=mid, xyz=[[step, 0, 0]], step=step, fmax=.01,
                             cell=[[1,0,0], [0,1,0], [0,0,1]], hull=prediction, energy=energy))
        item = dict(type="result", id=mid, target=target, hull=prediction, mae=abs(prediction-target),
                    converged=True, rms=None, auc=0)
        rows.append(item)
        results.append(item)
    return rows + [dict(type="summary", t=10, **preview._summary(results))]


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.history = {}

    def save(self, rows, job="discovery", status="complete"):
        key = f"20261222-1000{len(self.history):02d}-0123456789ab"
        self.history[key] = dict(id=key, status=status)
        path = self.root / key
        path.mkdir()
        report = audit.evaluate(rows)
        self.assertEqual(report["status"], "complete", report.get("reason"))
        (path/"scores.json").write_text(json.dumps({job:report}))
        (path/(job+".jsonl")).write_text("".join(json.dumps(dict(row, job=job))+"\n" for row in rows))
        return key

    def compare(self, current, baseline, task="WBM"):
        return compare_runs(self.root, self.history, current, baseline, task)

    def test_previous_best_and_explicit(self):
        best = self.save(oxides([20,-15,120]))
        before = self.save(oxides([-50, -15,120]))
        other = self.save(oxides([20,-15,120], steps=1))
        partial = self.save(oxides([20,-15,120]), status="partial")
        now = self.save(oxides([20, 5,120]))
        self.save(oxides([19.68,-16.679,108.864]))  # A later run cannot be an automatic baseline.
        result = self.compare(now, "previous")
        self.assertEqual(result["baseline_id"], before)
        self.assertEqual(result["unit"], "meV/atom")
        self.assertEqual((result["fixed"], result["regressed"]), (1, 1))
        self.assertEqual((result["improved"], result["worsened"]), (1, 1))
        self.assertAlmostEqual(result["metrics"]["mae"]["delta"], (-69.36+20)/3)
        fixed = result["examples"]["fixed"][0]
        self.assertEqual((fixed["current"], fixed["baseline"]), (20, -50))
        self.assertEqual(result["structures"][fixed["id"]]["xyz"], [[2,0,0]])
        self.assertEqual(len(result["structures"]), 2)
        self.assertEqual(self.compare(now, "best")["baseline_id"], best)
        self.assertEqual(self.compare(now, before), result)
        for key in (now, other, partial, "../bad"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.compare(now, key)
        for status in ("running", "failed", "interrupted", "partial"):
            self.history[now]["status"] = status
            with self.assertRaises(ValueError):
                self.compare(now, before)

    def test_changed_protocol_malformed_rows_and_links(self):
        old = self.save(oxides([20,-15]))
        now = self.save(oxides([-20,15]))
        log = self.root / old / "discovery.jsonl"
        original = log.read_text()
        rows = list(map(json.loads, original.splitlines()))
        for bad in (rows[:-1], rows + [rows[-1]], rows[:3]+rows[3:6]+rows[3:],
                    [r | {"protocol":{"fmax":.01}} if r["type"]=="task" else r for r in rows],
                    [r | {"target":0} if r["type"]=="result" else r for r in rows]):
            log.write_text("".join(json.dumps(row)+"\n" for row in bad))
            with self.assertRaises(ValueError):
                self.compare(now, old)
        log.unlink()
        log.symlink_to(self.root / now / log.name)
        with self.assertRaises(ValueError):
            self.compare(now, old)
        with self.assertRaises(ValueError):
            self.compare(now, "previous")

    def test_older_preview_and_untrusted_scores(self):
        rows = oxides([10,-20,95])
        rows[0]["device"] = "cpu"
        old = self.save([e for e in rows if e["type"] != "phase"])
        rows[0]["device"] = "cuda"
        current = self.save(rows)
        result = self.compare(current, old)
        self.assertEqual(result["metrics"]["mae"]["delta"], 0)
        self.assertEqual(result["structures"], {})
        self.assertNotIn("elapsed_s", result["metrics"])
        scores = self.root / old / "scores.json"
        data = json.loads(scores.read_text())
        for changed in ({"status":"partial"}, {"unit":"eV/atom"}, {"metrics":{"mae":0}}):
            scores.write_text(json.dumps({"discovery":data["discovery"] | changed}))
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.compare(current, old)

    def test_matbench_probability_threshold_fold_and_best(self):
        task = "matbench_glass"
        self.enterContext(patch.dict(TASKS, {task:("", 10, "data")}))
        folds = [[dict(id=f"{i}-{y}", y=y, pred=float(y)) for y in [0,1]] for i in range(5)]
        refs = {task:dict(signatures=list(map(audit.signature, folds)), input_type="composition")}
        self.enterContext(patch.object(audit, "catalog", return_value=refs))

        def save_run(pred, job):
            rows = [dict(type="task", task=task, n=10, total=5, unit="", metric="ROC AUC",
                         data_sha256="data", split_wheel_sha256=_WHEEL[1])]
            for i, points in enumerate(folds, 1):
                pp = [p | dict(pred=pred[p["y"]]) for p in points]
                values = audit.fold_scores(pp, True)
                rows.append(dict(type="train", fold=i, ntrain=8, ntest=2))
                rows.append(dict(type="fold", fold=i, points=pp, score=values["rocauc"],
                                 balanced_accuracy=values["balanced_accuracy"]))
            rows.append(dict(type="summary", score=values["rocauc"], std=0,
                             balanced_accuracy=values["balanced_accuracy"]))
            return self.save(rows, job)

        best = save_run([.2, .7], task)
        before = save_run([.9, .1], task)
        now = save_run([.5, .8], "matbench")
        result = self.compare(now, before, task)
        self.assertEqual(result["metrics"]["rocauc"]["delta"], 1)
        self.assertEqual(result["fixed"], 10)
        self.assertEqual(len(result["examples"]["fixed"]), 5)
        self.assertEqual(self.compare(now, "best", task)["baseline_id"], best)
        log = self.root / before / (task+".jsonl")
        log.write_text(log.read_text().replace("0-0", "0-1"))
        with self.assertRaises(ValueError):
            self.compare(now, before, task)
