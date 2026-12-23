# Run Matbench v0.1 in MatEval Live

Matbench predicts material properties from a composition or crystal structure. It covers **10 regression tasks and 3 classification tasks**. Use **Matbench Discovery** for crystal stability and structure relaxation.

## Run an evaluation and read the report

1. In Studio, go to **Run experiment → Benchmarks** and select **Matbench**.
2. Under **Matbench tasks**, select **Steel yield strength** and click **Start evaluation**.
3. In **Results**, click the task name to see the scores for all five official folds and individual predictions.

<details>
<summary>Run from the terminal and save CSV and HTML files</summary>

Run these commands from the project root with Python 3.12. Start with the experimental band gap and metal classification tasks. To evaluate all 13 tasks, run the third command with a new output directory.

```bash
python -m pip install -e ".[matbench]"
python -m matfm_live run --model baseline --task matbench_expt_gap,matbench_expt_is_metal
python -m matfm_live run --model baseline --task all --out runs/mb13
```

- The browser shows progress by task and results for completed folds. Add `--headless` to run a batch job in the background.
- Open `report.html` and choose a task to inspect individual predictions. In `scores.csv`, `fold=mean` gives each task's mean and standard deviation. Rows with `fold=1` through `5` give individual fold scores. The `scores.json` file includes evaluation status and metrics.
- Compare only `complete` rows for the same task and metric. Leave scores blank for pending, skipped, failed or invalid evaluations. A missing score does not mean zero.

</details>

## Inspect individual predictions

Select one fold or all folds. Clicking a bin filters only the sample table below the chart. You can also search by formula or ID.

| Question | Where to look |
|---|---|
| How far off were the steel yield strength predictions? | Click a bar in **Prediction error distribution**. Values left of zero are underestimates. Values to the right are overestimates. |
| Did the model label nonmetals as metals? | In **Reference vs. prediction**, click the cell in the nonmetal row and metal column. |

For regression, the error is the prediction minus the reference value. Points above the diagonal in the scatter plot are overestimates. For classification, the model predicts the positive class only when its probability exceeds 0.5.

## Inputs and references by task

The four composition tasks use experimental references. The nine crystal structure tasks use computed references from density functional theory (DFT) or density functional perturbation theory (DFPT). The inputs below describe what the dataset supplies. A model may use only part of that information.

<details>
<summary>Inputs, units and reference data for all 13 tasks</summary>

| Task | Input | Target | Reference | Unit or classes |
|---|---|---|---|---|
| `matbench_steels` | Composition | Steel yield strength | Experiment, Citrine | MPa |
| `matbench_expt_gap` | Composition | Band gap | Experiment, Zhuo et al. | eV |
| `matbench_expt_is_metal` | Composition | Metallic character | Experiment, Zhuo et al. | 1 metal, 0 nonmetal |
| `matbench_glass` | Composition | Whether an alloy forms a fully amorphous solid | Experiment, Landolt–Börnstein | 1 fully amorphous, 0 otherwise |
| `matbench_mp_gap` | Crystal structure | PBE band gap | DFT, Materials Project | eV |
| `matbench_mp_is_metal` | Crystal structure | Metallic character | DFT, Materials Project | 1 metal, 0 nonmetal |
| `matbench_mp_e_form` | Crystal structure | Formation energy per atom | DFT, Materials Project | eV/atom |
| `matbench_perovskites` | Crystal structure | Formation energy per five-atom perovskite unit cell | DFT, Castelli et al. | eV/unit cell |
| `matbench_jdft2d` | Crystal structure | Exfoliation energy of a 2D material | DFT, JARVIS | meV/atom |
| `matbench_log_gvrh` | Crystal structure | Base-10 logarithm of the VRH shear modulus | DFT, Materials Project | log₁₀(GPa) |
| `matbench_log_kvrh` | Crystal structure | Base-10 logarithm of the VRH bulk modulus | DFT, Materials Project | log₁₀(GPa) |
| `matbench_dielectric` | Crystal structure | Refractive index n | DFPT, Materials Project | Unitless |
| `matbench_phonons` | Crystal structure | Frequency of the highest-frequency peak in the phonon density of states | DFPT, Petretto et al. | cm⁻¹ |

The elastic moduli use the Voigt–Reuss–Hill (VRH) average in GPa before the base-10 logarithm is applied. For both tasks, the MAE measures error on the logarithmic scale.

