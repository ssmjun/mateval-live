"""No network or model download required for this suite."""
import errno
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
HF_MODEL = "https://huggingface.co/lab/model"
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

    def test_model_page_preflight_before_network(self):
        for url in (None, HF, HF_MODEL + "/tree/dev", HF_MODEL + "/tree/main/weights",
                    HF_MODEL + "/blob/main/v1.json", HF_MODEL + "?download=1", HF_MODEL + "?",
                    HF_MODEL + "#files", HF_MODEL + "\n", HF_MODEL + "/%2F",
                    HF_MODEL.replace("https", "http"), HF_MODEL.replace(".co", ".co:443"),
                    HF_MODEL.replace(".co", ".co.invalid"), "https://github.com/lab/model",
                    "https://huggingface.co/../model", "https://huggingface.co/lab/../SECRET"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "^Hugging Face 모델 주소"):
                importer.huggingface_files(url)
        for url in (HF_MODEL + "?access_token=SECRET", HF_MODEL.replace("://", "://u:SECRET@")):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "^인증 정보") as exc:
                importer.huggingface_files(url)
            self.assertNotIn("SECRET", str(exc.exception))
        for path in ("UMA", "uma/tree/main/", "uma-m-1p1"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "^UMA는"):
                importer.huggingface_files("https://huggingface.co/facebook/" + path)
        self.open.assert_not_called()

    def test_model_file_listing_only_fetches_metadata(self):
        names = ["config.json", "weights/chgnet.safetensors", "vectors.json", "vectors.json",
                 "uma-s-1p1.safetensors", ".hidden.json", "../../a.json", "part//file.json",
                 "/absolute.json", "a/./b.json", "note.md", "large.pt", "a.json?token=SECRET",
                 "foo%2fbar.json", "https://other.invalid/a.json", "bad\\path.json",
                 "bad\nname.json", "a" * 161 + ".json", "hi/" * 700 + "long.json", None]
        metadata = dict(id="lab/model", private=False, gated=False,
                        siblings=[dict(rfilename=name, url="https://other.invalid/SECRET")
                                  for name in names] + [None, {}])
        for suffix in ("", "/", "/tree/main", "/tree/main/"):
            with self.subTest(suffix=suffix):
                item = connection(json.dumps(metadata).encode())
                self.open.side_effect = [item]
                with patch.object(importer, "_download") as weights:
                    files = importer.huggingface_files(HF_MODEL + suffix)
                    weights.assert_not_called()
                self.assertEqual(self.open.call_args.args[0], "huggingface.co")
                item.request.assert_called_once_with(
                    "GET", "/api/models/lab/model",
                    headers={"Accept": "application/json", "Accept-Encoding": "identity"})
                item.close.assert_called_once()
                self.assertTrue(item.getresponse.return_value.closed)
                expected = ["weights/chgnet.safetensors", "vectors.json", "config.json"]
                self.assertEqual(files, [dict(name=name, url=f"{HF_MODEL}/resolve/main/{name}")
                                         for name in expected])
                self.assertNotIn("SECRET", json.dumps(files))
                for row in files:
                    self.assertEqual(importer._parse(row["url"]).hostname, "huggingface.co")
        self.assertEqual(self.open.call_count, 4)
        self.assertFalse(self.root.exists())

    def test_model_file_listing_orders_before_capping(self):
        siblings = [dict(rfilename=f"{i}.json") for i in range(50)]
        siblings.append(dict(rfilename="chgnet.safetensors"))
        data = dict(private=False, gated=False, siblings=siblings)
        self.open.side_effect = [connection(json.dumps(data).encode())]
        files = importer.huggingface_files(HF_MODEL)
        self.assertEqual(len(files), 30)
        self.assertEqual(files[0]["name"], "chgnet.safetensors")

    def test_model_listing_rejects_redirects_restricted_and_bad_metadata(self):
        normal = dict(private=False, gated=False, siblings=[dict(rfilename="weights.json")])
        def reply(**changes):
            return connection(json.dumps(normal | changes).encode())
        for item, prefix in [
            (connection(status=302, Location=HF + "?token=SECRET"), "모델 파일 목록"),
            (connection(status=401), "공개 접근"), (connection(status=403), "공개 접근"),
            (connection(status=404), "모델을 찾을 수 없습니다"),
            (reply(gated="manual"), "공개 접근"), (reply(gated="auto"), "공개 접근"),
            (reply(private=True), "공개 접근"), (reply(private="false"), "공개 접근"),
            (reply(id="other/SECRET"), "모델 파일 목록"), (reply(siblings=None), "모델 파일 목록"),
            (reply(siblings=[]), "지원하는 파일"), (reply(siblings=[{"rfilename": "model.pt"}]), "지원하는 파일"),
            (connection(b"SECRET"), "모델 파일 목록"), (connection(b"[]"), "모델 파일 목록"),
            (connection(b"{}" + b" " * (1024 * 1024)), "모델 파일 목록"),
            (connection(b"{}", **{"Content-Length": "100000000"}), "모델 파일 목록"),
            (connection(b"{}", **{"Content-Length": "5"}), "모델 파일 목록"),
            (connection(json.dumps(normal).encode(), **{"Content-Encoding": "gzip"}), "모델 파일 목록")
        ]:
            self.open.reset_mock()
            self.open.side_effect = [item]
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, "^" + prefix) as exc:
                importer.huggingface_files(HF_MODEL)
            self.assertNotIn("SECRET", str(exc.exception))
            self.open.assert_called_once()
            item.close.assert_called_once()
            self.assertTrue(item.getresponse.return_value.closed)
        self.open.side_effect = OSError("SECRET")
        with self.assertRaises(ValueError) as exc:
            importer.huggingface_files(HF_MODEL)
        self.assertNotIn("SECRET", str(exc.exception))
        self.assertFalse(self.root.exists())

    def test_model_listing_respects_worker_limit_and_deadline(self):
        release, done = Event(), Event()
        def wait(*_):
            release.wait(2)
            done.set()
            raise TimeoutError
        self.open.side_effect = wait
        with patch.object(importer, "_SLOTS", importer.BoundedSemaphore(1)), patch.object(importer, "_SECONDS", .02):
            try:
                with self.assertRaisesRegex(ValueError, "시간이 초과"):
                    importer.huggingface_files(HF_MODEL)
                with self.assertRaisesRegex(ValueError, "다른 다운로드"):
                    importer.huggingface_files(HF_MODEL)
                self.open.assert_called_once()
            finally:
                release.set()
                self.assertTrue(done.wait(2))
                self.assertTrue(importer._SLOTS.acquire(timeout=1))
                importer._SLOTS.release()

    def test_uma_page_and_checkpoint_rejected_without_fetch_or_read(self):
        base = "https://huggingface.co/facebook/UMA"
        for url in (base, base + "/", base + "/tree/main", base + "/blob/main/uma-s-1p1.pt",
                    base + "/resolve/main/model.safetensors?download=true",
                    base.lower() + "-s-1p1/resolve/main/v1.json",
                    RAW.replace("v1.json", "uma-m-1p1.pt")):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "^UMA는"):
                self.register(url)
        stream = Mock()
        for name in ("uma-s-1p1.pt", "UMA-M-1p1 (1).pt", "uma-s-1p2.safetensors"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "^UMA는"):
                importer.upload_checkpoint(self.root, self.models["chgnet_probe"], name, stream, 100_000_000)
        stream.read.assert_not_called()
        self.open.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_actionable_link_errors_before_network(self):
        cases = [
            ("https://huggingface.co/lab/model", "Hugging Face 모델 페이지"),
            ("https://huggingface.co/lab/model/tree/main", "Hugging Face 모델 페이지"),
            ("https://github.com/lab/model/", "GitHub 저장소 페이지"),
            ("https://github.com/lab/model/releases/tag/v1", "GitHub 저장소 페이지"),
            (HF.replace("/resolve/", "/blob/"), "파일 미리보기 주소"),
            ("https://github.com/lab/model/blob/main/v1.json?raw=true", "파일 미리보기 주소"),
            (HF.replace("v1.json", "index.html"), "HTML 페이지"),
            (RAW.replace("v1.json", "v1.pt"), "지원하지 않는 확장자"),
            (HF + "?download=true&access_token=SECRET", "인증 정보가 포함된 주소"),
            (HF + "?%74oken=SECRET", "인증 정보가 포함된 주소"),
            (HF.replace("https://", "https://user:SECRET@"), "인증 정보가 포함된 주소"),
            ("https://huggingface.co/facebook/UMA?token=SECRET", "인증 정보가 포함된 주소"),
        ]
        for url, prefix in cases:
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "^" + prefix) as exc:
                self.register(url)
            self.assertNotIn("SECRET", str(exc.exception))
        self.open.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_http_status_and_html_are_not_model_errors(self):
        for status in (401, 403, 404):
            with self.subTest(status=status):
                self.open.side_effect = [connection(b"SECRET", status=status)]
                with self.assertRaises(ValueError) as exc:
                    self.register()
                self.assertIn(str(status), str(exc.exception))
                self.assertNotIn("SECRET", str(exc.exception))
        for reply in (connection(b"SECRET", **{"Content-Type": "text/html; charset=utf-8"}),
                      connection(b"  <!doctype HTML>SECRET"), connection(b"<html>SECRET")):
            self.open.side_effect = [reply]
            with self.assertRaisesRegex(ValueError, "^HTML 페이지") as exc:
                self.register()
            self.assertNotIn("SECRET", str(exc.exception))
        self.assertFalse(self.root.exists())

    def test_disk_errors_are_safe_to_display(self):
        for code, prefix in ((errno.ENOSPC, "저장 공간이 부족합니다"), (errno.EROFS, "저장 폴더에 쓸 수 없습니다"),
                             (errno.EACCES, "저장 폴더에 쓸 수 없습니다")):
            with (self.subTest(code=code), patch.object(importer, "_checked", return_value=VECTORS),
                  patch.object(importer, "_publish", side_effect=OSError(code, "SECRET", str(self.root))),
                  self.assertRaisesRegex(ValueError, "^" + prefix) as exc):
                self.register()
            self.assertNotIn("SECRET", str(exc.exception))
            self.assertNotIn(str(self.root), str(exc.exception))
        self.open.assert_not_called()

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
