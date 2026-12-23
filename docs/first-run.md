# Find the largest errors in your first run

Evaluate **312 steel samples and three WBM materials** with CHGNet, then find the predictions that missed the mark.

## Installation

Use a Linux terminal with an NVIDIA GPU allocated to your session. Studio runs CHGNet on GPU (CUDA) only.

Clone the repository, or go to the `matfm-live` folder if you already have a copy.

```bash
git clone https://github.com/ssmjun/matfm-live.git
cd matfm-live
```

Create a Python 3.12 environment once.

```bash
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

The browser opens when the default weights are ready. Click **English** to switch from Korean. Keep the terminal open while the evaluation runs.

## Start the evaluation

Under **Run experiment → Benchmarks**, enable both benchmarks and configure the tasks in each card.

| Setting | Value |
|---|---|
| Model and checkpoint | **CHGNet 0.3.0** (`chgnet-0.3.0.safetensors`) |
| Device | Fixed to GPU (CUDA) |
| Discovery tasks | **WBM only (2 tasks)** |
| WBM scope | Enter 3 under **Materials** (up to 500 steps per structure) |
| Measure MD speed | Off |
| Matbench tasks | **Steel yield strength** only |

Check that **Run summary** shows three WBM materials and one Matbench task with five folds. Click **Start evaluation**. The first run downloads the WBM source data and Matbench data even for a small sample.

If the checkpoint is missing, check `checkpoints/chgnet/` and click **Refresh**.

Three WBM materials are too few for **Estimated MAE** to appear during the run. Open **Results** once the run finishes.

## Inspect the steel predictions

1. In **Results**, check the mean absolute error (MAE) for **Steel yield strength**. A smaller value means the predictions were closer to the measured strengths.
2. Under **Results → Results analysis**, choose **Steel yield strength** and open **Weak spots**. Click the first sample ID to see the fold and prediction for the largest error.
3. Under **Materials**, filter for large regression errors to see the top 5% by absolute error.

In the saved CPU example, the five-fold mean MAE was **156.47 MPa**, an estimated rank of 16th out of 17 as of December 22, 2026. This score reflects both the frozen CHGNet features and a linear predictor trained on the training split of each fold.

## Inspect the WBM results

1. Under **Results → Matbench Discovery**, open the structure viewer and select a material.
2. In the relaxation trajectory, check **Model ΔE** against zero. A final value at or below zero indicates stability. A positive value indicates instability.
3. Check whether the final maximum force is below the 0.05 eV/Å threshold. Press play to compare the model trajectory with the fixed final DFT structure on the right. Drag either view to rotate both.

For a case where the decision changes, open **Results → Steel and three oxides** in the HTML demo. For `wbm-4-26499`, the model’s ΔE changes from +3.79 at evaluation 70 to −9.63 meV/atom at 71. DFT classifies this material as unstable.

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
3. Under **Run experiment → Model**, select **CHGNet r²SCAN** and run the same evaluation again.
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

For **venv**, replace the Conda setup step with these commands. Install CUDA-enabled PyTorch and Studio in the activated environment using the steps above.

```bash
python3.12 -m venv .venv &&
source .venv/bin/activate
```

Reopen Studio with `.venv/bin/python start.py`.

**On a CPU-only machine**, choose a CPU model such as **Element embeddings** in Studio. To run CHGNet on CPU, use `--device cpu` in the [WBM command-line examples](wbm.md).

## Installation errors

| Message | What to do |
|---|---|
| `+cpu` or `None False` | This PyTorch build has no CUDA support. Follow **Replace CPU-only PyTorch** below. |
| CUDA version and `False` | Run `nvidia-smi` in the same terminal to check the GPU and driver. On a shared server, check the GPU allocation and `CUDA_VISIBLE_DEVICES` too. |
| `python3.12: command not found` or missing `.venv/bin/activate` | Create a Python 3.12 environment with Conda. Avoid installing packages in `(base)`. |
| `No space left on device` | Check free space, inode availability and the pip cache with the commands below. On a shared server, check your disk quota too. |
| `No module named 'safetensors'` | If installation stopped, fix the underlying issue, activate the dedicated environment and resume from the failed step. |

### Replace CPU-only PyTorch

Stop Studio and keep the environment that runs your model active. PyTorch `2.13.0+cpu` already satisfies CHGNet’s version requirement, so repeating `pip install -e ".[all]"` can leave the CPU build in place.

```bash
python -m pip cache info
df -h "$HOME" "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
df -i "$HOME" "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
```

If space is tight, clear the pip cache shown above. This removes cached downloads and wheels for all environments using that cache. Installed packages, checkpoints and WBM data stay in place. Clearing a cache on a different disk may not free space for installation.

```bash
python -m pip cache purge
df -h "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
```

On an H200 with Linux driver `580.65.06` or newer, specify `+cu130` to keep PyTorch 2.13.0. Run the following in a terminal with a GPU allocated to test a small tensor operation.

```bash
python -m pip install --no-cache-dir "torch==2.13.0+cu130" --index-url https://download.pytorch.org/whl/cu130 &&
python -m pip check &&
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available()); print(torch.cuda.get_device_name(0), torch.ones(1, device='cuda').sum().item())"
```

Look for `2.13.0+cu130 13.0 True`, your GPU name and the result `1.0`. Then restart Studio with `python start.py`.

### Preview the interface

With Python 3.11 or later, run `python start.py --models models.json` to skip default weight preparation. Add `--no-open --port 8765` for remote access. Evaluations still require the model's dependencies.

## Remote access

For calculations on a server, replace `my-gpu` with your SSH host alias and choose a free port in place of `8765`. Each machine uses `127.0.0.1` to refer to itself.

Connect from your **laptop**.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 my-gpu
```

On the **server**, replace `python start.py` with the following command.

```bash
python start.py --no-open --port 8765 --out "$HOME/matfm-runs"
```

Open the full address printed in the terminal in your **laptop browser**. Keep that address private. For simultaneous users, assign each person a separate port and use it in both places in their SSH command and in their Studio command.