For definitions, see the [official Matbench task list](https://github.com/materialsproject/matbench/blob/main/matbench/matbench_v0.1_dataset_metadata.json), [matminer dataset descriptions](https://hackingmaterials.lbl.gov/matminer/dataset_summary.html#matbench-dielectric) and [Materials Project refractive index calculation](https://github.com/materialsproject/public-docs/blob/main/methodology/dielectricity.md).

</details>

## ExtraTrees results

The baseline run recorded **408,062 test predictions** across 65 folds and 13 tasks. A material that appears in several tasks counts once per task.

<details>
<summary>Training environment and five-fold averages</summary>

The run used ExtraTrees from scikit-learn 1.8.0. Each fold trained a fresh ensemble of 64 trees with random seed 42. The model uses only the atomic fraction of each element, so it cannot distinguish different structures with the same composition. The environment included Python 3.12, NumPy 2.3.5 and pymatgen 2025.10.7. For large tasks, the run extracted compositions from structures in advance and used up to two training threads.

Folds 1–5 in the dashboard correspond to the official `fold_0` through `fold_4`. Scores use unrounded predictions. Each fold contributes equally to the mean. The ± value is the population standard deviation across folds (`ddof=0`). Tables show five decimal places.

</details>

### 10 regression tasks

**Lower mean absolute error (MAE) is better.** Compare MAEs only for tasks with compatible units.

<details>
<summary>MAE by task and fold</summary>

| Task | Samples | MAE mean ± SD ↓ | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_dielectric` (unitless) | 4,764 | **0.43679** ± 0.07409 | 0.34812 | 0.35913 | 0.53861 | 0.44556 | 0.49252 |
| `matbench_expt_gap` (eV) | 4,604 | **0.46195** ± 0.01739 | 0.44879 | 0.45625 | 0.49368 | 0.46592 | 0.44512 |
| `matbench_jdft2d` (meV/atom) | 636 | **53.45448** ± 12.89741 | 41.10582 | 60.22845 | 73.65306 | 38.44746 | 53.83762 |
| `matbench_log_gvrh` (log₁₀(GPa)) | 10,987 | **0.12520** ± 0.00194 | 0.12436 | 0.12329 | 0.12527 | 0.12420 | 0.12888 |
| `matbench_log_kvrh` (log₁₀(GPa)) | 10,987 | **0.10163** ± 0.00334 | 0.09785 | 0.09947 | 0.09952 | 0.10572 | 0.10557 |
| `matbench_mp_e_form` (eV/atom) | 132,752 | **0.13764** ± 0.00182 | 0.13707 | 0.13648 | 0.14100 | 0.13577 | 0.13788 |
| `matbench_mp_gap` (eV) | 106,113 | **0.32139** ± 0.00259 | 0.32071 | 0.31872 | 0.31884 | 0.32333 | 0.32535 |
| `matbench_perovskites` (eV/unit cell) | 18,928 | **0.70094** ± 0.01239 | 0.70732 | 0.71947 | 0.69676 | 0.69925 | 0.68189 |
| `matbench_phonons` (cm⁻¹) | 1,265 | **62.24809** ± 3.33514 | 68.33916 | 61.36167 | 62.75920 | 60.14284 | 58.63759 |
| `matbench_steels` (MPa) | 312 | **78.95991** ± 8.32003 | 91.50392 | 68.14196 | 77.29579 | 84.80103 | 73.05685 |

</details>

### 3 classification tasks

The tasks predict whether a material is a metal or whether an alloy forms a fully amorphous solid. **Higher is better** for both ROC AUC and balanced accuracy.

<details>
<summary>Positive classes and scoring rules</summary>

Metal is the positive class for both metal tasks. The reference comes from experiments for `matbench_expt_is_metal` and DFT for `matbench_mp_is_metal`. For `matbench_glass`, only fully amorphous samples count as positive.

- **ROC AUC** measures how often a positive sample receives a higher predicted probability than a negative sample. Ties count as 0.5. The reported score is the mean of the five fold AUCs.
- **Balanced accuracy** is the mean recall of the two classes. A probability **strictly above 0.5** predicts class 1. A probability of 0.5 or less predicts class 0.

</details>

<details>
<summary>ROC AUC and balanced accuracy by task</summary>

| Task | Samples | ROC AUC mean ± SD ↑ | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_expt_is_metal` | 4,921 | **0.95218** ± 0.00375 | 0.95317 | 0.95811 | 0.94931 | 0.94717 | 0.95313 |
| `matbench_glass` | 5,680 | **0.94128** ± 0.00756 | 0.95146 | 0.94435 | 0.92832 | 0.94270 | 0.93959 |
| `matbench_mp_is_metal` | 106,113 | **0.94039** ± 0.00065 | 0.94110 | 0.94011 | 0.94046 | 0.94097 | 0.93930 |

| Task | Samples | Balanced accuracy mean ± SD ↑ | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_expt_is_metal` | 4,921 | **0.88656** ± 0.00474 | 0.88724 | 0.89422 | 0.88103 | 0.88210 | 0.88823 |
| `matbench_glass` | 5,680 | **0.84218** ± 0.01536 | 0.86180 | 0.83410 | 0.81699 | 0.84998 | 0.84806 |
| `matbench_mp_is_metal` | 106,113 | **0.88507** ± 0.00099 | 0.88643 | 0.88435 | 0.88441 | 0.88610 | 0.88406 |

</details>

## Connect your model

Define `make_model(task)` in `my_model.py`. It takes a task name. Replace the final line of this baseline example with code that builds your model for that task. Each fold needs a fresh preprocessor and estimator.

```python
from matfm_live.matbench_runner import CLASSIFICATION, baseline

def make_model(task):
    return baseline(classification=task in CLASSIFICATION)
```

```bash
python -m matfm_live run --model my_model --suite matbench --task all
```

- The runner calls `make_model(task)` first if available. Otherwise it uses `make_regressor()` for regression and `make_classifier()` for classification. It records unsupported task types as skipped.
- `fit(X, y)` receives only the training data for the current fold. Use only this data for validation, early stopping and hyperparameter selection. Test inputs exclude reference values and class labels.
- Depending on the task, `X` is a sequence of formula strings or pymatgen `Structure` objects. For structure tasks with at least 50,000 samples, custom models read structures on demand from temporary storage. `X` supports indexing, slicing and iteration. If memory is limited, avoid loading everything with `list(X)`. Allow enough temporary disk space.
- For regression, `predict(X)` must return a vector of finite numbers in input order. For classification, `predict_proba(X)` must return two columns of real-valued probabilities, with each row summing to 1. The runner reads the column order from `classes_` and defaults to 0, 1 if omitted.
- An MLIP that outputs only energies and forces needs a separate predictor for the target property. Document any overlap between pretraining data and test samples.

## Validation and limits

For the ExtraTrees example, **all 260 values** across 65 folds and four metrics per fold matched the official scoring function within tolerance. This local check did not submit results to the official leaderboard.

[Rescore saved predictions with the official library](../native.md)

<details>
<summary>Split checks, source data, scoring tolerances and limitations</summary>

1. The evaluation follows the [official Matbench code](https://github.com/materialsproject/matbench) and [original paper](https://doi.org/10.1038/s41524-020-00406-3). The runner reads the official split JSON from the [PyPI 0.6 release](https://pypi.org/project/matbench/0.6/#files) and downloads the task files listed in the [matminer metadata](https://github.com/hackingmaterials/matminer/blob/main/src/matminer/datasets/dataset_metadata.json) from the Materials Project server. It checks SHA-256 digests for the split package and each task file.
2. For every task, the runner checks train and test splits for overlap and omissions and verifies that each ID appears in the test set exactly once. When building the report, it checks each fold's sample IDs and reference values against the official data and recomputes scores from saved predictions.
3. The run matched the [official Matbench `score_array`](https://github.com/materialsproject/matbench/blob/b43343d055caacb1c01d0ee30baf1850d09ccdca/matbench/data_ops.py) on **65 folds × 4 metrics = 260 values**. The relative tolerance was `1e-10` and the absolute tolerance was `1e-12`. Regression checks covered MAE, RMSE, MAPE and maximum absolute error. Classification checks covered ROC AUC, balanced accuracy, accuracy and F1. MAPE is a ratio computed only for samples whose absolute reference value exceeds `1e-5`.
4. This check verifies the scoring of the recorded predictions for that run. It cannot detect pretraining overlap or data leakage inside a custom model.

</details>

The default cache is `~/.cache/matfm_live`. Set `MATFM_CACHE` to change it. The runner reuses downloaded data and splits for the same task. Before publishing HTML or logs that contain individual reference values, check the terms for each data source.
