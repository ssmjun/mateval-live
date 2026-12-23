"""Command line entry point. Imports heavy dependencies only on relevant runs."""
from __future__ import annotations

import argparse
import datetime as dt
from contextlib import ExitStack
import importlib
import importlib.metadata
from functools import partial
import json
import platform
import secrets
import sys
import traceback
import webbrowser
from pathlib import Path

from . import __version__
from .audit import assess, write_reports
from .diagnostics import issue_fields, safe_kind
from .record import Recorder, page, read_logs, serve

_PUBLIC_MLIPS = ("examples.mace_mpa", "examples.mace_mp",
                 "examples.mattersim_1m", "examples.mattersim_5m")


def plan(model, suite, task="matbench_expt_gap", *, checkpoint=None, device="cpu"):
    from .matbench_runner import CLASSIFICATION
    predict = "make_classifier" if task in CLASSIFICATION else "make_regressor"
    if model in ("baseline", "chgnet", "both"):
        if checkpoint is not None:
            raise ValueError("Choose a checkpoint-enabled adapter module")
        defaults = {"baseline": ["matbench"], "chgnet": ["discovery"],
                    "both": ["discovery", "matbench"]}[model]
        factories = dict.fromkeys(defaults)
    else:
        name, sep, attr = model.partition(":")
        module = importlib.import_module(name)
        if sep:
            if suite == "auto":
                raise ValueError("For module:factory please add --suite matbench or --suite discovery")
            factories = {suite: getattr(module, attr)}
        else:
            factories = {key: getattr(module, method)
                         for key, method in (("discovery", "make_calculator"),
                                             ("matbench", predict))
                         if hasattr(module, method)}
            if hasattr(module,"make_model"):
                factories["matbench"] = partial(module.make_model, task)
                factories["matbench"].__name__ = "make_model"
        if any(not callable(fn) for fn in factories.values()):
            raise TypeError("A model factory must be callable")
    if suite != "auto":
        factories = {k: fn for k, fn in factories.items() if k == suite}
    if not factories:
        raise ValueError("No compatible factory. Provide a compatible make_regressor(), make_classifier() or make_calculator().")
    if checkpoint is not None:
        # Bind only explicit checkpoint adapters. Legacy factories remain zero-argument.
        for name, fn in factories.items():
            factories[name] = partial(fn, checkpoint=checkpoint, device=device)
            factories[name].__name__ = getattr(fn, "__name__", type(fn).__name__)
    elif "discovery" in factories:
        from .registry import bind_device
        factories["discovery"] = bind_device(factories["discovery"], device)
    return factories


def schedule(args):
    from .matbench_runner import TASKS
    tasks = list(TASKS) if args.task == 'all' else [t.strip() for t in args.task.split(',')]
    unknown = set(tasks)-TASKS.keys()
    if unknown:
        raise ValueError("Unknown tasks: " + ", ".join(sorted(unknown)))
    if len(set(tasks)) != len(tasks):
        raise ValueError("Choose each task once")
    jobs = {}
    for task in tasks:
        try:
            options = plan(args.model, args.suite, task,
                           checkpoint=args.checkpoint, device=args.device)
        except ValueError as exc:
            if len(tasks)==1 or 'No compatible' not in str(exc):
                raise
            options = {}
        if args.model_id and args.suite == "auto" and set(options) != {"matbench","discovery"}:
            raise ValueError("Registered model lacks a requested suite or task factory")
        if 'discovery' in options:
            jobs['discovery'] = ('discovery', 'WBM', options['discovery'])
        if 'matbench' in options:
            jobs[task if len(tasks)>1 else 'matbench'] = ('matbench', task, options['matbench'])
        elif len(tasks)>1 and args.suite!='discovery' and args.model!='chgnet':
            jobs[task] = ('unsupported', task, None)
    if not jobs or all(v[0]=='unsupported' for v in jobs.values()):
        raise ValueError('No compatible task factories found')
    return jobs


def _check_cuda(model, jobs):
    # Other adapters may implement GPU support without PyTorch. The mixed
    # built-in model runs only ExtraTrees when just Matbench is selected.
    if model not in ("chgnet", "examples.chgnet_probe", "examples.chgnet_weights", *_PUBLIC_MLIPS):
        if model != "both" or "discovery" not in jobs:
            return
    import torch

    if torch.version.cuda is None:
        raise RuntimeError("Torch not compiled with CUDA enabled")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available in this worker")


