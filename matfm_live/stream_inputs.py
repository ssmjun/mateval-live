"""Bounded memory loading of Matbench data. Inputs must be hash-verified first.

Only the built-in composition-only baseline can skip coordinate reconstruction.
A custom adapter always gets full structures, lazily read from a temporary file.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
import gzip
import json
import tempfile


@dataclass(frozen=True, slots=True)
class BaselineInput:
    composition: object


@dataclass(frozen=True, slots=True)
class Location:
    path: str
    offset: int
    size: int


class LazyStructures(Sequence):
    """A read-only sequence. The caller owns the temporary directory."""

    def __init__(self, locations):
        self.locations = tuple(locations)

    def __len__(self):
        return len(self.locations)

    @staticmethod
    def _read(fp, loc):
        from pymatgen.core import Structure

        fp.seek(loc.offset)
        return Structure.from_dict(json.loads(fp.read(loc.size)))

    def __iter__(self):
        if not self.locations:
            return
        with open(self.locations[0].path, 'rb') as fp:
            for loc in self.locations:
                yield self._read(fp, loc)

    def __getitem__(self, key):
        if isinstance(key, slice):
            return LazyStructures(self.locations[key])
        loc = self.locations[key]
        with open(loc.path, 'rb') as fp:
            return self._read(fp, loc)


def _chemical_input(st):
    from pymatgen.core import Composition, Structure

    elements = defaultdict(float)
    for site in st['sites']:
        for species in site['species']:
            if 'oxidation_state' in species or 'occu' not in species:
                return BaselineInput(Structure.from_dict(st).composition)
            elements[species['element']] += species['occu']
    return BaselineInput(Composition(elements))


def load_rows(path, task, n, composition_only, workdir):
    """Call only on verified data and inside a per-task TemporaryDirectory."""
    import ijson

    with gzip.open(path, 'rb') as fp:
        if next(ijson.items(fp, 'index', use_float=True)) != list(range(n)):
            raise ValueError("Matbench indices do not match official order")
    prefix = task.replace('matbench', 'mb').replace('_', '-')
    rows = {}
    with gzip.open(path, 'rb') as fp, tempfile.NamedTemporaryFile(
        dir=workdir, delete=False
    ) as store:
        for i, (value, target) in enumerate(ijson.items(fp, 'data.item', use_float=True), 1):
            if isinstance(value, str):
                item = value
            elif composition_only:
                item = _chemical_input(value)
            else:
                raw = json.dumps(value, separators=(',', ':'), allow_nan=False).encode('utf-8')
                item = Location(store.name, store.tell(), len(raw))
                store.write(raw)
            rows[f"{prefix}-{i:0{len(str(n))}d}"] = (item, target)
    if len(rows) != n:
        raise ValueError("Unexpected Matbench row count")
    return rows


def select_inputs(rows, ids):
    values = [rows[k][0] for k in ids]
    return LazyStructures(values) if values and isinstance(values[0], Location) else values
