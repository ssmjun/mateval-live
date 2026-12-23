# MatEval Live

[한국어로 보기](https://github.com/ssmjun/matfm-live/tree/main)

Run materials models on Matbench and Matbench Discovery and watch predictions come in. After a run, compare checkpoints to see which materials changed from stable to unstable or vice versa.

**[Download the standalone HTML demo (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Preview.zip)**

Studio and the demo open in Korean by default. Click **English** to switch languages. The screenshots and videos in this guide use Korean.

Unzip the download and open `MatEval-Live-Preview.html`. Under **Run experiment → Benchmarks**, select only **Matbench Discovery** and click **Open example results**.

Choose **Materials → Decision mismatch** to see the four oxides out of 96 where the model and DFT disagree on stability.

![A 29-second walkthrough comparing MAE with targets of 50, 30 and 20 meV/atom and finding the four mismatches](docs/media/results-mae-aaad4712a8.webp)

## Get started

The demo and your first run use **CHGNet 0.3.0** as an example machine learning interatomic potential (MLIP). Studio also supports other MLIPs and checkpoints you trained yourself.

The HTML demo shows saved results. To run an evaluation, open Studio.

### Open Studio

<details>
<summary><strong>Install and launch for the first time</strong> (Linux, Conda, NVIDIA GPU)</summary>

If you already cloned the repository, start at `conda create` inside `matfm-live`. On the first launch, Studio prepares CHGNet 0.3.0 and opens your browser.

```bash
git clone https://github.com/ssmjun/matfm-live.git &&
cd matfm-live &&
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live
```

This example uses **CUDA 13.0** on a Linux GPU server such as an H200 with driver `580.65.06` or newer. For other configurations, replace the first command with the one from the [PyTorch installation selector](https://pytorch.org/get-started/locally/).

```bash
python -m pip install --no-cache-dir "torch==2.13.0+cu130" --index-url https://download.pytorch.org/whl/cu130 &&
python -m pip install --no-cache-dir -e ".[all]" &&
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

When you see a CUDA version and `True`, run `python start.py` to open Studio.

</details>

<details>
<summary><strong>Reopen Studio</strong></summary>

Run this command from `matfm-live`. If your PyTorch version ends in `+cpu`, [switch to CUDA in the existing environment](docs/first-run.md#replace-cpu-only-pytorch) first.

```bash
conda activate matfm-live && python start.py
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

![The 96-oxide run. Set an MAE target while the run is in progress, then compare errors by force convergence in Weak spots.](docs/media/studio-forecast-results.png)

When the run finishes, open **Results → Results analysis**.

### Which materials had the largest errors?

Open **Weak spots** and click a sample ID. Materials where DFT and the model disagree on stability appear first.

![For wbm-4-26499, DFT classifies the material as unstable and the model predicts stable. Their ΔE values differ by 86.94 meV/atom.](docs/media/studio-weakness.png)

### Did the new checkpoint improve predictions?

Repeat the evaluation in Studio, changing only the checkpoint. Under **Model comparison**, select the previous run as the baseline. Expand the lists of predictions that changed from correct to incorrect and vice versa.

![In a test with three oxides, MAE fell from 27.4983 to 11.0450 meV/atom, but F1 fell from 0.6667 to 0. The model got wbm-1-40871 wrong this time.](docs/media/studio-previous-run.png)

In the HTML demo, you can compare the saved examples with public model scores only.

### Did the model meet your goals?

Open **Goals**, enter targets for any of MAE, F1 and force convergence rate, then click **Save**. Each field shows whether the model met the target.

![The 96-oxide run met only the F1 target. The goals were MAE at most 30 meV/atom, F1 at least 0.80 and force convergence at least 90%.](docs/media/studio-goals.png)

## Read the results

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

<strong>Saved example with three oxides and 312 steel samples (49 seconds)</strong>

![Launch Studio, select tasks and compare stability predictions with DFT](docs/media/tutorial-mae-61b5083dac.webp)

**Download videos (1440p MP4)**

- [Steel and oxide example (49 seconds)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Tutorial.mp4?v=eaac2a444c)
- [Example with all five Discovery tasks (36 seconds)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)
- [Target MAE and individual materials (29 seconds)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Results.mp4?v=7ab85d0c51)

</details>
