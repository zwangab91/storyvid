"""Paperwing Studio, hosted: the same page and payloads over the project folders on the generated-assets branch, or
(STUDIO_STORE=gcs) over the films in the Google Cloud Storage bucket (docs/STORAGE.md).

    api/studio.py                                    the Vercel function (its `handler` subclasses HostedHandler)
    python -m paperwing studio --github [--port N]   the same app served locally with the page, for trying it out
                                                     (also: python -m paperwing.webapp.hosted [--port N])

Vercel serves the pages itself (vercel.json, scripts/build_site.sh), behind the sign-in (middleware.ts): Paperwing
Studio's own screens, built from paperwing/ui, at /paperwing/, which the site root opens. This repo's earlier page
(static/, the local web app's) is no longer on the site; /classic opens /paperwing/. This module is only the JSON API
(the local preview serves the pages the same way). For the earlier page's payloads (/api/state, /api/projects/*,
still read by python -m paperwing.store --studio) it uses the same model.py code as the local server, over
`github.GitHubFolder` instead of a directory; for Paperwing's screens (paperwing_ui.py) it serves the stories, each
film's versions and any one version, keeps every change in the film's working draft (POST /api/ui/save) and makes
a version on Save Version (POST /api/ui/commit; also /api/ui/discard and /api/ui/continue), and answers Paperwing's
Drive panel and Library over the bucket (cloud_library.py: /api/ui/archives, takes, plan, sync, restore, lock,
load); their generate and export calls are refused for now. What differs:

  frames   no ffmpeg: the page shows the clip itself at 0/35/65/97 % (<video> elements seeked in the browser).
  edits    a PATCH or clear is one commit to generated-assets/<folder>/ (project.json, project.json.bak, studio.json).
           If the branch moved meanwhile, the edit is read again, applied again and committed once more, else 409.
           Edits wait while a "Generate assets" run of that folder is queued or running: its save replaces the folder.
  runs     "Run" and "Export" dispatch the folder's manifest in GitHub Actions (assets.yml, max_images=12) after the
           page shows the estimate and the manifest's budget; "Dry run" dispatches it with dry_run=true. A job is an
           Actions run, polled through the runs API and linked.

Access (environment variables):
  STUDIO_PASSWORD       signs in for edits and runs. Unset: the app is read-only.
  STUDIO_VIEW_PASSWORD  optional; a sign-in that views only. Once either password is set, every read needs a sign-in
                        too (as middleware.ts asks for every page); with neither set everything is open.
  GITHUB_TOKEN          fine-grained token, this repository only: Contents and Actions read/write. Without it the app
                        still reads (GitHub's unauthenticated limit, 60 API calls an hour) but cannot edit or run.
  STUDIO_SESSION_SECRET optional extra key for the session cookie (the cookie is also keyed on the passwords, so
                        changing a password signs everyone out).
  STUDIO_REPO           owner/name (default: the Vercel project's repository, else zwangab91/storyvid)
  STUDIO_ASSETS_BRANCH  the branch of outputs (generated-assets)
  STUDIO_WORKFLOW_REF   the branch runs are dispatched on (default: the deployed branch, else main)
  STUDIO_FOLDERS        comma-separated fnmatch patterns of folders to list (default: every folder with project.json);
                        an experiment is listed when its id (without exp~) or the film it was made from matches
  STUDIO_STORE          "gcs": read and save films in the bucket named by paperwing/store.json instead of the branch.
                        The function signs in to Google Cloud with its Vercel OIDC token (no key); locally,
                        PAPERWING_GCS_TOKEN. Folders are the official films (key = film id) and the experiments
                        (key = exp~<id>); an edit is a new version of the film (store.save, refused if someone saved
                        first); GET /api/projects/<key>/history lists versions; POST .../restore, .../promote and
                        .../mark restore one, make an experiment the film's next version, and record a verdict.
                        Media are signed links into the private bucket (each works 6 to 12 hours). Runs dispatch in Actions
                        (GITHUB_TOKEN), and the workflow saves to the bucket. GET /api/projects/<key>/record[?version=N]
                        answers a version record with a signed link per file (python -m paperwing.store --studio).
  The studio at /studio/ adds (webapp/review.py, bucket only): GET /api/library; GET /api/projects/<key>/takes and
                        .../masters; POST .../review (a verdict on one take), .../take (put an earlier take back),
                        .../publish (make a version the Golden Master); and run kinds (POST .../plan|run {"kind":
                        "pictures"|"clips"|"all", "studio": true}: marked retakes are cleared first).
  STUDIO_READ_TOKEN     optional; a token for machines (a Claude Code session) that read without signing in: sent as
                        "Authorization: Bearer <token>" on a GET, it gives the view role. Never edits or runs.

A session is an HMAC-signed HttpOnly, Secure, SameSite=Strict cookie. Passwords are compared in constant time and
failed sign-ins are rate limited per client and per instance. Writes keep the local server's checks: JSON only, and
the Origin must be this host.
"""
from __future__ import annotations

import fnmatch
import hashlib
import hmac
import json
import os
import posixpath
import re
import sys
import threading
import time
import urllib.parse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import jobs as J
from .. import cloudrun as CR
from .. import gcs as G
from .. import previews
from .. import store as S
from . import review as R
from .bucket import EXP, BucketFolder, console_url, key_of, parse_key
from .cloud_library import CloudLibrary, lock_guard, refuse_if_locked
from .paperwing_ui import BadSave, PaperwingUI
from .github import (
    RAW,
    SHA,
    VIDEO_EXT,
    WORKFLOW,
    Conflict,
    GitHub,
    GitHubError,
    GitHubFolder,
    iso_epoch,
    quote_path,
)
from .model import (
    CHARACTER_KNOBS,
    CUE_KNOBS,
    MOODS,
    PROJECT_KNOBS,
    SCENE_KNOBS,
    KnobError,
    apply_changes,
    clear_asset,
    derive,
    media_refs,
    newest_runs,
    summary,
    with_media_urls,
)
from .server import REPO, STATIC, TYPES, _stages_mode, manifests_for

COOKIE = "pw_studio"
SESSION_SECONDS = 14 * 24 * 3600
FAIL_WINDOW = 15 * 60
FAILS_PER_CLIENT = 5
FAILS_PER_INSTANCE = 30
FAIL_DELAY = 0.75  # seconds added to every failed sign-in
MEDIA_CHUNK = 4_000_000  # bytes per proxied range (Vercel caps a function's response at 4.5 MB)
JOB_POLL_MS = 10_000
RUN_LIMIT_S = 180 * 60  # assets.yml's timeout-minutes: no run goes on longer (run_before_save)
LOG_KEEP = re.compile(r"\[(paperwing|studio|stopped|error)\]|::(error|warning)::|estimated|spent|budget|Traceback",
                      re.IGNORECASE)
LOG_STAMP = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ")


UI_DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "dist")
# The studio's runs (/studio/ Run): Make pictures is Paperwing's stages 01-03 plus the music, so the review before
# the clips has it; Make clips is stage 04; All the way is Auto Produce as it is. Sent as the workflow's `stages`
# input (manifest.stages_from_env); "all" sends nothing, so the run is exactly Paperwing's.
RUN_KINDS = {"pictures": ("storyboard", "voices", "sheets", "keyframes", "music"), "clips": ("videos",), "all": None}
UI_WRITES = {"save": "save", "commit": "commit", "discard": "discard", "continue": "continue_from"}
# Paperwing's Drive panel and Drive Library over the bucket (cloud_library.py)
LIBRARY_WRITES = {"restore": "restore", "lock": "lock", "plan": "plan", "sync": "sync", "load": "load"}
UI_READ_ONLY = ("Generating and exporting from these screens come in a later update. Until then pictures, clips and "
                "films are made by a run of the film's manifest in GitHub Actions (the Generate assets workflow), "
                "which a Claude Code session starts.")


def _absolute(url: str | None) -> str | None:
    """media_url gives the media proxy as a relative path (api/media/...); Paperwing's screens need it from the root."""
    return "/" + url if url and url.startswith("api/") else url


