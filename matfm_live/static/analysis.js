// Keep the live estimate separate from the completed-run analysis. Never send
// forecasts, local display preferences or interim predictions to the score API.
'use strict';
const analysisPanel=(()=>{
  const root=$('analysisPanel'),toggle=$('analysisToggle'),body=$('analysisBody');
  const picker=$('analysisTask'),modes=$('analysisModes'),live=$('forecastPanel');
  const prefs=new Map();
  let job,mode='weak',status='',revision=0,pair=null,forecastJob;
  let renderedEnglish, comparisonRequest;
  const currentTask=()=>taskID(job);
  const goalsFor=task=>{
    if(!prefs.has(task)){
      let saved;
      try{saved=JSON.parse(localStorage.getItem('mateval.analysis.'+task))}catch{}
      prefs.set(task,saved&&typeof saved==='object'&&!Array.isArray(saved)?saved:{});
    }
    return prefs.get(task);
  };
  function save(task){
    try{localStorage.setItem('mateval.analysis.'+task,JSON.stringify(goalsFor(task)));return true}
    catch{return false}
  }
  const maeGoal=()=>{
    const x=goalsFor('WBM').mae;
    return Number.isFinite(x)&&x>=0?x:null;
  };
  const canCompare=()=>studio&&!extra.demo&&!fetching&&status==='complete';
  const definitions=j=>isDiscovery(j)?
    [['mae',tr('MAE (meV/atom 이하)','Maximum MAE (meV/atom)')],['f1',tr('F1 (이상)','Minimum F1'),1],['convergence',tr('힘 수렴률 (% 이상)','Minimum force convergence (%)'),100]]:
    kind(j)==='classification'?[['rocauc',tr('ROC AUC (이상)','Minimum ROC AUC'),1],['f1',tr('F1 (이상)','Minimum F1'),1]]:
      [['mae',tr('MAE ('+mbUnit(j)+' 이하)','Maximum MAE ('+mbUnit(j)+')')]];

  function renderGoals(){
    const task=currentTask(),goals=goalsFor(task),metrics=reportOf(job).metrics;
    const controls=definitions(job).map(([k,label,max])=>{
      const goal=goals[k],raw=metrics[k],value=k==='convergence'?raw*100:raw;
      const valid=Number.isFinite(goal)&&goal>=0&&(max==null||goal<=max);
      const ok=k==='mae'?value<=goal:value>=goal;
      const result=!Number.isFinite(raw)?tr('미평가','Not evaluated'):metricVal(k,raw)+
        (valid?' '+pill(ok?tr('달성','Met'):tr('미달','Missed'),ok?'':'warn'):'');
      return `<label>${esc(label)}<input type="number" step="any" min="0" ${max?'max="'+max+'"':''}
        name="${k}" value="${valid?goal:''}" placeholder="${tr('미설정','Not set')}"><span>${result}</span></label>`;
    });
    body.innerHTML=`<form class="goalForm" id="saveGoals">${controls.join('')}
      <button class="btn primary" type="submit">${tr('저장','Save')}</button></form>
      <p class="muted">${tr('목표는 같은 브라우저와 주소에서 과제별로 적용돼요. 목표를 지우려면 값을 비우고 저장하세요.','To clear a goal, leave it blank and save. Goals apply per task in this browser at this address.')}</p>
      <p role="status" id="goalStatus"></p>`;
    $('saveGoals').onsubmit=e=>{
      e.preventDefault();
      for(const [k] of definitions(job)){
        const field=e.currentTarget.elements.namedItem(k);
        if(field.value==='')delete goals[k];
        else goals[k]=field.valueAsNumber;
      }
      const stored=save(task);
      renderGoals();
      $('goalStatus').textContent=stored?tr('목표를 저장했어요.','Goals saved.'):tr('브라우저에 저장할 수 없어 이 화면에서만 적용했어요.','Goals apply to this page only. Browser storage is unavailable.');
      if(isDiscovery(job))overview();
    };
  }

  function updateForecast(){
    const running=fetching&&wbms().find(j=>reportOf(j).status==='running');
    const data=running&&forecastSummary(running,maeGoal());
    live.hidden=!data;
    if(!data)return;
    if(running!==forecastJob){
      forecastJob=running;
      $('forecastForm').elements.namedItem('mae').value=maeGoal()??'';
    }
    $('forecastLine').textContent=[data.summary,data.warning].filter(Boolean).join('　');
    $('forecastLine').classList.toggle('hasWarning',!!data.warning);
    $('forecastNote').textContent=data.detail||tr('평가가 끝나면 최종 점수를 볼 수 있어요.','Final scores will appear when the run ends.');
    $('forecastForm').hidden=!data.detail;
  }
  $('forecastForm').onsubmit=e=>{
    e.preventDefault();
    const field=e.currentTarget.elements.namedItem('mae');
    if(field.value==='')delete goalsFor('WBM').mae;
    else goalsFor('WBM').mae=field.valueAsNumber;
    save('WBM');updateForecast();
  };

  function runName(id){
    const row=config?.runs?.find(r=>r.id===id);
    if(!row)return id;
    const {title,date}=historyLabel(row);
    return [title,date].filter(Boolean).join(', ')+' ('+id.slice(-6)+')';
  }
  const option=(key,label)=>'<option value="'+esc(key)+'">'+esc(label)+'</option>';
  const boardFor=j=>isDiscovery(j)?localBoard(j):null;
  const lower=k=>['mae','rmse','elapsed_s'].includes(k);

  function scoreTable(metrics,unit){
    const rows=Object.entries(metrics).map(([k,{baseline,current,delta}])=>{
      const label=({elapsed_s:tr('시간 (초) ↓','Runtime (s) ↓'),rmse:'RMSE ↓'})[k]||mLabels[k]||k;
      const suffix=(k==='mae'||k==='rmse')&&unit?' ('+esc(unit)+')':'';
      const better=delta!==0&&(lower(k)?delta<0:delta>0);
      const text=k==='convergence'?fixed(delta*100,2)+'%p':metricVal(k,delta);
      const diff=delta!==0&&parseFloat(text)===0?
        (k==='convergence'?(100*delta).toExponential(2)+'%p':delta.toExponential(2)):text;
      return `<tr><td>${esc(label)}${suffix}</td><td>${metricVal(k,baseline)}</td><td>${metricVal(k,current)}</td>
        <td class="${delta===0?'':better?'gain':'loss'}">${delta>0?'+':''}${diff} ${delta===0?tr('동일','Unchanged'):better?tr('개선','Improved'):tr('악화','Worse')}</td></tr>`;
    });
    return `<div class="roll"><table aria-label="${tr('모델별 지표 비교','Model comparison')}"><thead><tr><th>${tr('지표','Metric')}</th><th>${tr('기준','Baseline')}</th><th>${tr('현재','Current')}</th><th>${tr('변화','Change')}</th>
      </tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
  }
  function showPublic(board,model){
    // These rows are already scored on the same sample or the unique-prototype
    // leaderboard. Do not substitute full WBM scores or invent per-ID changes.
    const mine=board.rows.find(x=>x.current),metrics={};
    for(const {key} of board.metrics){
      const baseline=model[key],current=mine[key];
      if(Number.isFinite(baseline)&&Number.isFinite(current)){
        metrics[key==='score'?'f1':key]={baseline,current,delta:current-baseline};
      }
    }
    return `<p class="muted">${esc(board.caption)} (${esc(board.date)}${tr(' 기준)',')')} ${tr('공개 모델마다 최적화 조건이 다를 수 있어 집계 점수만 비교해요.','Public models may use different relaxation settings, so only aggregate scores are compared.')}</p>`+
      (Object.keys(metrics).length?scoreTable(metrics,'meV/atom'):tr('비교할 공통 지표가 없어요.','No shared metrics.'));
  }

  function framePair(id){
    const c=job.crystals.find(c=>c.id===id),f=c?.frames.at(-1),b=pair?.structures?.[id];
    if(!b||!f||!b.xyz||!f.xyz||!c.symbols.length)return null;
    return [b,{...f,symbols:c.symbols}];
  }
  function showStructures(id){
    const frames=framePair(id);
    if(!frames)return;
    const dialog=$('pairDialog');
    $('pairTitle').textContent=tr(id+'의 최종 구조','Final structures for '+id);
    dialog.showModal();
    const camera={},material={frames};
    const viewers=['baselineFrame','currentFrame'].map((name,i)=>{
      const v=crystalViewer($(name),camera);v.draw(frames[i],frames[i].symbols,material);return v;
    });
    dialog.onclose=()=>viewers.forEach(v=>v.destroy());
  }
  function changes(data){
    const labels={regressed:tr('새로 틀린 시료','Newly incorrect'),fixed:tr('새로 맞힌 시료','Newly correct'),worsened:tr('오차 증가','Larger error'),improved:tr('오차 감소','Smaller error')};
    const cls=kind(job)==='classification';
    const format=x=>isDiscovery(job)?signed(x):fixed(x,4);
    const cases=Object.keys(labels).filter(k=>data[k]).map(k=>{
      const rows=data.examples[k].map(row=>{
        const id=esc(row.id);
        const inspect=`<button class="jump" data-inspect="${id}" data-fold="${esc(row.fold)}">${id}</button>`;
        const structure=isDiscovery(job)&&framePair(row.id)?` <button class="jump" data-pair="${id}">${tr('구조 비교','Compare structures')}</button>`:'';
        return `<tr><td>${inspect}${structure}</td><td>${format(row.target)}</td><td>${format(row.baseline)}</td><td>${format(row.current)}</td></tr>`;
      });
      return `<details><summary>${labels[k]} ${number(data[k])}${tr('개','')}</summary>
        <div class="roll"><table><thead><tr><th>${tr('시료','Sample')}</th><th>${isDiscovery(job)?'DFT':tr('정답','Reference')}</th><th>${tr('기준','Baseline')}</th><th>${tr('현재','Current')}</th></tr></thead>
        <tbody>${rows.join('')}</tbody></table></div></details>`;
    });
    return cases.length?`<div class="analysisCases">${cases.join('')}</div>
      <p class="muted">${tr('항목별로 절대 오차 변화가 큰 시료를 최대 5개씩 보여요.','Each group shows up to five samples with the largest changes in absolute error.')} ${cls?tr('분류 모델의 예측값은 양성일 확률이에요.','Classification predictions are positive-class probabilities.'):tr('값은 '+esc(data.unit)+' 단위로 표시해요.','Values are in '+esc(data.unit)+'.')}
      ${tr('시료 ID를 누르면 이번 실행의 상세 결과가 열려요.','Select a sample ID for details from this run.')}</p>`:'<p>'+tr('유효한 시료의 판정과 절대 오차에 변화가 없어요.','No changes in decisions or absolute errors for valid samples.')+'</p>';
  }

  function renderComparison(restore){
    const task=currentTask(),board=boardFor(job),goals=goalsFor(task);
    const options=new Map(),pub=new Map(),local=canCompare();
    if(local){
      options.set('previous',tr('같은 평가 조건의 직전 실행','Previous run under the same conditions'));
      options.set('best',tr('이전 최고 기록','Previous best')+' ('+(kind(job)==='classification'?'ROC AUC':'MAE')+')');
      for(const r of config.runs){
        if(r.status!=='complete'||r.id===runID)continue;
        if(isDiscovery(job)?r.suite==='matbench':r.suite==='discovery'||r.tasks?.length&&!r.tasks.includes(task))continue;
        options.set(r.id,runName(r.id));
      }
    }
    for(const row of board?.rows||[])if(!row.current){
      const id='public:'+(row.key||row.name);
      pub.set(id,row);options.set(id,row.name+tr(' (공개 모델)',' (public model)'));
    }
    if(!options.size){
      body.textContent=tr('같은 조건으로 평가를 두 번 마치면 Studio에서 비교할 수 있어요.','Complete two runs under the same conditions to compare them in Studio.');
      return;
    }
    const pin=goals.pin;
    body.innerHTML=`<div class="analysisTools"><label>${tr('비교 기준','Baseline')}
      <select id="baselineChoice">${Array.from(options,([id,label])=>option(id,label)).join('')}</select></label>
      <button class="btn" id="pinChoice" hidden>${tr('기준 고정','Pin baseline')}</button>
      ${local?'<button class="jump" id="pinCurrent">'+tr('현재 실행을 기준으로 고정','Pin current run as baseline')+'</button>':''}
      <button class="jump" id="unpinChoice" ${pin?'':'hidden'}>${tr('고정 해제','Unpin')}</button></div>
      <div id="pairReport" role="status"></div>`;
    const select=$('baselineChoice'),report=$('pairReport'),pinButton=$('pinChoice');
    const setPin=id=>{
      goals.pin=id;
      const stored=save(task);
      $('unpinChoice').hidden=false;
      if(!stored)$('unpinChoice').textContent=tr('이 화면에서만 고정한 기준 해제','Unpin this page’s baseline');
    };
    if(local){
      $('pinCurrent').hidden=pin===runID;
      $('pinCurrent').onclick=()=>{setPin(runID);renderComparison()};
    }
    const lock=id=>{
      pinButton.hidden=false;
      pinButton.textContent=goals.pin===id?tr('기준 고정됨','Baseline pinned'):tr('이 기준 고정','Pin baseline');
      pinButton.disabled=goals.pin===id;
      pinButton.onclick=()=>{
        setPin(id);lock(id);
        if(local)$('pinCurrent').hidden=false;
      };
    };
    $('unpinChoice').onclick=()=>{delete goals.pin;save(task);renderComparison()};
    async function compare(previous){
      const token=++revision,baseline=select.value,current=runID;
      pair=null;comparisonRequest=null;pinButton.hidden=true;
      if(fetching||!ready(job))return;
      if(pub.has(baseline)){
        report.innerHTML=showPublic(board,pub.get(baseline));
        lock(baseline);return;
      }
      if(!canCompare())return;
      if((baseline==='previous'||baseline==='best')&&
          !config.runs.some(r=>r.id!==current&&r.status==='complete')){
        report.textContent=tr('비교할 이전 기록이 없어요. 이번 실행을 다음 평가의 비교 기준으로 고정해 보세요.','No earlier runs to compare. Pin this run as the baseline for your next evaluation.');
        return;
      }
      report.textContent=tr('두 실행의 물질과 평가 조건이 같은지 확인하고 있어요.','Checking that materials and evaluation conditions match…');
      try{
        // Reuse the same verified result or pending request when changing languages.
        comparisonRequest=previous?.request||callAPI('compare',{current,baseline,task});
        const result=await comparisonRequest;
        if(token!==revision||current!==runID||!canCompare())return;
        if(result.current_id!==current||result.task!==task)throw Error(tr('실행 기록이 바뀌었어요. 다시 선택하세요.','The run history changed. Select a run again.'));
        pair=result;
        const missing=result.missing?tr(', 두 실행에서 모두 예측이 누락된 시료 '+number(result.missing)+'개',', missing in both runs ('+number(result.missing)+')'):'';
        report.innerHTML=`<p><b>${esc(runName(result.baseline_id))}</b>${tr(' 기준',' as baseline')}<br>${tr('두 실행에서 모두 예측이 유효한 시료 '+number(result.paired)+'개','Valid predictions in both runs ('+number(result.paired)+')')}${missing}</p>`+
          scoreTable(result.metrics,result.unit)+changes(result);
        lock(result.baseline_id);
        if(previous?.expanded)report.querySelectorAll('details').forEach((el,i)=>{el.open=!!previous.expanded[i]});
      }catch(e){
        if(token===revision)report.textContent=serverMessage(e.message);
      }
    }
    select.onchange=()=>compare();
    if(restore&&options.has(restore.baseline)){
      select.value=restore.baseline;
      compare(restore);
    }else if(pin&&!options.has(pin)){
      select.selectedIndex=-1;
      report.textContent=pin===runID?tr('이번 실행이 비교 기준으로 고정돼 있어요. 다른 기록을 선택하세요.','This run is the pinned baseline. Select another run.'):tr('고정한 기준을 사용할 수 없어요. 다른 기준을 선택하세요.','The pinned baseline is unavailable. Choose another baseline.');
    }else{
      if(pin)select.value=pin;
      compare();
    }
  }

  function renderMode(restore){
    renderedEnglish=isEnglish();
    revision++;pair=null;comparisonRequest=null;
    for(const b of modes.children){
      const selected=b.dataset.mode===mode;
      b.classList.toggle('active',selected);b.setAttribute('aria-pressed',String(selected));
    }
    if(mode==='pair')renderComparison(restore);
    else if(mode==='goals')renderGoals();
    else{
      const analysis=weaknessAnalysis(job);
      body.innerHTML=analysis?`<h3>${esc(analysis.summary)}</h3>${analysis.html}`:'';
    }
  }
  function reset(){
    revision++;status='';mode='weak';job=pair=forecastJob=comparisonRequest=null;
    root.hidden=live.hidden=toggle.hidden=true;live.open=false;
    toggle.setAttribute('aria-expanded','false');body.replaceChildren();
    if($('pairDialog').open)$('pairDialog').close();
  }
  function chooseTask(){
    job=items()[+picker.value];
    const pairButton=modes.querySelector('[data-mode="pair"]');
    pairButton.hidden=!canCompare()&&!boardFor(job);
    if(pairButton.hidden&&mode==='pair')mode='weak';
    renderMode();
  }
  toggle.onclick=()=>{
    if(fetching)return;
    root.hidden=!root.hidden;
    toggle.setAttribute('aria-expanded',String(!root.hidden));
    if(root.hidden){revision++;return}
    updateTaskOptions();
    chooseTask();
  };
  function updateTaskOptions(){
    const list=items().filter(ready).sort((a,b)=>Number(isDiscovery(b))-Number(isDiscovery(a)));
    picker.innerHTML=list.map(j=>option(ix(j),taskName(j))).join('');
    picker.hidden=list.length===1;
    picker.value=String(ix(list.includes(job)?job:list[0]));
  }
  picker.onchange=chooseTask;
  modes.onclick=e=>{
    const next=e.target.closest('[data-mode]')?.dataset.mode;
    if(next&&next!==mode){mode=next;renderMode()}
  };
  body.onclick=e=>{
    const button=e.target.closest('[data-inspect],[data-pair]');
    if(!button||fetching)return;
    const {inspect,fold,pair:id}=button.dataset;
    if(inspect!=null)inspectSample(job,inspect,fold);
    if(id!=null)showStructures(id);
  };
  function update(){
    toggle.hidden=fetching||!items().some(ready);
    if(toggle.hidden)root.hidden=true;
    if(!root.hidden&&job&&renderedEnglish!==isEnglish()){
      updateTaskOptions();
      // Replacing localized content must not discard unsubmitted targets or a
      // temporary baseline that differs from the pinned one.
      const drafts=mode==='goals'?definitions(job).map(([key])=>[key,$('saveGoals').elements.namedItem(key).value]):[];
      const comparison=mode==='pair'?{
        baseline:$('baselineChoice')?.value, request:comparisonRequest,
        expanded:Array.from(body.querySelectorAll('details'),el=>el.open)
      }:null;
      renderMode(comparison);
      for(const [key,value] of drafts)$('saveGoals').elements.namedItem(key).value=value;
    }
    updateForecast();
  }
  return {update,reset,maeGoal,finished:value=>{status=value}};
})();
