"""Dated comparisons. Sample F1 is contextual and always marked provisional."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .wbm_data import TOTAL, FULL_REFERENCE_SHA256


@lru_cache(maxsize=3)
def _data(name):
    return json.loads((Path(__file__).parent / 'data' / (name+'_ranks.json')).read_text(encoding='utf8'))


def public_boards():
    """Separate published cross-task scores from metrics earned in a local WBM run."""
    data, md = _data('discovery'), _data('md')
    if any(data[k] != md[k] for k in ('as_of', 'commit')):
        raise ValueError('Mismatched public ranking snapshots')
    combined = [dict(key=m['key'], name=m['name'], cps=m['cps'],
                     score=m['unique_prototypes']['F1'], rmsd_auc=m['rmsd_auc'],
                     kappa_srme=m['kappa_srme'])
                for m in data['models'] if m['has_forces'] and m['cps'] is not None]
    return dict(as_of=data['as_of'], commit=data['commit'], cps=combined, md=md['models'])


def _sample_eligible(report, *, require_f1=True):
    """Accept only the two partial report formats produced by the WBM audits."""
    oxide = report['scope'] == 'wbm_subset'
    n, metrics = report.get('n'), report.get('metrics')
    if (report.get('kind') != 'discovery' or report.get('energy_compatible') is not True
            or type(n) is not int or not 1 <= n <= (96 if oxide else TOTAL - 1)
            or not isinstance(metrics, dict)):
        return False
    score = metrics.get('f1')
    counts = [metrics.get(k) for k in ('tp', 'fp', 'tn', 'fn')]
    if not all(type(x) is int and x >= 0 for x in counts) or sum(counts) != n:
        return False
    tp, fp, tn, fn = counts
    if require_f1:
        denom = 2 * tp + fp + fn
        if (type(score) not in (int, float) or not 0 <= score <= 1 or not denom
                or not math.isclose(score, 2 * tp / denom, abs_tol=1e-12)):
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
            and (not require_f1 or all_rows.get('F1') == score)
            and all(type(x) is int and x >= 0 for x in (failed, excluded, missing))
            and failed + excluded == missing < n and missing <= tn + fn)


def _board_row(scores, digits):
    """Use the model cards' rounding in eV/atom before conversion to meV/atom."""
    def value(key):
        x = scores.get(key)
        if type(x) not in (int, float) or not math.isfinite(x):
            return None
        published = round(float(x), digits)
        return round(1000 * published) if key in ('MAE', 'RMSE') else published

    return dict(score=value('F1'), mae=value('MAE'), rmse=value('RMSE'),
                precision=value('Precision'), recall=value('Recall'), accuracy=value('Accuracy'),
                missing_preds=scores.get('missing_preds'))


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
            if 'unique_prototypes' in ranks:
                digits = data['decimals']['F1']
                peers = [dict(key=m['key'], name=m['name'], **_board_row(m['unique_prototypes'], digits))
                         for m in models]
                peers.sort(key=lambda m: (-m['score'], m['key']))
                current = _board_row(report['discovery']['unique_prototypes'], digits)
                context['board'] = dict(models=peers, current=current)
            add('rmsd_auc', report['metrics'].get('rmsd_auc'),
                (m.get('rmsd_auc') for m in models), data['decimals']['rmsd_auc'])
    if not ranks:
        return {}
    return dict(as_of=data['as_of'], source=data['source'], commit=data['commit'], ranks=ranks, **context)


def mae_reference(report, events=()):
    """Best published force-model MAE for this audit's cohort, in meV/atom."""
    try:
        value = report['metrics'].get('mae')
        if (type(value) not in (int, float) or not 0 <= value <= 20
                or report.get('task') != 'WBM' or report.get('status') != 'complete'
                or report.get('kind') != 'discovery' or report.get('unit') != 'meV/atom'
                or report.get('energy_compatible') is not True):
            return None
        scope, n = report['scope'], report['n']
        missing = report['metrics'].get('missing_preds', 0)
        if type(n) is not int or type(missing) is not int or not 0 <= missing < n:
            return None
        data = _data('discovery')
        comp = report.get('comparison')
        if comp and any(comp[k] != data[k] for k in ('as_of', 'commit')):
            return None
        if scope == 'wbm_full':
            if (n != TOTAL or n != data['sizes']['full_test_set']
                    or report.get('reference_sha256') != FULL_REFERENCE_SHA256):
                return None
            # Match the precision of the published full-set column before
            # converting to meV. The F1 leaderboard uses a different cohort.
            digits = data['decimals']['F1']
            full = report['discovery']['full_test_set']
            if (type(full.get('MAE')) not in (int, float) or full['MAE'] < 0
                    or not math.isclose(full['MAE'] * 1000, value, abs_tol=1e-10)):
                return None
            value = _board_row(full, digits)['mae']
            peers = (_board_row(model['full_test_set'], digits)['mae']
                     for model in data['models'] if model['has_forces'] is True)
        elif scope in ('wbm_subset', 'wbm_sample') and _sample_eligible(report, require_f1=False):
            from .subset import sample_maes
            peers = sample_maes(report, events)
        else:
            return None
        valid = [x for x in peers if type(x) in (int, float) and math.isfinite(x) and x >= 0]
        if valid:
            return dict(best=min(valid), as_of=data['as_of'], scope=scope, n=n,
                        peers=len(valid), score=value)
    except (OSError, EOFError, ValueError, AttributeError, TypeError, KeyError, OverflowError):
        # Missing comparison data must never invalidate an audited run.
        return None
    return None
