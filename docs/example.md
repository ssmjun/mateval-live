# Which oxides did DFT and CHGNet classify differently?

**[Download the HTML demo (ZIP) · No installation required](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Preview.zip)**

Unzip the file, open `MatEval-Live-Preview.html` and click **English**. Under **Run experiment → Benchmarks**, select only **Matbench Discovery**. Click **Open example results** to load saved results for **96 WBM oxides**.

![A 29-second walkthrough of MAE, targets and the 3D structures of oxides where DFT and CHGNet disagree](media/results-mae-aaad4712a8.webp)

## Results

Open **Results → Results analysis → Weak spots**. All **four disagreements** between DFT and CHGNet 0.3.0 occurred **near the stability boundary**, where DFT ΔE is between −20 and +20 meV/atom.

| DFT ΔE range | Materials | Decision mismatches |
|---|---:|---:|
| Within the band | 11 | 4 |
| Outside the band | 85 | 0 |
| Total | 96 | 4 |

A material is stable if its energy relative to the DFT convex hull (ΔE) is zero or negative. Positive values indicate instability.

![The 96 oxides cover 0.0374% of WBM and have an MAE of 32.5280 meV/atom.](media/wbm-results.png)

- Under **Results → Results analysis → Goals**, enter `30` for MAE and click **Save**. The current **32.5280 meV/atom** needs to fall by 2.5280 meV/atom to reach the target.
- In **Model comparison → Baseline**, choose a public model to see the score differences on the same 96 materials. To compare your own checkpoints, run two evaluations under identical conditions in Studio.

Open the leaderboard, select **MAE** and click your MAE rank to jump to your result. On narrow screens, use the metric list on the right. Against 57 public models on the same 96 oxides, CHGNet ranks **52nd for MAE and 54th for F1** out of 58.

![CHGNet ranks 52nd out of 58 on this sample with MAE 32.5280 meV/atom.](media/wbm-rank.png)

<details>
<summary>Why F1 is 0.8000 and how to read the rank</summary>

- The model correctly identified eight of the ten materials that DFT classified as stable. Recall is 80%.
- Of the ten materials the model predicted as stable, eight were stable according to DFT. Precision is also 80%.
- F1, the harmonic mean of precision and recall, is 0.8000. That value would place 42nd on the official unique-prototype leaderboard. It comes from a different set of materials, so it cannot establish a full WBM rank.

</details>

## Materials

1. Choose **Materials → Decision mismatch** to see the four materials.
2. Filter for the two materials that DFT classifies as unstable and the model predicts as stable. Open **Yb₂CrSbO₆**, which has the larger absolute error.

![DFT classifies Yb₂CrSbO₆ and Sr₂CoPtO₆ as unstable. CHGNet predicts both are stable.](media/wbm-materials.png)

## When did the prediction change?

For **Yb₂CrSbO₆** (`wbm-4-26499`), click evaluation **71** below the **Model ΔE** plot on the relaxation trajectory. The dashed line is the DFT reference and the curve shows the model prediction. Play the trajectory to see the 3D structure at each evaluation.

![The stability prediction changes at evaluation 71 during an 80-evaluation relaxation of Yb₂CrSbO₆.](media/relaxation.webp)

| Source | ΔE (meV/atom) | Stability |
|---|---:|---|
| Model at 70 | +3.79 | Unstable |
| **Model at 71** | **−9.63** | **Stable** |
| Model at 80 (final) | −67.26 | Stable |
| DFT reference | +19.68 | Unstable |

The final absolute error is **86.94 meV/atom**. The final maximum force of **0.202 eV/Å** exceeds the 0.05 eV/Å convergence threshold. The forces failed to converge and the stability decision was incorrect.

Return to **Materials** and open **Sr₂CoPtO₆**. Its forces converged, but the stability decision was still incorrect. DFT classifies the material as unstable (+11.29 meV/atom). The model predicts stable (−24.29 meV/atom).

| Force convergence | Agreement | Mismatch | Total |
|---|---:|---:|---:|
| Converged | 83 | 2 | 85 |
| Unconverged | 9 | 2 | 11 |
| Total | 92 | 4 | 96 |

The structure score measures how closely the model's final structure matches the DFT-relaxed structure. An atom mapping may exist even when the score is zero. To see only cases where no mapping was found, filter for failed structure matches in **Materials**.

## All Discovery tasks

At the top of **Results** in the demo, select the example with all Discovery tasks. The WBM MAE of **37.8766 meV/atom** comes from three oxides. Diatomic energy curves and MgO thermal conductivity have separate metrics. The copper molecular dynamics example shows only temperature and pressure because the reference trajectory was unavailable.

![WBM MAE for three oxides and results from the additional example tasks](media/discovery-tasks.png)

## Steel yield strength

Under **Results**, choose the example with steel and three oxides, then open **Steel yield strength**. Select underpredictions to see the 158 of 312 samples where the predicted strength fell below the measured value. Filter for large regression errors in **Materials** to see the 16 samples in the top 5% by absolute error.

![Steel sample counts by direction and magnitude of error](media/steels-residuals.png)

This run used frozen CHGNet 0.3.0 elemental embeddings and a linear predictor fitted on each training fold. A lower MAE means predictions are closer to the measurements.

| Fold 1 | Fold 2 | Fold 3 | Fold 4 | Fold 5 | Mean ± standard deviation |
|---:|---:|---:|---:|---:|---:|
| 181.89 | 154.09 | 142.71 | 155.51 | 148.15 | **156.47 ± 13.50 MPa** |

## Metal classification

In **Results**, select the Matbench visualization example and open the experimental metal classification task. ExtraTrees disagreed with the experimental labels for 558 samples. Of these, 251 were nonmetals that the model classified as metals. Click **251** in the table to see the predicted probability for each sample.

![Selecting the 558 samples where experiment and model disagreed on metal classification](media/metal-confusion.png)

<details>
<summary>Download the walkthrough or the small example</summary>

- [Results analysis video (29 seconds, 1440p MP4)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Results.mp4?v=7ab85d0c51)
- [Three-oxide report (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Example.zip)

</details>

These examples ran on a CPU. The sample was chosen to illustrate disagreements, so its accuracy cannot be generalized to all of WBM.

The example adapts [Janosh Riebesell's Matbench Discovery data](https://doi.org/10.6084/m9.figshare.22715158.v42) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [WBM data sources and changes](wbm.md#data-sources-and-sharing).
