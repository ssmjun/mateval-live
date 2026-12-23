// Application shell: only audited, completed tasks contribute to final results.
'use strict';
const audits=Object.assign(Object.create(null),JSON.parse($('checks').textContent)||{});
const extra=JSON.parse($('reference').textContent)||{};
let labels,mLabels,backTo,groupNames,statusNames;
onLanguageChange(()=>{
  labels={
    ...Object.fromEntries(Object.entries(mbTargets).map(([key,t])=>[key,t.label])),
    WBM:tr('WBM 구조 최적화','WBM structure relaxation')
  };
  mLabels={r2:'R² ↑',mae:'MAE ↓',rocauc:'ROC AUC ↑',balanced_accuracy:tr('균형 정확도 ↑','Balanced accuracy ↑'),
    f1:'F1 ↑',accuracy:tr('정확도 ↑','Accuracy ↑'),mape:'MAPE ↓',max_error:tr('최대 오차 ↓','Max error ↓'),
    rmsd_auc:'RMSD AUC ↑',convergence:tr('힘 수렴률 ↑','Force convergence ↑'),precision:tr('정밀도 ↑','Precision ↑'),
    recall:tr('재현율 ↑','Recall ↑'),daf:'DAF ↑'};
  backTo={studio:tr('실험 실행으로','Run experiment'),overview:tr('평가 결과로','Results'),explorer:tr('물질별 분석으로','Materials'),
    detail:tr('상세 보기로','Details'),report:tr('리포트로','Report'),time:tr('실행 시간으로','Runtime'),history:tr('이전 실행 목록으로','Previous runs')};
  groupNames={regression:tr('회귀','Regression'),classification:tr('분류','Classification'),discovery:'Discovery'};
  statusNames={complete:tr('완료','Complete'),interrupted:tr('중단','Interrupted'),invalid:tr('검증 실패','Invalid'),skipped:tr('미지원','Unsupported'),
    partial:tr('미완료','Incomplete'),failed:tr('오류','Failed'),running:tr('진행 중','Running'),queued:tr('대기','Queued')};
});
let detailFrom='overview', flowInitialized=false;
const trail=[];
let view='overview',filter='all',mdIndex=0,ps=1,liveTime=0,lastTick=performance.now(),loading=true;
const items=()=>[...jobs.values()];
const taskID=j=>j.task.task||j.meta.task||j.queued?.task||'';
const slug=j=>taskID(j).replace(/^matbench_/,'');
const taskName=j=>labels[slug(j)]||taskID(j);
const kind=j=>isDiscovery(j)?'discovery':(mbTarget(j)?.classes?'classification':'regression');
const presetNames={'examples.mace_mpa':'MACE-MPA-0 Medium','examples.mace_mp':'MACE-MP-0b3 Medium',
  'examples.mattersim_1m':'MatterSim v1.0.0 1M','examples.mattersim_5m':'MatterSim v1.0.0 5M'};
