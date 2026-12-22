"""No network or model download required for this suite."""
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import Mock, patch

from matfm_live import import_weights as importer
from matfm_live.registry import scan
from matfm_live.studio import _models


HF = "https://huggingface.co/lab/model/resolve/main/models/v1.json"
RAW = "https://raw.githubusercontent.com/lab/model/main/input/v1.json"
RELEASE = "https://github.com/lab/model/releases/download/v1/v1.json"
VECTORS = json.dumps({"format": "element-embedding-v1", "vectors": [[1.0]] * 118}).encode()


def connection(data=b"", status=200, **headers):
    """A bare HTTP response. Any access to an unexpected network will fail."""
    result = Mock()
    response = BytesIO(data)
    response.status = status
    response.getheader = headers.get
    result.getresponse.return_value = response
    return result


class WeightImportTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "checkpoints"
        self.models = _models(Path(__file__).resolve().parents[1] / "models.json")
        self.model = self.models["composition"]
        self.folder = self.root / self.model["checkpoint_dir"]
        opener = patch.object(importer, "_open", side_effect=AssertionError("unexpected network"))
        self.open = opener.start()
        self.addCleanup(opener.stop)

    def register(self, url=HF):
        return importer.import_checkpoint(self.root, self.model, url)

    def test_private_or_malformed_input_rejected_before_dns(self):
        bad = ["http://huggingface.co/lab/model/resolve/main/v1.json", "file:///v1.json",
               HF + "?token=example", HF + "#fragment", HF + "\n", HF.replace("resolve", "blob"),
               HF.replace("huggingface.co", "user@huggingface.co"),
               HF.replace("huggingface.co", "huggingface.co:8080"),
               HF.replace("huggingface.co", "evil.huggingface.co"),
               HF.replace("huggingface.co", "127.0.0.1"), HF.replace("main", ".."),
               HF.replace("v1.json", "%2e%2e%2ferror.json"), HF.replace("v1.json", ".hidden.json"),
               HF.replace("v1.json", "weights.pth"), RELEASE.replace("releases/download", "blob"),
               "https://cdn-lfs-us-1.hf.co/path/file.json", "https://[::1]/v1.json", None]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.register(url)
        with self.assertRaises(ValueError):
            importer.import_checkpoint(self.root, self.models["baseline"], HF)
        with self.assertRaises(ValueError):
            importer.import_checkpoint(self.root, dict(self.model, checkpoint_dir="../bad"), HF)
        self.open.assert_not_called()

    @unittest.skipUnless(find_spec("numpy"), "requires numpy")
    def test_public_sources_and_no_credentials(self):
        cases = [
            (RAW, None),
            (HF + "?download=true", "/api/resolve-cache/models/lab/model/" + "a" * 40 + "/v1.json"),
            (HF, "https://cas-bridge.xethub.hf.co/xet-bridge-us/123?X-Amz-Signature=test"),
            (RELEASE, "https://release-assets.githubusercontent.com/github-production-release-asset/1/test?sig=test")
        ]
        for url, redirect in cases:
            with self.subTest(url=url):
                connections = [connection(VECTORS, **{"Content-Length": str(len(VECTORS))})]
                if redirect:
                    connections.insert(0, connection(status=302, Location=redirect))
                self.open.side_effect = connections
                row = self.register(url)
                self.assertEqual(row, scan(self.root, self.model)[0])
                self.assertEqual(set(row), {"name", "id", "size", "mtime"})
                self.assertEqual(row["name"], "v1.json")
                file = self.folder / row["name"]
                self.assertEqual(file.read_bytes(), VECTORS)
                file.unlink()
                for item in connections:
                    item.close.assert_called_once()
                    self.assertTrue(item.getresponse.return_value.closed)
                    args, kwargs = item.request.call_args
                    self.assertEqual(args[0], "GET")
                    self.assertTrue(args[1].startswith("/"))
                    self.assertEqual(kwargs, {"headers": {"Accept-Encoding": "identity"}})

    def test_untrusted_redirects_closed(self):
        for location in ["http://huggingface.co/lab/model/resolve/main/v1.json",
                         "https://169.254.169.254/sensitive", "//127.0.0.1/x",
                         "https://example.com/x", "https://user@cdn-lfs.hf.co/x",
                         "https://github.com/lab/repo/releases/download/tag/abc.json",
                         "https://cas-bridge.xethub.hf.co.evil.org/x", "https://huggingface.co/login"]:
            with self.subTest(location=location):
                redirect = connection(status=307, Location=location)
                self.open.side_effect = [redirect]
                with self.assertRaises(ValueError):
                    self.register()
                redirect.close.assert_called_once()
                self.assertTrue(redirect.getresponse.return_value.closed)
        redirects = [connection(status=302, Location=HF) for _ in range(5)]
        self.open.side_effect = redirects
        with self.assertRaises(ValueError):
            self.register()
        for item in redirects:
            item.close.assert_called_once()

    def test_all_dns_answers_must_be_public(self):
        # Use the real network policy, replacing only resolver and socket syscalls.
        for ip in ["10.0.0.1", "127.0.0.1", "169.254.169.254", "::1", "fc00::1", "::ffff:127.0.0.1"]:
            self.open.side_effect = _ORIGINAL_OPEN
            answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, 443))
                       for addr in ("1.1.1.1", ip)]
            with (self.subTest(ip=ip), patch.object(socket, "getaddrinfo", return_value=answers),
                  patch.object(socket, "socket") as sock, self.assertRaises(ValueError)):
                self.register()
            sock.assert_not_called()

    def test_connect_to_checked_address_with_original_tls_name(self):
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))]
        with (patch.object(socket, "getaddrinfo", return_value=answers) as resolve,
              patch.object(socket, "socket") as sock,
              patch.object(importer.ssl, "create_default_context") as context,
              patch.object(importer, "HTTPSConnection")):
            raw = sock.return_value.__enter__.return_value
            _ORIGINAL_OPEN("huggingface.co", time.monotonic() + 10)
            resolve.assert_called_once()
            raw.connect.assert_called_once_with(("1.1.1.1", 443))
            context.return_value.wrap_socket.assert_called_once_with(raw, server_hostname="huggingface.co")

    def test_bad_responses_never_publish_or_leak_url(self):
        for item in [connection(status=404), connection(), connection(b"x" * (1024 * 1024 + 1)),
                     connection(b"a", **{"Content-Length": "2000000"}),
                     connection(VECTORS, **{"Content-Length": str(len(VECTORS) + 1)}),
                     connection(b"{}", **{"Content-Encoding": "gzip"}),
                     connection(b"{}"), connection(b"PRIVATE-RESPONSE")]:
            self.open.side_effect = [item]
            with self.assertRaises(ValueError) as exc:
                self.register()
            item.close.assert_called_once()
            self.assertTrue(item.getresponse.return_value.closed)
            self.assertNotIn("PRIVATE", str(exc.exception))
            self.assertFalse(scan(self.root, self.model))
        self.open.side_effect = OSError(HF + " " + str(self.root))
        with self.assertRaises(ValueError) as exc:
            self.register()
        self.assertNotIn(str(self.root), str(exc.exception))
        self.assertNotIn("https", str(exc.exception))

    def test_no_overwrite_or_symlinks(self):
        self.folder.mkdir(parents=True)
        target = self.folder / "v1.json"
        target.write_bytes(b"original")
        with self.assertRaises(ValueError):
            self.register()
        with self.assertRaises(FileExistsError):
            importer._publish(self.folder, "v1.json", b"changed")
        self.assertEqual(target.read_bytes(), b"original")
        self.assertEqual(list(self.folder.iterdir()), [target])
        target.unlink()
        try:
            target.symlink_to(self.root / "missing")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            self.register()
        self.folder.rename(self.root / "real")
        self.folder.symlink_to(self.root / "real", target_is_directory=True)
        with self.assertRaises(ValueError):
            self.register()
        self.open.assert_not_called()

    def test_chgnet_only_via_expected_loader(self):
        model = self.models["chgnet_probe"]
        url = HF.replace("v1.json", "model.safetensors")
        self.open.side_effect = [connection(b"opaque"), connection(b"invalid")]
        with patch("examples.chgnet_weights.make_calculator") as validate:
            row = importer.import_checkpoint(self.root, model, url)
            self.assertEqual(row["name"], "model.safetensors")
            self.assertEqual(validate.call_args.kwargs["device"], "cpu")
            self.assertFalse(validate.call_args.kwargs["checkpoint"].exists())
            validate.side_effect = ValueError("SECRET")
            with self.assertRaises(ValueError) as exc:
                importer.import_checkpoint(self.root, model, url.replace("model.safetensors", "new.safetensors"))
            self.assertNotIn("SECRET", str(exc.exception))
            self.assertEqual(scan(self.root, model), [row])

    def test_deadline_does_not_publish_late_result(self):
        release, done = Event(), Event()

        def wait(*_):
            release.wait(2)
            done.set()
            raise TimeoutError

        with patch.object(importer, "_download", side_effect=wait), patch.object(importer, "_SECONDS", 0.02):
            with self.assertRaisesRegex(ValueError, "초과"):
                self.register()
            release.set()
            self.assertTrue(done.wait(2))
        self.assertFalse(scan(self.root, self.model))


_ORIGINAL_OPEN = importer._open
