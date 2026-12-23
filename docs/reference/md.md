# Time a molecular dynamics step

Molecular dynamics (MD) uses forces on atoms to update their motion one step at a time. This benchmark measures the actual time your computer takes to calculate one step.

**10 and 80 are the numbers of atoms in the simulation.** The base Yb₂CrSbO₆ cell contains 10 atoms. Doubling it along each of the three axes gives 80 atoms (10 × 2 × 2 × 2). Neither timing contributes to the official Matbench Discovery score.

## Run the benchmark

1. Under **Run experiment → Benchmarks**, enable **Matbench Discovery**. To minimize WBM calculations, enter 1 under **Materials**.
2. Enable **Measure MD speed**. For a first run, keep the defaults of 60 MD steps per cell and a time step Δt of 1 fs, then click **Start evaluation**.
3. Switch between cell sizes under **Results → Runtime → MD time calculator**.

**Δt** is the simulated time covered by one step. At Δt = 1 fs, 1,000 steps represent 1 ps. Multiply the mean seconds per step by 1,000 to estimate how long that simulation will take on your computer.

<details>
<summary>Measure MD speed alone from the terminal</summary>

In a Python 3.12 virtual environment, run `python -m pip install -e ".[chgnet]"`. On Linux or macOS, the following command uses the same settings as the example.

```bash
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
python -m matfm_live.md_speed --model chgnet --device cpu \
  --warmup 10 --steps 60 --dt-fs 1 --temperature-K 300 --seed 42 \
  --out md-timing.json
```

- The CLI defaults to 8 warm-up steps and 50 timed steps. Use `--small-only` for the 10-atom cell alone. Save results to a new file.
- To use a custom model, pass `--model my_model` to call `make_calculator()` or `--model my_model:factory` to specify a function. Use only trusted modules. Return an ASE calculator or a pair of `(calculator, energy_reference)`. The timing benchmark performs no energy reference conversion.
- Configure the device and threads for your calculator yourself. For GPU runs, specify the actual device to allow PyTorch CUDA or MPS synchronization.

```bash
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json -o timings.html
```

Replace the log path with your actual file and check the model and device in the attached timing file.

</details>

## Example results

For each cell, we ran 10 warm-up steps and timed 60 steps with CHGNet 0.3.0. **The 1 ps and 10 ps runtimes are estimates based on those 60 steps.**

| Atoms | Median (s/step) | Mean | 90th percentile | Steps/s | Est. 1 ps | Est. 10 ps |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.134 | 0.141 | 0.151 | 7.092 | 2 min 21 s | 23 min 30 s |
| 80 | 1.151 | 1.229 | 1.611 | 0.813 | 20 min 29 s | 3 h 24 min 53 s |

<details>
<summary>Environment and excluded times</summary>

We used a shared Intel Xeon Platinum 8573C CPU, PyTorch 2.13.0+cpu with one thread, chgnet 0.4.2 and ASE 3.30.0. Each cell required 71 force requests, one for the initial state and 70 for integration.

The table excludes model initialization (8.69 s), initial force evaluation (0.97 s and 7.58 s) and warm-up integration (1.67 s and 14.22 s). Final temperatures were about 513 K for 10 atoms and 441 K for 80 atoms. These short NVE trajectories start from a DFT structure and cannot establish equilibrium properties at 300 K or long-term stability.

</details>

## Independent check over 1,000 steps

Under the same conditions, the 10-atom cell took **141.94 s** for 1,000 timed steps after 10 warm-up steps. That was 0.94 s longer than the 141.00 s estimate above. We timed only 60 steps for the 80-atom cell.

<details>
<summary>Time 1,000 steps for the 10-atom cell and add the result to a report</summary>

```bash
python -m matfm_live.md_speed --small-only --steps 1000 --warmup 10 --dt-fs 1 --out md-check.json
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json --md-check md-check.json -o check.html
```

</details>

## What the benchmark measures

`matfm_live.md_speed` updates positions and momenta with ASE's **Velocity Verlet** integrator. Timings exclude model loading, the first force evaluation, warm-up and file writes. Short runs alone cannot establish long-term energy conservation or predict speed in complex solvent systems.

<details>
<summary>Starting structure, temperature, force requests and timing formulas</summary>

- **Structure.** The benchmark starts from the final DFT structure of [WBM](../wbm.md) material `wbm-4-26499`, Yb₂CrSbO₆. Discovery predictions use the initial WBM structure. Both the 10-atom cell and the 80-atom cell doubled along each axis have periodic boundaries and a fixed cell.
- **Temperature.** Initial velocities follow a Maxwell–Boltzmann distribution. The benchmark removes center-of-mass momentum and sets the initial temperature to 300 K using ASE. Temperature can vary during NVE integration. Warm-up alone does not establish thermal equilibrium.
- **Forces.** The benchmark calculates forces once at the start. Each step reuses previous forces to update positions, requests new forces once and updates momenta. The number of ASE calculator requests may differ from the number of neural network calls in ensembles or internal iterations.
- **Elapsed time.** Each value in `times_s` includes integration, neighbor construction and a new force evaluation. Display updates are excluded. The field `model_load_s` includes imports and model initialization. One calculator runs the two cells in sequence.
- **Time conversion.** Steps per second equals timed steps divided by total measured time. The 90th percentile uses linear interpolation of sorted times. The estimated runtime for 1 ps is `ceil(1000 / dt_fs) × mean_s`.
- **Device comparisons.** Repeat measurements on identical inputs. Other processes, neighbor counts, composition, model precision, hardware and I/O costs affect results. The difference between process CPU time (`measured_process_cpu_s`) and wall time (`measured_wall_s`) alone cannot quantify resource contention.

</details>

## Python integration

```python
from matfm_live.md_speed import benchmark

def show_progress(case_index, step, seconds, rolling_mean_s):
    print(case_index, step, round(seconds, 4), round(rolling_mean_s, 4))

data = benchmark(steps=60, warmup=10, on_step=show_progress)
```

The first `case_index` is 0 and the first timed `step` is 1. The progress callback runs only during timed steps.
