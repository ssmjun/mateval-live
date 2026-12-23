# Run experiments in your browser

If you installed Studio with Conda, open it from the `matfm-live` folder. Select **English** in the dashboard to switch from Korean.

```bash
conda activate matfm-live && python start.py
```

## First run

1. Under **Run experiment → Model**, select **CHGNet 0.3.0**. Studio runs it on GPU (CUDA).
2. Under **Benchmarks**, select **Matbench Discovery**. Leave **Discovery tasks** set to **WBM only (2 tasks)**.
3. Enter 3 under **Materials**. Keep the default of 96 to see **Estimated MAE** during the run.
4. Check the count in **Run summary** and click **Start evaluation**. Studio downloads the WBM data on the first run.

## Monitor a run

Confirm **Stop run** to stop only the current evaluation. Studio stays open and saves the run as **Interrupted** in **Previous runs**. It won’t resume automatically.

Open **Results** to check the time remaining, failed calculations and energy outliers. After 30 valid WBM predictions, expand **Estimated MAE**, enter a **Target MAE** and click **Apply**.

In **Materials**, click the reference, prediction or absolute error column heading to sort by that value. Click again to reverse the order.

<details>
<summary>How to read the estimate and the target scenarios</summary>

**Estimated MAE** is the mean absolute error so far. Studio divides the predictions into 3–12 consecutive groups in evaluation order. Each scenario assumes that the remaining materials will have the same mean error as one of those groups. Studio shows how many scenarios meet your target. The count depends on evaluation order and does not represent a probability.

Studio estimates time remaining for each task from completed materials or folds. Measured MD timings exclude warmup steps.

</details>

## Results analysis

After the run, open **Results → Results analysis**. If you evaluated multiple tasks, choose one first.

![For 96 oxides, open Results analysis, choose Model comparison, select the public model MACE-MP-0 as the baseline and pin it. CHGNet has a 1.1113 meV/atom lower MAE and a 0.0421 lower F1.](media/studio-model-comparison.png)

| Goal | How to do it |
|---|---|
| Compare against a fixed baseline | Under **Model comparison → Baseline**, choose a saved run or public model and pin it. |
| Use this run as the baseline for the next experiment | In **Model comparison**, pin the current run. Change only the checkpoint and repeat the evaluation. |
| Find materials with large errors | Under **Weak spots**, click a sample ID. |
| Check your targets | Under **Goals**, enter only the targets you need and click **Save**. To clear a target, leave it blank and save. |

When **comparing your own runs**, click the ID of a sample whose classification or error changed. If both runs saved WBM structures, **Compare structures** shows them side by side. Public model comparisons like the one above show aggregate metrics only.

<details>
<summary>Switch baselines or find a previous run</summary>

By default, **Baseline** uses the previous run with the same evaluation conditions. To change a pinned baseline, unpin it and choose another run or the previous best. The best run has the lowest MAE for WBM and regression, or the highest ROC AUC for classification.

Studio stores pinned baselines and goals per task in the current browser at the current server address. Changing the port may hide them. Saved HTML reports cannot load other local runs.

### What makes two runs comparable?

Studio recalculates scores for both completed runs and checks the task, sample IDs, reference values and set of valid predictions. Matbench folds must match. WBM runs must also use the same scope, relaxation settings and energy convention.

- **Change** is the current value minus the baseline. Runtime includes model setup and is comparable only on the same device type.
- Studio excludes samples missing from both runs. Each category shows up to five samples with the largest changes in absolute error. Structure comparisons use the last saved coordinates from each run.
- For public models, Studio uses scores on the same WBM sample or the unique-prototype leaderboard for a full run. Relaxation settings may differ.

</details>

<details>
<summary>How Weak spots groups samples</summary>

For WBM, Studio groups materials by force convergence, proximity to the DFT stability boundary (ΔE from −20 to +20 meV/atom), element and recorded DFT space group. For Matbench, it uses folds and elements.

Comparisons require at least five samples inside and five outside each group. For elements, space groups and folds, Studio shows only the group with the highest MAE or misclassification rate above the overall average in each category. A material can belong to several element groups. Matbench group metrics pool samples, so they can differ from the official fold averages.

</details>

## Evaluate a different model

