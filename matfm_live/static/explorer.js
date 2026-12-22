// Material diagnostics. A row belongs to exactly one job, fold and sample ID.
// Formula searches never coalesce samples from different benchmark tasks.
(() => {
  'use strict';
  const size = 30;
  const filters = [
    ['all','전체 시료','같은 시료도 태스크별로 따로 집계합니다'],
    ['correctMB','분류 정답','Matbench에서 맞힌 시료'],
    ['wrongMB','분류 오판','Matbench에서 잘못 분류한 시료'],
    ['large','큰 회귀 오차','태스크별 절대 오차 상위 5%'],
    ['unrelaxed','힘 미수렴','최종 최대 힘이 수렴 기준을 충족하지 못한 물질'],
    ['unmatched','구조 매칭 실패','예측 구조와 DFT 구조를 짝짓지 못한 물질']
  ];
  const labels = {...Object.fromEntries(filters.map(([id,title])=>[id,title])),
    ...wbmLabels,correct:'맞힌 물질',wrong:'틀린 물질'};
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
    const notice=compat&&(counts.failed||counts.excluded)?
      '계산에 실패했거나 이상치가 나온 물질은 아래 네 유형에서 제외합니다. 분류 점수를 계산할 때는 불안정으로 예측한 것으로 봅니다.':
      counts.unscored&&!(counts.correct+counts.wrong)?
      '에너지 기준을 확인할 수 없어 구조와 수렴 여부만 표시합니다.':'';
    return `<section class="wbmOutcomes noprint" aria-label="WBM 안정성 예측">
      <div class="wbmGroups"><h3>WBM 안정성 예측</h3>${chip('correct')}${chip('wrong')}${extras.map(chip).join('')}</div>
      ${notice?'<small class="wbmNote">'+notice+'</small>':''}
      <div class="wbmSegments">${outcomes.map(card).join('')}</div>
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
        unrelaxed: disc && !result.failure && result.converged===false,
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
          <table><thead><tr><th>물질과 시료 ID</th><th>진단</th>
            <th>정답</th><th>예측</th><th title="태스크별로 큰 오차부터 표시">절대 오차 ↓</th><th>태스크와 모델</th><th>태스크 성능</th><th>폴드</th><th></th></tr></thead>
          <tbody id="mxResults"></tbody></table>
        </div>
        <div class="line mxPager" id="mxPager"><small id="mxRange"></small>
          <div class="flex"><button class="btn" id="mxPrev">이전</button>
            <span id="mxPage"></span><button class="btn" id="mxNext">다음</button>
          </div>
        </div>
        <details class="baseNote"><summary>판정 기준</summary>
          <p id="mxHull">WBM에서는 DFT 기준선(hull) 대비 에너지가 0&nbsp;meV/atom 이하면 안정으로 분류합니다.</p>
          <p id="mxLarge">태스크마다 절대 오차가 가장 큰 상위 5%를 표시합니다. 기준값과 같은 오차는 포함하고 오차가 0인 시료는 제외합니다.</p>
          <p id="mxClass">예측 확률이 0.5를 넘으면 양성으로 분류합니다. 오차는 정답과 예측 확률 차이의 절댓값입니다.</p>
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
    $('mxHull').hidden=!disc;
    $('mxLarge').hidden=!kinds.has('regression');
    $('mxClass').hidden=!kinds.has('classification');
    $('mxScroll').classList.toggle('oneTask',jobs.length===1);
    $('mxScroll').classList.toggle('wbmOnly',disc&&kinds.size===1);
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
    $('mxStability').innerHTML=disc?outcomePanel(counts,jobs.some(usesOfficialEnergy)):'';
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
      const sign = r.predicted===r.value ? '일치' : r.predicted>r.value ? '과대 예측' : '과소 예측';
      return pill(sign,r.large?'warn':'neutral')+(r.large?' <small>상위 5%</small>':'');
    }
    if (r.group==='classification') {
      const label = {FP:'음성을 양성으로 예측 (FP)',FN:'양성을 음성으로 예측 (FN)',TP:'양성을 맞힘 (TP)',TN:'음성을 맞힘 (TN)'};
      return pill(label[r.outcome],r.wrong?'warn':'');
    }
    const result=r.point.result;
    const items = [wbmBadge(result)];
    if(result.failure)return items[0]+'<small>'+esc(result.failure)+'</small>';
    if (r.unrelaxed) items.push(pill('미수렴','warn'));
    if (r.unmatched) items.push(pill('매칭 실패','warn'));
    return items.join(' ')+`<small>구조 점수 ${fixed(result.auc)}&emsp;최대 힘 ${fixed(result.fmax??r.point.frames.at(-1)?.fmax)}&nbsp;eV/Å</small>`;
  }

  function taskScore(job) {
    const report = reportOf(job);
    if (!ready(job)) return pill('잠정','blue');
    const values = report.metrics;
    if (isDiscovery(job)) {
      return 'F1 '+fixed(values.f1,3)+'<small>RMSD AUC '+fixed(values.rmsd_auc,3)+'</small>';
    }
    if (kind(job)==='classification') return 'ROC AUC '+fixed(values.rocauc,4);
    return 'MAE '+fixed(values.mae,4)+'<small>'+esc(report.unit==='unitless'?'무차원':report.unit)+'</small>';
  }

  function draw() {
    const totalPages = Math.max(1,Math.ceil(rows.length/size));
    page = Math.max(0,Math.min(page,totalPages-1));
    const start = page*size, end = Math.min(start+size,rows.length);
    $('mxResults').innerHTML = rows.slice(start,end).map((r,i) => {
      const j=r.job, cls=r.group==='classification', disc=r.group==='discovery';
      const unit=cls?'양성 확률':r.unit==='unitless'?'무차원':r.unit;
      const caption=cls?(r.value?'양성':'음성'):disc?hullName(r.value):'';
      return `<tr tabindex="0" class="pick" data-mx-row="${start+i}">
        <td><b>${sub(r.point.name)}</b><small>${esc(r.point.id)}</small></td>
        <td>${diagnosis(r)}</td>
        <td>${fixed(r.value,cls?0:4)}<small>${caption}</small></td>
        <td>${fixed(r.predicted,4)}<small>${disc?hullName(r.predicted)+' ':''}${esc(unit)}</small></td>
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
  window.renderExplorer = render;
  window.openExplorer = (jobIndex,filter='all') => {
    showView('explorer');
    $('mxTask').value = items()[jobIndex] ? String(jobIndex) : '';
    mode=Object.hasOwn(labels,filter)?filter:'all'; $('mxFind').value='';
    apply(true);
  };
  reset();
})();
