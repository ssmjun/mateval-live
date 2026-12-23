// Descriptive slices of one audited task. Keep only group totals and three examples,
// even when a full WBM run contains hundreds of thousands of structures.
'use strict';
const weaknessByLanguage = {ko:new WeakMap(),en:new WeakMap()};
function weaknessAnalysis(j) {
  if (!ready(j)) return null;
  const weaknessCache = weaknessByLanguage[tr('ko','en')];
  if (weaknessCache.has(j)) return weaknessCache.get(j);
  const wbm = isDiscovery(j), cls = !wbm && !!mbTarget(j)?.classes;
  const unit = wbm ? 'meV/atom' : mbUnit(j);
  const groups = new Map(), elements = new Map(), structures = new Map(), folds = new Map();
  const first = [];
  const overall = tr('전체','All samples');
  const converged = tr('힘 수렴','Forces converged'), unconverged = tr('힘 미수렴','Forces unconverged');
  const inside = tr('경계 안','Near boundary'), outside = tr('경계 밖','Away from boundary');
  let skipped = 0;

  function record(point, fold, error, wrong) {
    function add(map, label) {
      if (!map.has(label)) map.set(label, {label, n:0, sum:0, misses:0});
      const g = map.get(label);
      g.n++;
      g.sum += error;
      if (wrong) g.misses++;
    }
    add(groups, overall);
    if (wbm) {
      const r = point.result;
      if (typeof r.converged === 'boolean') add(groups, r.converged ? converged : unconverged);
      add(groups, Math.abs(r.target) <= 20 ? inside : outside);
      // WBM stores [initial, DFT, predicted, operation change] at symprec 1e-2 first.
      const sg = r.symmetry?.[0]?.[1];
      if (Number.isInteger(sg) && sg >= 1 && sg <= 230) add(structures, tr('DFT 공간군 ','DFT space group ')+sg);
    } else {
      add(folds, tr(fold+'번 폴드','Fold '+fold));
    }
    // Full runs omit atom arrays beyond the captured trajectories.
    const atoms = Array.isArray(point.symbols) && point.symbols.length
      ? point.symbols : String(point.name || '').match(/[A-Z][a-z]?/g);
    if (atoms) for (const symbol of new Set(atoms)) {
      if (/^[A-Z][a-z]?$/.test(symbol)) add(elements, tr(symbol+' 포함','Contains '+symbol));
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
  const all = groups.get(overall);
  if (!all) {
    const result = {summary:tr('비교 가능한 예측이 없어요.','No comparable predictions.'), html:''};
    weaknessCache.set(j,result);
    return result;
  }
  const rows = [all], score = g => (cls ? g.misses : g.sum) / g.n;
  const fmt = v => v > 0 && v < .01 ? v.toPrecision(2) : fixed(v,2);
  const metric = g => cls ? tr('오분류율 ','Misclassification rate ')+fixed(score(g)*100,1)+'%' : 'MAE '+fmt(score(g))+' '+unit;
  function pair(a,b) {
    if (groups.get(a)?.n >= 5 && groups.get(b)?.n >= 5) rows.push(groups.get(a), groups.get(b));
  }
  pair(converged,unconverged);
  pair(inside,outside);
  for (const map of [folds, elements, structures]) {
    let peak = all;
    for (const g of map.values()) {
      if (g.n >= 5 && all.n-g.n >= 5 && score(g) > score(peak)) peak = g;
    }
    if (metric(peak) !== metric(all)) rows.push(peak);
  }
  const worst = rows.reduce((a,b) => score(a) >= score(b) || metric(a) === metric(b) ? a : b);
  const near = groups.get(inside);
  const summary = rows.includes(near) && all.misses >= 2 && near.misses === all.misses
    ? tr('판정이 다른 '+number(all.misses)+'개 모두 안정성 경계에 가까워요.',
        'All '+number(all.misses)+' mismatches are near the stability boundary.')
    : worst.label+tr(' (시료 '+number(worst.n)+'개)',' ('+number(worst.n)+')')+', '+metric(worst);
  const notes = [];
  if (skipped) notes.push(tr('비교할 수 없는 예측 '+number(skipped)+'개는 제외했어요.','Predictions excluded from comparison: '+number(skipped)+'.'));
  if (!wbm) notes.push(tr('전체 지표는 모든 폴드의 시료를 합쳐 계산했어요.','Overall metrics pool samples from all folds.'));
  if (rows.includes(near)) notes.push(tr('DFT |ΔE|가 20 meV/atom 이하면 ‘경계 안’으로 봐요.','Near the boundary means DFT |ΔE| ≤ 20 meV/atom.'));
  notes.push(tr('집단 안팎에 시료가 각각 5개 이상일 때만 비교해요.','Comparisons require at least five samples both inside and outside each group.'));
  if (rows.some(g => elements.has(g.label) || structures.has(g.label) || folds.has(g.label)))
    notes.push(tr((wbm ? '원소별, 공간군별' : '원소별, 폴드별')+'로 '+(cls ? '오분류율이' : 'MAE가')+' 가장 높은 집단만 보여요. 전체 평균 이하면 제외해요.',
      'For each grouping by element or '+(wbm ? 'space group' : 'fold')+', only the highest '+
      (cls ? 'misclassification rate' : 'MAE')+' above the overall average is shown.'));
  const links = first.map(x => {
    const fold = x.fold == null ? '' : ' data-fold="'+esc(x.fold)+'"';
    const reason = x.wrong ? tr('불일치','Mismatch') : tr('오차 ','Error ')+fmt(x.error);
    return `<button type="button" class="jump" data-inspect="${esc(x.id)}"${fold}>${esc(x.id)} (${reason})</button>`;
  });
  const html = `<div class="roll"><table aria-label="${tr('집단별 예측 오차','Prediction error by group')}">
    <thead><tr><th>${tr('집단','Group')}</th><th>${tr('시료 수','Samples')}</th>${cls ? '' : '<th>MAE ('+esc(unit)+')</th>'}
    ${wbm || cls ? '<th>'+tr('판정 불일치','Decision mismatch')+'</th>' : ''}</tr></thead>
    <tbody>${rows.map(g => `<tr><td>${esc(g.label)}</td><td>${number(g.n)}</td>
      ${cls ? '' : '<td>'+fmt(score(g))+'</td>'}
      ${wbm || cls ? '<td>'+number(g.misses)+tr('개 (',' (')+fixed(100*g.misses/g.n,1)+'%)</td>' : ''}</tr>`).join('')}</tbody>
    </table></div><p class="muted">${notes.join(' ')}</p>
    ${links.length ? '<p>'+tr('먼저 확인할 시료','Samples to inspect')+'　'+links.join('　')+'</p>' : ''}`;
  const result = {summary,html};
  weaknessCache.set(j, result);
  return result;
}
