"""Keep the lab's links, quick preview and downloadable report in sync."""
import re
import struct
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RAW = "https://github.com/ssmjun/matfm-live/raw/refs/heads/main/"


class GuideTest(unittest.TestCase):
    def test_local_links_and_downloads(self):
        for page in [ROOT / "README.md", *DOCS.glob("*.md")]:
            for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf8")):
                with self.subTest(page=page.name, href=href):
                    # Raw HTML renders as source code on GitHub. Point readers to Markdown.
                    self.assertFalse(href.partition("?")[0].endswith(".html")
                                     and ("github" in href or "://" not in href))
                    if href.startswith(RAW):
                        target = ROOT / href.removeprefix(RAW)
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
        with zipfile.ZipFile(DOCS / "media" / "MatFM-Example.zip") as archive:
            self.assertEqual(archive.namelist(), ["MatFM-Example.html"])
            report = archive.read("MatFM-Example.html")
        self.assertEqual(report, (DOCS / "index.html").read_bytes())
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"wbm-4-26499", report)

    def test_offline_demo_and_inline_walkthrough(self):
        filename = "MatFM-Live-Preview.zip"
        with zipfile.ZipFile(DOCS / "media" / filename) as archive:
            self.assertEqual(archive.namelist(), ["MatFM-Live-Preview.html"])
            report = archive.read("MatFM-Live-Preview.html")
        self.assertIn(b"const LIVE=false;", report)
        self.assertIn(b"connect-src 'none'", report)
        for path in (ROOT / "README.md", DOCS / "example.md"):
            body = path.read_text(encoding="utf8")
            self.assertIn(RAW + "docs/media/" + filename, body)
            self.assertRegex(body, r"!\[[^\]]+\]\((?:docs/)?media/results-guide\.webp\)")

    def test_playable_previews(self):
        for name in ("walkthrough", "relaxation", "results-guide"):
            data = (DOCS / "media" / f"{name}.webp").read_bytes()
            self.assertEqual(data[8:12], b"WEBP")
            self.assertIn(b"ANIM", data[:128])
            self.assertGreater(data.count(b"ANMF"), 10)

    def test_results_walkthrough_and_stills(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn("](docs/media/results-guide.webp)", readme)
        self.assertIn(RAW + "docs/media/MatFM-Results.mp4", readme)
        self.assertEqual((DOCS / "media" / "MatFM-Results.mp4").read_bytes()[4:8], b"ftyp")
        for name in ("results", "rank", "materials", "md", "cps"):
            data = (DOCS / "media" / f"wbm-{name}.png").read_bytes()
            self.assertEqual(data[1:4], b"PNG")
            width, height = struct.unpack(">II", data[16:24])
            self.assertGreaterEqual(width, 1600)
            self.assertGreaterEqual(height, 500)
