"""Keep the lab's links, quick preview and downloadable report in sync."""
from hashlib import sha256
import re
import struct
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RAW = "https://github.com/ssmjun/matfm-live/raw/refs/heads/main/"


class GuideTest(unittest.TestCase):
    def assert_report_brand(self, report):
        self.assertIn(b"<title>MatEval Live", report)
        self.assertIn(b"MatEval <b>Live</b>", report)
        self.assertIn(b"<footer><span>MatEval Live", report)

    def test_local_links_and_downloads(self):
        for page in [ROOT / "README.md", *DOCS.glob("*.md")]:
            for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf8")):
                with self.subTest(page=page.name, href=href):
                    # Raw HTML renders as source code on GitHub. Point readers to Markdown.
                    self.assertFalse(href.partition("?")[0].endswith(".html")
                                     and ("github" in href or "://" not in href))
                    if href.startswith(RAW):
                        target = ROOT / href.removeprefix(RAW).partition("?")[0]
                        self.assertTrue(target.is_file() and target.stat().st_size > 0)
                        self.assertIn(target.suffix, (".mp4", ".zip"))
                    elif "://" not in href:
                        path, _, anchor = href.partition("#")
                        target = page.parent / path if path else page
                        self.assertTrue(target.is_file())
                        if anchor:
                            headings = re.findall(r"^#+ (.*)$", target.read_text(encoding="utf8"), re.M)
                            slugs = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                            self.assertIn(anchor, slugs)

    def test_example_download(self):
        with zipfile.ZipFile(DOCS / "media" / "MatEval-Example.zip") as archive:
            self.assertEqual(archive.namelist(), ["MatEval-Example.html"])
            report = archive.read("MatEval-Example.html")
        self.assertEqual(report, (DOCS / "index.html").read_bytes())
        self.assert_report_brand(report)
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"wbm-4-26499", report)

    def test_offline_demo_and_inline_walkthrough(self):
        filename = "MatEval-Live-Preview.zip"
        with zipfile.ZipFile(DOCS / "media" / filename) as archive:
            self.assertEqual(archive.namelist(), ["MatEval-Live-Preview.html"])
            report = archive.read("MatEval-Live-Preview.html")
        self.assert_report_brand(report)
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"connect-src 'none'", report)
        for path in (ROOT / "README.md", DOCS / "example.md"):
            body = path.read_text(encoding="utf8")
            self.assertIn(RAW + "docs/media/" + filename, body)

    def test_guide_urls_track_media_content(self):
        # Reusing the URL of a cached animation can leave obsolete copy visible.
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        example = (DOCS / "example.md").read_text(encoding="utf8")
        for prefix, movie, pages in (
                ("results-mae", "MatEval-Results.mp4", [readme, example]),
                ("discovery-extras", "MatEval-Discovery-Extras.mp4",
                 [(DOCS / "discovery-extras.md").read_text(encoding="utf8")]),
                ("tutorial-mae", "MatEval-Live-Tutorial.mp4", [readme])):
            clips = list((DOCS / "media").glob(f"{prefix}-*.webp"))
            self.assertEqual(len(clips), 1)
            digest = sha256(clips[0].read_bytes()).hexdigest()[:10]
            self.assertEqual(clips[0].name, f"{prefix}-{digest}.webp")
            video = (DOCS / "media" / movie).read_bytes()
            self.assertEqual(video[4:8], b"ftyp")
            version = sha256(video).hexdigest()[:10]
            for body in pages:
                self.assertRegex(body, rf"!\[[^\]]+\]\((?:docs/)?media/{re.escape(clips[0].name)}\)")
                self.assertIn(f"{RAW}docs/media/{movie}?v={version})", body)
                self.assertNotRegex(body, r"차\s*년|연차|년차|[123]\s*년도")

    def test_playable_previews(self):
        self.assertTrue((DOCS / "media" / "relaxation.webp").is_file())
        for path in (DOCS / "media").glob("*.webp"):
            data = path.read_bytes()
            self.assertEqual(data[8:12], b"WEBP")
            self.assertIn(b"ANIM", data[:128])
            self.assertGreater(data.count(b"ANMF"), 10)

    def test_results_walkthrough_and_stills(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn("](docs/media/results-mae-", readme)
        self.assertIn("](docs/media/tutorial-mae-", readme)
        for name in ("results", "rank", "materials", "md", "cps"):
            data = (DOCS / "media" / f"wbm-{name}.png").read_bytes()
            self.assertEqual(data[1:4], b"PNG")
            width, height = struct.unpack(">II", data[16:24])
            self.assertGreaterEqual(width, 1600)
            self.assertGreaterEqual(height, 500)
