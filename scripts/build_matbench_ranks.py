"""Rebuild the local comparison pool from the official Matbench task tables."""
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'matfm_live' / 'data'
COMMIT = 'b43343d055caacb1c01d0ee30baf1850d09ccdca'
SOURCE = 'materialsproject/matbench'
FOLDER = 'docs_src/Leaderboards Per-Task'


def read_page(task):
    path = quote(f'{FOLDER}/matbench_v0.1_{task}.md')
    url = f'https://raw.githubusercontent.com/{SOURCE}/{COMMIT}/{path}'
    with urlopen(url, timeout=90) as response:
        return response.read().decode('utf-8')


def parse(page):
    # Older hard-label submissions have no probability AUC. Keep BA separate.
    cls = '### ROC AUC available' in page
    metrics = {'rocauc': [], 'balanced_accuracy': []} if cls else {'mae': []}
    for line in page.splitlines():
        if not line.startswith('| ['):
            continue
        cells = [x.strip().strip('*') for x in line.strip().strip('|').split('|')]
        name = re.fullmatch(r'\[(.+)\]\(.+\)', cells[0])[1]
        if not cls:
            metrics['mae'].append([name, float(cells[1])])
        else:
            metrics['balanced_accuracy'].append([name, float(cells[1])])
            if cells[3] != '—':
                metrics['rocauc'].append([name, float(cells[3])])
    if not all(metrics.values()):
        raise ValueError("Empty Matbench table")
    return metrics


def build(fetch=read_page, as_of=None):
    tasks = json.loads((DATA/'matbench_audit.json').read_text())
    result = dict(as_of=as_of or date.today().isoformat(), commit=COMMIT, digits=4,
                  source=f'https://github.com/{SOURCE}/tree/{COMMIT}/{quote(FOLDER)}',
                  tasks={key: parse(fetch(key)) for key in tasks})
    (DATA/'matbench_ranks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    build()
