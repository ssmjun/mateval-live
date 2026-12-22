// Material diagnostics. A row belongs to exactly one job, fold and sample ID.
// Formula searches never coalesce samples from different benchmark tasks.
(() => {
  'use strict';
  const size = 30;
  const filters = [
    ['all','전체 예측','태스크별 시료를 각각 집계'],
    ['wrong','분류 오판','양성 오판과 음성 오판'],
    ['large','큰 회귀 오차','태스크별 절대 오차 상위 5%'],
    ['unrelaxed','힘 미수렴','최종 최대 힘 > 0.05 eV/Å'],
    ['unmatched','구조 매칭 실패','DFT 구조와 대응 불가']
  ];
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
    const count = disc ? job.crystals.filter(c => c.result).length : job.folds.length;
    if (cache.get(job)?.count === count) return cache.get(job).list;
    const list = [];
    const group = kind(job);
    const unit = disc ? 'meV/atom' : group === 'classification' ? 'probability' : job.task.unit;
    function record(point, fold, value, predicted, pos) {
      const error = predicted == null ? null : Math.abs(predicted - value);
      const actual = disc ? value <= 0 : Boolean(value);
      const positive = disc ? predicted <= 0 : predicted > .5;
      const outcome = group === 'regression' || predicted == null ? '' :
        positive ? (actual ? 'TP' : 'FP') : (actual ? 'FN' : 'TN');
      const result = point.result;
      list.push({
        job, group, unit, point, pos, fold, value, predicted, error, outcome,
        wrong: outcome === 'FP' || outcome === 'FN', large: false,
        unrelaxed: disc && !result.converged, unmatched: disc && result.rms == null
      });
    }
    if (disc) {
      job.crystals.forEach((c,i) => {
        if (c.result) record(c, null, c.result.target, c.result.hull, i);
      });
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
      <div class="heading"><div><div class="kicker">MATERIAL DIAGNOSTICS</div><h1>물질별 분석</h1></div>
      <button class="btn" id="mxExport">필터 결과 CSV ↓</button></div>
      <div class="card mxPanel">
        <div class="mxControls">
          <label>태스크 · 모델<select id="mxTask"></select></label>
          <label>화학식 또는 시료 ID<input type="search" id="mxFind" class="search" placeholder="예) Fe2O3, wbm-4-26499"></label>
          <label>표시 순서<select id="mxOrder"><option value="alternate">태스크별로 번갈아 보기</option><option value="group">태스크별로 모아 보기</option></select></label>
          <button class="btn" id="mxClear">초기화</button>
        </div>
        <div id="mxCounts">${filters.map(([id,title]) =>
          `<button type="button" data-mx-filter="${id}" aria-pressed="false">
          <span>${title}</span><b></b><small></small></button>`).join('')}</div>
        <div id="mxWarning" hidden></div>
      </div>
      <div class="card mxPanel">
        <div class="line section">
          <h2 id="mxTotal" aria-live="polite"></h2>
          <span class="muted">각 태스크 안에서 절대 오차가 큰 순서입니다. 행을 누르면 해당 시료로 이동합니다.</span>
        </div>
        <div class="roll" id="mxScroll">
          <table><thead><tr><th>물질 · 시료 ID</th><th>태스크 · 모델</th><th>태스크 성능</th><th>폴드</th>
            <th>정답</th><th>예측</th><th>절대 오차</th><th>진단</th><th></th></tr></thead>
          <tbody id="mxResults"></tbody></table>
        </div>
        <div class="line mxPager"><small id="mxRange"></small>
          <div class="flex"><button class="btn" id="mxPrev">이전</button>
            <span id="mxPage"></span><button class="btn" id="mxNext">다음</button>
          </div>
        </div>
        <div class="baseNote">같은 화학식이 여러 태스크 또는 구조에 등장할 수 있습니다. 개별 시료는 태스크와 ID로 구분합니다.
        회귀의 큰 오차는 각 태스크에서 현재까지 모인 절대 오차 상위 5%입니다. 경계 동점은 포함하며 오차 0은 제외합니다.
        분류에서는 양성 확률이 0.5를 초과하면 양성으로 판정하며, 오차는 정답과 양성 확률의 절대 차이입니다.
        WBM의 정답과 예측은 DFT hull 대비 에너지입니다. 0 이하가 안정(양성)이며 에너지 기준 미확인 시 판정을 생략합니다.
        한 시료에서 여러 문제가 동시에 나타날 수 있습니다.</div>
      </div>`;
    $('mxTask').onchange = $('mxOrder').onchange = () => apply(true);
    $('mxFind').oninput = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => apply(true),130);
    };
    $('mxCounts').onclick = event => {
      const button = event.target.closest('[data-mx-filter]');
      if (button) {
        mode = button.dataset.mxFilter;
        apply(true);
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
      j.key, taskID(j), modelName(j), j.meta.checkpoint, reportOf(j).status, j.folds.length,
      j.crystals.filter(c => c.result).length
    ]));
    if (state === signature) return;
    signature = state;
    const menu = jobs.map((j,i) => `<option value="${i}">${esc(taskName(j))} · ${esc(j.meta.checkpoint || modelName(j))} · #${i+1}</option>`).join('');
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
    const counts = {all:0,wrong:0,large:0,unrelaxed:0,unmatched:0,fp:0,fn:0};
    const groups = [], warnings = [];
    for (const job of jobs) {
      const status = reportOf(job).status;
      if (status !== 'complete') warnings.push(taskName(job)+' · '+(statusNames[status] || status));
      if (['invalid','skipped','queued'].includes(status)) continue;
      const group = [];
      for (const r of index(job)) {
        if (q && !normalize(r.point.name).includes(q) && !normalize(r.point.id).includes(q)) continue;
        counts.all++;
        if (r.wrong) { counts.wrong++; counts[r.outcome==='FP'?'fp':'fn']++ }
        if (r.large) counts.large++;
        if (r.unrelaxed) counts.unrelaxed++;
        if (r.unmatched) counts.unmatched++;
        if (mode==='all' || r[mode]) group.push(r);
      }
      if (group.length) groups.push(group);
    }
    $('mxWarning').hidden = !warnings.length;
    $('mxWarning').textContent = '진행 중이거나 중단된 태스크는 채점이 끝난 시료만 잠정 표시합니다. 검증 실패 및 미지원 기록은 제외합니다.  '+warnings.join(' / ');
    // Round-robin by rank produces a cross-task overview without comparing units.
    rows = [];
    if ($('mxOrder').value === 'group') {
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
    for (const [i,[key,,caption]] of filters.entries()) {
      const b = $('mxCounts').children[i];
      b.setAttribute('aria-pressed', String(mode===key));
      b.querySelector('b').textContent = number(counts[key]);
      b.querySelector('small').textContent = key==='wrong' ? `FP ${number(counts.fp)} · FN ${number(counts.fn)}` : caption;
    }
    $('mxTotal').textContent = filters.find(f => f[0]===mode)[1]+'  ·  '+number(rows.length)+'건';
    $('mxExport').disabled = rows.length===0;
    draw();
  }

  function drill(row) {
    if (!row) return;
    if (row.group==='discovery' && !row.point.frames.length) return;
    choose(ix(row.job));
    if (row.group==='discovery') {
      current = row.pos;
      follow = false;
      idx = material().frames.length-1;
      viewer.reset();
      drawCrystals();
    } else {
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
      const label = {FP:'FP · 양성 오판',FN:'FN · 음성 오판',TP:'TP · 양성 일치',TN:'TN · 음성 일치'};
      return pill(label[r.outcome],r.wrong?'warn':'');
    }
    const items = [r.outcome ? pill(r.outcome+' · '+hullName(r.predicted)+(r.wrong?' 오판':' 일치'),r.wrong?'warn':'') : pill('안정성 미평가','neutral')];
    if (r.unrelaxed) items.push(pill('미수렴','warn'));
    if (r.unmatched) items.push(pill('매칭 실패','warn'));
    return items.join(' ')+`<small>구조 점수 ${fixed(r.point.result.auc)} · 최대 힘 ${fixed(r.point.frames.at(-1)?.fmax)} eV/Å</small>`;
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
        <td>${esc(taskName(j))}<small>#${ix(j)+1} · ${esc(j.meta.checkpoint || modelName(j))}</small></td>
        <td>${taskScore(j)}</td>
        <td>${r.fold==null?'—':+r.fold}</td>
        <td>${fixed(r.value,cls?0:4)}<small>${caption}</small></td>
        <td>${fixed(r.predicted,4)}<small>${esc(unit)}</small></td>
        <td class="${r.large||r.wrong?'bad':''}"><b>${fixed(r.error,4)}</b></td>
        <td>${diagnosis(r)}</td><td aria-hidden="true">›</td></tr>`;
    }).join('') || '<tr><td class="mxEmpty" colspan="9">표시할 시료가 없습니다. 검색어나 필터, 태스크 진행 상태를 확인하세요.</td></tr>';
    $('mxPage').textContent = number(page+1)+' / '+number(totalPages);
    $('mxRange').textContent = rows.length ? number(start+1)+'–'+number(end)+' / '+number(rows.length)+'건' : '0건';
    $('mxPrev').disabled = !page;
    $('mxNext').disabled = page+1>=totalPages;
  }

  function exportRows() {
    // Use bounded string chunks so the full benchmark does not create a second
    // in-memory 400k-row table. Preserve raw numbers and source status in CSV.
    const encoder = new TextEncoder();
    const parts = ['\ufeffjob,task,model,checkpoint,checkpoint_sha256,status,task_metric,task_score,fold,id,formula,target,pred,unit,abs_error,outcome,large_regression_error,converged,structure_matched,rmsd,structure_score,fmax_eV_per_A\r\n'];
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
        r.group==='regression'?r.large:'',c?.converged,c?c.rms!=null:'',c?.rms,c?.auc,p.frames?.at(-1)?.fmax].map(csvEscape).join(',')+'\r\n';
      if (chunk.length>=524288) { parts.push(encoder.encode(chunk)); chunk=''; }
    }
    parts.push(chunk);
    download('materials_'+mode+'.csv',new Blob(parts,{type:'text/csv;charset=utf-8'}),'text/csv;charset=utf-8');
  }

  window.resetExplorer = reset;
  window.renderExplorer = render;
  window.openExplorer = jobIndex => {
    showView('explorer');
    $('mxTask').value = items()[jobIndex] ? String(jobIndex) : '';
    mode='all'; $('mxFind').value='';
    apply(true);
  };
  reset();
})();
