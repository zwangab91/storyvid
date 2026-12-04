"""Paperwing Studio, the web app: every stage of a film on one page, with its knobs.

    python -m paperwing studio --projects DIR [DIR ...] [--port 8765] [--host 127.0.0.1]
    python -m paperwing studio --snapshot OUT_DIR --projects DIR [DIR ...]

A local server (standard library only) over the port's project folders. It serves the page, the folders' media (with
Range requests, so clips and films seek), and a small JSON API:

    GET   /api/state                         mode, key present, project list
    GET   /api/projects/<key>                project.json + what each stage holds and what is out of date
    PATCH /api/projects/<key>                {"changes": [{"target", "id", "field", "value"}]}  whitelisted knobs only
    POST  /api/projects/<key>/clear          {"asset": voice|keyframe|clip|sheet|legacySheet|cue, "id"}
    POST  /api/projects/<key>/estimate       {"stages": [...], "mode"}
    POST  /api/projects/<key>/run            {"stages": [...], "mode", "budget_usd", "minutes"}   needs GEMINI_API_KEY
    POST  /api/projects/<key>/export         render the film (free)
    GET   /api/jobs/<id>?since=N             a job's status and new log lines
    GET   /api/frame/<key>?src=<rel>&pct=35  one frame of a clip as JPEG (ffmpeg, cached)

Paid runs happen only when the server's environment has GEMINI_API_KEY; without it the page shows the
"Generate assets" workflow command for the project's manifest instead.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import jobs as J
from .model import PILOT_ASSETS, Folder, KnobError, apply_changes, clear_asset, derive, discover, summary

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
REPO = os.path.dirname(os.path.dirname(HERE))
RUNS = os.path.join(REPO, "paperwing", "runs")
FRAME_CACHE = os.path.join(os.path.expanduser("~"), ".cache", "paperwing", "studio-frames")
FRAME_PCTS = (0, 35, 65, 97)
TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}


def _branch() -> str:
    try:
        out = subprocess.run(["git", "-C", REPO, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True,
                             timeout=5)
        b = out.stdout.strip()
        return b if out.returncode == 0 and b and b != "HEAD" else "main"
    except (OSError, subprocess.SubprocessError):
        return "main"


def _manifest(stem: str, ref: str | None = None) -> dict | None:
    path = os.path.join(RUNS, f"{stem}.json")
    if not os.path.isfile(path):
        return None
    rel = f"paperwing/runs/{stem}.json"
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    return {"name": stem, "path": rel, "budget_usd": m.get("budget_usd"), "minutes": m.get("minutes"),
            "mode": m.get("mode") or "smart-complete",
            "story": m.get("pilot") or (m.get("custom") or {}).get("title"),
            "dispatch": f"gh workflow run assets.yml --ref {ref or _branch()} -f manifest={rel} -f max_images=12 "
                        "-f dry_run=false",
            "dryRun": f"python -m storyvid.assets {rel} --out /tmp/{stem} --dry-run",
            "fetch": f"git fetch origin generated-assets && git archive FETCH_HEAD {stem} | tar -x -C <dir>"}


def manifests_for(key: str, ref: str | None = None) -> list[dict]:
    """Manifests in paperwing/runs/ for this folder's story: the one whose outputs this folder is (the workflow names
    the output folder after the manifest, so a re-run of it continues this folder), then other rounds, newest first.
    `ref` is the branch the dispatch command names (default: this checkout's branch)."""
    if not os.path.isdir(RUNS):
        return []
    base = re.sub(r"_r\d+$", "", key)
    stems = [n[:-5] for n in os.listdir(RUNS) if n.endswith(".json")]
    stems = [s for s in stems if s == key or s == base or re.fullmatch(re.escape(base) + r"_r\d+", s)]

    def rank(stem):
        m = re.search(r"_r(\d+)$", stem)
        return (stem != key, -(int(m.group(1)) if m else 1))
    out = []
    for stem in sorted(stems, key=rank):
        m = _manifest(stem, ref)
        if m:
            m["continues"] = stem == key
            out.append(m)
    return out


def manifest_for(key: str) -> dict | None:
    ms = manifests_for(key)
    return ms[0] if ms else None


def _duration(path: str) -> float | None:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=20)
        return float(out.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


_FRAME_SLOTS = threading.BoundedSemaphore(3)  # a clip page asks for many frames at once


def extract_frame(src: str, pct: float, out_path: str, width: int = 480) -> bool:
    with _FRAME_SLOTS:
        return _extract_frame(src, pct, out_path, width)


def _extract_frame(src: str, pct: float, out_path: str, width: int) -> bool:
    dur = _duration(src)
    if not dur:
        return False
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp = out_path + ".tmp.jpg"
    for back in (0.0, 0.25, 0.6, 1.2):  # a seek right at the end can land past the last frame; step back a little
        t = max(0.0, min(dur - 0.06, dur * pct / 100.0) - back)
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
                                "-vf", f"scale={width}:-2", "-q:v", "4", tmp], capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return False
        if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
            os.replace(tmp, out_path)
            return True
        if t == 0.0:
            break
    return False


