// All plots, frames and metrics are drawn from the Python runner's events.
'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>'"]/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', "'":'&#39;', '"':'&quot;'
}[c]));
const fixed = (n, places=3) => Number.isFinite(n) ? n.toFixed(places) : '—';
// Preserve the side of the DFT hull even when rounding would give ±0.00.
const signed = n => !Number.isFinite(n)?'—':(n>0?'+':'')+
  (n!==0&&Math.abs(n)<.005?n.toPrecision(2):fixed(n,2));
const sub = name => esc(name).replace(/\d/g, d=>'₀₁₂₃₄₅₆₇₈₉'[d]);
const mean = xs => xs.length ? xs.reduce((x,y)=>x+y,0)/xs.length : null;
const number = x => Number(x).toLocaleString('en-US');
const runClock = new Intl.DateTimeFormat('en-GB', {
  timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit',
  hour:'2-digit',minute:'2-digit',hourCycle:'h23'
});
function runStamp(created){
  // Offset-free timestamps would silently use the viewer's own time zone.
  if(typeof created!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)$/.test(created))return '';
  const instant=new Date(created);
  if(!Number.isFinite(instant.getTime())||created.slice(11,13)>'23')return '';
  const day=created.slice(0,10);
  if(new Date(day).toISOString().slice(0,10)!==day)return '';
  const parts=Object.fromEntries(runClock.formatToParts(instant).map(p=>[p.type,p.value]));
  return parts.year+parts.month+parts.day+'_'+parts.hour+'h'+parts.minute+'m';
}
function taskRunLabels(list,modelFor=modelName){
  const stamps=list.map(j=>runStamp(j.meta.created));
  const names=list.map((j,i)=>(stamps[i]?stamps[i]+'  ':'')+taskName(j)+' ('+modelFor(j)+')');
  return names.map((name,i)=>!stamps[i]||names.indexOf(name)!==names.lastIndexOf(name)
    ?name+' #'+(i+1):name);
}
const pill = (s,cls='') => `<em class="pill ${cls}">${esc(s)}</em>`;
const hullName = h => !Number.isFinite(h)?tr('미평가','Unscored'):h<=0?tr('안정','stable'):tr('불안정','unstable');
let hullRule,wbmLabels,structureUnavailableLabel,structureUnavailableNote;
onLanguageChange(()=>{
  hullRule=tr('ΔE는 DFT 기준면(convex hull)과의 에너지 차이예요. ΔE ≤ 0이면 안정, ΔE > 0이면 불안정으로 봐요.',
    'ΔE is the energy relative to the DFT convex hull. ΔE ≤ 0 means stable and ΔE > 0 means unstable.');
  structureUnavailableLabel=tr('구조 비교 불가','Structure comparison unavailable');
  structureUnavailableNote=tr(
    '모델과 DFT의 원자 위치를 일대일로 비교할 수 없어 구조 점수는 0점이에요. 안정성 판정과 힘 수렴은 따로 평가해요.',
    'The model and DFT structures could not be compared atom by atom, so the structure score is 0. Stability and force convergence are evaluated separately.');
  wbmLabels={
    tp:tr('DFT 판단: 안정, 모델 판단: 안정','DFT: stable, Model: stable'),
    tn:tr('DFT 판단: 불안정, 모델 판단: 불안정','DFT: unstable, Model: unstable'),
    fp:tr('DFT 판단: 불안정, 모델 판단: 안정','DFT: unstable, Model: stable'),
    fn:tr('DFT 판단: 안정, 모델 판단: 불안정','DFT: stable, Model: unstable'),
    failed:tr('계산 실패','Calculation failed'),excluded:tr('이상치 제외','Outlier excluded'),unscored:tr('안정성 미평가','Stability unscored')
  };
});
// A valid RMSD can also yield zero. A failed calculation has its own diagnosis.
function structureUnavailable(result){
  return !result.failure&&result.rms==null;
}
function wbmOutcome(result){
  if(result?.failure)return 'failed';
  if(result?.excluded)return 'excluded';
  if(!Number.isFinite(result?.target)||!Number.isFinite(result?.hull))return 'unscored';
  return result.hull<=0 ? (result.target<=0?'tp':'fp') : (result.target<=0?'fn':'tn');
}
function wbmComparison(r){
  if(!r)return '';
  const key=wbmOutcome(r);
  if(key==='failed')return r.converged!=null?tr('에너지 보정에 실패해 최종 안정성을 판단할 수 없어요.','The energy correction failed after relaxation, so no final decision is available.'):tr('계산이 멈춰 모델의 최종 판정이 없어요.','The calculation stopped before the model returned a final decision.');
  if(key==='excluded')return tr('에너지가 이상치여서 모델의 최종 판정을 제외했어요.','The energy was an outlier, so the final model decision was excluded.');
  if(key==='unscored')return tr('ΔE를 비교할 수 없어 안정성은 평가하지 않았어요.','Stability could not be scored without comparable ΔE values.');
  const same=key==='tp'||key==='tn';
  if(isEnglish())return `DFT classifies this material as <b>${hullName(r.target)}</b> (${signed(r.target)} meV/atom). The model predicts <b>${hullName(r.hull)}</b> (${signed(r.hull)} meV/atom).`;
  return `DFT 계산에서는 이 물질을 <b>${hullName(r.target)}</b> (${signed(r.target)} meV/atom)으로 판정했${same?'고':'지만'}, 모델은 최종적으로 <b>${hullName(r.hull)}</b> (${signed(r.hull)} meV/atom)으로 예측했어요.`;
}
function wbmBadge(result){
  if(!result)return pill(fetching&&!active?.error?tr('진행 중','Running'):tr('미완료','Incomplete'),'neutral');
  const k=wbmOutcome(result);
  return pill(wbmLabels[k],k==='tp'||k==='tn'?'':k==='unscored'?'neutral':'warn');
}
function wbmScopeText(j){
  const scope=j.task.scope||j.meta.wbm_scope;
  return scope==='full'?tr('WBM 전체','Full WBM'):scope==='sample'?tr('WBM 표본','WBM sample'):tr('WBM 산화물 예제','WBM oxide example');
}
const wbmTotal=256963;
function wbmCoverage(n){
  if(!Number.isInteger(n)||n<=0||n>wbmTotal)return '';
  if(n===wbmTotal)return tr('WBM 전체 평가 100% ('+number(n)+'개)',`100% of WBM (${number(n)} materials)`);
  // Four decimals keep 1 and 256,962 materials distinct from 0% and 100%.
  const percent=+(100*n/wbmTotal).toFixed(4);
  return tr('WBM 전체의 '+percent+'% ('+number(n)+'개) 부분 평가',`${percent}% of WBM (${number(n)} ${n===1?'material':'materials'})`);
}
const frameBudget = task => (task.steps||1)+(task.protocol?1:0); // Initial state plus FIRE updates.
const forceTolerance = task => Number(task.protocol?.fmax)||.05;
const forceConverged = (task,fmax) => Number.isFinite(fmax)&&
  (task.protocol?fmax<forceTolerance(task):fmax<=forceTolerance(task));
const jobs = new Map();
let active, fetching=LIVE, offset=0, follow=LIVE, current=0, idx=0, metric='hull', overlayMode=false;
let viewer, timer, selectedFold=0, plot, resize, stageJob, query='', pinned=false;

