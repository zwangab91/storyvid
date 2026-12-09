"""The site's JSON API: what Paperwing's own screens (paperwing/ui, at /paperwing/) call, over the films in the Google
Cloud Storage bucket (docs/STORAGE.md).

    api/studio.py                          the Vercel function (its `handler` subclasses HostedHandler)
    python -m paperwing studio [--port N]  the same site served locally: this API and the built pages
                                           (paperwing/ui/dist, from bash scripts/build_site.sh)

Vercel serves the pages (vercel.json, scripts/build_site.sh), behind the sign-in (middleware.ts); the site root opens
/paperwing/. The API:

  GET  /api/ui/projects, versions, project      the stories, a story's versions, one version (paperwing_ui.py)
  GET  /api/ui/archives, takes                  Paperwing's Drive Library over the bucket (cloud_library.py)
  POST /api/ui/save, commit, discard, continue  keep a change in the film's draft; Save Version; Discard; Continue from
  POST /api/ui/restore, lock, plan, sync, load  Paperwing's Drive panel and Library over the bucket
  POST /api/projects/exp~<id>/promote           the versions page's Promote: the experiment becomes its film's next
                                                version
  GET  /api/films?area=, /api/projects/<key>/history, /api/projects/<key>/record[?version=N]
                                                films, versions and a version's files with signed links, for
                                                python -m paperwing.store --studio (a Claude Code session, read token)
  POST /api/login, /api/logout
  GET  /api/ui/run?key=                         a film's newest run and its progress (runs.py)
  POST /api/ui/run/estimate, start, cancel      Auto Produce and the Screening Room's .mp4 render as Cloud Run runs
  POST /api/ui/ticket, fix-budget               tickets for the studio's Gemini service on Cloud Run (the Generate
                                                buttons: paperwing/service.py) and the film's fix budget
  POST /api/pipeline/*, /api/archive/*, /api/export/*
                                                Paperwing's own generate and export calls: not here (the pages send
                                                Generate to the Gemini service, and runs to Cloud Run).

Every version the site saves waits while a run of that film is going (`run_before_save`): a Cloud Run execution that
saves to it, or an open run checkpoint in the bucket. The bucket and the Cloud Run job are named in
paperwing/store.json; the function signs in to Google Cloud with its Vercel OIDC token (no key), and a local server
with PAPERWING_GCS_TOKEN.

Access (environment variables):
  STUDIO_PASSWORD       signs in for edits. Unset: the site is read-only.
  STUDIO_VIEW_PASSWORD  optional; a sign-in that views only. Once either password is set, every read needs a sign-in
                        too (as middleware.ts asks for every page); with neither set everything is open (local use).
  STUDIO_SESSION_SECRET optional extra key for the session cookie (the cookie is also keyed on the passwords, so
                        changing a password signs everyone out).
  STUDIO_READ_TOKEN     optional; a token for machines (a Claude Code session) that read without signing in: sent as
                        "Authorization: Bearer <token>" on a GET, it gives the view role. Never edits.
  STUDIO_FOLDERS        optional comma-separated fnmatch patterns of the films to list (default: every film); an
                        experiment is listed when its id or the film it was made from matches
  STUDIO_REPO           owner/name of this repository, where Paperwing's pilot art is read from (default: the Vercel
                        project's repository)

A session is an HMAC-signed HttpOnly, Secure, SameSite=Strict cookie. Passwords are compared in constant time and
failed sign-ins are rate limited per client and per instance. Writes are JSON only, from an Origin naming this host.
"""
from __future__ import annotations

import fnmatch
import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
import urllib.parse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .. import cloudrun as CR
from .. import gcs as G
from .. import previews
from .. import store as S
from . import takes as T
from .bucket import EXP, BucketFolder, console_url, key_of, parse_key
from .cloud_library import CloudLibrary, lock_guard, refuse_if_locked
from .model import BadRequest
from .paperwing_ui import BadSave, PaperwingUI
from .runs import Runs

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
UI_DIST = os.path.join(REPO, "paperwing", "ui", "dist")
RAW = "https://raw.githubusercontent.com"  # Paperwing's pilot art, from this (public) repository
TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
         ".woff2": "font/woff2", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8"}

