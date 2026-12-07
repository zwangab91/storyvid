"""The studio app's GitHub backend: project folders on the generated-assets branch, edits as commits, runs as
"Generate assets" workflow dispatches. Used by hosted.py (the Vercel function); standard library plus `requests`.

Reads
    The branch head (one API call, short cache) names a commit and its tree; the tree (one recursive call, cached by its
    sha) lists every file with its size and blob sha. Top-level files (project.json, studio.json, spend.json) are read
    from raw.githubusercontent.com at that commit, cached by blob sha, so the API quota goes only to the head, the tree,
    the commit history and the runs. A media file's time is the date of the last commit that changed it, from the
    folder's commit history (`times`), which stands in for a file's mtime in model.derive.
Writes
    One commit per edit through the Git data API: project.json, project.json.bak (the version it replaces) and
    studio.json in one tree, committed on the head the edit was read from, then the branch moved without force. If the
    branch moved meanwhile the update is refused and `Conflict` is raised; the caller re-reads, re-applies and retries.
Runs
    `dispatch` starts assets.yml with a manifest; `runs` lists the workflow's newest runs, each named by its run-name
    ("Generate assets: <manifest>[ (dry run)][ (experiment <id>)]"), so the app can tell which folder a run writes; an
    experiment run writes the bucket's experiments/ area, not the film. `active_runs` asks for the runs that have not
    finished by status, so a long run is found however many runs started after it.

Media URLs point the browser straight at GitHub: raw.githubusercontent.com for images and audio (served with their
types), cdn.jsdelivr.net for videos up to 20 MB (raw serves video as application/octet-stream, which Safari and Firefox
may refuse; jsDelivr serves video/mp4 with ranges), and the app's own /api/media range proxy for larger videos (films).
Every URL names the commit, so a re-made file never comes from a stale cache.
"""
from __future__ import annotations

import base64
import hashlib
import posixpath
import re
import threading
import time
import urllib.parse
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .model import PILOT_PREFIX, ProjectFolder, pilot_asset

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
JSDELIVR = "https://cdn.jsdelivr.net/gh"
JSDELIVR_MAX_BYTES = 20 * 1024 * 1024  # jsDelivr refuses GitHub files over 20 MB ("File size exceeded")
WORKFLOW = "assets.yml"
VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v")
RUN_TITLE = re.compile(r"^Generate assets: (\S+\.json)( \(dry run\))?(?: \(experiment ([A-Za-z0-9][A-Za-z0-9_.-]*)\))?$")
SHA = re.compile(r"^[0-9a-f]{40}$")
ACTIVE = ("in_progress", "queued", "waiting", "pending", "requested")  # a run in any of these may still save
ACTIVE_PAGES = 3  # of 100 runs each, per status


class GitHubError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class Conflict(GitHubError):
    """The branch moved between the read and the commit."""

    def __init__(self, message: str = "generated-assets changed while saving"):
        super().__init__(409, message)


def iso_epoch(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_expiration(s: str) -> float | None:
    """GitHub's GitHub-Authentication-Token-Expiration header ("2027-03-04 12:00:00 UTC", or with an offset)."""
    s = s.strip()
    for fmt, text in (("%Y-%m-%d %H:%M:%S %z", s.replace(" UTC", " +0000")), ("%Y-%m-%d %H:%M:%S", s)):
        try:
            d = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    return None


def blob_sha(text: str) -> str:
    """The git blob sha of a text file (as the tree lists it)."""
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def quote_path(path: str) -> str:
    return "/".join(urllib.parse.quote(p, safe="") for p in path.split("/"))


class _LRU:
    def __init__(self, size: int):
        self.size = size
        self.data: OrderedDict = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key, default=None):
        with self.lock:
            if key in self.data:
                self.data.move_to_end(key)
                return self.data[key]
            return default

    def put(self, key, value):
        with self.lock:
            self.data[key] = value
            self.data.move_to_end(key)
            while len(self.data) > self.size:
                self.data.popitem(last=False)
        return value

    def pop(self, key):
        with self.lock:
            self.data.pop(key, None)


class Snapshot:
    """The branch at one commit: every file's path, size and blob sha."""

    def __init__(self, commit: str, tree: str, date: float | None, entries: dict[str, dict]):
        self.commit = commit
        self.tree = tree
        self.date = date
        self.entries = entries

    def folders(self) -> list[str]:
        """Top-level folders that hold a project.json."""
        return sorted(p.split("/", 1)[0] for p, e in self.entries.items()
                      if e["type"] == "blob" and p.count("/") == 1 and p.endswith("/project.json"))