def metadata(args):
    versions = {}
    for name in ("pymatgen", "moyopy", "ase", "scikit-learn", "torch", "chgnet", "numpy", "scipy", "mace-torch", "mattersim"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    checkpoint = args.checkpoint.name if args.checkpoint is not None else None
    digest = args.checkpoint_sha256
    if args.model in _PUBLIC_MLIPS and checkpoint is None:
        # The preset is selected before download. The loader verifies the pin
        # before construction, and a failed run cannot receive a score.
        try:
            from examples.public_mlips import CHECKPOINTS
        except ImportError:
            pass
        else:
            checkpoint, digest = CHECKPOINTS.get(args.model, (None, None))
    return dict(version=__version__, created=dt.datetime.now(dt.timezone.utc).isoformat(),
                python=platform.python_version(), versions=versions, model=args.model,
                model_id=args.model_id or args.model,
                checkpoint=checkpoint, checkpoint_sha256=digest, suite=args.suite,
                task=args.task, device=args.device, limit=args.limit, steps=args.steps, wbm_scope=args.wbm_scope,
                discovery_tasks=args.discovery_tasks)


def execute(job, factory, args, emit):
    if job == "discovery":
        if args.wbm_scope == "preview":
            from .discovery_runner import run
            run(emit, factory=factory, limit=args.limit, steps=args.steps, device=args.device)
        else:
            from .wbm_eval import run
            run(emit, factory, args.device, args.wbm_scope, args.limit, args.model, args.out)
    elif job == "matbench":
        from .matbench_runner import run
        run(emit, factory=factory, task=args.task)


def md_session(log, args, factory):
    from .md_speed import benchmark
    progress = log.folder / "md-progress.json"
    def observe(i,n,seconds,mean,**stage):
        state = dict(atoms=(10,80)[i],step=n,steps=args.md_steps,dt_fs=args.dt_fs,
                     mean=mean,last_s=seconds,**stage)
        log.extra["measuring"] = state
        tmp = progress.with_suffix(".tmp")
        tmp.write_text(json.dumps(state),encoding="utf8")
        tmp.replace(progress)
    def warming(i, completed, total):
        observe(i, 0, 0, 0, warmup_done=completed, warmup_total=total)
    observe(0,0,0,0)
    label = args.model if factory else None
    try:
        data = benchmark(factory=factory, model=label, device=args.device, steps=args.md_steps,
                         warmup=10, dt_fs=args.dt_fs, on_step=observe, on_warmup=warming)
        dest = log.folder / "md-timing.json"
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,allow_nan=False),encoding="utf8")
        tmp.replace(dest)
        log.extra['md'] = data
        for case in data['cases']:
            atoms, secs, steps = case['atoms'], case['mean_s'], case['steps']
            print(f"MD {atoms} atoms {secs:.5f} s/step, {steps} steps "
                  f"physical {steps*args.dt_fs*1e-15:.6g} s, wall {case['measured_wall_s']:.3f} s")
    finally:
        log.extra.pop("measuring", None)
        progress.unlink(missing_ok=True)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0]=="studio":
        from .studio import main as studio
        return studio(argv[1:])
    parser = argparse.ArgumentParser(prog="matfm-live", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("studio", help="Launch local model selection and execution")
    check = sub.add_parser("check-discovery", help="Check dependencies and cache full Discovery data without model inference")
    check.add_argument("--offline", action="store_true", help="Only verify previously downloaded data")
    run = sub.add_parser("run", help="Evaluate a trusted local Python model")
    run.add_argument("--model", required=True, help="baseline, chgnet, both, a module, or module:factory")
    run.add_argument("--checkpoint", type=Path, help="Single weight file for a checkpoint-aware adapter")
    run.add_argument("--model-id", help=argparse.SUPPRESS)
    run.add_argument("--checkpoint-revision", help=argparse.SUPPRESS)
    run.add_argument("--checkpoint-scratch", type=Path, help=argparse.SUPPRESS)
    run.add_argument("--suite", choices=["auto", "discovery", "matbench"], default="auto")
    run.add_argument("--task", default="matbench_expt_gap", help="Task ID, comma-separated IDs, or all")
    run.add_argument("--device", default="cpu")
    run.add_argument("--discovery-tasks", choices=["wbm", "all"], default="wbm",
                     help="Run WBM alone or also evaluate diatomics, molecular dynamics and thermal conductivity.")
    run.add_argument("--wbm-scope", choices=["preview", "sample", "full"], default="preview",
                     help="Bundled example, reproducible WBM sample, or all 256,963 structures")
    run.add_argument("--limit", type=int, help="WBM structures. Omit for full.")
    run.add_argument("--steps", type=int, help="Preview calls (80). WBM sample/full default to 500 optimizer steps.")
    run.add_argument("--md-steps", type=int, default=0, help="Also time actual NVE MD (steps per cell)")
    run.add_argument("--dt-fs", type=float, default=1.0, help="Physical time per MD step (fs)")
    run.add_argument("--out", type=Path, help="New run directory")
    run.add_argument("--no-open", action="store_true", help="Print live link only")
    run.add_argument("--headless", action="store_true", help="Skip HTTP server, write report and exit")
    replay = sub.add_parser("report", help="Rebuild one offline report from one or more JSONL logs")
    replay.add_argument("paths", nargs="+", type=Path)
    replay.add_argument("-o", "--out", type=Path, default=Path("replay.html"))
    replay.add_argument("--reference-card", type=Path, help="Optional local Discovery model card, reported separately")
    replay.add_argument("--md-timing", type=Path, help="Optional measured MD timing JSON")
    replay.add_argument("--md-check",type=Path,help="Optional separate validation timing with the same model")
    args = parser.parse_args(argv)
    if args.command == "check-discovery":
        from .discovery_check import check_server
        return check_server(offline=args.offline)
    if args.command == "report":
        if args.out.suffix.lower() != ".html" or args.out.exists():
            parser.error("Choose a new .html output path")
        paths = [args.out.with_suffix(x) for x in (".csv",".json",".timing.csv")]
        if any(p.exists() for p in paths):
            parser.error("Output JSON or CSV path already exists")
        events = read_logs(args.paths)
        if not events:
            parser.error("No recorded events")
        reports = assess(events)
        extras = {}
        from .discovery_extra import read_sidecar
        extended = read_sidecar(args.paths, events)
        if extended:
            extras["extended"] = extended
        if args.reference_card:
            from .discovery_import import read_card
            extras['card'] = read_card(args.reference_card)
        if args.md_timing:
            from .timing import read_timing
            extras['md'] = read_timing(args.md_timing)
            if args.md_check:
                other = read_timing(args.md_check)
                if any(other.get(k)!=extras['md'].get(k) for k in
                       ('model','device','threads','ensemble','integrator','cpu','material_id','temperature_K')):
                    parser.error('Additional timing must use the same model, system and device.')
                extras['check'] = other
        elif args.md_check:
            parser.error('--md-check requires --md-timing')
        args.out.write_text(page(events, reports=reports, reference=extras), encoding="utf-8")
        write_reports(reports, args.out)
        from .timing import write_timing_csv
        write_timing_csv(events, reports, extras, args.out.with_suffix('.timing.csv'))
        print(args.out.resolve())
        return int(any(x["status"] != "complete" for x in reports.values()))
    from .wbm_eval import scope_settings
    try:
        args.limit, args.steps = scope_settings(args.wbm_scope, args.limit, args.steps)
    except ValueError as exc:
        parser.error(str(exc))
    if not 0 <= args.md_steps <= 1000000 or not 0 < args.dt_fs <= 10000:
        parser.error('Check MD step count and timestep.')
    folder = args.out or Path("runs") / (dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                                         + "-" + secrets.token_hex(3))
    args.out = folder
    if folder.exists():
        parser.error(f"Output already exists: {folder}. Choose a new directory.")
    from .registry import snapshot
    with ExitStack() as resources:
        stage = "체크포인트 확인"
        args.checkpoint_sha256 = None
        try:
            selected = snapshot(args.checkpoint, args.model_id or args.model,
                                args.checkpoint_revision, parent=args.checkpoint_scratch)
            args.checkpoint, args.checkpoint_sha256 = resources.enter_context(selected)
            stage = "모델 모듈과 지원 과제 확인"
            jobs = schedule(args)
            if args.wbm_scope != 'preview' and 'discovery' not in jobs:
                raise ValueError('WBM requires a discovery model and suite.')
            if args.discovery_tasks == 'all' and 'discovery' not in jobs:
                raise ValueError('--discovery-tasks all requires a discovery model and suite.')
            if args.md_steps and 'discovery' not in jobs:
                raise ValueError('--md-steps requires an ASE calculator and discovery job.')
            if args.device == "cuda":
                stage = "GPU 확인"
                _check_cuda(args.model, jobs)
        except Exception as exc:
            if not args.model_id:
                parser.error(str(exc))
            # Studio renders a failed task even when the adapter could not be imported.
            # Keep raw details and paths exclusively on the local server.
            traceback.print_exc()
            return _preflight_failed(args, folder, stage, exc)
        return _run(args, folder, jobs)


def _recorder(args, folder):
    folder.mkdir(parents=True)
    info = dict(metadata(args), md_steps=args.md_steps, dt_fs=args.dt_fs)
    (folder / "manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return Recorder(folder, info)


def _save_report(log, args):
    target = log.finish()
    label = "오프라인 리포트 저장 완료" if args.model_id else "Offline report"
    print(label, target.resolve(), flush=True)


def _preflight_failed(args, folder, stage, exc):
    from .matbench_runner import TASKS
    kind = safe_kind(type(exc).__name__)
    fields = issue_fields(exc, checkpoint=stage == "체크포인트 확인")
    log = _recorder(args, folder)
    jobs = []
    if args.suite != "matbench":
        jobs.append(("discovery", "discovery", "WBM"))
    if args.suite != "discovery":
        tasks = list(TASKS) if args.task == "all" else args.task.split(",")
        jobs.extend((task if len(tasks)>1 else "matbench", "matbench", task)
                    for task in tasks if task in TASKS)
    for key, suite, task in jobs:
        emit = log.emit_for(key)
        emit("queued", suite=suite, task=task, model=args.model, limit=args.limit, steps=args.steps)
        emit("start", **dict(log.meta, suite=suite, task=task))
        emit("error", message=f"{stage} 실패, {kind}, 서버 터미널을 확인하세요.", **fields)
    _save_report(log, args)
    return 1


def _run(args, folder, jobs):
    log = _recorder(args, folder)
    for key,(job,task,_) in jobs.items():
        log.emit_for(key)("queued", suite=job, task=task, model=args.model, limit=args.limit, steps=args.steps)
    server = None
    if not args.headless:
        server, url = serve(log)
        print("Live viewer", url, flush=True)
        if not args.no_open:
            webbrowser.open(url)
    failed = False
    try:
        for key, (job, task, factory) in jobs.items():
            emit = log.emit_for(key)
            if job=="unsupported":
                emit("skip", task=task, message="선택한 모델에 해당 과제용 예측기가 없습니다.")
                failed=True
                continue
            emit("start", **dict(log.meta, suite=job, task=task))
            single = argparse.Namespace(**dict(vars(args), task=task))
            try:
                execute(job, factory, single, emit)
                if log.reports.get(key,{}).get("status")!="complete":
                    print("Audit failed", log.reports.get(key,{}).get("reason"), file=sys.stderr)
                    failed = True
            except Exception as exc:
                # Detailed tracebacks stay in the local terminal, never in shareable HTML.
                traceback.print_exc()
                kind = safe_kind(type(exc).__name__)
                emit("error", message=f"과제 실행 실패, {kind}, 서버 터미널을 확인하세요.", **issue_fields(exc))
                failed = True
        if args.discovery_tasks == "all":
            from .discovery_extra import run as run_extra
            if not run_extra(log, args, jobs["discovery"][2]):
                failed = True
        if args.md_steps:
            try:
                md_session(log,args,jobs['discovery'][2])
            except Exception as exc:
                traceback.print_exc()
                error = dict(kind=safe_kind(type(exc).__name__), **issue_fields(exc))
                log.extra["md_error"] = error["kind"]
                if "issue" in error:
                    log.extra["md_issue"] = error["issue"]
                (folder / "md-error.json").write_text(json.dumps(error), encoding="utf8")
                failed = True
    except KeyboardInterrupt:
        if log.extra.get("extended") and any(t["status"] == "running" for t in log.extra["extended"]["tasks"].values()):
            from .discovery_extra import interrupt
            interrupt(log)
        elif log.events and log.events[-1]['type']!='summary':
            emit("error", message="Interrupted")
        else:
            log.extra['md_error'] = 'Interrupted'
        failed = True
    finally:
        _save_report(log, args)
    if server:
        try:
            if not failed or any(r["status"]=="complete" for r in log.reports.values()):
                print("Report saved. Press Ctrl+C to stop the local viewer.", flush=True)
                import threading
                threading.Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            server.server_close()
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
