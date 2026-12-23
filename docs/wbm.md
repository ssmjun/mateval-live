# Evaluate WBM in Matbench Discovery

Under **Run experiment**, enable **Matbench Discovery** and enter a count under **Materials**. The default is 96. For a first run, enter 3 and click **Start evaluation**.

- For **1–256,962 materials**, Studio samples without replacement using seed 42 and evaluates in WBM order. The same count gives you the same materials each time.
- Click **256,963 (Full dataset)** or enter 256963 to score the full dataset and the 215,488 unique prototypes separately.

## Read the WBM MAE

Under **Results → Matbench Discovery**, check the material count and the percentage of WBM covered. **WBM MAE** is the mean absolute error between model predictions and DFT references. Lower is better.

- The default targets are **50 → 30 → 20 meV/atom**. Studio uses the unrounded MAE to check which targets you met and how far you are from the next one. To use a single custom target, enter an MAE under **Results → Results analysis → Goals** and click **Save**.
- Studio excludes missing values and outliers and shows the valid prediction count. It leaves MAE blank when energy references are incompatible.
- The HTML demo uses 96 oxides chosen to include disagreements between DFT and the model. Entering 96 in Studio gives you a different sample.

<details>
<summary>What happens when I reach the default target of 20 meV/atom?</summary>

Studio compares your result with the lowest MAE among public models available on the date shown. Tied models share first place. If there are no comparison data, Studio leaves the rank blank.

- For a **sample**, Studio rescores public predictions on the same materials.
- For **full WBM**, the comparison uses the precision of the published full WBM MAE. The leaderboard MAE may differ because it covers unique prototypes.

</details>

## Choose the tasks

Under **Discovery tasks**, select **WBM only (2 tasks)** to evaluate **crystal stability** and **structure relaxation**. Studio compares the model-relaxed structure with DFT and reports force convergence separately. When energy references match, it also shows stability decisions and energy errors.

With **All tasks (5)**, the three additional tasks use their full datasets regardless of the WBM count.

Enable **Measure MD speed** to time a single step of atomic motion. This compares a 10-atom Yb₂CrSbO₆ cell with an 80-atom cell made by repeating it 2×2×2 times.

## Run from the terminal

Run one command in your installed environment. The full WBM example requires a CUDA device and a GPU build of PyTorch.

```bash
# Built-in oxide example
python -m matfm_live run --model chgnet --wbm-scope preview --limit 3 --steps 80 --device cpu

# WBM sample
python -m matfm_live run --model chgnet --wbm-scope sample --limit 3 --device cpu

# Full WBM
python -m matfm_live run --model chgnet --wbm-scope full --device cuda --headless --out runs/wbm-full
```

Both sample and full runs download WBM data on first use. The default cache is `~/.cache/matfm_live/wbm`. Set `MATFM_CACHE` to a disk with enough space and point `--out` to a new run folder. Full runs take time because structures are processed in sequence.

## Compare model predictions with DFT

Find **RMSD AUC** under **Results → Matbench Discovery**. It averages the individual structure scores. Values closer to 1 mean the predicted atomic positions agree more closely with DFT. During a run, Studio shows a provisional average once it has a valid comparison.

In **View structures**, select a completed material with a recorded 3D trajectory. **Side by side** shows the model’s predicted structure on the left and the final DFT structure on the right at the same scale. Drag either view to rotate both. Playback and the slider move only the model because the DFT data provide just the final structure.

- **Overlay final structures** shows the model’s final atomic positions as spheres and DFT positions as cyan rings. This option is available only when the alignment reproduces the recorded RMSD.
- **Atomic displacements** lists the largest position differences first. Select a row to jump to the last step and highlight that atom in orange.
- **Volume per atom** compares each unit cell’s volume divided by its atom count. Sphere sizes are illustrative.

| Item | Interpretation |
|---|---|
| Final force convergence | Did the final maximum force satisfy the threshold? The oxide example runs the requested number of evaluations even if it converges earlier. |
| Structure score | How closely do the atomic positions in this material’s model-relaxed structure agree with DFT? |
| Stability decision | Both ΔE values use the same DFT hull. A material is stable if ΔE ≤ 0 and unstable if ΔE > 0. |

**Structure comparison unavailable** means Studio could not calculate the difference in atomic positions (RMSD) between the model-relaxed and DFT-relaxed structures. For example, Studio may be unable to pair atoms of the same element across the two structures. The material scores zero for structure. Force convergence and stability are assessed separately.

In **Materials**, filter the WBM stability comparison by **Decision match** or **Decision mismatch**. In the 96-oxide example, 2 of the 85 force-converged structures had mismatched decisions.

