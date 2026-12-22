"""Measure real ASE velocity-Verlet integration speed, separately from FIRE/WBM."""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import time

from .discovery_runner import _load

MATERIAL = 'wbm-4-26499'
DEFAULT_REPEATS = ((1, 1, 1), (2, 2, 2))


def _cpu_name():
    try:
        for line in Path('/proc/cpuinfo').read_text().splitlines():
            if line.startswith('model name'):
                return line.partition(':')[2].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _numbers(times, dt_fs):
    """Use arithmetic mean to compute aggregate throughput, excluding warm-up."""
    if not times or not all(math.isfinite(x) and x > 0 for x in [*times, dt_fs]):
        raise ValueError('Each time and the timestep must be finite and positive')
    values = sorted(times)
    pos = (len(values) - 1) * 0.90
    p90 = values[int(pos)] + (pos % 1) * (values[math.ceil(pos)] - values[int(pos)])
    avg = statistics.fmean(times)
    return dict(steps=len(times), times_s=times, median_s=statistics.median(times),
                mean_s=avg, p90_s=p90, steps_per_s=1 / avg,
                eta_1ps_s=avg * math.ceil(1000 / dt_fs),
                eta_10ps_s=avg * math.ceil(10000 / dt_fs))


def _build(factory, device):
    if factory is not None:
        result = factory()
        return result[0] if isinstance(result, tuple) else result
    import torch
    from chgnet.model.dynamics import CHGNetCalculator

    if device == 'cpu':
        torch.set_num_threads(1)
    return CHGNetCalculator(use_device=device)


def _sync_for(device):
    if str(device).startswith('cuda'):
        import torch
        return lambda: torch.cuda.synchronize(device)
    if str(device).startswith('mps'):
        import torch
        return torch.mps.synchronize
    return lambda: None


class _CountForces:
    """Count requests at the calculator boundary, not the model's internal passes."""
    def __init__(self, calc):
        self.calc = calc
        self.calls = 0

    def get_forces(self, atoms):
        self.calls += 1
        return self.calc.get_forces(atoms)


def _case(calc, repeat, steps, warmup, dt_fs, temperature_K, seed, sync, index, callback, on_warmup=None):
    import numpy as np
    from ase import Atoms, units
    from ase.md.velocitydistribution import Stationary
    from ase.md.verlet import VelocityVerlet

    st = _load('references')[MATERIAL]['structure']
    base = Atoms(symbols=[s['species'][0]['element'] for s in st['sites']],
                 scaled_positions=[s['abc'] for s in st['sites']],
                 cell=st['lattice']['matrix'], pbc=True)
    atoms = base.repeat(repeat)
    rng = np.random.default_rng(seed)
    try:
        from ase.md.velocitydistribution import thermalize_momenta
    except ImportError:  # ASE < 3.29
        from ase.md.velocitydistribution import MaxwellBoltzmannDistribution
        MaxwellBoltzmannDistribution(atoms, temperature_K=temperature_K, force_temp=True, rng=rng)
    else:
        thermalize_momenta(atoms, temperature_K, exact_temperature=True, rng=rng)
    Stationary(atoms, preserve_temperature=True)
    initial_K = float(atoms.get_temperature())
    if on_warmup is not None and warmup:
        on_warmup(index, 0, warmup)
    counter = _CountForces(calc)
    atoms.calc = counter
    with VelocityVerlet(atoms, timestep=dt_fs * units.fs, logfile=None) as dyn:
        sync()
        start = time.perf_counter()
        force = atoms.get_forces(md=True)
        sync()
        initial_force_s = time.perf_counter() - start
        if not np.isfinite(force).all():
            raise ValueError('Non-finite initial force')
        timings, burnin, process = [], [], []
        running_sum = 0.0
        for i in range(warmup + steps):
            sync()
            proc = time.process_time()
            start = time.perf_counter()
            # Feed back the immediately previous force, one new force per step.
            force = dyn.step(force)
            sync()
            elapsed = time.perf_counter() - start
            cpu = time.process_time() - proc
            if not np.isfinite(force).all() or not np.isfinite(atoms.positions).all():
                raise ValueError(f'Non-finite trajectory at integration step {i+1}')
            if i < warmup:
                burnin.append(elapsed)
                if on_warmup is not None:
                    on_warmup(index, len(burnin), warmup)
            else:
                timings.append(elapsed)
                process.append(cpu)
                if callback is not None:
                    running_sum += elapsed
                    callback(index, len(timings), elapsed, running_sum / len(timings))
    if counter.calls != steps + warmup + 1:
        raise RuntimeError('Unexpected count of ASE force evaluations')
    return dict(name='Yb2CrSbO6', atoms=len(atoms), repeat=list(repeat), dt_fs=dt_fs,
                temperature_start_K=initial_K, temperature_end_K=float(atoms.get_temperature()),
                initial_force_s=initial_force_s, warmup_steps=warmup, warmup_times_s=burnin,
                warmup_s=sum(burnin), total_force_calls=counter.calls, measured_force_calls=steps,
                measured_process_cpu_s=sum(process), measured_wall_s=sum(timings),
                **_numbers(timings, dt_fs))


