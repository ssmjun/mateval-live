"""Keep the lab's links, quick preview and downloadable report in sync."""
from hashlib import sha256
import re
import shutil
import struct
import subprocess
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RAW = "https://github.com/ssmjun/mateval-live/raw/refs/heads/english/"


class GuideTest(unittest.TestCase):
    def assert_report_brand(self, report):
        self.assertIn(b"<title>MatEval Live", report)
        self.assertIn(b"MatEval <b>Live</b>", report)
        self.assertIn(b"<footer><span>MatEval Live", report)

    def test_local_links_and_downloads(self):
        for page in [ROOT / "README.md", *DOCS.glob("*.md")]:
            for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf8")):
                with self.subTest(page=page.name, href=href):
                    # Raw HTML renders as source code on GitHub. Point readers to Markdown.
                    self.assertFalse(href.partition("?")[0].endswith(".html")
                                     and ("github" in href or "://" not in href))
                    if href.startswith(RAW):
                        target = ROOT / href.removeprefix(RAW).partition("?")[0]
                        self.assertTrue(target.is_file() and target.stat().st_size > 0)
                        self.assertIn(target.suffix, (".mp4", ".zip"))
                    elif "://" not in href:
                        path, _, anchor = href.partition("#")
                        target = page.parent / path if path else page
                        self.assertTrue(target.is_file())
                        if anchor:
                            headings = re.findall(r"^#+ (.*)$", target.read_text(encoding="utf8"), re.M)
                            slugs = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                            self.assertIn(anchor, slugs)

    def test_example_download(self):
        with zipfile.ZipFile(DOCS / "media" / "MatEval-Example.zip") as archive:
            self.assertEqual(archive.namelist(), ["MatEval-Example.html"])
            report = archive.read("MatEval-Example.html")
        self.assertEqual(report, (DOCS / "index.html").read_bytes())
        self.assert_report_brand(report)
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"wbm-4-26499", report)

    def test_offline_demo_and_inline_walkthrough(self):
        filename = "MatEval-Live-Preview.zip"
        with zipfile.ZipFile(DOCS / "media" / filename) as archive:
            self.assertEqual(archive.namelist(), ["MatEval-Live-Preview.html"])
            report = archive.read("MatEval-Live-Preview.html")
        self.assert_report_brand(report)
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"connect-src 'none'", report)
        for path in (ROOT / "README.md", DOCS / "example.md"):
            body = path.read_text(encoding="utf8")
            self.assertIn(RAW + "docs/media/" + filename, body)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional")
    def test_demo_language_switch_preserves_selection_and_results(self):
        with zipfile.ZipFile(DOCS / "media" / "MatEval-Live-Preview.zip") as archive:
            html = archive.read("MatEval-Live-Preview.html")
        script = r"""
const assert=require('node:assert/strict'),vm=require('node:vm');
const html=require('node:fs').readFileSync(0,'utf8'),nodes={};
function el(id){
  // Model controls are created by drawStudio only after config loads.
  if(id==='model'&&!nodes.studio?.innerHTML)return null;
  return nodes[id]??={id,value:'',checked:false,disabled:false,children:[],options:[],dataset:{},
    classList:{toggle(){},add(){},remove(){}},style:{setProperty(){}},setAttribute(){},removeAttribute(){},
    addEventListener(){},replaceChildren(...a){this.children=this.options=a},querySelector(){return el('stub')},
    querySelectorAll(){return []},getContext(){return null}};
}
const clicks=[];
const document={documentElement:{},getElementById:el,addEventListener(name,cb){if(name==='click')clicks.push(cb)},querySelectorAll(){return []}};
const storage=new Map();
const ctx=vm.createContext({document,console,URL,URLSearchParams,atob,Blob,Response,DecompressionStream,
  localStorage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value)},
  performance,setTimeout(){},setInterval(){},clearInterval(){},clearTimeout(){},scrollTo(){},requestAnimationFrame(){},
  Option:class{constructor(text,value){this.textContent=text;this.value=value}}});
ctx.window=ctx;
const run=code=>vm.runInContext(code,ctx);
(async()=>{
  for(const [,id,data] of html.matchAll(/<script id="(\w+)" type="application\/json">(.*?)<\/script>/gs))
    el(id).textContent=data;
  for(const [,script] of html.matchAll(/<script>(.*?)<\/script>/gs))await run(script);
  assert.equal(run('view'),'studio');
  assert.equal(run('runID'),'');
  assert.equal(el('studio').hidden,false);
  assert.equal(el('studioExit').hidden,true);
  assert.match(el('studio').innerHTML,/목록에서 이 예제를 숨길까요/);
  assert.equal(el('home').hidden,true);
  assert.equal(run('items().length'),0);
  for(const id of ['enableWBM','enableMB']){
    assert.equal(el(id).checked,false);
    assert.equal(el(id).disabled,false);
  }
  assert.equal(el('launch').disabled,true);
  assert.equal(el('stopRun').hidden,true);
  assert.doesNotMatch(el('studio').innerHTML,/id="changeModel"|<select id="(?:checkpoint|device)"/);
  assert.equal(el('planModel').textContent,'CHGNet 0.3.0');
  assert.equal(el('planDevice').textContent,'GPU (CUDA)');
  assert.equal(run('getPlan().data.device'),'cuda');
  assert.match(el('weightMeta').textContent,/chgnet-0.3.0.safetensors/);
  assert.equal(el('pickCrystal').hidden,true);
  assert.equal(el('pickTasks').hidden,true);
  const toggle=()=>el('languageSwitch').onclick();
  assert.equal(document.documentElement.lang,'ko');
  assert.equal(el('languageSwitch').textContent,'English');
  toggle();
  assert.equal(document.documentElement.lang,'en');
  assert.equal(storage.get('mateval.language'),'en');
  assert.equal(el('languageSwitch').textContent,'한국어');
  assert.equal(el('benchWBM').textContent,'5 tasks supported');
  assert.match(el('formHint').textContent,/Select a benchmark/);
  assert.equal(el('launch').disabled,true);

  // Capture the real load promise so assertions run after the offline data has been decoded.
  const poll=ctx.poll;
  let pending;
  ctx.poll=n=>pending=poll(n);
  el('enableWBM').checked=true;
  el('enableWBM').onchange({target:el('enableWBM')});
  assert.doesNotMatch(el('studio').innerHTML,/id="wbmScope"/);
  assert.equal(run('getPlan().data.wbm_scope'),'sample');
  assert.equal(run('getPlan().data.steps'),500);
  assert.equal(+el('nWBM').value,96);
  assert.equal(el('pickCrystal').hidden,false);
  assert.equal(el('launch').disabled,false);
  el('presets').onclick({target:{dataset:{count:'256963'}}});
  assert.equal(run('getPlan().data.wbm_scope'),'full');
  assert.equal(run('getPlan().data.limit'),256963);
  const payload=run('JSON.stringify(getPlan().data)');
  toggle();
  assert.equal(run('JSON.stringify(getPlan().data)'),payload);
  assert.equal(el('benchWBM').textContent,'5개 과제 지원');
  assert.equal(run('runID'),'');
  el('nWBM').value='3';
  const sample=await run("callAPI('run',getPlan().data)");
  assert.equal(run('demoCatalog.runs').find(r=>r.id===sample.id).limit,3);
  el('nWBM').value='96';
  toggle();
  assert.match(el('launch').textContent,/Open example results/);
  await el('launch').onclick();
  await pending;
  assert.equal(el('home').hidden,false);
  assert.equal(el('stopRun').hidden,true);
  assert.equal(run('reportOf(wbms()[0]).n'),96);
  assert.ok(run('ready(wbms()[0])'));
  const metric=run('reportOf(wbms()[0]).metrics.rmsd_auc');
  assert.equal(metric.toFixed(4),'0.6007');
  const firstCard=el('discoPanel').innerHTML.split('<details')[0];
  assert.match(firstCard,/RMSD AUC.*0\.6007/s);
  assert.match(firstCard,/data-samples="\d+">Materials/);
  assert.doesNotMatch(firstCard,/Provisional|Stability decisions|View structures/);
  const tally=run('wbmTally(wbms()[0])');
  assert.equal(tally.done,96);
  assert.equal(tally.matched,94);
  assert.ok(Math.abs(tally.aucSum/tally.done-metric)<1e-10);
  assert.equal(run('wbms()[0].crystals.filter(c=>c.result?.reference?.xyz?.length).length'),96);
  assert.equal((run('taskFlow(wbms()[0])').match(/<span>Complete<\/span>/g)||[]).length,3);

  const id=run('runID'),scores=run('JSON.stringify(reportOf(wbms()[0]).metrics)');
  assert.match(el('exampleMenu').children.find(o=>o.value===id).textContent,/96 WBM oxides/);
  assert.doesNotMatch(el('discoPanel').innerHTML,/[가-힣]/);
  ctx.localStorage.setItem=()=>{throw Error('Storage denied')};
  toggle();
  assert.equal(run('view'),'overview');
  assert.equal(run('runID'),id);
  assert.equal(run('JSON.stringify(reportOf(wbms()[0]).metrics)'),scores);
  assert.match(el('discoPanel').innerHTML,/[가-힣]/);
  assert.match(el('discoPanel').innerHTML.split('<details')[0],/구조 일치도 \(RMSD AUC\).*0\.6007/s);
  assert.match(el('flow').innerHTML,/WBM 구조 최적화.*결정 안정성/s);

  // Replay actual archived data, including shuffled model/DFT atom orders.
  const crystals=run('wbms()[0].crystals');
  const samples=el('discoPanel').innerHTML.match(/data-samples="(\d+)">물질별 분석/)[1];
  for(const click of clicks)click({target:{closest:s=>s==='[data-samples]'?{dataset:{samples}}:null}});
  assert.equal(run('view'),'explorer');
  assert.equal(el('mxTask').value,samples);
  const overall=el('mxScore').innerHTML;
  assert.match(overall,/이번 평가 전체 점수.*WBM 물질 96개.*F1.*0\.8000.*RMSD AUC.*0\.6007.*MAE.*32\.5280/s);
  assert.ok(el('explorer').innerHTML.indexOf('id="mxScore"')<el('explorer').innerHTML.indexOf('id="mxControls"'));
  run("openExplorer(ix(wbms()[0]),'wrong')");
  assert.match(el('mxTotal').textContent,/판정 불일치 4건/);
  assert.equal(el('mxScore').innerHTML,overall);
  run('openExplorer(ix(wbms()[0]))');
  const first=()=>el('mxResults').innerHTML.match(/<small>(wbm-[^<]+)<\/small>/)[1];
  const extreme=(field,asc)=>crystals.reduce((a,b)=>
    (asc?1:-1)*(a.result[field]-b.result[field])<=0?a:b).id;
  assert.equal(first(),extreme('mae',false));
  for(const [column,field] of [['mxReference','target'],['mxPrediction','hull'],['mxError','mae']]){
    for(const asc of [field!=='mae',field==='mae']){
      el(column).onclick();
      assert.equal(first(),extreme(field,asc));
      assert.ok(el(column).innerHTML.includes(asc?'↑':'↓'));
    }
  }
  run("showView('overview')");
  const geometry=run('geometryFor');
  for(const c of crystals){
    const a=geometry(c);
    assert.equal(!!a,c.result.rms!=null,c.id);
    if(!a)continue;
    assert.deepEqual(a.rawReference.symbols,c.symbols);
    const ref=c.result.reference;
    assert.ok(Math.abs(run('volumePerAtom')(ref)-run('volumePerAtom')(a.rawReference))<1e-7);
    const d=a.frame.xyz.map((p,i)=>Math.hypot(...p.map((v,k)=>v-a.reference.xyz[i][k])));
    const rms=Math.sqrt(d.reduce((s,x)=>s+x*x,0)/d.length)/Math.cbrt(run('volumePerAtom')(a.frame));
    assert.ok(Math.abs(rms-c.result.rms)<2e-5,c.id);
    assert.equal(a.distances[a.highlight],Math.max(...a.distances));
  }
  // Exercise the real detail controls. The renderer has its own canvas tests.
  const drawn={};
  ctx.crystalViewer=Object.assign((canvas,group)=>({
    draw(...args){drawn[canvas.id]={group,args}},destroy(){},reset(){}
  }),{color:()=> '#fff'});
  ctx.ResizeObserver=class{observe(){}disconnect(){}};
  ctx.drawLine=()=>{};
  el('content').scrollIntoView=el('structureViewer').scrollIntoView=()=>{};
  const modelHelp=el('modelCaption').textContent;
  // Open the archived trajectory through the same material list the card links to.
  run('openExplorer(ix(wbms()[0]))');
  el('mxFind').value=crystals[0].id;
  el('mxTask').onchange();
  assert.equal(first(),crystals[0].id);
  el('mxResults').onclick({target:{closest:s=>s==='[data-mx-row]'?{dataset:{mxRow:'0'}}:null}});
  assert.equal(run('view'),'detail');
  assert.equal(run('material().id'),crystals[0].id);
  // Studio stays mounted in the background. Its model help and the 3D label
  // must have distinct IDs or getElementById can update the hidden control.
  const ids=markup=>Array.from(markup.matchAll(/\sid="([^"]+)"/g),m=>m[1]);
  const setupIds=new Set(ids(el('studio').innerHTML));
  assert.deepEqual(ids(el('content').innerHTML).filter(key=>setupIds.has(key)),[]);
  assert.equal(el('crystalModelCaption').textContent,'모델이 예측한 구조');
  assert.equal(el('crystalModelName').textContent,'CHGNet 0.3.0');
  const totalScores=el('summaryMetrics').innerHTML;
  assert.match(totalScores,/이번 평가 전체 점수.*96개.*RMSD AUC.*0\.6007/s);
  assert.match(el('content').innerHTML,/다른 물질 결과 보기/);
  assert.doesNotMatch(el('content').innerHTML,/id="stats"|물질별 최종 결과/);
  const checkReadout=(c,i)=>{
    const panel=el('readout').innerHTML;
    assert.match(panel,/모델 ΔE.*DFT ΔE/s);
    const signed=run('signed');
    for(const value of [c.frames[i].hull,c.result.target]){
      assert.ok(panel.includes('<b>'+signed(value)+'</b> <small>meV/atom</small>'));
    }
  };
  checkReadout(crystals[0],79);
  assert.match(el('content').innerHTML,/DFT로 계산한 최종 구조.*?왼쪽 모델 구조만 바뀌어요/s);
  assert.equal(el('dftPane').hidden,false);
  assert.equal(el('viewModes').hidden,false);
  assert.equal(drawn.crystal.group,drawn.dftCrystal.group);
  const dft=drawn.dftCrystal.args[0];
  assert.equal(dft,geometry(crystals[0]).rawReference);
  assert.equal(drawn.crystal.args[0],crystals[0].frames.at(-1));
  assert.match(el('geometryScore').innerHTML,/0\.1650/);
  assert.match(el('atomRows').innerHTML,/0\.524 Å/);
  const step=i=>el('slider').oninput({target:{value:String(i)}});
  step(12);
  checkReadout(crystals[0],12);
  run("metric='fmax';refreshFrame()");
  assert.match(el('readout').innerHTML,/최대 힘.*수렴 기준.*≤ 0\.05.*eV\/Å/s);
  run("metric='energy';refreshFrame()");
  assert.match(el('readout').innerHTML,/초기 구조의 원자당 에너지/);
  assert.doesNotMatch(el('readout').innerHTML,/DFT/);
  run("metric='hull';refreshFrame()");
  assert.equal(drawn.crystal.args[0],crystals[0].frames[12]);
  assert.equal(drawn.dftCrystal.args[0],dft);
  assert.equal(drawn.crystal.args[2],drawn.dftCrystal.args[2]);
  assert.equal(el('stepnum').textContent,'13 / 80');
  assert.equal(el('crystalStep').textContent,'13회차');
  assert.equal(el('modelCaption').textContent,modelHelp);
  el('next').onclick();
  assert.equal(drawn.crystal.args[0],crystals[0].frames[13]);
  el('overlayFinal').onclick();
  assert.equal(el('dftPane').hidden,true);
  assert.equal(run('idx'),79);
  assert.equal(drawn.crystal.args[3].xyz,geometry(crystals[0]).reference.xyz);
  el('sideBySide').onclick();
  assert.equal(drawn.dftCrystal.args[0],dft);
  assert.equal(drawn.crystal.args[0],crystals[0].frames.at(-1));
  el('play').onclick();
  assert.equal(drawn.crystal.args[0],crystals[0].frames[0]);
  assert.equal(drawn.dftCrystal.args[0],dft);
  const select=(name,key,i)=>el(name).onclick({target:{closest:()=>({dataset:{[key]:String(i)}})}});
  select('atomRows','atom',2);
  assert.equal(run('idx'),79);
  for(const id of ['crystal','dftCrystal'])assert.equal(drawn[id].args[3].highlight,2);
  select('materials','i',1);
  checkReadout(crystals[1],79);
  assert.equal(el('summaryMetrics').innerHTML,totalScores);
  assert.match(el('geometryScore').innerHTML,/0\.9929/);
  toggle();
  assert.match(el('geometryScore').innerHTML,/Normalized RMSD/);
  assert.equal(el('crystalModelCaption').textContent,'Model prediction');
  assert.match(el('content').innerHTML,/Final structure from DFT/);
  assert.match(el('summaryMetrics').innerHTML,/Overall task scores.*96 WBM materials/s);
  assert.match(el('readout').innerHTML,/Model ΔE.*DFT ΔE/s);
  assert.doesNotMatch(el('content').innerHTML,/[가-힣]/);
  select('materials','i',11);
  assert.equal(el('viewModes').hidden,true);
  assert.equal(el('atomSection').hidden,true);
  assert.equal(el('pairNote').hidden,false);
  assert.equal(drawn.dftCrystal.args[0],crystals[11].result.reference);
  assert.equal(drawn.dftCrystal.args[3],null);
  assert.match(el('geometryScore').innerHTML,/Structure comparison unavailable/);
  assert.equal(run('JSON.stringify(reportOf(wbms()[0]).metrics)'),scores);
  toggle();
  run("showView('overview')");

  assert.ok(el('exampleMenu').children.some(option=>option.value==='matbench'));
  el('exampleMenu').value='matbench';el('exampleMenu').onchange();
  await pending;
  assert.ok(run('mbs().length>0 && mbs().every(ready)'));
  run("openExplorer(ix(mbs()[0]))");
  assert.match(el('mxScore').innerHTML,/이번 평가 전체 점수.*시료.*(MAE|ROC AUC)/s);
  run("openExplorer(-1)");
  assert.equal(el('mxScore').innerHTML,'');
  run("showView('overview')");
  toggle();
  assert.match(el('tableMain').innerHTML,/Steel yield strength/);
  assert.doesNotMatch(el('tableMain').innerHTML,/[가-힣]/);
  el('exampleMenu').value='extras';el('exampleMenu').onchange();
  await pending;
  assert.match(el('discoPanel').innerHTML,/DynaMat/);
  assert.match(el('discoPanel').innerHTML,/class="discMeasure"><span>Predicted thermal conductivity.*class="discMeasure"><span>DFT thermal conductivity/s);
  assert.doesNotMatch(el('discoPanel').innerHTML,/[가-힣]/);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        subprocess.run(["node", "-e", script], input=html, check=True, timeout=20)

    def test_guide_urls_track_media_content(self):
        # Reusing the URL of a cached animation can leave obsolete copy visible.
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        example = (DOCS / "example.md").read_text(encoding="utf8")
        for prefix, movie, pages in (
                ("wbm-relaxation", "MatEval-Structures.mp4", [readme]),
                ("results-mae", "MatEval-Results.mp4", [readme, example]),
                ("discovery-extras", "MatEval-Discovery-Extras.mp4",
                 [(DOCS / "discovery-extras.md").read_text(encoding="utf8")]),
                ("tutorial-mae", "MatEval-Live-Tutorial.mp4", [readme])):
            clips = list((DOCS / "media").glob(f"{prefix}-*.webp"))
            self.assertEqual(len(clips), 1)
            digest = sha256(clips[0].read_bytes()).hexdigest()[:10]
            self.assertEqual(clips[0].name, f"{prefix}-{digest}.webp")
            video = (DOCS / "media" / movie).read_bytes()
            self.assertEqual(video[4:8], b"ftyp")
            version = sha256(video).hexdigest()[:10]
            for body in pages:
                self.assertRegex(body, rf"!\[[^\]]+\]\((?:docs/)?media/{re.escape(clips[0].name)}\)")
                self.assertIn(f"{RAW}docs/media/{movie}?v={version})", body)
                self.assertNotRegex(body, r"차\s*년|연차|년차|[123]\s*년도")

    def test_playable_previews(self):
        self.assertTrue((DOCS / "media" / "relaxation.webp").is_file())
        for path in (DOCS / "media").glob("*.webp"):
            data = path.read_bytes()
            self.assertEqual(data[8:12], b"WEBP")
            self.assertIn(b"ANIM", data[:128])
            self.assertGreater(data.count(b"ANMF"), 10)
            if path.name != "relaxation.webp":
                # Keep the walkthroughs at the same 1440p resolution as the MP4 downloads.
                # VP8X stores canvas dimensions minus one as 24-bit little-endian values.
                self.assertEqual(data[12:16], b"VP8X", path.name)
                width = int.from_bytes(data[24:27], "little") + 1
                height = int.from_bytes(data[27:30], "little") + 1
                self.assertGreaterEqual(width, 2560, path.name)
                self.assertGreaterEqual(height, 1440, path.name)

    def test_results_walkthrough_and_stills(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        previews = re.findall(r"!\[[^\]]+\]\(docs/media/([^)]+\.webp)\)", readme)
        self.assertTrue(previews and previews[0].startswith("wbm-relaxation-"))
        self.assertIn("](docs/media/results-mae-", readme)
        tutorials = [name for name in previews if name.startswith("tutorial-mae-")]
        self.assertEqual(len(tutorials), 1)
        intro = readme.split("![", 1)[0]
        # A shortcut is optional. If present, it must target the embedded video.
        for link in re.findall(r"\]\(docs/media/(tutorial-mae-[^)]+)\)", intro):
            self.assertEqual(link, tutorials[0])
        self.assertIn("MatEval-Live-Preview.zip", intro)
        # The tutorial must be visible in the opening section, before any setup panels.
        start = re.search(r"^## (?:시작하기|Get started)$", readme, re.M)
        self.assertIsNotNone(start)
        getting_started = re.split(r"^#{1,3} |<details", readme[start.end():], maxsplit=1, flags=re.M)[0]
        self.assertRegex(getting_started, rf"!\[[^\]]+\]\(docs/media/{re.escape(tutorials[0])}\)")
        for name in ("results", "rank", "materials", "overlay", "md", "cps"):
            data = (DOCS / "media" / f"wbm-{name}.png").read_bytes()
            self.assertEqual(data[1:4], b"PNG")
            width, height = struct.unpack(">II", data[16:24])
            self.assertGreaterEqual(width, 1600)
            self.assertGreaterEqual(height, 500)
