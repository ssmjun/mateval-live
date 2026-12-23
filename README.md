# MatEval Live

[한국어로 보기 (Read the Korean version)](https://github.com/ssmjun/mateval-live/tree/main)

Evaluate materials models on Matbench and Matbench Discovery and track predictions and errors in real time.

**[Watch the 49-second WBM tutorial](docs/media/tutorial-mae-5728f9af8c.webp)**　 **[Download the standalone HTML demo (ZIP)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Live-Preview.zip)**

![Atoms move as CHGNet relaxes six oxide structures. Energy traces update at each step, then cyan rings show the DFT positions.](docs/media/wbm-relaxation-ead5705f3c.webp)

Six recorded CHGNet relaxations play side by side. Cyan rings mark the final DFT positions.

## Get started

In Studio, open **Run experiment** and choose your model, checkpoint and benchmarks. Click **Start evaluation** to see **Results** update in real time.

- **Matbench** shows scores and per-sample prediction errors as each fold finishes.
- In the **Matbench Discovery** WBM example, watch atoms move in 3D and track energy and maximum force as the structure relaxes.

The **49-second WBM tutorial** shows how to find the four stability mismatches among 96 oxides in Matbench Discovery. Open Yb₂CrSbO₆ to see the prediction change at step 71 and compare the final atomic positions.

![Select WBM only in Matbench Discovery, filter the four stability mismatches, replay the relaxation of Yb₂CrSbO₆ and overlay its final structure with DFT.](docs/media/tutorial-mae-5728f9af8c.webp)

Unzip the HTML demo, open `MatEval-Live-Preview.html` and click **English**. Select only **Matbench Discovery**. Leave **Materials** at 96 and click **Open example results** to view the saved run.

The demo and your first Studio run use **CHGNet 0.3.0** as an example machine learning interatomic potential (MLIP). In Studio, you can also run other supported MLIPs or use a checkpoint you trained yourself. Both interfaces start in Korean.

### Open Studio

<details>
<summary><strong>Install and launch for the first time</strong> (Linux, Conda, NVIDIA GPU)</summary>

Use a terminal with access to your allocated GPU. If you already cloned the repository, start at `conda create` in the repository folder.

```bash
git clone https://github.com/ssmjun/mateval-live.git
cd mateval-live
conda create -n mateval-live python=3.12 pip
conda activate mateval-live
nvidia-smi
```

The `CUDA Version` in `nvidia-smi` is the highest version the driver supports. PyTorch can use a different compatible CUDA version.

In the [PyTorch installation selector](https://pytorch.org/get-started/locally/), choose **Stable → Linux → Pip → Python**. Under **Compute Platform**, choose a **CUDA** version supported by both your GPU and driver. Run the generated command in the same terminal.

Install Studio and check that PyTorch can access the GPU.

```bash
python -m pip install --no-cache-dir -e ".[all]" &&
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

If you see a CUDA version and `True`, run `python start.py`. On first launch, Studio prepares CHGNet 0.3.0 and opens your browser.

</details>

<details>
<summary><strong>Reopen Studio</strong></summary>

Run this command from the repository folder. If your PyTorch version ends in `+cpu`, [switch to CUDA in the existing environment](docs/first-run.md#replace-cpu-only-pytorch) first.

```bash
conda activate mateval-live && python start.py
```

</details>

### Start with three WBM materials

1. Under **Run experiment → Model**, select **CHGNet 0.3.0**. Studio runs it on GPU (CUDA).
2. Under **Benchmarks**, select **Matbench Discovery**. Leave **Discovery tasks** set to **WBM only (2 tasks)**.
3. Enter 3 under **Materials**. Keep the default of 96 to see **Estimated MAE** during the run.
4. Check the count in **Run summary** and click **Start evaluation**. Studio downloads the WBM data on the first run.

Studio keeps running after you close the browser. Once the evaluation finishes, press `Ctrl+C` in the terminal that launched Studio to stop it.

## Live predictions and results analysis

Open **Results** during a run to check the time remaining, failed calculations and energy outliers.

After 30 valid WBM predictions, **Estimated MAE** shows the mean absolute error so far. Expand it, enter a **Target MAE** and click **Apply** to see how many scenarios meet your target.

![96 oxides. 1. Check the time remaining. 2. Expand Estimated MAE and enter a target. 3. Open Results analysis after the run.](docs/media/studio-forecast-results.png)

When the run finishes, open **Results → Results analysis**.

### Which materials had the largest errors?

Open **Weak spots** and click a sample ID. Materials where DFT and the model disagree on stability appear first.

![1. Select wbm-4-26499. 2. The model predicts stable and DFT indicates unstable. Their ΔE values differ by 86.94 meV/atom. 3. The model changed its prediction at evaluation 71.](docs/media/studio-weakness.png)

### Did the new checkpoint improve predictions?

Repeat the evaluation in Studio, changing only the checkpoint. Under **Model comparison → Baseline**, select **Previous run under the same conditions**. Expand **Newly incorrect** and **Newly correct**.

![Three test predictions. 1. Select the previous run as the baseline. 2. MAE fell from 27.4983 to 11.0450, but F1 fell from 0.6667 to 0. 3. The new model got wbm-1-40871 wrong.](docs/media/studio-previous-run.png)

In the HTML demo, you can compare the saved examples with public model scores only.

### Did the model meet your goals?

Open **Goals**, enter targets for any of MAE, F1 and force convergence rate, then click **Save**. Each field shows whether the model met the target.

![96 oxides. 1. Set goals of MAE at most 30 meV/atom, F1 at least 0.80 and force convergence at least 90%. 2. Save the goals. 3. Only F1 met its target.](docs/media/studio-goals.png)

## Read the results

Choose **Materials → Decision mismatch** to see the four oxides where the model and DFT disagree on stability.

The 96 oxides have a **WBM MAE of 32.53 meV/atom**. Open **Weak spots** to see the difference between the 85 structures whose forces converged (29.76 meV/atom) and the 11 whose forces did not (53.89 meV/atom). These scores apply only to this sample.

[Explore the four stability mismatches in 3D](docs/example.md)

---

<details>
<summary><strong>Experiments and setup</strong></summary>

- [First run, GPU setup and remote access](docs/first-run.md)
- [Switch models and checkpoints](docs/checkpoints.md)
- [Run all five Discovery tasks](docs/discovery-extras.md)
- [Pin a comparison baseline in Studio](docs/studio.md#results-analysis)

</details>

<details>
<summary><strong>Scoring and methods</strong></summary>

- [The 13 Matbench tasks and their metrics](docs/reference/matbench.md)
- [WBM samples and full evaluations](docs/wbm.md)
- [Estimated ranks and public model comparisons](docs/reference/ranking.md)
- [Estimating MD runtime](docs/reference/md.md)
- [How runs work and what gets recorded](docs/reference/design.md)

</details>

<details>
<summary><strong>Video tutorials</strong></summary>

<strong>Set a target MAE and compare model predictions with DFT (29 seconds)</strong>

![Set a target MAE, filter the four stability mismatches and compare model and DFT structures in 29 seconds](docs/media/results-mae-1c6794b53e.webp)

**Download videos (1440p MP4)**

- [Six WBM structure relaxations (6 seconds)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Structures.mp4?v=3cb9d2e87d)
- [WBM stability and structure comparison for 96 oxides (49 seconds)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Live-Tutorial.mp4?v=ece2e42353)
- [Example with all five Discovery tasks (36 seconds)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Discovery-Extras.mp4?v=f52d057a2d)
- [Target MAE and individual materials (29 seconds)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Results.mp4?v=291139cd09)

</details>