const modelName=j=>presetNames[j.meta.model||j.queued?.model]||(!['baseline','chgnet','both',undefined].includes(j.meta.model)?j.meta.model:j.task.model||j.meta.model||j.queued?.model||'');
function reportOf(j){
  const report=audits[j.key];
  if((report?.reason||j.error)==='Interrupted'){
    return {metrics:{},...report,status:'interrupted',reason:tr('실행이 중단되었습니다.','Run interrupted.')};
  }
  return report||{metrics:{},status:j.error?'failed':j.skip?'skipped':fetching?(j.meta.type||j.task.task?'running':'queued'):'partial'};
}
const ready=j=>reportOf(j).status==='complete';
const mbs=()=>items().filter(j=>!isDiscovery(j));
const wbms=()=>items().filter(isDiscovery);
const unique=xs=>[...new Set(xs)];
const ix=j=>items().indexOf(j);
const when=e=>e?.t??e?.elapsed_s;
const now=()=>liveTime+(performance.now()-lastTick)/1000;
const duration=j=>reportOf(j).elapsed_s??(j.meta.t==null?null:reportOf(j).status==='running'?Math.max(0,now()-j.meta.t):when(j.raw.at(-1))==null?null:when(j.raw.at(-1))-j.meta.t);
const formatTime=(n,concise=false)=>{
  if(!Number.isFinite(n)||n<0)return '—';
  const sec=tr('초',' s'),min=tr('분',' min');
  if(n<60)return fixed(n,n<1?3:1)+sec;
  n=Math.round(n);
  if(n>=3600)return Math.floor(n/3600)+tr('시간 ',' h ')+Math.floor(n%3600/60)+min+(concise?'':' '+n%60+sec);
  return Math.floor(n/60)+min+' '+n%60+sec;
};
function metricVal(key,n){
  return !Number.isFinite(n)?'—':key==='mape'||key==='convergence'?fixed(n*100,2)+'%':fixed(n,Math.abs(n)>=100?2:4);
}
const fmt=(r,k,v=false)=>v&&r.std?.[k]!=null?metricVal(k,r.metrics[k])+' ± '+metricVal(k,r.std[k]):metricVal(k,r.metrics[k]);
const metricKeys=k=>k==='classification'?['rocauc','balanced_accuracy','accuracy','f1']:['mae','mape','max_error'];
const badge=j=>{const s=reportOf(j).status;return pill(statusNames[s]||statusNames.queued,s==='complete'?'':s==='running'?'blue':s==='queued'?'neutral':'warn')};
const csvEscape=x=>{
  const s=String(x??'');
  return '"'+(typeof x==='string'&&/^\s*[=+\-@]/.test(s)?"'":'')+s.replace(/"/g,'""')+'"';
};
function download(filename,body,type='application/json'){
  const a=document.createElement('a');const url=URL.createObjectURL(new Blob([body],{type}));
  a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
function saveCSV(filename,rows){
  download(filename,'\ufeff'+rows.map(row=>row.map(csvEscape).join(',')).join('\r\n'),'text/csv;charset=utf-8');
}
function timeline(j){
  const rows=isDiscovery(j)?j.crystals:j.folds;
  return rows.map((one,i)=>{
    const a=isDiscovery(j)?one:j.trains[i],b=isDiscovery(j)?one.result:one;
    const dt=when(b)-when(a);
    return {name:isDiscovery(j)?one.name:tr('폴드 ','Fold ')+one.fold,id:one.id||one.fold,secs:Number.isFinite(dt)&&dt>=0?dt:null};
  }).filter(x=>Number.isFinite(x.secs));
}
function eta(j){
  const done=isDiscovery(j)?wbmTally(j).done:j.folds.length;
  const spans=isDiscovery(j)?null:timeline(j);
  if(!done)return null;
  const total=j.task.total, avg=spans?mean(spans.map(x=>x.secs)):(when(j.crystals[done-1].result)-when(j.crystals[0]))/done;
  const inProgress=isDiscovery(j)?j.crystals[done]:j.trains[done];
  const currentSpent=inProgress?Math.max(0,now()-when(inProgress)):0;
  const estimate=(total-done)*avg-currentSpent;
  return Number.isFinite(estimate)&&estimate>0?estimate:null;
}
// Only count reported units. Optimizer step limits are upper bounds, not a clock.
function progressMeter(done,total,unit){
  if(!Number.isFinite(done)||!Number.isFinite(total)||total<=0||done>total)return `<progress aria-label="${tr('처리 중','Processing')}"></progress>`;
  const n=Math.max(0,Math.min(total,done));
  const rate=n===total?'100':n&&n*100/total<.1?'<0.1':String(Math.floor(n*1000/total)/10);
  const counts=unit==='MiB'?fixed(n/1048576,1)+' / '+fixed(total/1048576,1)+' MiB':
    unit?number(n)+' / '+number(total)+unit:tr('실행 기록 불러오는 중','Loading run history');
  return '<div class="line"><b>'+counts+'</b><b>'+esc(rate)+'%</b></div>'+
    '<progress aria-label="'+(unit||tr('불러오기','Loading'))+tr(' 진행률',' progress')+'" max="'+total+'" value="'+n+'"></progress>';
}
function liveStage(){
  if(!fetching)return null;
  if(extra.extended){
    const extendedStage=discStage();
    if(extendedStage)return extendedStage;
  }
  const o=extra.measuring;
  if(o){
    if(o.warmup_total)return {
      title:tr('MD 예열 (','MD warm-up (')+number(o.atoms)+tr('원자 셀)','-atom cell)'),short:tr('예열','Warm-up'),caption:tr('속도 측정에서 제외','Excluded from timing'),
      done:o.warmup_done,total:o.warmup_total,unit:tr('스텝',' steps'),time:now(),clock:tr('실험 경과','Run time')};
    const measured=o.step>0&&Number.isFinite(o.mean)&&o.mean>0;
    return {title:tr('MD 속도 측정 (','MD timing (')+number(o.atoms)+tr('원자 셀)','-atom cell)'),short:'MD',
      caption:measured?fixed(o.mean,4)+tr('초/step, 물리 시간 ',' s/step, simulated time ')+physical(o.step*o.dt_fs):tr('모델 준비 및 예열 중','Preparing and warming up the model'),
      done:o.step,total:measured?o.steps:null,unit:tr('스텝',' steps'),
      remaining:measured?(o.steps-o.step)*o.mean:null,scope:tr('이 셀','This cell'),time:measured?o.step*o.mean:now(),clock:measured?tr('실측','Measured'):tr('실험 경과','Run time')};
  }
  const list=items(),run=list.find(j=>reportOf(j).status==='running');
  if(!run){
    const waiting=list.find(j=>reportOf(j).status==='queued');
    const title=!list.length?tr('실험 준비 중','Preparing run'):waiting?
      (isEnglish()?'Preparing '+taskName(waiting):taskName(waiting)+' 준비 중'):tr('결과 정리 중','Finalizing results');
    return {title,short:title,time:now()};
  }
  const d=isDiscovery(run), e=run.raw.at(-1);
  if(e?.stage==='dataset'&&Number.isFinite(e.received)){
    const total=e.file_size>=e.received&&!e.verifying?e.file_size:null;
    const caption=e.verifying?tr('받은 파일 확인 중','Verifying download'):tr('데이터 다운로드 중','Downloading data');
    return {run,title:taskName(run),short:caption,caption:caption+(total?'':' ('+fixed(e.received/1048576,1)+' MiB)'),
      done:e.received,total,unit:'MiB',time:duration(run)??now()};
  }
  const features=e?.type==='features';
  const done=features?e.done:d?wbmTally(run).done:run.folds.length;
  const total=features?e.n:run.task.total;
  const unit=features||d?tr('개',' samples'):tr('폴드',' folds');
  const caption=features?(isEnglish()?'Extracting '+e.method+' features':e.method+' 특징 추출 중'):
    total&&done===total?tr('결과 검산 중','Verifying scores'):phaseCaption(run);
  return {run,title:taskName(run),short:features?tr('특징 추출','Features'):d?'WBM':'Matbench',
    caption:esc(caption),done,total,unit,remaining:features?null:eta(run),
    scope:tr('이 과제','This task'),time:duration(run)??now()};
}
function liveBlock(){
  const s=liveStage();
  if(!s)return '';
  const title=s.run?'<button class="jump" data-job="'+ix(s.run)+'">'+esc(s.title)+' ↗</button>':'<b>'+esc(s.title)+'</b>';
  const left=Number.isFinite(s.remaining)&&s.remaining>=1?s.scope+tr(' 약 ',', about ')+formatTime(s.remaining)+tr(' 남음',' left'):'';
  return `<section class="running liveProgress" aria-label="${tr('진행 상황','Progress')}">
    <div>${title}<small>${s.caption||''}</small></div>
    <div>${progressMeter(s.done,s.total,s.unit)}</div>
    <div><span data-elapsed>${s.clock||tr('경과','Elapsed')} ${formatTime(s.time)}</span><small>${left}</small></div>
  </section>`;
}
function stateLabel(){
  if(loading)return tr('불러오는 중','Loading');
  if(studio&&view==='studio'&&stoppableRun())return tr('평가 진행 중','Evaluation running');
  if(studio&&!runID)return tr('실행 대기','Ready');
  if(studio&&runStatus==='interrupted')return tr('실행 중단','Interrupted');
  const s=liveStage();
  if(!s)return Object.values(extra.extended?.tasks||{}).some(t=>t.status!=='complete')?tr('일부 완료','Partially complete'):tr('저장된 결과','Saved results');
  if(s.unit==='MiB')return s.short;
  return s.total?s.short+' '+number(s.done)+' / '+number(s.total):s.short;
}
function updateStatus(){
  if(studio)updateStopControl();
  $('state').textContent=stateLabel();
  for(const b of $('views').children)if(b.id!=='studioTab'){
    b.disabled=studio&&!runID||loading;
    b.title=b.disabled?(loading?tr('결과를 불러오고 있어요.','Loading results.'):tr('실험을 시작하거나 이전 실행을 여세요.','Start an experiment or open a previous run.')):'';
  }
  $('state').className=fetching?'live':'';
  const detail=view==='detail'&&!!active;
  $('save').hidden=!detail;$('dlRows').hidden=!detail||!ready(active);
  $('points').disabled=!detail||!ready(active);
  $('dlRef').hidden=!extra.card;
  if(!loading&&(!studio||config))$('message').hidden=true;
  if(extra.md_error&&view==='time'){
    $('message').hidden=false;$('message').innerHTML=runIssues([],extra);
  }
  $('exportToggle').disabled=loading||!items().length;
  $('exportToggle').hidden=view==='studio';
  $('viewBack').hidden=!trail.length||view==='detail';
  const prev=trail.at(-1);
  if(prev){
    const label=backTo[prev.history?'history':prev.view];
    $(view==='detail'?'back':'viewBack').textContent=isEnglish()?'Back to '+label:label+' 돌아가기';
  }
}
function returnPoint(){
  const el=document.activeElement;
  const point={view,y:window.scrollY,el};
  if(el?.closest('#downloadMenu'))point.el=$('exportToggle');
  // Lists are re-rendered as results arrive. Find the same row again after a refresh.
  const key=el?.closest('[data-run],[data-samples],[data-mx-row],[data-job]');
  if(key){
    const scope=key.closest('[id]');
    const attrs=['data-run','data-samples','data-outcome','data-mx-row','data-job'];
    point.selector=(scope?'#'+CSS.escape(scope.id)+' ':'')+key.tagName+
      attrs.filter(a=>key.hasAttribute(a)).map(a=>'['+a+'="'+CSS.escape(key.getAttribute(a))+'"]').join('');
    if(key.hasAttribute('data-run'))point.history=true;
  }
  if(view==='explorer')point.left=$('mxScroll')?.scrollLeft;
  return point;
}
function showView(name,restore=null){
  if(view!==name){
    stopPlay();
    if(!restore){
      // A tab revisited from a child page should not create a back-and-forth loop.
      const earlier=trail.findIndex(p=>p.view===name);
      if(name==='studio')trail.length=0;
      else if(name==='detail'&&earlier>=0){
        // A new material replaces the old detail, but keep its source list.
        trail.splice(earlier,1);
        trail.push(returnPoint());
      }else if(earlier>=0)trail.length=earlier;
      else trail.push(returnPoint());
    }
  }
  if(name==='detail'){
    detailFrom=trail.at(-1)?.view||'overview';
    if(!active)active=items()[0];
  }
  view=name;render();
  if(restore){
    if(restore.left!=null&&$('mxScroll'))$('mxScroll').scrollLeft=restore.left;
    const target=restore.el?.isConnected?restore.el:restore.selector?document.querySelector(restore.selector):null;
    target?.focus({preventScroll:true});
  }
  window.scrollTo(0,restore?.y??0);
}
function goBack(){
  const point=trail.pop();
  if(!point)return;
  showView(point.view,point);
  if(view==='studio'&&studio)getConfig();
}
function render(){
  updateStatus();
  const showStudio=view==='studio'&&!!config;
  $('loading').hidden=!loading||showStudio;
  $('studio').hidden=!showStudio;
  $('home').hidden=view!=='overview'||loading;
  $('detail').hidden=view!=='detail'||loading;
  $('explorer').hidden=view!=='explorer'||loading;
  $('speed').hidden=view!=='time'||loading;
  $('paper').hidden=view!=='report'||loading;
  const section=view==='detail'&&detailFrom==='explorer'?'explorer':
    (['detail','time','report'].includes(view)?'overview':view);
  for(const b of $('views').children){
    b.classList.toggle('active',b.dataset.view===section);
    if(b.dataset.view===section)b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  }
  if(loading&&!showStudio)return;
  if(view!=='detail'){
    if(viewer){viewer.destroy();viewer=null}
    resize?.disconnect();resize=null;stageJob=null;
    $('clock').textContent=fetching?tr('실시간으로 갱신 중','Updating live'):tr('표시된 범위의 평가 기록','Results for the selected scope');
  }
  if(view==='studio'){
    updateStudio();
    $('clock').textContent=extra.demo?'':
      studio?tr('실행 결과는 서버에 자동으로 저장돼요.','Results are saved automatically on the server.'):tr('오프라인 리포트 설정','Offline report settings');
    return;
  }
  if(view==='overview')overview();
  else if(view==='explorer')renderExplorer();
  else if(view==='detail'){
    if(!active)return;
    $('taskFlow').innerHTML=taskFlow(active);renderDetail();
    const r=reportOf(active);
    if(r.status==='failed'){$('message').hidden=false;$('message').innerHTML=runIssues([active])}
    else if(r.reason){$('message').hidden=false;$('message').textContent=serverMessage(r.reason)}
  }else if(view==='time')timePage();
  else paper();
}
function cardSummary(){
  const finished=mbs().filter(ready),n=unique(finished.map(taskID)).length,totalTasks=unique(mbs().map(taskID)).length;

  const worst=[...finished].sort((a,b)=>reportOf(b).scaled_error-reportOf(a).scaled_error)[0];
  const sample=extra.md?.cases[0];
  const c=extra.check?.cases?.find(a=>a.atoms===sample?.atoms&&a.dt_fs===sample?.dt_fs&&a.steps>sample.steps)||sample;
  const info=[];
  if(mbs().length>1&&!wbms().length){
    info.push(`<div class="overviewCard"><div class="overline">${tr('Matbench 완료','Matbench completed')}</div><div class="big">${n}<small> / ${totalTasks}${tr(' 과제',' tasks')}</small></div>
       <div class="ticks">${Array.from({length:totalTasks},(_,i)=>'<i class="'+(i<n?'yes':'')+'"></i>').join('')}</div>
       <div class="footnote">${number(finished.reduce((s,j)=>s+reportOf(j).n,0))}${tr('개 예측, ',' predictions, ')}${finished.length*5}${tr('개 폴드',' folds')}</div></div>`);
    if(worst){
      const hi=reportOf(worst).scaled_error;
      info.push(`<button data-job="${ix(worst)}" class="overviewCard linkcard ${hi>1?'caution':''}"><div class="overline">${tr('가장 큰 상대 오차','Largest relative error')} <span>↗</span></div>
      <div class="big">${fixed(hi,3)}<small>${tr(' 배','×')}</small></div><div class="mainlabel">${esc(taskName(worst))}</div>
      <div class="footnote">${isEnglish()?(hi>1?fixed(100*(hi-1),1)+'% above baseline':fixed(hi*100,1)+'% of baseline'):
        hi>1?'기준 오차보다 '+fixed(100*(hi-1),1)+'% 큼':'기준 오차의 '+fixed(hi*100,1)+'%'}</div></button>`);
    }
  }
  if(c)info.push(`<button class="overviewCard linkcard timed" data-view="time">
      <div class="overline">${tr('MD 스텝당 실측 평균','Mean time per MD step')} <span>↗</span></div><div class="big">${fixed(c.mean_s,3)}<small> ${tr('초/step','s/step')}</small></div>
      <div class="mainlabel">${+c.atoms}${tr('개 원자',' atoms')}, ${esc(String(extra.md.device).toUpperCase())}</div>
      <div class="footnote">${number(c.steps)}${tr('스텝 실측 ',' steps in ')}${fixed(c.measured_wall_s,2)}${tr('초, Δt',' s, Δt')} ${+c.dt_fs} fs</div></button>`);
  else if(mbs().length>1&&!wbms().length){
    const slow=items().filter(x=>ready(x)&&duration(x)!=null).sort((a,b)=>duration(b)-duration(a))[0];
    if(slow)info.push(`<button class="overviewCard linkcard timed" data-view="time"><div class="overline">${tr('최장 소요 과제','Slowest task')} <span>↗</span></div>
    <div class="big">${formatTime(duration(slow),true)}</div><div class="mainlabel">${esc(taskName(slow))}</div><div class="footnote">${tr('실행 시간 자세히 보기','View runtime details')}</div></button>`);
  }
  return info.join('');
}
function overview(){
  const list=mbs(),all=items(),error=all.filter(j=>['skipped','failed','invalid','partial'].includes(reportOf(j).status)).length;
  const names=unique(all.map(j=>presetNames[j.meta.model]||j.meta.checkpoint||modelName(j)).filter(Boolean));
  const device=unique(all.map(j=>j.meta.device?.toUpperCase()).filter(Boolean));
  const elapsed=extra.extended?(extra.extended.archived?tr('WBM과 별도 계산 예제','WBM and separate examples'):tr('Discovery 전체 과제','All Discovery tasks')):
    all.length===1&&ready(all[0])?formatTime(duration(all[0])):'';
  $('runInfo').textContent=[names.join(', '),device.join(' / '),elapsed,error?(isEnglish()?error+' incomplete':'미완료 '+error+'건'):''].filter(Boolean).join('　');
  const extraRows=Object.values(extra.extended?.tasks||{});
  // One WBM journal contains the two Discovery tasks. Only count stability
  // when there is at least one comparable prediction.
  const stabilityDone=all.filter(j=>isDiscovery(j)&&stabilityComparisons(reportOf(j))>0).length;
  const complete=extraRows.filter(e=>e.status==='complete').length+all.filter(ready).length+stabilityDone;
  const additional=extraRows.length|| (all.some(j=>isDiscovery(j)&&j.meta.discovery_tasks==='all')?3:0);
  const total=all.length+wbms().length+additional;
  const unsupported=all.filter(j=>isDiscovery(j)&&ready(j)&&!stabilityComparisons(reportOf(j))).length;
  $('flowCount').textContent=complete+' / '+total+tr('개 과제 완료',' tasks complete')+(unsupported?tr(', 안정성 미평가',', stability not evaluated'):'');
  $('flowPanel').hidden=!all.length;
  if(!flowInitialized&&all.length){
    $('flowPanel').open=fetching||!!error;flowInitialized=true;
  }
  if(error)$('flowPanel').open=true;
  $('highlights').innerHTML=cardSummary();
  $('highlights').hidden=!$('highlights').childElementCount;
  $('flow').innerHTML=runFlow();
  $('monitor').innerHTML=liveBlock();
  analysisPanel.update();
  $('runIssues').innerHTML=runIssues(all,extra);
  $('timePair').innerHTML=mdStatic();
  $('mbPanel').hidden=!list.length;
  $('mblabel').textContent=tr('v0.1 공식 5개 분할','v0.1 with 5 official folds');
  $('scaleNote').innerHTML=tr(
    '<p>과제를 누르면 폴드별 점수와 예측값을 볼 수 있어요. ‘예측 차이’에서는 오차가 가장 큰 시료나 분류가 다른 시료를 확인하세요.</p>'+
    '<p><b>상대 오차</b>는 1.0이 기준이고 작을수록 좋아요. 회귀는 MAE를 전체 기준값의 평균 절대편차(MAD)로 나눠요. 분류는 (1 − 균형 정확도) ÷ 0.5로 계산해요.</p>'+
    '<p><b>예상 순위</b>는 표시된 날짜에 같은 과제와 지표로 공개된 점수와 내 점수를 비교해요. ROC AUC는 예측 확률을 공개한 모델만 포함해요.</p>',
    '<p>Select a task for fold scores and predictions. Under Errors, select the largest error or the number of misclassified samples to inspect them.</p>'+
    '<p>Lower <b>relative error</b> is better. The baseline is 1.0. Regression uses MAE divided by the mean absolute deviation (MAD) of all reference values. Classification uses (1 − balanced accuracy) ÷ 0.5.</p>'+
    '<p><b>Estimated ranks</b> compare scores for the same task and metric on the date shown. ROC AUC includes only models that reported probabilities.</p>');
  drawTable();
  const expanded=new Set([...$('discoPanel').querySelectorAll('[data-scope][open]')].map(el=>el.dataset.scope));
  $('discoPanel').innerHTML=wbms().map(j=>disco(j,false)).join('');
  for(const el of $('discoPanel').querySelectorAll('[data-scope]'))el.open=expanded.has(el.dataset.scope);
  $('refPanel').innerHTML=referenceCard();
}
function drawTable(){
  const s=$('sort').value;
  let list=mbs().filter(j=>filter==='all'||kind(j)===filter);
  const order=Object.keys(labels);
  list.sort((a,b)=>{
    if(s==='n')return (b.task.n||0)-(a.task.n||0);
    if(s==='default')return order.indexOf(slug(a))-order.indexOf(slug(b));
    if(!ready(a)||!ready(b))return +ready(b)-+ready(a);
    return (s==='best'?1:-1)*(reportOf(a).scaled_error-reportOf(b).scaled_error);
  });
  const cap=Math.max(1.32,...list.map(j=>reportOf(j).scaled_error||0));
  const byModel=unique(list.map(modelName)).length>1;
  const rows=list.map(j=>{
    const a=reportOf(j),cl=kind(j)==='classification',flag=ready(j),key=a.primary;
    const unit=esc(mbUnit(j));
    const scale=a.scaled_error;
    const metric=cl?'ROC AUC ↑':'MAE ↓';
    const name=`<b>${esc(taskName(j))}</b><small>${esc(slug(j))}, ${mbReference(j)}${byModel?', '+esc(modelName(j)):''}</small>`;
    const mid=flag?`<strong>${fmt(a,key)}</strong> <small>± ${metricVal(key,a.std[key])}</small>`:
       (a.status==='running'&&j.folds.length?tr('잠정 ','Provisional ')+fixed(mean(j.folds.map(x=>x.score)),4):'—');
    return `<tr class="taskRow" data-job="${ix(j)}" tabindex="0">
    <td><button data-job="${ix(j)}">${name}</button></td>
    <td>${badge(j)} <small>${j.folds.length}/5</small></td>
    <td>${j.task.n?number(j.task.n):'—'}</td>
    <td>${metric}<small>${unit}</small></td>
    <td>${mid}${rankBadge(a,key)}<span class="mobileMetric">${metric} ${unit}</span></td>
    <td>${flag?`<div class="meter ${scale>1?'weak':''}"><span><i style="width:${100*scale/cap}%"></i><u style="left:${100/cap}%"></u></span><b>${fixed(scale,3)}</b></div>`:'—'}</td>
    <td data-duration="${ix(j)}">${formatTime(duration(j))}</td><td>${diagnosticLink(j)}</td></tr>`;
  }).join('');
  $('tableMain').innerHTML=`<div class="roll"><table class="mainTable"><thead><tr><th>${tr('과제','Task')}</th><th>${tr('폴드 진행 상황','Folds')}</th><th>${tr('시료 수','Samples')}</th><th>${tr('주 지표','Metric')}</th><th><span class="desktopMetric">${tr('평균 ± 표준편차','Mean ± SD')}</span><span class="mobileMetric">${tr('주 지표','Metric')}</span></th><th>${tr('상대 오차 ↓','Relative error ↓')}</th><th>${tr('소요 시간','Runtime')}</th><th>${tr('예측 차이','Errors')}</th></tr></thead><tbody>${rows||'<tr><td colspan="8">'+tr('해당하는 과제가 없어요. 필터에서 ‘전체’를 선택하세요.','No matching tasks. Select All to see every task.')+'</td></tr>'}</tbody></table></div>`;
}
function scoreTiles(j,compact=false){
  if(!ready(j))return '';
  const a=reportOf(j),disc=isDiscovery(j);
  const names=disc?(a.energy_compatible?['f1','rmsd_auc','mae','convergence']:['rmsd_auc','convergence']):metricKeys(kind(j));
  const keys=compact?names.slice(0,disc?3:1):names;
  const count=!Number.isInteger(a.n)?'':disc?tr('WBM 물질 '+number(a.n)+'개',number(a.n)+' WBM '+(a.n===1?'material':'materials')):
    tr('시료 '+number(a.n)+'개',number(a.n)+(a.n===1?' sample':' samples'));
  const heading=`<h2 class="scoreScope">${tr('이번 평가 전체 점수','Overall task scores')}<small>${count}</small></h2>`;
  const scores=keys.map(k=>{
    const unit=['mae','max_error'].includes(k)?' ('+esc(disc?a.unit:mbUnit(j))+')':'';
    const spread=a.std?.[k]!=null?'<small>± '+metricVal(k,a.std[k])+'</small>':'';
    const label=a.scope==='wbm_full'&&k==='f1'?tr('전체 F1 ↑','Full F1 ↑'):mLabels[k];
    return `<div><small>${label}${unit}</small><b>${fmt(a,k)}</b>${spread}${compact?'':rankBadge(a,k==='f1'?'full_test_set':k)}</div>`;
  }).join('');
  const runtime=compact?'':`<div><small>${tr('소요 시간','Runtime')}</small><b>${formatTime(duration(j))}</b></div>`;
  return `<div class="tileband">${heading}${scores}${runtime}</div>`;
}
function rankBadge(report,key,label=''){
  const comp=report?.comparison,r=comp?.ranks?.[key];if(!r)return '';
  const peers=isEnglish()?r.peers+' public models + your result, '+esc(comp.as_of):esc(comp.as_of)+' 기준, 공개 '+r.peers+'개 + 내 결과';
  return `<div class="rankBadge">${esc(label)} ${tr('예상','Est.')} ${rankText(r)} / ${r.total}<small>${peers}</small></div>`;
}
function rankText(r){
  return (r.tied?tr('공동 ','Tied '):'')+number(r.rank)+tr('위','');
}
function wbmHeadline(j,print){
  const a=reportOf(j),v=a.metrics,c=a.comparison;
  const part=a.scope==='wbm_subset'||a.scope==='wbm_sample';
  const matched=part&&c?.matched, r=part?matched:c?.ranks?.unique_prototypes;
  const ranked=r&&Number.isFinite(r.score);
  const structure=!a.energy_compatible;
  const label=structure?tr('구조 일치도 RMSD AUC','Structure RMSD AUC'):part?tr('표본 F1','Sample F1'):tr('고유 원형 F1','Unique prototypes F1');
  const score=structure?v.rmsd_auc:part?v.f1:a.discovery?.unique_prototypes?.F1;
  const value=Number.isFinite(score)?fixed(score,4):'—';
  const tally=part?v:a.discovery?.unique_prototypes;
  const noModel=part?tally.tp+tally.fp===0:tally?.TP+tally?.FP===0;
  const noPair=part?tally.missing_preds===a.n:tally&&tally.missing_preds===tally.TP+tally.FP+tally.TN+tally.FN;
  const context=matched?(isEnglish()?
    'Rescored predictions from '+number(r.peers)+' public models on the same '+number(a.n)+' materials.<br>Relaxation settings vary by model.':
    '같은 물질 '+number(a.n)+'개로 공개 모델 '+number(r.peers)+'개의 예측을 다시 채점했어요.<br>모델마다 최적화 조건은 달라요.'):
    ranked?tr('고유 원형 215,488개, 공개 모델 ','215,488 unique prototypes, ')+number(r.peers)+tr('개',' public models'):
    structure?tr('에너지 기준을 확인할 수 없어 구조와 힘 수렴만 평가했어요. RMSD AUC는 1에 가까울수록 DFT와 원자 위치가 비슷해요.','The energy reference could not be verified. RMSD AUC closer to 1 means better agreement with DFT atom positions.'):
    noPair?tr('비교 가능한 모델 예측이 없어 안정성 점수를 계산할 수 없어요.','No comparable model predictions are available to score stability.'):
    !Number.isFinite(score)?(noModel?tr('모델이 안정으로 예측한 시료가 없어 F1을 계산할 수 없어요.','F1 is undefined because the model predicted no stable samples.'):tr('DFT 기준에서 안정으로 분류된 시료가 없어 F1을 계산할 수 없어요.','F1 is undefined because DFT identified no stable samples.')):
    part&&c?.ranks?.sample_f1?tr('같은 물질로 비교할 수 없어 표본 순위는 생략했어요.','Sample rank is unavailable because matching predictions are missing.'):
    tr('공개 모델과 비교할 수 있는 기록이 없어요.','No comparable public results are available.');
  return `<div class="wbmHeadline">
    <div class="wbmTop">
    ${ranked?`<div><span>${part?tr('표본 순위','Sample rank'):tr('예상 순위','Estimated rank')}</span>
      <div class="wbmRank">${rankText(r)}<small> / ${number(r.total)}</small></div></div>`:''}
    <div><span>${label}</span><div class="wbmValue">${value}</div></div>
    ${structure?`<div><span>${tr('힘 수렴률','Force convergence')}</span><div class="wbmValue">${fmt(a,'convergence')}</div></div>`:''}
    </div>
    <p>${context}</p>
    ${ranked?`<div class="rankMeta">${(matched||c.board)&&!print?`<button class="boardOpen" data-board="${ix(j)}">${tr('순위표 보기','View leaderboard')} <span aria-hidden="true">›</span></button>`:''}
      <small>${isEnglish()?'As of '+esc(c.as_of):esc(c.as_of)+' 기준'}</small></div>`:''}
    ${!print&&!matched&&!c?.board?`<button class="boardOpen" data-board="${ix(j)}">${tr('공개 모델 순위','Public leaderboard')} <span aria-hidden="true">›</span></button>`:''}
    </div>`;
}
function sampleRankNote(a){
  const c=a.comparison,r=c?.ranks?.sample_f1;
  if(!['wbm_sample','wbm_subset'].includes(a.scope)||!a.energy_compatible||
     !Number.isFinite(a.metrics.f1)||!Number.isFinite(r?.score))return '';
  // A direct lookup is never a rank on the same materials. Keep it outside the leaderboard.
  const date=c.matched?'':esc(c.as_of)+tr(' 기준, ',', ');
  return `<p class="sampleRankNote">${date}${tr('표본 F1을 ','Inserting your sample F1 into the ')}<a target="_blank" rel="noopener noreferrer" href="https://matbench-discovery.materialsproject.org/?sort=-F1">${tr('공식 고유 원형 F1 표','official unique prototypes F1 table')}</a>${tr('에 대입하면 ',' gives a rank of ')}<b>${rankText(r)} / ${number(r.total)}</b>${tr('예요. 평가 대상이 달라 ','. The evaluation sets differ. ')}<strong>${tr('WBM 전체 순위로 볼 수 없어요.','This is not a full WBM rank.')}</strong></p>`;
}
// "Best" always gets rank 1, even when the user reverses the display order.
const boardMetrics=[
  {key:'score',label:'F1',get hint(){return tr('정밀도와 재현율의 조화평균','Harmonic mean of precision and recall')}},
  {key:'mae',label:'MAE',get hint(){return tr('평균 절대 오차','Mean absolute error')},lower:true},
  {key:'precision',get label(){return tr('정밀도','Precision')},get hint(){return tr('모델이 안정으로 예측한 시료 중 DFT 판정도 안정인 비율','Fraction of samples predicted stable that DFT also classifies as stable')}},
  {key:'recall',get label(){return tr('재현율','Recall')},get hint(){return tr('DFT 기준으로 안정인 시료 중 모델도 안정으로 예측한 비율','Fraction of DFT-stable samples that the model predicts as stable')}},
  {key:'accuracy',get label(){return tr('정확도','Accuracy')},get hint(){return tr('DFT 판정과 모델의 예측이 일치한 비율','Fraction of samples where DFT and model decisions agree')}}
];
function orderBoard(rows,{key,lower},reverse){
  const sorted=rows.filter(m=>Number.isFinite(m[key]))
    .sort((a,b)=>(lower?1:-1)*(a[key]-b[key])||Number(!!b.current)-Number(!!a.current));
  const ranks=new Map();
  sorted.forEach((m,i)=>{
    if(!ranks.has(m[key]))ranks.set(m[key],i+1);
    m.rank=ranks.get(m[key]);
    m.tied=sorted[i-1]?.[key]===m[key]||sorted[i+1]?.[key]===m[key];
  });
  const missing=rows.filter(m=>!Number.isFinite(m[key]));
  missing.forEach(m=>{m.rank=null;m.tied=false});
  return {ordered:(reverse?sorted.reverse():sorted).concat(missing),count:sorted.length};
}
// Published CPS and CMDS use different datasets. Never fill missing local
// phonon or DynaMat scores with a similarly named public checkpoint's scores.
const publicMetrics={
  cps:[
    {key:'cps',label:'CPS',digits:5,get hint(){return tr('결정 안정성 50%, 구조 10%, 열전도도 40%','50% crystal stability, 10% structure, 40% thermal conductivity')}},
    {key:'score',label:'F1',digits:3,get hint(){return tr('고유 원형 안정성','Stability on unique prototypes')}},
    {key:'rmsd_auc',label:'RMSD AUC',digits:4,get hint(){return tr('전체 WBM 구조 일치도','Structure agreement across all WBM materials')}},
    {key:'kappa_srme',label:'κ SRME',digits:4,get hint(){return tr('열전도도 상대 오차','Relative thermal conductivity error')},lower:true}
  ],
  md:[
    {key:'cmds',label:'CMDS',digits:4,get hint(){return tr('분자동역학 종합 점수','Combined molecular dynamics score')}},
    {key:'vdos_error',label:'ΔvDOS',digits:2,suffix:'%',get hint(){return tr('진동 상태 밀도 오차','Vibrational density of states error')},lower:true},
    {key:'adf_error',label:'ΔADF',digits:2,suffix:'%',get hint(){return tr('결합각 분포 오차','Bond angle distribution error')},lower:true},
    {key:'pressure_score',get label(){return tr('압력 점수','Pressure score')},digits:4,get hint(){return tr('압력 분포 일치도','Pressure distribution agreement')}},
    {key:'pressure_mae',get label(){return tr('압력 MAE','Pressure MAE')},digits:3,get hint(){return tr('압력 평균 절대 오차 (GPa)','Mean absolute pressure error (GPa)')},lower:true},
    {key:'run_time_sec',get label(){return tr('시간(초)','Time (s)')},digits:2,get hint(){return tr('8개 시스템의 총 MD 시간','Total MD runtime across 8 systems')},lower:true}
  ]
};
function localBoard(j){
  const a=reportOf(j),c=a.comparison,board=c?.matched||c?.board;
  if(!board)return null;
  const sample=!!c.matched;
  const current={...(sample?{...a.metrics,score:board.score}:board.current),current:true,
    name:tr('내 결과  ','Your result  ')+(j.meta.checkpoint||modelName(j))};
  const rows=[...board.models.map(m=>({...m})),current];
  const metrics=boardMetrics.filter(({key})=>board.models.some(m=>Number.isFinite(m[key])));
  const mine={};
  for(const metric of metrics){
    const {count}=orderBoard(rows,metric,false);
    mine[metric.key]={rank:current.rank,tied:current.tied,count};
  }
  const scope=sample?wbmScopeText(j)+' '+number(a.n)+tr('개',' materials'):tr('WBM 고유 원형 215,488개','215,488 unique WBM prototypes');
  return {rows,metrics,mine,sample,caption:scope+tr(', 공개 모델 ',', ')+number(board.models.length)+tr('개 + 내 결과',' public models + your result'),date:c.as_of};
}
function quickRanks(j,print){
  const board=localBoard(j);
  if(!board)return '';
  const entries=board.metrics.slice(1).filter(m=>board.mine[m.key].rank);
  if(!entries.length)return '';
  const tag=print?'span':'button';
  return '<div class="quickRanks">'+entries.map(m=>{
    const r=board.mine[m.key];
    return `<${tag} data-board="${ix(j)}" data-metric="${m.key}" title="${m.hint}, ${r.count}${tr('개 중',' ranked')}">${m.label} <b>${rankText(r)}${r.count!==board.rows.length?' / '+r.count:''}</b></${tag}>`;
  }).join('')+'</div>';
}
function showBoard(j,key){
  const local=localBoard(j),aFull=reportOf(j).scope==='wbm_full'&&!!local;
  const published=JSON.parse($('publicBoards').textContent);
  const dialog=$('rankDialog');
  const switches=dialog.querySelectorAll('[data-group]');
  function change(group,initialKey){
    const isLocal=group==='wbm',isMD=group==='md';
    for(const button of switches){
      button.hidden=button.dataset.group==='wbm'&&!local;
      button.setAttribute('aria-pressed',button.dataset.group===group);
      button.classList.toggle('active',button.dataset.group===group);
    }
    const info=isLocal?local:{
      rows:published[group],metrics:publicMetrics[group],date:published.as_of,
      caption:(isMD?tr('DynaMat 베타, 8개 시스템, 각 20 ps','DynaMat beta, 8 systems, 20 ps each'):tr('고유 원형 F1, 전체 구조, 열전도도','Unique prototypes F1, full-set structures, thermal conductivity'))+
        tr(', 공개 모델 ',', ')+number(published[group].length)+tr('개',' public models')
    };
    $('rankCaption').textContent=info.caption+', '+info.date.replaceAll('-','‑');
    $('myRank').hidden=!isLocal;
    $('boardStatus').hidden=isLocal;
    $('boardStatus').textContent=isMD?tr('CMDS를 평가하려면 DynaMat이 필요해요.','CMDS requires DynaMat.'):aFull?tr('CPS를 평가하려면 포논 결과가 필요해요.','CPS requires phonon results.'):tr('CPS를 평가하려면 WBM 전체와 포논 결과가 필요해요.','CPS requires full WBM and phonon results.');
    const speed=extra.md?.cases?.[0];
    if(isMD&&speed)$('boardStatus').textContent=tr('내 MD ','Your MD run, ')+number(speed.atoms)+tr('원자, ',' atoms, ')+fixed(speed.mean_s,4)+tr('초/step, CMDS 미평가',' s/step, CMDS unavailable');
    const cmds=extra.extended?.tasks?.md?.metrics?.cmds;
    if(isMD&&Number.isFinite(cmds))$('boardStatus').textContent=tr('내 모델의 로컬 CMDS ','Local CMDS for your model, ')+fixed(cmds,4)+tr('. 공개 순위에는 포함하지 않아요.','. The public ranking excludes local scores.');
    if(group==='cps'&&extra.extended)$('boardStatus').textContent=tr('CPS에는 WBM 전체 결과와 모드별 열전도도 오차가 필요해요. 이번에는 총 열전도도를 비교했어요.','CPS requires all WBM materials and mode-resolved thermal conductivity errors. This run compares total thermal conductivity.');
    $('rankFoot').textContent=isLocal?tr('MAE 단위는 meV/atom이에요.','MAE is in meV/atom.')+(info.rows.some(m=>m.missing_preds)?tr(' 누락값은 오차 계산에서 제외해요.',' Missing values are excluded from the error calculation.'):''):
      isMD?tr('압력 MAE 단위는 GPa예요. GPU는 모델마다 달라요. 예상 시간에는 별표(*)를 붙였어요.','Pressure MAE is in GPa. GPUs vary by model. An asterisk (*) marks estimated runtimes.'):
      'CPS = 0.5 × F1 + 0.1 × RMSD AUC + 0.4 × (1 − κ SRME / 2)';
    renderBoard(info,initialKey);
  }
  for(const button of switches)button.onclick=()=>change(button.dataset.group);
  dialog.showModal();
  change(local?'wbm':'cps',key);
}
function renderBoard({rows,metrics,mine,sample},initialKey){
  const list=$('rankDialog').querySelector('.rankScroll'),select=$('rankMetric'),head=$('rankHead');
  select.innerHTML=metrics.map(m=>`<option value="${m.key}">${m.label}</option>`).join('');
  head.innerHTML=`<th scope="col">${tr('순위','Rank')}</th><th scope="col">${tr('모델','Model')}</th>`+metrics.map(m=>
    `<th scope="col"><button data-sort="${m.key}" title="${m.hint}, ${m.lower?tr('낮을수록 좋음','lower is better'):tr('높을수록 좋음','higher is better')}">${m.label}<span aria-hidden="true"></span></button></th>`).join('');
  const buttons=[...head.querySelectorAll('button')];
  let metric=metrics.find(m=>m.key===initialKey)||metrics[0],reverse=false;
  function goToMe(){
    const me=list.querySelector('.myRow');
    if(!me)return;
    const target=Math.min(list.scrollHeight-list.clientHeight,
      me.offsetTop-(list.clientHeight-me.offsetHeight-head.offsetHeight)/2);
    // Align the top result with the sticky header, even for wrapped model names.
    const topRow=[...$('rankRows').rows].reverse().find(row=>row.offsetTop<=target+head.offsetHeight);
    list.scrollTop=topRow?topRow.offsetTop-head.offsetHeight:0;
  }
  function render(){
    const {ordered,count}=orderBoard(rows,metric,reverse);
    const ascending=!!metric.lower!==reverse;
    const companion=metric===metrics[0]?metrics[1]:metrics[0];
    const cellClass=m=>m===metric?'byMetric':m===companion?'otherMetric':'optionalMetric';
    select.value=metric.key;
    buttons.forEach((button,i)=>{
      const m=metrics[i],th=button.parentElement,active=m===metric;
      th.className=cellClass(m);
      if(active)th.setAttribute('aria-sort',ascending?'ascending':'descending');
      else th.removeAttribute('aria-sort');
      button.querySelector('span').textContent=active?(ascending?'↑':'↓'):'↕';
    });
    const r=mine?.[metric.key];
    if(r)$('myRank').textContent=tr('내 ','My ')+metric.label+tr(' 순위  ',' rank  ')+(r.rank?rankText(r)+' / '+count:'—')+'  ›';
    $('rankRows').innerHTML=ordered.map(m=>{
      const cells=metrics.map(col=>{
        const value=m[col.key],digits=col.digits??(sample?4:col.lower?0:3);
        const runtime=col.key==='run_time_sec';
        const note=runtime?m.hardware+(m.timing_source==='estimated'?tr(', 추정',', estimated'):tr(', 실측',', measured')):
          col.key==='mae'&&m.missing_preds?tr('누락 ','Excluded ')+number(m.missing_preds)+tr('개 제외',' missing predictions'):'';
        const rank=m.current&&mine[col.key].rank?`<small>${rankText(mine[col.key])}</small>`:'';
        const suffix=runtime&&m.timing_source==='estimated'?'*':col.suffix||'';
        return `<td class="${cellClass(col)}"${note?' title="'+esc(note)+'"':''}>${Number.isFinite(value)?fixed(value,digits)+suffix:'—'}${rank}</td>`;
      }).join('');
      return `<tr${m.current?' class="myRow" aria-current="true"':''}><td>${m.rank?rankText(m):'—'}</td><td>${esc(m.name)}</td>${cells}</tr>`;
    }).join('');
    list.scrollTop=0;
  }
  function sortBy(key){
    reverse=metric.key===key&&!reverse;
    metric=metrics.find(m=>m.key===key);
    render();
  }
  buttons.forEach(button=>button.onclick=()=>sortBy(button.dataset.sort));
  select.onchange=()=>sortBy(select.value);
  $('myRank').onclick=goToMe;
  render();
  goToMe();
}
// Project targets in meV/atom. The audited run MAE covers the selected materials.
// Leaderboard MAE can use a different population (unique prototypes).
const wbmMaeTargets=[50,30,20];
function maeLeaderMessage(a,mae){
  const ref=a.mae_reference;
  if(!ref||ref.n!==a.n||ref.scope!==a.scope||!Number.isFinite(ref.best)||ref.best<0||
     !Number.isFinite(ref.score)||ref.score<0||!(ref.peers>0)||!ref.as_of)return tr('같은 평가 범위의 공개 MAE가 없어 1위와 비교할 수 없어요.','No public MAE covers the same materials, so a comparison with first place is unavailable.');
  const full=a.scope==='wbm_full';
  const context=isEnglish()?(full?'Full WBM':'Matched sample')+' MAE as of '+esc(ref.as_of):
    esc(ref.as_of)+' 기준 '+(full?'WBM 전체':'같은 표본')+' MAE';
  const best=full?String(ref.best):fixed(ref.best,4);
  const gap=mae-ref.best;
  if(ref.score<=ref.best){
    if(isEnglish())return `${context}  <b>${ref.score===ref.best?'Tied for first':'First place'}</b>. The best public MAE is ${best} meV/atom.`;
    return `${context} <b>${ref.score===ref.best?'공동 ':''}1위</b>예요. 공개 모델의 최고 기록은 ${best} meV/atom이에요.`;
  }
  const reduction=gap<.0001?tr('0.0001 meV/atom 미만','less than 0.0001 meV/atom'):tr('약 ','about ')+fixed(gap,4)+' meV/atom';
  if(isEnglish())return `${context}. Best score <b>${best} meV/atom</b>. Lower MAE by <b>${reduction}</b> to tie for first.`;
  return `${context} 1위는 <b>${best} meV/atom</b>이에요. MAE를 <b>${reduction}</b> 더 낮추면 공동 1위에 도달해요.`;
}
function wbmProgress(a,personal=null){
  const {mae,missing_preds:missing=0}=a.metrics||{};
  if(a.task!=='WBM'||a.kind!=='discovery'||a.status!=='complete'||a.energy_compatible!==true||
     a.unit!=='meV/atom'||!Number.isFinite(mae)||mae<0||
     !Number.isInteger(a.n)||!Number.isInteger(missing)||missing<0||missing>=a.n)return '';
  const full=a.scope==='wbm_full';
  if(full?a.n!==wbmTotal:!['wbm_sample','wbm_subset'].includes(a.scope)||a.n>=wbmTotal)return '';
  const scope=isEnglish()?(missing?`${number(a.n-missing)} of ${number(a.n)} valid`:
    (full?'Full set of ':'Sample of ')+number(a.n)+' materials'):
    missing?`유효 ${number(a.n-missing)} / ${number(a.n)}개`:
      (full?'전체 ':'표본 ')+number(a.n)+'개';
  const targets=personal==null?wbmMaeTargets:[personal];
  const passed=targets.filter(limit=>mae<=limit).length;
  const next=targets[passed];
  const title=passed?`<strong>${isEnglish()?'Target met at ≤ '+targets[passed-1]+' meV/atom':targets[passed-1]+' meV/atom 이하 성능 달성!'}</strong>`:'';
  let score=fixed(mae,4),message='';
  if(next!=null){
    const gap=mae-next;
    if(gap<.0001){
      // Never turn a small positive gap into an apparent tie.
      score=String(mae);
      message=isEnglish()?`Less than <b>0.0001 meV/atom</b> to reach ${next} meV/atom.`:
        `${next} meV/atom까지 <b>0.0001 meV/atom 미만</b> 남았어요.`;
    }else{
      const reduction=(mae===+score?'':tr('약 ','about '))+fixed(gap,4)+' meV/atom';
      message=`${tr('MAE를 ','Lower MAE by ')}<b>${reduction}</b>${tr(' 더 낮추면 ',' to reach ')}<b>${next}${tr(' meV/atom 이하',' meV/atom or less')}</b>${tr('에 도달해요.','.')}`;
    }
  }else if(personal==null)message=maeLeaderMessage(a,mae);
  return `<section class="wbmGoal" aria-label="${tr('WBM MAE 목표','WBM MAE target')}">
    <div><span>WBM MAE <span class="goalBasis">${scope}</span></span><div class="goalScore">${score} <small>meV/atom</small></div></div>
    <div>${title}${message?`<p>${message}</p>`:''}</div>
  </section>`;
}
function structureSummary(j){
  const a=reportOf(j),live=a.status==='running';
  if(!live&&!ready(j))return '';
  if(!live&&!a.energy_compatible)return ''; // Already the headline for a structure-only run.
  const tally=live?wbmTally(j):null;
  if(live&&!tally.done)return '';
  // All processed rows, including missing structures, contribute to the denominator.
  const score=live?(tally.matched?tally.aucSum/tally.done:null):a.metrics.rmsd_auc;
  const value=Number.isFinite(score)?fixed(score,4):'—';
  const hint=Number.isFinite(score)?tr('물질별 구조 점수의 평균이에요. 1에 가까울수록 모델과 DFT의 원자 위치가 비슷해요.',
    'Mean structure score across materials. A value closer to 1 means closer agreement with DFT atom positions.'):
    tr('원자 위치를 비교할 수 있는 물질이 없어요.','No materials with comparable atomic positions.');
  return `<div class="structureMetric"><b>${tr('구조 일치도','Structure agreement')} (RMSD AUC)</b>
    <strong>${value}</strong>${live?pill(tr('잠정','Provisional'),'neutral'):''}<span>${hint}</span></div>`;
}
function disco(j,print){
  const a=reportOf(j),v=a.metrics,yes=ready(j),t=j.task,scope=t.scope||j.meta.wbm_scope;
  const standard=scope==='full'||scope==='sample';
  const protocol=standard?tr('FIRE 최대 500스텝, ','FIRE, up to 500 steps, ')+forceTolerance(t)+' eV/Å':tr('구조당 ','')+number(a.steps||t.steps||0)+tr('회',' evaluations per structure');
  const canInspect=!print&&(yes||(!['invalid','skipped'].includes(a.status)&&wbmTally(j).done>0));
  const title=`<div class="line discoHead"><h2>Matbench Discovery ${pill((yes&&wbmCoverage(a.n))||wbmScopeText(j),'neutral')}</h2>
    ${print?'':`<div class="discoActions">
      ${canInspect?`<button type="button" class="btn" data-samples="${ix(j)}">${tr('물질별 분석','Materials')} <span aria-hidden="true">›</span></button>`:''}
      <button type="button" data-job="${ix(j)}" class="openStructure">${tr('구조 보기','View structures')} <span aria-hidden="true">›</span></button>
    </div>`}</div>`;
  if(!yes)return `<section class="card disco pendingDisco">${title}<p class="muted">${esc(a.reason?serverMessage(a.reason):statusNames[a.status])}</p>${print?'':wbmOutcomeLinks(j)}${structureSummary(j)}${discPanel()}</section>`;
  const labels=a.energy_compatible?['mae','convergence','precision','recall','accuracy','daf',...(standard?['r2']:[])]:[];
  if(scope==='full'&&a.energy_compatible)labels.unshift('f1');
  const nums=labels.length?`<div class="discoNums">${labels.map(k=>`<div><small>${k==='f1'?tr('전체 F1 ↑','Full F1 ↑'):mLabels[k]}${k==='mae'?' (meV/atom)':''}</small><b>${fmt(a,k)}</b></div>`).join('')}</div>`:'';
  const reference=scope==='full'?`<div class="rankBand">${rankBadge(a,'full_test_set',tr('전체 F1','Full F1'))}${rankBadge(a,'rmsd_auc','RMSD AUC')}</div><p class="rankNote"><a target="_blank" rel="noreferrer" href="https://matbench-discovery.materialsproject.org/?sort=-F1">${tr('공식 F1 표 ↗','Official F1 leaderboard ↗')}</a>${tr(', 힘을 예측하는 모델을 고유 원형 기준으로 비교해요. 동점은 공동 순위예요.',' for unique prototypes and force-predicting models. Tied scores share a rank.')}</p>`:'';
  const basis=a.energy_compatible?`<p class="wbmBasis"><b>${tr('안정성 판정','Stability decisions')}</b>　${tr(
    'DFT와 모델의 최종 에너지를 같은 DFT 기준면과 비교해요. ΔE ≤ 0이면 안정, ΔE > 0이면 불안정으로 봐요.',
    'Compare the final DFT and model energies against the same DFT hull. A material is stable for ΔE ≤ 0 and unstable for ΔE > 0.'
  )}</p>`:'';
  const body=`<div class="wbmBody">${wbmHeadline(j,print)}${print?'':wbmSummary(j)}</div>${sampleRankNote(a)}${structureSummary(j)}`;
  const personal=!print&&typeof analysisPanel!=='undefined'?analysisPanel.maeGoal():null;
  const goal=wbmProgress(a,personal);
  const extended=typeof extra!=='undefined'&&extra.extended;
  const scopeNote=extended?'<p class="discNote">'+(goal?tr('MAE는 DFT와 비교할 수 있는 WBM 물질 ','The main MAE uses only the ')+number(stabilityComparisons(a))+tr('개로만 계산해요.',' WBM materials with energies comparable to DFT. Errors from additional tasks are excluded.'):tr('DFT와 비교할 WBM 에너지가 없어 MAE를 계산하지 않았어요.','No comparable WBM energies were available to calculate the main MAE.'))+'</p>':'';
  const detail=`${discoveryScope(j)}${nums}${basis}
    ${goal?tr('<p class="goalLimits">WBM MAE 목표  ','<p class="goalLimits">WBM MAE target  ')+(personal??wbmMaeTargets.join(' → '))+tr(' meV/atom 이하</p>',' meV/atom or less</p>'):''}
    <p class="muted">${wbmScopeText(j)}, ${esc(modelName(j))}, ${protocol}, ${tr('총 ','')}${number(a.calls)}${tr('회 평가, ',' evaluations, ')}${formatTime(duration(j))}, ${tr('DFT와 원자 위치 비교 가능 ','Comparable with DFT ')}${number(v.matched)}${tr('개, 최종 힘 수렴 ',', force convergence ')}${number(v.n_converged)}${tr('개','')}</p>
    <p class="muted">${tr('힘 수렴률은 최종 최대 힘이 ','Force convergence is the fraction with a final maximum force ')}${isEnglish()?(standard?'below ':'at or below '):''}${forceTolerance(t)} eV/Å${isEnglish()?'.':standard?' 미만인 물질의 비율이에요.':' 이하인 물질의 비율이에요.'}${a.energy_compatible?tr(' F1은 안정성 판정을, MAE는 DFT와 모델의 ΔE 차이를 평가해요.',' F1 scores stability classification. MAE measures the difference in ΔE between DFT and the model.'):''}</p>
    ${reference}
    ${Object.entries(a.symmetry||{}).map(([key,x])=>'<p class="muted">'+esc(key)+tr(', 공간군 일치 ',', space group match ')+metricVal('convergence',x.symmetry_match)+tr(', 유지 ',', preservation ')+metricVal('convergence',x.symmetry_preservation)+tr(', 복원 ',', recovery ')+metricVal('convergence',x.symmetry_recovery)+'</p>').join('')}
    ${standard&&a.energy_compatible?tr('<p class="muted">누락값과 이상치는 분류 점수에서만 불안정으로 처리해요. 회귀 오차와 판정 일치 및 불일치 건수에서는 제외해요.</p>','<p class="muted">Missing values and outliers count as unstable predictions for classification. Regression errors and the four direct decision counts exclude them.</p>'):''}`;
  const counts=print&&a.energy_compatible?`<p>${tr('안정성 채점 집계','Stability counts')}<br>${['tp','fn','fp','tn'].map(key=>
    wbmLabels[key]+' ('+key.toUpperCase()+') '+(Number.isFinite(v[key])?number(v[key])+tr('건',''):'—')).join('<br>')}<br>${tr('누락','Missing')} ${v.missing_preds||0}${tr('건','')}</p>`:'';
  return `<section class="card disco">${title}${extended?goal+scopeNote+body:body+goal}${extended?discPanel():''}${quickRanks(j,print)}${counts}${print?detail:`<details class="scopeNote" data-scope="${ix(j)}"><summary>${tr('세부 지표와 평가 기준','Metrics and evaluation criteria')}</summary>${detail}</details>`}</section>`;
}
function referenceCard(){
  const card=extra.card;
  if(!card)return '';
  // The Python importer stores human-readable labels alongside the reported values.
  const term=s=>esc(serverMessage(s));
  return `<details class="card external"><summary>${tr('공개 모델 카드 보기, ','Public model card, ')}${esc(card.model)} ${card.version==='버전 미기재'?term(card.version):esc(card.version)} <span class="pill neutral">${tr('외부 보고값','Reported values')}</span></summary>
    <p class="muted">${tr('모델 카드에 공개된 점수예요. 이번 평가 점수와 합산하지 않아요.','These values come from the model card and are kept separate from this run’s scores.')} <a target="_blank" rel="noreferrer" href="${esc(card.source)}">${tr('출처 ↗','Source ↗')}</a></p>
    <div class="refs">${card.groups.map(q=>`<div><h3>${term(q.title)}</h3>${q.metrics.filter(r=>!r.label.includes('RMSE')).map(r=>`<div class="line"><span>${term(r.label)}</span><b>${esc(r.value)} ${isEnglish()&&['건','개'].includes(r.unit)?'':term(r.unit)}</b></div>`).join('')}</div>`).join('')}</div></details>`;
}

function precise(x){return Number(x.toPrecision(7)).toLocaleString('en-US',{maximumSignificantDigits:7})}
function physical(fs){
  const [u,label]=fs>=1e15?[1e15,'s']:fs>=1e12?[1e12,'ms']:fs>=1e9?[1e9,'µs']:fs>=1e6?[1e6,'ns']:fs>=1000?[1000,'ps']:[1,'fs'];
  const [m,k]=(fs*1e-15).toExponential(7).split('e');
  return `<b>${precise(fs/u)} ${label}</b> <span class="science">= ${+m===1?'':precise(+m)+' × '}10<sup>${+k}</sup>${tr('초',' s')}</span>`;
}
let requestedSteps=1000,requestedDt=null;
function runCost(c,dt,n){
  const value=c.mean_s*n;
  return `<b>${number(Math.round(value*100)/100)}${tr('초',' s')}</b> ${value>60?'('+formatTime(value)+')':''}`;
}
function mdStatic(){
  if(!extra.md)return '';
  const d=extra.md,c=d.cases[0],dt=c.dt_fs;
  const rows=d.cases.map(a=>extra.check?.cases?.find(x=>x.atoms===a.atoms&&x.steps===1000&&x.dt_fs===dt)||a);
  return `<div class="mdline">
    <div><span>${tr('시뮬레이션 물리 시간','Simulated time')}</span>${physical(1000*dt)}<small>Δt ${+dt} fs × 1,000${tr('스텝',' steps')}</small></div>
    ${rows.map(a=>`<div><span>${+a.atoms}${tr('원자, ',' atoms, ')}${esc(String(d.device).toUpperCase())}${tr(' 평균',' average')}</span><b>${fixed(a.mean_s,3)}${tr('초/step',' s/step')}</b>
      <small>${tr('1,000스텝','1,000 steps')} ${a.steps===1000?tr('실측 ','measured in ')+fixed(a.measured_wall_s,2)+tr('초',' s'):tr('예상 ','estimated at ')+formatTime(a.mean_s*1000)}</small></div>`).join('')}
    <button class="jump" data-view="time">${tr('시간 계산기 →','Time calculator →')}</button>
  </div>`;
}
function traceSVG(arr){
  if(!arr.length)return '';
  const lo=arr.reduce((a,b)=>Math.min(a,b)),hi=arr.reduce((a,b)=>Math.max(a,b)),span=hi-lo||.01;
  const trace=arr.length>2500?Array.from({length:2500},(_,i)=>arr[Math.round(i*(arr.length-1)/2499)]):arr;
  const pts=trace.map((x,i)=>[i*680/Math.max(1,trace.length-1),99-(x-lo)/span*88].map(y=>y.toFixed(2)).join(',')).join(' ');
  const my=99-(mean(arr)-lo)/span*88;
  return `<svg aria-hidden="true" viewBox="0 0 680 110" preserveAspectRatio="none">
  <path d="M0 99H680 M0 55H680 M0 11H680" stroke="#dbe5e9" fill="none"/>
  <polyline points="${pts}" stroke="#078776" fill="none" stroke-width="1.8" vector-effect="non-scaling-stroke"/>
  <path d="M0 ${my}H680" stroke="#c97437" stroke-dasharray="5 4" stroke-width="1.6"/></svg>`;
}
function mdCalc(){
  const c=extra.md?.cases[mdIndex];
  if(!c)return;
  const steps=+$('stepsInput').value,dt=+$('dtInput').value;
  if(!Number.isInteger(steps)||steps<1||steps>1e10||!Number.isFinite(dt)||dt<1e-6||dt>10000){
    $('calculated').innerHTML=tr('<p>스텝 수는 1~10,000,000,000 사이의 정수로, Δt는 0.000001~10,000 fs로 입력하세요.</p>','<p>Enter 1–10,000,000,000 whole steps and a time step of 0.000001–10,000 fs.</p>');return;
  }
  requestedSteps=steps;requestedDt=dt;
  const exact=steps===c.steps&&dt===c.dt_fs;
  const check=extra.check?.cases?.find(a=>a.atoms===c.atoms&&a.steps===steps&&a.dt_fs===dt);
  const basis=check||c;
  $('calculated').innerHTML=`<div class="dual">
    <div><span>${tr('시뮬레이션 물리 시간','Simulated time')}</span><div>${physical(steps*dt)}</div><p>${precise(dt)} fs × ${number(steps)} = ${precise(dt*steps)} fs</p></div>
    <div><span>${esc(String(extra.md.device).toUpperCase())}${tr(' 계산 시간, ',' runtime, ')}${exact||check?tr('실측','measured'):tr('예상','estimated')}</span><div>${runCost(basis,dt,steps)}</div><p>${tr('평균 ','Mean ')}${fixed(basis.mean_s,5)}${tr('초/step × ',' s/step × ')}${number(steps)}${tr('스텝',' steps')}</p></div>
    </div>
    ${check?`<div class="callout">${isEnglish()?
      `Based on ${number(c.steps)} steps at ${fixed(c.mean_s,4)} s/step, the estimate is <b>${fixed(steps*c.mean_s,2)} s</b>. It differs from the measured time by ${fixed(Math.abs(check.measured_wall_s-steps*c.mean_s),2)} s.`:
      `${number(c.steps)}스텝 측정치(평균 ${fixed(c.mean_s,4)}초/step)로 예측한 시간은 <b>${fixed(steps*c.mean_s,2)}초</b>예요. 위 실측값과 ${fixed(Math.abs(check.measured_wall_s-steps*c.mean_s),2)}초 차이가 나요.`}</div>`:''}
    <p class="muted">${dt!==c.dt_fs?tr('실측 시간 간격은 ','The measured time step was ')+c.dt_fs+tr(' fs예요. Δt를 바꿔도 계산 속도는 같다고 가정해요. ',' fs. The estimate assumes the same speed at the new Δt. '):''}${tr('모델 로딩, 첫 힘 계산, 예열, 결과 저장 시간은 제외해요. 스텝 수가 같으면 Δt를 바꿔도 예상 시간은 같아요.','Timings exclude model loading, the initial force calculation, warm-up and saving results. For a fixed step count, changing Δt leaves the estimated runtime unchanged.')}</p>`;
}
function mdTables(){
  const d=extra.md;
  if(!d)return '';
  const rows=[...d.cases,...(extra.check?.cases||[])];
  return `<section class="card mdTable"><div class="line section"><h2>${tr('분자동역학 실측 기록','Measured MD times')}</h2>${pill(tr('속도 측정, 공식 MD 성능과 별도','Timing only (separate from official MD scores)'),'neutral')}</div>
   <div class="roll"><table><thead><tr><th>${tr('원자 수','Atoms')}</th><th>${tr('측정 스텝','Timed steps')}</th><th>Δt</th><th>${tr('물리 시간','Simulated time')}</th><th>${tr('평균 초/step','Mean s/step')}</th><th>${tr('중앙값','Median')}</th><th>${tr('90백분위','90th percentile')}</th><th>${tr('스텝/초','Steps/s')}</th><th>${tr('실측 경과','Wall time')}</th></tr></thead><tbody>
   ${rows.map(c=>`<tr><td>${+c.atoms}${tr('개','')}</td><td>${number(c.steps)}</td><td>${+c.dt_fs} fs</td><td>${physical(c.dt_fs*c.steps)}</td>
    <td><strong>${fixed(c.mean_s,4)}</strong></td><td>${fixed(c.median_s,4)}</td><td>${fixed(c.p90_s,4)}</td><td>${fixed(c.steps_per_s,3)}</td><td>${fixed(c.measured_wall_s,2)}${tr('초',' s')}</td></tr>`).join('')}</tbody></table></div>
    <div class="baseNote">${esc(d.model)}, ${esc(d.integrator)}, ${esc(d.ensemble)}, ${tr('초기 ','initial ')}${+d.temperature_K} K, ${esc(d.cpu||d.device)}, ${d.threads?+d.threads+tr(' 스레드',' threads'):tr('스레드 수 미기록','Thread count unavailable')}<br>
    ${isEnglish()?`Simulated time and wall time exclude ${+d.cases[0].warmup_steps} warm-up steps. ${extra.check?'The last row is a separate check using the same model. ':''}Times depend on the hardware and other workloads.`:
      `물리 시간과 실제 경과 시간에서 예열 ${+d.cases[0].warmup_steps}스텝을 뺐어요. ${extra.check?'마지막 행은 같은 모델로 한 번 더 측정한 값이에요.':''} 실행 시간은 장비와 다른 작업의 부하에 따라 달라져요.`}</div></section>`;
}
function timingRows(){
  return items().filter(j=>j.meta.t!=null||j.task.task).map(j=>{
    const series=timeline(j), seconds=series.map(x=>x.secs),d=isDiscovery(j);
    return {j,series,average:mean(seconds),first:seconds.length?seconds.reduce((x,y)=>Math.min(x,y),Infinity):null,last:seconds.length?seconds.reduce((x,y)=>Math.max(x,y),-Infinity):null,unit:d?'물질':'폴드'};
  });
}
function timePage(){
  const d=extra.md,c=d?.cases[mdIndex];
  const times=timingRows().sort((a,b)=>(duration(b.j)??-1)-(duration(a.j)??-1));
  const extendedTimes=Object.entries(extra.extended?.tasks||{}).filter(([,t])=>Number.isFinite(t.elapsed_s));
  const max=Math.max(.1,...times.map(x=>duration(x.j)||0),...extendedTimes.map(([,t])=>t.elapsed_s));
  $('speed').innerHTML=`<div class="heading"><div><h1>${tr('실행 시간','Runtime')}</h1></div><button class="btn" id="timeCSV">${tr('시간 CSV ↓','Timing CSV ↓')}</button></div>
    <div id="watch">${liveBlock()}</div>
    ${c?`<section class="card pad calculator"><div class="line"><h2>${tr('MD 시간 계산기','MD time calculator')}</h2><div class="seg">${d.cases.map((a,i)=>`<button data-case="${i}" class="${i===mdIndex?'active':''}">${+a.atoms}${tr('원자',' atoms')}</button>`).join('')}</div></div>
      <div class="inputs"><label>Δt <input type="number" id="dtInput" value="${+(requestedDt??c.dt_fs)}" min="0.000001" step="any"> fs</label>
      <span>×</span><label><input id="stepsInput" type="number" min="1" step="1" value="${+requestedSteps}">${tr(' 스텝',' steps')}</label>
      <div class="seg">${unique([c.steps,1000,10000,100000]).map(n=>`<button data-steps="${+n}">${number(n)}</button>`).join('')}</div>
      <span>${esc(d.model)}, ${sub(c.name)} </span></div>
      <div id="calculated"></div></section>
    ${mdTables()}
    <section class="card pad mdCurve"><div class="line"><h2>${tr('스텝별 경과 시간, ','Time per step, ')}${+c.atoms}${tr('원자, ',' atoms, ')}${number(c.steps)}${tr('스텝',' steps')}${c.steps>2500?tr(' (2,500개 시점 표시)',' (2,500 points shown)'):''}</h2><span class="muted">${tr('평균 ','Mean ')}${fixed(c.mean_s,4)}${tr('초, 주황색 점선',' s, dashed orange line')}</span></div>
    <div class="graph">${traceSVG(c.times_s)}<div class="line muted"><span>${tr('1번째','1')}</span><span>${tr('최소 ','Min ')}${fixed(c.times_s.reduce((a,b)=>Math.min(a,b)),4)}${tr('초 / 최대 ',' s / max ')}${fixed(c.times_s.reduce((a,b)=>Math.max(a,b)),4)}${tr('초',' s')}</span><span>${+c.steps}${tr('번째','')}</span></div></div>
    <p class="muted">${tr('모델 로딩 ','Model load ')}${fixed(d.model_load_s,2)}${tr('초, 최초 힘 계산 ',' s, initial force calculation ')}${fixed(c.initial_force_s,3)}${tr('초, 예열 ',' s, warm-up ')}${+c.warmup_steps}${tr('스텝 ',' steps in ')}${fixed(c.warmup_s,2)}${tr('초, 측정 ',' s, timed run ')}${+c.steps}${tr('스텝 ',' steps in ')}${fixed(c.measured_wall_s,2)}${tr('초',' s')}</p></section>`:
    tr('<div class="card pad">이번에는 MD 속도를 측정하지 않았어요. 다음 평가에서 ‘분자동역학(MD) 계산 속도 측정’을 켜세요. 명령줄에서는 <code>--md-steps 60</code>을 추가하세요.</div>','<div class="card pad">MD speed was not measured. Turn on “Measure MD speed” for the next run or add <code>--md-steps 60</code> on the command line.</div>')}
    <section class="card"><div class="line section"><h2>${tr('과제별 소요 시간','Runtime by task')}</h2><small>${tr('개별 실행 기준','Per run')}</small></div>
    <div class="roll"><table><thead><tr><th>${tr('과제','Task')}</th><th>${tr('전체 경과','Total')}</th><th>${tr('측정 단위','Units')}</th><th>${tr('단위당 평균','Mean per unit')}</th><th>${tr('최소','Min')}</th><th>${tr('최대','Max')}</th><th>${tr('상세','Details')}</th></tr></thead><tbody>
    ${times.map(({j,series,unit,average,first,last})=>`<tr data-job="${ix(j)}" class="pick"><td><b>${esc(taskName(j))}</b></td>
      <td><div class="meter tmeter"><span><i style="width:${100*duration(j)/max}%"></i></span><b>${formatTime(duration(j))}</b></div></td>
      <td>${series.length?series.length+' '+(isEnglish()?(isDiscovery(j)?'material':'fold')+(series.length===1?'':'s'):unit):'—'}</td><td>${formatTime(average)}</td><td>${formatTime(first)}</td><td>${formatTime(last)}</td><td>›</td></tr>`).join('')}
    ${extendedTimes.map(([key,t])=>`<tr><td><b>${discoveryLabels[key]}</b></td>
      <td><div class="meter tmeter"><span><i style="width:${100*t.elapsed_s/max}%"></i></span><b>${formatTime(t.elapsed_s)}</b></div></td>
      <td>${t.n||0}${tr('개','')}</td><td colspan="4">${discStatus(key)}</td></tr>`).join('')}</tbody></table></div>
    <div class="baseNote">${tr('과제별 시간에는 준비 시간도 포함돼요. 폴드는 학습부터 평가까지, 물질은 구조 최적화부터 채점까지 걸린 시간이에요. 병렬 작업은 시간이 겹쳐서 합계와 전체 경과 시간이 다를 수 있어요. MD 물리 시간은 구조 최적화와 학습에 적용하지 않아요.','Task runtimes include setup. Fold timing runs from the start of training to the end of evaluation. Material timing runs from the start of relaxation to scoring. Parallel tasks overlap, so their runtimes do not add up to total elapsed time. Simulated MD time does not apply to relaxation or training.')}</div></section>`;
  $('timeCSV').onclick=timingCSV;
  if(c){$('dtInput').oninput=mdCalc;$('stepsInput').oninput=mdCalc;mdCalc()}
}
function timingCSV(){
  const rows=[['task','model','unit','index','atoms','steps','dt_fs','physical_seconds','seconds_per_step','wall_seconds','source']];
  for(const {j,series,unit} of timingRows()){
    rows.push([taskID(j),modelName(j),'task','','','','','','',duration(j),reportOf(j).status]);
    for(const s of series)rows.push([taskID(j),modelName(j),unit,s.id,'','','','','',s.secs,'measured']);
  }
  for(const data of [extra.md,extra.check])if(data)for(const c of data.cases){
    rows.push(['MD',data.model,'total','',c.atoms,c.steps,c.dt_fs,c.steps*c.dt_fs*1e-15,c.mean_s,c.measured_wall_s,'measured']);
    c.times_s.forEach((sec,i)=>rows.push(['MD',data.model,'step',i+1,c.atoms,1,c.dt_fs,c.dt_fs*1e-15,sec,sec,'measured']));
  }
  for(const [key,t] of Object.entries(extra.extended?.tasks||{}))if(Number.isFinite(t.elapsed_s)){
    rows.push([key,extra.extended.run?.model,'task','','','','','', '',t.elapsed_s,t.status]);
  }
  saveCSV('timing.csv',rows);
}
function paper(){
  const starts=unique(items().map(j=>runStamp(j.meta.created)).filter(Boolean));
  const runInfo=[unique(items().map(modelName)).join(', '),starts.map(t=>t+' KST').join(' / ')];
  const done=mbs().filter(ready),failed=items().filter(j=>!ready(j));
  const sections=['regression','classification'].map(k=>{
    const keys=metricKeys(k),group=done.filter(j=>kind(j)===k);
    if(!group.length)return '';
    const rows=group.map(j=>{
      const r=reportOf(j);
      return `<tr class="pick" data-job="${ix(j)}"><td><b>${esc(taskName(j))}</b><small>${esc(slug(j))}, ${mbReference(j)}</small></td><td>${number(r.n)}</td><td>${esc(mbUnit(j)||'—')}</td>${keys.map(m=>`<td>${fmt(r,m,true)}${rankBadge(r,m)}</td>`).join('')}</tr>`;
    }).join('');
    return `<section class="card reportGroup"><div class="line section"><h2>Matbench ${groupNames[k]}</h2><small>${group.length}${tr('개',group.length===1?' task':' tasks')}, ${esc(unique(group.map(modelName)).join(' / '))}</small></div>
     <div class="roll"><table><thead><tr><th>${tr('과제','Task')}</th><th>${tr('시료 수','Samples')}</th><th>${tr('단위','Unit')}</th>${keys.map(m=>'<th>'+mLabels[m]+'</th>').join('')}</tr></thead><tbody>${rows}</tbody></table></div>
     <div class="baseNote">${k==='regression'?tr('MAE와 최대 오차는 과제별 단위로 표시해요. MAPE는 |기준값| > 10⁻⁵인 시료만 포함한 백분율이에요.','MAE and maximum error use the units of each task. MAPE is a percentage computed only for samples with |reference| > 10⁻⁵.'):tr('ROC AUC는 예측 확률을 그대로 사용해요. 나머지 지표에서는 금속 또는 완전 비정질 형성 확률이 0.5를 초과할 때 1로 분류했어요.','ROC AUC uses the predicted probabilities directly. Other metrics assign class 1 only when the probability of being metallic or fully amorphous exceeds 0.5.')}</div></section>`;
  }).join('');
  $('paper').innerHTML=`<div class="heading"><div><h1>${tr('소재 모델 평가 리포트','Materials model evaluation report')}</h1></div><button id="printReport" class="btn noprint">${tr('인쇄 또는 PDF 저장','Print or save as PDF')}</button></div>
    <div class="card pad paperIntro"><h2>${tr('평가 범위','Benchmarks')}</h2>
    <p ${mbs().length?'':'hidden'}>${tr('Matbench v0.1에서 ','Completed ')}${unique(done.map(taskID)).length}${tr('개 과제를 마쳤어요. 총 ',' Matbench v0.1 tasks. Verified ')}${number(done.reduce((s,j)=>s+reportOf(j).n,0))}${tr('건의 예측과 ',' predictions across ')}${done.length*5}${tr('개 공식 테스트 분할을 확인했어요. 점수는 각 과제의 5개 폴드 평균 ± 모집단 표준편차예요.',' official test splits. Each task shows the mean ± population standard deviation over five folds.')}</p>
    <p>${mbs().length?tr('Matbench는 시료 ID와 기준값을 공식 분할별로 대조한 뒤 예측을 다시 채점해요. ','Matbench verifies sample IDs and reference values against each official split before rescoring predictions. '):''}${wbms().length?tr('Discovery는 선택한 WBM 범위의 구조와 에너지를 집계해요. ','Discovery summarizes structures and energies for the selected WBM scope. '):''}${tr('이 결과는 연구용으로, 공식 리더보드 순위에 반영되지 않아요.','This local evaluation is for research. The results do not establish an official leaderboard rank.')}</p>
    ${failed.length?tr('<p class="bad">최종 집계에서 제외한 과제  ','<p class="bad">Excluded from final scores  ')+failed.map(j=>esc(taskName(j))+' ('+statusNames[reportOf(j).status]+')').join(', ')+'</p>':''}
    </div>${sections}${wbms().map(j=>disco(j,true)).join('')}
    ${extra.md?`<div class="paperBlock">${mdTables()}${mdStatic()}</div>`:''}
    <div class="card pad paperIntro"><h2>${tr('재현 정보','Reproducibility')}</h2>
    ${unique(items().filter(j=>j.meta.checkpoint).map(j=>weightStamp(j))).map(t=>'<p class="stamp">'+t+'</p>').join('')}
    ${items().some(j=>j.raw.some(e=>e.type==='features'))?tr('<p>특징을 고정한 물성 과제의 점수에는 체크포인트와 폴드별 예측기의 성능이 함께 반영돼요. 사전 학습 데이터와 평가 데이터가 겹치는지 따로 확인하세요.</p>','<p>For property tasks using frozen features, the scores reflect the checkpoint and each fold’s predictor together. Check for overlap between pretraining and evaluation data separately.</p>'):''}
    <p>${esc(runInfo.filter(Boolean).join(', '))}</p>
    <p>${esc(unique(items().flatMap(j=>Object.entries(j.meta.versions||{}).map(([k,v])=>k+' '+v))).join(', '))}</p>
    <p>${esc(items().filter(j=>j.task.model==='ExtraTrees').length?tr('기본 예측기는 원소별 원자 비율을 입력으로 받는 ExtraTrees예요. 트리 64개와 난수 시드 42를 사용했어요. ','The baseline fits 64 ExtraTrees using atomic fractions and random seed 42. '):'')}${wbms().length?tr('WBM은 ASE FIRE로 원자와 셀을 최적화했어요. WBM 표본과 전체 평가에는 모델별 수렴 기준을 적용했어요.','WBM relaxes atomic positions and the cell with ASE FIRE. Sample and full WBM runs use model-specific convergence criteria.'):''}</p>
    <p class="muted">Dunn et al., doi.org/10.1038/s41524-020-00406-3<br>J. Riebesell, Matbench Discovery, adapted WBM data, doi.org/10.6084/m9.figshare.22715158.v42, CC BY 4.0</p></div>`;
  $('printReport').onclick=()=>window.print();
}

function exportMetrics(){
  const rows=[['job','model','task','status','scope','n','fold','metric','value','std','unit','duration_s','checkpoint','checkpoint_sha256']];
  for(const j of items()){
    const r=reportOf(j);
    const add=(n,fold,key,v,std)=>rows.push([j.key,modelName(j),taskID(j),r.status,r.scope,n,fold,key,v,std,['mae','rmse','max_error'].includes(key)?r.unit:'',fold==='all'||fold==='mean'?duration(j):'',j.meta.checkpoint,j.meta.checkpoint_sha256]);
    if(!ready(j)){add('','all','','','');continue}
    for(const [k,v] of Object.entries(r.metrics))add(r.n,r.folds?'mean':'all',k,v,r.std?.[k]);
    for(const [k,obj] of Object.entries(r.comparison?.ranks||{}))add(r.n,r.comparison.as_of,k+'_rank',obj.rank,'of '+obj.total);
    for(const [group,values] of Object.entries({...r.discovery,...r.symmetry}))for(const [key,v] of Object.entries(values))
      rows.push([j.key,modelName(j),taskID(j),r.status,r.scope,values.n_structures??(values.TP+values.FP+values.FN+values.TN),group,key,v,'',['MAE','RMSE'].includes(key)?'eV/atom':'','','',j.meta.checkpoint_sha256]);
    for(const f of r.folds||[])for(const [k,v] of Object.entries(f.metrics))add(f.test,f.fold,k,v,'');
  }
  discCSV(rows);
  saveCSV('scores.csv',rows);
}
function predictions(){
  if(!active||!ready(active))return;
  if(isDiscovery(active)){
    const rows=[['id','name','pred_hull_meV_atom','dft_hull_meV_atom','mae_meV_atom','rmsd_normalized','structure_score','converged','evaluations','failure','excluded','e_form_per_atom','unique_prototype']];
    for(const c of active.crystals){
      const a=c.result;
      rows.push([c.id,c.name,a.hull,a.target,a.mae,a.rms,a.auc,a.converged,a.steps??c.frames.length,a.failure,a.excluded,a.formation,a.unique_prototype]);
    }
    saveCSV('wbm_predictions.csv',rows);
  }else{
    const rows=[['task','fold','id','name','y','pred','abs_error']];
    for(const f of active.folds)for(const p of f.points)rows.push([taskID(active),f.fold,p.id,p.name,p.y,p.pred,Math.abs(p.pred-p.y)]);
    saveCSV(taskID(active)+'.csv',rows);
  }
}
function menu(on){$('downloadMenu').hidden=!on;$('exportToggle').setAttribute('aria-expanded',on?'true':'false')}
document.addEventListener('click',e=>{
  if(e.target.closest('#exportToggle')){menu($('downloadMenu').hidden);return}
  menu(false);
  const board=e.target.closest('[data-board]');
  if(board){showBoard(items()[+board.dataset.board],board.dataset.metric);return}
  const focus=e.target.closest('[data-samples]');
  if(focus){openExplorer(+focus.dataset.samples,focus.dataset.outcome);return}
  const target=e.target.closest('[data-view],[data-job],[data-steps],[data-case],[data-kind],[data-run]');
  if(!target)return;
  const x=target.dataset;
  if(x.view){if(x.view==='detail'&&!items().length)return;showView(x.view);if(x.view==='studio'&&studio)getConfig();return}
  if(x.job!=null)choose(+x.job);
  if(x.kind){
    filter=x.kind;for(const b of $('filter').children)b.classList.toggle('active',b.dataset.kind===filter);
    drawTable();
  }
  if(x.case!=null){mdIndex=+x.case;timePage()}
  if(x.steps!=null){$('stepsInput').value=+x.steps;mdCalc()}
  if(x.run!=null)openRun(x.run);
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    if(e.defaultPrevented||document.querySelector('dialog[open]'))return;
    if(!$('downloadMenu').hidden){menu(false);$('exportToggle').focus()}
    else if(!e.target.closest('select,input,textarea'))goBack();
  }
  if(e.key==='Enter'&&e.target.matches('tr[data-job]'))e.target.click();
});
$('viewBack').onclick=$('back').onclick=goBack;
$('sort').onchange=drawTable;
$('csv').onclick=exportMetrics;
$('json').onclick=()=>download('report.json',JSON.stringify({scores:items().map(j=>({...reportOf(j),job:j.key})),extended:extra.extended,md:extra.md,check:extra.check},null,2));
$('dlRef').onclick=()=>download('reference.json',JSON.stringify(extra.card,null,2));
$('dlTiming').onclick=timingCSV;
$('dlRows').onclick=$('points').onclick=predictions;
function printReport(){showView('report');setTimeout(()=>window.print(),80)}
$('print').onclick=printReport;
$('dlHtml').onclick=()=>{
  const a=document.createElement('a');
  a.href=studio?'report?id='+encodeURIComponent(runID):'report.html';
  a.download='report.html';a.click();
};
const studio=!!extra.studio;
let config,runID='',runStatus='',pollNo=0,hasConnection=false;
function showAlert(s,code){
  $('message').hidden=false;
  if(code)$('message').innerHTML=diagnosticCard(code);
  else $('message').textContent=serverMessage(s);
}
async function callAPI(path,payload){
  const options={cache:'no-store',headers:{'X-MatFM':'1'}};
  if(payload){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(payload)}
  const res=await fetch(path,options);
  let obj;
  try{obj=await res.json()}catch(e){throw Error(tr('서버의 응답을 확인하세요. HTTP ','Check the server response. HTTP ')+res.status)}
  if(!res.ok)throw Object.assign(Error(obj.error||'HTTP '+res.status),{issue:obj.issue});
  return obj;
}
async function poll(n){
  if(n!==pollNo)return;
  try{
    const data=await callAPI(studio?'events?id='+encodeURIComponent(runID)+'&after='+offset:'events?'+offset);
    if(n!==pollNo)return;
    const {rows,done,checks}=data;
    if(studio&&data.status){
      runStatus=data.status;
      const row=config?.runs?.find(r=>r.id===runID);
      if(row){
        row.status=data.status;
        if(data.stopping)row.stopping=true;
      }
    }
    if(checks)Object.assign(audits,checks);
    if(data.extra)Object.assign(extra,data.extra);
    if(data.extra?.md&&!data.extra?.measuring)delete extra.measuring;
    liveTime=data.elapsed??rows.at(-1)?.t??now();lastTick=performance.now();
    const old=active;absorb(rows);fetching=!done;hasConnection=true;
    if(data.more){
      if(loading&&data.total_events)$('loading').innerHTML=progressMeter(offset,data.total_events,'');
      setTimeout(()=>poll(n),0);return;
    }
    const initial=loading;
    if(initial)$('loading').replaceChildren();
    loading=false;
    if(done)analysisPanel.finished(data.status);
    if(done)delete extra.measuring;
    if(initial||done||rows.length||extra.measuring||extra.extended||old!==active||!$('loading').hidden)render();else updateStatus();
    if(done){
      $('dlHtml').hidden=data.status==='interrupted'||data.report_available===false;
      if((data.status==='failed'||data.status==='interrupted')&&!extra.md_error&&
          !items().some(j=>reportOf(j).status==='failed'))showAlert('',data.status==='interrupted'?'interrupted':'unknown');
      if(studio)await getConfig();
      return;
    }
  }catch(e){
    if(n!==pollNo)return;
    hasConnection=false;showAlert('',e.issue||'connection');
  }
  setTimeout(()=>poll(n),hasConnection?500:2500);
}
function openRun(id){
  analysisPanel.reset();
  trail.length=0;
  if(view!=='studio')trail.push({view:'studio',y:0});
  flowInitialized=false;runID=id;runStatus='';pollNo++;offset=0;active=null;mdIndex=0;requestedDt=null;requestedSteps=1000;
  viewer?.destroy();viewer=null;resize?.disconnect();resize=null;stageJob=null;
  delete extra.extended;delete extra.md;delete extra.measuring;delete extra.check;delete extra.md_error;delete extra.md_issue;
  for(const k of Object.keys(audits))delete audits[k];
  jobs.clear();resetExplorer();stopPlay();filter='all';pinned=false;follow=true;fetching=true;loading=true;
  $('dlHtml').hidden=true;
  liveTime=0;lastTick=performance.now();
  showWait($('loading'),tr('실행 기록을 불러오는 중','Loading run history'));
  $('sort').value='default';
  Array.from($('filter').children).forEach(b=>b.classList.toggle('active',b.dataset.kind==='all'));
  current=idx=selectedFold=0;query='';mbFilter='';metric='hull';overlayMode=false;showCount=40;
  showView('overview');poll(pollNo);
}
async function start(){
  try{
    if(studio){
      $('studioExit').hidden=!LIVE||!!extra.demo;
      fetching=false;$('studioTab').hidden=false;
      showView('studio');
      await getConfig();loading=false;render();return;
    }
    if(LIVE){poll(0);return}
    let data=$('events').textContent;
    if(data.startsWith('gz:')){
      const raw=atob(data.slice(3)),buf=new Uint8Array(raw.length);
      for(let i=0;i<raw.length;i++)buf[i]=raw.charCodeAt(i);
      if(!window.DecompressionStream)throw Error(tr('최신 Chrome, Firefox 또는 Safari에서 열어 주세요.','Open this report in a recent version of Chrome, Firefox or Safari.'));
      data=await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
    }
    absorb(JSON.parse(data));loading=false;configureOffline();render();
  }catch(e){$('loading').textContent=tr('리포트를 열지 못했어요. ','Could not open the report. ')+serverMessage(e.message); console.error(e)}
}
setInterval(()=>{
  for(const timer of document.querySelectorAll('[data-wait-since]')){
    const sec=Math.floor((performance.now()-Number(timer.dataset.waitSince))/1000);
    if(sec>0)timer.textContent=number(sec)+tr('초 경과',' s elapsed');
  }
  if(!fetching||loading)return;
  if(view==='overview'){$('monitor').innerHTML=liveBlock()}
  if(view==='time'&&$('watch'))$('watch').innerHTML=liveBlock();
  document.querySelectorAll('[data-duration]').forEach(td=>{
    const j=items()[+td.dataset.duration];if(j)td.textContent=formatTime(duration(j));
  });
},1000);
start();