class Settings:
    def __init__(self, env=None):
        env = os.environ if env is None else env

        def get(name, default=""):
            return (env.get(name) or default).strip()
        owner, slug = get("VERCEL_GIT_REPO_OWNER"), get("VERCEL_GIT_REPO_SLUG")
        self.repo = get("STUDIO_REPO") or (f"{owner}/{slug}" if owner and slug else "zwangab91/storyvid")
        self.branch = get("STUDIO_ASSETS_BRANCH", "generated-assets")
        self.token = get("GITHUB_TOKEN") or None
        self.workflow_ref = get("STUDIO_WORKFLOW_REF") or get("VERCEL_GIT_COMMIT_REF") or "main"
        self.code_ref = get("VERCEL_GIT_COMMIT_SHA") or self.workflow_ref  # where the pilot art is read from
        self.edit_password = env.get("STUDIO_PASSWORD") or ""
        self.view_password = env.get("STUDIO_VIEW_PASSWORD") or ""
        self.session_secret = env.get("STUDIO_SESSION_SECRET") or ""
        self.read_token = env.get("STUDIO_READ_TOKEN") or ""
        self.folders = [p.strip() for p in get("STUDIO_FOLDERS").split(",") if p.strip()]
        self.store = get("STUDIO_STORE", "github").lower()  # "gcs": the films live in the bucket
        # where runs go: "cloud-run" (the Cloud Run job, docs/CLOUD_RUN.md) or "github" (the Generate assets
        # workflow); unset: Cloud Run once the films are in the bucket and paperwing/store.json has its settings
        self.runner = get("STUDIO_RUNNER").lower()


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


def log_excerpt(text: str, limit: int = 60) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = LOG_STAMP.sub("", raw).rstrip()
        if LOG_KEEP.search(line):
            out.append(line[:300])
    return out[-limit:]


def _run_key(run: dict) -> str | None:
    """The studio key of the film or experiment a Cloud Run execution saves to (its inputs' target)."""
    t = run.get("target")
    if not t:
        return _stem(run.get("manifest"))
    area, _, film = t.partition("/")
    return key_of(area, film)


def _stem(manifest_path: str | None) -> str | None:
    if not manifest_path:
        return None
    return os.path.basename(manifest_path)[:-5] if manifest_path.endswith(".json") else None


class Busy(Exception):
    def __init__(self, run: dict, message: str):
        super().__init__(message)
        self.run = run


