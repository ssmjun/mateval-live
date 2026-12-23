// Descriptive slices of one audited task. Keep only group totals and three examples,
// even when a full WBM run contains hundreds of thousands of structures.
'use strict';
const weaknessCache = new WeakMap();
function weaknessAnalysis(j) {
  if (!ready(j)) return null;
  if (weaknessCache.has(j)) return weaknessCache.get(j);
  const wbm = isDiscovery(j), cls = !wbm && !!mbTarget(j)?.classes;
  const unit = wbm ? 'meV/atom' : mbUnit(j);
  const groups = new Map(), elements = new Map(), structures = new Map(), folds = new Map();
  const first = [];
  let skipped = 0;

  function record(point, fold, error, wrong) {
    function add(map, label) {
      if (!map.has(label)) map.set(label, {label, n:0, sum:0, misses:0});
      const g = map.get(label);
      g.n++;
      g.sum += error;
      if (wrong) g.misses++;
    }
    add(groups, '전체');
    if (wbm) {
      const r = point.result;
      if (typeof r.converged === 'boolean') add(groups, r.converged ? '힘 수렴' : '힘 미수렴');
      add(groups, Math.abs(r.target) <= 20 ? '경계 안' : '경계 밖');
      // WBM stores [initial, DFT, predicted, operation change] at symprec 1e-2 first.
      const sg = r.symmetry?.[0]?.[1];
      if (Number.isInteger(sg) && sg >= 1 && sg <= 230) add(structures, 'DFT 공간군 '+sg);
    } else {
      add(folds, fold+'번 폴드');
    }
    // Full runs omit atom arrays beyond the captured trajectories.
    const atoms = Array.isArray(point.symbols) && point.symbols.length
      ? point.symbols : String(point.name || '').match(/[A-Z][a-z]?/g);
    if (atoms) for (const symbol of new Set(atoms)) {
      if (/^[A-Z][a-z]?$/.test(symbol)) add(elements, symbol+' 포함');
    }
    if (point.id == null || (cls ? !wrong : error === 0)) return;
    // Prioritize disagreements, then the largest absolute errors.
    const index = first.findIndex(x => wrong !== x.wrong ? wrong : error > x.error);
    if (index < 0 && first.length === 3) return;
    first.splice(index < 0 ? first.length : index, 0, {id:point.id, fold, error, wrong});
    if (first.length > 3) first.pop();
  }

  if (wbm) {
    for (const c of j.crystals) {
      const r = c.result, outcome = wbmOutcome(r);
      if (!['tp','tn','fp','fn'].includes(outcome)) { skipped++; continue }
      record(c, null, Math.abs(r.hull-r.target), outcome === 'fp' || outcome === 'fn');
    }
  } else {
    for (const f of j.folds) for (const p of f.points) {
      if (!Number.isFinite(p.y) || !Number.isFinite(p.pred) ||
          (cls && (p.pred < 0 || p.pred > 1 || (p.y !== 0 && p.y !== 1)))) { skipped++; continue }
      record(p, f.fold, Math.abs(p.pred-p.y), cls && (p.pred > .5) !== !!p.y);
    }
  }
  const all = groups.get('전체');
  if (!all) {
    const result = {summary:'비교 가능한 예측이 없어요.', html:''};
    weaknessCache.set(j,result);
    return result;
  }
  const rows = [all], score = g => (cls ? g.misses : g.sum) / g.n;
  const fmt = v => v > 0 && v < .01 ? v.toPrecision(2) : fixed(v,2);
  const metric = g => cls ? '오분류율 '+fixed(score(g)*100,1)+'%' : 'MAE '+fmt(score(g))+' '+unit;
  function pair(a,b) {
    if (groups.get(a)?.n >= 5 && groups.get(b)?.n >= 5) rows.push(groups.get(a), groups.get(b));
  }
  pair('힘 수렴','힘 미수렴');
  pair('경계 안','경계 밖');
  for (const map of [folds, elements, structures]) {
    let peak = all;
    for (const g of map.values()) {
      if (g.n >= 5 && all.n-g.n >= 5 && score(g) > score(peak)) peak = g;
    }
    if (metric(peak) !== metric(all)) rows.push(peak);
  }
  const worst = rows.reduce((a,b) => score(a) >= score(b) || metric(a) === metric(b) ? a : b);
  const near = groups.get('경계 안');
  const summary = rows.includes(near) && all.misses >= 2 && near.misses === all.misses
    ? '판정이 다른 '+number(all.misses)+'개 모두 안정성 경계 안에 있어요.'
    : worst.label+' '+number(worst.n)+'개 · '+metric(worst);
  const notes = [];
  if (skipped) notes.push('비교할 수 없는 예측 '+number(skipped)+'개는 제외했어요.');
  if (!wbm) notes.push('전체 값은 모든 폴드의 시료를 합쳐 계산했어요.');
  if (rows.includes(near)) notes.push('경계 안은 DFT |ΔE| ≤ 20 meV/atom입니다.');
  notes.push('집단과 나머지 시료가 각각 5개 이상일 때 비교해요.');
  if (rows.some(g => elements.has(g.label) || structures.has(g.label) || folds.has(g.label)))
    notes.push((wbm ? '원소·공간군' : '원소·폴드')+'별로 전체보다 '+(cls ? '오분류율이' : 'MAE가')+' 높은 집단 중 최댓값만 보여요.');
  const links = first.map(x => {
    const fold = x.fold == null ? '' : ' data-fold="'+esc(x.fold)+'"';
    const reason = x.wrong ? '불일치' : '오차 '+fmt(x.error);
    return `<button type="button" class="jump" data-inspect="${esc(x.id)}"${fold}>${esc(x.id)} (${reason})</button>`;
  });
  const html = `<div class="roll"><table aria-label="집단별 예측 오차">
    <thead><tr><th>집단</th><th>시료 수</th>${cls ? '' : '<th>MAE ('+esc(unit)+')</th>'}
    ${wbm || cls ? '<th>판정 불일치</th>' : ''}</tr></thead>
    <tbody>${rows.map(g => `<tr><td>${esc(g.label)}</td><td>${number(g.n)}</td>
      ${cls ? '' : '<td>'+fmt(score(g))+'</td>'}
      ${wbm || cls ? '<td>'+number(g.misses)+'개 ('+fixed(100*g.misses/g.n,1)+'%)</td>' : ''}</tr>`).join('')}</tbody>
    </table></div><p class="muted">${notes.join(' ')}</p>
    ${links.length ? '<p>먼저 확인할 시료　'+links.join(' · ')+'</p>' : ''}`;
  const result = {summary,html};
  weaknessCache.set(j, result);
  return result;
}