COOKIE = "pw_studio"
SESSION_SECONDS = 14 * 24 * 3600
FAIL_WINDOW = 15 * 60
FAILS_PER_CLIENT = 5
FAILS_PER_INSTANCE = 30
FAIL_DELAY = 0.75  # seconds added to every failed sign-in
RUN_LIMIT_S = 3 * 3600  # the Cloud Run job's task timeout (cloud-run.yml): no run goes on longer
UI_WRITES = {"save": "save", "commit": "commit", "discard": "discard", "continue": "continue_from"}
LIBRARY_WRITES = {"restore": "restore", "lock": "lock", "plan": "plan", "sync": "sync", "load": "load"}
RUN_WRITES = {"estimate": "estimate", "start": "start", "cancel": "cancel"}
FIX_WRITES = {"ticket": "ticket", "fix-budget": "fix_budget"}
UI_READ_ONLY = ("Not here: the studio's pages send Generate to the studio's Gemini service on Cloud Run, and Auto Produce "
                "and the .mp4 render start a run of the film on Cloud Run. Reload the page to get the current pages.")


def quote_path(path: str) -> str:
    return "/".join(urllib.parse.quote(p, safe="") for p in path.split("/"))


class Settings:
    def __init__(self, env=None):
        env = os.environ if env is None else env

        def get(name, default=""):
            return (env.get(name) or default).strip()
        owner, slug = get("VERCEL_GIT_REPO_OWNER"), get("VERCEL_GIT_REPO_SLUG")
        self.repo = get("STUDIO_REPO") or (f"{owner}/{slug}" if owner and slug else "zwangab91/storyvid")
        self.code_ref = get("VERCEL_GIT_COMMIT_SHA") or get("VERCEL_GIT_COMMIT_REF") or "main"  # for the pilot art
        self.edit_password = env.get("STUDIO_PASSWORD") or ""
        self.view_password = env.get("STUDIO_VIEW_PASSWORD") or ""
        self.session_secret = env.get("STUDIO_SESSION_SECRET") or ""
        self.read_token = env.get("STUDIO_READ_TOKEN") or ""
        self.folders = [p.strip() for p in get("STUDIO_FOLDERS").split(",") if p.strip()]


def _digest(s: str) -> bytes:
    return hashlib.sha256(s.encode("utf-8")).digest()


