# Connect a model on the server

To switch weights for a registered model, choose the entry with the matching filename under **Run experiment → Model**. For a new model, follow the steps below.

## Register a new model

This example connects multiple checkpoints to one model. For a model with fixed weights, see [Register a fixed model](studio.md#register-a-fixed-model).

Registered code runs with the permissions of the server account. Use only trusted code and keep private models, checkpoints and internal run logs out of public repositories.

### 1. Implement the function for your task

| Task | Server function | Return value |
|---|---|---|
| WBM structure relaxation | `make_calculator(*, checkpoint, device)` | An ASE calculator |
| Matbench property prediction | `make_model(task, *, checkpoint, device)` | A new predictor on every call |

WBM stability scoring requires an energy reference. Return the reference name alongside your calculator only after validating it.

### 2. Set the display name and file location

Create `models.local.json` in the project folder. To keep the built-in models, copy [models.json](../models.json) and add the `lab_ase` entry below to its `models` array.

```json
{
  "models": [
    {
      "id": "lab_ase",
      "label": "Lab ASE",
      "module": "lab_models.ase_adapter",
      "suites": ["discovery"],
      "devices": ["cpu", "cuda"],
      "checkpoint_dir": "lab_ase",
      "extensions": [".safetensors"]
    }
  ]
}
```

- `label` is the name shown in Studio. `module` is the Python module the server imports.
- If `devices` includes `cuda`, Studio passes `device="cuda"` to the model. Use `["cpu"]` for CPU-only models.
- Place weights in the folder specified by `checkpoint_dir`, here `checkpoints/lab_ase/`.
- For a property predictor, include `matbench` in `suites`. If the model supports specific tasks only, list them explicitly, for example `"tasks": ["matbench_steels"]`. Studio cannot reliably infer task support from model code alone.

### 3. Open Studio

```bash
python -m matfm_live studio --models models.local.json --checkpoints checkpoints
```

1. Under **Run experiment → Model**, select the **Lab ASE** entry with the filename you want.
2. Enable **Matbench Discovery** under **Benchmarks**.
3. For a quick test, enter 1 under **Materials** and click **Start evaluation**.

Restart Studio after editing the configuration. If you just added weights, click **Refresh**.

<details>
<summary>Which files and run details does Studio keep?</summary>

For each run, Studio copies the selected file and passes it as `checkpoint`. If you need additional configuration files, specify their server paths in your Python code. The run record includes the checkpoint name and SHA-256.

</details>

## Evaluate a .pt file

Studio stores uploaded `.pt` files in `checkpoints/uploads/`. It leaves them unopened, never runs them automatically and never overwrites existing files.

1. Use only files you trained yourself or whose origin you have verified. Provide code to construct the model and load its weights.
2. In `models.local.json`, set `extensions` to `[".pt"]` and set `checkpoint_dir` to the name of your model's execution folder.
3. For `lab_ase`, move the file from `checkpoints/uploads/` to `checkpoints/lab_ase/`.
4. Restart Studio if you changed the configuration, then choose the registered model under **Run experiment → Model**.

If you set a custom path with `--checkpoints`, use that path in place of `checkpoints/`. Reserve `uploads/` for storage.

## Add files on the server

Studio rescans the default `checkpoints/` folder every five seconds.

| File | Supported tasks | Device |
|---|---|---|
| `checkpoints/chgnet/chgnet-0.3.0.safetensors` | Matbench property prediction, WBM relaxation and crystal stability, MD speed | GPU (CUDA) |
| `checkpoints/chgnet/chgnet-r2scan.safetensors` | Matbench property prediction, WBM relaxation and force convergence, MD speed | GPU (CUDA) |
| `checkpoints/composition/periodic-pca-3.json` | Matbench property prediction | CPU |
| `checkpoints/composition/periodic-pca-6.json` | Matbench property prediction | CPU |

For a shared folder, use the same path for the setup script's `--out` and Studio's `--checkpoints`.

<details>
<summary>Prepare the default files</summary>

Running `python start.py` prepares example files automatically. To prepare them manually, run the commands below in the project folder. Existing files stay intact.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m matfm_live studio --models models.json --checkpoints checkpoints
```

- For element embeddings alone, install `.[matbench]` and add `--only composition` to the preparation command. Try comparing steel yield strength predictions with the two JSON files.
- Add `--include-legacy` only to reproduce past CHGNet 0.2.0 experiments.

</details>

<details>
<summary>Check for missing files</summary>

- During transfer, append `.part` to the extension. When the transfer finishes, rename the file to a unique name.
- Use real paths for the checkpoint root and each model folder. Studio skips links, hidden files, empty files and files nested in subfolders.
- By default, only the account that created the examples can read or write them. Ask your server administrator about permissions for shared use.
- If Studio takes longer than 30 seconds to download or validate a file, try placing it directly in the server folder.

</details>

## File formats and scoring

<details>
<summary>Save a CHGNet model you trained</summary>

Export only the weights of the trained model (`trained_model`) to a new file (`destination`).

```python
from pathlib import Path
from safetensors.torch import save

destination = Path("new-version.safetensors")
version = "0.3.0"  # Use "r2scan" for the r²SCAN family
state = {name: value.detach().cpu().contiguous()
         for name, value in trained_model.state_dict().items()}
with destination.open("xb") as stream:
    stream.write(save(state, metadata={"chgnet_version": version}))
```

The [CHGNet loader](../examples/chgnet_weights.py) builds the model using the version in the file. Supply a Safetensors file of at most 8 MiB containing the complete `state_dict`. Tensor names, shapes and data types must match the reference, and all values must be finite. Check the graph construction and model settings used during training.

</details>

<details>
<summary>Which metrics can I get with custom weights?</summary>

- **WBM** uses model energies, forces and stresses to relax structures with FIRE. The built-in CHGNet loader computes stability and energy errors against MP2020 only if the version and every tensor match the original 0.3.0 checkpoint. With modified weights, it scores structure and force convergence.
- **Matbench** freezes the [CHGNet](../examples/chgnet_probe.py) weights and extracts features from formulas or structures. It standardizes inputs and fits a new linear predictor on each training fold. Formula-only tasks cannot distinguish different atomic arrangements at the same composition. Check whether pretraining included the evaluation samples.

</details>

<details>
<summary>Create an element embedding JSON file</summary>

Use a file of at most 1 MiB. Set `format` to `element-embedding-v1` and `vectors` to a numeric array in atomic number order with 118 rows and 1–64 columns. Values must be finite with absolute values at most 10⁶.

The [composition model example](../examples/composition_weights.py) standardizes atomic number, period, group and block, then applies PCA to generate element vectors without reading Matbench samples or labels. It uses composition alone even when structures are available. It computes the mean and standard deviation of the vectors weighted by atomic fractions, then trains a new 32-tree ExtraTrees model for each fold.

</details>

## Import from a public URL

| Source | Supported HTTPS URLs |
|---|---|
| Hugging Face | Public model pages, `/tree/main` listings, `/blob/` or `/resolve/` files |
| GitHub | Raw files on `raw.githubusercontent.com`, release assets under `/releases/download/` |

Studio lists up to 30 files per Hugging Face model page. If your file is missing, paste its direct URL.

## UMA

UMA requires access approval and separate code to run the model. Paste its URL into Studio to see the setup instructions.

1. Review the terms and request access on the [Meta UMA model page](https://huggingface.co/facebook/UMA).
2. On your compute server, run `hf auth login` with the [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/en/guides/cli). Verify the approved account with `hf auth whoami`. Keep tokens out of Studio and shared files.
3. Follow the [FAIRChem example](https://github.com/facebookresearch/fairchem#readme) to set up an ASE calculator for materials. Return it from `make_calculator()` and register the model for Discovery in `models.json`.
4. Restart the server and test on a small sample.

Validate the WBM energy reference separately after access approval. Until then, return the calculator alone for structure relaxation.
