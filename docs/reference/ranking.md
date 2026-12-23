# Read your model's estimated rank

Open **Results** and choose the benchmark.

- **Matbench** shows the estimated rank below each task's mean score.
- For **Matbench Discovery**, click **View leaderboard**. If you evaluated part of WBM, use the **sample rank** to compare predictions on the same materials.

MatEval Live inserts your score into the public results for the same task and metric as of **December 22, 2026**. For example, only 2 of 16 public models have a lower MAE than ExtraTrees (78.9599 MPa) on steel yield strength. That puts ExtraTrees at an **estimated 3rd out of 17**.

<details>
<summary>When rankings appear and how many public models qualify</summary>

| Metric | Requirement | Public models | Better score |
|---|---|---:|---|
| Matbench regression MAE | Complete all 5 official folds for the task | 16–20 | Lower |
| Matbench classification ROC AUC | Score metal or fully amorphous probabilities across all 5 folds | 4–8 | Higher |
| Matbench classification balanced accuracy | Score class predictions across all 5 folds | 9–15 | Higher |
| WBM oxide example and sample F1 | Rescore public predictions on the same materials for a reference rank | 57 | Higher |
| **WBM unique prototypes F1** | Validate 256,963 materials and score the 215,488 unique prototypes | 57 | Higher |
| Full WBM F1 | Validate all 256,963 materials | 57 | Higher |
| WBM RMSD AUC | Obtain a valid RMSD for at least one material in a full WBM run | 57 | Higher |

</details>

## Rankings by metric

Click a WBM metric's rank to open its leaderboard. Click a column heading to see the best scores first. Click again to reverse the order. A model without a score drops out only for that metric.

| View | Metrics | How your result appears |
|---|---|---|
| **WBM** | Stability F1, energy MAE, precision, recall, accuracy | Compares your model with 57 public models on the same materials |
| **Overall (CPS)** | Unique prototypes F1, structure agreement, thermal conductivity | Shows only 57 public models because CPS requires full WBM and phonon results |
| **MD (CMDS)** | Vibrations, bond angles, pressure, runtime | Shows only 54 public models because CMDS requires DynaMat evaluation |

The official homepage sorts by the combined performance score (CPS). The crystal stability page sorts by F1.

<details>
<summary>Overall leaderboard (CPS)</summary>

![CPS, unique prototypes F1, full-set RMSD AUC and relative thermal conductivity error for 57 public models](../media/wbm-cps.png)

**CPS = 0.5 × F1 + 0.1 × RMSD AUC + 0.4 × (1 − κ SRME / 2)**

CPS uses F1 on 215,488 unique prototypes, RMSD AUC on all 256,963 WBM materials and thermal conductivity error on 103 phonon structures. MatEval Live leaves missing components blank. It never substitutes a sample F1 or another model's thermal conductivity.

</details>

<details>
<summary>MD leaderboard (CMDS)</summary>

![CMDS and component scores for 54 DynaMat models](../media/wbm-md.png)

[DynaMat beta][dyna] evaluates eight systems for 20 ps each in the NVT ensemble. The [default weights][labels] are 30% for vibrational density of states, 20% for bond angle distribution, 30% for pressure and 20% for speed.

Hover over a runtime to see the GPU and measurement method. Of the 54 runtimes, 44 are measured and 10 are estimates. The comparison makes no adjustment for GPU speed differences. Studio displays its own [MD speed measurements](md.md) separately. See the [MD leaderboard generation code](../../scripts/build_md_ranks.py).

</details>

## When you evaluate a subset

CHGNet scores an F1 of 0.8000 on the 96 oxides. The same score can yield different ranks depending on the comparison set.

| Rank | Materials scored | Interpretation |
|---|---|---|
| **Sample rank of 54th out of 58** | Your run and all 57 public models on the same 96 oxides | Appears in the results summary and sample leaderboard |
| 42nd out of 58 | Your score on 96 oxides inserted into the public table for 215,488 unique prototypes | Appears separately in Results. This comparison cannot establish a full WBM rank. |

For the sample rank, MatEval Live selects matching WBM IDs from saved public predictions and rescores them without rerunning structure relaxation. The example uses 80 evaluations per structure. Public models can use different relaxation settings. The published CHGNet predictions score an F1 of 0.8421 on the same 96 materials.

DFT labels only 10 of the 96 oxides as stable. **The sample rank is a poor predictor of the full-set rank.**

<details>
<summary>Missing sample ranks and saved scores</summary>

- No rank appears if your F1 is undefined or the run skips stability evaluation. If MatEval Live cannot verify matching IDs and DFT references or obtain every comparison model's sample F1, it omits the sample rank and labels the comparison as an insertion into the published scores.
- Stable materials are the positive class. The sample comparison uses unrounded F1, calculated as `2 × TP / (2 × TP + FP + FN)`. Following the official classification rules, failed or missing predictions count as predictions of instability. MAE uses only valid predictions and is reported in meV/atom.
- In `scores.json`, see `comparison.matched.models` for each model's scores and rank. In the CSV, `matched_f1_rank` compares the same materials and `sample_f1_rank` inserts your score into the official table.
- MatEval Live converted the energies in the [official public predictions](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json) into per-material stability decisions and energy errors.

