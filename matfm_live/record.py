"""One append-only journal per job. The web UI never imports user models."""
from __future__ import annotations

import base64
import gzip
import io
import json

from .audit import assess, evaluate, write_reports
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

STATIC = Path(__file__).parent / "static"


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _pack(events):
    """Avoid a second, uncompressed copy of the full WBM journal in memory."""
    if len(events) < 8192:
        data = encode(events)
        if len(data) <= 1_500_000:
            return data
        compressed = gzip.compress(data.encode(), compresslevel=5, mtime=0)
    else:
        buffer = io.BytesIO()
        with gzip.GzipFile(mode="wb", fileobj=buffer, compresslevel=5, mtime=0) as stream:
            stream.write(b"[")
            for offset in range(0, len(events), 512):
                if offset:
                    stream.write(b",")
                stream.write(encode(events[offset:offset+512])[1:-1].encode())
            stream.write(b"]")
        compressed = buffer.getvalue()
    return 'gz:' + base64.b64encode(compressed).decode()


def page(events, live=False, reports=None, reference=None):
    """Emit a portable, offline HTML document, including untrusted text as data."""
    from .ranking import public_boards
    template = (STATIC / "index.html").read_text(encoding="utf-8")
    for filename in ("mbviz.css", "discovery.css", "discovery.js", "style.css", "dark.css",
                     "locale.js", "language-switch.js", "crystal.js", "alignment.js", "targets.js", "viewer.js", "diagnostics.js", "dashboard.js",
                     "dashboard.css", "explorer.css", "studio.css", "launcher.js", "flow.js",
                     "explorer.js", "analysis.css", "forecast.js", "weakness.js", "analysis.js"):
        template = template.replace("%%" + filename + "%%",
                                    (STATIC / filename).read_text(encoding="utf-8"))
    # Keep the browser DOM small and preserve every prediction and 3D frame.
    reports = assess(events) if reports is None else reports
    data = _pack(events)
    return (template.replace("%%LIVE%%", encode(live))
            .replace("%%REFERENCE%%", encode(reference).replace("<", "\\u003c"))
            .replace("%%PUBLIC_BOARDS%%", encode(public_boards()).replace("<", "\\u003c"))
            .replace("%%CHECKS%%", encode(reports).replace("<", "\\u003c"))
            .replace("%%EVENTS%%", data.replace("<", "\\u003c")))


def read_logs(paths):
    rows = []
    for number, path in enumerate(paths):
        with Path(path).open(encoding="utf-8") as source:
            for index, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError as exc:
                    # A killed worker may leave a partially written final line.
                    if not line.endswith("\n"):
                        break
                    raise ValueError(f"Invalid event in {path} line {index}") from exc
                if not isinstance(row, dict) or "type" not in row:
                    raise ValueError(f"Invalid event in {path} line {index}")
                row["job"] = str(number)
                rows.append(row)
    return rows


class Recorder:
    def __init__(self, folder, meta):
        self.folder = folder
        self.meta = meta
        self.events = []
        self._lock = threading.Lock()
        self.start = time.monotonic()
        self.finished = False
        self.reports = {}
        self.extra = {}

    def snapshot(self, start=0):
        with self._lock:
            return self.events[start:], self.finished

    def emit_for(self, job):
        path = self.folder / (job + ".jsonl")

        def emit(kind, **fields):
            event = dict(fields, type=kind, job=job, t=round(time.monotonic() - self.start, 4))
            summary = None
            if kind in ('summary', 'error', 'skip'):
                summary = evaluate([x for x in self.events if x['job']==job] + [event])
            line = encode(event)
            with self._lock:
                with path.open("a", encoding="utf-8") as stream:
                    stream.write(line + "\n")
                self.events.append(event)
                if summary:
                    self.reports[job] = summary
            if kind in ("task", "crystal", "train", "fold", "summary", "error"):
                brief = {k: v for k, v in fields.items() if k in (
                    "task", "id", "name", "model", "fold", "score", "mae", "auc", "f1", "message"
                )}
                print(f"[{job}] {kind} {brief}", flush=True)
        return emit

    def finish(self):
        target = self.folder / "report.html"
        events = self.snapshot()[0]
        self.reports = assess(events)
        from .timing import write_timing_csv
        write_reports(self.reports, self.folder / "scores")
        write_timing_csv(events, self.reports, self.extra, self.folder / "timing.csv")
        target.write_text(page(events, reports=self.reports, reference=self.extra), encoding="utf-8")
        with self._lock:
            self.finished = True
        return target


def serve(recorder):
    """Read-only localhost viewer. No file path arguments and no execution routes."""
    prefix = "/" + secrets.token_urlsafe(18) + "/"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path)
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            if path.path == prefix:
                body, mime = page([], live=True), "text/html"
            elif path.path == prefix + "events":
                if not path.query.isdigit() or len(path.query) > 10:
                    return self.send_error(400)
                start = int(path.query)
                end = start + 8192
                with recorder._lock:
                    events = recorder.events[start:end]
                    more = end < len(recorder.events)
                    payload = {"rows": events, "done": recorder.finished and not more,
                               "total_events": len(recorder.events)}
                    if more:
                        payload["more"] = True
                    reports = {} if more else {job:r for job,r in recorder.reports.items()
                                               if r.get("status") != "partial"}
                if reports:
                    payload["checks"] = reports
                if recorder.extra or events:
                    payload["extra"] = recorder.extra.copy()
                    payload["elapsed"] = time.monotonic()-recorder.start
                body, mime = encode(payload), "application/json"
            elif path.path == prefix + "report.html" and recorder.finished:
                body = (recorder.folder / "report.html").read_text(encoding="utf-8")
                mime = "text/html"
            else:
                return self.send_error(404)
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; frame-ancestors 'none'; img-src data:")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{prefix}"
