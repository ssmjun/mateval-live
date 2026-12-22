"""Generate fold digests from the hash-checked reference data, not from a run.
Run with python -m scripts.build_audit in the project root (requires ijson).
"""
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import ijson

from matfm_live.matbench_runner import _DATA, _WHEEL, TASKS, _fetch


def signature(entries):
    return hashlib.sha256("".join(
        f"{key}\t{float(value).hex()}\n" for key, value in sorted(entries)
    ).encode()).hexdigest()


def main():
    with ZipFile(_fetch(*_WHEEL)) as z:
        folds = json.loads(z.read('matbench/matbench_v0.1_validation.json'))['splits']
        info = json.loads(z.read('matbench/matbench_v0.1_dataset_metadata.json'))
    output = {}
    for task, (_, n, sha) in TASKS.items():
        source = _fetch(_DATA+task+'.json.gz', sha)
        prefix = task.replace('matbench', 'mb').replace('_', '-')
        with gzip.open(source) as fp:
            labels = {f"{prefix}-{i:0{len(str(n))}d}": target for i, (_, target) in
                      enumerate(ijson.items(fp, "data.item", use_float=True), 1)}
        if len(labels) != n:
            raise ValueError(task)
        stamps = [signature((mid, labels[mid]) for mid in folds[task][f'fold_{i}']['test'])
                  for i in range(5)]
        output[task] = dict(info[task], signatures=stamps)
        print(task, len(labels), flush=True)
    dest = Path('matfm_live/data/matbench_audit.json')
    dest.write_text(json.dumps(output, indent=2, sort_keys=True)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
