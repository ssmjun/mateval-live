# Choose a model

Start with **CHGNet 0.3.0**, the default model. It supports both Matbench property prediction and WBM crystal stability evaluation.

## Change models in Studio

Choose a model under **Run experiment → Model**. If it’s missing, expand **Can’t find your model?** to upload a file or paste a link.

Studio saves each validated checkpoint on the server and selects it automatically. Keep the same checkpoint folder (`checkpoints/` by default) to reuse saved models after restarting Studio or switching browsers.

![Studio showing CHGNet 0.3.0, its checkpoint filename and the GPU indicator.](media/model-picker.png)

| Model or file | How to select it |
|---|---|
| CHGNet | Select **CHGNet 0.3.0** or **CHGNet r²SCAN**. For custom weights, look for the filename next to the model name. |
| MACE or MatterSim | Look under **Discovery only**. If the model requires installation, install its package and restart Studio. |
| Your CHGNet weights or element embeddings | Drag in one file at a time or use the file picker. |
| Public Hugging Face model | Paste the URL and click **Import**. If a list appears, choose one file and click **Import** again. |
| `.pt` file | Studio stores uploads up to 512 MiB. To evaluate one, register a model on the server that can read the file. |
| Other model | [Register a new model on the server](model-setup.md) |

1. Enable a benchmark under **Benchmarks**. Unsupported tasks appear in gray.
2. For a small WBM run, enter 3 under **Materials** in **Matbench Discovery**.
3. Check the tasks and material count in **Run summary**, then click **Start evaluation**.

## Which model fits your task?

All six public models are available without signing in or requesting access. Each supports **WBM structure relaxation** and **MD speed measurement**.

| Model | Matbench property prediction | WBM stability evaluation |
|---|---|---|
| **CHGNet 0.3.0** | Yes | Yes |
| CHGNet r²SCAN | Yes | No |
| MACE-MPA-0 Medium | No | Yes |
| MACE-MP-0b3 Medium | No | No |
| MatterSim v1.0.0 1M | No | No |
| MatterSim v1.0.0 5M | No | Yes |

The table covers both sample and full Studio runs. In the command-line oxide example (`--wbm-scope preview`), MACE-MPA-0 and MatterSim 5M report only structural scores and force convergence.

<details>
<summary><strong>Why do tasks and stability scores vary by model?</strong></summary>

- **Matbench** uses frozen CHGNet weights to extract features. It trains a new predictor on the training samples in each fold. Studio uses MACE and MatterSim as ASE calculators for relaxation and MD.
- **WBM stability** requires the model and DFT energies to share a reference. Studio applies MP2020 corrections to MACE-MPA-0 and MatterSim 5M in sample and full runs. It leaves stability scores blank for models with an unverified energy reference. Avoid comparing total energies directly across different references.

CHGNet r²SCAN was fine-tuned under different DFT conditions. Compare its structures or features with those of CHGNet 0.3.0. MACE-MPA-0 was trained on MPTrj and sAlex, a different training set from MACE-MP-0b3. For MatterSim, use the same structure to compare runtimes and convergence paths for 1M and 5M.

</details>

## Install and download

Studio runs CHGNet, MACE and MatterSim on GPU (CUDA) only. [Install CUDA-enabled PyTorch and check GPU access](first-run.md) in each model environment.

<details>
<summary><strong>Prepare CHGNet weights</strong></summary>

After the standard installation in a Python 3.12 virtual environment, run `python start.py` to prepare both checkpoints. To prepare the weights alone, run `python scripts/prepare_checkpoints.py`. Add `--include-legacy` only to reproduce experiments that used CHGNet 0.2.0.

</details>

<details>
<summary><strong>Add MACE or MatterSim</strong></summary>

Open a new Python 3.12 virtual environment in the project folder and run **one** of these commands.

**MACE**

```bash
python -m pip install -e ".[all,mace]"
```

**MatterSim**

```bash
python -m pip install -e ".[all,mattersim]"
```

Restart Studio with `python start.py` in that environment.

</details>

<details>
<summary><strong>Use all six models in one Studio instance</strong></summary>

MACE and MatterSim use different versions of `e3nn`. The package `mace-torch==0.3.17` requires `e3nn==0.4.4`, while `mattersim==1.2.5` requires `e3nn>=0.5.0`.

