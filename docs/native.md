# Rescore with the official Matbench library

Validate per-task Matbench v0.1 JSONL files with the official Python library and convert them to `results.json.gz`. The converter reuses the original predictions, so you can run it without a model or GPU. Matbench Discovery uses a separate format.

## Optional installation

Install these packages only for official rescoring. With Git and Python 3.12 available, open a new virtual environment in the project folder and run the following commands.

```bash
python -m pip install -e ".[matbench]"
python -m pip install "matminer==0.10.1" "matbench @ git+https://github.com/materialsproject/matbench.git@b43343d055caacb1c01d0ee30baf1850d09ccdca"
```

The [tested Matbench commit](https://github.com/materialsproject/matbench/tree/b43343d055caacb1c01d0ee30baf1850d09ccdca) shares a version string with an older PyPI release. PyPI 0.6 provides the official splits but uses an older method for classification scores. On startup, the converter checks that the library computes probability-based ROC AUC correctly. Use a separate environment if you already have PyPI 0.6 installed.

## Run the converter

This example uses MatEval Live logs saved as `gap.jsonl` and `metal.jsonl`. Each file must contain one task with all five folds complete.

```bash
python -m matfm_live.native_matbench gap.jsonl metal.jsonl -o results.json.gz
```

The default data location is `MATFM_CACHE` or `~/.cache/matfm_live`. The converter downloads missing source data for each task. If you set `MATMINER_DATA`, it uses only data already present there. Existing output files are preserved. The converter loads and releases one task at a time to reduce memory use. Allow enough RAM for the official loader to read all structures for large Materials Project tasks.

1. The converter checks the task name, units, data hash, fold count and sample count.
2. For each official fold, it compares the ID order and targets from `get_test_data(include_target=True)` with the log. Conversion stops on altered, duplicate or missing values.
3. It passes raw regression predictions or positive-class probabilities to `task.record`. Following the [official classification protocol](https://github.com/materialsproject/matbench/blob/main/docs_src/How%20To%20Use/probability-migration.md), ROC AUC uses continuous probabilities. Balanced accuracy counts a prediction as positive when its probability exceeds 0.5. Converting rounded labels to floating-point numbers cannot recover the original probabilities.
4. It compares the primary metric per fold, its mean and population standard deviation, plus balanced accuracy for classification. Once the official `validate()` check passes, it saves with `to_file()`, reloads with `from_file()` and compares all scores.

This verifies that the recorded predictions reproduce the scores. Review pretraining overlap, validation policy, training leakage and algorithm disclosure requirements separately. The converter keeps results local and makes no leaderboard submission.

## Verify independently

```python
from matbench.bench import MatbenchBenchmark

benchmark = MatbenchBenchmark.from_file("results.json.gz")
assert not benchmark.validate()
for task in benchmark.tasks:
    print(task.dataset_name, task.scores)
```
