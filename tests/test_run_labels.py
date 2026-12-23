"""Time-zone aware run labels across saved, live and standalone reports."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matfm_live.studio import Studio


STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


class RunLabels(unittest.TestCase):
    def test_manifest_time_beats_server_clock_and_does_not_change_delete_guard(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        key = "20261222-012633-0123456789ab"
        row = dict(id=key, model="baseline", status="complete", suite="matbench")
        marker = root / (key + ".studio.json")
        marker.write_text(json.dumps(row))
        (root / key).mkdir()
        manifest = root / key / "manifest.json"
        manifest.write_text(json.dumps(dict(created="2026-12-22T18:26:33+09:00", token="hidden")))
        studio = Studio(root)
        view, = studio.config()["runs"]
        self.assertEqual(view["created"], "2026-12-22T09:26:33+00:00")
        self.assertNotIn("hidden", json.dumps(view))
        self.assertEqual(studio.history[key], row)
        for bad in ("2026-12-22T18:26:33", "hidden", ["secret"], "2026-02-30T09:26:00Z"):
            manifest.write_text(json.dumps(dict(created=bad)))
            self.assertNotIn("created", studio.config()["runs"][0])
        self.assertEqual(studio.delete_run({"id": key}), {"deleted": key})

    def test_submission_time_survives_missing_manifest(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        studio = Studio(root)
        with patch("matfm_live.studio.subprocess.Popen") as popen:
            popen.return_value.wait.return_value = 1
            key = studio.start(dict(model="chgnet"))
            studio.watcher.join(3)
        view, = Studio(root).config()["runs"]
        self.assertEqual(key, view["id"])
        self.assertEqual(dt.datetime.fromisoformat(view["created"]).utcoffset(), dt.timedelta(0))

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional")
    def test_same_kst_on_other_hosts_and_duplicate_tasks(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        script = viewer[:viewer.index("const jobs =")] + launcher[:launcher.index("function historySetup()")] + """
const assert=require('node:assert/strict');
const created='2026-12-22T09:26:45.885646+00:00';
assert.equal(runStamp(created),'20261222_18h26m');
assert.equal(runStamp('2026-12-22T18:26:01+09:00'),runStamp(created));
assert.equal(runStamp('2026-12-31T15:00:03Z'),'20270101_00h00m');
for(const value of [null,{},'bad','2026-12-22T09:26:45','2026-02-30T12:00:00Z'])
  assert.equal(runStamp(value),'');
const modelName=j=>j.meta.model,taskName=j=>j.task;
const job={meta:{model:'CHGNet',created},task:'WBM'};
assert.deepEqual(taskRunLabels([job]),['20261222_18h26m  WBM (CHGNet)']);
assert.deepEqual(taskRunLabels([job,job]),['20261222_18h26m  WBM (CHGNet) #1','20261222_18h26m  WBM (CHGNet) #2']);
assert.deepEqual(taskRunLabels([{...job,meta:{model:'CHGNet'}}]),['WBM (CHGNet) #1']);
const legacy={model:'chgnet',id:'20261222-012645-0123456789ab',status:'complete'};
const studio=true,extra={},config={models:[],runs:[{...legacy,created,checkpoint:'<model>'}]};
assert.equal(historyLabel(config.runs[0]).date,'20261222_18h26m KST');
assert.equal(historyLabel(legacy).date,'20261222_01h26m (서버 시각)');
const nodes={model:{},runsTotal:{},myRuns:{}}, document={getElementById:id=>nodes[id]};
const renderModels=()=>{}, fields=()=>{}, formatTime=()=>'3초';
updateStudio();
assert.match(nodes.myRuns.innerHTML,/<b>20261222_18h26m KST<[/]b>/);
assert.ok(nodes.myRuns.innerHTML.includes('&lt;model&gt;'));
assert.ok(nodes.myRuns.innerHTML.includes('data-run="'+legacy.id+'"'));
assert.match(nodes.myRuns.innerHTML,/실행 기록 삭제">삭제</);
extra.demo=true;
lastHistory=null;
updateStudio();
assert.match(nodes.myRuns.innerHTML,/예제 숨기기">숨기기</);
assert.doesNotMatch(nodes.myRuns.innerHTML,/삭제/);
"""
        subprocess.run(["node", "-e", (STATIC / "locale.js").read_text(encoding="utf8") + script], env={**os.environ, "TZ": "America/Los_Angeles"},
                       check=True)
