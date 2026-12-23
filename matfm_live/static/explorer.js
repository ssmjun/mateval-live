// Material diagnostics. A row belongs to exactly one job, fold and sample ID.
// Formula searches never coalesce samples from different benchmark tasks.
(() => {
  'use strict';
  const size = 30;
  let filters, labels, mountedEnglish;
  onLanguageChange(() => {
    filters = [
      ['all',tr('전체 시료','All samples'),tr('같은 시료도 과제별로 따로 집계해요','Samples count separately for each task.')],
      ['correctMB',tr('분류 일치','Correct class'),tr('모델의 분류가 실험 또는 계산 기준과 같은 시료','The model matches the measured or calculated class.')],
      ['wrongMB',tr('분류 불일치','Wrong class'),tr('모델의 분류가 실험 또는 계산 기준과 다른 시료','The model disagrees with the measured or calculated class.')],
      ['large',tr('큰 회귀 오차','Large regression errors'),tr('과제별 절대 오차 상위 5%','Top 5% by absolute error within each task')],
      ['unrelaxed',tr('힘 미수렴','Forces unconverged'),tr('최종 최대 힘이 수렴 기준을 충족하지 못한 물질','The final maximum force does not meet the convergence criterion.')],
      ['unmatched',structureUnavailableLabel,structureUnavailableNote]
    ];
    labels = {...Object.fromEntries(filters.map(([id,title])=>[id,title])),
      ...wbmLabels,correct:tr('판정 일치','Decision match'),wrong:tr('판정 불일치','Decision mismatch')};
  });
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
    if(!tally){tally={...totals(),matched:0,aucSum:0};tallyCache.set(j,tally)}
    while(j.crystals[tally.done]?.result){
      const result=j.crystals[tally.done].result;
      addWBM(tally,wbmOutcome(result));
      if(!result.failure&&Number.isFinite(result.rms)&&Number.isFinite(result.auc)){
        tally.matched++;
        tally.aucSum+=result.auc;
      }
    }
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
      return `<button type="button" ${attr(key)} class="${correct?'hit':'miss'}"
          title="${wbmLabels[key]} (${key.toUpperCase()})">
        <span>${wbmLabels[key]}</span><b>${number(counts[key])}</b>
      </button>`;
    };
    const extras=['failed','excluded','unscored'].filter(key=>counts[key]||(here&&mode===key));
    const showDecisions=counts.correct+counts.wrong>0||(here&&['correct','wrong',...outcomes].includes(mode));
    const notes=[];
    if(compat&&(counts.failed||counts.excluded))notes.push(tr('누락값과 이상치는 분류 점수에서만 불안정으로 처리해요. 판정 일치와 불일치 건수에서는 빼요.','In sample and full runs, missing predictions and outliers count as unstable for classification scores only. Match and mismatch counts exclude them.'));
    if(counts.unscored)notes.push(tr('ΔE를 비교할 수 없는 시료는 안정성을 평가하지 않아요.','Stability requires comparable ΔE values.'));
    return `<section class="wbmOutcomes noprint" aria-label="${tr('WBM 안정성 판정 비교','WBM stability decisions')}">
      <div class="wbmGroups"><h3>${tr('WBM 안정성 판정 비교','WBM stability decisions')}</h3>${showDecisions?chip('correct')+chip('wrong'):''}${extras.map(chip).join('')}</div>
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
    </div>`;
  };
  window.wbmOutcomeLinks = j => {
    const tally=wbmTally(j);
    return !tally.done||reportOf(j).status==='invalid'?'':outcomePanel(tally,usesOfficialEnergy(j),ix(j));
  };
  let cache, signature, previousOptions, page, mode, rows, searchTimer;
  const sortColumns = {value:'mxReference', predicted:'mxPrediction', error:'mxError'};
  let sortKey, ascending;
  function resetSort(){
    sortKey='error';
    ascending=false;
  }
  function sortValue(row){
    // The prediction cell is blank for failed or excluded WBM predictions.
    if(sortKey==='predicted'&&row.group==='discovery'&&!row.outcome)return null;
    return row[sortKey];
  }
  function compareRows(a,b){
    const x=sortValue(a), y=sortValue(b);
    if(!Number.isFinite(x))return Number.isFinite(y)?1:0;
    if(!Number.isFinite(y))return -1;
    return ascending?x-y:y-x;
  }
  const nextAscending=key=>sortKey===key?!ascending:key!=='error';
  function sortHeaders(reference,prediction){
    const titles={value:reference,predicted:prediction,error:tr('절대 오차','Absolute error')};
    for(const [key,id] of Object.entries(sortColumns)){
      const active=key===sortKey, header=$(id+'Header'), button=$(id);
      const arrow=active?(ascending?'↑':'↓'):'↕';
      if(active)header.setAttribute('aria-sort',ascending?'ascending':'descending');
      else header.removeAttribute('aria-sort');
      button.innerHTML=esc(titles[key])+' <span aria-hidden="true">'+arrow+'</span>';
      button.title=nextAscending(key)?tr('과제별로 작은 값부터 정렬','Sort lowest first within each task'):
        tr('과제별로 큰 값부터 정렬','Sort highest first within each task');
      button.setAttribute('aria-label',titles[key]+', '+button.title);
    }
  }

  const normalize = text => String(text ?? '').normalize('NFKC').trim().toLowerCase();

  function reset() {
    clearTimeout(searchTimer);
    cache = new WeakMap();
    previousOptions = signature = null;
    mountedEnglish = undefined;
    page = 0;
    resetSort();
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
        unmatched: disc && structureUnavailable(result)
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
    mountedEnglish = isEnglish();
    $('explorer').innerHTML = `
      <div class="heading"><div><h1>${tr('물질별 분석','Materials')}</h1></div>
      <button class="btn" id="mxExport">${tr('필터 결과 CSV','Filtered CSV')} ↓</button></div>
      <div id="mxScore"></div>
      <div class="card mxPanel">
        <div class="mxControls" id="mxControls">
          <label>${tr('과제별 실행 기록','Run history by task')}<select id="mxTask"></select></label>
          <label>${tr('화학식 또는 시료 ID','Formula or sample ID')}<input type="search" id="mxFind" class="search" placeholder="${tr('예) Fe2O3, wbm-4-26499','e.g. Fe2O3, wbm-4-26499')}"></label>
          <label id="mxOrderLabel">${tr('표시 순서','Display order')}<select id="mxOrder"><option value="alternate">${tr('과제별로 번갈아 보기','Alternate tasks')}</option><option value="group">${tr('과제별로 모아 보기','Group by task')}</option></select></label>
          <button class="btn" id="mxClear">${tr('초기화','Reset')}</button>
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
          <p id="mxStructureNote" hidden><b>${structureUnavailableLabel}</b>　${structureUnavailableNote}</p>
        </div>
        <div class="roll" id="mxScroll">
          <table><thead><tr><th>${tr('물질과 시료 ID','Material and ID')}</th><th>${tr('판정과 오차 방향','Decision and error direction')}</th>
            ${Object.entries(sortColumns).map(([key,id])=>
              `<th scope="col" id="${id}Header"><button type="button" id="${id}" data-mx-sort="${key}"></button></th>`).join('')}
            <th>${tr('과제별 실행 기록','Run history by task')}</th><th>${tr('과제 성능','Task score')}</th><th>${tr('폴드','Fold')}</th><th></th></tr></thead>
          <tbody id="mxResults"></tbody></table>
        </div>
        <div class="line mxPager" id="mxPager"><small id="mxRange"></small>
          <div class="flex"><button class="btn" id="mxPrev">${tr('이전','Previous')}</button>
            <span id="mxPage"></span><button class="btn" id="mxNext">${tr('다음','Next')}</button>
          </div>
        </div>
        <details class="baseNote"><summary>${tr('판정 기준','How to read the results')}</summary>
          <p id="mxRule">${esc(hullRule)}</p>
          <p id="mxHull">${tr('최종 최대 힘이 수렴 기준을 충족하지 못하면 ‘힘 미수렴’으로 표시해요. 구조를 비교할 수 있어도 원자 위치 차이가 크면 구조 점수는 0점이에요.','Forces are unconverged when the final maximum force misses the threshold. A large difference in atomic positions can also give a score of 0 even when the structures could be compared.')}</p>
          <p id="mxLarge">${tr('과제별로 절대 오차가 큰 상위 5%를 보여 줘요. 동점은 포함하고 오차가 0인 시료는 제외해요.','Large errors are the top 5% by absolute error within each task. Ties at the cutoff are included. Zero errors are excluded.')}</p>
          <p id="mxClass">${tr('금속 또는 완전 비정질 형성 확률이 0.5를 초과하면 1로 분류해요. 절대 오차는 기준값(0 또는 1)과 예측 확률의 차이예요. ROC AUC는 예측 확률로 계산해요.','A probability above 0.5 predicts class 1 (metal or fully amorphous). Absolute error is the distance between the reference class (0 or 1) and the predicted probability. ROC AUC uses the original probabilities.')}</p>
        </details>
      </div>`;
    for(const [key,id] of Object.entries(sortColumns)){
      $(id).onclick=()=>{
        ascending=nextAscending(key);
        sortKey=key;
        apply(true);
        $('mxScroll').scrollTop=0;
      };
    }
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
      resetSort();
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
      const row = event.target.closest('[data-mx-row]');
      if (row) drill(rows[+row.dataset.mxRow]);
    };
    $('mxResults').onkeydown = event => {
      if (event.key === 'Enter') event.target.closest('[data-mx-row]')?.click();
    };
  }

  function render() {
    // Rebuild the localized controls once per switch. Keep the data index,
    // search, ordering, filters and current page across remounts.
    let saved;
    if (mountedEnglish !== isEnglish()) {
      if (mountedEnglish !== undefined) {
        saved = {task:$('mxTask').value, query:$('mxFind').value, order:$('mxOrder').value,
          scroll:$('mxScroll').scrollLeft, notes:$('explorer').querySelector('details').open};
      }
      mount();
      signature = previousOptions = null;
      if (saved) {
        $('mxFind').value = saved.query;
        $('mxOrder').value = saved.order;
        $('explorer').querySelector('details').open = saved.notes;
      }
    }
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
      const selected = saved?.task ?? $('mxTask').value;
      $('mxTask').innerHTML = '<option value="">'+tr('전체 과제','All tasks')+'</option>'+menu;
      $('mxTask').value = selected;
      previousOptions = menu;
    }
    apply(false);
    if (saved) $('mxScroll').scrollLeft = saved.scroll;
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
    sortHeaders(onlyWBM?'DFT ΔE':jobs.length===1?mbReference(jobs[0]):tr('비교 기준','Reference'),
      onlyWBM?tr('모델 ΔE','Model ΔE'):tr('모델 예측','Prediction'));
    $('mxRule').hidden=$('mxHull').hidden=!disc;
    $('mxLarge').hidden=!kinds.has('regression');
    $('mxClass').hidden=!kinds.has('classification');
    $('mxScroll').classList.toggle('oneTask',jobs.length===1);
    $('mxScroll').classList.toggle('wbmOnly',onlyWBM);
    $('mxScore').innerHTML=jobs.length===1?scoreTiles(jobs[0],true):'';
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
      // Keep the cached error ranking (and its top 5% cutoff) independent of display order.
      if(sortKey!=='error'||ascending)group.sort(compareRows);
      if (group.length) groups.push(group);
    }
    $('mxWarning').hidden = !warnings.length;
    $('mxWarning').textContent = tr('채점을 마친 시료만 보여 줘요. ','Only scored samples are shown. ')+warnings.join(' / ');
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
    $('mxTotal').textContent = labels[mode]+' '+number(rows.length)+tr('건','');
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
      const sign = tr(r.predicted===r.value ? ref+'과 일치' : ref+(r.predicted>r.value ? '보다 높음' : '보다 낮음'),
        r.predicted===r.value ? 'Matches reference' : r.predicted>r.value ? 'Overprediction' : 'Underprediction');
      return pill(sign,r.large?'warn':'neutral')+(r.large?' <small>'+tr('절대 오차 상위 5%','Top 5% by absolute error')+'</small>':'');
    }
    if (r.group==='classification') {
      if(!r.outcome)return pill(tr('예측 없음','No prediction'),'neutral');
      return pill((r.wrong?tr('분류 불일치','Wrong class'):tr('분류 일치','Correct class'))+' ('+r.outcome+')',r.wrong?'warn':'');
    }
    const result=r.point.result;
    const items = [wbmBadge(result)];
    if (r.unrelaxed) items.push(pill(tr('힘 미수렴','Forces unconverged'),'warn'));
    if(result.failure){
      if(result.converged===true)items.push(pill(tr('힘 수렴','Forces converged'),'neutral'));
      return items.join(' ')+'<small>'+esc(serverMessage(result.failure))+'</small>';
    }
    if (r.unmatched) items.push(pill(structureUnavailableLabel,'warn'));
    return items.join(' ')+`<small>${tr('구조 점수 ','Structure score ')}${fixed(result.auc)}&emsp;${tr('최대 힘','Max. force')} ${fixed(result.fmax??r.point.frames.at(-1)?.fmax)}&nbsp;eV/Å</small>`;
  }

  function taskScore(job) {
    const report = reportOf(job);
    if (!ready(job)) return pill(tr('잠정','Provisional'),'blue');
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
    const energy = value => Number.isFinite(value) ? signed(value)+' meV/atom' : '—';
    page = Math.max(0,Math.min(page,totalPages-1));
    const start = page*size, end = Math.min(start+size,rows.length);
    const pageRows=rows.slice(start,end);
    $('mxStructureNote').hidden=!pageRows.some(r=>r.unmatched);
    const empty=mode!=='all'||$('mxFind').value.trim()?
      tr('조건에 맞는 시료가 없어요. 검색어나 필터를 바꿔 보세요.','No matches. Try a different search or filter.'):
      tr('아직 채점을 마친 시료가 없어요. 평가 결과에서 진행 상황을 확인하세요.','No scored samples yet. Check progress in Results.');
    $('mxResults').innerHTML = pageRows.map((r,i) => {
      const j=r.job, cls=r.group==='classification', disc=r.group==='discovery';
      const unit=disc?'':esc(mbUnit(j));
      const ref=disc?'':mbReference(j);
      const value=disc?energy(r.value):cls?esc(mbClass(j,r.value)):fixed(r.value,4);
      const caption=disc?tr('DFT 판단: ','DFT: ')+hullName(r.value):cls?ref+' ('+Number(r.value)+')':ref+', '+unit;
      const prediction=disc?(r.outcome?energy(r.predicted):'—'):
        cls?(r.outcome?esc(mbClass(j,r.predicted>.5)):'—'):fixed(r.predicted,4);
      const detail=disc?(r.outcome?tr('모델 판단: ','Model: ')+hullName(r.predicted):''):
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
    }).join('') || '<tr><td class="mxEmpty" colspan="9">'+empty+'</td></tr>';
    $('mxPage').textContent = number(page+1)+' / '+number(totalPages);
    $('mxPager').hidden=totalPages===1;
    $('mxRange').textContent = rows.length ? number(start+1)+'–'+number(end)+' / '+number(rows.length)+tr('건','') : tr('0건','0');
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