def benchmark(factory=None, model=None, device='cpu', steps=50, warmup=8, repeats=DEFAULT_REPEATS,
              dt_fs=1.0, temperature_K=300., seed=42, on_step=None, on_warmup=None):
    """Report on_warmup(case, completed, total) separately from timed on_step calls."""
    if steps < 1 or warmup < 0 or not all(math.isfinite(v) and v > 0 for v in (dt_fs, temperature_K)):
        raise ValueError('Require steps >=1, warmup >=0, dt_fs and temperature_K positive and finite')
    if not repeats or any(len(r) != 3 or any(not isinstance(i, int) or i < 1 for i in r) for r in repeats):
        raise ValueError('repeats must contain positive (a, b, c) integer tuples')
    created = dt.datetime.now(dt.timezone.utc).isoformat()
    start = time.perf_counter()
    calc = _build(factory, device)
    actual_device = str(getattr(calc, 'device', device))
    sync = _sync_for(actual_device)
    sync()
    load = time.perf_counter() - start
    torch = sys.modules.get('torch')
    threads = torch.get_num_threads() if torch is not None else None
    versions = {}
    for name in ('ase', 'numpy', 'torch', 'chgnet', 'pymatgen', 'mace-torch', 'mattersim'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    label = model or ('CHGNet 0.3.0' if factory is None else getattr(factory, '__name__', type(calc).__name__))
    cases = [_case(calc, r, steps, warmup, dt_fs, temperature_K, seed, sync, i, on_step, on_warmup)
             for i, r in enumerate(repeats)]
    return dict(model=label, device=actual_device, threads=threads, cpu=_cpu_name(), created=created,
                model_load_s=load, cases=cases, versions=versions, seed=seed, material_id=MATERIAL,
                start_structure='DFT relaxed WBM reference', ensemble='NVE', integrator='ASE VelocityVerlet',
                force_calls=sum(c['total_force_calls'] for c in cases),
                temperature_K=temperature_K, dt_fs=dt_fs,
                thread_env={k:os.environ.get(k) for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='chgnet', help='chgnet, trusted module or module:factory')
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--steps', type=int, default=50)
    parser.add_argument('--warmup', type=int, default=8)
    parser.add_argument('--dt-fs', type=float, default=1.)
    parser.add_argument('--temperature-K', type=float, default=300.)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--small-only', action='store_true')
    parser.add_argument('--out', type=Path, default=Path('md-timing.json'))
    args = parser.parse_args(argv)
    if args.out.exists():
        parser.error('Output exists. Choose a new --out path.')
    factory = None
    if args.model != 'chgnet':
        from importlib import import_module
        module, _, attr = args.model.partition(':')
        from .registry import bind_device
        factory = bind_device(getattr(import_module(module), attr or 'make_calculator'), args.device)
    def progress(i, n, elapsed, avg):
        if n % 10 == 0 or n in (1, args.steps):
            print(f'Case {i+1}  {n}/{args.steps}  {avg:.5f} s/step', flush=True)
    data = benchmark(factory=factory, model=args.model if factory else None, device=args.device,
                     steps=args.steps, warmup=args.warmup, dt_fs=args.dt_fs,
                     temperature_K=args.temperature_K, seed=args.seed, on_step=progress,
                     repeats=DEFAULT_REPEATS[:1] if args.small_only else DEFAULT_REPEATS)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
    print(args.out.resolve())


if __name__ == '__main__':
    main()
