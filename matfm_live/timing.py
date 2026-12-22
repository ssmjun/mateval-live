"""Recompute MD throughput independently for each measured duration."""
import json
import math
from pathlib import Path

from .md_speed import _numbers


def _positive(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def read_timing(path):
    """Read per-step observations without loading ASE, NumPy or an MLIP."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    json.dumps(data, allow_nan=False)
    if not isinstance(data, dict) or not isinstance(data.get('model'), str) or not data['model'].strip():
        raise ValueError('MD timing file requires a model label')
    if not isinstance(data.get('cases'), list) or not data['cases']:
        raise ValueError('MD timing file requires at least one case')
    for c in data['cases']:
        if not isinstance(c, dict) or type(c.get('atoms')) is not int or c['atoms'] <= 0:
            raise ValueError('Expected a positive atom count')
        times = c.get('times_s')
        if not isinstance(times, list) or not times or not all(_positive(x) for x in times):
            raise ValueError('Require positive raw per-step times in seconds')
        dt = c.get('dt_fs', data.get('dt_fs'))
        if not _positive(dt):
            raise ValueError('Require positive timestep dt_fs')
        measured = _numbers(times, dt)
        for key, value in measured.items():
            if key == 'times_s' or key not in c:
                continue
            if not _positive(c[key]) or not math.isclose(c[key], value, rel_tol=1e-8, abs_tol=1e-12):
                raise ValueError(f'Inconsistent MD timing {key}')
        measured['measured_wall_s'] = sum(times)
        if 'measured_wall_s' in c and (not _positive(c['measured_wall_s']) or not math.isclose(c['measured_wall_s'], sum(times), rel_tol=1e-8)):
            raise ValueError('Inconsistent MD elapsed time')
        c.update(measured)
        c['dt_fs'] = dt
    return data


def write_timing_csv(events, reports, extras, target):
    """Persist timing separately so the user can analyze a run without a browser."""
    import csv
    def safe(x):
        return "'"+x if isinstance(x,str) and x.lstrip().startswith(('=', '+', '-', '@')) else x
    def at(row):
        return row.get('t',row.get('elapsed_s'))
    with Path(target).open('w', newline='', encoding='utf-8-sig') as out:
        writer = csv.writer(out)
        writer.writerow(['task','model','unit','index','atoms','steps','dt_fs','physical_seconds',
                         'seconds_per_step','wall_seconds','source'])
        starts = {}
        for job,r in reports.items():
            prefix = [safe(r['task']),safe(r.get('model'))]
            writer.writerow(prefix+['task','','','','','','',r.get('elapsed_s'),r['status']])
            for row in events:
                if str(row.get('job','0')) != job or at(row) is None:
                    continue
                kind = row['type']
                key = row.get('id',row.get('fold'))
                if kind in ('train','crystal'):
                    starts[job,key] = at(row)
                if kind in ('fold','result') and (job,key) in starts:
                    dt = at(row)-starts[job,key]
                    writer.writerow(prefix+['폴드' if kind=='fold' else '물질',safe(key),'','','','','',dt,'measured'])
        extended = extras.get("extended") or {}
        for name, entry in extended.get("tasks", {}).items():
            writer.writerow([safe(name),safe(extended.get("run", {}).get("model")),"task","","","","","",
                             "",entry.get("elapsed_s"),safe(entry["status"])])
        for data in (extras.get('md'),extras.get('check')):
            if not data:
                continue
            for case in data['cases']:
                n,dt,atoms = case['steps'],case['dt_fs'],case['atoms']
                prefix = ['MD',safe(data['model'])]
                writer.writerow(prefix+['total','',atoms,n,dt,n*dt*1e-15,case['mean_s'],case['measured_wall_s'],'measured'])
                for i,t in enumerate(case['times_s'],1):
                    writer.writerow(prefix+['step',i,atoms,1,dt,dt*1e-15,t,t,'measured'])
