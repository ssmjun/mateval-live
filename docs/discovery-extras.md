# Run all five Discovery tasks

The **Materials** count applies only to the two WBM tasks. When you run all five tasks in Studio, the other three use their full datasets and can take a long time.

## Run in Studio

1. Under **Run experiment → Benchmarks**, select **Matbench Discovery**.
2. Under **Discovery tasks**, choose **All tasks (5)**.
3. Enter 3 under **Materials**. To evaluate all of WBM, click **256,963 (Full dataset)**.
4. Start the evaluation.

![Select Matbench Discovery, choose all five tasks, enter 3 under Materials and start the evaluation.](media/studio-discovery.png)

The server downloads missing files as each task starts and verifies cached files before reusing them. No separate check is required. The HTML demo shows saved examples only.

<details>
<summary>Watch the saved small-scale example (36 seconds)</summary>

![Saved example showing results for three oxides and the three additional tasks](media/discovery-extras-b163442baa.webp)

[Example with all five Discovery tasks (MP4, 36 seconds)](https://github.com/ssmjun/mateval-live/raw/refs/heads/english/docs/media/MatEval-Discovery-Extras.mp4?v=f52d057a2d)

</details>

## Dataset sizes

**WBM only (2 tasks)** evaluates crystal stability and structure relaxation. **All tasks (5)** adds the other three tasks.

| Task | Terminal example (`--wbm-scope preview`) | Studio |
| --- | --- | --- |
| Crystal stability | 1–96 oxides | Selected WBM materials |
| Structure relaxation | Same oxides | Same WBM materials |
| Diatomics | H₂, O₂, Si₂ | 87 species |
| Molecular dynamics | 100 steps for copper | 20 ps for each of 8 DynaMat systems |
| Phonons and thermal conductivity | MgO | 103 PhononDB structures |

To try all five tasks on small datasets, use the first command in the terminal section below.

## Read each result

Open **Results → Matbench Discovery → Additional tasks**. The small example labels this section **Additional task examples**.

**WBM MAE** includes only WBM materials with a valid DFT comparison. In the video, the mean absolute error for three oxides is **37.8766 meV/atom**.

| Additional task | Result in the video |
| --- | --- |
| Diatomics | The plot compares energy as a function of interatomic distance with the PBE reference curve. |
| Molecular dynamics | Copper averaged 998.54 K. The difference from the reference is blank because the reference trajectory was unavailable. |
| Phonons and thermal conductivity | For MgO at 300 K, DFT gives 47.93 W/(m K) and the model predicts 21.36 W/(m K). The grid settings affect this small example. |

If a run is partially complete, read the explanation for the affected task. The other results remain available.

The phonon task compares total thermal conductivity. It does not compute the mode-resolved conductivity error used in the official combined score (CPS).

## If the server cannot download the data

**HTTP 403** means the download request was denied. Check whether the server can reach Figshare.

<details>
<summary><strong>Check reference files and dependencies in advance</strong> (optional)</summary>

In the repository folder, activate the Python environment that will run the model and use this command.

```bash
python -m matfm_live check-discovery
```

This checks packages and reference files without running the model. It downloads missing files and verifies checksums. The [seven default files](https://doi.org/10.6084/m9.figshare.22715158.v46) total about 333 MB. Allow extra space for weights and results.

- **Offline server**. Run the check on a connected machine. Copy the `wbm` and `discovery` directories under `~/.cache/matfm_live` to the same location on the server. If you set `MATFM_CACHE`, use that location instead. Verify the files on the server with `python -m matfm_live check-discovery --offline`.
- **Missing packages**. Run `python -m pip install -e ".[discovery-all]"` in the Python environment used for the calculations.

The check cannot establish element coverage, GPU memory requirements or convergence. Use a small example to check energy, force and stress predictions. Scoring WBM stability also requires a compatible energy convention.

</details>

## Commands and methods

<details>
<summary><strong>Run an example or a full evaluation in the terminal</strong></summary>

Start with three oxides.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope preview --limit 3 --steps 80 --out runs/discovery-preview
```

Allow substantial time for all 256,963 WBM materials, molecular dynamics and thermal conductivity calculations.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope full --headless --out runs/discovery-full
```

The default is `--discovery-tasks wbm`. If any task is incomplete, the command preserves the results and exits with code 1.

- See `scores.json` for WBM scores and `discovery.jsonl` for raw predictions.
- See `discovery-tasks.json` for additional task metrics, comparison counts and failed sample IDs. The exported score CSV and JSON also include the additional metrics.

</details>

<details>
<summary><strong>Methods and data sources by task</strong></summary>

### Phonons and thermal conductivity

Model forces on displaced structures yield second- and third-order force constants. A Wigner transport calculation in phono3py then gives the lattice thermal conductivity at 300 K.

- **Example**. The calculation reconstructs rocksalt MgO with a lattice constant of 4.212 Å, using a 2 × 2 × 2 supercell and a 4 × 4 × 4 mesh. The grid settings contribute to the difference from the DFT reference of 47.9311 W/(m K) for mp-1265.
- **Full task**. The calculation uses the supercell and mesh for each [PhononDB structure](https://figshare.com/files/52179965) and the [PBE conductivity reference](https://figshare.com/files/68221426). It applies 0.03 Å displacements to the supplied reference structures without relaxing them. It logs structures with imaginary frequencies or failed calculations and excludes them from the mean.

The symmetric relative difference is `2 × (model − DFT) / (model + DFT)`. Positive values mean the model overpredicts. For multiple samples, the results show both the mean signed difference and the mean absolute difference. The calculation omits the mode-resolved error SRME and the official CPS.

### Molecular dynamics

For the eight [DynaMat v1.0](https://figshare.com/files/72655123) systems, NVT simulations use the reference starting structures and temperatures, a 1 fs time step, seed 0 and a fixed center of mass. The calculation discards the shorter of 1 ps or 25% from the start of the overlapping trajectory interval. It then compares interatomic distance distributions, bond angle distributions, vibrational density of states and pressure. Distribution errors appear as percentages.

**CMDS** requires a complete comparison, including pressure, for all eight systems. It weights vibrational density of states at 30%, bond angles at 20%, pressure at 30% and runtime at 20%, so hardware affects the score.

If the copper example cannot retrieve the reference trajectory, it reports temperature and, if supported, pressure. Comparison scores remain blank. The separate **Measure MD speed** option measures wall time per step.

### Diatomics

Only distances and energies from the [Matbench Discovery PBE reference curves](https://figshare.com/files/70956786) are stored. The dataset excludes Po, At, Rn, Fr and Ra from the original 92 species.

The reference range starts at the first point no more than 5 eV above the energy at 6 Å and ends at 6 Å. Intervals wider than 0.2 Å are subdivided. Model calculations use a 50 Å cubic cell. Each curve is shifted by subtracting its own final energy. Linear interpolation onto 200 common distances gives a mean absolute error per molecule. The final score in eV per molecule weights each successfully evaluated species equally.

### Data sources and interpretation

The implementation draws on the [Matbench Discovery](https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508) evaluation code and [reference file list](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml). The diatomic data are a condensed version of the Matbench Discovery contributors' [original data](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/diatomics-dft.readme.md), used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). External reference files are verified by checksum before reuse.

When diagnosing a local model, check both the number of samples compared and the samples that failed.

</details>