These data derive from [Matbench Discovery by Janosh Riebesell et al.](https://doi.org/10.6084/m9.figshare.22715158) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [data preparation code](../../scripts/build_wbm_decisions.py) and [comparison code](../../matfm_live/subset.py).

</details>

## Compare with the official F1 table

Open [Matbench Discovery sorted by descending F1](https://matbench-discovery.materialsproject.org/?sort=-F1) and check the default filters **Discovery → Unique Prototypes → Require forces**. Of 66 public models, 9 predict energy only. The remaining 57 F1 scores were checked against the official table in its displayed order on the snapshot date.

Public CHGNet is **56th out of 57 with F1 0.611**. Adding another model with the same score gives an **estimated tie for 56th out of 58**. The official table numbers rows consecutively even for ties. MatEval Live gives ties the same rank following the [official per-model ranking method][rank].

## Why ranks can differ

- **Ties** share a rank. Your rank is one plus the number of scores better than yours. To match the official tables, MatEval Live rounds Matbench scores to 4 decimal places, WBM F1 to 3 and RMSD AUC to 4.
- **Matbench** averages fold scores. Models that submit only class labels qualify for balanced accuracy. ROC AUC requires probabilities.
- **Full WBM runs** score the unique prototypes and full set separately. The official Discovery page defaults to unique prototypes F1. This subset excludes structural prototypes shared with Materials Project (MP) and retains one structure per repeated WBM prototype. Element combinations or material counts alone cannot identify this subset.
- **Eligible models** are active models that predict forces and publish the relevant metric. The same filter applies to full-set F1 and RMSD AUC. Changing filters or evaluation sets on the official site can change the rank.

Invalid results and undefined metrics have blank ranks. Each metric stands on its own. Selecting **WBM only (2 tasks)** skips CPS and CMDS. Your model and results stay local. Check training data overlap and pretraining conditions separately.

## Validation and reproducibility

| Source | Validation |
|---|---|
| [Public Matbench leaderboards by task][mb] | Across [all 13 baseline tasks](matbench.md#validation-and-limits), scores for 65 folds × 4 metrics matched the official scoring function. |
| [Discovery model cards][mbd] and [official scoring function][score] | On rescoring 256,963 published [CHGNet 0.3.0][chg] predictions, all 26 metrics and counts across the two evaluation sets matched the official function. Full-set F1 was 0.610 and unique prototypes F1 was 0.611. |

Open `comparison` in the run's `scores.json` to see the snapshot date, sources, commits, number of comparison models and tie counts. Saved results do not update when the official site changes.

<details>
<summary>Official leaderboards and scoring code</summary>

- Official leaderboards for [overall performance][home] and [crystal stability][disco]
- [Scoring formulas][comb] and [per-model inputs][inputs] as of December 22, 2026
- Saved tables for [Matbench](../../matfm_live/data/matbench_ranks.json) and [Discovery](../../matfm_live/data/discovery_ranks.json)
- Table generation code for [Matbench](../../scripts/build_matbench_ranks.py) and [Discovery](../../scripts/build_discovery_ranks.py)
- [Ranking code](../../matfm_live/ranking.py)

</details>

<details>
<summary>Read published scores from a Matbench Discovery model card</summary>

Read a local YAML file to inspect selected values reported by a public model. This command skips model execution, rescoring, ranking and external submission.

```bash
python -m pip install "PyYAML>=6"
python -m matfm_live.discovery_import chgnet-0.3.0.yml
```

The first command installs the dependency. For the second command, supply a file from the [model card repository](https://github.com/janosh/matbench-discovery/tree/main/matbench_discovery/models). The JSON records the model name, version, filename, SHA-256 of the original bytes and reference links. A matching digest confirms file identity. It cannot establish measurement accuracy or source authenticity.

| Group | Card fields | Values read |
|---|---|---|
| Stability | `discovery.full_test_set`, `discovery.unique_prototypes` | F1, DAF, precision, recall, accuracy, MAE, RMSE, R² and missing counts for the full set and unique prototypes |
| Structure relaxation | `geo_opt` | RMSD AUC and symmetry agreement at each tolerance |
| Phonons and thermal conductivity | `phonons.kappa_103` | κ SRME, κ SRE, κ SRD, failure and imaginary mode rates, spectral W₁ |
| Molecular dynamics | `md` | Energy, force, RDF, ADF, vDOS and pressure errors, plus system counts |
| Diatomics | `diatomics` | Errors relative to PBE for energy, force, bond length, well depth, repulsive wall distance and vibrational wavenumber |

The reader preserves source values and units. For example, stability MAE uses eV/atom and MD energy RMSE uses meV/atom. Unitless fractions range from 0 to 1. Only percentage fields show %. The reader omits missing values and text status labels and rejects cards without readable numeric values. Subsets, evaluation budgets and model versions can differ, so it does not calculate a direct performance difference from your run.

The file size limit is 512 KiB. The reader rejects duplicate keys, aliases, excessive nesting, arbitrary object construction and out-of-range numbers. It never requests URLs inside the file or collects authors or contact details.

If a file's SHA-256 matches the [pinned CHGNet example](https://github.com/janosh/matbench-discovery/blob/1f25494788859291a5e6b071c9a2e1aa8b3607cf/matbench_discovery/models/chgnet/chgnet-0.3.0.yml), the reader links to that commit. For other files it provides the general link to the official model directory, the filename and the digest.

</details>

[mb]: https://github.com/materialsproject/matbench/tree/b43343d055caacb1c01d0ee30baf1850d09ccdca/docs_src/Leaderboards%20Per-Task
[mbd]: https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[chg]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models/chgnet/chgnet-0.3.0.yml
[rank]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/rankings.ts

[home]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/+page.svelte
[disco]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/discovery/+page.svelte
[dyna]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/md/+page.svelte
[comb]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/combined-scores.svelte.ts
[inputs]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/models.svelte.ts
[labels]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/labels.ts
