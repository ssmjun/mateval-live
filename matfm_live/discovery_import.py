"""Read selected numbers from a local Discovery card. Never fetch or execute it."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

_REPOSITORY = "https://github.com/janosh/matbench-discovery"
_CATALOG = _REPOSITORY + "/tree/main/matbench_discovery/models"
# Cite a pinned card only when the *entire* original file matches it byte for byte.
_KNOWN = {
    "5bff728d31a8419dd1b80c9e0aa22654837b7532ac948f4c9a138b97ddd535f9":
        _REPOSITORY + "/blob/1f25494788859291a5e6b071c9a2e1aa8b3607cf/"
        "matbench_discovery/models/chgnet/chgnet-0.3.0.yml"
}
_LIMIT = 512 * 1024
_STABILITY = (
    ("F1", "F1", ""), ("DAF", "DAF", ""), ("Precision", "정밀도", ""),
    ("Recall", "재현율", ""), ("Accuracy", "정확도", ""),
    ("MAE", "MAE", "eV/atom"), ("RMSE", "RMSE", "eV/atom"), ("R2", "R²", ""),
    ("missing_preds", "예측 누락", "건"),
)
_GROUPS = (
    ("안정성 · 전체 WBM", "discovery.full_test_set", _STABILITY),
    ("안정성 · 고유 구조 원형", "discovery.unique_prototypes", _STABILITY),
    ("구조 최적화", "geo_opt", (
        ("rmsd_auc", "RMSD AUC", ""),
        ("symprec=1e-5.symmetry_match", "대칭 일치 (10⁻⁵ Å)", ""),
        ("symprec=1e-2.symmetry_match", "대칭 일치 (10⁻² Å)", ""),
        ("symprec=1e-5.n_structures", "구조 수 (10⁻⁵ Å)", "개"),
    )),
    ("포논·열전도도 · κ 103", "phonons.kappa_103", (
        ("κ_SRME", "κ SRME", ""), ("κ_SRE", "κ SRE", ""), ("κ_SRD", "κ SRD", ""),
        ("κ_failure_rate", "계산 실패 비율", ""),
        ("imaginary_mode_rate", "허수 모드 비율", ""), ("spectrum_w1", "스펙트럼 W₁", "THz"),
    )),
    ("분자동역학 · MD", "md", (
        ("energy_rmse", "에너지 RMSE", "meV/atom"), ("force_rmse", "힘 RMSE", "meV/Å"),
        ("rdf_error", "RDF 오차", "%"), ("adf_error", "ADF 오차", "%"),
        ("vdos_error", "vDOS 오차", "%"), ("pressure_mae", "압력 MAE", "GPa"),
        ("pressure_error", "압력 오차", "%"), ("n_systems", "시스템 수", "개"),
    )),
    ("이원자 분자 · PBE", "diatomics", (
        ("pbe_energy_mae", "에너지 MAE", "eV"), ("pbe_force_mae", "힘 MAE", "eV/Å"),
        ("pbe_bond_length_error", "결합 길이 오차", "Å"),
        ("pbe_well_depth_error", "우물 깊이 오차", "eV"),
        ("pbe_wall_dist_mae", "반발벽 거리 MAE", "Å"),
        ("pbe_vib_freq_error", "진동 파수 오차", "cm⁻¹"),
    )),
)


def _parse(raw):
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("Install PyYAML >= 6 to import Discovery cards.") from exc

    class Reader(yaml.SafeLoader):
        depth = 0

        def compose_node(self, parent, index):
            if self.depth > 40 or self.check_event(yaml.AliasEvent):
                raise ValueError("Unsupported nested YAML or aliases")
            self.depth += 1
            node = super().compose_node(parent, index)
            self.depth -= 1
            return node

        def construct_mapping(self, node, deep=False):
            result = super().construct_mapping(node, deep)
            if len(result) != len(node.value):
                raise ValueError("Duplicate YAML key")
            return result

    try:
        data = yaml.load(raw.decode("utf-8-sig"), Loader=Reader)
    except (yaml.YAMLError, UnicodeError, RecursionError, OverflowError, TypeError) as exc:
        raise ValueError("Invalid Discovery YAML file") from exc
    if not isinstance(data, dict) or not isinstance(data.get("metrics"), dict):
        raise ValueError("Expected a Discovery model card with a metrics mapping")
    return data


def _get(obj, key):
    for part in key.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(part)
    return obj


def _name(value):
    if type(value) not in (int, float, str) or not 1 <= len(str(value).strip()) <= 120:
        raise ValueError("Missing or invalid model name/version")
    text = str(value).strip()
    if not text.isprintable() or (type(value) is float and not math.isfinite(value)):
        raise ValueError("Malformed model name/version")
    return text


def _number(value, name, unit):
    if type(value) not in (int, float) or abs(value) > 1e100 or not math.isfinite(value):
        return False
    if unit in ("건", "개"):
        return value >= 0 and int(value) == value
    if name == "R2":
        return value <= 1
    if name == "κ_SRD":
        return -2 <= value <= 2
    if name in ("κ_SRME", "κ_SRE"):
        return 0 <= value <= 2
    if unit == "" and name != "DAF":
        return 0 <= value <= 1
    return value >= 0


def read_card(path):
    """Return selected reported metrics only. No local scores or inference are involved."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("Expected a regular local Discovery YAML file")
    with path.open("rb") as fp:
        raw = fp.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise ValueError("Discovery card exceeds 512 KiB")
    data = _parse(raw)
    model = _name(data.get("model_name"))
    version = _name(data.get("model_version") or data.get("model_key") or "버전 미기재")
    groups = []
    for title, key, specs in _GROUPS:
        section = _get(data["metrics"], key)
        metrics = []
        for name, label, unit in specs:
            value = _get(section, name)
            if value is None or isinstance(value, str):
                continue
            if not _number(value, name, unit):
                raise ValueError(f"Invalid numeric field: {key}.{name}")
            metrics.append(dict(label=label, value=value, unit=unit))
        if metrics:
            groups.append(dict(title=title, metrics=metrics))
    if not groups:
        raise ValueError("No supported numeric Discovery metrics in this card")
    digest = hashlib.sha256(raw).hexdigest()
    return dict(model=model, version=version, file=path.name, sha256=digest,
                source=_KNOWN.get(digest, _CATALOG), scope="reported_reference", groups=groups)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("card", type=Path)
    args = parser.parse_args(argv)
    try:
        card = read_card(args.card)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(card, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
