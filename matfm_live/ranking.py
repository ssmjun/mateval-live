"""Dated comparisons. Sample F1 is contextual and always marked provisional."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .wbm_data import TOTAL, FULL_REFERENCE_SHA256


@lru_cache(maxsize=2)
def _data(name):
    return json.loads((Path(__file__).parent / 'data' / (name+'_ranks.json')).read_text(encoding='utf8'))


def _sample_eligible(report):
    """Accept only the two partial report formats produced by the WBM audits."""
    oxide = report['scope'] == 'wbm_subset'
    n, metrics = report.get('n'), report.get('metrics')
    if (report.get('kind') != 'discovery' or report.get('energy_compatible') is not True
            or type(n) is not int or not 1 <= n <= (96 if oxide else TOTAL - 1)
            or not isinstance(metrics, dict)):
        return False
    score = metrics.get('f1')
    counts = [metrics.get(k) for k in ('tp', 'fp', 'tn', 'fn')]
    if (type(score) not in (int, float) or not 0 <= score <= 1
            or not all(type(x) is int and x >= 0 for x in counts) or sum(counts) != n):
        return False
    tp, fp, tn, fn = counts
    denom = 2 * tp + fp + fn
    if not denom or not math.isclose(score, 2 * tp / denom, abs_tol=1e-12):
        return False
    if oxide:
        return ('reference_sha256' not in report and 'discovery' not in report
                and type(report.get('steps')) is int and report['steps'] > 0
                and report.get('calls') == n * report['steps'] and not metrics.get('failed'))
    # The replay audit checks the digest against the actual sampled rows. Do
    # not let a mislabeled full run fall through to this less strict comparison.
    digest = report.get('reference_sha256')
    groups = report.get('discovery')
    all_rows = groups.get('full_test_set') if isinstance(groups, dict) else None
    failed, excluded, missing = (metrics.get(k) for k in ('failed', 'excluded', 'missing_preds'))
    return (isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest) is not None
            and digest != FULL_REFERENCE_SHA256 and isinstance(all_rows, dict)
            and all_rows.get('F1') == score
            and all(type(x) is int and x >= 0 for x in (failed, excluded, missing))
            and failed + excluded == missing < n and missing <= tn + fn)


def compare(report):
    if report.get('status') != 'complete':
        return {}
    ranks = {}
    context = {}

    def add(metric, value, values, digits, lower=False):
        if value is None or not math.isfinite(value):
            return
        scores = [round(x, digits) for x in values if x is not None and math.isfinite(x)]
        if not scores:
            return
        x = round(value, digits)
        ahead = sum(v < x if lower else v > x for v in scores)
        ranks[metric] = dict(rank=1+ahead, total=len(scores)+1, peers=len(scores),
                             tied=scores.count(x), score=x, digits=digits, lower_better=lower)

    scope = report.get('scope')
    if scope == 'five_folds':
        data = _data('matbench')
        for key, rows in data['tasks'].get(report['task'], {}).items():
            add(key, report['metrics'].get(key), [x[1] for x in rows], data['digits'], key=='mae')
    elif scope in ('wbm_full', 'wbm_sample', 'wbm_subset'):
        if scope == 'wbm_full':
            if report.get('n') != TOTAL or report.get('reference_sha256') != FULL_REFERENCE_SHA256:
                return {}
        elif not _sample_eligible(report):
            return {}
        data = _data('discovery')
        # ?sort=-F1 defaults to Unique Prototypes and requires a force output.
        models = [model for model in data['models'] if model['has_forces']]
        context = dict(leaderboard='https://matbench-discovery.materialsproject.org/?sort=-F1',
                       primary='unique_prototypes', metric='F1', require_forces=True,
                       eligible=len(data['models']), filtered=len(models))
        if scope != 'wbm_full':
            context.update(primary='sample_f1', reference_metric='unique_prototypes',
                           provisional=True, sample_n=report['n'])
            add('sample_f1', report['metrics']['f1'],
                (m['unique_prototypes']['F1'] for m in models), data['decimals']['F1'])
        else:
            for group, scores in report.get('discovery', {}).items():
                if group in data['sizes']:
                    add(group, scores.get('F1'), (m[group]['F1'] for m in models), data['decimals']['F1'])
            add('rmsd_auc', report['metrics'].get('rmsd_auc'),
                (m.get('rmsd_auc') for m in models), data['decimals']['rmsd_auc'])
    if not ranks:
        return {}
    return dict(as_of=data['as_of'], source=data['source'], commit=data['commit'], ranks=ranks, **context)
