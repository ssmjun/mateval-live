"""Recalculate benchmark metrics from raw rows. No dependency on the viewer or ML stack."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from statistics import fmean, pstdev

from .matbench_runner import CLASSIFICATION, TASKS, _WHEEL


@lru_cache(maxsize=1)
def catalog():
    return json.loads((Path(__file__).parent/'data/matbench_audit.json').read_text(encoding='utf-8'))


def ensure(condition, reason):
    if not condition:
        raise ValueError(reason)


def close(x, y):
    if x is None or y is None:
        return x is None and y is None
    return math.isclose(x, y, rel_tol=1e-8, abs_tol=1e-10)


def div(x, y):
    return x / y if y else None


def confusion(y, pred):
    tp = sum(1 for a, b in zip(y, pred, strict=True) if a and b)
    fp, fn = sum(pred)-tp, sum(y)-tp
    tn = len(y)-tp-fp-fn
    return {'tp':tp, 'fp':fp, 'tn':tn, 'fn':fn}


def fold_scores(points, classification):
    """Positive-class probabilities for AUC, p>0.5 for hard predictions."""
    y = [float(p['y']) for p in points]
    v = [float(p['pred']) for p in points]
    ensure(y and all(map(math.isfinite, y)) and all(map(math.isfinite, v)), '예측값 또는 정답 누락')
    if not classification:
        ae = [abs(a-b) for a,b in zip(y,v,strict=True)]
        rel = [d/abs(a) for d,a in zip(ae,y,strict=True) if abs(a)>1e-5]
        return dict(mae=fmean(ae), rmse=math.sqrt(fmean(d*d for d in ae)),
                    mape=fmean(rel) if rel else None, max_error=max(ae))
    ensure(all(type(p['pred']) is float for p in points), '분류 확률을 실수로 저장해야 합니다')
    ensure(all(a in (0,1) for a in y) and all(0<=p<=1 for p in v), '분류 예측값은 확률이어야 합니다')
    h = [p>0.5 for p in v]
    a = [bool(t) for t in y]
    c = confusion(a,h)
    pos, neg = sum(a), len(y)-sum(a)
    ensure(pos and neg, '분류 폴드에 양쪽 클래스가 필요합니다')
    less = concordant = 0
    # Mann-Whitney U statistic, giving half credit to tied probability pairs.
    for _, group in groupby(sorted(zip(v,a)), key=lambda x:x[0]):
        ties = [b for _,b in group]
        p = sum(ties)
        n = len(ties)-p
        concordant += p*(less+n/2)
        less += n
    return dict(rocauc=concordant/(pos*neg),
                balanced_accuracy=(c['tp']/pos+c['tn']/neg)/2,
                accuracy=(c['tp']+c['tn'])/len(y),
                f1=2*c['tp']/(2*c['tp']+c['fp']+c['fn']))


def signature(points):
    return hashlib.sha256("".join(
        f"{key}\t{float(value).hex()}\n" for key, value in
        sorted((p['id'], p['y']) for p in points)
    ).encode()).hexdigest()


def matbench(events, t, s):
    name = t['task']
    ref = catalog()[name]
    unit, total, sha = TASKS[name]
    cls = name in CLASSIFICATION
    primary = 'rocauc' if cls else 'mae'
    folds = [e for e in events if e['type']=='fold']
    trains = [e for e in events if e['type']=='train']
    ensure(t['n']==total and t['total']==5 and t['unit']==unit, '표본 수 또는 단위 불일치')
    ensure(t['metric']==('ROC AUC' if cls else 'MAE'), '주 지표 불일치')
    ensure(t['data_sha256']==sha and t['split_wheel_sha256']==_WHEEL[1], '데이터 또는 분할 버전 불일치')
    ensure([e['fold'] for e in folds]==[1,2,3,4,5], '5개 폴드가 순서대로 있어야 합니다')
    ensure([e['fold'] for e in trains]==[1,2,3,4,5], '폴드별 학습 기록 불일치')
    rows = []
    for i,(fold,train) in enumerate(zip(folds,trains,strict=True)):
        pts = fold['points']
        ensure(train['ntrain']+train['ntest']==total and train['ntest']==len(pts), '학습 및 평가 건수 불일치')
        ensure(signature(pts)==ref['signatures'][i], f'폴드 {i+1}의 공식 ID 및 정답과 불일치')
        vals = fold_scores(pts,cls)
        ensure(close(fold['score'],vals[primary]), f'폴드 {i+1} 점수 불일치')
        if cls:
            ensure(close(fold['balanced_accuracy'],vals['balanced_accuracy']), '균형 정확도 불일치')
        rows.append(dict(fold=i+1,train=train['ntrain'],test=len(pts),metrics=vals))
    means, stds = {}, {}
    for key in rows[0]['metrics']:
        v = [row['metrics'][key] for row in rows]
        means[key] = fmean(v) if None not in v else None
        stds[key] = pstdev(v) if None not in v else None
    ensure(close(s['score'], means[primary]) and close(s['std'],stds[primary]), '기록된 평균 또는 표준편차 불일치')
    if cls:
        ensure(close(s['balanced_accuracy'],means['balanced_accuracy']), '기록된 균형 정확도 불일치')
    scaled = (1-means['balanced_accuracy'])/0.5 if cls else means['mae']/ref['mad']
    return dict(status='complete', n=total, scope='five_folds', unit=unit,
                kind='classification' if cls else 'regression', primary=primary,
                scaled_error=scaled, metrics=means, std=stds, folds=rows, mad=ref.get('mad'),
                input_type=ref['input_type'], data_sha256=sha, split_sha256=_WHEEL[1])


def discovery(events, t, s):
    if t.get('scope') in ('full', 'sample'):
        from .wbm_audit import audit_wbm
        return audit_wbm(events, t, s)
    from .discovery_runner import _load
    refs = _load('references')
    starts = _load('inputs')
    steps = t['steps']
    rows = [e for e in events if e['type']=='result']
    crystals = [e for e in events if e['type']=='crystal']
    ensure(1<=len(rows)==t['total']==len(crystals)==s['n']<=96 and steps>0, 'WBM 개수 불일치')
    ensure([x['id'] for x in rows]==[x['id'] for x in starts[:len(rows)]], 'WBM ID 불일치')
    frames = defaultdict(list)
    for e in events:
        if e['type']=='frame':
            frames[e['id']].append(e)
    ensure(len(frames)==len(rows), '좌표 기록 불일치')
    has_energy = all(c.get('energy_convention')=='mp2020' for c in crystals)
    for c,r in zip(crystals,rows,strict=True):
        mid=r['id']
        ref=refs[mid]
        series=frames[mid]
        ensure(c['id']==mid and [x['step'] for x in series]==list(range(1,steps+1)), '결정 또는 평가 순서 불일치')
        ensure(all(len(x['xyz'])==len(c['symbols']) and len(x['cell'])==3 for x in series), '구조 좌표 누락')
        ensure(close(r['target'],1000*ref['hull']), 'DFT 기준선 불일치')
        ensure(r['converged']==(series[-1]['fmax']<=.05), '힘 수렴값 불일치')
        ensure(r['rms'] is None or r['rms']>=0, '유효하지 않은 RMSD')
        ensure(close(r['auc'], max(0,1-r['rms']/.05) if r['rms'] is not None else 0), '구조 점수 불일치')
        if has_energy:
            for x in series:
                expected=1000*(x['energy']-ref['element_ref_per_atom']-ref['hull_reference'])
                ensure(close(x['hull'],expected), '에너지 기준선 불일치')
            ensure(close(r['hull'],series[-1]['hull']) and close(r['mae'],abs(r['hull']-r['target'])), '에너지 오차 불일치')
        else:
            ensure(r['hull'] is None and r['mae'] is None and all(f['hull'] is None for f in series),
                   '에너지 기준을 확인할 수 없습니다')
    n=len(rows)
    cv=sum(x['converged'] for x in rows)
    vals=dict(rmsd_auc=fmean(x['auc'] for x in rows), convergence=cv/n,
              matched=sum(x['rms'] is not None for x in rows), n_converged=cv)
    if has_energy:
        y=[r['target']<=0 for r in rows]
        h=[r['hull']<=0 for r in rows]
        cm=confusion(y,h)
        tp,fp,tn,fn=(cm[k] for k in ('tp','fp','tn','fn'))
        prec,rec=div(tp,tp+fp),div(tp,tp+fn)
        vals.update(**cm,f1=div(2*tp,2*tp+fp+fn),precision=prec,recall=rec,
                    accuracy=(tp+tn)/n, daf=div(prec,sum(y)/n) if prec is not None else None,
                    mae=fmean(r['mae'] for r in rows), rmse=math.sqrt(fmean(r['mae']**2 for r in rows)))
    ensure(close(s['auc'],vals['rmsd_auc']) and s['n_converged']==cv and close(s['mae'],vals.get('mae'))
           and close(s['f1'],vals.get('f1')), 'WBM 집계값 불일치')
    return dict(status='complete',scope='wbm_subset',kind='discovery',n=n,metrics=vals,
                unit='meV/atom', primary='rmsd_auc', energy_compatible=has_energy, steps=steps, calls=n*steps)


def evaluate(events):
    """Fail closed. Do not publish final metrics on partial or inconsistent input."""
    kinds = [e['type'] for e in events]
    meta = next((e for e in events if e['type']=='start'), next((e for e in events if e['type']=='queued'),{}))
    t = next((e for e in events if e['type']=='task'), {})
    task=t.get('task') or meta.get('task') or 'unknown'
    model=meta.get('model')
    if model in (None,'baseline','both','chgnet'):
        model=t.get('model', model)
    result=dict(task=task,model=model,status='partial',metrics={})
    for key in ('checkpoint','checkpoint_sha256','device','model_id'):
        if meta.get(key):
            result[key]=meta[key]
    for e in events:
        if e.get('type')=='features':
            result.update(feature_method=e.get('method'), head_method=e.get('head'))
            break
    if 'skip' in kinds:
        return dict(result, status='skipped', reason=next(e['message'] for e in events if e['type']=='skip'))
    if 'error' in kinds:
        return dict(result,status='failed',reason=next(e['message'] for e in events if e['type']=='error'))
    if 'summary' not in kinds:
        return result
    try:
        ensure(kinds.count('task')==kinds.count('summary')==1 and kinds[-1]=='summary', '과제 또는 종료 기록 불일치')
        method=discovery if task=='WBM' else matbench
        result.update(method(events,t,events[-1]))
        if 't' in events[-1] and meta.get('t') is not None:
            result['elapsed_s']=round(events[-1]['t']-meta['t'],4)
    except (TypeError,ValueError,OverflowError,KeyError,IndexError,ZeroDivisionError,ImportError) as exc:
        result.update(status='invalid',metrics={},reason='기록 검증 실패, '+str(exc))
        return result

    # Leaderboards are optional local data, separate from benchmark validation.
    try:
        from .ranking import compare, mae_reference
        if comparison := compare(result):
            result['comparison'] = comparison
            if comparison.get("provisional"):
                from .subset import matched_comparison
                matched = matched_comparison(result, events)
                if matched is not None:
                    comparison['matched'] = matched
                    comparison['primary'] = 'matched_f1'
                    comparison['ranks']['matched_f1'] = {
                        k: matched[k] for k in ('rank', 'total', 'peers', 'tied', 'score')
                    }
        if task == 'WBM' and (reference := mae_reference(result, events)):
            result['mae_reference'] = reference
    except (OSError, EOFError, ImportError, KeyError, ValueError, TypeError, OverflowError):
        pass
    return result


def assess(events):
    groups=defaultdict(list)
    for e in events:
        groups[str(e.get('job','0'))].append(e)
    return {key:evaluate(seq) for key,seq in groups.items()}


def write_reports(results, base):
    """Stable long-form CSV, including status-only rows for unscored jobs."""
    base=Path(base)
    base.with_suffix('.json').write_text(json.dumps(results,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf8')
    def safe(value):
        if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
            return "'"+value
        return value
    with base.with_suffix('.csv').open('w',newline='',encoding='utf-8-sig') as fp:
        w=csv.writer(fp)
        w.writerow(['job','model','task','status','scope','n','fold','metric','value','std','unit','duration_s','checkpoint','checkpoint_sha256'])
        for job,r in results.items():
            prefix=[safe(x) for x in (job,r['model'],r['task'],r['status'],r.get('scope'))]
            for f in [dict(fold='mean' if r.get('folds') else 'all',metrics=r['metrics'],test=r.get('n'))]+r.get('folds',[]):
                for key,x in (f['metrics'] or {'':None}).items():
                    unit=r.get('unit') if key in ('mae','rmse','max_error') else ''
                    std=r.get('std',{}).get(key) if f['fold']=='mean' else None
                    w.writerow(prefix+[f['test'],f['fold'],key,x,std,unit,r.get('elapsed_s') if f['fold'] in ('all','mean') else None,safe(r.get('checkpoint')),safe(r.get('checkpoint_sha256'))])
            for group, values in (r.get('discovery', {}) | r.get('symmetry', {})).items():
                count = sum(values[k] for k in ('TP','TN','FP','FN')) if 'TP' in values else values.get('n_structures')
                for k, x in values.items():
                    w.writerow(prefix+[count,group,k,x,'','eV/atom' if k in ('MAE','RMSE') else '',
                                       '',safe(r.get('checkpoint')),safe(r.get('checkpoint_sha256'))])
            comp = r.get('comparison', {})
            for k, info in comp.get('ranks', {}).items():
                w.writerow(prefix+[r.get('n'),comp['as_of'],k+'_rank',info['rank'],'',
                                   f"of {info['total']}",'',safe(r.get('checkpoint')),safe(r.get('checkpoint_sha256'))])