class GitHub:
    """A small GitHub REST client. `session` is anything with requests.Session's `request` (tests pass a fake)."""

    def __init__(self, repo: str, branch: str = "generated-assets", token: str | None = None, session=None,
                 api: str = API, raw: str = RAW, workflow: str = WORKFLOW, timeout: float = 20.0):
        self.repo = repo
        self.branch = branch
        self.token = (token or "").strip() or None
        self.token_refused: str | None = None    # GitHub answered 401 to the token: expired or revoked
        self.token_expires: float | None = None  # epoch seconds, from GitHub's token expiration header
        self._session = session
        self.api_base = api.rstrip("/")
        self.raw_base = raw.rstrip("/")
        self.workflow = workflow
        self.timeout = timeout
        self._head: tuple[float, dict] | None = None
        self._runs: tuple[float, list] | None = None
        self._active: tuple[float, list] | None = None
        self._lock = threading.Lock()
        self._etags = _LRU(64)
        self._trees = _LRU(8)
        self._texts = _LRU(256)
        self._commits = _LRU(512)
        self._history = _LRU(64)
        self._jobs = _LRU(64)
        self._logs = _LRU(32)

    # ------------------------------------------------------------------ plumbing
    @property
    def session(self):
        if self._session is None:
            import requests
            self._session = requests.Session()
        return self._session

    def _headers(self, accept: str = "application/vnd.github+json") -> dict:
        h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "paperwing-studio"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def call(self, method: str, path: str, *, json=None, params=None, ok=(200,), etag: bool = False,
             accept: str = "application/vnd.github+json"):
        """-> (status, parsed JSON or None, headers). Raises GitHubError for any status not in `ok`."""
        url = path if path.startswith("http") else self.api_base + path
        headers = self._headers(accept)
        ckey = (url, tuple(sorted((params or {}).items())))
        cached = self._etags.get(ckey) if etag and method == "GET" else None
        if cached:
            headers["If-None-Match"] = cached[0]
        try:
            r = self.session.request(method, url, headers=headers, json=json, params=params, timeout=self.timeout)
            if r.status_code == 401 and self.token:
                # An expired or revoked token makes GitHub refuse even public reads. Stop sending it (edits and runs
                # turn off), and read this once more without it, so the app stays viewable.
                self.token_refused = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
                self.token = None
                if method != "GET":
                    raise GitHubError(502, "GitHub refused GITHUB_TOKEN (expired or revoked?)")
                headers.pop("Authorization", None)
                r = self.session.request(method, url, headers=headers, json=json, params=params, timeout=self.timeout)
        except GitHubError:
            raise
        except Exception as e:  # network trouble: report it, never retry in a loop
            raise GitHubError(502, f"could not reach GitHub: {e}") from e
        if self.token and r.headers.get("GitHub-Authentication-Token-Expiration"):
            self.token_expires = parse_expiration(r.headers["GitHub-Authentication-Token-Expiration"])
        if r.status_code == 304 and cached:
            return 200, cached[1], r.headers
        body = None
        if r.content:
            try:
                body = r.json()
            except ValueError:
                body = None
        if r.status_code not in ok:
            raise self._error(r, body)
        if etag and method == "GET" and r.headers.get("ETag"):
            self._etags.put(ckey, (r.headers["ETag"], body))
        return r.status_code, body, r.headers

    def _error(self, r, body) -> GitHubError:
        msg = (body or {}).get("message") if isinstance(body, dict) else None
        msg = msg or f"HTTP {r.status_code}"
        limited = r.headers.get("X-RateLimit-Remaining") == "0" or "rate limit" in msg.lower()
        if r.status_code in (403, 429) and limited:
            reset = r.headers.get("X-RateLimit-Reset")
            when = time.strftime("%H:%M UTC", time.gmtime(int(reset))) if reset and reset.isdigit() else "later"
            return GitHubError(503, f"GitHub API rate limit reached (resets {when})"
                                    + ("" if self.token else "; set GITHUB_TOKEN for a higher limit"))
        if r.status_code == 401:
            return GitHubError(502, "GitHub refused GITHUB_TOKEN (expired or revoked?)")
        if r.status_code == 403 and self.token:
            return GitHubError(403, f"GitHub refused: {msg} (does the token have this permission on {self.repo}?)")
        return GitHubError(r.status_code if r.status_code in (404, 409, 422) else 502, f"GitHub: {msg}")

    # ------------------------------------------------------------------ reads
    def head(self, max_age: float = 10.0) -> dict:
        """{"commit", "tree", "date"} of the branch head (cached for max_age seconds)."""
        with self._lock:
            if self._head and time.time() - self._head[0] < max_age:
                return self._head[1]
        _, b, _ = self.call("GET", f"/repos/{self.repo}/branches/{urllib.parse.quote(self.branch, safe='')}", etag=True)
        c = b["commit"]
        info = {"commit": c["sha"], "tree": c["commit"]["tree"]["sha"],
                "date": iso_epoch(c["commit"]["committer"]["date"])}
        with self._lock:
            self._head = (time.time(), info)
        return info

    def set_head(self, info: dict):
        with self._lock:
            self._head = (time.time(), info)

    def tree(self, tree_sha: str) -> dict[str, dict]:
        """Every entry under a tree: path -> {"type", "sha", "size"} (cached by sha)."""
        got = self._trees.get(tree_sha)
        if got is not None:
            return got
        _, b, _ = self.call("GET", f"/repos/{self.repo}/git/trees/{tree_sha}", params={"recursive": "1"})
        if b.get("truncated"):
            raise GitHubError(502, "the generated-assets tree is too large for one listing")
        entries = {e["path"]: {"type": e["type"], "sha": e["sha"], "size": e.get("size")} for e in b.get("tree") or []}
        return self._trees.put(tree_sha, entries)

    def snapshot(self, fresh: bool = False) -> Snapshot:
        h = self.head(0.0 if fresh else 10.0)
        return Snapshot(h["commit"], h["tree"], h["date"], self.tree(h["tree"]))

    def text(self, commit: str, path: str, blob_sha: str) -> str:
        """A file's text at a commit: raw.githubusercontent.com first (public repo; no API quota), else the blob API."""
        got = self._texts.get(blob_sha)
        if got is not None:
            return got
        raw = None
        try:
            r = self.session.request("GET", f"{self.raw_base}/{self.repo}/{commit}/{quote_path(path)}",
                                     headers={"User-Agent": "paperwing-studio"}, timeout=self.timeout)
            if r.status_code == 200:
                raw = r.content
        except Exception:
            raw = None
        if raw is None:
            _, b, _ = self.call("GET", f"/repos/{self.repo}/git/blobs/{blob_sha}")
            raw = base64.b64decode(b.get("content") or "")
        return self._texts.put(blob_sha, raw.decode("utf-8"))

    def _commit_detail(self, sha: str) -> dict:
        got = self._commits.get(sha)
        if got is not None:
            return got
        _, b, _ = self.call("GET", f"/repos/{self.repo}/commits/{sha}")
        info = {"date": iso_epoch(((b.get("commit") or {}).get("committer") or {}).get("date")),
                "files": [f.get("filename") for f in b.get("files") or []]}
        return self._commits.put(sha, info)

    def times(self, head_commit: str, folder: str) -> dict[str, float]:
        """path -> date of the last commit that changed it, from the newest commits touching the folder (100 with a
        token; 30 without, as GitHub allows 60 unauthenticated API calls an hour). A file older than those has no
        time, which model.derive treats as unknown."""
        key = (head_commit, folder)
        got = self._history.get(key)
        if got is not None:
            return got
        per_page = "100" if self.token else "30"
        _, commits, _ = self.call("GET", f"/repos/{self.repo}/commits",
                                  params={"sha": head_commit, "path": folder, "per_page": per_page})
        shas = [c["sha"] for c in commits or []]
        with ThreadPoolExecutor(max_workers=6) as ex:
            details = list(ex.map(self._commit_detail, shas))
        out: dict[str, float] = {}
        for d in details:  # newest first
            for f in d["files"]:
                if f and d["date"] is not None:
                    out.setdefault(f, d["date"])
        return self._history.put(key, out)

    # ------------------------------------------------------------------ writes
    def commit(self, parent: str, base_tree: str, files: dict[str, str], message: str) -> dict:
        """One commit with these files on top of `parent`; the branch moves only if it still points at `parent`."""
        _, tree, _ = self.call("POST", f"/repos/{self.repo}/git/trees", ok=(201,), json={
            "base_tree": base_tree,
            "tree": [{"path": p, "mode": "100644", "type": "blob", "content": t} for p, t in files.items()]})
        _, c, _ = self.call("POST", f"/repos/{self.repo}/git/commits", ok=(201,),
                            json={"message": message, "tree": tree["sha"], "parents": [parent]})
        try:
            self.call("PATCH", f"/repos/{self.repo}/git/refs/heads/{self.branch}",
                      json={"sha": c["sha"], "force": False})
        except GitHubError as e:
            if e.status in (409, 422):
                with self._lock:
                    self._head = None
                raise Conflict() from e
            raise
        info = {"commit": c["sha"], "tree": tree["sha"], "date": time.time()}
        self.set_head(info)
        return info

    # ------------------------------------------------------------------ runs
    @staticmethod
    def _run(r: dict) -> dict:
        m = RUN_TITLE.match(r.get("display_title") or "")
        return {"id": r["id"], "manifest": m.group(1) if m else None, "dryRun": bool(m and m.group(2)),
                "experiment": m.group(3) if m else None,
                "status": r.get("status"), "conclusion": r.get("conclusion"), "url": r.get("html_url"),
                "created": iso_epoch(r.get("created_at")), "updated": iso_epoch(r.get("updated_at")),
                "started": iso_epoch(r.get("run_started_at") or r.get("created_at")), "branch": r.get("head_branch"),
                "title": r.get("display_title"), "path": r.get("path") or ""}

    def runs(self, max_age: float = 8.0) -> list[dict]:
        """The workflow's latest runs, newest first."""
        with self._lock:
            if self._runs and time.time() - self._runs[0] < max_age:
                return self._runs[1]
        _, b, _ = self.call("GET", f"/repos/{self.repo}/actions/workflows/{self.workflow}/runs",
                            params={"per_page": "50"})
        runs = [self._run(r) for r in (b or {}).get("workflow_runs") or []]
        with self._lock:
            self._runs = (time.time(), runs)
        return runs

    def active_runs(self, max_age: float = 8.0) -> list[dict]:
        """Every run of the workflow that has not finished, newest first, however many runs came after it: asked for
        by status (one listing each, in parallel; conditional requests, so an unchanged answer costs no API quota),
        not picked from the newest page, which a busy session's dry runs and experiments can push a 3-hour run off."""
        with self._lock:
            if self._active and time.time() - self._active[0] < max_age:
                return self._active[1]
        url = f"/repos/{self.repo}/actions/workflows/{self.workflow}/runs"

        def one(status):
            out = []
            for page in range(1, ACTIVE_PAGES + 1):
                _, b, _ = self.call("GET", url, params={"status": status, "per_page": "100", "page": str(page)},
                                    etag=True)
                got = (b or {}).get("workflow_runs") or []
                out += got
                if len(got) < 100:
                    break
            return out
        with ThreadPoolExecutor(max_workers=len(ACTIVE)) as ex:
            lists = list(ex.map(one, ACTIVE))
        seen: dict = {}
        for r in (r for got in lists for r in got):
            seen.setdefault(r["id"], self._run(r))
        runs = sorted(seen.values(), key=lambda r: (-(r["created"] or 0), -r["id"]))
        runs = [r for r in runs if r["status"] != "completed"]  # finished while it was being asked about
        with self._lock:
            self._active = (time.time(), runs)
        return runs

    def run(self, run_id: int) -> dict:
        _, b, _ = self.call("GET", f"/repos/{self.repo}/actions/runs/{int(run_id)}")
        return self._run(b)

    def run_steps(self, run_id: int) -> list[dict]:
        """The run's jobs and their steps (cached for a few seconds)."""
        got = self._jobs.get(run_id)
        if got and time.time() - got[0] < 8:
            return got[1]
        _, b, _ = self.call("GET", f"/repos/{self.repo}/actions/runs/{int(run_id)}/jobs")
        jobs = [{"id": j["id"], "name": j.get("name"), "status": j.get("status"), "conclusion": j.get("conclusion"),
                 "steps": [{"name": s.get("name"), "status": s.get("status"), "conclusion": s.get("conclusion"),
                            "started": iso_epoch(s.get("started_at")), "completed": iso_epoch(s.get("completed_at"))}
                           for s in j.get("steps") or []]}
                for j in (b or {}).get("jobs") or []]
        self._jobs.put(run_id, (time.time(), jobs))
        return jobs

    def job_log(self, job_id: int) -> str | None:
        """A finished job's log text (GitHub answers with a redirect to the file), or None if it cannot be read."""
        got = self._logs.get(job_id)
        if got is not None:
            return got
        try:
            r = self.session.request("GET", f"{self.api_base}/repos/{self.repo}/actions/jobs/{int(job_id)}/logs",
                                     headers=self._headers(), timeout=self.timeout)
        except Exception:
            return None
        if r.status_code != 200:
            return None
        text = r.content[-400_000:].decode("utf-8", "replace")
        return self._logs.put(job_id, text)

    def dispatch(self, ref: str, inputs: dict) -> dict | None:
        """Start the workflow. -> {"id", "url"} of the new run when GitHub says which it is, else None."""
        status, b, _ = self.call("POST", f"/repos/{self.repo}/actions/workflows/{self.workflow}/dispatches",
                                 ok=(200, 201, 204), json={"ref": ref, "inputs": inputs, "return_run_details": True})
        with self._lock:
            self._runs = None
            self._active = None
        if isinstance(b, dict) and b.get("workflow_run_id"):
            return {"id": int(b["workflow_run_id"]), "url": b.get("html_url")}
        return None