Select **CHGNet 0.3.0** or **CHGNet r²SCAN** under **Run experiment → Model**. Studio loads the corresponding checkpoint. For custom weights, look for the filename next to the model name. Open **Add checkpoint** to upload a file or import a link.

Studio runs CUDA-capable models on the GPU. The evaluation stops if the GPU is unavailable. CPU-only models such as element embeddings run on the CPU.

[Add your own weights](checkpoints.md)

## Run settings

Both benchmarks start unchecked. Select one under **Benchmarks** to reveal its settings inside the same card. You can select both if the model supports them.

### Matbench Discovery

The default **WBM only (2 tasks)** evaluates crystal stability and structure relaxation. Enter a count under **Materials** or click **256,963 (Full dataset)**. The same count gives you the same WBM materials each time.

With **All tasks (5)**, the three additional tasks use their full datasets regardless of the WBM count.

**Measure MD speed** is an optional timing test. It shows how the time per step changes when you increase the size of a cell from 10 to 80 atoms of the same material.

### Matbench

Under **Matbench tasks**, select the properties to predict. Studio evaluates each task on its five official folds.

<details>
<summary>Separate model environments and server options</summary>

To run all five Discovery tasks in a separate model environment, run `python -m pip install -e ".[discovery-all]"` there too.

For the composition example alone, use the following commands.

```bash
python -m pip install -e ".[matbench]"
python scripts/prepare_checkpoints.py --only composition
python -m matfm_live studio --models models.json
```

To open the browser yourself, add `--no-open` to the launch command and open the printed address on the same computer. The default output folder is `studio-runs/`. Set another with `--out PATH`.

</details>

## Run history and shutdown

- Under **Run experiment → Previous runs**, find a run by start time and click **Open results**.
- Review **Results → Report** and save it with **Export → Full HTML report**.
- The terminal displays the path when Studio saves `report.html`, whether the browser is open or closed.
- Confirming **Delete** permanently removes the results and history for that run. Checkpoints remain available. You cannot delete an active run.
- **Calculations continue when you close the browser.** To shut down Studio, press `Ctrl+C` in the terminal that launched it. This can interrupt an active evaluation.

<details>
<summary>Saved files and server management</summary>

- The run folder contains task-specific JSONL files, `manifest.json`, `scores.json`, `scores.csv`, `timing.csv` and `report.html`. Measuring MD speed also produces `md-timing.json`.
- Keep `<run ID>.studio.json` for run history and status. Results from the standard CLI do not appear in Studio automatically.
- `20261222_18h26m` means December 22, 2026 at 18:26 Korean time. Older records without a time zone are marked as server time.
- The server accepts one job at a time. It listens on 127.0.0.1 and generates a new URL path at each launch. Keep the address, credentials, run history, checkpoints and personal settings private.
- Returning to **Materials** with the back button restores your search, filters and scroll position. **Dark mode** persists in the same browser at the same address. Printouts and PDFs use a light background.

</details>

## Troubleshooting

File and link errors appear below the input. **Results** suggests fixes for evaluation errors. Check the server terminal for the original error. Studio does not send logs to external AI services.

## Register a fixed model

Model modules run with your local user permissions. Register only code you have reviewed. To switch between weights, [register a model that accepts checkpoints](model-setup.md).

<details>
<summary>Add a fixed model to models.json</summary>

This example registers one model. To keep the bundled examples, append the entry to your existing `models` array.

```json
{
  "models": [
    {
      "id": "our_model",
      "label": "Our model",
      "module": "examples.my_model",
      "suites": ["matbench", "discovery"]
    }
  ]
}
```

```bash
python -m matfm_live studio --models models.json
```

- Set `module` to your dotted Python module name. Configure the checkpoint and device inside the factory function.
- For [Matbench](reference/matbench.md#connect-your-model), implement `make_model(task)` or the appropriate `make_regressor()` and `make_classifier()` functions. Use `["matbench"]` if you only predict properties.
- If you provide only an [ASE calculator](wbm.md#connect-your-model), set `suites` to `["discovery"]` and implement `make_calculator()`.
- Start `id` with an English letter. Use up to 64 letters, digits, hyphens or underscores. The names `baseline`, `chgnet` and `both` are reserved. Restart the server after editing the registry.

</details>
