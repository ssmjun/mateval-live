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
RAW = "https://github.com/ssmjun/matfm-live/raw/refs/heads/main/"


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
const document={documentElement:{},getElementById:el,addEventListener(){},querySelectorAll(){return []}};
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
  const id=run('runID'),scores=run('JSON.stringify(reportOf(wbms()[0]).metrics)');
  assert.match(el('exampleMenu').children.find(o=>o.value===id).textContent,/96 WBM oxides/);
  assert.doesNotMatch(el('discoPanel').innerHTML,/[가-힣]/);
  ctx.localStorage.setItem=()=>{throw Error('Storage denied')};
  toggle();
  assert.equal(run('view'),'overview');
  assert.equal(run('runID'),id);
  assert.equal(run('JSON.stringify(reportOf(wbms()[0]).metrics)'),scores);
  assert.match(el('discoPanel').innerHTML,/[가-힣]/);

  assert.ok(el('exampleMenu').children.some(option=>option.value==='matbench'));
  el('exampleMenu').value='matbench';el('exampleMenu').onchange();
  await pending;
  assert.ok(run('mbs().length>0 && mbs().every(ready)'));
  toggle();
  assert.match(el('tableMain').innerHTML,/Steel yield strength/);
  assert.doesNotMatch(el('tableMain').innerHTML,/[가-힣]/);
  el('exampleMenu').value='extras';el('exampleMenu').onchange();
  await pending;
  assert.match(el('discoPanel').innerHTML,/DynaMat/);
  assert.doesNotMatch(el('discoPanel').innerHTML,/[가-힣]/);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        subprocess.run(["node", "-e", script], input=html, check=True, timeout=20)

    def test_guide_urls_track_media_content(self):
        # Reusing the URL of a cached animation can leave obsolete copy visible.
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        example = (DOCS / "example.md").read_text(encoding="utf8")
        for prefix, movie, pages in (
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
            if path.name.startswith(("results-mae-", "tutorial-mae-")):
                # README walkthroughs need enough resolution for small dashboard labels.
                # VP8X stores canvas dimensions minus one as 24-bit little-endian values.
                self.assertEqual(data[12:16], b"VP8X", path.name)
                width = int.from_bytes(data[24:27], "little") + 1
                height = int.from_bytes(data[27:30], "little") + 1
                self.assertGreaterEqual(width, 1920, path.name)
                self.assertGreaterEqual(height, 1080, path.name)

    def test_results_walkthrough_and_stills(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn("](docs/media/results-mae-", readme)
        self.assertIn("](docs/media/tutorial-mae-", readme)
        for name in ("results", "rank", "materials", "md", "cps"):
            data = (DOCS / "media" / f"wbm-{name}.png").read_bytes()
            self.assertEqual(data[1:4], b"PNG")
            width, height = struct.unpack(">II", data[16:24])
            self.assertGreaterEqual(width, 1600)
            self.assertGreaterEqual(height, 500)
