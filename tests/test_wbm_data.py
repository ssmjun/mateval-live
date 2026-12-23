"""Offline tests of WBM source selection, structure alignment and reference integrity."""
import csv
import gzip
import hashlib
from http.client import IncompleteRead
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import URLError
from zipfile import ZipFile

from matfm_live import wbm_data as data


def _jsonl(rows):
    return gzip.compress(b"".join(json.dumps(row).encode() + b"\n" for row in rows))


class WbmSourceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.files = {}
        self.enterContext(patch.dict(data._FILES))
        self.enterContext(patch.object(data, "TOTAL", 3))
        self.ids = ["wbm-1-1", "wbm-1-3", "wbm-2-3"]
        self.expected = [(mid, -0.123, hull, i != 0)
                         for i, (mid, hull) in enumerate(zip(self.ids, [0.0, -0.08, 0.05]))]
        blob = b"".join(data.reference_bytes(*row) for row in self.expected)
        self.enterContext(patch.object(data, "FULL_REFERENCE_SHA256", hashlib.sha256(blob).hexdigest()))
        self.parity = dict(material_ids=self.ids, formulas=["Na1 Cl1"] * 3, n_sites=[2] * 3,
                           e_form_true=[-0.123] * 3, each_true=[0.0, -0.08, 0.05])
        for key, current in (("wbm_summary", True), ("wbm_summary_2023", False)):
            stream = io.StringIO()
            writer = csv.writer(stream)
            writer.writerow(["material_id", "formula", "n_sites", "unique_prototype",
                             "e_form_per_atom_mp2020_corrected", "e_above_hull_mp2020_corrected_ppd_mp"])
            for mid, e, hull, unique in self.expected:
                # The archive intentionally has different labels and must never supply them.
                writer.writerow([mid, "Na1 Cl1", 2, unique, e if current else 4, hull if current else 5])
            self._pin(key, gzip.compress(stream.getvalue().encode()))
        self._pin("official_parity", gzip.compress(json.dumps(self.parity).encode()))
        self.net = self.enterContext(patch.object(data, "urlopen", side_effect=self._open))

    def _pin(self, key, payload):
        asset = data._FILES[key]
        if len(asset.checksum) == 32:
            digest = hashlib.md5(payload, usedforsecurity=False)
        else:
            digest = hashlib.sha256(payload)
        data._FILES[key] = asset._replace(checksum=digest.hexdigest())
        self.files[asset.url] = payload

    def _open(self, request, **kwargs):
        if request.full_url not in self.files:
            raise URLError("unreachable")
        return io.BytesIO(self.files[request.full_url])

    def test_download_reports_bytes_and_cache_does_not_replay_transfer(self):
        asset = data._FILES["wbm_summary"]
        payload = self.files[asset.url]
        for size in (None, str(len(payload))):
            events = []
            def report(name, received, total, verifying=False):
                events.append((name, received, total, verifying))
            stream = io.BytesIO(payload)
            stream.headers = {"Content-Length": size} if size else {}
            self.net.side_effect = lambda *args, **kwargs: stream
            path = data._get(self.root, "wbm_summary", None, False, report)
            expected = len(payload) if size else None
            self.assertEqual(events[0], (asset.filename, 0, expected, False))
            self.assertEqual(events[-1], (asset.filename, len(payload), expected, True))
            events.clear()
            self.assertEqual(data._get(self.root, "wbm_summary", None, True, report), path)
            self.assertEqual(events, [])
            path.unlink()

    def test_empty_download_retries_same_figshare_file_before_verifying(self):
        asset = data._FILES["wbm_summary"]
        payload = self.files[asset.url]
        empty = io.BytesIO(b"")
        empty.headers = {"Content-Length": "0"}
        self.net.side_effect = [empty, io.BytesIO(payload)]
        events = []
        def report(name, received, total, verifying=False):
            if verifying:
                events.append(received)
        path = data._get(self.root, "wbm_summary", None, False, report)
        self.assertEqual([call.args[0].full_url for call in self.net.call_args_list],
                         [asset.url, "https://ndownloader.figshare.com/files/71653870"])
        self.assertEqual(events, [len(payload)])
        self.assertEqual(path.read_bytes(), payload)
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_interrupted_transfers_retry_without_combining_partial_files(self):
        asset = data._FILES["wbm_summary"]
        payload = self.files[asset.url]
        partial = io.BytesIO(payload[:10])
        partial.headers = {"Content-Length": str(len(payload))}
        self.net.side_effect = [partial, IncompleteRead(b"", 100), io.BytesIO(payload)]
        self.assertEqual(list(data.iter_references(3, cache=self.root)), self.expected)
        self.assertEqual(self.net.call_args.args[0].full_url,
                         "https://api.figshare.com/v2/file/download/71653870")
        self.assertEqual((self.root / asset.filename).read_bytes(), payload)

    def test_all_downloads_empty_never_publish(self):
        self.net.side_effect = lambda *args, **kwargs: io.BytesIO(b"")
        with self.assertRaisesRegex(URLError, "0 bytes"):
            list(data.iter_references(3, cache=self.root))
        self.assertFalse(list(self.root.iterdir()))

    def test_retry_with_corrupt_payload_still_fails_checksum(self):
        self.net.side_effect = [io.BytesIO(b""), io.BytesIO(b"corrupt")]
        with self.assertRaisesRegex(ValueError, "md5 mismatch"):
            list(data.iter_references(3, cache=self.root))
        self.assertEqual(self.net.call_count, 2)
        self.assertFalse(list(self.root.iterdir()))

    def _structures(self):
        try:
            from pymatgen.core import Structure
            import ase
        except ImportError:
            self.skipTest("Needs the discovery extras")
        cse, initial, frames = [], [], []
        for i, mid in enumerate(self.ids):
            lattice = [[3, 0, 0], [0, 3, 0], [0, 0, 3]]
            structure = Structure(lattice, ["Na", "Cl"], [[i, 0, 0], [1, 1, 1]],
                                  coords_are_cartesian=True).as_dict()
            cse.append({"material_id": mid, "computed_structure_entry": {
                "entry_id": mid, "structure": structure, "composition": {"Na": 1, "Cl": 1}}})
            initial.append({"material_id": mid, "initial_structure": structure})
            frames.append(f'2\nLattice="3 0 0 0 3 0 0 0 3" Properties=species:S:1:pos:R:3 '
                          f'material_id={mid} pbc="T T T"\nNa {i} 0 0\nCl 1 1 1\n')
        self._pin("wbm_computed_structure_entries", _jsonl(cse))
        self._pin("wbm_initial_structures", _jsonl(initial))
        self._pin("mp_elemental_ref_entries", gzip.compress(json.dumps({
            "Na": dict(energy=-0.333345, composition={"Na": 1}, correction=0),
            "Cl": dict(energy=-2.00018, composition={"Cl": 2}, correction=0),
        }).encode()))
        buf = io.BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("second.extxyz", frames[2])
            z.writestr("first.extxyz", frames[0] + frames[1])
        self._pin("wbm_initial_atoms", buf.getvalue())

    def test_full_and_sample_ase_id_alignment(self):
        self._structures()
        rows = list(data.iter_wbm(3, cache=self.root))
        self.assertEqual([x["id"] for x, _ in rows], self.ids)
        for i, (row, ref) in enumerate(rows):
            self.assertEqual(row["positions"][0][0], i)
            self.assertEqual(row["source"], "wbm_initial_atoms")
            self.assertEqual(ref["source"], "wbm_summary")
            self.assertEqual(ref["entry"]["entry_id"], row["id"])
            self.assertEqual(ref["n_atoms"], 2)
            self.assertAlmostEqual(ref["element_ref_total"], -1.3334)
            self.assertEqual((row["id"], ref["formation"], ref["hull"], ref["unique_prototype"]),
                             self.expected[i])
        self.net.reset_mock()
        subset = [row["id"] for row, _ in data.iter_wbm(2, cache=self.root)]
        self.assertEqual(subset, [row[0] for row in data.iter_references(2, cache=self.root)])
        self.assertEqual(len(set(subset)), 2)
        self.net.assert_not_called()

    def test_verified_fallback_and_replay_offline(self):
        self._structures()
        for key in ("wbm_initial_atoms", "wbm_summary"):
            del self.files[data._FILES[key].url]
        rows = list(data.iter_wbm(3, cache=self.root))
        self.assertEqual(rows[0][0]["source"], "wbm_initial_structures")
        self.assertEqual(rows[0][1]["source"], "official_parity")
        self.net.reset_mock()
        self.assertEqual(list(data.iter_references(3, cache=self.root, offline=True)), self.expected)
        self.net.assert_not_called()

    def test_failed_checksum_never_publishes_or_silently_switches(self):
        self.files[data._FILES["wbm_summary"].url] = b"corrupt"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            list(data.iter_references(3, cache=self.root))
        self.assertFalse(list(self.root.iterdir()))
        self.assertEqual(self.net.call_count, 1)

    def test_invalid_cohort_and_offline_miss(self):
        for limit in (0, 4, True):
            with self.assertRaises(ValueError):
                list(data.iter_references(limit, cache=self.root))
        with self.assertRaises(FileNotFoundError):
            list(data.iter_references(3, cache=self.root, offline=True))
        self.net.assert_not_called()
        with patch.object(data, "FULL_REFERENCE_SHA256", "not-the-right-reference"):
            with self.assertRaisesRegex(ValueError, "reference cohort"):
                list(data.iter_references(2, cache=self.root))

    def test_reject_misaligned_parity(self):
        del self.files[data._FILES["wbm_summary"].url]
        self.parity["material_ids"] = self.ids[::-1]
        self._pin("official_parity", gzip.compress(json.dumps(self.parity).encode()))
        with self.assertRaisesRegex(ValueError, "parity row mismatch"):
            list(data.iter_references(3, cache=self.root))