class Auth:
    """Passwords, signed session cookies and the failed-sign-in limiter."""

    def __init__(self, s: Settings):
        self.edit = s.edit_password
        self.view = s.view_password
        self.read_token = s.read_token
        self.key = hashlib.sha256("\0".join(["paperwing-studio-session", s.session_secret, self.edit, self.view])
                                  .encode("utf-8")).digest()
        self.fails: dict[str, deque] = {}
        self.all_fails: deque = deque()
        self.lock = threading.Lock()

    def check(self, password: str) -> str | None:
        """The role a password gives, compared in constant time (both comparisons always run)."""
        given = _digest(password)
        is_edit = bool(self.edit) and hmac.compare_digest(given, _digest(self.edit))
        is_view = bool(self.view) and hmac.compare_digest(given, _digest(self.view))
        return "edit" if is_edit else "view" if is_view else None

    def bearer(self, header: str | None) -> bool | None:
        """An "Authorization: Bearer" header: True if it carries STUDIO_READ_TOKEN, False if it carries anything else,
        None if there is none."""
        if not header:
            return None
        kind, _, value = header.strip().partition(" ")
        if kind.lower() != "bearer" or not value.strip():
            return False
        return bool(self.read_token) and hmac.compare_digest(_digest(value.strip()), _digest(self.read_token))

    def _sign(self, payload: str) -> str:
        return hmac.new(self.key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def token(self, role: str, now: float | None = None) -> str:
        payload = f"{role}.{int((now or time.time()) + SESSION_SECONDS)}"
        return f"{payload}.{self._sign(payload)}"

    def role(self, cookie_header: str | None) -> str | None:
        if not cookie_header:
            return None
        try:
            c = SimpleCookie()
            c.load(cookie_header)
        except Exception:
            return None
        morsel = c.get(COOKIE)
        if not morsel:
            return None
        parts = morsel.value.split(".")
        if len(parts) != 3 or parts[0] not in ("edit", "view") or not parts[1].isdigit():
            return None
        if not hmac.compare_digest(parts[2], self._sign(f"{parts[0]}.{parts[1]}")):
            return None
        if int(parts[1]) < time.time():
            return None
        if parts[0] == "edit" and not self.edit:
            return None
        return parts[0]

    def wait_for(self, client: str) -> int:
        """Seconds this client must wait before another try (0: go ahead)."""
        now = time.time()
        with self.lock:
            for q in [self.all_fails, *self.fails.values()]:
                while q and q[0] < now - FAIL_WINDOW:
                    q.popleft()
            for k in [k for k, q in self.fails.items() if not q]:
                del self.fails[k]
            mine = self.fails.get(client) or deque()
            if len(mine) >= FAILS_PER_CLIENT:
                return int(mine[0] + FAIL_WINDOW - now) + 1
            if len(self.all_fails) >= FAILS_PER_INSTANCE:
                return int(self.all_fails[0] + FAIL_WINDOW - now) + 1
            return 0

    def failed(self, client: str):
        now = time.time()
        with self.lock:
            self.fails.setdefault(client, deque()).append(now)
            self.all_fails.append(now)

    def succeeded(self, client: str):
        with self.lock:
            self.fails.pop(client, None)


def _run_key(run: dict) -> str | None:
    """The site's key of the film or experiment a Cloud Run execution saves to (its inputs' target)."""
    area, _, film = (run.get("target") or "").partition("/")
    return key_of(area, film) if film else None


class HostedApp:
    def __init__(self, settings: Settings | None = None, store: S.Store | None = None, cloud=None):
        self.s = settings or Settings()
        self.auth = Auth(self.s)
        self._store = store
        self._guarded: S.Store | None = None
        self._takes: T.Takes | None = None
        self._store_lock = threading.Lock()
        self._cloud = cloud
        self._cloud_runs: tuple[float, list] | None = None
        self._cloud_lock = threading.Lock()

    @property
    def st(self) -> S.Store:
        """The bucket's film store, opened on first use. Every version the site saves through it first asks the
        Golden Master lock (cloud_library.lock_guard): a locked film, or one whose lock cannot be read, refuses the
        save whichever screen or API call made it."""
        with self._store_lock:
            if self._store is None:
                self._store = S.open_store(log=lambda *a: None)
            if self._guarded is None:
                self._guarded = S.guarded(self._store, lock_guard(self._store))
            return self._guarded

    @property
    def takes(self) -> T.Takes:
        """The bucket's takes index (takes.Takes), made on first use."""
        st = self.st
        with self._store_lock:
            if self._takes is None:
                self._takes = T.Takes(st)
            return self._takes

    def pilot_url(self, name: str) -> str:
        return f"{RAW}/{self.s.repo}/{self.s.code_ref}/paperwing/pilot_assets/{quote_path(name)}"

    # ------------------------------------------------------------------ access
    def can_read(self, role: str | None) -> bool:
        """As middleware.ts lets pages through: open only when no password is set (local use); otherwise a sign-in
        with either password (or, for GETs, the read token, which _get turns into "view")."""
        if not (self.auth.view or self.s.edit_password):
            return True
        return role in ("view", "edit")

    def can_edit(self, role: str | None) -> bool:
        return role == "edit" and bool(self.s.edit_password)

    def read_only_reason(self, role: str | None) -> str | None:
        if not self.s.edit_password:
            return "STUDIO_PASSWORD is not set, so the site is read-only."
        return None if role == "edit" else "Sign in with the studio password to edit."

    def auth_info(self, role: str | None) -> dict:
        return {"role": role or "none", "editConfigured": bool(self.s.edit_password),
                "viewRequired": bool(self.auth.view), "canEdit": self.can_edit(role),
                "reason": self.read_only_reason(role)}

    # ------------------------------------------------------------------ films
    def _matches(self, name: str) -> bool:
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.s.folders)

    def _listed(self, key: str) -> bool:
        """Whether STUDIO_FOLDERS lets the site list this film. The patterns name films by id in either area (an
        experiment's key exp~<id> is matched by its <id>); an experiment whose id matches no pattern can still be
        listed through the film it was made from, which _experiment_listed checks once its record is read."""
        if not self.s.folders:
            return True
        return self._matches(key[len(EXP):] if key.startswith(EXP) else key)

    def _experiment_listed(self, rec: dict) -> bool:
        """An experiment the patterns do not name is listed when the film it was made from is (following experiments
        made from experiments back to their film)."""
        seen = set()
        while rec and len(seen) < 20:
            p = rec.get("parent")
            if not p or (p.get("area"), p.get("film")) in seen:
                return False
            if self._matches(p["film"]):
                return True
            if p.get("area") != "experiments":
                return False
            seen.add((p["area"], p["film"]))
            rec = self.st.record("experiments", p["film"])
        return False

    def bucket_keys(self, areas=S.AREAS) -> list[str]:
        """Keys to read: the listed films, and every experiment (folder() drops one the site does not list)."""
        out = []
        for area in areas:
            out += [key_of(area, f) for f in self.st.films(area)]
        return [k for k in out if k.startswith(EXP) or self._listed(k)]

    def folder(self, key: str, fresh: bool = False) -> BucketFolder | None:
        """A film's or experiment's latest version, or None if there is none the site lists. (Records are read fresh
        every time; `fresh` is kept for the callers that say they need it.)"""
        ref = parse_key(key)
        if not ref or (ref[0] == "films" and not self._listed(key)):
            return None
        rec = self.st.record(*ref)
        if not rec or not (self._listed(key) or self._experiment_listed(rec)):
            return None
        return BucketFolder(self.st, ref[0], ref[1], rec, self.pilot_url)

    def all_folders(self, areas=S.AREAS) -> tuple[list[BucketFolder], None]:
        """Every listed film (and experiment) in these areas. The second value is kept for the callers' shape."""
        with ThreadPoolExecutor(max_workers=8) as ex:
            got = list(ex.map(self.folder, self.bucket_keys(areas)))
        return [f for f in got if f], None

    def storage_info(self, f: BucketFolder, p: dict) -> dict:
        """Where a film is kept and its current version, for the Google Cloud panel of Paperwing's screens. `films`
        are the rendered films, the story's own first, MP4 before WebM."""
        rec = f.rec
        films = []
        for x in f.films(p):
            e = {"name": x["file"], "url": f.download_url(x["file"]), "bytes": x["bytes"]}
            pv = self.preview_of(f, x["file"])
            if pv:
                e["preview"] = pv
            films.append(e)
        return {"where": "bucket", "area": f.area, "film": f.film, "version": f.version, "saved": rec.get("saved"),
                "by": rec.get("by"), "what": rec.get("what"), "verdict": rec.get("verdict"),
                "verdictBy": rec.get("verdictBy"),
                "historyUrl": f"/paperwing/#versions={urllib.parse.quote(f.key)}",
                "console": console_url(getattr(f.st.b, "name", None), f"{f.area}/{f.film}"), "films": films}

    def preview_of(self, f: BucketFolder, name: str) -> dict | None:
        """The Library card's small copy of a rendered MP4 and its storyboard (paperwing/previews.py), if made."""
        if not name.lower().endswith(".mp4"):
            return None
        try:
            return previews.for_entry(f.st.b, f._entry(name), previews.cached_index(f.st.b))
        except (OSError, G.StoreError, ValueError, KeyError):
            return None  # the card plays the film itself

    # ------------------------------------------------------------------ runs (Cloud Run)
    @property
    def cloud(self):
        """The Cloud Run job's executions, through the site's own credentials (the storage account)."""
        with self._cloud_lock:
            if self._cloud is None:
                cfg = getattr(self.st.b.creds, "cfg", None) or {}
                self._cloud = CR.CloudRun(cfg, creds=self.st.b.creds,
                                          timeout=G.VERCEL_TIMEOUT if os.environ.get("VERCEL") else 20.0)
            return self._cloud

    def cloud_runs(self, max_age: float = 8.0) -> list[dict]:
        """The job's newest executions (cached for max_age seconds), as CloudRun.view gives them."""
        with self._cloud_lock:
            if self._cloud_runs and time.time() - self._cloud_runs[0] < max_age:
                return self._cloud_runs[1]
        runs = self.cloud.executions(50)
        with self._cloud_lock:
            self._cloud_runs = (time.time(), runs)
        return runs

    def run_before_save(self, key: str) -> dict | None:
        """The run of this film that is going, asked before the site saves a version of it (the run's own save would
        go on top): a Cloud Run execution (not a dry run) that saves to it, else an open checkpoint on the film's
        latest version written within the job's time limit (a run started some other way; a run that has not saved
        any progress yet is not seen that way; nor is one whose execution has ended, e.g. stopped from the studio:
        its checkpoint stays open for the next run to carry on from). Raises StoreError if Cloud Run or the bucket did
        not answer."""
        try:
            runs = self.cloud_runs(0.0)
        except G.StoreError as e:
            if e.status not in (403, 404):
                raise
            runs = []  # Cloud Run is not set up (yet), so no run of the job is going
        active = next((r for r in runs if r["status"] != "completed" and not r["dryRun"] and _run_key(r) == key), None)
        if active:
            return active
        ref = parse_key(key)
        if not ref:
            return None
        area, film = ref
        cp, _ = self.st.working(self.st.checkpoint_object(area, film))
        if not cp or cp.get("state") != "open" or cp.get("base") != self.st.latest_number(area, film):
            return None
        saved = G._epoch(cp.get("saved"))
        if not saved or time.time() - saved > RUN_LIMIT_S:
            return None
        by = str(cp.get("by") or "")
        if by.startswith("Cloud Run execution ") and any(
                r["execution"] == by.rsplit(" ", 1)[-1] and r["status"] == "completed" for r in runs):
            return None
        return {"id": "checkpoint", "status": "in_progress", "conclusion": None, "url": cp.get("link"),
                "title": f"a run of {key} (its progress was saved {cp.get('saved')}: {cp.get('what') or ''})"}

    def run_view(self, run: dict, key: str | None = None) -> dict:
        """A run, as a refusal's `job` carries it: what it is and where to follow it."""
        st, concl = run["status"], run.get("conclusion")
        status = "running" if st != "completed" else (
            "done" if concl == "success" else "stopped" if concl == "cancelled" else "error")
        return {"id": run["id"], "key": key or _run_key(run), "label": run.get("title"), "status": status,
                "queued": st == "queued", "url": run.get("url")}

    # ------------------------------------------------------------------ versions (python -m paperwing.store --studio)
    def film_ids(self, area: str) -> list[str]:
        if area not in S.AREAS:
            raise BadRequest(f"area is one of {', '.join(S.AREAS)}")
        got, _ = self.all_folders((area,))
        return sorted(f.film for f in got)

    def history(self, f: BucketFolder) -> dict:
        out = {"key": f.key, "area": f.area, "film": f.film, "current": f.version,
               "versions": list(reversed(self.st.history(f.area, f.film)))}
        d = self.st.drafts(f.area).get(f.film) if f.area == "films" else None
        if d and d.get("state") == "open":  # the site's unsaved changes (paperwing_ui.py)
            out["draft"] = {k: d.get(k) for k in ("state", "base", "saved", "what", "by")}
        return out

    def record_links(self, f: BucketFolder, version: int | None = None) -> dict:
        """A version record with a signed link (`url`) on every file and render."""
        rec = f.rec if version in (None, f.version) else self.st.record(f.area, f.film, version)
        if rec is None:
            raise G.NotFound(f"{f.key} has no version {version}")
        rec = json.loads(json.dumps(rec))
        entries = [e for m in ("files", "renders") for e in (rec.get(m) or {}).values()]
        with ThreadPoolExecutor(max_workers=16) as ex:
            for e, url in zip(entries, ex.map(lambda e: self.st.b.signed_url(e["object"]), entries)):
                e["url"] = url
        return rec

    def origin_film(self, f: BucketFolder) -> str | None:
        """The film an experiment started from (its first version's parent), if any."""
        first = self.st.record(f.area, f.film, 1)
        par = (first or {}).get("parent") or {}
        return par.get("film") if par.get("area") == "films" else None

    def promote(self, f: BucketFolder, body: dict) -> dict:
        """The experiment becomes the next version of its film (or of body["film"])."""
        if f.area != "experiments":
            raise BadSave(400, "only an experiment can be promoted")
        target = body.get("film") or self.origin_film(f)
        if not isinstance(target, str) or not target:
            raise BadSave(400, "say which film this experiment becomes the next version of")
        S.check_id("films", target)
        refuse_if_locked(self.st, "films", target)
        active = self.run_before_save(key_of("films", target))
        if active:
            raise BadSave(409, f"A run of {target} is going; promote after it finishes.",
                          job=self.run_view(active, target))
        try:
            n = self.st.promote(f.film, target, by="studio", version=f.version)
        except S.Conflict as e:  # the film already is what the experiment holds
            raise BadSave(409, e.message)
        return {"key": key_of("films", target), "version": n, "promoted": f.key}


