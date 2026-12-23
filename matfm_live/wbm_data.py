"""Pinned, on-demand WBM data for the Matbench Discovery stability task.

Upstream d7c6d093: matbench_discovery/data-files.yml, wbm.py, discovery.py,
scripts/data/compile_wbm_test_set.py and site/src/lib/parity/energy-parity-manifest.json.
Compressed structures are read one at a time. Only the selected inputs go to ASE.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
from http.client import IncompleteRead
from io import StringIO
import json
import math
import os
from pathlib import Path
import random
import re
from tempfile import NamedTemporaryFile
from time import monotonic
from typing import NamedTuple
from urllib.error import URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

TOTAL = 256_963
SEED = 42
UPSTREAM = "d7c6d09395f2267aaf447d645d45e7b22e1b6508"
# Digest of ordered official (ID, E_form, E_hull, unique) values at WBM precision.
FULL_REFERENCE_SHA256 = "9feb6ce3e395f9c33a49d52499468599054d88f2c4bff2cae913a81cdbda205b"
_MIRROR = ("https://huggingface.co/datasets/StructureCloud/WBM/resolve/"
           "93c815b6e8180b3e05ec9f7ca26896365cc0673e/raw/")
_PARITY = "energy-parity-wbm-v1-base-c48f19a98b126553.json.gz"


class _Asset(NamedTuple):
    filename: str
    url: str
    checksum: str
    mirror: str = ""


# Pinned to the upstream MD5s, or to SHA-256 of byte-identical verified copies.
_FILES = {
    "wbm_summary": _Asset(
        "2026-11-19-wbm-summary.csv.gz", "https://figshare.com/files/71653870",
        "e63906af07b0408ee3eaa7028aa02d27"),
    "wbm_initial_atoms": _Asset(
        "2024-08-04-wbm-initial-atoms.extxyz.zip", "https://figshare.com/files/72655114",
        "e9834fcd0bc8136cdf575c38d2e202f2"),
    "wbm_computed_structure_entries": _Asset(
        "2022-10-19-wbm-computed-structure-entries.jsonl.gz", "https://figshare.com/files/53161832",
        "e77ffb20a485380e564ebb81ca1e7c86ebdb10c1967d0fbbe52bbab6b935a382",
        _MIRROR + "wbm-computed-structure-entries.jsonl.gz"),
    "mp_elemental_ref_entries": _Asset(
        "2023-02-07-mp-elemental-reference-entries.json.gz", "https://figshare.com/files/40387775",
        "9fd6ef848a91c88840a0d1709b5856d0edb4af22095237e59db52f2acd6bbf79",
        _MIRROR + "mp-elemental-reference-entries.json.gz"),
    "wbm_initial_structures": _Asset(
        "2022-10-19-wbm-init-structs.jsonl.gz", "https://figshare.com/files/53161835",
        "98d545172c1ea9060f03f40cace6f8173a4ac06f1ee875ccd963765211519b58",
        _MIRROR + "wbm-init-structs.jsonl.gz"),
    "official_parity": _Asset(
        _PARITY, "https://github.com/janosh/matbench-discovery/releases/download/v1.0.0/" + _PARITY,
        "60956ae00854eb274c8041477b46eb68565d28f84e9679c8c9d5bd6e87ff863f"),
    "wbm_summary_2023": _Asset(
        "2023-12-13-wbm-summary.csv.gz", "https://figshare.com/files/64706751",
        "adbdd8b24086d4888195d8894c77f6d5fb29ce33bbb5d7d3898b4d79e964dc54",
        _MIRROR + "wbm-summary.csv.gz"),
}


def provenance(limit=TOTAL):
    """Version and allowed sources. Per-row source keys identify the files used."""
    return dict(commit=UPSTREAM, total=TOTAL, limit=limit,
                sampling="full" if limit == TOTAL else "random.sample in WBM order",
                seed=None if limit == TOTAL else SEED, reference_sha256=FULL_REFERENCE_SHA256,
                assets={key: asset._asdict() for key, asset in _FILES.items()})


def _check_file(path, asset):
    algorithm = "sha256" if len(asset.checksum) == 64 else "md5"
    digest = hashlib.new(algorithm, usedforsecurity=False)
    with path.open("rb") as fp:
        for block in iter(lambda: fp.read(1 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != asset.checksum:
        raise ValueError(f"WBM {algorithm} mismatch: {asset.filename}")


def _get(root, key, progress, offline, transfer=None):
    asset = _FILES[key]
    path = root / asset.filename
    if progress:
        progress(asset.filename)
    if path.exists():
        _check_file(path, asset)
        return path
    if offline:
        raise FileNotFoundError(path)
    root.mkdir(parents=True, exist_ok=True)
    # Keep the pinned source in reports. All Figshare routes use the same file ID.
    urls = [asset.url]
    if asset.url.startswith("https://figshare.com/files/"):
        file_id = asset.url.rsplit("/", 1)[1]
        urls.extend((f"https://ndownloader.figshare.com/files/{file_id}",
                     f"https://api.figshare.com/v2/file/download/{file_id}"))
    if asset.mirror:
        urls.append(asset.mirror)
    for url in urls:
        req = Request(url, headers={"User-Agent": "MatFM-Live (WBM benchmark client)"})
        tmp = NamedTemporaryFile(dir=root, delete=False)
        pending = Path(tmp.name)
        try:
            with tmp, urlopen(req, timeout=120) as response:
                size = getattr(response, "headers", {}).get("Content-Length", "")
                total = int(size) if re.fullmatch(r"[0-9]{1,9}", str(size)) else None
                if transfer:
                    transfer(asset.filename, 0, total)
                last = monotonic()
                while data := response.read(1 << 20):
                    if tmp.tell() + len(data) > 512 * 1024 * 1024:
                        raise ValueError(f"Oversized WBM data file: {asset.filename}")
                    tmp.write(data)
                    if transfer and monotonic() - last >= 0.5:
                        transfer(asset.filename, tmp.tell(), total)
                        last = monotonic()
                # A successful HTTP status can still have an empty or truncated body.
                # Retry transport failures only. A complete but incorrect file must fail.
                received = tmp.tell()
                if received == 0 or (total is not None and received < total):
                    raise URLError(f"Incomplete WBM download: {asset.filename} ({received} bytes)")
                if transfer:
                    transfer(asset.filename, received, total, verifying=True)
            _check_file(pending, asset)
            pending.replace(path)
            return path
        except (URLError, TimeoutError, IncompleteRead) as exc:
            if url == urls[-1]:
                if isinstance(exc, IncompleteRead):
                    raise URLError(f"Interrupted WBM download: {asset.filename}") from exc
                raise
        finally:
            pending.unlink(missing_ok=True)


def _resolve(root, primary, fallback, progress, offline, transfer=None):
    """Use pinned fallback files if pre-cached or if the primary host is unavailable."""
    if (root / _FILES[primary].filename).exists() or not all(
            (root / _FILES[key].filename).exists() for key in fallback):
        try:
            return {primary: _get(root, primary, progress, offline, transfer)}
        except (URLError, TimeoutError, FileNotFoundError):
            if offline:
                raise
    return {key: _get(root, key, progress, offline, transfer) for key in fallback}


def _cache(cache):
    if cache is not None:
        return Path(cache).expanduser()
    return Path(os.environ.get("MATFM_CACHE", "~/.cache/matfm_live")).expanduser() / "wbm"


def _selection(limit):
    if type(limit) is not int or not 1 <= limit <= TOTAL:
        raise ValueError(f"Expected WBM limit in 1..{TOTAL}")
    return None if limit == TOTAL else set(random.Random(SEED).sample(range(TOTAL), limit))


def reference_bytes(mid, formation, hull, unique):
    """Canonical bytes of one reference row, both energies in eV/atom."""
    return f"{mid}\t{formation or 0:.6f}\t{hull or 0:.6f}\t{int(unique)}\n".encode("ascii")


def _labels(paths):
    # Current Figshare and the official parity asset both store 6 decimals.
    # The archived file supplies ONLY cohort flags, IDs and composition. The
    # official compiler asserts equality of those flags against the 2023 archive.
    parity = None
    if "official_parity" in paths:
        with gzip.open(paths["official_parity"]) as fp:
            parity = json.load(fp)
        if any(len(parity[key]) != TOTAL for key in
               ("material_ids", "n_sites", "formulas", "e_form_true", "each_true")):
            raise ValueError("Incomplete WBM parity data")
    summary = paths["wbm_summary_2023" if parity else "wbm_summary"]
    digest = hashlib.sha256()
    with gzip.open(summary, "rt", encoding="utf8", newline="") as fp:
        for index, row in enumerate(csv.DictReader(fp)):
            mid, formula = row["material_id"], row["formula"]
            if parity:
                if (parity["material_ids"][index] != mid or parity["formulas"][index] != formula
                        or parity["n_sites"][index] != float(row["n_sites"])):
                    raise ValueError(f"WBM parity row mismatch: {mid}")
                form, hull = parity["e_form_true"][index], parity["each_true"][index]
            else:
                form = float(row["e_form_per_atom_mp2020_corrected"])
                hull = float(row["e_above_hull_mp2020_corrected_ppd_mp"])
            if (not math.isfinite(form) or not math.isfinite(hull)
                    or row["unique_prototype"] not in {"True", "False"}):
                raise ValueError(f"Invalid WBM reference: {mid}")
            unique = row["unique_prototype"] == "True"
            digest.update(reference_bytes(mid, form, hull, unique))
            yield mid, form, hull, unique, formula
    if digest.hexdigest() != FULL_REFERENCE_SHA256:
        raise ValueError("Incomplete or inconsistent WBM reference cohort")


def _summary(root, progress, offline, transfer=None):
    return _resolve(root, "wbm_summary", ("official_parity", "wbm_summary_2023"), progress, offline, transfer)


def iter_references(limit=TOTAL, *, cache=None, progress=None, offline=False):
    """Yield (ID, formation, hull, unique_prototype) in evaluation order, in eV/atom."""
    selected = _selection(limit)
    paths = _summary(_cache(cache), progress, offline)
    for index, (mid, form, hull, unique, _) in enumerate(_labels(paths)):
        if selected is None or index in selected:
            yield mid, form, hull, unique


def _frames(archive):
    """Read extXYZ members with multiple frames, as in datasets.iter_wbm_extxyz."""
    for info in archive.infolist():
        if not info.filename.endswith(".extxyz") or info.filename.startswith("__MACOSX/"):
            continue
        lines = archive.read(info).splitlines(keepends=True)
        start = 0
        while start < len(lines):
            count = int(lines[start])
            stop = start + count + 2
            if count <= 0 or stop > len(lines):
                raise ValueError("Invalid WBM extXYZ frame length")
            ids = re.findall(rb"(?<!\S)material_id=([\w-]+)\s", lines[start + 1])
            if len(ids) != 1:
                raise ValueError("Missing or duplicate WBM material_id")
            yield ids[0].decode(), b"".join(lines[start:stop])
            start = stop


def _rows(inputs, entries, labels, selected):
    # Match by ID, even when the ZIP order differs from summary order.
    if "wbm_initial_atoms" in inputs:
        from ase.io import read
        with ZipFile(inputs["wbm_initial_atoms"]) as archive:
            frames = _frames(archive)
            pending = {}
            for index, (label, cse) in enumerate(zip(labels, entries, strict=True)):
                mid = label[0]
                if mid not in pending:
                    for other, frame in frames:
                        pending[other] = frame
                        if other == mid:
                            break
                if mid not in pending:
                    raise ValueError(f"Missing WBM initial structure: {mid}")
                data = pending.pop(mid)
                if selected is None or index in selected:
                    atoms = read(StringIO(data.decode()), format="extxyz")
                    if atoms.info.get("material_id") != mid or not atoms.pbc.all():
                        raise ValueError(f"Incorrect WBM input: {mid}")
                    yield label, atoms, cse
            if pending or next(frames, None) is not None:
                raise ValueError("Unexpected WBM initial structures")
    else:
        from pymatgen.core import Structure
        from pymatgen.io.ase import AseAtomsAdaptor
        with gzip.open(inputs["wbm_initial_structures"]) as fp:
            for index, (label, cse, line) in enumerate(zip(labels, entries, fp, strict=True)):
                if selected is not None and index not in selected:
                    continue
                item = json.loads(line)
                if item["material_id"] != label[0]:
                    raise ValueError(f"WBM initial structure mismatch: {label[0]}")
                yield label, AseAtomsAdaptor.get_atoms(Structure.from_dict(item["initial_structure"])), cse


def iter_wbm(limit=TOTAL, *, cache=None, progress=None, offline=False, transfer=None):
    """Yield (initial coordinates, DFT references) without materializing all structures."""
    selected = _selection(limit)
    root = _cache(cache)
    labels = _summary(root, progress, offline, transfer)
    inputs = _resolve(root, "wbm_initial_atoms", ("wbm_initial_structures",), progress, offline, transfer)
    entries = _get(root, "wbm_computed_structure_entries", progress, offline, transfer)
    elemental = _get(root, "mp_elemental_ref_entries", progress, offline, transfer)
    from pymatgen.core import Composition
    with gzip.open(elemental) as fp:
        # Match wbm_elemental_ref_energies, including the 4-decimal reference grid.
        refs = {z: round((row["energy"] + row["correction"]) / sum(row["composition"].values()), 4)
                for z, row in json.load(fp).items()}
    with gzip.open(entries) as fp:
        for label, atoms, raw in _rows(inputs, fp, _labels(labels), selected):
            mid, form, hull, unique, formula = label
            record = json.loads(raw)
            entry = record["computed_structure_entry"]
            comp = Composition(formula)
            if (record["material_id"] != mid or entry["entry_id"] != mid
                    or len(atoms) != comp.num_atoms or comp != Composition(entry["composition"])
                    or comp != Composition(atoms.get_chemical_formula())):
                raise ValueError(f"WBM composition or ID mismatch: {mid}")
            total = sum(refs[str(el)] * count for el, count in comp.items())
            row = dict(id=mid, formula=comp.reduced_formula, numbers=atoms.numbers.tolist(),
                       positions=atoms.positions.tolist(), cell=atoms.cell.array.tolist(),
                       source=next(iter(inputs)))
            ref = dict(entry=entry, structure=entry["structure"], formation=form, hull=hull,
                       hull_reference=form - hull, unique_prototype=unique, n_atoms=len(atoms),
                       element_ref_total=total, element_ref_per_atom=total / len(atoms),
                       source=next(iter(labels)))
            yield row, ref