class GitHubFolder(ProjectFolder):
    """A project folder on the generated-assets branch, as it is at one commit."""

    def __init__(self, gh: GitHub, snap: Snapshot, key: str, code_ref: str = "main"):
        self.gh = gh
        self.snap = snap
        self.key = key
        self.code_ref = code_ref
        self._mtimes: dict[str, float] | None = None
        self.history_error: str | None = None
        self.saved: dict | None = None

    def _path(self, rel: str | None) -> str | None:
        if not rel or not isinstance(rel, str) or rel.startswith("data:") or rel.startswith(PILOT_PREFIX):
            return None
        p = posixpath.normpath(posixpath.join(self.key, rel.replace("\\", "/")))
        return p if p.startswith(self.key + "/") else None

    def _times(self) -> dict[str, float]:
        if self._mtimes is None:
            try:
                self._mtimes = self.gh.times(self.snap.commit, self.key)
            except GitHubError as e:
                self.history_error = e.message
                self._mtimes = {}
        return self._mtimes

    # ---- storage
    def read_text(self, name: str) -> str | None:
        path = f"{self.key}/{name}"
        e = self.snap.entries.get(path)
        if not e or e["type"] != "blob":
            return None
        return self.gh.text(self.snap.commit, path, e["sha"])

    def stat(self, rel: str | None) -> dict | None:
        if isinstance(rel, str) and rel.startswith(PILOT_PREFIX):
            return {"bytes": None, "mtime": None} if pilot_asset(rel) else None
        path = self._path(rel)
        e = self.snap.entries.get(path) if path else None
        if not e or e["type"] != "blob":
            return None
        return {"bytes": e.get("size"), "mtime": self._times().get(path)}

    def top_files(self) -> list[dict]:
        prefix = self.key + "/"
        times = None
        out = []
        for p, e in self.snap.entries.items():
            if e["type"] == "blob" and p.startswith(prefix) and "/" not in p[len(prefix):]:
                if times is None:
                    times = self._times()
                out.append({"name": p[len(prefix):], "bytes": e.get("size"), "mtime": times.get(p)})
        return out

    def _store(self, project_text: str, sidecar_text: str | None, edits: list[dict]):
        files = {}
        previous = self.read_text("project.json")
        if previous is not None:
            files[f"{self.key}/project.json.bak"] = previous
        files[f"{self.key}/project.json"] = project_text
        if sidecar_text is not None:
            files[f"{self.key}/studio.json"] = sidecar_text
        fields = sorted({str(e.get("field")) for e in edits})
        what = ", ".join(fields[:6]) + (" …" if len(fields) > 6 else "") if fields else "project.json"
        self.saved = self.gh.commit(self.snap.commit, self.snap.tree, files, f"Studio: {self.key}: {what}")
        for text in files.values():  # the next read finds these by their blob sha, without fetching them back
            self.gh._texts.put(blob_sha(text), text)

    # ---- URLs for the page
    def raw_url(self, path: str, ref: str | None = None) -> str:
        return f"{self.gh.raw_base}/{self.gh.repo}/{ref or self.snap.commit}/{quote_path(path)}"

    def media_url(self, rel: str) -> str | None:
        """Where the browser fetches a media reference (None if the file is not on the branch)."""
        if not isinstance(rel, str) or not rel:
            return None
        if rel.startswith(PILOT_PREFIX):
            name = posixpath.basename(rel.split("?")[0])
            return self.raw_url(f"paperwing/pilot_assets/{name}", self.code_ref) if pilot_asset(rel) else None
        path = self._path(rel)
        e = self.snap.entries.get(path) if path else None
        if not e or e["type"] != "blob":
            return None
        if path.lower().endswith(VIDEO_EXT):
            if (e.get("size") or 0) <= JSDELIVR_MAX_BYTES:
                return f"{JSDELIVR}/{self.gh.repo}@{self.snap.commit}/{quote_path(path)}"
            return f"api/media/{quote_path(path)}?ref={self.snap.commit}"
        return self.raw_url(path)


__all__ = [
    "JSDELIVR_MAX_BYTES",
    "RUN_TITLE",
    "SHA",
    "Conflict",
    "GitHub",
    "GitHubError",
    "GitHubFolder",
    "Snapshot",
    "blob_sha",
    "iso_epoch",
    "quote_path",
]
