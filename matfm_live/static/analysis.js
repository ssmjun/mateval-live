// Keep the live estimate separate from the completed-run analysis. Never send
// forecasts, local display preferences or interim predictions to the score API.
'use strict';
const analysisPanel=(()=>{
  const root=$('analysisPanel'),toggle=$('analysisToggle'),body=$('analysisBody');
  const picker=$('analysisTask'),modes=$('analysisModes'),live=$('forecastPanel');
  const prefs=new Map();
  let job,mode='weak',status='',revision=0,pair=null,forecastJob;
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
    [['mae','MAE (meV/atom 이하)'],['f1','F1 (이상)',1],['convergence','힘 수렴률 (% 이상)',100]]:
    kind(j)==='classification'?[['rocauc','ROC AUC (이상)',1],['f1','F1 (이상)',1]]:
      [['mae','MAE ('+mbUnit(j)+' 이하)']];

  function renderGoals(){
    const task=currentTask(),goals=goalsFor(task),metrics=reportOf(job).metrics;
    const controls=definitions(job).map(([k,label,max])=>{
      const goal=goals[k],raw=metrics[k],value=k==='convergence'?raw*100:raw;
      const valid=Number.isFinite(goal)&&goal>=0&&(max==null||goal<=max);
      const ok=k==='mae'?value<=goal:value>=goal;
      const result=!Number.isFinite(raw)?'미평가':metricVal(k,raw)+
        (valid?' '+pill(ok?'달성':'미달',ok?'':'warn'):'');
      return `<label>${esc(label)}<input type="number" step="any" min="0" ${max?'max="'+max+'"':''}
        name="${k}" value="${valid?goal:''}" placeholder="미설정"><span>${result}</span></label>`;
    });
    body.innerHTML=`<form class="goalForm" id="saveGoals">${controls.join('')}
      <button class="btn primary" type="submit">저장</button></form>
      <p class="muted">빈칸으로 저장하면 해당 목표가 해제돼요. 목표는 이 브라우저의 같은 주소에서 과제별로 적용돼요.</p>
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
      $('goalStatus').textContent=stored?'목표를 저장했어요.':'이 화면에서만 적용했어요. 브라우저 저장소를 사용할 수 없습니다.';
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
    $('forecastLine').textContent=[data.summary,data.warning].filter(Boolean).join(' · ');
    $('forecastLine').classList.toggle('hasWarning',!!data.warning);
    $('forecastNote').textContent=data.detail||'최종 점수는 평가가 끝난 뒤 확인하세요.';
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
    return [title,date,id.slice(-6)].filter(Boolean).join(' · ');
  }
  const option=(key,label)=>'<option value="'+esc(key)+'">'+esc(label)+'</option>';
  const boardFor=j=>isDiscovery(j)?localBoard(j):null;
  const lower=k=>['mae','rmse','elapsed_s'].includes(k);

  function scoreTable(metrics,unit){
    const rows=Object.entries(metrics).map(([k,{baseline,current,delta}])=>{
      const label=({elapsed_s:'시간 (초) ↓',rmse:'RMSE ↓'})[k]||mLabels[k]||k;
      const suffix=(k==='mae'||k==='rmse')&&unit?' ('+esc(unit)+')':'';
      const better=delta!==0&&(lower(k)?delta<0:delta>0);
      const text=k==='convergence'?fixed(delta*100,2)+'%p':metricVal(k,delta);
      const diff=delta!==0&&parseFloat(text)===0?
        (k==='convergence'?(100*delta).toExponential(2)+'%p':delta.toExponential(2)):text;
      return `<tr><td>${esc(label)}${suffix}</td><td>${metricVal(k,baseline)}</td><td>${metricVal(k,current)}</td>
        <td class="${delta===0?'':better?'gain':'loss'}">${delta>0?'+':''}${diff} ${delta===0?'동일':better?'개선':'악화'}</td></tr>`;
    });
    return `<div class="roll"><table aria-label="모델별 지표 비교"><thead><tr><th>지표</th><th>기준</th><th>현재</th><th>변화</th>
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
    return `<p class="muted">${esc(board.caption)} · ${esc(board.date)} 기준. 공개 모델의 최적화 조건은 다를 수 있어요. 집계 점수만 비교합니다.</p>`+
      (Object.keys(metrics).length?scoreTable(metrics,'meV/atom'):'공통 지표가 없습니다.');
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
    $('pairTitle').textContent=id+' · 최종 구조';
    dialog.showModal();
    const viewers=['baselineFrame','currentFrame'].map((name,i)=>{
      const v=crystalViewer($(name));v.draw(frames[i]);return v;
    });
    dialog.onclose=()=>viewers.forEach(v=>v.destroy());
  }
  function changes(data){
    const labels={regressed:'새로 틀린 시료',fixed:'새로 맞힌 시료',worsened:'오차 증가',improved:'오차 감소'};
    const cls=kind(job)==='classification';
    const format=x=>isDiscovery(job)?signed(x):fixed(x,4);
    const cases=Object.keys(labels).filter(k=>data[k]).map(k=>{
      const rows=data.examples[k].map(row=>{
        const id=esc(row.id);
        const inspect=`<button class="jump" data-inspect="${id}" data-fold="${esc(row.fold)}">${id}</button>`;
        const structure=isDiscovery(job)&&framePair(row.id)?` <button class="jump" data-pair="${id}">구조 비교</button>`:'';
        return `<tr><td>${inspect}${structure}</td><td>${format(row.target)}</td><td>${format(row.baseline)}</td><td>${format(row.current)}</td></tr>`;
      });
      return `<details><summary>${labels[k]} ${number(data[k])}개</summary>
        <div class="roll"><table><thead><tr><th>시료</th><th>${isDiscovery(job)?'DFT':'정답'}</th><th>기준</th><th>현재</th></tr></thead>
        <tbody>${rows.join('')}</tbody></table></div></details>`;
    });
    return cases.length?`<div class="analysisCases">${cases.join('')}</div>
      <p class="muted">절대 오차 변화가 큰 순서로 각 5개까지 표시해요. ${cls?'분류 예측은 양성 확률입니다.':'단위는 '+esc(data.unit)+'입니다.'}
      시료를 누르면 현재 실행의 상세 결과가 열립니다.</p>`:'<p>유효한 시료의 판정과 절대 오차에 변화가 없어요.</p>';
  }

  function renderComparison(){
    const task=currentTask(),board=boardFor(job),goals=goalsFor(task);
    const options=new Map(),pub=new Map(),local=canCompare();
    if(local){
      options.set('previous','직전 실행 · 같은 평가 조건');
      options.set('best','이전 최고 기록 · '+(kind(job)==='classification'?'ROC AUC':'MAE'));
      for(const r of config.runs){
        if(r.status!=='complete'||r.id===runID)continue;
        if(isDiscovery(job)?r.suite==='matbench':r.suite==='discovery'||r.tasks?.length&&!r.tasks.includes(task))continue;
        options.set(r.id,runName(r.id));
      }
    }
    for(const row of board?.rows||[])if(!row.current){
      const id='public:'+(row.key||row.name);
      pub.set(id,row);options.set(id,'공개 · '+row.name);
    }
    if(!options.size){
      body.textContent='같은 조건의 완료 기록이 두 개 있으면 Studio에서 비교할 수 있어요.';
      return;
    }
    const pin=goals.pin;
    body.innerHTML=`<div class="analysisTools"><label>비교 기준
      <select id="baselineChoice">${Array.from(options,([id,label])=>option(id,label)).join('')}</select></label>
      <button class="btn" id="pinChoice" hidden>기준 고정</button>
      ${local?'<button class="jump" id="pinCurrent">현재 실행을 기준으로 고정</button>':''}
      <button class="jump" id="unpinChoice" ${pin?'':'hidden'}>고정 해제</button></div>
      <div id="pairReport" role="status"></div>`;
    const select=$('baselineChoice'),report=$('pairReport'),pinButton=$('pinChoice');
    const setPin=id=>{
      goals.pin=id;
      const stored=save(task);
      $('unpinChoice').hidden=false;
      if(!stored)$('unpinChoice').textContent='이 화면에서만 고정됨 · 해제';
    };
    if(local){
      $('pinCurrent').hidden=pin===runID;
      $('pinCurrent').onclick=()=>{setPin(runID);renderComparison()};
    }
    const lock=id=>{
      pinButton.hidden=false;
      pinButton.textContent=goals.pin===id?'기준 고정됨':'이 기준 고정';
      pinButton.disabled=goals.pin===id;
      pinButton.onclick=()=>{
        setPin(id);lock(id);
        if(local)$('pinCurrent').hidden=false;
      };
    };
    $('unpinChoice').onclick=()=>{delete goals.pin;save(task);renderComparison()};
    async function compare(){
      const token=++revision,baseline=select.value,current=runID;
      pair=null;pinButton.hidden=true;
      if(fetching||!ready(job))return;
      if(pub.has(baseline)){
        report.innerHTML=showPublic(board,pub.get(baseline));
        lock(baseline);return;
      }
      if(!canCompare())return;
      if((baseline==='previous'||baseline==='best')&&
          !config.runs.some(r=>r.id!==current&&r.status==='complete')){
        report.textContent='아직 비교할 실행이 없어요. 현재 실행을 기준으로 고정하고 다음 평가를 마친 뒤 비교해 보세요.';
        return;
      }
      report.textContent='같은 물질과 평가 조건인지 확인하고 있어요…';
      try{
        const result=await callAPI('compare',{current,baseline,task});
        if(token!==revision||current!==runID||!canCompare())return;
        if(result.current_id!==current||result.task!==task)throw Error('실행 기록이 바뀌었습니다. 다시 선택하세요.');
        pair=result;
        const missing=result.missing?' · 공통 누락 '+number(result.missing)+'개':'';
        report.innerHTML=`<p><b>${esc(runName(result.baseline_id))}</b> 기준 · 공통 유효 시료 ${number(result.paired)}개${missing}</p>`+
          scoreTable(result.metrics,result.unit)+changes(result);
        lock(result.baseline_id);
      }catch(e){
        if(token===revision)report.textContent=e.message;
      }
    }
    select.onchange=compare;
    if(pin&&!options.has(pin)){
      select.selectedIndex=-1;
      report.textContent=pin===runID?'현재 실행이 고정한 기준입니다. 다른 기록을 선택하세요.':'고정한 기준을 사용할 수 없어요. 다른 기준을 선택하세요.';
    }else{
      if(pin)select.value=pin;
      compare();
    }
  }

  function renderMode(){
    revision++;pair=null;
    for(const b of modes.children){
      const selected=b.dataset.mode===mode;
      b.classList.toggle('active',selected);b.setAttribute('aria-pressed',String(selected));
    }
    if(mode==='pair')renderComparison();
    else if(mode==='goals')renderGoals();
    else{
      const analysis=weaknessAnalysis(job);
      body.innerHTML=analysis?`<h3>${esc(analysis.summary)}</h3>${analysis.html}`:'';
    }
  }
  function reset(){
    revision++;status='';mode='weak';job=pair=forecastJob=null;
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
    const list=items().filter(ready).sort((a,b)=>Number(isDiscovery(b))-Number(isDiscovery(a)));
    picker.innerHTML=list.map(j=>option(ix(j),taskName(j))).join('');
    picker.hidden=list.length===1;
    picker.value=String(ix(list.includes(job)?job:list[0]));
    chooseTask();
  };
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
    updateForecast();
  }
  return {update,reset,maeGoal,finished:value=>{status=value}};
})();