class App:
    def __init__(self, dirs: list[str]):
        self.dirs = dirs
        self.jobs = J.Jobs()
        self.lock = threading.Lock()
        self.folders = discover(dirs)

    def refresh(self):
        with self.lock:
            self.folders = discover(self.dirs)

    def folder(self, key: str) -> Folder | None:
        f = self.folders.get(key)
        if f is None:
            self.refresh()
            f = self.folders.get(key)
        return f

    def state(self) -> dict:
        self.refresh()
        items = []
        for f in self.folders.values():
            try:
                items.append(summary(f))
            except (OSError, ValueError, KeyError) as e:
                items.append({"key": f.key, "title": f.key, "error": str(e)})
        return {"mode": "live", "readOnly": False, "hasKey": J.has_key(), "canRun": J.has_key(), "projects": items,
                "moods": list(J.MOODS), "branch": _branch()}

    def payload(self, f: Folder) -> dict:
        p = f.load()
        d = derive(f, p)
        running = self.jobs.running_for(f.key)
        latest = self.jobs.latest_for(f.key)
        return {"key": f.key, "project": p, "derived": d, "manifests": manifests_for(f.key),
                "hasKey": J.has_key(), "canRun": J.has_key(), "readOnly": False,
                "job": (running or latest).view(max(0, len((running or latest).lines) - 200)) if (running or latest) else None}


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PaperwingStudio/1"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet: the page polls
            if os.environ.get("PAPERWING_STUDIO_VERBOSE"):
                sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        # ------------------------------------------------------------------ helpers
        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"])

        def _error(self, code: int, msg: str):
            self._json(code, {"error": msg})

        def _write_refusal(self) -> str | None:
            """Why this PATCH/POST is refused, or None. Edits and paid runs come only from this server's own page:
            a JSON content type (so another site's page needs a CORS preflight, which this server never grants),
            a loopback or bound Host (no DNS rebinding) and, when the browser sends one, a same-origin Origin."""
            if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return "send JSON (Content-Type: application/json)"
            host = (self.headers.get("Host") or "").strip().lower()
            name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
            bound = (self.server.server_address[0] or "").lower()
            if name not in ("127.0.0.1", "localhost", "[::1]") and not (bound not in ("", "0.0.0.0", "::") and name == bound):
                return "unexpected Host header"
            origin = self.headers.get("Origin")
            if origin and origin.lower() != f"http://{host}":
                return "cross-origin request refused"
            return None

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 2_000_000:
                raise KnobError("request too large")
            raw = self.rfile.read(n) if n else b"{}"
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                raise KnobError("body is not JSON")
            if not isinstance(data, dict):
                raise KnobError("body must be a JSON object")
            return data

        def _file(self, path: str):
            if not path or not os.path.isfile(path):
                return self._error(404, "not found")
            size = os.path.getsize(path)
            ctype = TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] or \
                "application/octet-stream"
            rng = self.headers.get("Range")
            start, end = 0, size - 1
            code = 200
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
                if not m or (not m.group(1) and not m.group(2)):
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                code = 206
            length = end - start + 1
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Last-Modified", self.date_time_string(int(os.path.getmtime(path))))
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            try:
                with open(path, "rb") as fh:
                    fh.seek(start)
                    left = length
                    while left > 0:
                        chunk = fh.read(min(256 * 1024, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _route(self):
            u = urllib.parse.urlsplit(self.path)
            parts = [urllib.parse.unquote(p) for p in u.path.split("/") if p]
            return u, parts, urllib.parse.parse_qs(u.query)

        # ------------------------------------------------------------------ GET / HEAD
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u, parts, q = self._route()
            try:
                if not parts:
                    return self._file(os.path.join(STATIC, "index.html"))
                if parts[0] == "static" and len(parts) == 2 and re.fullmatch(r"[A-Za-z0-9_.-]+", parts[1]):
                    return self._file(os.path.join(STATIC, parts[1]))
                if parts[0] == "files" and len(parts) >= 3:
                    f = app.folder(parts[1])
                    if not f:
                        return self._error(404, "no such project")
                    rel = "/".join(parts[2:])
                    if os.path.splitext(rel)[1].lower() in (".mp4", ".webm") and "/" not in rel:
                        path = os.path.join(f.path, rel)  # an exported film next to project.json
                        return self._file(path if os.path.isfile(path) else None)
                    return self._file(f.file(rel))
                if parts[0] == "pilot" and len(parts) == 2:
                    name = os.path.basename(parts[1])
                    return self._file(os.path.join(PILOT_ASSETS, name))
                if parts[0] == "api":
                    return self._api_get(parts[1:], q)
                return self._error(404, "not found")
            except (BrokenPipeError, ConnectionResetError):
                return None

        def _api_get(self, parts, q):
            if parts == ["state"]:
                return self._json(200, app.state())
            if len(parts) == 2 and parts[0] == "projects":
                f = app.folder(parts[1])
                if not f:
                    return self._error(404, "no such project")
                return self._json(200, app.payload(f))
            if len(parts) == 2 and parts[0] == "jobs":
                job = app.jobs.get(parts[1])
                if not job:
                    return self._error(404, "no such job")
                since = int((q.get("since") or ["0"])[0] or 0)
                return self._json(200, job.view(since))
            if len(parts) == 2 and parts[0] == "frame":
                f = app.folder(parts[1])
                src = (q.get("src") or [""])[0]
                try:
                    pct = float((q.get("pct") or ["0"])[0])
                except ValueError:
                    pct = 0.0
                path = f.file(src) if f else None
                if not path:
                    return self._error(404, "no such clip")
                pct = max(0.0, min(100.0, pct))
                st = os.stat(path)
                h = hashlib.sha1(f"{path}|{st.st_mtime}|{st.st_size}|{pct}".encode()).hexdigest()[:20]
                out = os.path.join(FRAME_CACHE, f"{h}.jpg")
                if not os.path.isfile(out) and not extract_frame(path, pct, out):
                    return self._error(500, "could not read a frame (is ffmpeg installed?)")
                return self._file(out)
            return self._error(404, "not found")

        # ------------------------------------------------------------------ PATCH / POST
        def do_PATCH(self):
            u, parts, q = self._route()
            why = self._write_refusal()
            if why:
                return self._error(403, why)
            if len(parts) != 3 or parts[:2] != ["api", "projects"]:
                return self._error(404, "not found")
            f = app.folder(parts[2])
            if not f:
                return self._error(404, "no such project")
            if app.jobs.running_for(f.key):
                return self._error(409, "a run is in progress for this project; edits wait until it finishes")
            try:
                body = self._body()
                with app.lock:
                    p = f.load()
                    recs = apply_changes(p, body.get("changes"))
                    if recs:
                        f.save(p, recs)
                return self._json(200, {**app.payload(f), "changed": len(recs)})
            except KnobError as e:
                return self._error(400, str(e))

        def do_POST(self):
            u, parts, q = self._route()
            why = self._write_refusal()
            if why:
                return self._error(403, why)
            if len(parts) != 4 or parts[:2] != ["api", "projects"]:
                return self._error(404, "not found")
            f = app.folder(parts[2])
            if not f:
                return self._error(404, "no such project")
            action = parts[3]
            try:
                body = self._body()
                if action == "estimate":
                    p = f.load()
                    stages, mode = _stages_mode(body)
                    return self._json(200, J.estimate_run(p, derive(f, p), stages, mode))
                if app.jobs.running_for(f.key):
                    return self._error(409, "a job is already running for this project")
                if action == "clear":
                    with app.lock:
                        p = f.load()
                        rec = clear_asset(p, str(body.get("asset")), body.get("id"))
                        f.save(p, [rec])
                    return self._json(200, app.payload(f))
                if action == "export":
                    p = f.load()
                    if not any(s.get("keyframeImage") or s.get("videoClipUrl") for s in p.get("scenes") or []):
                        return self._error(400, "nothing to export yet: no keyframes or clips")
                    job = app.jobs.start(f.key, "export", "Export film", J.export_film(f, p.get("slug") or f.key))
                    return self._json(202, job.view())
                if action == "run":
                    if not J.has_key():
                        return self._error(403, "no GEMINI_API_KEY in the server's environment: paid runs go through "
                                                "the Generate assets workflow")
                    stages, mode = _stages_mode(body)
                    budget = body.get("budget_usd")
                    if budget is None or isinstance(budget, bool) or not isinstance(budget, (int, float)) or budget <= 0:
                        return self._error(400, "give a spend cap for this run (budget_usd > 0)")
                    minutes = body.get("minutes")
                    minutes = float(minutes) if isinstance(minutes, (int, float)) and minutes > 0 else None
                    label = f"{'Fresh rebuild' if mode == 'fresh-rebuild' else 'Run'}: {', '.join(stages)}"
                    job = app.jobs.start(f.key, "run", label, J.run_stages(f, stages, mode, float(budget), minutes))
                    return self._json(202, job.view())
                return self._error(404, "unknown action")
            except KnobError as e:
                return self._error(400, str(e))
            except RuntimeError as e:
                return self._error(409, str(e))

    return Handler


def _stages_mode(body: dict):
    stages = body.get("stages") or list(J.STAGE_ORDER)
    if not isinstance(stages, list) or not stages or any(s not in J.STAGE_ORDER for s in stages):
        raise KnobError(f"stages must be a list from {', '.join(J.STAGE_ORDER)}")
    mode = body.get("mode") or "smart-complete"
    if mode not in J.MODES:
        raise KnobError(f"mode must be one of {', '.join(J.MODES)}")
    return [s for s in J.STAGE_ORDER if s in stages], mode


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return  # a media element cancelled its download (the page moved on); nothing went wrong
        super().handle_error(request, client_address)


def make_server(dirs: list[str], host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    app = App(dirs)
    srv = _Server((host, port), make_handler(app))
    srv.app = app  # type: ignore[attr-defined]
    return srv


def serve(dirs: list[str], host: str = "127.0.0.1", port: int = 8765):
    srv = make_server(dirs, host, port)
    app = srv.app  # type: ignore[attr-defined]
    url = f"http://{host if host not in ('0.0.0.0', '') else '127.0.0.1'}:{srv.server_address[1]}/"
    print(f"Paperwing Studio: {len(app.folders)} project(s) from {', '.join(dirs)}", flush=True)
    print(f"  {url}", flush=True)
    print("  paid runs: " + ("enabled (GEMINI_API_KEY is set; every run asks for a spend cap)" if J.has_key()
                             else "off (no GEMINI_API_KEY; the page shows the Generate assets workflow command)"),
          flush=True)
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


__all__ = ["App", "FRAME_PCTS", "extract_frame", "make_server", "manifest_for", "manifests_for", "serve"]
