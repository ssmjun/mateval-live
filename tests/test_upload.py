"""Upload validation, private file publication and local HTTP access boundaries."""
import errno
from importlib.util import find_spec
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from matfm_live import import_weights as weights
from matfm_live.studio import Studio, _command, serve

REGISTRY = Path(__file__).resolve().parents[1] / "models.json"
PAYLOAD = json.dumps({"format": "element-embedding-v1", "vectors": [[1.0]] * 118}).encode()


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.ckpt = self.root / "checkpoints"
        self.studio = Studio(self.root / "runs", REGISTRY, self.ckpt)
        self.enterContext(patch.object(weights, "_download", side_effect=AssertionError("network")))

    def upload(self, name, payload=PAYLOAD, size=None, model="composition"):
        query = urlencode(dict(model=model, name=name))
        return self.studio.upload_checkpoint(query, BytesIO(payload),
                                             len(payload) if size is None else size)

    def store(self, name, stream, size):
        query = urlencode(dict(model="__storage__", name=name))
        return self.studio.upload_checkpoint(query, stream, size)

    def test_pt_streams_only_the_request_body_without_registering_or_loading(self):
        name = "연구 모델 (1).pt"
        target = self.ckpt / "uploads" / name
        payload = b"opaque model bytes" * 70000
        body = BytesIO(payload + b"next")
        reads = []

        def short_read(count):
            reads.append((count, target.exists()))
            return body.read(min(count, 65000))

        before = self.studio.config()
        with patch.object(weights, "_checked") as checked:
            result = self.store(name, Mock(read=short_read), len(payload))
            checked.assert_not_called()
        self.assertEqual(result, dict(stored_only=True, name=name, size=len(payload)))
        self.assertGreater(len(reads), 1)
        self.assertTrue(all(0 < count <= 1024 * 1024 and not visible for count, visible in reads))
        self.assertEqual(body.read(), b"next")
        self.assertEqual(target.read_bytes(), payload)
        self.assertEqual(list(target.parent.iterdir()), [target])
        if os.name == "posix":
            self.assertEqual(target.stat().st_mode & 0o077, 0)
        self.assertEqual(self.studio.config(), before)
        self.assertNotIn("__storage__", self.studio.models)
        with self.assertRaisesRegex(ValueError, "같은 이름"):
            self.store(name, BytesIO(b"later"), 5)
        self.assertEqual(target.read_bytes(), payload)

    def test_pt_preflight_rejects_invalid_names_sizes_and_urls_before_read(self):
        stream = Mock()
        for name in ("a.pth", "a.PT", ".hidden.pt", "a.pt.json", "x.safetensors", "AUX.pt",
                     "../a.pt", "a\\b.pt", "name\x00.pt", "UMA.pt", "uma-s-1p1.pt", "UMA (1).pt"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store(name, stream, 1)
        for size in (None, True, 0, -1, 2.5, 512 * 1024 * 1024 + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.store("file.pt", stream, size)
        url = "https://huggingface.co/lab/model/resolve/main/file.pt"
        with self.assertRaises(ValueError):
            self.studio.add_checkpoint(dict(url=url, model="__storage__"))
        with self.assertRaises(ValueError):
            self.upload("file.pt", model="chgnet_probe")
        with self.studio.import_lock, self.assertRaises(ValueError):
            self.store("file.pt", stream, 1)
        stream.read.assert_not_called()
        self.assertFalse(self.ckpt.exists())

    def test_pt_partial_stream_and_storage_failure_remove_staging_files(self):
        folder = self.ckpt / "uploads"
        with self.assertRaisesRegex(ValueError, "전송이 완료되지"):
            self.store("file.pt", BytesIO(b"short"), 512 * 1024 * 1024)
        for exc, reason in ((TimeoutError("SECRET"), "시간"),
                            (OSError(errno.ENOSPC, "SECRET"), "저장 공간"),
                            (PermissionError(errno.EACCES, "SECRET"), "폴더 권한"),
                            (OSError("SECRET"), "가져올 수 없습니다")):
            stream = Mock()
            stream.read.side_effect = [b"one", exc]
            with self.subTest(exc=exc), self.assertRaisesRegex(ValueError, reason) as raised:
                self.store("file.pt", stream, 5)
            self.assertNotIn("SECRET", str(raised.exception))
            self.assertEqual(list(folder.iterdir()), [])
        self.store("file.pt", BytesIO(b"retry"), 5)

    def test_pt_no_overwrite_or_symlink_publication(self):
        folder = self.ckpt / "uploads"
        folder.mkdir(parents=True)
        target = folder / "file.pt"

        def create_during_upload(_):
            target.write_bytes(b"original")
            return b"x"

        with self.assertRaisesRegex(ValueError, "같은 이름"):
            self.store(target.name, Mock(read=create_during_upload), 1)
        self.assertEqual(target.read_bytes(), b"original")
        self.assertEqual(list(folder.iterdir()), [target])
        other = self.root / "other"
        other.mkdir()
        target.unlink()
        try:
            target.symlink_to(other / "missing")
        except OSError:
            self.skipTest("Symlinks unavailable")
        stream = Mock()
        with self.assertRaises(ValueError):
            self.store(target.name, stream, 1)
        self.assertTrue(target.is_symlink())
        target.unlink()
        folder.rmdir()
        folder.symlink_to(other, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.store(target.name, stream, 1)
        stream.read.assert_not_called()
        self.assertEqual(list(other.iterdir()), [])

    @unittest.skipUnless(os.name == "posix", "uses directory file descriptors")
    def test_pt_rejects_folder_swap_while_reading(self):
        folder = self.ckpt / "uploads"
        moved = self.ckpt / "moved"
        other = self.root / "other"
        other.mkdir()

        def swap(_):
            folder.rename(moved)
            folder.symlink_to(other, target_is_directory=True)
            return b"x"

        with self.assertRaises(ValueError):
            self.store("file.pt", Mock(read=swap), 1)
        self.assertTrue(folder.is_symlink())
        self.assertEqual(list(other.iterdir()), [])
        self.assertEqual(list(moved.iterdir()), [])

    def test_pt_cannot_feed_an_existing_adapter(self):
        model = self.studio.models["composition"]
        model.update(checkpoint_dir="uploads", extensions=(".pt",))
        stream = Mock()
        with self.assertRaisesRegex(ValueError, "실행 모델"):
            self.store("model.pt", stream, 1)
        stream.read.assert_not_called()
        self.assertFalse(self.ckpt.exists())

    def test_pt_loopback_and_public_config_include_only_relative_directories(self):
        folder = self.root / "private-do-not-publish" / "my-weights"
        server, url = serve(self.root / "runs", REGISTRY, checkpoints=folder)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"X-MatFM": "1", "Content-Type": "application/octet-stream",
                   "Origin": "http://" + urlsplit(url).netloc}
        req = Request(url + "upload-checkpoint?model=__storage__&name=model.pt",
                      data=b"pt", headers=headers)
        with urlopen(req, timeout=3) as response:
            self.assertEqual(json.load(response), dict(stored_only=True, name="model.pt", size=2))
        self.assertEqual((folder / "uploads/model.pt").read_bytes(), b"pt")
        with urlopen(url + "config", timeout=3) as response:
            config = json.load(response)
        self.assertEqual(config["checkpoint_root"], "my-weights")
        models = {m["id"]: m for m in config["models"]}
        self.assertEqual(models["chgnet_probe"]["checkpoint_dir"], "chgnet")
        self.assertEqual(models["composition"]["checkpoint_dir"], "composition")
        self.assertIsNone(models["baseline"]["checkpoint_dir"])
        self.assertNotIn("private-do-not-publish", json.dumps(config))
        self.assertNotIn("model.pt", json.dumps(config))

    def test_invalid_model_name_size_and_content(self):
        for filename in ("", "../x.json", "/x.json", "x\\file.json", ".hidden.json", "x.pt",
                         "x:foo.json", "x%2fy.json", "a\n.json", "x\0.json", "NUL.json",
                         "x.safetensors", "가" * 90 + ".json"):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.upload(filename)
        for model in ("unknown", "baseline", "chgnet", "chgnet_probe", "our_model"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                self.upload("input.json", model=model)
        for payload, size in ((b"{}", None), (b"invalid", None), (PAYLOAD, 0),
                              (PAYLOAD, len(PAYLOAD)+1), (PAYLOAD, 1048577)):
            with self.assertRaises(ValueError):
                self.upload("x.json", payload, size)
        with self.assertRaises(ValueError):
            self.upload("x.safetensors", size=8388609, model="chgnet_probe")
        self.assertFalse(self.ckpt.exists())

    def test_chgnet_uses_validator_before_publishing(self):
        file = "my-model.safetensors"
        with patch("examples.chgnet_weights.make_calculator") as validate:
            validate.side_effect = ValueError("do-not-disclose")
            with self.assertRaises(ValueError) as raised:
                self.upload(file, b"broken", model="chgnet_probe")
            self.assertNotIn("do-not-disclose", str(raised.exception))
            self.assertFalse((self.ckpt / "chgnet" / file).exists())
            validate.side_effect = None
            row = self.upload(file, b"data", model="chgnet_probe")
            self.assertEqual(row["name"], file)
            self.assertEqual(validate.call_args.kwargs["device"], "cpu")
            self.assertFalse(validate.call_args.kwargs["checkpoint"].exists())

    def test_uploaded_and_imported_checkpoints_remain_selectable_after_restart(self):
        model = "chgnet_probe"
        url = "https://huggingface.co/lab/model/resolve/main/remote.safetensors"
        with patch("examples.chgnet_weights.make_calculator"):
            local = self.upload("local.safetensors", b"uploaded", model=model)
            with patch.object(weights, "_download", return_value=b"downloaded") as download:
                remote = self.studio.add_checkpoint(dict(model=model, url=url))
                download.assert_called_once()
        self.studio.stop()

        # Reuse the checkpoint directory without relying on the previous run history.
        restarted = Studio(self.root / "new-runs", REGISTRY, self.ckpt)
        listed = next(m for m in restarted.config()["models"] if m["id"] == model)
        self.assertCountEqual(listed["checkpoints"], [local, remote])
        for row, data in ((local, b"uploaded"), (remote, b"downloaded")):
            with self.subTest(name=row["name"]):
                req = dict(model=model, suite="discovery", checkpoint=row["id"])
                args = _command(req, restarted.models, restarted.root / "job", restarted.checkpoints)
                path = Path(args[args.index("--checkpoint") + 1])
                self.assertEqual(path, self.ckpt / "chgnet" / row["name"])
                self.assertEqual(path.read_bytes(), data)

    def test_symlink_and_existing_file(self):
        folder = self.ckpt / "composition"
        folder.mkdir(parents=True)
        file = folder / "old.json"
        file.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.upload(file.name)
        self.assertEqual(file.read_bytes(), b"keep")
        store = self.root / "private"
        folder.rename(store)
        try:
            folder.symlink_to(store, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            self.upload("other.json")
        self.assertEqual(list(store.iterdir()), [store / file.name])

    @unittest.skipUnless(find_spec("numpy"), "requires numpy")
    def test_loopback_upload_and_registry_revision(self):
        server, url = serve(self.root / "runs", REGISTRY, checkpoints=self.ckpt)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        name = "연구 모델 (1).json"
        query = urlencode(dict(model="composition", name=name))
        headers = {"X-MatFM": "1", "Content-Type": "application/octet-stream",
                   "Origin": "http://" + urlsplit(url).netloc}

        def post(params=query, **overrides):
            req = Request(url + "upload-checkpoint?" + params, data=PAYLOAD,
                          headers={**headers, **overrides})
            with urlopen(req, timeout=3) as response:
                return json.load(response)

        for params, overrides, code in (
                (query, {"Origin": "https://example.org"}, 403),
                (query, {"X-MatFM": "0"}, 403),
                (query, {"Content-Type": "application/json"}, 403),
                (query, {"Content-Encoding": "gzip"}, 403),
                (query + "&name=bad.json", {}, 400),
                ("name=a.json", {}, 400)):
            with self.assertRaises(HTTPError) as raised:
                post(params, **overrides)
            self.assertEqual(raised.exception.code, code)
        self.assertFalse(self.ckpt.exists())
        row = post()
        self.assertEqual(set(row), {"id", "name", "size", "mtime"})
        self.assertEqual(row["name"], name)
        self.assertEqual((self.ckpt / "composition" / name).read_bytes(), PAYLOAD)
        with urlopen(url + "config", timeout=3) as response:
            model = next(m for m in json.load(response)["models"] if m["id"] == "composition")
        self.assertEqual(model["checkpoints"], [row])
        with self.assertRaises(HTTPError) as raised:
            post()
        self.assertEqual(raised.exception.code, 400)
