"""Narrow adapter task lists without importing model code in the HTTP server."""
from __future__ import annotations

import ast
from pathlib import Path

from .matbench_runner import CLASSIFICATION

_FACTORIES = {"make_model", "make_calculator", "make_classifier", "make_regressor"}


def _source(module, registry):
    # Do not call find_spec("pkg.adapter"): it may import pkg.__init__.
    for root in dict.fromkeys((Path.cwd(), Path(registry).resolve().parent)):
        stem = root.joinpath(*module.split("."))
        for file in (stem / "__init__.py", stem.with_suffix(".py")):
            try:
                if file.resolve() != file or not file.is_file():
                    continue
                with file.open("rb") as stream:
                    code = stream.read(1_048_577)
                if len(code) <= 1_048_576:
                    return code.decode("utf-8-sig")
                return None
            except (OSError, UnicodeError, RuntimeError):
                return None
    return None


def _accepts_call(node, checkpoint):
    """Match the worker's zero-argument, make_model(task) and checkpoint calls."""
    if node.decorator_list:
        return True  # A decorator may change the signature.
    args = node.args
    positional = args.posonlyargs + args.args
    given = int(node.name == "make_model")
    if given > len(positional) and not args.vararg:
        return False
    keywords = {"checkpoint", "device"} if checkpoint else set()
    if node.name == "make_calculator" and any(a.arg == "device" for a in args.kwonlyargs):
        keywords.add("device")
    if any(arg.arg in keywords for arg in positional[:given] if arg in args.args):
        return False
    if not args.kwarg and keywords - {arg.arg for arg in args.args + args.kwonlyargs}:
        return False
    required = positional[given:len(positional) - len(args.defaults)]
    if any(arg in args.posonlyargs or arg.arg not in keywords for arg in required):
        return False
    return all(default is not None or arg.arg in keywords
               for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True))


def _exports(tree, checkpoint):
    """Return visible factory names and call compatibility, or None for dynamic exports."""
    methods = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == "__getattr__":
                return None
            if node.name in _FACTORIES:
                methods[node.name] = (isinstance(node, ast.ClassDef)
                                      or isinstance(node, ast.FunctionDef)
                                      and _accepts_call(node, checkpoint))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for item in node.names:
                if item.name == "*":
                    return None
                name = item.asname or item.name
                if name in _FACTORIES:
                    methods[name] = True  # Includes explicit re-exports.
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name) and target.id in _FACTORIES:
                    methods[target.id] = not isinstance(node.value, ast.Constant)
        elif isinstance(node, (ast.If, ast.Try, ast.Match, ast.With)):
            # Environment-specific branches cannot be resolved without executing code.
            if any(getattr(child, "name", "") in _FACTORIES or
                   getattr(child, "asname", "") in _FACTORIES or
                   getattr(child, "id", "") in _FACTORIES for child in ast.walk(node)):
                return None
    return methods


def narrow_capabilities(model, registry):
    """Intersect registered suites/tasks with the local module's visible factories."""
    source = _source(model["module"], registry)
    model["capability_source"] = "registry"
    if source is None:
        return
    try:
        methods = _exports(ast.parse(source), bool(model["checkpoint_dir"]))
    except (SyntaxError, ValueError, RecursionError):
        methods = {}
        model["disabled_reason"] = "모델 모듈의 Python 문법을 확인하세요."
    if methods is None:
        return
    model["capability_source"] = "source"
    # __main__.plan gives make_model(task) precedence over a typed factory.
    def supports(task):
        name = "make_classifier" if task in CLASSIFICATION else "make_regressor"
        return methods.get("make_model", methods.get(name, False))

    model["tasks"] = [task for task in model["tasks"] if supports(task)]
    available = {"matbench": bool(model["tasks"]), "discovery": methods.get("make_calculator", False)}
    model["suites"] = [suite for suite in model["suites"] if available[suite]]
    if not model["suites"]:
        model.setdefault("disabled_reason", "등록한 평가와 호환되는 모델 함수가 없습니다.")
