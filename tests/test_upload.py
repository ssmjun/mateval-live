"""Upload validation, private file publication and local HTTP access boundaries."""
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from matfm_live import import_weights as weights
from matfm_live.studio import Studio, serve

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