_PREVIEW: list | None = None


def PREVIEW_HEADERS() -> list[tuple[str, str]]:
    """The headers vercel.json gives every path (read once), for the local server."""
    global _PREVIEW
    if _PREVIEW is None:
        out = []
        try:
            with open(os.path.join(REPO, "vercel.json"), encoding="utf-8") as fh:
                for rule in json.load(fh).get("headers") or []:
                    if rule.get("source") == "/(.*)":
                        out += [(h["key"], h["value"]) for h in rule.get("headers") or []]
        except (OSError, ValueError, KeyError):
            out = [("X-Content-Type-Options", "nosniff")]
        _PREVIEW = out
    return _PREVIEW


_APP: HostedApp | None = None
_APP_LOCK = threading.Lock()


def get_app() -> HostedApp:
    global _APP
    with _APP_LOCK:
        if _APP is None:
            _APP = HostedApp()
        return _APP


def _loopback(host: str) -> bool:
    name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
    return name in ("127.0.0.1", "localhost", "[::1]")


class HostedHandler(BaseHTTPRequestHandler):
    server_version = "PaperwingStudio/1"
    protocol_version = "HTTP/1.1"
    app: HostedApp | None = None   # set on a subclass by make_handler; else the process-wide app
    serve_pages = False            # the local server serves the pages too; on Vercel the CDN does

    def log_message(self, fmt, *args):
        if os.environ.get("PAPERWING_STUDIO_VERBOSE"):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    @property
    def A(self) -> HostedApp:
        return self.app or get_app()

    # ------------------------------------------------------------------ helpers
    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in {**self._site_headers(), **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _site_headers(self) -> dict:
        """On Vercel, vercel.json adds the site's headers to every response; the local server adds the same ones."""
        return dict(PREVIEW_HEADERS()) if self.serve_pages else {"X-Content-Type-Options": "nosniff"}

    def _json(self, code: int, obj, extra: dict | None = None):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"], extra)

    def _error(self, code: int, msg: str, **more):
        self._json(code, {"error": msg, **{k: v for k, v in more.items() if v is not None}})

    def _route(self):
        G.VERCEL_TOKEN.offer(self.headers.get("x-vercel-oidc-token"))  # the function's identity for the bucket
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        path = u.path
        if "__p" in q and path.rstrip("/") in ("/api/studio", "/api/studio.py"):
            path = "/api/" + q.pop("__p")[0]  # vercel.json rewrites /api/<path> to the function with ?__p=<path>
        parts = [urllib.parse.unquote(p) for p in path.split("/") if p]
        return parts, q

    def _host(self) -> str:
        return (self.headers.get("Host") or "").strip().lower()

    def _client(self) -> str:
        xff = self.headers.get("X-Forwarded-For")
        return (xff.split(",")[0].strip() if xff else self.headers.get("X-Real-IP")) or self.client_address[0]

    def _role(self) -> str | None:
        return self.A.auth.role(self.headers.get("Cookie"))

    def _write_refusal(self) -> str | None:
        """Writes and sign-ins come only from this site's own pages: JSON (so another site needs a CORS preflight,
        which is never granted) and an Origin naming this host (browsers send Origin on every POST)."""
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return "send JSON (Content-Type: application/json)"
        origin = (self.headers.get("Origin") or "").strip().lower()
        hosts = {h for h in (self._host(), (self.headers.get("X-Forwarded-Host") or "").strip().lower()) if h}
        if not origin:
            return "missing Origin header"
        o = urllib.parse.urlsplit(origin)
        if o.netloc not in hosts or o.scheme not in ("https", "http") or (
                o.scheme == "http" and not _loopback(o.netloc)):
            return "cross-origin request refused"
        site = self.headers.get("Sec-Fetch-Site")
        if site and site not in ("same-origin", "none"):
            return "cross-site request refused"
        return None

    def _drain(self):
        """Read and drop a body nothing read: a kept-alive connection parses the next request right after it, so an
        answer given before the body was read (a refusal, a 404) would otherwise break the request that follows."""
        if getattr(self, "_unread", False):
            self._unread = False
            n = int(self.headers.get("Content-Length") or 0)
            if 0 < n <= 2_000_000:
                self.rfile.read(n)
            elif n:
                self.close_connection = True

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        self._unread = False
        if n > 2_000_000:
            self.close_connection = True
            raise BadRequest("request too large")
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            raise BadRequest("body is not JSON")
        if not isinstance(data, dict):
            raise BadRequest("body must be a JSON object")
        return data

    def _cookie(self, value: str, max_age: int) -> str:
        secure = "" if _loopback(self._host()) else "; Secure"  # browsers keep Secure cookies only over https
        return f"{COOKIE}={value}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict{secure}"

    def _page(self, parts):
        """The local server's pages, laid out as on Vercel: paperwing/ui/dist (bash scripts/build_site.sh), with /
        opening /paperwing/."""
        if not parts:
            return self._send(302, b"", "text/plain", {"Location": "/paperwing/"})
        if not os.path.isfile(os.path.join(UI_DIST, "paperwing", "index.html")):
            return self._error(404, "the pages are not built: run bash scripts/build_site.sh")
        name = "/".join(parts)
        path = os.path.realpath(os.path.join(UI_DIST, name))
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", name) or not path.startswith(os.path.realpath(UI_DIST) + os.sep):
            return self._error(404, "not found")
        if os.path.isdir(path):
            if not urllib.parse.urlsplit(self.path).path.endswith("/"):
                return self._send(302, b"", "text/plain", {"Location": "/" + name + "/"})
            path = os.path.join(path, "index.html")
        if not os.path.isfile(path):
            return self._error(404, "not found")
        with open(path, "rb") as fh:
            body = fh.read()
        return self._send(200, body, TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))

    def _guard(self, fn, *args):
        try:
            return fn(*args)
        except BadSave as e:
            return self._error(e.status, e.message, **e.extra)
        except BadRequest as e:
            return self._error(400, str(e))
        except S.Locked as e:  # a Golden Master (409), or its lock could not be read (503)
            return self._error(e.status, e.message, locked=True if e.status == 409 else None)
        except G.StoreError as e:  # the bucket: Conflict 409, NotFound 404, a refusal 401/403, otherwise 502
            return self._error(e.status if e.status in (400, 401, 403, 404, 409) else 502, e.message)
        except (BrokenPipeError, ConnectionResetError):
            return None

    # ------------------------------------------------------------------ GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parts, q = self._route()
        if self.serve_pages and parts[:1] != ["api"]:
            return self._page(parts)
        if not parts or parts[0] != "api":
            return self._error(404, "not found")
        return self._guard(self._get, parts[1:], q)

    def _get(self, parts, q):
        app, role = self.A, self._role()
        if not role:
            ok = app.auth.bearer(self.headers.get("Authorization"))
            if ok is not None:
                client = self._client()
                wait = app.auth.wait_for(client)
                if wait:
                    return self._json(429, {"error": f"Too many failed sign-ins; try again in {max(1, wait // 60)} min."},
                                      {"Retry-After": str(wait)})
                if not ok:
                    app.auth.failed(client)
                    time.sleep(FAIL_DELAY)
                    return self._error(401, "That token is not right.")
                role = "view"
        if not app.can_read(role):
            return self._json(401, {"error": "Sign in to open the studio.", "login": True, "auth": app.auth_info(role)})

        def arg(name):
            return (q.get(name) or [""])[0]
        if parts == ["ui", "projects"]:
            return self._json(200, PaperwingUI(app).stories(role))
        if parts == ["ui", "versions"]:
            return self._json(200, PaperwingUI(app).versions(arg("key")))
        if parts == ["ui", "project"]:
            v = arg("version")
            return self._json(200, PaperwingUI(app).project(arg("key"), int(v) if v.isdigit() else None, role))
        if parts == ["ui", "archives"]:
            return self._json(200, CloudLibrary(PaperwingUI(app)).archives(role, arg("story") or None))
        if parts == ["ui", "takes"]:
            return self._json(200, CloudLibrary(PaperwingUI(app)).takes(arg("key")))
        if parts == ["ui", "run"]:
            return self._json(200, Runs(PaperwingUI(app)).status(arg("key")))
        if parts == ["archive", "list"]:  # Paperwing's own Drive calls: no Drive or disk archives on this site
            return self._json(200, {"archives": []})
        if parts == ["archive", "cast-library"]:
            return self._json(200, {"entries": []})
        if parts == ["films"]:
            return self._json(200, {"films": app.film_ids(arg("area") or "films")})
        if len(parts) == 3 and parts[0] == "projects" and parts[2] in ("history", "record"):
            f = app.folder(parts[1])
            if not f:
                return self._error(404, "no such film")
            if parts[2] == "history":
                return self._json(200, app.history(f))
            v = arg("version")
            if v and not v.isdigit():
                return self._error(400, "version must be a number")
            return self._json(200, app.record_links(f, int(v) if v else None))
        return self._error(404, "not found")

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        self._unread = True
        try:
            return self._post()
        finally:
            self._drain()

    def _post(self):
        parts, _ = self._route()
        why = self._write_refusal()
        if why:
            return self._error(403, why)
        app, role = self.A, self._role()
        if parts == ["api", "login"]:
            return self._guard(self._login)
        if parts == ["api", "logout"]:
            return self._json(200, {"ok": True}, {"Set-Cookie": self._cookie("", 0)})
        if parts[:2] in (["api", "pipeline"], ["api", "archive"], ["api", "export"]):  # Paperwing's generate/export
            return self._error(403, UI_READ_ONLY)
        if parts[:1] != ["api"] or len(parts) < 3:
            return self._error(404, "not found")
        if not app.can_read(role):  # reads (load, plan) as much as writes
            return self._error(401, "Sign in to open the studio.", login=True)
        if parts[1] == "ui" and len(parts) == 3 and parts[2] in UI_WRITES:
            act = UI_WRITES[parts[2]]
            return self._guard(lambda: self._json(200, getattr(PaperwingUI(app), act)(self._body(), role)))
        if parts[1] == "ui" and len(parts) == 3 and parts[2] in LIBRARY_WRITES:
            act = LIBRARY_WRITES[parts[2]]
            return self._guard(lambda: self._json(
                200, getattr(CloudLibrary(PaperwingUI(app)), act)(self._body(), role)))
        if parts[1:3] == ["ui", "run"] and len(parts) == 4 and parts[3] in RUN_WRITES:
            act = RUN_WRITES[parts[3]]
            return self._guard(lambda: self._json(200, getattr(Runs(PaperwingUI(app)), act)(self._body(), role)))
        if parts[1] == "ui" and len(parts) == 3 and parts[2] in FIX_WRITES:
            act = FIX_WRITES[parts[2]]
            return self._guard(lambda: self._json(200, getattr(Runs(PaperwingUI(app)), act)(self._body(), role)))
        if parts[1] == "projects" and len(parts) == 4 and parts[3] == "promote":
            return self._guard(self._promote, parts[2])
        return self._error(404, "not found")

    def _login(self):
        app, client = self.A, self._client()
        wait = app.auth.wait_for(client)
        if wait:
            return self._json(429, {"error": f"Too many failed sign-ins; try again in {max(1, wait // 60)} min."},
                              {"Retry-After": str(wait)})
        body = self._body()
        password = body.get("password")
        role = app.auth.check(password) if isinstance(password, str) and 0 < len(password) <= 1000 else None
        if not role:
            app.auth.failed(client)
            time.sleep(FAIL_DELAY)
            return self._error(401, "That password is not right.")
        app.auth.succeeded(client)
        return self._json(200, {"ok": True, "auth": app.auth_info(role)},
                          {"Set-Cookie": self._cookie(app.auth.token(role), SESSION_SECONDS)})

    def _promote(self, key):
        app, role = self.A, self._role()
        if not app.can_edit(role):
            return self._error(403 if role or not app.auth.view else 401, app.read_only_reason(role) or "not allowed")
        f = app.folder(key)
        if not f:
            return self._error(404, "no such film")
        return self._json(200, app.promote(f, self._body()))


def make_handler(app: HostedApp | None = None, serve_pages: bool = False):
    return type("BoundHostedHandler", (HostedHandler,), {"app": app, "serve_pages": serve_pages})


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def make_server(app: HostedApp | None = None, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    app = app or HostedApp()
    srv = _Server((host, port), make_handler(app, serve_pages=True))
    srv.app = app  # type: ignore[attr-defined]
    return srv


def serve(host: str = "127.0.0.1", port: int = 8765):
    srv = make_server(None, host, port)
    app = srv.app  # type: ignore[attr-defined]
    print(f"Paperwing Studio over gs://{app.st.b.name}", flush=True)
    print(f"  http://{host if host not in ('0.0.0.0', '') else '127.0.0.1'}:{srv.server_address[1]}/", flush=True)
    print("  " + (app.read_only_reason("edit") or "edits: sign in with STUDIO_PASSWORD"), flush=True)
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


__all__ = ["Auth", "HostedApp", "HostedHandler", "Settings", "get_app", "make_handler", "make_server", "serve"]
