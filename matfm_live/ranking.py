"""Dated, task-level comparisons. Never compare a sample with a full leaderboard."""
import json
import math
from functools import lru_cache
from pathlib import Path

from .wbm_data import TOTAL, FULL_REFERENCE_SHA256


@lru_cache(maxsize=2)
def _data(name):
    return json.loads((Path(__file__).parent / 'data' / (name+'_ranks.json')).read_text(encoding='utf8'))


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
    elif (scope == 'wbm_full' and report.get('n') == TOTAL and
          report.get('reference_sha256') == FULL_REFERENCE_SHA256):
        data = _data('discovery')
        # ?sort=-F1 defaults to Unique Prototypes and requires a force output.
        models = [model for model in data['models'] if model['has_forces']]
        context = dict(leaderboard='https://matbench-discovery.materialsproject.org/?sort=-F1',
                       primary='unique_prototypes', metric='F1', require_forces=True,
                       eligible=len(data['models']), filtered=len(models))
        for group, scores in report.get('discovery', {}).items():
            if group in data['sizes']:
                add(group, scores.get('F1'), (m[group]['F1'] for m in models), data['decimals']['F1'])
        add('rmsd_auc', report['metrics'].get('rmsd_auc'),
            (m.get('rmsd_auc') for m in models), data['decimals']['rmsd_auc'])
    if not ranks:
        return {}
    return dict(as_of=data['as_of'], source=data['source'], commit=data['commit'], ranks=ranks, **context)
