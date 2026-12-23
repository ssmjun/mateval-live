# MatEval Live design notes

Each run combines a **model, task, data scope and optimization settings**. You implement the model module once. The CLI selects compatible jobs, and both runners produce the same event format. Band gap prediction, stability classification and structure relaxation remain distinct tasks even when they use the same model.

## Components

| Component | Responsibility |
|---|---|
| `studio.py` | Registered model selection, request validation, Python subprocesses and run history |
| `audit.py`, `timing.py` | Metric verification and CSV exports of scores and runtimes |
| `md_speed.py` | Separate MD timings for two cell sizes |
| `__main__.py` | Module checks, job order, output folders and environment metadata |
| `matbench_runner.py` | Splits, file validation, fresh predictors for each fold, training and test evaluation |
| `discovery_runner.py` | Initial structures, calculator calls, FIRE relaxation and scoring against DFT |
| `record.py` | One event per line and incremental updates to the browser |
| `static/` | 3D cells, trajectory navigation, fold visualizations, run logs and offline replay |

The CLI handles training and structure calculations. Studio runs only registered models with approved options in separate Python processes. The standard `run` viewer and offline HTML are read-only. The viewer fetches events since the last update about every 0.5 seconds. Each plot point and its 3D frame refer to the same event. Failed jobs get an error record and no misleading average. Detailed error output stays in the terminal.

## Event format

Every event includes `job`, `type` and `t`, the elapsed time in seconds since the start of the run. The `start` and `task` events describe options and data scope. A `summary` reports completed aggregates, and an `error` marks an interruption.

- Matbench records the split and sample counts in `train`. Each `fold` stores its scores and the fields `id, name, y, pred` for each sample.
- Discovery stores the WBM ID and element order in `crystal`. Each `frame` records the actual evaluation number, cell, coordinates, energy per atom, maximum generalized force and optional energy relative to the hull. The `result` event scores the final coordinates.
- Keep reference targets and interim scores shown live out of model inputs and candidate selection. Fix the experimental protocol and model before reviewing results. Use a separate validation set for iterative development.