function absorb(events){
  for(const e of events){
    offset++;
    const key=e.job??'0';
    if(!jobs.has(key)) jobs.set(key,{key,raw:[],crystals:[],folds:[],trains:[],task:{},meta:{}});
    const job=jobs.get(key);
    job.raw.push(e);
    if(e.type==='queued')job.queued=e;
    if(e.type==='skip')job.skip=e.message;
    if(e.type==='start') job.meta=e;
    if(e.type==='task') job.task=e;
    if(e.type==='crystal') job.crystals.push({...e,frames:[]});
    if(e.type==='frame') job.crystals.at(-1)?.frames.push(e);
    if(e.type==='result' && job.crystals.length) job.crystals.at(-1).result=e;
    if(e.type==='train') job.trains.push(e);
    if(e.type==='fold') job.folds.push(e);
    if(e.type==='summary') job.summary=e;
    if(e.type==='error'){job.error=e.message;job.issue=e.issue}
    if(active==null || (fetching && follow && !pinned)) active=job;
  }
}
function isDiscovery(j){ return j.task.task==='WBM'||j.meta.suite==='discovery'||j.queued?.suite==='discovery'; }
function progress(done,total,caption,label){
  $('scope').textContent=caption;
  $('count').textContent=label||`${done} / ${total}`;
  $('progressbar').style.width=100*done/(total||1)+'%';
}
function choose(k,position){
  stopPlay();
  active=[...jobs.values()][k];pinned=true;follow=position==null&&fetching&&!active.summary;
  current=position??0;idx=Math.max(0,(material()?.frames.length||1)-1);
  selectedFold=0;query='';mbFilter='';metric='hull';overlayMode=false;
  crystalPage=Math.floor(current/crystalPageSize);
  historyEnd=null;
  stageJob=null;showCount=40;showView('detail');
}
function renderDetail(){
  if(!active)return;
  const j=active,t=j.task,disc=isDiscovery(j),meta=j.meta;
  const list=[...jobs.values()];
  $('tabs').innerHTML=taskRunLabels(list).map((label,k)=>'<option value="'+k+'" '+(list[k]===j?'selected':'')+'>'+esc(label)+'</option>').join('');
  $('tabs').onchange=()=>choose(+$('tabs').value);
  const model=['both','chgnet','baseline',undefined].includes(meta.model)?t.model:meta.model;
  $('kicker').textContent=[model,disc?wbmScopeText(j):t.task,disc?meta.device?.toUpperCase():'v0.1'].filter(Boolean).join('\u2003');
  $('title').textContent=disc?tr('WBM 구조 최적화','WBM structure relaxation'):taskName(j);
  const elapsed=when(j.raw.at(-1));
  $('clock').textContent=[runStamp(meta.created)?new Date(meta.created).toLocaleString(tr('ko-KR','en-US'),{timeZone:'Asia/Seoul'})+' KST':'',elapsed!=null?tr('실행 시작 후 '+fixed(elapsed,1)+'초',fixed(elapsed,1)+' s elapsed'):''].filter(Boolean).join('\u2003');
  const notes=disc?
    (t.scope==='full'||t.scope==='sample'?tr(
      wbmScopeText(j)+' '+number(t.total)+'개를 FIRE로 최적화해요. 구조당 최대 '+number(t.steps)+'스텝까지 진행하며 힘 수렴 기준은 '+forceTolerance(t)+'&nbsp;eV/Å이에요. 초기 구조도 평가 횟수에 포함해요. ',
      `${wbmScopeText(j)}, ${number(t.total)} ${t.total===1?'structure':'structures'}. FIRE runs for up to ${number(t.steps)} steps per structure with a force threshold of ${forceTolerance(t)}&nbsp;eV/Å. The evaluation count includes the initial structure. `):
    tr('WBM 산화물 96개 중 선택한 수만큼 순서대로 평가해요. 처음 세 물질은 예측 결과가 서로 다른 예시예요. 예제 점수는 공식 순위에 쓸 수 없어요. ','The selected materials are evaluated in order from a set of 96 WBM oxides. The first three illustrate different outcomes. Scores from this example do not qualify for the official leaderboard. '))+
    esc(hullRule)+tr(' F1은 안정성 판정을, RMSD AUC는 원자 위치를 DFT 결과와 비교한 점수예요. 힘 수렴은 최종 최대 힘으로 판단해요.</p><p>원자 크기는 실제 비율과 달라요. 같은 셀에서 1.2–2.75&nbsp;Å 떨어진 금속 원자와 산소 원자는 선으로 연결해요. 나란히 볼 때는 각 셀의 크기를 유지해요. 겹쳐 볼 때는 두 셀의 변 길이와 각도를 평균해 원자 위치를 비교해요.',' F1 compares DFT and model stability decisions. RMSD AUC measures agreement between DFT and model relaxations. The final maximum force determines force convergence independently.</p><p>Atom sizes are illustrative. Lines connect metal and oxygen atoms 1.2–2.75&nbsp;Å apart in the same cell. Side by side, each cell retains its dimensions. The final overlay compares atomic positions using the mean cell lengths and angles.'):
    tr('Matbench v0.1 공식 분할에 따라 폴드마다 모델을 학습하고 테스트 시료를 한 번씩 예측해요. 최종 점수는 5개 폴드의 평균이에요. 분류 과제의 ROC AUC는 예측 확률로 계산해요. 테스트 결과를 학습에 다시 사용하지 마세요.','Each official Matbench v0.1 fold uses a newly trained predictor. Each test sample gets one prediction. The final score averages all five folds. ROC AUC uses predicted probabilities for classification. Keep test results out of training.');
  const credit=disc?tr('WBM 데이터 출처','WBM source')+'&emsp;J. Riebesell, Matbench Discovery data (doi.org/10.6084/m9.figshare.22715158.v42). CC BY 4.0 (creativecommons.org/licenses/by/4.0/)':
    tr('Matbench 데이터 출처','Matbench source')+'&emsp;Dunn et al. (2020), doi.org/10.1038/s41524-020-00406-3'+(t.data_sha256?'<br>Data SHA-256 '+esc(t.data_sha256):'');
  $('provenance').innerHTML=`<p>${notes}</p><p>${credit}</p><p>${esc([meta.python?'Python '+meta.python:'',...Object.entries(meta.versions||{}).map(([a,b])=>a+' '+b)].filter(Boolean).join(', '))}</p>`;
  if(meta.checkpoint)$('provenance').innerHTML+='<p class="stamp">'+weightStamp(j)+'</p>';
  $('follow').hidden=!disc||!fetching||follow;
  if($('history').open)historyList();
  const ready=disc?j.crystals.some(c=>c.frames.length||c.result):j.folds.length>0;
  if(stageJob!==j){
    viewer?.destroy(); viewer=null; resize?.disconnect(); resize=null; plot=null; stageJob=null;
  }
  $('summaryMetrics').innerHTML=scoreTiles(j);
  if(['invalid','skipped'].includes(reportOf(j).status)){
    $('content').innerHTML='<div class="card hold">'+esc(serverMessage(reportOf(j).reason)||tr('이 기록은 검증을 마치지 못했어요.','This run has not been verified.'))+'</div>';
    return;
  }
  if(!ready){
    const train=j.trains.at(-1);
    progress(0,t.total||0,disc?tr('구조 준비 중','Preparing structures'):tr('데이터 준비 중','Preparing data'));
    $('content').innerHTML=`<div class="card hold">${esc(j.error?tr('계산이 중단됐어요.','The calculation stopped.'):train?tr('폴드 '+train.fold+' 학습 중 (학습 '+number(train.ntrain)+'개, 평가 '+number(train.ntest)+'개)',`Training fold ${train.fold} (${number(train.ntrain)} training samples, ${number(train.ntest)} test samples)`):fetching?phaseCaption(j):tr('저장된 예측이 없어요.','No predictions were saved.'))}</div>`;
    return;
  }
  if(stageJob!==j){
    stageJob=j;
    if(disc) initCrystal(); else initMB();
  }
  if(disc) drawCrystals(); else drawMB();
}
const nightMode=()=>$('darkPalette').media==='screen';
function reflectTheme(){
  $('themeSwitch').setAttribute('aria-checked',String(nightMode()));
  $('themeSwitch').title=nightMode()?tr('다크 모드 끄기','Turn off dark mode'):tr('다크 모드 켜기','Turn on dark mode');
}
reflectTheme();
$('themeSwitch').onclick=()=>{
  $('darkPalette').media=nightMode()?'not all':'screen';
  reflectTheme();
  try{localStorage.setItem('matfm-live.dark',nightMode()?'on':'off')}catch{}
  if(stageJob&&stageJob===active&&$('content').offsetWidth){
    if(!isDiscovery(active))drawScatter();
    else if(material()?.frames.length)drawLine();
  }
};
function setupPlot(id, painter){
  resize=new ResizeObserver(()=>painter());
  resize.observe($(id));
}
function drawing(node){
  const W=node.clientWidth,H=node.clientHeight,scale=Math.min(2,devicePixelRatio||1);
  node.width=W*scale; node.height=H*scale;
  const g=node.getContext('2d'); g.scale(scale,scale);
  g.lineWidth=1;g.font='11px Arial,sans-serif';g.textBaseline='middle';
  const night=nightMode();
  function line(x,y,a,b,color=night?'#43586c':'#e3e9ed',dash=[],width=1){
    g.strokeStyle=color;g.lineWidth=width;g.setLineDash(dash);
    g.beginPath();g.moveTo(x,y);g.lineTo(a,b);g.stroke();g.setLineDash([]);
  }
  function text(s,x,y,align='center',color=night?'#ccdae5':'#52687a'){
    g.textAlign=align;g.fillStyle=color;g.fillText(s,x,y);
  }
  function dot(x,y,r,color){g.fillStyle=color;g.beginPath();g.arc(x,y,r,0,2*Math.PI);g.fill()}
  return {g,W,H,line,text,dot,night};
}
const crystalPageSize=30;
let crystalPage=0;
function initCrystal(){
  $('content').innerHTML=`<div class="grid" id="crystalGrid">
   <div class="card dark" id="structureViewer">
    <div class="line top"><div><h2 id="formula"></h2><p class="mono" id="ident"></p></div>
     <div class="seg" id="viewModes" hidden>
      <button id="sideBySide">${tr('나란히 보기','Side by side')}</button>
      <button id="overlayFinal">${tr('최종 구조 겹치기','Overlay final structures')}</button>
     </div>
    </div>
    <div class="structurePair">
     <div>
      <div class="structureLabel"><b id="crystalModelCaption"></b>
       <div id="modelStep"><span id="crystalModelName"></span><span id="crystalStep"></span></div>
      </div>
      <div class="stage"><canvas aria-labelledby="crystalModelCaption" aria-describedby="modelStep" id="crystal"></canvas></div>
     </div>
     <div id="dftPane" hidden>
      <div class="structureLabel"><b id="dftCaption">${tr('DFT로 계산한 최종 구조','Final structure from DFT')}</b>
       <div id="dftPlayback">${tr('재생하면 왼쪽 모델 구조만 바뀌어요','Only the model on the left changes during playback.')}</div>
      </div>
      <div class="stage"><canvas aria-labelledby="dftCaption" aria-describedby="dftPlayback" id="dftCrystal"></canvas></div>
     </div>
     <button id="reset" class="reset" title="${tr('시점 초기화','Reset view')}">↺</button>
    </div>
    <div id="legend" class="legend"></div>
    <p id="pairNote" hidden></p>
    <div class="playbar"><button id="play" aria-label="${tr('경로 재생 또는 멈춤','Play or pause trajectory')}">▶</button><button id="prev" class="step" title="${tr('이전 평가','Previous evaluation')}">‹</button>
    <input id="slider" type="range" min="0" step="1" aria-label="${tr('모델 최적화 단계','Model relaxation step')}"><button id="next" class="step" title="${tr('다음 평가','Next evaluation')}">›</button><span id="stepnum"></span></div>
   </div>
   <div class="card pad" id="geometryPanel" hidden>
    <h2>${tr('최종 구조와 DFT 비교','Final structure vs. DFT')}</h2>
    <div id="geometryScore"></div>
    <div id="atomSection" hidden>
     <div class="line"><h3>${tr('원자별 위치 차이','Atomic displacements')}</h3><small>${tr('평균 셀에서 비교했어요. 원자를 눌러 두 구조에서 위치를 확인하세요.','Select an atom to see its position in the mean cell.')}</small></div>
     <div id="atomRows"></div>
    </div>
   </div>
   <div class="card pad" id="trajectoryPanel">
    <div class="line"><h2>${tr('최적화 경로','Relaxation path')}</h2><div class="seg" id="metrics"><button data-m="hull">${tr('모델 ΔE','Model ΔE')}</button><button data-m="fmax">${tr('최대 힘','Max force')}</button><button data-m="energy">${tr('원자당 에너지','Energy per atom')}</button></div></div>
    <div id="readout"></div>
    <div class="chart"><canvas id="trace" aria-label="${tr('선 그래프를 클릭해 해당 평가로 이동','Select a point to jump to its evaluation')}"></canvas></div>
    <div id="insight" class="caption"></div>
   </div>
  </div>
  <div class="card pad" id="crystalFinal" hidden></div>
  <div id="crystalNote" class="caption" hidden></div>
  <div class="card">
   <div class="section line"><h2>${active.task.total===1?tr('물질 평가 결과','Material result'):tr('다른 물질 결과 보기','Browse other materials')}</h2>
    <button type="button" class="jump" data-samples="${ix(active)}">${tr('물질별 분석 ↗','Materials ↗')}</button>
   </div>
   <div class="tablebox" id="crystalTable"><table><thead><tr><th>${tr('결정과 WBM ID','Crystal and WBM ID')}</th><th>${tr('안정성 판정 비교','Stability decisions')}</th><th>${tr('평가 횟수','Evaluations')}</th><th>${tr('구조 점수','Structure score')}</th><th>DFT ΔE (meV/atom)</th><th>${tr('모델 ΔE','Model ΔE')} (meV/atom)</th><th>${tr('최종 힘 수렴','Final force convergence')}</th></tr></thead><tbody id="materials"></tbody></table></div>
   <div class="line mxPager" id="crystalPages" hidden>
    <small id="crystalRange"></small>
    <div class="flex"><button class="btn" id="crystalPrev">${tr('이전','Previous')}</button>
     <button class="btn" id="crystalNext">${tr('다음','Next')}</button></div>
   </div>
  </div>`;
  for(const [id,d] of [['crystalPrev',-1],['crystalNext',1]])$(id).onclick=()=>{
    follow=false;crystalPage+=d;drawCrystalTable();
    $('crystalTable').scrollTop=0;
    $('follow').hidden=!fetching;
  };
  $('materials').onclick=e=>{
    const row=e.target.closest('tr[data-i]');
    if(!row)return;
    const i=+row.dataset.i,point=active.crystals[i];
    if(!point.frames.length&&!point.result)return;
    stopPlay();current=i;idx=Math.max(0,point.frames.length-1);overlayMode=false;follow=false;
    viewer.reset();drawCrystals();
    $('content').scrollIntoView({block:'start'});
  };
  $('materials').onkeydown=e=>{if(e.key==='Enter')e.target.closest('tr[data-i]')?.click()};
  const camera={},model=crystalViewer($('crystal'),camera),reference=crystalViewer($('dftCrystal'),camera);
  viewer={model,reference,reset:model.reset,destroy(){model.destroy();reference.destroy()}};
  $('reset').onclick=viewer.reset;
  $('sideBySide').onclick=()=>{overlayMode=false;refreshFrame()};
  $('overlayFinal').onclick=()=>{
    stopPlay();follow=false;overlayMode=true;idx=material().frames.length-1;refreshFrame();
  };
  $('atomRows').onclick=e=>{
    const button=e.target.closest('button[data-atom]');
    if(!button)return;
    const pair=geometryFor(material());
    if(!pair)return;
    pair.highlight=+button.dataset.atom;
    stopPlay();follow=false;idx=material().frames.length-1;refreshFrame();
    $('structureViewer').scrollIntoView({block:'nearest'});
  };
  $('slider').oninput=e=>seek(+e.target.value);
  $('prev').onclick=()=>seek(idx-1);
  $('next').onclick=()=>seek(idx+1);
  $('play').onclick=()=>{
    if(timer){stopPlay();return}
    follow=false;overlayMode=false;
    if(idx>=material().frames.length-1) idx=0;
    $('play').textContent='Ⅱ';refreshFrame();
    timer=setInterval(()=>{
      if(idx>=material().frames.length-1) return stopPlay();
      idx++;refreshFrame();
    },110);
  };
  for(const el of $('metrics').children)el.onclick=()=>{metric=el.dataset.m;refreshFrame()};
  const move=e=>{if(plot){const x=e.clientX-$('trace').getBoundingClientRect().left;seek(plot(x))}};
  $('trace').onpointerdown=move;
  $('trace').onpointermove=e=>{if(e.buttons===1)move(e)};
  setupPlot('trace',()=>{if(stageJob&&isDiscovery(stageJob)&&stageJob===active&&material()?.frames.length) drawLine()});
}
function stopPlay(){clearInterval(timer);timer=null;if($('play'))$('play').textContent='▶'}
function material(){return active.crystals[current]}
function seek(i){
  stopPlay(); follow=false; overlayMode=false;
  idx=Math.min(Math.max(i,0),material().frames.length-1);
  refreshFrame();
}
function drawCrystalTable(){
  const list=active.crystals;
  const count=Math.ceil(list.length/crystalPageSize);
  crystalPage=Math.max(0,Math.min(crystalPage,count-1));
  const first=crystalPage*crystalPageSize,last=Math.min(first+crystalPageSize,list.length);
  $('crystalPages').hidden=count<=1;
  $('crystalPrev').disabled=crystalPage===0;
  $('crystalNext').disabled=last===list.length;
  $('crystalRange').textContent=number(first+1)+'–'+number(last)+' / '+number(list.length)+tr('개','');
  $('materials').innerHTML=list.slice(first,last).map((c,i)=>{
    const k=first+i;
    const r=c.result;
    return `<tr tabindex="0" class="pick ${current===k?'chosen':''}" data-i="${k}"${current===k?' aria-current="true"':''}>
    <td><b>${sub(c.name)}</b><small>${esc(c.id)}</small></td><td>${wbmBadge(r)}</td><td>${number(r?.steps??c.frames.length)}</td><td>${fixed(r?.auc)}</td>
    <td>${signed(r?.target)}</td><td>${r?.failure||r?.excluded?'—':signed(r?.hull)}</td><td>${r?.converged==null?'—':r.converged?tr('수렴','Converged'):tr('미수렴','Not converged')}</td></tr>`;
  }).join('');
}
function drawCrystals(){
  const j=active;
  const latest=j.crystals.findLastIndex(c=>c.frames.length||c.result);
  if(follow||current>latest){
    current=latest;idx=Math.max(0,material().frames.length-1);
    crystalPage=Math.floor(current/crystalPageSize);
  }
  const completed=wbmTally(j).done;
  progress(completed,j.task.total,
    wbmScopeText(j),`${number(completed)} / ${number(j.task.total)}${tr('개','')}`);
  drawCrystalTable();
  const c=material();
  $('crystalGrid').hidden=!c.frames.length;
  $('crystalFinal').hidden=!!c.frames.length;
  const r=c.result;
  $('crystalNote').hidden=!r;
  $('follow').hidden=!fetching||follow;
  if(r){
    const notes=[wbmComparison(r)];
    if(!r.failure&&Number.isFinite(r.hull)&&!r.excluded){
      if(c.energy_convention==='mp_raw')notes.push(tr('최종 에너지에 MP2020 보정을 적용했어요.','The final energy includes the MP2020 correction.'));
      else if(Number.isFinite(c.frames.at(-1)?.hull)&&hullName(c.frames.at(-1).hull)!==hullName(r.hull))
        notes.push(tr('채점할 때 형성 에너지를 반올림해서 마지막 단계와 최종 판정이 달라요.','Rounding the formation energy during scoring changed the decision from the last frame.'));
    }
    if(r.converged!=null)notes.push(r.converged?tr('최종 힘 기준 충족','Final force threshold met'):tr('최종 힘 기준 미충족','Final force threshold missed'));
    if((!c.frames.length||!r.reference)&&!r.failure&&Number.isFinite(r.rms)){
      notes.push(tr('정규화 RMSD ','Normalized RMSD ')+fixed(r.rms,4)+
        tr(' (0에 가까울수록 DFT 구조와 비슷해요)',' (closer to 0 means closer to the DFT structure)'));
    }
    if((!c.frames.length||!r.reference)&&structureUnavailable(r))notes.push(`<div><b>${structureUnavailableLabel}</b>　${structureUnavailableNote}</div>`);
    $('crystalNote').innerHTML=notes.join('　')+(r.failure?(r.issue?diagnosticCard(r.issue,tr('계산 실패','Calculation failed'),serverMessage(r.failure)):' '+esc(serverMessage(r.failure))):'');
  }
  if(!c.frames.length){
    const note=tr('이 물질은 최종 결과만 저장해서 3D 경로가 없어요.','Only the final result was saved for this material. No 3D trajectory is available.');
    $('crystalFinal').innerHTML=`<div class="line"><h2>${sub(c.name)} <small>${esc(c.id)}</small></h2>${wbmBadge(r)}</div>
       <div class="discoNums">
         <div><small>DFT ΔE (meV/atom)</small><b>${signed(r.target)} (${hullName(r.target)})</b></div>
         <div><small>${tr('모델 ΔE (meV/atom)','Model ΔE (meV/atom)')}</small><b>${r.failure||r.excluded||!Number.isFinite(r.hull)?'—':signed(r.hull)+' ('+hullName(r.hull)+')'}</b></div>
         <div><small>${tr('모델 에너지 (eV/atom)','Model energy (eV/atom)')}</small><b>${fixed(r.energy,4)}</b></div>
         <div><small>${tr('최대 힘 (eV/Å)','Max force (eV/Å)')}</small><b>${fixed(r.fmax,4)}</b></div>
         <div><small>${tr('구조 점수','Structure score')}</small><b>${fixed(r.auc,4)}</b></div>
         <div><small>${tr('평가 횟수','Evaluations')}</small><b>${r.steps==null?'—':number(r.steps)}</b></div>
       </div>${r.failure?'':'<p class="muted">'+note+'</p>'}`;
    return;
  }
  $('formula').innerHTML=sub(c.name); $('ident').textContent=c.id;
  const checkpoint=j.meta.checkpoint;
  const label=checkpoint&&j.meta.model==='examples.chgnet_probe'
    ?choiceLabel({id:'chgnet_probe'},{name:checkpoint}):checkpoint||modelName(j);
  $('crystalModelName').textContent=label;
  $('crystalModelName').title=label;
  showGeometry(c);
  refreshFrame();
}
// Only the model has a trajectory. Recover a correspondence once per final
// snapshot and never pair raw atom indices when the alignment is uncertain.
const geometryCache=new WeakMap();
function geometryFor(c){
  const r=c.result;
  if(!r?.reference||r.failure||!Number.isFinite(r.rms))return null;
  if(!geometryCache.has(r)){
    const pair=alignCrystal(c.frames.at(-1),c.symbols,r.reference,r.rms);
    if(pair){
      pair.order=pair.distances.map((_,i)=>i).sort((i,j)=>pair.distances[j]-pair.distances[i]);
      pair.highlight=pair.order[0];
      pair.side={frames:c.frames,symbols:c.symbols,result:{reference:pair.rawReference}};
      pair.overlay={frames:[pair.frame,pair.reference],symbols:c.symbols,result:{}};
    }
    geometryCache.set(r,pair);
  }
  return geometryCache.get(r);
}
function volumePerAtom({cell:[a,b,c],xyz}){
  return Math.abs(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/xyz.length;
}
function showGeometry(c){
  const r=c.result,ref=r?.reference;
  $('geometryPanel').hidden=!ref||!!r.failure;
  if($('geometryPanel').hidden)return;
  const pair=geometryFor(c);
  // A running job may refresh this view while an earlier crystal is selected.
  if(viewer.result===r)return;
  viewer.result=r;
  const model=volumePerAtom(c.frames.at(-1)),dft=volumePerAtom(ref);
  const volume=Number.isFinite(model)&&Number.isFinite(dft)&&dft>0?
    `<div class="cellSize"><b>${tr('원자당 부피','Volume per atom')}</b>
      <span>${tr('모델','Model')} ${fixed(model,2)} Å³</span><span>DFT ${fixed(dft,2)} Å³</span><b>${signed((model/dft-1)*100)}%</b></div>`:'';
  const caption=!Number.isFinite(r.rms)?structureUnavailableNote:r.rms>=.05?
    tr('정규화 RMSD가 0.05 이상이면 원자 위치 차이가 커서 구조 점수는 0점이에요.',
       'A normalized RMSD of 0.05 or more gives a structure score of zero.'):
    tr('DFT와 원자 위치가 비슷할수록 구조 점수는 1에, 정규화 RMSD는 0에 가까워져요.',
       'Closer atomic positions give a score nearer 1 and a normalized RMSD nearer 0.');
  const rms=Number.isFinite(r.rms)&&r.rms>0&&r.rms<.001?r.rms.toPrecision(4):fixed(r.rms,4);
  $('geometryScore').innerHTML=`<div class="comparisonValues"><div><span>${tr('구조 점수','Structure score')}</span><div><b>${fixed(r.auc,4)}</b> <small>/ 1</small></div></div>
    <div><span>${tr('정규화 RMSD','Normalized RMSD')}</span><div>${Number.isFinite(r.rms)?'<b>'+rms+'</b>':pill(structureUnavailableLabel,'warn')}</div></div></div>
    <p class="muted">${caption}</p>${volume}`;
  $('atomSection').hidden=!pair;
  $('atomRows').innerHTML=pair?pair.order.map(i=>{
    const d=pair.distances[i];
    return `<button data-atom="${i}"><b>${esc(c.symbols[i])} #${i+1}</b>
      <span>${d>0&&d<.0005?'&lt;0.001':fixed(d,3)} Å</span></button>`;
  }).join(''):'';
  $('atomRows').scrollTop=0;
}
function drawPair(c,f){
  const pair=geometryFor(c),ref=pair?.rawReference||c.result?.reference;
  if(!pair||f!==c.frames.at(-1))overlayMode=false;
  const dual=!!ref&&!overlayMode;
  $('viewModes').hidden=!pair;
  $('dftPane').hidden=!dual;
  for(const [id,on] of [['sideBySide',!overlayMode],['overlayFinal',overlayMode]]){
    $(id).className=on?'active':'';
    $(id).setAttribute('aria-pressed',String(on));
  }
  $('crystalModelCaption').textContent=overlayMode?tr('모델과 DFT의 최종 구조','Final model and DFT structures'):
    tr('모델이 예측한 구조','Model prediction');
  $('crystalStep').textContent=overlayMode?tr('평균 셀에서 비교','Compared in the mean cell'):
    tr(f.step+'회차','Step '+f.step);
  const legend=[...new Set(c.symbols)].map(sym=>`<span><i style="background:${crystalViewer.color(sym)}"></i>${esc(sym)}</span>`);
  if(overlayMode){
    viewer.model.draw(pair.frame,c.symbols,pair.overlay,{xyz:pair.reference.xyz,highlight:pair.highlight});
    legend.unshift('<span>'+tr('모델 원자','Model atoms')+'</span>');
    legend.push('<span class="dftRing">DFT</span>');
  }else{
    const selection=pair?{highlight:pair.highlight}:null;
    viewer.model.draw(f,c.symbols,pair?.side||c,selection);
    if(dual)viewer.reference.draw(ref,ref.symbols,pair?.side||c,selection);
  }
  if(pair){
    const i=pair.highlight;
    const detail=i===pair.order[0]&&pair.distances[i]>.0005?tr('최종 위치 차이가 가장 큰 원자','Largest final displacement'):tr('선택한 원자','Selected atom');
    legend.push(`<span class="selectedRing">${detail} (${esc(c.symbols[i])} #${i+1})</span>`);
    for(const button of $('atomRows').children)button.setAttribute('aria-pressed',String(+button.dataset.atom===i));
  }
  legend.push('<span class="hint">'+(dual?tr('두 구조의 배율은 같아요. 어느 쪽을 드래그해도 함께 회전해요.','Both views use the same scale. Drag either to rotate both.'):
    !c.result&&fetching?tr('이 물질의 계산이 끝나면 DFT 구조가 함께 표시돼요','DFT appears when this material finishes'):
    tr('드래그로 회전','Drag to rotate'))+'</span>');
  $('legend').innerHTML=legend.join('');
  $('pairNote').hidden=!(dual&&!pair);
  if(dual&&!pair)$('pairNote').textContent=tr(
    '원자 대응을 확인할 수 없어 원래 방향으로 표시해요. 두 화면의 같은 위치에 있는 원자가 서로 다를 수 있어요.',
    'Atom pairing could not be verified. Original orientations are shown, so positions may not correspond.');
}

function refreshFrame(){
  const c=material(),f=c.frames[idx],r=c.result;
  if(!f)return;
  $('follow').hidden=!fetching||follow;
  drawPair(c,f);
  $('slider').max=c.frames.length-1;$('slider').value=idx;
  $('stepnum').textContent=`${f.step} / ${r?c.frames.length:frameBudget(active.task)}`;
  $('prev').disabled=idx===0;$('next').disabled=idx===c.frames.length-1;
  if(f.hull==null&&metric==='hull')metric='energy';
  for(const el of $('metrics').children){
    el.disabled=el.dataset.m==='hull'&&f.hull==null;
    el.className=metric===el.dataset.m?'active':'';
  }
  const unit={hull:'meV/atom',energy:'eV/atom',fmax:'eV/Å'}[metric];
  const tolerance=forceTolerance(active.task);
  const converged=forceConverged(active.task,f.fmax);
  const reading=(label,value,state='')=>`<div><span>${label}${state?pill(state,'neutral'):''}</span><div><b>${value}</b> <small>${unit}</small></div></div>`;
  let readings;
  if(metric==='hull'){
    readings=reading(tr('모델 ΔE','Model ΔE'),signed(f.hull),hullName(f.hull));
    if(Number.isFinite(r?.target))readings+=reading('DFT ΔE',signed(r.target),hullName(r.target));
  }else if(metric==='fmax'){
    readings=reading(tr('최대 힘','Max force'),fixed(f.fmax,4),converged?tr('수렴','Converged'):tr('미수렴','Not converged'))+
      reading(tr('수렴 기준','Force threshold'),(active.task.protocol?'&lt; ':'≤ ')+tolerance);
  }else{
    readings=reading(tr('원자당 에너지','Energy per atom'),fixed(f.energy,4))+
      reading(tr('초기 구조의 원자당 에너지','Initial energy per atom'),fixed(c.frames[0].energy,4));
  }
  $('readout').innerHTML=`<div class="comparisonValues${metric==='energy'?'':' traceKeys'}">${readings}</div>`;
  const flip=c.frames.findIndex((a,i,v)=>i>0&&Number.isFinite(a.hull)&&Number.isFinite(v[i-1].hull)&&(a.hull<=0)!==(v[i-1].hull<=0));
  const at=c.frames.findIndex(x=>forceConverged(active.task,x.fmax));
  let note='';
  if(metric==='hull'){
    if(flip>=1){
      const x=c.frames[flip],y=c.frames[flip-1];
      note=isEnglish()
        ?`The first change was at <button class="jump" id="jump">evaluation ${x.step}</button>. <b>${hullName(y.hull)} → ${hullName(x.hull)}</b><br>Model ΔE　${signed(y.hull)} → ${signed(x.hull)} meV/atom`
        :`<button class="jump" id="jump">${x.step}회차</button>에 모델의 판단이 처음 바뀌었어요. <b>${hullName(y.hull)} → ${hullName(x.hull)}</b><br>모델 ΔE　${signed(y.hull)} → ${signed(x.hull)} meV/atom`;
    }else{
      note=isEnglish()
        ?`The model predicted <b>${hullName(f.hull)}</b> throughout the recorded trajectory (${number(c.frames.length)} ${c.frames.length===1?'evaluation':'evaluations'}).`
        :`모델은 ${number(c.frames.length)}번의 평가에서 ${c.frames.length>1?'모두 ':''}<b>${hullName(f.hull)}</b>으로 판단했어요.`;
    }
  }else if(metric==='fmax'){
    const limit=tr(`${tolerance}&nbsp;eV/Å ${active.task.protocol?'미만':'이하'}`,
                   `${active.task.protocol?'&lt;':'≤'} ${tolerance}&nbsp;eV/Å`);
    note=at>=0?tr(
      `<button id="jump" class="jump">${c.frames[at].step}회차</button>에 최대 힘이 처음으로 수렴 기준(${limit})을 충족했어요.`,
      `The maximum force first met the threshold (${limit}) at <button id="jump" class="jump">evaluation ${c.frames[at].step}</button>.`):tr(
      `최대 힘이 한 번도 수렴 기준(${limit})을 충족하지 못했어요.`,
      `The maximum force never met the threshold (${limit}) along this trajectory.`);
    note+=tr('<br>구조 일치도와 안정성은 따로 평가해요.','<br>Agreement with the DFT structure and the stability decision are assessed separately.');
  }else{
    const hint=c.energy_convention==='mp_raw'?(
      active.task.scope==='preview'?tr('산화물 예제에서는 MP2020 보정을 적용하지 않아 안정성을 평가하지 않아요.','Stability is unavailable because the oxide example does not apply the MP2020 correction.'):
      tr('안정성 평가에는 MP2020 보정을 거친 최종 에너지가 필요해요.','Stability scoring requires an MP2020-corrected final energy.')):
      f.hull==null?tr('비교할 에너지 기준이 없어 안정성을 평가하지 않아요.','No energy reference is available for stability scoring.'):tr('그래프를 누르면 해당 단계의 구조를 볼 수 있어요.','Select a point to view the model structure at that step.');
    const delta=`<b>${signed(1000*(f.energy-c.frames[0].energy))}&nbsp;meV/atom</b>`;
    note=tr(`초기 구조와 비교해 에너지가 ${delta} 변했어요. ${hint}`,`The model energy changed by ${delta} from the initial structure. ${hint}`);
  }
  $('insight').innerHTML=note;
  if($('jump'))$('jump').onclick=()=>seek(metric==='hull'?flip:at);
  drawLine();
}
function drawLine(){
  const c=material(),arr=c.frames;
  if(!arr.length)return;
  const {W,H,line,dot,text,g,night}=drawing($('trace'));
  const values=arr.map(v=>v[metric]),hull=metric==='hull';
  const target=hull?c.result?.target:metric==='fmax' ? forceTolerance(active.task) : null;
  const all=values.concat(target!=null?[target]:[],metric==='energy'?[]:[0]);
  const min=Math.min(...all),max=Math.max(...all),delta=(max-min)||Math.max(.001,Math.abs(max)*.02);
  const low=min-.1*delta,high=max+.1*delta;
  const L=54,R=W-19,T=14,B=H-30;
  const n=c.result?arr.length:frameBudget(active.task);
  const x=i=>L+(R-L)*i/Math.max(1,n-1);
  const y=v=>B-(B-T)*(v-low)/(high-low);
  plot=pos=>Math.round((pos-L)/(R-L)*(n-1));
  for(let i=0;i<=4;i++){
    const v=min+(max-min)*i/4;
    if(i&&max===min)continue;
    if(hull && Math.abs(y(v)-y(0))<14)continue;
    line(L,y(v),R,y(v));text(fixed(v,hull?0:metric==='fmax'?2:4),L-7,y(v),'right');
  }
  for(const tick of [...new Set([1,...[.25,.5,.75,1].map(v=>Math.max(1,Math.round(n*v)))])]){
    text(tick,x(tick-1),B+15);
  }
  if(hull){line(L,y(0),R,y(0),'#7a8fa0',[],1.1);text('0',L-7,y(0),'right',night?'#e8f4fc':'#32475a')}
  if(target!=null)line(L,y(target),R,y(target),'#ce7f43',[5,4],1.5);
  g.beginPath();
  values.forEach((v,i)=>i?g.lineTo(x(i),y(v)):g.moveTo(x(i),y(v)));
  g.strokeStyle=night?'#64ebce':'#008575';g.lineWidth=2.6;g.lineJoin='round';g.stroke();
  if(target!=null){
    const label=hull?'DFT':String(target), ty=Math.max(9,y(target)-10);
    const tx=L+(R-L)*.52;
    g.fillStyle='white';g.fillRect(tx-18,ty-7,36,14);text(label,tx,ty,'center','#ae5b22')
  }
  const a=x(idx),b=y(values[idx]);line(a,T,a,B,'#1a947d',[3,3]);
  dot(a,b,7,'white');dot(a,b,5,night?'#64ebce':'#008575');
}

// Matbench: keep fold scores separate. Display every out-of-fold prediction.
let visiblePoints=[], nearest=[], showCount=40;
let mbFilter='';
function mbGroups(points,cls){
  // Tag only the display copies. The event log and fold scores are immutable.
  const groups=cls?['00','01','10','11','same','different']:['lower','equal','higher'];
  const counts=Object.fromEntries(groups.map(name=>[name,0]));
  const bins=Array(13).fill(0);
  const limit=cls?0:points.reduce((m,p)=>Math.max(m,Math.abs(p.pred-p.y)),0);
  for(const p of points){
    if(cls){
      const label=Number(p.y),guess=Number(p.pred>0.5);
      p.group=label===guess?'same':'different';
      p.bucket=String(label)+guess;
      counts[p.bucket]++;
    }else{
      const d=p.pred-p.y;
      p.group=d<0?'lower':d>0?'higher':'equal';
      const i=d===0?6:6+Math.sign(d)*Math.max(1,Math.ceil(Math.abs(d)/limit*6));
      p.bucket='b'+i;
      bins[i]++;
    }
    counts[p.group]++;
  }
  return {counts,bins,limit};
}
function updateMBFilter(){
  let label='';
  for(const b of $('mbBreakdown').querySelectorAll('[data-mb]')){
    const selected=b.dataset.mb===mbFilter;
    b.setAttribute('aria-pressed',String(selected));
    if(selected)label=b.title;
  }
  $('mbChoice').textContent=label||tr('모든 시료','All samples');
  $('mbReset').hidden=!mbFilter;
}
function drawMBGroups(j,cls){
  const {counts,bins,limit}=mbGroups(visiblePoints,cls);
  const total=visiblePoints.length,ref=esc(mbReference(j)),unit=esc(mbUnit(j));
  const action=(key,label)=>`data-mb="${key}" title="${esc(label)}" aria-label="${esc(label)}"`;
  const countLabel=n=>number(n)+tr('개','');
  const summary=(key,label,tone)=>`<button class="${tone}" ${action(key,label+' '+countLabel(counts[key]))}>
    <span>${label}</span><b>${countLabel(counts[key])}</b><small>${total?fixed(100*counts[key]/total,1)+'%':'—'}</small></button>`;
  let chart,legend;
  if(cls){
    const names=[mbClass(j,0),mbClass(j,1)];
    chart=`<div class="mbMatrix"><span>${ref} ↓<br>${tr('모델 예측','Prediction')} →</span>${names.map(n=>'<b>'+esc(n)+'</b>').join('')}`+
      names.map((truth,y)=>`<b>${esc(truth)}</b>`+names.map((guess,x)=>{
        const k=String(y)+x;
        const label=mbReference(j)+' '+truth+tr(', 모델 예측 ',', prediction ')+guess+' '+countLabel(counts[k]);
        return `<button ${action(k,label)} class="${y===x?'mbCool':'mbWarm'}">${countLabel(counts[k])}</button>`;
      }).join('')).join('')+'</div>';
    legend=summary('same',tr('분류 일치','Correct class'),'mbCool')+summary('different',tr('분류 불일치','Wrong class'),'mbWarm');
  }else{
    const max=Math.max(1,...bins);
    const tick=v=>String(+v.toPrecision(4));
    const bars=bins.map((n,i)=>{
      // Negative bins close on the left, positive bins on the right. Zero stands alone.
      const from=tick(limit*(i<6?i-6:i-7)/6),to=tick(limit*(i<6?i-5:i-6)/6);
      const range=i<6?'['+from+', '+to+')':i>6?'('+from+', '+to+']':'0';
      const label=range+' '+mbUnit(j)+', '+countLabel(n);
      return `<button ${action('b'+i,label)} class="${i<6?'mbCool':i===6?'mbZero':'mbWarm'}" ${n?'':'disabled'}>
        <span>${n?number(n):''}</span><i style="height:${100*n/max}%"></i></button>`;
    }).join('');
    chart=`<div><div class="mbAxis">${tr('시료 수 (개)','Sample count')}<span>${tr('예측값','Prediction')} − ${ref} (${unit})</span></div>
      <div class="mbHist">${bars}</div><div class="mbAxis"><span>${limit?tick(-limit):''}</span><b>0</b><span>${limit?tick(limit):''}</span></div></div>`;
    legend=summary('lower',tr('과소 예측','Underprediction'),'mbCool')+summary('equal',tr('기준값과 일치','Exact match'),'mbZero')+summary('higher',tr('과대 예측','Overprediction'),'mbWarm');
  }
  $('mbGraph').innerHTML=chart+'<div class="mbCount">'+legend+'</div>';
  $('mbScope').textContent=(selectedFold?tr('폴드 ','Fold ')+selectedFold:tr('전체 폴드','All folds'))+' ('+countLabel(total)+')';
  updateMBFilter();
}
function mbLegend(j){
  if(j.task.metric!=='ROC AUC')return tr('점을 누르면 아래 표에서 해당 시료를 볼 수 있어요.','Select a point to see that sample in the table below.');
  if(isEnglish())return `${mbReference(j)}. Teal indicates ${mbClass(j,1)} (1), orange indicates ${mbClass(j,0)} (0).`;
  return `${mbReference(j)} 기준으로 청록색은 ${mbClass(j,1)}(1), 주황색은 ${mbClass(j,0)}(0)이에요.`;
}
function initMB(){
  const cls=active.task.metric==='ROC AUC',ref=mbReference(active),prob=mbProbability(active);
  const unit=mbUnit(active),suffix=unit?' ('+unit+')':'';
  const title=cls?tr(prob+' 분포','Distribution of '+prob.toLowerCase()):ref+tr('과 예측값',' vs. prediction');
  const decision=cls?mbClass(active,1):'';
  const hint=cls?tr(
    `ROC AUC는 예측 확률로 계산해요. ${prob}이 0.5를 초과하면 ‘${decision}’으로 분류해요.`,
    `ROC AUC uses unrounded probabilities. The model assigns “${decision}” when its probability exceeds 0.5.`):'';

  $('content').innerHTML=`<div class="grid">
    <div class="card pad">
     <div class="line"><h2>${esc(title)}</h2><select id="selectFold" aria-label="${tr('표시할 폴드','Fold to display')}"></select></div>
     <div class="chart tall"><canvas id="scatter" aria-label="${esc(title)}" aria-describedby="hover"></canvas></div>
     <div id="hover" class="muted"></div>
    </div>
    <div class="card pad">
     <div class="line"><h2>${tr('폴드별 성능','Performance by fold')}</h2><span class="pill" id="foldState"></span></div>
     <div id="measure" class="stat"></div>
     <div class="folds" id="bars"></div>
     <div class="caption" id="mbNote"></div>
     ${cls?'<p class="muted">'+esc(hint)+'</p>':''}
    </div>
   </div>
   <section class="card pad" id="mbBreakdown">
    <div class="line"><h2>${cls?tr('기준 분류와 모델 예측','Reference and predicted classes'):tr('예측 오차 분포','Prediction errors')}</h2><small id="mbScope"></small></div>
    <div id="mbGraph"></div>
    <div class="line"><small>${tr(`${cls?'칸이나':'막대나'} 항목을 누르면 아래 표에 해당 시료만 보여요.`,`Select a ${cls?'cell':'bar'} or category to filter the table.`)}</small>
    <div><strong id="mbChoice" aria-live="polite"></strong><button class="jump" id="mbReset">${tr('선택 해제','Clear selection')}</button></div></div>
   </section>
   <div class="card">
    <div class="section line"><h2>${cls?tr('확률 오차가 큰 순','Largest probability errors'):tr('오차가 큰 순','Largest errors')} <small id="size"></small></h2>
    <input type="search" placeholder="${tr('화학식 또는 ID 검색','Search by formula or ID')}" class="search" id="query" aria-label="${tr('화학식 또는 ID 검색','Search by formula or ID')}"></div>
    <div class="tablebox"><table><thead><tr><th>${tr('시료 ID','Sample ID')}</th><th>${tr('폴드','Fold')}</th>
      <th>${esc(ref+suffix)}</th><th>${esc(cls?prob:tr('예측값','Prediction')+suffix)}</th>
      ${cls?tr('<th>예측 분류</th>','<th>Predicted class</th>'):''}<th>${cls?tr('|분류값 − 확률|','|Label − probability|'):tr('절대 오차','Absolute error')+esc(suffix)} ↓</th></tr></thead>
    <tbody id="errors"></tbody></table><div style="text-align:center;padding:10px"><button class="btn" id="more">${tr('더 보기','Show more')}</button></div></div>
   </div>`;
  $('selectFold').onchange=e=>pickFold(+e.target.value);
  $('mbBreakdown').onclick=e=>{
    const button=e.target.closest('[data-mb],#mbReset');
    if(!button)return;
    const key=button.dataset.mb||'';
    mbFilter=mbFilter===key?'':key;
    showCount=40;
    updateMBFilter();fillRows();
  };
  $('query').value=query;
  $('query').oninput=e=>{query=e.target.value;showCount=40;fillRows()};
  $('more').onclick=()=>{showCount+=100;fillRows()};
  function inspect(e){
    const box=$('scatter').getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;
    let min=196,best;
    for(const [a,b,p] of nearest){
      const d=(x-a)**2+(y-b)**2;
      if(d<min){min=d;best=p}
    }
    if(best){
      $('hover').innerHTML=`<span>${esc(best.name)} (${esc(best.id)})</span>
        <span>${esc(ref)} <strong>${fixed(best.y)}</strong></span>
        <span>${tr('모델 예측','Prediction')} <strong>${fixed(best.pred)}</strong></span> ${esc(unit)}`;
      if(e.type==='click'){
        mbFilter='';showCount=40;updateMBFilter();
        $('query').value=query=best.id;
        fillRows();
      }
    }else $('hover').textContent=mbLegend(active);
  }
  $('scatter').onpointermove=inspect;$('scatter').onclick=inspect;
  $('scatter').onpointerleave=()=>{$('hover').textContent=mbLegend(active)};
  setupPlot('scatter',()=>{if(stageJob===active&&!isDiscovery(active))drawScatter()});
}
function pickFold(i){mbFilter='';selectedFold=i;query='';showCount=40;$('query').value='';drawMB()}
function drawMB(){
  const j=active,t=j.task, cls=t.metric==='ROC AUC', fs=j.folds, s=j.summary, unit=mbUnit(j);
  progress(fs.length,t.total,number(t.n)+tr('개 시료',' samples'),`${fs.length} / ${t.total} ${tr('폴드','folds')}`);
  $('selectFold').innerHTML=`<option value="0">${tr('전체 폴드','All folds')}</option>`+fs.map(f=>`<option value="${+f.fold}">${tr('폴드','Fold')} ${+f.fold}</option>`).join('');
  $('selectFold').value=selectedFold;
  const avg=mean(fs.map(f=>f.score));
  const modelScore=s?.score??avg;
  const train=j.trains.at(-1);
  $('foldState').textContent=s?tr('평가 완료','Complete'):j.error?tr('실행 중단','Interrupted'):train?.fold>fs.length?tr('폴드 '+train.fold+' 학습 중','Training fold '+train.fold):tr('평가 중','Evaluating');
  $('measure').innerHTML=`<span>${esc(t.metric)} ${cls?'↑':'↓'}</span><b>${fixed(modelScore,4)}</b><span>${esc(unit)}</span><small>${s?tr('표준편차 ± ','SD ± ')+fixed(s.std,4):tr('완료한 폴드 평균','Mean of completed folds')}</small>`;
  const max=cls?1:Math.max(.000001,...fs.map(f=>f.score))*1.05;
  $('bars').innerHTML=Array.from({length:t.total},(_,i)=>{
    const f=fs[i];
    return `<button data-i="${i+1}" class="${selectedFold===i+1?'active':''}" ${f?'':'disabled'}><span>${tr('폴드','Fold')} ${i+1}</span>
      <div class="track"><div class="fill" style="width:${100*(f?.score||0)/max}%"></div></div><b>${fixed(f?.score,4)}</b></button>`;
  }).join('');
  for(const b of $('bars').children)b.onclick=()=>pickFold(+b.dataset.i===selectedFold?0:+b.dataset.i);
  const focus=fs[selectedFold-1];
  const training=j.trains.find(x=>x.fold===selectedFold);
  const top=[...fs].sort((a,b)=>cls?b.score-a.score:a.score-b.score)[0];
  if(isEnglish())$('mbNote').innerHTML=focus?
    `<b>Fold ${+focus.fold}&emsp;${esc(t.metric)} ${fixed(focus.score,4)} ${esc(unit)}</b><br>${training?number(training.ntrain)+' training, ':''}${number(focus.points.length)} test samples${cls?', balanced accuracy '+fixed(focus.balanced_accuracy,4):''}`:
    `<b>Fold ${+top.fold}</b> had the ${cls?'highest':'lowest'} ${esc(t.metric)} (${fixed(top.score,4)}${unit?'&nbsp;'+esc(unit):''}).<br>${cls&&s?'Mean balanced accuracy '+fixed(s.balanced_accuracy,4)+'. ':''}Select a bar to see predictions for that fold.`;
  else $('mbNote').innerHTML=focus?
    `<b>폴드 ${+focus.fold}&emsp;${esc(t.metric)} ${fixed(focus.score,4)} ${esc(unit)}</b><br>${training?'학습 '+number(training.ntrain)+'개, ':''}테스트 ${number(focus.points.length)}개${cls?', 균형 정확도 '+fixed(focus.balanced_accuracy,4):''}`:
    `<b>폴드 ${+top.fold}</b>에서 ${esc(t.metric)}가 가장 ${cls?'높았어요':'낮았어요'}(${fixed(top.score,4)}${unit?'&nbsp;'+esc(unit):''}).<br>${cls&&s?'평균 균형 정확도 '+fixed(s.balanced_accuracy,4)+'. ':''}막대를 누르면 해당 폴드의 예측을 볼 수 있어요.`;
  visiblePoints=(focus?[focus]:fs).flatMap(f=>f.points.map(p=>({...p,fold:f.fold,err:Math.abs(p.y-p.pred)}))).sort((a,b)=>b.err-a.err);
  $('hover').textContent=mbLegend(active);
  drawMBGroups(j,cls);drawScatter();fillRows();
}
function mbDisplayProbability(p){
  // Rounding near the cutoff must not make a positive prediction appear to be a tie.
  return p!==0.5&&fixed(p,3)==='0.500'?(p>0.5?'> 0.500':'< 0.500'):fixed(p,3);
}
function fillRows(){
  const cls=active.task.metric==='ROC AUC';
  const q=query.trim().toLowerCase();
  const rows=mbFilter||q?visiblePoints.filter(p=>
    (!mbFilter||p.bucket===mbFilter||p.group===mbFilter)&&(!q||(p.id+' '+p.name).toLowerCase().includes(q))):visiblePoints;
  $('size').textContent=number(rows.length)+tr('개',rows.length===1?' sample':' samples');
  $('errors').innerHTML=rows.slice(0,showCount).map(p=>`<tr><td><b>${esc(p.name)}</b><small>${esc(p.id)}</small></td>
    <td>${+p.fold}</td><td>${cls?esc(mbClass(active,p.y))+' ('+Number(p.y)+')':fixed(p.y,3)}</td><td>${cls?esc(mbDisplayProbability(p.pred)):fixed(p.pred,3)}</td>
    ${cls?'<td>'+esc(mbClass(active,p.pred>0.5))+'</td>':''}<td><b>${fixed(p.err,3)}</b></td></tr>`).join('')
    ||`<tr><td colspan="${cls?6:5}">${tr('해당하는 시료가 없어요. 검색어나 필터를 바꿔 보세요.','No matches. Try a different search or filter.')}</td></tr>`;
  $('more').hidden=rows.length<=showCount;
}
function drawScatter(){
  const {W,H,line,text,dot,g,night}=drawing($('scatter'));
  const L=55,R=W-17,T=25,B=H-40;
  const pts=visiblePoints, cls=active.task.metric==='ROC AUC';
  nearest=[];
  if(cls){
    const bins=Array.from({length:20},()=>[0,0]);
    for(const p of pts)bins[Math.min(19,Math.floor(p.pred*20))][Number(p.y)]++;
    const max=Math.max(1,...bins.flat()),w=(R-L)/20;
    text(tr('개수','Count'),L,T-14);text(mbProbability(active),(R+L)/2,B+34);
    for(let i=0;i<=4;i++){
      const h=B-(B-T)*i/4;
      line(L,h,R,h);text(Math.round(max*i/4),L-8,h,'right');
      text(i/4,L+(R-L)*i/4,B+15);
    }
    bins.forEach((bin,i)=>bin.forEach((n,c)=>{
      const h=(B-T)*n/max;g.fillStyle=c?'#089b84':'#eb8f51';
      g.fillRect(L+i*w+c*w*.47,B-h,w*.45,h);
    }));
    return;
  }
  let lo=Infinity,hi=-Infinity;
  for(const p of pts){lo=Math.min(lo,p.y,p.pred);hi=Math.max(hi,p.y,p.pred)}
  if(hi===lo){lo--;hi++}
  const X=v=>L+(R-L)*(v-lo)/(hi-lo),Y=v=>B-(B-T)*(v-lo)/(hi-lo);
  const places=hi-lo>50?0:hi-lo>.1?2:4;
  const unit=mbUnit(active);
  text(tr('예측값','Prediction'),L,T-14);text(mbReference(active)+(unit?' ('+unit+')':''),(R+L)/2,B+34);
  for(let i=0;i<=4;i++){
    const v=lo+(hi-lo)*i/4;
    line(L,Y(v),R,Y(v));line(X(v),T,X(v),B);
    text(fixed(v,places),L-7,Y(v),'right');text(fixed(v,places),X(v),B+14);
  }
  line(L,B,R,T,'#8b9eae',[5,4],1.5);
  const radius=pts.length>8000?1.4:pts.length>1200?2.2:3;
  for(let i=pts.length-1;i>=0;i--){
    const p=pts[i],x=X(p.y),y=Y(p.pred);
    dot(x,y,i<5?3.5:radius,i<5?'#d87632':night?'rgba(100,235,206,.66)':'rgba(0,133,118,.43)');nearest.push([x,y,p]);
  }
  text(tr('절대 오차 상위 5개','Top 5 errors'),R,T-14,'right',night?'#ffb580':'#b35d25');
}
$('save').onclick=()=>{
  if(!active)return;
  const uri=URL.createObjectURL(new Blob(active.raw.map(e=>JSON.stringify(e).replace(/("pred":)([01])(?=[,}])/g,'$1$2.0')+'\n'),{type:'application/x-ndjson'}));
  const a=document.createElement('a');a.href=uri;a.download=(isDiscovery(active)?'discovery':taskID(active))+'.jsonl';a.click();
  setTimeout(()=>URL.revokeObjectURL(uri),1500);
};
let historyEnd=null;
const historyPageSize=100;
function historyList(){
  if(!active)return;
  const fmt=e=>{
    switch(e.type){
      case 'queued': return e.task+tr(' 대기 중',' queued');
      case 'start': return e.model+tr(' 실행 시작',' started')+(e.checkpoint?' ('+e.checkpoint+')':'');
      case 'features': return e.method+tr(' 특징 추출 ',' feature extraction ')+number(e.done)+' / '+number(e.n)+tr('개','');
      case 'phase': return (e.fold?tr('폴드 ','Fold ')+e.fold+' ':'')+(phaseLabels[e.stage]||e.stage);
      case 'batch_error': return tr('특징 추출에 실패한 시료 ','Feature extraction failed for ')+e.ids.join(', ');
      case 'task': return e.task+' ('+e.model+')';
      case 'crystal': return e.name+' ('+e.id+tr(') 최적화 시작',') relaxation started');
      case 'frame': return e.id+tr(' ',' evaluation ')+e.step+tr('회차  ','  ')+fixed(e.energy,5)+tr(' eV/atom, 최대 힘 ',' eV/atom, max force ')+fixed(e.fmax,4)+' eV/Å';
      case 'result': return e.id+(e.failure?tr(' 계산 실패 (',' calculation failed (')+serverMessage(e.failure)+')':tr(' 최적화 종료 (구조 점수 ',' relaxation complete (structure score ')+fixed(e.auc,4)+')');
      case 'train': return tr('폴드 '+e.fold+' 학습 '+number(e.ntrain)+'개, 테스트 '+number(e.ntest)+'개',
        `Fold ${e.fold} (${number(e.ntrain)} training samples, ${number(e.ntest)} test samples)`);
      case 'fold': return tr('폴드 ','Fold ')+e.fold+tr(' 평가 결과  ',' score  ')+active.task.metric+' '+fixed(e.score,5);
      case 'summary': return tr('전체 평가 완료','Evaluation complete');
      case 'error': return serverMessage(e.message);
      default: return e.type;
    }
  };
  const stream=active.raw;
  const end=Math.min(historyEnd??stream.length,stream.length);
  const first=Math.max(0,end-historyPageSize);
  $('log').innerHTML=(end<stream.length?'<button class="jump" data-history="newer">'+tr('다음 기록','Newer entries')+'</button>':'')+
  stream.slice(first,end).map((e,pos)=>{
    const i=first+pos;
    const time=e.t==null&&e.elapsed_s==null?'—':fixed(e.t??e.elapsed_s,2)+'s';
    const jump=e.type==='frame'||e.type==='fold';
    const action=jump?'<button class="jump" data-evt="'+i+'">'+tr('이동','Go to')+'</button>':'';
    return '<div><span class="mono">'+time+'</span><span>'+esc(fmt(e))+'</span>'+action+'</div>';
  }).reverse().join('')+(first?'<button class="jump" data-history="older">'+tr('이전 기록','Older entries')+'</button>':'');
}
$('history').ontoggle=()=>{historyEnd=null;if($('history').open)historyList()};
$('log').onclick=e=>{
  const shift=e.target.closest('button[data-history]');
  if(shift){
    const end=historyEnd??active.raw.length;
    const target=end+(shift.dataset.history==='older'?-historyPageSize:historyPageSize);
    historyEnd=target>=active.raw.length?null:target;
    historyList();
    $('log').scrollTop=0;
    return;
  }
  const link=e.target.closest('button[data-evt]');
  if(!link)return;
  const ev=active.raw[+link.dataset.evt];
  if(ev.type==='frame'){
    current=active.crystals.findIndex(c=>c.id===ev.id);
    if(current<0){current=0;return}
    crystalPage=Math.floor(current/crystalPageSize);
    seek(ev.step-1); drawCrystals();
  } else if(ev.type==='fold')pickFold(ev.fold);
  $('content').scrollIntoView({block:'start',behavior:'smooth'});
};
$('follow').onclick=()=>{stopPlay();follow=true;overlayMode=false;render()};