class HostedApp:
    def __init__(self, settings: Settings | None = None, gh: GitHub | None = None, store: S.Store | None = None,
                 cloud=None):
        self.s = settings or Settings()
        self.gh = gh or GitHub(self.s.repo, self.s.branch, self.s.token)
        self._cloud = cloud
        self._cloud_runs: tuple[float, list] | None = None
        self._cloud_lock = threading.Lock()
        self.auth = Auth(self.s)
        self._store = store
        self._guarded: S.Store | None = None
        self._store_lock = threading.Lock()
        self._takes: R.Takes | None = None

    @property
    def uses_bucket(self) -> bool:
        return self.s.store == "gcs" or self._store is not None

    @property
    def st(self) -> S.Store:
        """The bucket's film store (STUDIO_STORE=gcs), opened on first use. Every version the studio saves through it
        first asks the Golden Master lock (cloud_library.lock_guard): a locked film, or one whose lock cannot be read,
        refuses the save whichever page or API call made it."""
        with self._store_lock:
            if self._store is None:
                self._store = S.open_store(log=lambda *a: None)
            if self._guarded is None:
                self._guarded = S.guarded(self._store, lock_guard(self._store))
            return self._guarded

    @property
    def takes(self) -> R.Takes:
        """The bucket's takes index (review.Takes), made on first use."""
        st = self.st
        with self._store_lock:
            if self._takes is None:
                self._takes = R.Takes(st)
            return self._takes

    def pilot_url(self, name: str) -> str:
        return f"{RAW}/{self.s.repo}/{self.s.code_ref}/paperwing/pilot_assets/{quote_path(name)}"

    # ------------------------------------------------------------------ access
    def can_read(self, role: str | None) -> bool:
        """As middleware.ts lets pages through: open only when no password is set (a local preview); otherwise a
        sign-in with either password (or, for GETs, the read token, which do_GET turns into "view")."""
        if not (self.auth.view or self.s.edit_password):
            return True
        return role in ("view", "edit")

    def can_edit(self, role: str | None) -> bool:
        if self.uses_bucket:  # edits are saved to the bucket; GITHUB_TOKEN is needed for runs only
            return role == "edit" and bool(self.s.edit_password)
        return role == "edit" and bool(self.s.edit_password) and bool(self.s.token) and not self.gh.token_refused

    def can_run(self, role: str | None) -> bool:
        if self.runner == "cloud-run":  # the studio's own Google identity starts the job; no GitHub token needed
            return role == "edit" and bool(self.s.edit_password)
        return role == "edit" and bool(self.s.edit_password) and bool(self.s.token) and not self.gh.token_refused

    # ------------------------------------------------------------------ where runs go
    @property
    def runner(self) -> str:
        """"cloud-run" (paperwing/cloudrun.py) or "github" (the Generate assets workflow): STUDIO_RUNNER, else Cloud
        Run when the films are in the bucket and the bucket's settings name the job."""
        if self.s.runner in ("cloud-run", "github"):
            return self.s.runner
        if self.uses_bucket and CR.settings(self._cloud_cfg())["configured"]:
            return "cloud-run"
        return "github"

    def _cloud_cfg(self) -> dict:
        try:
            return getattr(self.st.b.creds, "cfg", None) or {}
        except G.StoreError:
            return {}

    @property
    def cloud(self):
        """The Cloud Run job's executions, through the studio's own credentials (the storage account)."""
        with self._cloud_lock:
            if self._cloud is None:
                self._cloud = CR.CloudRun(self._cloud_cfg(), creds=self.st.b.creds,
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

    def runs_url(self) -> str:
        if self.runner == "cloud-run":
            cr = CR.settings(self._cloud_cfg())
            return f"{CR.CONSOLE}/run/jobs/details/{cr['region']}/{cr['job']}/executions?project={cr['project']}"
        return f"https://github.com/{self.s.repo}/actions/workflows/{WORKFLOW}"

    def read_only_reason(self, role: str | None) -> str | None:
        if not self.s.edit_password:
            return "STUDIO_PASSWORD is not set, so edits and runs are off."
        if self.uses_bucket and self.runner == "cloud-run":
            return None if role == "edit" else "Sign in with the studio password to edit and run."
        if self.uses_bucket and role == "edit" and not self.can_run(role):
            return None
        if not self.s.token:
            return "GITHUB_TOKEN is not set, so the app cannot commit edits or start runs."
        if self.gh.token_refused:
            return ("GitHub refused GITHUB_TOKEN (expired or revoked?), so edits and runs are off. Regenerate the token "
                    "on GitHub, replace GITHUB_TOKEN in Vercel and redeploy.")
        if role != "edit":
            return "Sign in with the studio password to edit and run."
        return None

    def auth_info(self, role: str | None) -> dict:
        return {"role": role or "none", "editConfigured": bool(self.s.edit_password),
                "viewRequired": bool(self.auth.view), "tokenConfigured": bool(self.s.token),
                "tokenRefused": bool(self.gh.token_refused),
                "tokenExpiresAt": int(self.gh.token_expires * 1000) if self.gh.token_expires else None,
                "canEdit": self.can_edit(role), "canRun": self.can_run(role), "reason": self.read_only_reason(role),
                "storage": "bucket" if self.uses_bucket else "branch", "runner": self.runner}

    # ------------------------------------------------------------------ folders
    def _matches(self, name: str) -> bool:
        return any(fnmatch.fnmatchcase(name, pat) for pat in self.s.folders)

    def _listed(self, key: str) -> bool:
        """Whether STUDIO_FOLDERS lets the site list this folder. The patterns name folders by id in either area (an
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

    def keys(self, snap) -> list[str]:
        return [k for k in snap.folders() if self._listed(k)]

    def bucket_keys(self, areas=S.AREAS) -> list[str]:
        """Folder keys to read: the listed films, and every experiment (folder() drops one the site does not list)."""
        out = []
        for area in areas:
            out += [key_of(area, f) for f in self.st.films(area)]
        return [k for k in out if k.startswith(EXP) or self._listed(k)]

    def folder(self, key: str, fresh: bool = False):
        if self.uses_bucket:
            ref = parse_key(key)
            if not ref or (ref[0] == "films" and not self._listed(key)):
                return None
            rec = self.st.record(*ref)
            if not rec or not (self._listed(key) or self._experiment_listed(rec)):
                return None
            return BucketFolder(self.st, ref[0], ref[1], rec, self.pilot_url)
        snap = self.gh.snapshot(fresh)
        if key not in self.keys(snap):
            return None
        return GitHubFolder(self.gh, snap, key, self.s.code_ref)

    def all_folders(self, areas=S.AREAS) -> tuple[list, str | None]:
        """Every listed folder, and the branch commit they were read at (None for the bucket)."""
        if self.uses_bucket:
            with ThreadPoolExecutor(max_workers=8) as ex:
                got = list(ex.map(lambda k: self.folder(k), self.bucket_keys(areas)))
            return [f for f in got if f], None
        snap = self.gh.snapshot()
        return [GitHubFolder(self.gh, snap, k, self.s.code_ref) for k in self.keys(snap)], snap.commit

    def manifests(self, key: str) -> list[dict]:
        return manifests_for(key, ref=self.s.workflow_ref)

    def state(self, role: str | None) -> dict:
        folders, commit = self.all_folders()

        def one(f):
            try:
                it = summary(f)
                if isinstance(f, BucketFolder):
                    it.update(area=f.area, film=f.film, version=f.version, verdict=f.rec.get("verdict"),
                              note=f.rec.get("note"))
                return it
            except (OSError, ValueError, KeyError, GitHubError, G.StoreError) as e:
                return {"key": f.key, "title": f.key, "error": str(e)}
        with ThreadPoolExecutor(max_workers=8) as ex:
            items = list(ex.map(one, folders))
        for it in items:  # the list shows covers; in hosted mode a cover is a URL, not a folder reference
            f = next(x for x in folders if x.key == it["key"])
            it["coverUrl"] = f.media_url(it.get("cover")) if it.get("cover") else None
        can = self.can_edit(role)
        store = f"gs://{self.st.b.name}" if self.uses_bucket else self.s.branch
        return {"mode": "hosted", "readOnly": not can, "hasKey": False, "canRun": self.can_run(role),
                "projects": items, "moods": list(MOODS), "branch": self.s.workflow_ref, "repo": self.s.repo,
                "assetsBranch": store, "storage": "bucket" if self.uses_bucket else "branch", "commit": commit,
                "auth": self.auth_info(role)}

    def ui_projects(self) -> dict:
        """The projects Paperwing's own screens start from (paperwing/ui): the newest run of every story, whole, with
        media references turned into URLs the browser can load. Each carries its folder as storyvidFolder."""
        got, commit = self.all_folders(("films",))  # the gallery shows official films only
        folders = {f.key: f for f in got}

        def one(f):
            try:
                return summary(f)
            except (OSError, ValueError, KeyError, GitHubError, G.StoreError) as e:
                return {"key": f.key, "error": str(e)}
        with ThreadPoolExecutor(max_workers=8) as ex:
            items = list(ex.map(one, folders.values()))
        out, ids = [], set()
        for it in newest_runs(items):
            f = folders[it["key"]]
            p = f.load()
            if hasattr(f, "media_urls"):
                f.media_urls(media_refs(p))
            p = with_media_urls(p, lambda rel, f=f: _absolute(f.media_url(rel)))
            if not p.get("id") or p["id"] in ids:
                p["id"] = f"{p.get('id') or 'project'}-{f.key}"
            ids.add(p["id"])
            p["storyvidFolder"] = f.key
            p["storyvidStorage"] = self.storage_info(f, p, commit)  # the rail's Google Cloud panel and Screening Room
            # Paperwing names a pilot's Drive folder after the pilot (shanhaijing/jingwei), the same folder AI Studio
            # syncs to. Drive is off here, but if it is ever turned on these must not land on AI Studio's archives.
            p["archiveRef"] = {"series": "storyvid", "project": f.key, "autoSave": False}
            out.append(p)
        return {"projects": out, "commit": commit, "readOnly": True}

    def storage_info(self, f, p: dict, commit: str | None = None) -> dict:
        """Where a film is kept and its current version, for the Storage panel of Paperwing's screens. `films` are the
        rendered films, the story's own first (as on the classic page), MP4 before WebM."""
        if isinstance(f, BucketFolder):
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
                    "historyUrl": f"/paperwing/#versions={urllib.parse.quote(f.key)}",
                    "console": console_url(getattr(f.st.b, "name", None), f"{f.area}/{f.film}"),
                    "films": films}
        return {"where": "branch", "branch": self.s.branch, "folder": f.key, "commit": commit,
                "historyUrl": None, "films": []}

    def preview_of(self, f: BucketFolder, name: str) -> dict | None:
        """The Library card's small copy of a rendered MP4 and its storyboard (paperwing/previews.py), if made."""
        if not name.lower().endswith(".mp4"):
            return None
        try:
            return previews.for_entry(f.st.b, f._entry(name), previews.cached_index(f.st.b))
        except (OSError, G.StoreError, ValueError, KeyError):
            return None  # the card plays the film itself

    # ------------------------------------------------------------------ runs
    def runs_for(self, key: str, fresh: bool = False) -> list[dict]:
        """Runs whose manifest writes this folder (the workflow names the folder after the manifest), newest first."""
        if self.runner == "cloud-run":
            return [r for r in self.cloud_runs(0.0 if fresh else 8.0) if _run_key(r) == key]
        return [r for r in self.gh.runs(0.0 if fresh else 8.0)
                if _stem(r["manifest"]) == key and not r.get("experiment")]

    def active_run(self, key: str, fresh: bool = False) -> dict | None:
        """A queued or running (not dry) run whose manifest saves this folder, however many runs came after it."""
        if self.runner == "cloud-run":
            return next((r for r in self.cloud_runs(0.0 if fresh else 8.0)
                         if r["status"] != "completed" and not r["dryRun"] and _run_key(r) == key), None)
        return next((r for r in self.gh.active_runs(0.0 if fresh else 8.0)
                     if _stem(r["manifest"]) == key and not r.get("experiment") and not r["dryRun"]), None)

    def run_before_save(self, key: str) -> dict | None:
        """The run of this film that is queued or going, asked before the studio saves a version of it (the run's
        final save would go on top). GitHub's answer when the app can ask GitHub (a GITHUB_TOKEN it has not refused);
        without one (over the bucket, edits need only the studio password) the bucket's: an open checkpoint on the
        film's latest version, written within the workflow's time limit, is a run going. A run that has not saved
        any progress yet (its first minutes) is not seen that way. Raises GitHubError if GitHub was asked and did not
        answer, StoreError if the bucket did not."""
        if self.runner == "cloud-run":
            try:
                active = self.active_run(key, fresh=True)
            except G.StoreError as e:
                if e.status not in (403, 404):
                    raise
                active = None  # Cloud Run is not set up (yet), so no run of the job is going
            if active:
                return active  # else the bucket's answer below (a run started some other way)
        elif self.s.token and not self.gh.token_refused:
            return self.active_run(key, fresh=True)
        ref = parse_key(key) if self.uses_bucket else None
        if not ref:
            return None
        area, film = ref
        cp, _ = self.st.working(self.st.checkpoint_object(area, film))
        if not cp or cp.get("state") != "open" or cp.get("base") != self.st.latest_number(area, film):
            return None
        saved = iso_epoch(cp.get("saved"))
        if not saved or time.time() - saved > RUN_LIMIT_S:
            return None
        m = re.search(r"/actions/runs/(\d+)", cp.get("link") or "")
        return {"id": int(m.group(1)) if m else 0, "manifest": None, "dryRun": False, "experiment": None,
                "status": "in_progress", "conclusion": None, "created": saved, "updated": saved, "started": saved,
                "url": cp.get("link") or self.runs_url(),
                "title": f"a run of {key} (its progress was saved {cp.get('saved')}: {cp.get('what') or ''})",
                "branch": None, "path": ""}

    def run_view(self, run: dict, key: str | None = None, detail: bool = False) -> dict:
        if run.get("runner") == "cloud-run":
            return self.cloud_run_view(run, key, detail)
        st, concl = run["status"], run["conclusion"]
        status = "running" if st != "completed" else (
            "done" if concl == "success" else "stopped" if concl in ("cancelled", "skipped", "neutral") else "error")
        label = f"{'Dry run' if run['dryRun'] else 'Run'}: {run['manifest'] or run.get('title') or run['id']}"
        lines = [label, f"GitHub Actions run {run['id']}: {run['url']}",
                 f"Status: {st}" + (f" ({concl})" if concl else "")]
        if detail:
            try:
                jobs = self.gh.run_steps(run["id"])
            except GitHubError as e:
                jobs = []
                lines.append(f"(steps unavailable: {e.message})")
            for j in jobs:
                for step in j["steps"]:
                    mark = {"in_progress": "▶", "queued": "·", "pending": "·"}.get(step["status"]) or (
                        "✓" if step["conclusion"] == "success" else "✗" if step["conclusion"] == "failure" else "–")
                    took = ""
                    if step["started"] and step["completed"]:
                        took = f" ({int(step['completed'] - step['started'])} s)"
                    lines.append(f"{mark} {step['name']}{took}")
                if st == "completed":
                    log = self.gh.job_log(j["id"])
                    if log:
                        excerpt = log_excerpt(log)
                        if excerpt:
                            lines += ["", "Log (the run's own report):"] + excerpt
        return {"id": f"gh-{run['id']}", "key": key or _stem(run["manifest"]),
                "kind": "dry-run" if run["dryRun"] else "run",
                "label": label, "status": status, "started": run["started"] or time.time(),
                "finished": run["updated"] if st == "completed" else None, "result": {}, "total": len(lines),
                "since": 0, "lines": lines, "replace": True, "url": run["url"], "pollMs": JOB_POLL_MS,
                "manifest": run["manifest"], "dryRun": run["dryRun"], "queued": st in ("queued", "waiting", "pending",
                                                                                    "requested")}

    def cloud_run_view(self, run: dict, key: str | None = None, detail: bool = False) -> dict:
        """A Cloud Run execution as a job card: its status, and with detail the end of its log (Cloud Logging)."""
        st, concl = run["status"], run["conclusion"]
        status = "running" if st != "completed" else (
            "done" if concl == "success" else "stopped" if concl == "cancelled" else "error")
        label = f"{'Dry run' if run['dryRun'] else 'Run'}: {run['manifest'] or run['execution']}"
        lines = [label, f"Cloud Run execution {run['execution']}: {run['url']}",
                 f"Saves to {run['target']}" if run.get("target") else "",
                 f"Status: {st.replace('_', ' ')}" + (f" ({concl})" if concl else "")]
        if run.get("message"):
            lines.append(run["message"])
        if detail:
            try:
                log = self.cloud.logs(run["execution"], 300)
            except G.StoreError as e:
                log = None
                lines.append(f"(log unavailable: {e.message})")
            if log:
                lines += ["", "Log (the newest lines):"] + log[-120:]
        return {"id": run["id"], "key": key or _run_key(run), "kind": "dry-run" if run["dryRun"] else "run",
                "label": label, "status": status, "started": run["started"] or run["created"] or time.time(),
                "finished": run["updated"] if st == "completed" else None, "result": {},
                "total": len([x for x in lines if x is not None]), "since": 0, "lines": [x for x in lines if x],
                "replace": True, "url": run["url"], "pollMs": JOB_POLL_MS, "manifest": run["manifest"],
                "dryRun": run["dryRun"], "runner": "cloud-run", "execution": run["execution"],
                "queued": st == "queued"}

    def run_mode(self, manifest: dict, project: dict | None, stages=None) -> str:
        """The Auto Produce mode a run of these stages (None: all) of this manifest uses on this project: a copy of
        manifest.run_mode, which needs the pipeline's dependencies (a fresh rebuild happens once per folder; a fresh
        pass that left out the storyboard does not count for a run that includes it)."""
        mode = manifest.get("mode") or "smart-complete"
        done = (project or {}).get("autoProduce") or {}
        if mode == "fresh-rebuild" and done.get("mode") == "fresh-rebuild":
            if "storyboardAt" in done or "storyboard" not in (stages or J.STAGE_ORDER):
                return "smart-complete"
        return mode

    def _manifest(self, key: str, path: str | None) -> dict:
        ms = self.manifests(key)
        if not path:
            m = next((m for m in ms if m["continues"]), None)
            if not m:
                raise KnobError("no manifest in paperwing/runs/ writes this folder, so there is nothing to re-run")
            return m
        m = next((m for m in ms if m["path"] == path), None)
        if not m:
            raise KnobError(f"{path} is not a manifest for this story")
        return m

    @staticmethod
    def run_kind(kind) -> tuple[str, tuple | None]:
        kind = kind or "all"
        if kind not in RUN_KINDS:
            raise KnobError(f"kind is one of {', '.join(RUN_KINDS)}")
        return kind, RUN_KINDS[kind]

    def retakes_for(self, f) -> list[tuple[str, str]]:
        """The keyframes and clips marked for a retake (review.py), which a run clears first."""
        if not isinstance(f, BucketFolder):
            return []
        p = f.load()
        return R.pending_retakes(p, R.current_takes(f.rec, p), R.reviews(self.st, f.area, f.film))

    def plan(self, f: GitHubFolder, path: str | None, kind: str | None = None) -> dict:
        """What a run of a manifest would do, for the confirm dialog."""
        kind, stages = self.run_kind(kind)
        m = self._manifest(f.key, path)
        target = m["name"]
        tf = f if target == f.key else self.folder(target)
        project = tf.load() if tf else None
        full, exports = None, True
        try:  # the figure the workflow's dry run prints (manifest.run's own estimate)
            from .. import manifest as M
            mj = M.load(os.path.join(REPO, m["path"]))
            exports = mj.get("export", True) is not False
            est_project = project if project is not None else M.new_project(mj)
            mode = M.run_mode(mj, est_project, stages)
            full = M.estimate(est_project, mode, mj.get("_dub") or (), stages)
        except Exception:
            mode = self.run_mode(m, project, stages)
        est, spent, clips, retakes = None, 0.0, None, []
        if tf:
            d = derive(tf, project)
            spent = d["spend"]["total_usd"]
            if target == f.key:  # the marked retakes are cleared before the run: estimate on a copy without them
                retakes = self.retakes_for(tf)
                if retakes:
                    project = json.loads(json.dumps(project))
                    R.apply_retakes(project, retakes)
                    d = derive(tf, project)
            est = J.estimate_run(project, d, list(stages or J.STAGE_ORDER), mode)
            scenes = project.get("scenes") or []
            clips = [sum(1 for s in scenes if s.get("videoClipUrl")), len(scenes)]
            if exports and scenes and clips[0] == clips[1] and d["film"]["state"] != "fresh":
                # manifest.run renders the film whenever every scene has a clip: after a take is swapped or the words
                # change, a run with nothing to pay for still has this to do
                est = {**est, "items": [i for i in est["items"] if not i.startswith("nothing to make")]
                       + [("the film rendered from its clips (no paid calls)" if d["film"]["state"] == "missing"
                           else "the film rendered again from its clips (no paid calls)")]}
        budget = m.get("budget_usd")
        try:
            active = self.active_run(target, fresh=True)
        except G.StoreError:  # Cloud Run did not answer (or is not set up yet): the run itself checks again
            active = None
        return {"manifest": m, "target": target, "continues": target == f.key, "targetExists": tf is not None,
                "kind": kind, "stages": list(stages) if stages else None,
                "retakes": [{"scene": sid, "kind": k} for sid, k in retakes],
                "mode": mode, "estimate": est, "dryRunEstimate": full, "spent": round(spent, 2), "budget": budget,
                "budgetLeft": round(budget - spent, 2) if isinstance(budget, (int, float)) else None,
                "minutes": m.get("minutes"), "clips": clips, "ref": self.s.workflow_ref,
                "activeRun": self.run_view(active, target) if active else None, "runner": self.runner,
                "actionsUrl": self.runs_url()}

    def dispatch(self, f: GitHubFolder, path: str | None, dry_run: bool, kind: str | None = None,
                 retakes: bool = False, options: dict | None = None) -> dict:
        """Start a run of a manifest: on Cloud Run (the job, paperwing/cloudrun.py) or in GitHub Actions, as `runner`
        says. retakes: first clear what is marked for a retake (the studio's Run; the classic page's Run and Export
        leave the marks alone). options (Cloud Run): area, experiment, from, note, new, as the job's inputs."""
        kind, stages = self.run_kind(kind)
        m = self._manifest(f.key, path)
        if self.runner == "cloud-run":
            return self._start_cloud_run(f, m, dry_run, stages, retakes, options or {})
        target = m["name"]
        if not dry_run:
            active = self.active_run(target, fresh=True)
            if active:
                raise Busy(active, f"a run of {m['path']} is already {active['status'].replace('_', ' ')}; "
                                   "it saves to the same folder, so wait for it")
            if retakes and target == f.key:
                self.clear_retakes(f.key)
        t0 = time.time()
        inputs = {"manifest": m["path"], "max_images": "12", "dry_run": "true" if dry_run else "false"}
        if stages:
            inputs["stages"] = " ".join(stages)
        res = self.gh.dispatch(self.s.workflow_ref, inputs)
        run = None
        if res:
            try:
                run = self.gh.run(res["id"])
            except GitHubError:
                run = {"id": res["id"], "manifest": m["path"], "dryRun": dry_run, "status": "queued",
                       "conclusion": None, "url": res.get("url"), "started": t0, "updated": None,
                       "created": t0, "title": None, "branch": self.s.workflow_ref, "path": ""}
        else:  # GitHub did not name the run: find it among the newest runs of this manifest
            for _ in range(3):
                time.sleep(1.5)
                cand = [r for r in self.gh.runs(0.0) if r["manifest"] == m["path"] and r["dryRun"] == dry_run
                        and (r["created"] or 0) >= t0 - 30]
                if cand:
                    run = cand[0]
                    break
        if run is None:
            url = f"https://github.com/{self.s.repo}/actions/workflows/{WORKFLOW}"
            return {"id": None, "key": target, "kind": "run", "label": f"Dispatched {m['path']}", "status": "done",
                    "started": t0, "finished": t0, "result": {}, "total": 2, "since": 0, "replace": True, "url": url,
                    "lines": [f"Dispatched {m['path']} on {self.s.workflow_ref}.",
                              f"GitHub did not say which run it is; follow it at {url}"]}
        return self.run_view(run, target)

    def _start_cloud_run(self, f, m: dict, dry_run: bool, stages, retakes: bool, options: dict) -> dict:
        inputs = CR.check_inputs({
            "MANIFEST": m["path"], "MAX_IMAGES": "12", "DRY_RUN": dry_run, "PAPERWING_STAGES": " ".join(stages or ()),
            "AREA": str(options.get("area") or "films"), "EXPERIMENT": str(options.get("experiment") or ""),
            "FROM": str(options.get("from") or ""), "NOTE": str(options.get("note") or ""),
            "NEW": options.get("new") is True})
        target = key_of(*CR.target_of(inputs)) if inputs["AREA"] == "films" or inputs["EXPERIMENT"] else None
        if not dry_run and target:
            active = self.active_run(target, fresh=True)
            if active:
                raise Busy(active, f"a run of {m['path']} is already {active['status'].replace('_', ' ')}; "
                                   "it saves to the same film, so wait for it")
            if retakes and target == f.key:
                self.clear_retakes(f.key)
        run = self.cloud.start(inputs)
        with self._cloud_lock:
            self._cloud_runs = None
        return self.run_view(run, _run_key(run))

    def clear_retakes(self, key: str) -> int | None:
        """Before a run: clear the keyframes and clips marked for a retake, as a new version, so the pipeline makes
        them again. The takes stay in the film's earlier versions. -> the new version, or None if none was marked."""
        for _ in range(2):
            f = self.folder(key)
            marked = self.retakes_for(f)
            if not marked:
                return None
            p = f.load()
            recs = R.apply_retakes(p, marked)
            for r in recs:
                r["retake"] = True
            try:
                f.save(p, recs)
            except S.Conflict:
                continue
            return f.saved["version"] if f.saved else None
        raise S.Conflict("the film changed while its retakes were being cleared; try again")

    # ------------------------------------------------------------------ payload
    def payload(self, f, role: str | None) -> dict:
        p = f.load()
        d = derive(f, p)
        bucket = isinstance(f, BucketFolder)
        if bucket:
            media = f.media_urls(list(media_refs(p)) + [film["file"] for film in d["films"]])
        else:
            media = {}
            for rel in media_refs(p):
                u = f.media_url(rel)
                if u:
                    media[rel] = u
        downloads = {}
        for film in d["films"]:
            media[film["file"]] = f.media_url(film["file"])
            downloads[film["file"]] = f.download_url(film["file"]) if bucket else f.raw_url(f"{f.key}/{film['file']}")
        job, notes = None, []
        ms = self.manifests(f.key)
        cont = next((m for m in ms if m["continues"]), None)
        try:
            runs = self.runs_for(f.key)
            if runs:
                job = self.run_view(runs[0], f.key)
        except (GitHubError, G.StoreError) as e:  # GitHub, or Cloud Run (not set up yet, or not answering)
            notes.append(f"Run status unavailable: {e.message}")
        if f.history_error:
            notes.append("Out-of-date badges are limited: the folder's commit history could not be read "
                         f"({f.history_error}).")
        can = self.can_edit(role)
        out = {"key": f.key, "project": p, "derived": d, "manifests": ms, "hasKey": False, "readOnly": not can,
               "canRun": self.can_run(role) and bool(ms), "job": job, "media": media, "downloads": downloads,
               "frames": "video", "commit": f.revision if bucket else f.snap.commit, "notes": notes,
               "runManifest": cont["path"] if cont else None, "runMode": self.run_mode(cont, p) if cont else None,
               "auth": self.auth_info(role), "budget": (cont or {}).get("budget_usd"),
               "knobs": {"project": list(PROJECT_KNOBS), "scene": list(SCENE_KNOBS), "character": list(CHARACTER_KNOBS),
                         "cue": list(CUE_KNOBS)}}
        if bucket:
            out["storage"] = {"area": f.area, "film": f.film, "version": f.version, "saved": f.rec.get("saved"),
                              "by": f.rec.get("by"), "what": f.rec.get("what"), "parent": f.rec.get("parent"),
                              "note": f.rec.get("note"), "verdict": f.rec.get("verdict"),
                              "bucket": self.st.b.name}
            out["review"] = self.review_state(f, p)
            out["master"] = self.master_info(f) if f.area == "films" else None
            out["origin"] = self.origin_film(f) if f.area == "experiments" else None
        return out

    # ------------------------------------------------------------------ the studio: reviews, takes, Golden Master
    def review_state(self, f: BucketFolder, p: dict | None = None) -> dict:
        p = p if p is not None else f.load()
        cur = R.current_takes(f.rec, p)
        revs = R.reviews(self.st, f.area, f.film)
        return {"current": cur, "reviews": revs, "counts": R.review_counts(p, cur, revs),
                "retakes": [{"scene": sid, "kind": k} for sid, k in R.pending_retakes(p, cur, revs)]}

    def take_list(self, f: BucketFolder) -> dict:
        idx = self.takes.index(f.area, f.film)
        objs = [t["object"] for kinds in idx.values() for lst in kinds.values() for t in lst]
        with ThreadPoolExecutor(max_workers=16) as ex:
            urls = dict(zip(objs, ex.map(self.st.b.signed_url, objs)))
        return {"key": f.key, "version": f.version,
                "scenes": {sid: {k: [R.public_take(t, urls.get(t["object"])) for t in lst] for k, lst in kinds.items()}
                           for sid, kinds in idx.items()}}

    def master_info(self, f: BucketFolder, n: int | None = None) -> dict | None:
        m = R.master_record(self.st, f.film, n)
        if not m:
            return None
        files = []
        for name, e in sorted((m.get("renders") or {}).items(), key=lambda x: (not x[0].endswith(".mp4"), x[0])):
            safe = posixpath.basename(name).replace('"', "")
            files.append({"name": name, "bytes": e.get("bytes"), "url": self.st.b.signed_url(e["object"]),
                          "download": self.st.b.signed_url(e["object"], disposition=f'attachment; filename="{safe}"')})
        return {k: m.get(k) for k in ("master", "version", "saved", "by", "note", "title", "count")} | {"files": files}

    def library(self, role: str | None) -> dict:
        """The Library: every film and experiment with its stages, spend, budget, reviews and Golden Master."""
        folders, commit = self.all_folders()
        try:
            if self.runner == "cloud-run":
                runs = [r for r in self.cloud_runs(8.0) if r["status"] != "completed"]
            else:
                runs = self.gh.active_runs(8.0) if self.s.token or not self.uses_bucket else []
        except (GitHubError, G.StoreError):
            runs = []

        def one(f):
            try:
                p = f.load()
                d = derive(f, p)
                it = summary(f)
                ms = self.manifests(f.key)
                cont = next((m for m in ms if m["continues"]), None)
                it.update(stages=d["stages"], spent=d["spend"]["total_usd"], runtime=d["runtime"],
                          budget=(cont or {}).get("budget_usd"), manifest=(cont or {}).get("path"),
                          coverUrl=f.media_url(it["cover"]) if it.get("cover") else None)
                active = next((r for r in runs if _stem(r["manifest"]) == f.key and not r.get("experiment")
                               and not r["dryRun"] and r["status"] != "completed"), None)
                it["running"] = self.run_view(active, f.key) if active else None
                if isinstance(f, BucketFolder):
                    rv = self.review_state(f, p)
                    it.update(area=f.area, film=f.film, version=f.version, saved=f.rec.get("saved"),
                              verdict=f.rec.get("verdict"), note=f.rec.get("note"), reviews=rv["counts"],
                              retakes=len(rv["retakes"]))
                    if f.area == "films":
                        ms_ = R.masters(self.st, f.film)
                        it["master"] = {k: ms_[-1][k] for k in ("master", "version", "saved")} if ms_ else None
                    else:
                        it["origin"] = self.origin_film(f)
                return it
            except (OSError, ValueError, KeyError, GitHubError, G.StoreError) as e:
                return {"key": f.key, "title": f.key, "error": str(e)}
        with ThreadPoolExecutor(max_workers=8) as ex:
            items = list(ex.map(one, folders))
        return {"films": items, "storage": "bucket" if self.uses_bucket else "branch", "commit": commit,
                "branch": self.s.workflow_ref, "repo": self.s.repo, "auth": self.auth_info(role)}

    # ------------------------------------------------------------------ bucket: history and deliberate actions
    def history(self, f: BucketFolder) -> dict:
        out = {"key": f.key, "area": f.area, "film": f.film, "current": f.version,
               "versions": list(reversed(self.st.history(f.area, f.film)))}
        d = self.st.drafts(f.area).get(f.film) if f.area == "films" else None
        if d and d.get("state") == "open":  # the studio's unsaved changes (paperwing_ui.py)
            out["draft"] = {k: d.get(k) for k in ("state", "base", "saved", "what", "by")}
        return out

    def record_links(self, f: BucketFolder, version: int | None = None) -> dict:
        """A version record with a signed link (`url`) on every file and render, for python -m paperwing.store
        --studio."""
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
        """The official film an experiment started from (its first version's parent), if any."""
        first = self.st.record(f.area, f.film, 1)
        par = (first or {}).get("parent") or {}
        return par.get("film") if par.get("area") == "films" else None


