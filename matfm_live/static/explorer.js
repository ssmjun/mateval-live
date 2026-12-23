// Material diagnostics. A row belongs to exactly one job, fold and sample ID.
// Formula searches never coalesce samples from different benchmark tasks.
(() => {
  'use strict';
  const size = 30;
  const filters = [
    ['all','전체 시료','같은 시료도 태스크별로 따로 집계합니다'],
    ['correctMB','분류 일치','모델의 분류가 실험 또는 계산 기준과 같은 시료'],
    ['wrongMB','분류 불일치','모델의 분류가 실험 또는 계산 기준과 다른 시료'],
    ['large','큰 회귀 오차','태스크별 절대 오차 상위 5%'],
    ['unrelaxed','힘 미수렴','최종 최대 힘이 수렴 기준을 충족하지 못한 물질'],
    ['unmatched','구조 매칭 실패','예측 구조와 DFT 구조를 짝짓지 못한 물질']
  ];
  const labels = {...Object.fromEntries(filters.map(([id,title])=>[id,title])),
    ...wbmLabels,correct:'판정 일치',wrong:'판정 불일치'};
  const outcomes = ['tp','tn','fp','fn'];
  const wbmFilters = new Set(['correct','wrong', ...Object.keys(wbmLabels)]);
  // Missing or excluded predictions are not genuine TN/FN model decisions.
  // Keep these separate even if the benchmark assigns a default class for scoring.
  const totals = () => ({done:0,tp:0,tn:0,fp:0,fn:0,correct:0,wrong:0,failed:0,unscored:0,excluded:0});
  function addWBM(counts,key){
    counts.done++;
    counts[key]++;
    if(key==='tp'||key==='tn')counts.correct++;
    if(key==='fp'||key==='fn')counts.wrong++;
  }
  const tallyCache = new WeakMap();
  window.wbmTally = j => {
    let tally=tallyCache.get(j);
    if(!tally){tally=totals();tallyCache.set(j,tally)}
    while(j.crystals[tally.done]?.result)addWBM(tally,wbmOutcome(j.crystals[tally.done].result));
    return tally;
  };
  // In the overview these controls jump to filtered results. In the explorer
  // they filter in place, respecting both the search string and task selection.
  function outcomePanel(counts,compat,jobIndex){
    const here=jobIndex==null;
    const attr=key=>here?`data-mx-filter="${key}" aria-pressed="${mode===key}"`:
      `data-samples="${jobIndex}" data-outcome="${key}"`;
    const chip=key=>`<button type="button" ${attr(key)} class="wbmChip ${key}">${labels[key]} <b>${number(counts[key])}</b></button>`;
    const card=key=>{
      const correct=key==='tp'||key==='tn';
      const target=key==='tp'||key==='fn'?'안정':'불안정';
      const prediction=key==='tp'||key==='fp'?'안정':'불안정';
      return `<button type="button" ${attr(key)} class="${correct?'hit':'miss'}"
          title="DFT ${target}, 모델 예측 ${prediction} (${key.toUpperCase()})">
        <span>${wbmLabels[key]}</span><b>${number(counts[key])}</b>
      </button>`;
    };
    const extras=['failed','excluded','unscored'].filter(key=>counts[key]||(here&&mode===key));
    const showDecisions=counts.correct+counts.wrong>0||(here&&['correct','wrong',...outcomes].includes(mode));
    const notes=[];
    if(showDecisions)notes.push(esc(hullRule));
    if(compat&&(counts.failed||counts.excluded))notes.push('표본 및 전체 채점에서 누락과 이상치는 분류 점수에만 불안정 예측으로 반영합니다. 판정 일치 및 불일치 건수에서는 제외합니다.');
    if(counts.unscored)notes.push('비교 가능한 ΔE가 없는 시료는 안정성을 평가하지 않습니다.');
    return `<section class="wbmOutcomes noprint" aria-label="WBM 안정성 판정 비교">
      <div class="wbmGroups"><h3>WBM 안정성 판정 비교</h3>${showDecisions?chip('correct')+chip('wrong'):''}${extras.map(chip).join('')}</div>
      ${notes.length?'<small class="wbmNote">'+notes.join(' ')+'</small>':''}
      ${showDecisions?'<div class="wbmSegments">'+outcomes.map(card).join('')+'</div>':''}
    </section>`;
  }
  function usesOfficialEnergy(j){
    return ['sample','full'].includes(j.task.scope)&&
      (reportOf(j).energy_compatible??['mp2020','mp_raw'].includes(j.crystals[0]?.energy_convention));
  }
  // Keep the overview actionable without duplicating the full analyzer.
  window.wbmSummary = j => {
    const counts=wbmTally(j);
    if(!counts.done||reportOf(j).status==='invalid')return '';
    const link=(key,title=labels[key])=>`<button data-samples="${ix(j)}" data-outcome="${key}"><span>${title}</span><b>${number(counts[key])}<span aria-hidden="true">›</span></b></button>`;
    const group=(key,a,b)=>`<div class="outcomeGroup ${key}">${link(key)}${link(a)}${link(b)}</div>`;
    const extras=['failed','excluded','unscored'].filter(key=>counts[key]);
    const decisions=counts.correct+counts.wrong;
    return `<div class="outcomeSummary">
      ${decisions?group('wrong','fp','fn')+group('correct','tp','tn'):''}
      ${extras.length?'<div class="outcomeExtras">'+extras.map(k=>link(k)).join('')+'</div>':''}
      ${!decisions&&counts.unscored?'<button class="btn" data-samples="'+ix(j)+'">물질별 구조 보기 ›</button>':''}
    </div>`;
  };
  window.wbmOutcomeLinks = j => {
    const tally=wbmTally(j);
    return !tally.done||reportOf(j).status==='invalid'?'':outcomePanel(tally,usesOfficialEnergy(j),ix(j));
  };
  let cache, signature, previousOptions, page, mode, rows, searchTimer;
  const normalize = text => String(text ?? '').normalize('NFKC').trim().toLowerCase();

  function reset() {
    clearTimeout(searchTimer);
    cache = new WeakMap();
    previousOptions = signature = null;
    page = 0;
    mode = 'all';
    rows = [];
    if ($('explorer')) $('explorer').replaceChildren();
  }

  // Retain references to the raw records and sort a small index for each job.
  // Frame updates alone do not trigger sorting of hundreds of thousands of rows.
  function index(job) {
    const disc = isDiscovery(job);
    const count = disc ? wbmTally(job).done : job.folds.length;
    const prior = cache.get(job);
    if (prior?.count === count) return prior.list;
    const list = disc && prior ? prior.list : [];
    const group = kind(job);
    const unit = disc ? 'meV/atom' : group === 'classification' ? 'probability' : job.task.unit;
    function record(point, fold, value, predicted, pos) {
      const result = point.result;
      const segment = disc ? wbmOutcome(result) : '';
      const outcome = disc ? (outcomes.includes(segment)?segment.toUpperCase():'') :
        group === 'regression' || predicted == null ? '' :
        predicted > .5 ? (value ? 'TP' : 'FP') : (value ? 'FN' : 'TN');
      const error = predicted == null || (disc&&!outcome) ? null : Math.abs(predicted - value);
      list.push({
        job, group, unit, point, pos, fold, value, predicted, error, outcome, segment,
        wrong: outcome === 'FP' || outcome === 'FN', large: false,
        unrelaxed: disc && result.converged===false,
        unmatched: disc && !result.failure && result.rms == null
      });
    }
    if (disc) {
      for(let i=list.length;i<count;i++){
        const c=job.crystals[i];
        record(c, null, c.result.target, c.result.hull, i);
      }
    } else {
      for (const f of job.folds) for (const p of f.points) record(p,f.fold,p.y,p.pred,null);
    }
    list.sort((a,b) => (b.error ?? -1) - (a.error ?? -1));
    if (group === 'regression' && list.length) {
      const cutoff = list[Math.ceil(list.length * .05)-1].error;
      for (const r of list) r.large = r.error > 0 && r.error >= cutoff;
    }
    cache.set(job,{count,list});
    return list;
  }

  function mount() {
    $('explorer').innerHTML = `
      <div class="heading"><div><h1>물질별 분석</h1></div>
      <button class="btn" id="mxExport">필터 결과 CSV ↓</button></div>
      <div class="card mxPanel">
        <div class="mxControls" id="mxControls">
          <label>태스크와 모델<select id="mxTask"></select></label>
          <label>화학식 또는 시료 ID<input type="search" id="mxFind" class="search" placeholder="예) Fe2O3, wbm-4-26499"></label>
          <label id="mxOrderLabel">표시 순서<select id="mxOrder"><option value="alternate">태스크별로 번갈아 보기</option><option value="group">태스크별로 모아 보기</option></select></label>
          <button class="btn" id="mxClear">초기화</button>
        </div>
        <div id="mxFilters">
          <div id="mxCounts"></div>
          <div id="mxStability"></div>
        </div>
        <div id="mxWarning" hidden></div>
      </div>
      <div class="card mxPanel">
        <div class="line section">
          <h2 id="mxTotal" aria-live="polite"></h2>
          <span id="mxScore"></span>
        </div>
        <div class="roll" id="mxScroll">
          <table><thead><tr><th>물질과 시료 ID</th><th>판정과 오차 방향</th>
            <th id="mxReference">기준값</th><th id="mxPrediction">모델 예측</th><th title="태스크별로 큰 오차부터 표시">절대 오차 ↓</th><th>태스크와 모델</th><th>태스크 성능</th><th>폴드</th><th></th></tr></thead>
          <tbody id="mxResults"></tbody></table>
        </div>
        <div class="line mxPager" id="mxPager"><small id="mxRange"></small>
          <div class="flex"><button class="btn" id="mxPrev">이전</button>
            <span id="mxPage"></span><button class="btn" id="mxNext">다음</button>
          </div>
        </div>
        <details class="baseNote"><summary>판정 기준</summary>
          <p id="mxHull">힘 미수렴은 최종 최대 힘이 기준을 충족하지 못했다는 뜻입니다. 구조 매칭 실패는 DFT 구조와 모델 구조 사이의 원자 대응을 찾지 못한 경우입니다. 두 항목은 안정성 판정과 별도로 집계합니다.</p>
          <p id="mxLarge">태스크마다 절대 오차가 가장 큰 상위 5%를 표시합니다. 기준값과 같은 오차는 포함하고 오차가 0인 시료는 제외합니다.</p>
          <p id="mxClass">금속 또는 완전 비정질 형성 확률이 0.5를 초과하면 해당 분류(1)를 부여합니다. 절대 오차는 기준 분류(0 또는 1)와 예측 확률의 차이입니다. ROC AUC에는 확률을 그대로 사용합니다.</p>
        </details>
      </div>`;
    $('mxTask').onchange = $('mxOrder').onchange = () => apply(true);
    $('mxFind').oninput = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => apply(true),130);
    };
    $('mxFilters').onclick = event => {
      const button = event.target.closest('[data-mx-filter]');
      if (button) {
        mode = button.dataset.mxFilter===mode?'all':button.dataset.mxFilter;
        apply(true);
        $('mxFilters').querySelector(`[data-mx-filter="${mode}"]`)?.focus({preventScroll:true});
      }
    };
    $('mxClear').onclick = () => {
      mode='all'; $('mxFind').value=''; $('mxOrder').value='alternate'; $('mxTask').value='';
      apply(true);
    };
    $('mxExport').onclick = exportRows;
    for (const [id,delta] of [['mxPrev',-1],['mxNext',1]]) {
      $(id).onclick = () => {
        page += delta;
        draw();
        $('mxTotal').scrollIntoView({block:'start'});
      };
    }
    $('mxResults').onclick = event => {
      const tr = event.target.closest('[data-mx-row]');
      if (tr) drill(rows[+tr.dataset.mxRow]);
    };
    $('mxResults').onkeydown = event => {
      if (event.key === 'Enter') event.target.closest('[data-mx-row]')?.click();
    };
  }

  function render() {
    if (!$('mxTask')) mount();
    const jobs = items();
    const state = JSON.stringify(jobs.map(j => [
      j.key, taskID(j), modelName(j), j.meta.checkpoint, j.meta.created, reportOf(j).status, j.folds.length,
      wbmTally(j).done
    ]));
    if (state === signature) return;
    signature = state;
    const menu = taskRunLabels(jobs,j=>j.meta.checkpoint||modelName(j))
      .map((label,i)=>`<option value="${i}">${esc(label)}</option>`).join('');
    if (menu !== previousOptions) {
      const selected = $('mxTask').value;
      $('mxTask').innerHTML = '<option value="">전체 태스크</option>'+menu;
      $('mxTask').value = selected;
      previousOptions = menu;
    }
    apply(false);
  }

  function apply(resetPage) {
    clearTimeout(searchTimer);
    if (resetPage) page = 0;
    const q = normalize($('mxFind').value);
    const selected = $('mxTask').value;
    const jobs = items().filter((j,i) => selected==='' || +selected===i);
    $('mxOrderLabel').hidden=jobs.length<2;
    $('mxControls').classList.toggle('oneTask',jobs.length<2);
    const counts = {...totals(),all:0,large:0,unrelaxed:0,unmatched:0,correctMB:0,wrongMB:0};
    const kinds = new Set(jobs.map(kind));
    const disc = kinds.has('discovery');
    const onlyWBM=disc&&kinds.size===1;
    $('mxReference').textContent=onlyWBM?'DFT ΔE':jobs.length===1?mbReference(jobs[0]):'비교 기준';
    $('mxPrediction').textContent=onlyWBM?'모델 ΔE':'모델 예측';
    $('mxHull').hidden=!disc;
    $('mxLarge').hidden=!kinds.has('regression');
    $('mxClass').hidden=!kinds.has('classification');
    $('mxScroll').classList.toggle('oneTask',jobs.length===1);
    $('mxScroll').classList.toggle('wbmOnly',onlyWBM);
    $('mxScore').innerHTML=jobs.length===1?taskScore(jobs[0]):'';
    const visible = filters.filter(([id])=>id==='all'||(id==='large'?kinds.has('regression'):
      id.endsWith('MB')?kinds.has('classification'):disc));
    if(!visible.some(([id])=>mode===id)&&!(disc&&wbmFilters.has(mode)))mode='all';
    const groups = [], warnings = [];
    for (const job of jobs) {
      const status = reportOf(job).status;
      if (status !== 'complete') warnings.push(taskName(job)+' ('+(statusNames[status] || status)+')');
      if (['invalid','skipped','queued'].includes(status)) continue;
      const group = [];
      for (const r of index(job)) {
        if (q && !normalize(r.point.name).includes(q) && !normalize(r.point.id).includes(q)) continue;
        counts.all++;
        const bucket = r.outcome ? (r.wrong?'wrong':'correct')+(r.segment?'':'MB') : null;
        if (r.segment) addWBM(counts,r.segment);
        else if (bucket) counts[bucket]++;
        if (r.large) counts.large++;
        if (r.unrelaxed) counts.unrelaxed++;
        if (r.unmatched) counts.unmatched++;
        if (mode==='all' || mode===bucket || mode===r.segment ||
            (mode==='large'&&r.large) || (mode==='unrelaxed'&&r.unrelaxed) ||
            (mode==='unmatched'&&r.unmatched)) group.push(r);
      }
      if (group.length) groups.push(group);
    }
    $('mxWarning').hidden = !warnings.length;
    $('mxWarning').textContent = '채점이 끝난 시료만 표시합니다. '+warnings.join(' / ');
    // Round-robin by rank produces a cross-task overview without comparing units.
    rows = [];
    if (groups.length===1) {
      rows=groups[0];
    } else if ($('mxOrder').value === 'group') {
      for (const g of groups) for (const r of g) rows.push(r);
    } else {
      const queues = groups.slice();
      for (let rank=0; queues.length; rank++) {
        for (let i=0;i<queues.length;) {
          const g = queues[i];
          rows.push(g[rank]);
          if (rank+1===g.length) queues.splice(i,1); else i++;
        }
      }
    }
    $('mxCounts').innerHTML=visible.map(([id,title,caption])=>
      `<button type="button" data-mx-filter="${id}" aria-pressed="${mode===id}" title="${caption}">
        <span>${title}</span> <b>${number(counts[id])}</b></button>`).join('');
    $('mxStability').innerHTML=disc&&(counts.done||wbmFilters.has(mode))?
      outcomePanel(counts,jobs.some(usesOfficialEnergy)):'';
    $('mxTotal').textContent = labels[mode]+' '+number(rows.length)+'건';
    $('mxExport').disabled = rows.length===0;
    draw();
  }

  function drill(row) {
    if (!row) return;
    choose(ix(row.job),row.pos);
    if (row.group!=='discovery') {
      pickFold(row.fold);
      $('query').value = query = String(row.point.id);
      fillRows();
      $('errors').scrollIntoView({block:'center'});
    }
  }

  function diagnosis(r) {
    if (r.group==='regression') {
      const ref=mbReference(r.job);
      const sign = r.predicted===r.value ? ref+'과 일치' : ref+(r.predicted>r.value ? '보다 높음' : '보다 낮음');
      return pill(sign,r.large?'warn':'neutral')+(r.large?' <small>절대 오차 상위 5%</small>':'');
    }
    if (r.group==='classification') {
      if(!r.outcome)return pill('예측 없음','neutral');
      return pill((r.wrong?'분류 불일치':'분류 일치')+' ('+r.outcome+')',r.wrong?'warn':'');
    }
    const result=r.point.result;
    const items = [wbmBadge(result)];
    if (r.unrelaxed) items.push(pill('힘 미수렴','warn'));
    if(result.failure){
      if(result.converged===true)items.push(pill('힘 수렴','neutral'));
      return items.join(' ')+'<small>'+esc(result.failure)+'</small>';
    }
    if (r.unmatched) items.push(pill('구조 매칭 실패','warn'));
    return items.join(' ')+`<small>구조 점수 ${fixed(result.auc)}&emsp;최대 힘 ${fixed(result.fmax??r.point.frames.at(-1)?.fmax)}&nbsp;eV/Å</small>`;
  }

  function taskScore(job) {
    const report = reportOf(job);
    if (!ready(job)) return pill('잠정','blue');
    const values = report.metrics;
    if (isDiscovery(job)) {
      if(!report.energy_compatible)return 'RMSD AUC '+fixed(values.rmsd_auc,3);
      return 'F1 '+fixed(values.f1,3)+'<small>RMSD AUC '+fixed(values.rmsd_auc,3)+'</small>';
    }
    if (kind(job)==='classification') return 'ROC AUC '+fixed(values.rocauc,4);
    return 'MAE '+fixed(values.mae,4)+'<small>'+esc(mbUnit(job))+'</small>';
  }

  function draw() {
    const totalPages = Math.max(1,Math.ceil(rows.length/size));
    page = Math.max(0,Math.min(page,totalPages-1));
    const start = page*size, end = Math.min(start+size,rows.length);
    $('mxResults').innerHTML = rows.slice(start,end).map((r,i) => {
      const j=r.job, cls=r.group==='classification', disc=r.group==='discovery';
      const unit=disc?'meV/atom':esc(mbUnit(j));
      const ref=disc?'DFT ΔE':mbReference(j);
      const value=disc?signed(r.value):cls?esc(mbClass(j,r.value)):fixed(r.value,4);
      const caption=disc?'DFT '+hullName(r.value)+', '+unit:cls?ref+' ('+Number(r.value)+')':ref+', '+unit;
      const prediction=disc?(r.outcome?signed(r.predicted):'—'):
        cls?(r.outcome?esc(mbClass(j,r.predicted>.5)):'—'):fixed(r.predicted,4);
      const detail=disc?(r.outcome?'모델 '+hullName(r.predicted)+', '+unit:''):
        cls?esc(mbProbability(j)+' '+mbDisplayProbability(r.predicted)):unit;
      return `<tr tabindex="0" class="pick" data-mx-row="${start+i}">
        <td><b>${sub(r.point.name)}</b><small>${esc(r.point.id)}</small></td>
        <td>${diagnosis(r)}</td>
        <td>${value}<small>${caption}</small></td>
        <td>${prediction}<small>${detail}</small></td>
        <td class="${r.large||r.wrong?'bad':''}"><b>${fixed(r.error,4)}</b></td>
        <td>${esc(taskName(j))}<small>#${ix(j)+1} ${esc(j.meta.checkpoint || modelName(j))}</small></td>
        <td>${taskScore(j)}</td>
        <td>${r.fold==null?'—':+r.fold}</td><td aria-hidden="true">›</td></tr>`;
    }).join('') || '<tr><td class="mxEmpty" colspan="9">조건에 맞는 시료가 없습니다. 검색어와 필터, 평가 진행 상태를 확인하세요.</td></tr>';
    $('mxPage').textContent = number(page+1)+' / '+number(totalPages);
    $('mxPager').hidden=totalPages===1;
    $('mxRange').textContent = rows.length ? number(start+1)+'–'+number(end)+' / '+number(rows.length)+'건' : '0건';
    $('mxPrev').disabled = !page;
    $('mxNext').disabled = page+1>=totalPages;
  }

  function exportRows() {
    // Use bounded string chunks so the full benchmark does not create a second
    // in-memory 400k-row table. Preserve raw numbers and source status in CSV.
    const encoder = new TextEncoder();
    const parts = ['\ufeffjob,task,model,checkpoint,checkpoint_sha256,status,task_metric,task_score,fold,id,formula,target,pred,unit,abs_error,outcome,large_regression_error,converged,structure_matched,rmsd,structure_score,fmax_eV_per_A,wbm_segment,failure,steps\r\n'];
    let chunk = '';
    const contexts = new Map();
    for (const r of rows) {
      const j=r.job;
      if (!contexts.has(j)) {
        const report=reportOf(j);
        const metric = ready(j) ? report.primary : '';
        contexts.set(j,[j.key,taskID(j),modelName(j),j.meta.checkpoint,j.meta.checkpoint_sha256,
          report.status,metric,report.metrics[metric]].map(csvEscape).join(','));
      }
      const p=r.point, c=p.result;
      chunk += contexts.get(j)+','+[r.fold,p.id,p.name,r.value,r.predicted,r.unit,r.error,r.outcome,
        r.group==='regression'?r.large:'',c?.converged,c&&!c.failure?c.rms!=null:'',c?.rms,c?.auc,
        c?.fmax??p.frames?.at(-1)?.fmax,r.segment,c?.failure,c?.steps??p.frames?.length].map(csvEscape).join(',')+'\r\n';
      if (chunk.length>=524288) { parts.push(encoder.encode(chunk)); chunk=''; }
    }
    parts.push(chunk);
    download('materials_'+mode+'.csv',new Blob(parts,{type:'text/csv;charset=utf-8'}),'text/csv;charset=utf-8');
  }

  window.resetExplorer = reset;
  window.inspectSample = (job,id,fold) => {
    drill(index(job).find(row => String(row.point.id)===id &&
      (isDiscovery(job)||String(row.fold)===fold)));
  };
  window.renderExplorer = render;
  window.openExplorer = (jobIndex,filter='all') => {
    showView('explorer');
    $('mxTask').value = items()[jobIndex] ? String(jobIndex) : '';
    mode=Object.hasOwn(labels,filter)?filter:'all'; $('mxFind').value='';
    apply(true);
  };
  reset();
})();