| DFT decision | Model predicts stable | Model predicts unstable |
|---|---|---|
| Stable | Match (TP) | Mismatch (FN) |
| Unstable | Mismatch (FP) | Match (TN) |

This table includes only direct predictions. Studio lists calculation failures, excluded outliers and unscored stability cases separately. Sample and full scoring treat missing predictions and outliers as unstable, so official FN and TN counts may exceed the displayed counts.

Runs of up to 96 materials keep all **3D trajectories**. At 97 or more, Studio saves the first three trajectories and keeps final results for every material.

- `wbm-geo-opt.jsonl.gz` stores valid final structures.
- `wbm-discovery.csv.gz` stores formation energies per material (eV/atom) for runs with a verified energy reference.

## Scoring samples and full WBM

WBM candidates come from substituting elements in known crystal structures. MatEval Live follows the Matbench Discovery v1.4.0 protocol and scoring rules.

<details>
<summary>Relaxation, stability, energy and structure scoring</summary>

MatEval Live implements the official [run protocol][run] and [scoring rules][score] locally.

- **Relaxation** uses ASE FIRE to relax atoms and the cell for up to 500 steps, or 501 evaluations including the initial state. The default uses FrechetCellFilter and a maximum generalized force below 0.05 eV/Å. MatterSim 5M uses ExpCellFilter and a threshold below 0.02 eV/Å. Relaxation stops at convergence. Valid final states count even if the run reaches the step limit without converging.
- **Stability** uses a fixed DFT hull. Formation energies use MP elemental references rounded to four decimal places. Compute `predicted hull distance = DFT hull distance + predicted formation energy − DFT formation energy` to 1 µeV/atom. Values at or below zero count as stable.
- **Energy error** uses the DFT formation energy as reference. Absolute differences above 5 eV/atom count as outliers. MAE, RMSE and R² exclude missing values and outliers. The dashboard displays meV/atom, while the `discovery` section of `scores.json` uses eV/atom.
- The [**structure score**][geo] uses the normalized RMSD from `StructureMatcher(stol=1.0, scale=False)`. RMSD AUC averages `max(1 − RMSD/0.05, 0)` over materials. An RMSD of 0.05 or higher, an unavailable comparison or a missing structure gives a score of zero. If no material has a valid RMSD, RMSD AUC stays blank. Symmetry statistics use tolerances of 0.01 Å and 0.00001 Å.

</details>

### Connect your model

When [registering a calculator](studio.md#register-a-fixed-model), have `make_calculator()` return an ASE calculator that provides total energy (eV), forces (eV/Å) and stress (eV/Å³). Choose the return value based on your energy reference.

| Return value | Scoring |
|---|---|
| `return calc, "mp2020"` | Uses total energies that already include MP2020 corrections, as in CHGNet 0.3.0. |
| `return calc, "mp_raw"` | Applies MP2020 corrections using predicted energies and final structures in sample and full runs. This covers MACE-MPA-0 and MatterSim 5M. |
| `return calc` | Scores only structures and convergence until you validate the energy reference. |

## Data sources and sharing

Janosh Riebesell, [Matbench Discovery – Data Files](https://doi.org/10.6084/m9.figshare.22715158.v42), Figshare. When sharing structures, targets or logs containing them, retain attribution and the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license and describe any changes.

<details>
<summary>Source data, oxide selection and papers</summary>

- We use the initial structures, DFT structures, MP elemental references and November 19, 2026 WBM targets from the [official data catalog][data]. [Alternative sources](../matfm_live/wbm_data.py) include initial structures in JSONL and formation energies and hull distances from the [official parity data][parity] matched to the IDs, compositions and unique prototype information in the 2023 data.
- If the download is empty or interrupted, Studio tries another URL for the same file. A checksum mismatch in a downloaded or cached file stops the evaluation.
- The [oxide example](example.md) includes 96 materials with 6–14 atoms and sixfold oxygen coordination. We changed the order, coordinate notation and file format and added elemental energy and hull references. We selected the first three cases after inspecting results. For 96 materials and 80 evaluations each, including the initial evaluation, [CHGNet](https://doi.org/10.1038/s42256-023-00716-3) 0.3.0 recorded F1 0.8000, MAE 32.528 meV/atom and RMSD AUC 0.60068. These values cannot establish a full WBM rank.
- Related papers include [Matbench Discovery](https://doi.org/10.1038/s42256-025-01055-1), [WBM](https://doi.org/10.1038/s41524-020-00481-6) and the [Materials Project](https://doi.org/10.1063/1.4812323).

</details>

[run]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/discovery.py
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[geo]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/geo_opt.py
[data]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml
[parity]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json