_PREVIEW: list | None = None


def PREVIEW_HEADERS() -> list[tuple[str, str]]:
    """The headers vercel.json gives every path (read once), for the local preview."""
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
    serve_static = False           # the local preview serves the page too; on Vercel the CDN does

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
        """On Vercel, vercel.json adds the site's headers to every response; the local preview adds the same ones."""
        return dict(PREVIEW_HEADERS()) if self.serve_static else {"X-Content-Type-Options": "nosniff"}

    def _json(self, code: int, obj, extra: dict | None = None):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"], extra)

    def _error(self, code: int, msg: str, **more):
        self._json(code, {"error": msg, **more})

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
        """Edits, runs and sign-ins come only from this app's own page: JSON (so another site needs a CORS preflight,
        which is never granted) and an Origin naming this host (browsers send Origin on every POST and PATCH)."""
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
            raise KnobError("request too large")
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            raise KnobError("body is not JSON")
        if not isinstance(data, dict):
            raise KnobError("body must be a JSON object")
        return data

    def _cookie(self, value: str, max_age: int) -> str:
        secure = "" if _loopback(self._host()) else "; Secure"  # browsers keep Secure cookies only over https
        return f"{COOKIE}={value}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict{secure}"

    def _page(self, parts):
        """The local preview's pages, laid out as on Vercel (paperwing/ui/dist, once built): Paperwing's screens at
        /paperwing/, which / opens (and /studio/ and /classic/, both retired). Before the build, / is the classic page
        (static/), the local web app's."""
        built = os.path.isfile(os.path.join(UI_DIST, "paperwing", "index.html"))
        if parts[:1] == ["classic"]:
            return self._send(302, b"", "text/plain", {"Location": "/paperwing/" if built else "/"})
        if parts in ([], ["studio"]) and built:
            return self._send(302, b"", "text/plain", {"Location": "/paperwing/"})
        if not os.path.isdir(UI_DIST) or not parts:
            return self._static(parts)
        name = "/".join(parts)
        path = os.path.realpath(os.path.join(UI_DIST, name))
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", name) or not path.startswith(os.path.realpath(UI_DIST) + os.sep):
            return self._error(404, "not found")
        if os.path.isdir(path):  # the studio at /studio/ (paperwing/ui/studio, built into dist/studio)
            if not urllib.parse.urlsplit(self.path).path.endswith("/"):
                return self._send(302, b"", "text/plain", {"Location": "/" + name + "/"})
            path = os.path.join(path, "index.html")
        return self._file(path)

    def _static(self, parts):
        if parts and parts[0] != "static":
            return self._error(404, "not found")
        name = "index.html" if not parts else parts[1] if len(parts) == 2 else ""
        path = os.path.join(STATIC, name) if re.fullmatch(r"[A-Za-z0-9_.-]+", name or "") else None
        return self._file(path)

    def _file(self, path):
        if not path or not os.path.isfile(path):
            return self._error(404, "not found")
        with open(path, "rb") as fh:
            body = fh.read()
        return self._send(200, body, TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))

    def _guard(self, fn, *args):
        try:
            return fn(*args)
        except Busy as e:
            return self._error(409, str(e), job=self.A.run_view(e.run))
        except Conflict as e:
            return self._error(409, e.message)
        except GitHubError as e:
            return self._error(e.status if 400 <= e.status < 600 else 502, e.message)
        except KnobError as e:
            return self._error(400, str(e))
        except S.Locked as e:  # a Golden Master (409), or its lock could not be read (503)
            return self._error(e.status, e.message, locked=True if e.status == 409 else None)
        except G.StoreError as e:  # the bucket: Conflict 409, NotFound 404, a refusal 401/403, otherwise 502
            return self._error(e.status if e.status in (400, 401, 403, 404, 409) else 502, e.message)
        except (BrokenPipeError, ConnectionResetError):
            return None

    def _ui(self, fn):
        try:
            return self._json(200, fn())
        except BadSave as e:
            return self._error(e.status, e.message, **e.extra)

    # ------------------------------------------------------------------ GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parts, q = self._route()
        if self.serve_static and parts[:1] != ["api"]:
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
        if parts == ["state"]:
            return self._json(200, app.state(role))
        if parts == ["ui", "projects"]:
            if app.uses_bucket:  # Paperwing's screens over the bucket (paperwing_ui.py)
                return self._ui(lambda: PaperwingUI(app).stories(role))
            return self._json(200, app.ui_projects())
        if parts == ["ui", "archives"] and app.uses_bucket:  # Browse (cloud_library.py)
            return self._ui(lambda: CloudLibrary(PaperwingUI(app)).archives(role, (q.get("story") or [""])[0] or None))
        if parts == ["ui", "takes"] and app.uses_bucket:
            return self._ui(lambda: CloudLibrary(PaperwingUI(app)).takes((q.get("key") or [""])[0]))
        if parts == ["ui", "versions"] and app.uses_bucket:
            return self._ui(lambda: PaperwingUI(app).versions((q.get("key") or [""])[0]))
        if parts == ["ui", "project"] and app.uses_bucket:
            v = (q.get("version") or [""])[0]
            return self._ui(lambda: PaperwingUI(app).project((q.get("key") or [""])[0], int(v) if v.isdigit() else None,
                                                             role))
        if parts == ["library"]:
            return self._json(200, app.library(role))
        if len(parts) == 3 and parts[0] == "projects" and parts[2] in ("takes", "masters"):
            f = app.folder(parts[1])
            if not f:
                return self._error(404, "no such project")
            if not isinstance(f, BucketFolder):
                return self._error(404, "takes and Golden Masters are kept for films in the bucket (STUDIO_STORE=gcs)")
            if parts[2] == "takes":
                return self._json(200, app.take_list(f))
            if f.area != "films":
                return self._json(200, {"key": f.key, "masters": []})
            return self._json(200, {"key": f.key, "masters": [
                {k: m[k] for k in ("master", "version", "saved", "by", "note")} for m in R.masters(app.st, f.film)]})
        if parts == ["archive", "list"]:  # Paperwing's own screens: no Drive or disk archives on this site
            return self._json(200, {"archives": []})
        if parts == ["archive", "cast-library"]:
            return self._json(200, {"entries": []})
        if len(parts) == 2 and parts[0] == "projects":
            f = app.folder(parts[1], fresh=(q.get("fresh") or [""])[0] == "1")
            if not f:
                return self._error(404, "no such project")
            return self._json(200, app.payload(f, role))
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "history":
            f = app.folder(parts[1])
            if not f:
                return self._error(404, "no such project")
            if not isinstance(f, BucketFolder):
                return self._error(404, "versions are kept for films in the bucket (STUDIO_STORE=gcs)")
            return self._json(200, app.history(f))
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "record":
            f = app.folder(parts[1])
            if not f:
                return self._error(404, "no such project")
            if not isinstance(f, BucketFolder):
                return self._error(404, "versions are kept for films in the bucket (STUDIO_STORE=gcs)")
            v = (q.get("version") or [""])[0]
            if v and not v.isdigit():
                return self._error(400, "version must be a number")
            return self._json(200, app.record_links(f, int(v) if v else None))
        if len(parts) == 2 and parts[0] == "jobs" and parts[1].startswith("cr-"):
            return self._json(200, app.run_view(app.cloud.execution(parts[1][3:]), detail=True))
        if len(parts) == 2 and parts[0] == "jobs":
            m = re.fullmatch(r"gh-(\d+)", parts[1])
            if not m:
                return self._error(404, "no such job")
            run = app.gh.run(int(m.group(1)))
            if not (run["path"].startswith(f".github/workflows/{WORKFLOW}") or run["manifest"]):
                return self._error(404, "not a Generate assets run")
            return self._json(200, app.run_view(run, detail=True))
        if len(parts) >= 3 and parts[0] == "media":
            return self._media(parts[1:], q)
        return self._error(404, "not found")

    def _media(self, parts, q):
        """Range proxy for videos too large for jsDelivr: GitHub's raw host serves them as application/octet-stream,
        which Safari may not play, so the bytes pass through here with a video type, at most MEDIA_CHUNK per reply."""
        ref = (q.get("ref") or [""])[0]
        path = "/".join(parts)
        if not SHA.match(ref) or any(p in ("", ".", "..") for p in parts) or not path.lower().endswith(VIDEO_EXT):
            return self._error(404, "not found")
        url = f"{RAW}/{self.A.gh.repo}/{ref}/{quote_path(path)}"
        rng = (self.headers.get("Range") or "").strip()
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng)
        if not m or (not m.group(1) and not m.group(2)):
            return self._send(302, b"", "text/plain", {"Location": url})  # a plain download: straight from GitHub
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start + MEDIA_CHUNK - 1
            end = min(end, start + MEDIA_CHUNK - 1)
            want = f"bytes={start}-{end}"
        else:
            want = f"bytes=-{min(int(m.group(2)), MEDIA_CHUNK)}"
        r = self.A.gh.session.request("GET", url, headers={"Range": want, "User-Agent": "paperwing-studio"},
                                      timeout=30)
        if r.status_code == 416:
            return self._send(416, b"", "text/plain", {"Content-Range": r.headers.get("Content-Range", "bytes */0")})
        if r.status_code not in (200, 206):
            return self._error(404 if r.status_code == 404 else 502, f"GitHub answered {r.status_code}")
        body = r.content
        if r.status_code == 200:  # the upstream ignored the range: cut it here
            total = len(body)
            if m.group(1):
                body = body[start:end + 1]
                cr = f"bytes {start}-{start + len(body) - 1}/{total}"
            else:
                body = body[-int(m.group(2)):]
                cr = f"bytes {total - len(body)}-{total - 1}/{total}"
        else:
            cr = r.headers.get("Content-Range") or ""
        ctype = "video/webm" if path.lower().endswith(".webm") else "video/mp4"
        self.send_response(206)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Range", cr)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")  # the URL names the commit
        for k, v in self._site_headers().items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        return None

    # ------------------------------------------------------------------ POST / PATCH
    def do_POST(self):
        self._unread = True
        try:
            return self._do_post()
        finally:
            self._drain()

    def do_PATCH(self):
        self._unread = True
        try:
            return self._do_patch()
        finally:
            self._drain()

    def _do_post(self):
        parts, q = self._route()
        why = self._write_refusal()
        if why:
            return self._error(403, why)
        if parts == ["api", "login"]:
            return self._guard(self._login)
        if parts == ["api", "logout"]:
            return self._json(200, {"ok": True}, {"Set-Cookie": self._cookie("", 0)})
        if parts[:2] == ["api", "ui"] and not self.A.can_read(self._role()):
            # every /api/ui/ call needs a sign-in, reads (load, plan) as much as writes
            return self._error(401, "Sign in to open the studio.", login=True)
        if parts[:2] == ["api", "ui"] and len(parts) == 3 and parts[2] in UI_WRITES and self.A.uses_bucket:
            # Paperwing's screens: keep a change in the draft, Save Version, Discard, Continue from (paperwing_ui.py)
            act = UI_WRITES[parts[2]]
            return self._guard(lambda: self._ui(lambda: getattr(PaperwingUI(self.A), act)(self._body(), self._role())))
        if parts[:2] == ["api", "ui"] and len(parts) == 3 and parts[2] in LIBRARY_WRITES and self.A.uses_bucket:
            act = LIBRARY_WRITES[parts[2]]
            return self._guard(lambda: self._ui(
                lambda: getattr(CloudLibrary(PaperwingUI(self.A)), act)(self._body(), self._role())))
        if parts[:2] in (["api", "pipeline"], ["api", "archive"], ["api", "export"]):  # Paperwing's own screens
            return self._error(403, UI_READ_ONLY)
        if len(parts) != 4 or parts[:2] != ["api", "projects"]:
            return self._error(404, "not found")
        return self._guard(self._post, parts[2], parts[3])

    def _do_patch(self):
        parts, q = self._route()
        why = self._write_refusal()
        if why:
            return self._error(403, why)
        if len(parts) != 3 or parts[:2] != ["api", "projects"]:
            return self._error(404, "not found")
        return self._guard(self._patch, parts[2])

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

    def _patch(self, key):
        body = self._body()
        changes = body.get("changes")
        return self._edit(key, lambda p, f: apply_changes(p, changes))

    def _post(self, key, action):
        app, role = self.A, self._role()
        if not app.can_read(role):
            return self._error(401, "Sign in to open the studio.", login=True)
        f = app.folder(key)
        if not f:
            return self._error(404, "no such project")
        body = self._body()
        if action == "estimate":
            p = f.load()
            stages, mode = _stages_mode(body)
            return self._json(200, J.estimate_run(p, derive(f, p), stages, mode))
        if action == "plan":
            return self._json(200, app.plan(f, body.get("manifest") or None, body.get("kind")))
        if action == "clear":
            asset, target = str(body.get("asset")), body.get("id")
            return self._edit(key, lambda p, f: [clear_asset(p, asset, target)])
        if action in ("restore", "promote", "mark", "review", "take", "publish"):
            return self._bucket_action(f, action, body)
        if action in ("run", "export"):
            if not app.can_run(role):
                return self._error(403, app.read_only_reason(role) or "runs need GITHUB_TOKEN")
            dry = action == "run" and body.get("dry_run") is True
            path = None if action == "export" else (body.get("manifest") or None)
            studio = action == "run" and body.get("studio") is True  # the studio's Run (/studio/)
            try:
                return self._json(202, app.dispatch(f, path, dry, body.get("kind") if action == "run" else None,
                                                    retakes=studio, options=body if action == "run" else None))
            except ValueError as e:  # a Cloud Run input that does not pass cloudrun.check_inputs
                return self._error(400, str(e))
        return self._error(404, "unknown action")

    def _bucket_action(self, f, action, body):
        """Restore a version, promote an experiment, or record an experiment's verdict (bucket only)."""
        app, role = self.A, self._role()
        if not app.can_edit(role):
            return self._error(403 if role or not app.auth.view else 401, app.read_only_reason(role) or "not allowed")
        if not isinstance(f, BucketFolder):
            return self._error(404, "versions are kept for films in the bucket (STUDIO_STORE=gcs)")
        if action == "review":  # a verdict on one take: its own object, not a version (review.py)
            r = R.save_review(app.st, f.area, f.film, R.clean_review(body), by="studio")
            return self._json(200, {"review": r, **app.review_state(f)})
        if action == "take":  # put an earlier take back in the film: a new version
            try:
                refuse_if_locked(app.st, f.area, f.film)
            except BadSave as e:
                return self._error(e.status, e.message)
            scene, kind, take = body.get("scene"), body.get("kind"), body.get("take")
            idx = app.takes.index(f.area, f.film)
            if body.get("approve") is True:
                R.save_review(app.st, f.area, f.film, R.clean_review({"scene": scene, "kind": kind, "take": take,
                                                                       "status": "approved"}), by="studio")
            return self._edit(f.key, lambda p, ff: [R.use_take(ff, p, idx, scene, kind, take)])
        if action == "publish":
            if f.area != "films":
                return self._error(400, "an experiment is not published; promote it into its film first")
            v = body.get("version", f.version)
            note = body.get("note") or ""
            if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= f.version:
                return self._error(400, f"version must be one of {f.key}'s versions (1 to {f.version})")
            if not isinstance(note, str) or len(note) > 2000:
                return self._error(400, "a note is text up to 2000 characters")
            m = R.publish(app.st, f.film, v, by="studio", note=note.strip())
            return self._json(200, {"published": m["master"], "master": app.master_info(f, m["master"])})
        if action == "restore":
            v = body.get("version")
            if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v < f.version:
                return self._error(400, f"version must be an earlier version of {f.key} (1 to {f.version - 1})")
            active = app.run_before_save(f.key)
            if active:
                return self._error(409, "A Generate assets run of this film is queued or running; restore after it "
                                        "finishes.", job=app.run_view(active, f.key))
            n = app.st.restore(f.area, f.film, v, by="studio")
            return self._json(200, {**app.payload(app.folder(f.key), role), "restored": v, "version": n})
        if action == "promote":
            if f.area != "experiments":
                return self._error(400, "only an experiment can be promoted")
            target = body.get("film") or app.origin_film(f)
            if not isinstance(target, str) or not target:
                return self._error(400, "say which film this experiment becomes the next version of")
            S.check_id("films", target)
            try:
                refuse_if_locked(app.st, "films", target)
            except BadSave as e:
                return self._error(e.status, e.message)
            active = app.run_before_save(key_of("films", target))
            if active:
                return self._error(409, f"A Generate assets run of {target} is queued or running; promote after it "
                                        "finishes.", job=app.run_view(active, target))
            try:
                n = app.st.promote(f.film, target, by="studio", version=f.version)
            except S.Conflict as e:  # the film already is what the experiment holds
                return self._error(409, e.message)
            return self._json(200, {"key": key_of("films", target), "version": n, "promoted": f.key})
        verdict, note = body.get("verdict"), body.get("note")
        if verdict not in (None, "pass", "fail", "unsure") or (note is not None and (not isinstance(note, str)
                                                                                     or len(note) > 2000)):
            return self._error(400, 'verdict is "pass", "fail" or "unsure"; a note is text up to 2000 characters')
        app.st.mark(f.area, f.film, "studio", verdict, note)
        return self._json(200, app.payload(app.folder(f.key), role))

    def _edit(self, key, mutate):
        """Read, change and commit; once more if the branch moved meanwhile; else 409."""
        app, role = self.A, self._role()
        if not app.can_edit(role):
            return self._error(403 if role or not app.auth.view else 401, app.read_only_reason(role) or "not allowed")
        try:
            active = app.run_before_save(key)
        except (GitHubError, G.StoreError) as e:  # a run might be about to save over the edit: do not guess
            return self._error(503, "Could not check whether a Generate assets run of this film is in progress "
                                    f"({e.message}); try again in a minute.")
        if active:
            return self._error(409, "A Generate assets run of this folder is queued or running; its save replaces the "
                                    "folder, so edits wait until it finishes.", job=app.run_view(active, key))
        for _ in range(2):
            f = app.folder(key, fresh=True)
            if not f:
                return self._error(404, "no such project")
            p = f.load()
            recs = [r for r in mutate(p, f) if r]
            if not recs:
                return self._json(200, {**app.payload(f, role), "changed": 0})
            try:
                f.save(p, recs)
            except (Conflict, S.Conflict):
                continue
            return self._json(200, {**app.payload(app.folder(key), role), "changed": len(recs)})
        return self._error(409, "the film changed twice while saving (a run may be saving); reload and try again")