On Linux with Python 3.12, create two virtual environments. Skip the first two lines if you already completed the standard installation and prepared the checkpoints.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m venv .venv-mace
.venv-mace/bin/python -m pip install -e ".[discovery-all,mace]"
python -m venv .venv-mattersim
.venv-mattersim/bin/python -m pip install -e ".[discovery-all,mattersim]"
```

Connect both environments to Studio. For remote access, set up [SSH port forwarding](first-run.md#remote-access) first.

```bash
python -m matfm_live studio --models models.json --checkpoints checkpoints \
  --mace-python .venv-mace/bin/python \
  --mattersim-python .venv-mattersim/bin/python \
  --no-open --port 8765
```

Open the URL printed in the terminal. Studio checks each environment for required packages at startup. It runs one job at a time in a separate process for each model and saves results in a common format.

To check the environment and reference data for all five Discovery tasks in advance, run `.venv-mace/bin/python -m matfm_live check-discovery` or `.venv-mattersim/bin/python -m matfm_live check-discovery`.

</details>

<details>
<summary><strong>Check download sizes and licenses</strong></summary>

The Git repository excludes weights. The official MACE and MatterSim packages download weights to the server on first use. Allow additional space for the packages themselves.

| Model | Weights and location | Terms |
|---|---|---|
| [CHGNet](https://github.com/CederGroupHub/chgnet) | Included in the official package | [License](https://github.com/CederGroupHub/chgnet/blob/main/LICENSE) |
| [MACE](https://github.com/ACEsuit/mace-foundations#readme) | `medium-mpa-0` and `medium-0b3`, about 79.5 MB each in `~/.cache/mace` | [MIT](https://github.com/ACEsuit/mace-foundations/blob/main/LICENSE) |
| [MatterSim](https://github.com/microsoft/mattersim/blob/main/MODEL_CARD.md) | `mattersim-v1.0.0-1M.pth` (about 17.9 MB) and `mattersim-v1.0.0-5M.pth` (about 91.2 MB) in `~/.local/mattersim/pretrained_models` | [MIT](https://github.com/microsoft/mattersim/blob/main/LICENSE.txt) |

Retain the original copyright and license notices when redistributing weights and related code.

</details>

<details>
<summary><strong>Verify weights and reproduce a run</strong></summary>

The MACE and MatterSim presets accept only predefined files. Studio copies the file to a temporary location and loads it only if its SHA-256 matches the [expected value](../examples/public_mlips.py). If a download fails or the digest differs, inspect the cached file on the server.

`manifest.json` records the weight identifier and SHA-256. The MACE and MatterSim entries give the expected digest, so also check that the run succeeded. In papers and reports, record the checkpoint name and version, device, number of structures and evaluations per structure.

**What we tested**

- For each of the four MACE and MatterSim models, we evaluated three WBM oxides on CPU with three evaluations per structure. We also ran three timed MD steps after warm-up on a 10-atom cell.
- With both environments connected to a single Studio instance, we evaluated one WBM structure four times per model and checked the results and checkpoint records.

These checks covered model loading, computation and saving. We did not rank the models by accuracy or speed.

</details>

## Troubleshoot file imports

<details>
<summary><strong>My checkpoint is missing from the list</strong></summary>

Studio shows upload progress, then the path on the server. It selects CHGNet weights and element embeddings automatically after validation.

CHGNet requires a complete `.safetensors` checkpoint up to 8 MiB. Element embeddings use a specific `.json` format up to 1 MiB. Renaming the extension does not convert a file.

If you added the file directly to the server, select **Refresh**. If it is still missing, check the model folder and file extension.

</details>

<details>
<summary><strong>I cannot import a file from a link</strong></summary>

- If Studio flags the URL before import, check the address and file type. Studio sends no external requests while you type and immediately clears URLs containing tokens.
- If an import fails, check the contents and visibility of the file. It must be available without signing in.

If a Hugging Face file is missing from the list, paste its direct URL. For GitHub, use a **Raw** file URL or a release attachment.

Studio shows up to five recent links in the same browser at the same address. Removing a link with `×` leaves the file on the server.

</details>

## UMA

After [requesting access](https://huggingface.co/facebook/UMA) and receiving approval, [connect UMA to your server](model-setup.md#uma) to select it in Studio.
