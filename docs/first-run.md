# Find the largest errors in your first run

Evaluate **312 steel samples and three oxides** with CHGNet, then find the predictions that missed the mark.

## Installation

These steps use Linux, Conda and a CPU. If Studio is open, skip this section.

Clone the repository, or go to the `matfm-live` folder if you already have a copy.

```bash
git clone https://github.com/ssmjun/matfm-live.git
cd matfm-live
```

Create a Python 3.12 environment once and launch Studio.

```bash
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

The browser opens when the default weights are ready. Click **English** to switch from Korean. Keep the terminal open while the evaluation runs.

## Start the evaluation

In **Run experiment → Benchmarks**, selecting a benchmark opens its task settings. Select both benchmarks and reduce the number of materials in **Oxide example** from 96 to 3.

| Setting | Choose |
|---|---|
| Model and checkpoint | **CHGNet 0.3.0** · `chgnet-0.3.0.safetensors` |
| Device | **CPU** |
| Discovery tasks | **WBM only (2 tasks)** |
| WBM scope | **Oxide example** · 3 materials · 80 evaluations per structure |
| Measure MD speed | Off |
| Matbench tasks | **Steel yield strength** only |

Check that **Run summary** shows three oxides and one Matbench task with five folds. Click **Start evaluation**. Studio downloads the Matbench data on the first run.

- If the checkpoint is missing, check `checkpoints/chgnet/` and click **Refresh**.
- A custom WBM sample or full evaluation downloads the source dataset. Check available disk space first.

Three oxides are too few for **Estimated MAE** to appear during the run. Open **Results** once the run finishes.

## Inspect the steel predictions

1. In **Results**, check the mean absolute error (MAE) for **Steel yield strength**. A smaller value means the predictions were closer to the measured strengths.
2. Under **Results → Results analysis**, choose **Steel yield strength** and open **Weak spots**. Click the first sample ID to see the fold and prediction for the largest error.
3. Under **Materials**, filter for large regression errors to see the top 5% by absolute error.

In the CPU example, the five-fold mean MAE was **156.47 MPa**, an estimated rank of 16th out of 17 as of December 22, 2026. This score reflects both the frozen CHGNet features and a linear predictor trained on the training split of each fold.

## Inspect the oxides

1. Under **Materials → Decision mismatch**, choose the case where DFT says unstable and the model predicts stable. Open `wbm-4-26499`.
2. On the **Model ΔE** plot for the relaxation trajectory, click evaluation **71**. The prediction changes from unstable at 70 (+3.79) to stable at 71 (−9.63). DFT classifies the material as unstable (+19.68 meV/atom).
3. Check the maximum force at evaluation 80. The final value of 0.202 eV/Å exceeds the convergence threshold of 0.05 eV/Å. Play the predicted trajectory and compare it with the DFT structure.

Open the leaderboard under **Results → Matbench Discovery** to see the sample rank. In the CPU example, CHGNet scored **F1 0.6667 and tied for 52nd out of 58** on three oxides. The trajectory can vary with the computing environment. These samples were chosen to illustrate disagreements, so they cannot establish a full Discovery ranking.

## Save and share

| Goal | Where to go |
|---|---|
| Reopen results without a server | **Export → Full HTML report** |
| Share the selected samples | Filter in **Materials**, then export the filtered CSV |
| Reopen a run in Studio | **Run experiment → Previous runs → Open results** |

Find scores (`scores.csv`), timings (`timing.csv`) and model weights and environment details (`manifest.json`) in `studio-runs/<run ID>/`. Confirming **Delete** permanently removes that run's results. The checkpoints remain available.

## Try another checkpoint

1. Under **Results → Results analysis**, choose **Steel yield strength**.
2. In **Model comparison**, pin the current run as your baseline.
3. In **Run experiment → Model → Checkpoint**, change only the weights. Run the same evaluation again.
4. In **Model comparison**, see how the error changed for each steel sample.

## Reopen Studio

Run this command in `matfm-live`.

```bash
conda activate matfm-live && python start.py
```

<details>
<summary>Update to the latest version</summary>

In the Conda environment you created earlier, run the following commands.

```bash
git pull --ff-only &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

</details>

## Other environments

**venv** works on Linux or macOS with Python 3.12. On macOS, omit `--index-url https://download.pytorch.org/whl/cpu`.

```bash
python3.12 -m venv .venv &&
.venv/bin/python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
.venv/bin/python -m pip install --no-cache-dir -e ".[all]" &&
.venv/bin/python start.py
```

Reopen Studio with `.venv/bin/python start.py`.

**GPU** users should create a fresh environment and replace the CPU torch installation line with the CUDA command from the [PyTorch installation selector](https://pytorch.org/get-started/locally/). Keep the trailing `&&`. With venv, use `.venv/bin/python -m pip` for installation and `.venv/bin/python` for the check below.

Run the check in a terminal with a GPU allocation. If it prints `True`, set the device to **CUDA** in Studio.

```bash
python -c "import torch; print(torch.cuda.is_available())"
```

## Installation errors

| Message | What to do |
|---|---|
| `python3.12: command not found` or missing `.venv/bin/activate` | Create a Python 3.12 environment with Conda. Avoid installing packages in `(base)`. |
| `No space left on device` | Check free space, inode availability and the pip cache with the commands below. On a shared server, check your disk quota too. |
| `No module named 'safetensors'` | If installation stopped, fix the underlying issue, activate the dedicated environment and resume from the failed step. |

```bash
df -h . "$HOME" "${TMPDIR:-/tmp}"
df -i . "$HOME" "${TMPDIR:-/tmp}"
python -m pip cache info
```

### Preview the interface

With Python 3.11 or later, run `python start.py --models models.json` to skip default weight preparation. Add `--no-open --port 8765` for remote access. Evaluations still require the model's dependencies.

## Remote access

For calculations on a server, replace `my-gpu` with your SSH host alias and choose a free port in place of `8765`. Each machine uses `127.0.0.1` to refer to itself.

Connect from your **laptop**.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 my-gpu
```

On the **server**, replace the final `python start.py` line in the installation instructions with the following command.

```bash
python start.py --no-open --port 8765 --out "$HOME/matfm-runs"
```

Open the full address printed in the terminal in your **laptop browser**. Keep that address private. For simultaneous users, assign each person a separate port and use it in both places in their SSH command and in their Studio command.