def make_handler(app: HostedApp | None = None, serve_static: bool = False):
    return type("BoundHostedHandler", (HostedHandler,), {"app": app, "serve_static": serve_static})


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def make_server(app: HostedApp | None = None, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    app = app or HostedApp()
    srv = _Server((host, port), make_handler(app, serve_static=True))
    srv.app = app  # type: ignore[attr-defined]
    return srv


def serve(host: str = "127.0.0.1", port: int = 8765):
    srv = make_server(None, host, port)
    app = srv.app  # type: ignore[attr-defined]
    print(f"Paperwing Studio (hosted mode): {app.s.repo} @ {app.s.branch}", flush=True)
    print(f"  http://{host if host not in ('0.0.0.0', '') else '127.0.0.1'}:{srv.server_address[1]}/", flush=True)
    print("  " + ("Read-only: " + app.read_only_reason("edit") if app.read_only_reason("edit")
                  else "edits and runs: sign in with STUDIO_PASSWORD"), flush=True)
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


__all__ = ["Auth", "HostedApp", "HostedHandler", "Settings", "get_app", "make_handler", "make_server", "serve"]

if __name__ == "__main__":  # python -m paperwing.webapp.hosted [--host H] [--port N]: the hosted app, served locally
    import argparse
    ap = argparse.ArgumentParser(prog="python -m paperwing.webapp.hosted", description=__doc__.split("\n")[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    sys.exit(serve(a.host, a.port))
