"""The studio web app's hosted mode (paperwing/webapp/hosted.py, the Vercel function), offline: a fake GitHub (a
`requests` session stand-in that serves the REST API, raw files and Actions from memory), the hosted handler on an
ephemeral port, plain HTTP against it. Nothing here reaches GitHub or Gemini."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from paperwing.webapp import github as G  # noqa: E402
from paperwing.webapp import hosted as H
from paperwing.webapp import model

REPO = "owner/storyvid"
KEY = "pw_tortoise_r3"  # a real manifest (paperwing/runs/pw_tortoise_r3.json) writes this folder
MANIFEST = f"paperwing/runs/{KEY}.json"
API = f"https://api.github.com/repos/{REPO}/"
RAW = f"https://raw.githubusercontent.com/{REPO}/"
PILOT_ART = "/src/assets/images/pilot_kuafu_collage_1795424786895.jpg"
S1, S2 = "custom-1-s-1796000000000-1", "custom-1-s-1796000000000-2"
BIG = 21 * 1024 * 1024  # over jsDelivr's 20 MB limit


def git_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Resp:
    def __init__(self, status: int, body=b"", headers: dict | None = None):
        self.status_code = status
        self.content = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.headers = headers or {}

    def json(self):
        return json.loads(self.content.decode())


class FakeGitHub:
    """generated-assets and the Generate assets workflow, in memory, behind requests.Session's `request`."""

    def __init__(self):
        self.blobs: dict[str, bytes] = {}
        self.trees: dict[str, dict[str, str]] = {}
        self.commits: dict[str, dict] = {}
        self.head: str | None = None
        self.runs: list[dict] = []
        self.jobs: dict[int, list] = {}
        self.logs: dict[int, str] = {}
        self.dispatched: list[dict] = []
        self.calls: list[tuple] = []
        self.before_ref_update = None  # another writer, moving the branch just before a studio commit lands
        self.dispatch_details = True   # False: answer 204 as GitHub did before return_run_details
        self.next_run = 9000
        self.refuse_token = None      # a token GitHub answers 401 to (expired or revoked)
        self.token_expiration = None  # the GitHub-Authentication-Token-Expiration header on token requests

    # ---- the repository
    def _tree(self, files: dict[str, str]) -> str:
        sha = hashlib.sha1(json.dumps(sorted(files.items())).encode()).hexdigest()
        self.trees[sha] = dict(files)
        return sha

    def _commit(self, tree: str, parent: str | None, date: float, message: str) -> str:
        sha = hashlib.sha1(f"{tree}|{parent}|{date}|{message}|{len(self.commits)}".encode()).hexdigest()
        before = self.trees[self.commits[parent]["tree"]] if parent else {}
        after = self.trees[tree]
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        self.commits[sha] = {"tree": tree, "parent": parent, "date": date, "message": message, "files": changed}
        return sha

    def put(self, files: dict, date: float, message: str = "Assets") -> str:
        """A run's save: commit these files (path -> bytes) on the branch head."""
        base = dict(self.trees[self.commits[self.head]["tree"]]) if self.head else {}
        for path, data in files.items():
            if data is None:
                base.pop(path, None)
                continue
            data = data.encode() if isinstance(data, str) else data
            self.blobs[git_sha(data)] = data
            base[path] = git_sha(data)
        self.head = self._commit(self._tree(base), self.head, date, message)
        return self.head

    def file(self, path: str, commit: str | None = None) -> bytes | None:
        sha = self.trees[self.commits[commit or self.head]["tree"]].get(path)
        return self.blobs[sha] if sha else None

    def add_run(self, manifest: str, status: str = "in_progress", conclusion=None, dry=False) -> dict:
        self.next_run += 1
        t = time.time()
        run = {"id": self.next_run, "display_title": f"Generate assets: {manifest}" + (" (dry run)" if dry else ""),
               "status": status, "conclusion": conclusion, "html_url": f"https://github.com/{REPO}/actions/runs/{self.next_run}",
               "created_at": iso(t), "updated_at": iso(t), "run_started_at": iso(t), "head_branch": "main",
               "path": ".github/workflows/assets.yml"}
        self.runs.insert(0, run)
        return run

    # ---- requests.Session
    def request(self, method, url, headers=None, json=None, params=None, timeout=None, **_):
        headers = headers or {}
        self.calls.append((method, url, dict(headers), json, dict(params or {})))
        auth = headers.get("Authorization")
        if self.refuse_token and auth == f"Bearer {self.refuse_token}":
            return Resp(401, {"message": "Bad credentials"})
        r = self._request(method, url, headers, json, params)
        if auth and self.token_expiration and url.startswith(API):
            r.headers = dict(r.headers, **{"GitHub-Authentication-Token-Expiration": self.token_expiration})
        return r

    def _request(self, method, url, headers, json, params):
        if url.startswith(RAW):
            return self._raw(url[len(RAW):], headers)
        if not url.startswith(API):
            return Resp(404, {"message": "Not Found"})
        path = url[len(API):]
        if method != "GET" and not headers.get("Authorization"):
            return Resp(401, {"message": "Requires authentication"})
        return self._api(method, path, headers, json or {}, params or {})

    def _raw(self, rest: str, headers: dict) -> Resp:
        ref, _, path = rest.partition("/")
        if ref not in self.commits:
            return Resp(404, b"404: Not Found")
        data = self.file(urllib.parse.unquote(path), ref)
        if data is None:
            return Resp(404, b"404: Not Found")
        rng = headers.get("Range")
        if not rng:
            return Resp(200, data, {"Content-Type": "application/octet-stream"})
        a, _, b = rng[len("bytes="):].partition("-")
        start, end = (len(data) - int(b), len(data) - 1) if not a else (int(a), min(len(data) - 1, int(b) if b else len(data) - 1))
        if start >= len(data):
            return Resp(416, b"", {"Content-Range": f"bytes */{len(data)}"})
        return Resp(206, data[start:end + 1], {"Content-Range": f"bytes {start}-{end}/{len(data)}"})

    def _api(self, method, path, headers, body, params) -> Resp:
        c = self.commits.get(self.head, {})
        if method == "GET" and path == "branches/generated-assets":
            etag = f'"{self.head}"'
            if headers.get("If-None-Match") == etag:
                return Resp(304)
            return Resp(200, {"name": "generated-assets", "commit": {"sha": self.head, "commit": {
                "tree": {"sha": c["tree"]}, "committer": {"date": iso(c["date"])}}}}, {"ETag": etag})
        if method == "GET" and path.startswith("git/trees/"):
            files = self.trees.get(path.split("/")[2])
            if files is None:
                return Resp(404, {"message": "Not Found"})
            dirs = {"/".join(p.split("/")[:i]) for p in files for i in range(1, p.count("/") + 1)}
            tree = [{"path": d, "type": "tree", "sha": "0" * 40} for d in sorted(dirs)]
            tree += [{"path": p, "type": "blob", "sha": s, "size": len(self.blobs[s])} for p, s in sorted(files.items())]
            return Resp(200, {"sha": path.split("/")[2], "tree": tree, "truncated": False})
        if method == "GET" and path.startswith("git/blobs/"):
            data = self.blobs[path.split("/")[2]]
            return Resp(200, {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        if method == "GET" and path == "commits":
            out, sha = [], params.get("sha")
            while sha:
                if any(f.startswith(params["path"] + "/") for f in self.commits[sha]["files"]):
                    out.append({"sha": sha})
                sha = self.commits[sha]["parent"]
            return Resp(200, out[:int(params.get("per_page", 30))])
        if method == "GET" and path.startswith("commits/"):
            cm = self.commits[path.split("/")[1]]
            return Resp(200, {"commit": {"committer": {"date": iso(cm["date"])}},
                              "files": [{"filename": f} for f in cm["files"]]})
        if method == "POST" and path == "git/trees":
            files = dict(self.trees[body["base_tree"]])
            for e in body["tree"]:
                data = e["content"].encode()
                self.blobs[git_sha(data)] = data
                files[e["path"]] = git_sha(data)
            return Resp(201, {"sha": self._tree(files)})
        if method == "POST" and path == "git/commits":
            return Resp(201, {"sha": self._commit(body["tree"], body["parents"][0], time.time(), body["message"])})
        if method == "PATCH" and path == "git/refs/heads/generated-assets":
            if self.before_ref_update:
                self.before_ref_update()
            if body.get("force") or self.commits[body["sha"]]["parent"] != self.head:
                return Resp(422, {"message": "Update is not a fast forward"})
            self.head = body["sha"]
            return Resp(200, {"ref": "refs/heads/generated-assets", "object": {"sha": self.head}})
        if method == "GET" and path == "actions/workflows/assets.yml/runs":
            runs = [r for r in self.runs if not params.get("status") or r["status"] == params["status"]]
            per, page = int(params.get("per_page") or 30), int(params.get("page") or 1)
            return Resp(200, {"total_count": len(runs), "workflow_runs": runs[(page - 1) * per:page * per]})
        if method == "GET" and path.startswith("actions/runs/"):
            bits = path.split("/")
            run = next((r for r in self.runs if r["id"] == int(bits[2])), None)
            if not run:
                return Resp(404, {"message": "Not Found"})
            if len(bits) == 4 and bits[3] == "jobs":
                return Resp(200, {"jobs": self.jobs.get(run["id"], [])})
            return Resp(200, run)
        if method == "GET" and path.startswith("actions/jobs/") and path.endswith("/logs"):
            log = self.logs.get(int(path.split("/")[2]))
            return Resp(200, log.encode()) if log else Resp(404, {"message": "Not Found"})
        if method == "POST" and path == "actions/workflows/assets.yml/dispatches":
            self.dispatched.append(body)
            run = self.add_run(body["inputs"]["manifest"], "queued", dry=body["inputs"]["dry_run"] == "true")
            if not self.dispatch_details:
                return Resp(204)
            return Resp(200, {"workflow_run_id": run["id"], "run_url": API + f"actions/runs/{run['id']}",
                              "html_url": run["html_url"]})
        return Resp(404, {"message": f"Not Found: {method} {path}"})


def jpg(tag: str) -> bytes:
    return b"\xff\xd8\xff\xe0" + tag.encode() + b"\xff\xd9"


def project_files(t0: float) -> dict:
    narr = ["The hare laughs at the slow tortoise.", "The tortoise crosses the line first."]
    project = {
        "id": "custom-1", "slug": "fake-story", "title": "Fake Story", "nativeTitle": "假故事", "language": "en",
        "isPilot": False, "sourceText": "Once upon a time a hare and a tortoise ran a race.", "voiceName": "Kore",
        "imageQuality": "standard", "videoClipDuration": "auto", "captionMode": "bilingual", "musicVolume": 0.28,
        "useSearchGrounding": True, "referenceSheetImage": PILOT_ART,
        "styleProfile": {"paperTexture": "rich-acrylic", "edgeStyle": "crisp-scissor", "backdropStyle": "archival-cream",
                         "characterBible": "A hare and a tortoise.", "styleNotes": "Paper.",
                         "palette": [{"name": "Moss", "hex": "4A7A3A", "usage": "shell"}]},
        "characters": [{"id": "tortoise", "name": "Tortoise", "role": "lead", "description": "Slow, steady.",
                        "referenceSheetImage": "media/sheet-tortoise.jpg", "referenceSheetStatus": "ready"}],
        "musicCues": {}, "masterNarrationTracks": {},
        "scenes": [{
            "id": sid, "index": i, "title": f"Beat {i}", "narrationText": narr[i - 1], "translationText": "",
            "visualPrompt": f"Visual {i}", "motionPrompt": f"Motion {i}", "backgroundTone": "daylight-paper",
            "musicMood": "heroic-warm", "characterIds": ["tortoise"], "referenceMode": "auto", "durationSec": 6,
            "motionMode": "ai-video", "narrationAudio": f"media/voice-{i}.wav", "narrationDurationSec": 3.2,
            "recordedNarrationText": narr[i - 1], "recordedPronunciationGuide": "", "keyframeImage": f"media/kf-{i}.jpg",
            "videoClipUrl": f"media/clip-{i}.mp4", "videoDurationSec": 4, "videoRenderedNarrationText": narr[i - 1],
        } for i, sid in ((1, S1), (2, S2))],
    }
    spend = {"calls": [{"model": "veo", "usd": 2.0, "purpose": "clip"}, {"model": "imagen", "usd": 1.25,
                                                                         "purpose": "keyframe"}]}
    files = {f"{KEY}/project.json": json.dumps(project, ensure_ascii=False, indent=1),
             f"{KEY}/spend.json": json.dumps(spend),
             f"{KEY}/media/sheet-tortoise.jpg": jpg("sheet"),
             f"{KEY}/fake-story.mp4": bytes(range(256)) * (BIG // 256),
             f"{KEY}/fake-story.webm": b"\x1aE\xdf\xa3" + b"w" * 4096,
             f"{KEY}/master_en.mp4": b"\0\0\0\x18ftypmp42" + b"e" * 4096}  # a manifest "dub": the English film
    for i in (1, 2):
        files[f"{KEY}/media/kf-{i}.jpg"] = jpg(f"kf{i}")
        files[f"{KEY}/media/voice-{i}.wav"] = bytes(range(256)) * 8
        files[f"{KEY}/media/clip-{i}.mp4"] = b"\0\0\0\x18ftypmp42" + bytes([i]) * 5000
    other = dict(project, id="custom-2", title="Other Story", slug="other", scenes=[], characters=[])
    files["pw_other/project.json"] = json.dumps(other)
    files["hybrid_step1/scene.png"] = jpg("hybrid")  # a folder without project.json is not a project
    return files


@pytest.fixture()
def fake():
    gh = FakeGitHub()
    gh.put(project_files(time.time() - 600), time.time() - 600, "Assets: pw_tortoise_r3 (run 1)")
    return gh


ENV = {"STUDIO_REPO": REPO, "GITHUB_TOKEN": "test-token", "STUDIO_PASSWORD": "edit-pass", "STUDIO_WORKFLOW_REF": "main"}


@pytest.fixture()
def hosted(fake, monkeypatch):
    for name in list(os.environ):
        if name.startswith(("STUDIO_", "VERCEL_")) or name in ("GITHUB_TOKEN", "GEMINI_API_KEY"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(H, "FAIL_DELAY", 0)
    servers = []

    def start(env=None, **over):
        env = dict(ENV if env is None else env, **over)
        s = H.Settings(env)
        app = H.HostedApp(s, G.GitHub(s.repo, s.branch, s.token, session=fake))
        srv = H.make_server(app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        servers.append(srv)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        jar = {}

        def call(method, path, body=None, headers=None, cookie=True):
            data = json.dumps(body).encode() if body is not None else None
            h = {"Origin": base} if method in ("POST", "PATCH") else {}
            if data is not None:
                h["Content-Type"] = "application/json"
            if cookie and jar.get("c"):
                h["Cookie"] = jar["c"]
            h.update(headers or {})
            req = urllib.request.Request(base + path, data=data, method=method, headers=h)
            opener = urllib.request.build_opener(NoRedirect)
            try:
                with opener.open(req, timeout=30) as r:
                    code, hd, raw = r.status, dict(r.headers), r.read()
            except urllib.error.HTTPError as e:
                code, hd, raw = e.code, dict(e.headers), e.read()
            if "Set-Cookie" in hd:
                jar["c"] = hd["Set-Cookie"].split(";")[0]
            return code, hd, raw

        def js(method, path, body=None, **kw):
            code, _, raw = call(method, path, body, **kw)
            return code, json.loads(raw.decode() or "null")

        def login(pw="edit-pass"):
            return js("POST", "/api/login", {"password": pw})
        return {"app": app, "base": base, "call": call, "json": js, "login": login, "jar": jar}

    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _change(field="title", value="Fake Story II", target="project", id=None):
    c = {"target": target, "field": field, "value": value}
    if id:
        c["id"] = id
    return {"changes": [c]}


# ---------------------------------------------------------------------------------------------------------- reads
def test_lists_and_reads_folders_from_the_branch(hosted, fake):
    h = hosted()
    code, err = h["json"]("GET", "/api/state")  # every read needs a sign-in, as every page does (middleware.ts)
    assert code == 401 and err["login"] is True and err["auth"]["role"] == "none"
    assert err["auth"]["editConfigured"] is True
    h["login"]()
    code, state = h["json"]("GET", "/api/state")
    assert code == 200 and state["mode"] == "hosted" and state["repo"] == REPO and state["commit"] == fake.head
    assert [p["key"] for p in state["projects"]] == ["pw_other", KEY]  # hybrid_step1 has no project.json
    p = next(p for p in state["projects"] if p["key"] == KEY)
    assert p["title"] == "Fake Story" and p["beats"] == 2 and p["clips"] == 2
    assert state["readOnly"] is False and state["auth"]["role"] == "edit"
    code, data = h["json"]("GET", f"/api/projects/{KEY}")
    assert code == 200 and data["project"]["slug"] == "fake-story" and data["frames"] == "video"
    d = data["derived"]
    assert [s["clip"]["state"] for s in d["scenes"]] == ["fresh", "fresh"]
    assert d["sheets"]["tortoise"]["state"] == "fresh" and d["legacySheet"]["exists"] is True
    assert d["film"]["state"] == "fresh" and d["spend"]["total_usd"] == 3.25
    assert [(f["file"], f["main"]) for f in d["films"]] == [("fake-story.mp4", True), ("fake-story.webm", True),
                                                             ("master_en.mp4", False)]
    assert data["manifests"][0]["path"] == MANIFEST and data["manifests"][0]["continues"] is True
    assert "--ref main" in data["manifests"][0]["dispatch"] and data["runManifest"] == MANIFEST
    assert h["json"]("GET", "/api/projects/hybrid_step1")[0] == 404
    assert h["json"]("GET", "/api/projects/nope")[0] == 404
    # project.json and friends come from raw.githubusercontent.com at the commit, not the API, and are cached
    raw_reads = [c for c in fake.calls if c[1].startswith(RAW)]
    assert raw_reads and all(fake.head in c[1] for c in raw_reads)
    n = len(fake.calls)
    h["json"]("GET", f"/api/projects/{KEY}")
    later = [c[1] for c in fake.calls[n:]]
    assert not [u for u in later if u.startswith(RAW) or "/git/trees/" in u or "/commits" in u]
    # STUDIO_FOLDERS narrows the list
    h = hosted(STUDIO_FOLDERS="pw_*_r3")
    h["login"]()
    code, state = h["json"]("GET", "/api/state")
    assert [p["key"] for p in state["projects"]] == [KEY]


def test_media_urls_follow_the_hosting_rules(hosted, fake):
    h = hosted()
    h["login"]()
    data = h["json"]("GET", f"/api/projects/{KEY}")[1]
    media, c = data["media"], fake.head
    assert media["media/kf-1.jpg"] == f"{RAW}{c}/{KEY}/media/kf-1.jpg"          # images and audio: raw, by commit
    assert media["media/voice-2.wav"] == f"{RAW}{c}/{KEY}/media/voice-2.wav"
    assert media["media/clip-1.mp4"] == f"https://cdn.jsdelivr.net/gh/{REPO}@{c}/{KEY}/media/clip-1.mp4"  # <= 20 MB
    assert media["fake-story.mp4"] == f"api/media/{KEY}/fake-story.mp4?ref={c}"     # over 20 MB: the range proxy
    assert media["fake-story.webm"].startswith("https://cdn.jsdelivr.net/gh/")
    assert data["downloads"]["fake-story.mp4"] == f"{RAW}{c}/{KEY}/fake-story.mp4"
    assert media["master_en.mp4"].startswith("https://cdn.jsdelivr.net/gh/") and "master_en.mp4" in data["downloads"]
    # Paperwing's bundled pilot art comes from the code branch
    assert media[PILOT_ART] == f"{RAW}main/paperwing/pilot_assets/pilot_kuafu_collage_1795424786895.jpg"
    # a reference whose file is not on the branch has no URL; nothing escapes the folder
    f = G.GitHubFolder(G.GitHub(REPO, session=fake), G.GitHub(REPO, session=fake).snapshot(), KEY)
    assert f.media_url("media/missing.jpg") is None and f.media_url("../pw_other/project.json") is None


def test_paperwing_screens_get_the_newest_run_of_each_story_with_media_urls(hosted, fake):
    """GET /api/ui/projects feeds Paperwing's own screens (paperwing/ui): whole projects, one per story, media as URLs."""
    mine = json.loads(fake.file(f"{KEY}/project.json"))
    fake.put({"pw_tortoise/project.json": json.dumps(dict(mine, scenes=[])),           # run 1 of the same story
              "pw_tortoise_r2/project.json": json.dumps(dict(mine, scenes=[])),        # run 2
              "pw_third/project.json": json.dumps(dict(mine, title="Third Story", scenes=[], characters=[])),
              "pw_broken/project.json": "{not json"}, time.time() - 60)
    h = hosted()
    h["login"]()
    code, data = h["json"]("GET", "/api/ui/projects")
    assert code == 200 and data["readOnly"] is True and data["commit"] == fake.head
    by = {p["storyvidFolder"]: p for p in data["projects"]}
    assert sorted(by) == ["pw_other", "pw_third", KEY]  # older runs and the unreadable folder are left out
    ids = sorted(p["id"] for p in data["projects"])  # pw_third shares the id custom-1: the second one gets its folder
    assert ids == ["custom-1", f"custom-1-{KEY}", "custom-2"]
    p, c = by[KEY], fake.head
    s1 = p["scenes"][0]
    assert s1["keyframeImage"] == f"{RAW}{c}/{KEY}/media/kf-1.jpg"
    assert s1["narrationAudio"] == f"{RAW}{c}/{KEY}/media/voice-1.wav"
    assert s1["videoClipUrl"] == f"https://cdn.jsdelivr.net/gh/{REPO}@{c}/{KEY}/media/clip-1.mp4"
    assert p["characters"][0]["referenceSheetImage"] == f"{RAW}{c}/{KEY}/media/sheet-tortoise.jpg"
    assert p["referenceSheetImage"] == f"{RAW}main/paperwing/pilot_assets/pilot_kuafu_collage_1795424786895.jpg"
    assert s1["narrationText"] == mine["scenes"][0]["narrationText"] and p["title"] == "Fake Story"
    assert p["archiveRef"] == {"series": "storyvid", "project": KEY, "autoSave": False}  # never AI Studio's Drive folder
    assert p["storyvidStorage"] == {"where": "branch", "branch": "generated-assets", "folder": KEY, "commit": c,
                                    "historyUrl": None, "films": []}
    # the media proxy's relative path is made absolute: the screens live at the site root
    assert H._absolute("api/media/k/f.mp4?ref=x") == "/api/media/k/f.mp4?ref=x" and H._absolute(None) is None
    assert model.run_number("pw_kuafu_r3") == 3 and model.run_number("pw_kuafu") == 1


def test_paperwing_screens_are_read_only_for_now(hosted, fake):
    h = hosted()
    h["login"]()
    for path in ("/api/pipeline/storyboard", "/api/pipeline/keyframe", "/api/archive/save", "/api/export/mp4"):
        code, err = h["json"]("POST", path, {"x": 1})
        assert code == 403 and "later update" in err["error"], path
    assert h["json"]("GET", "/api/archive/cast-library") == (200, {"entries": []})
    assert h["json"]("GET", "/api/archive/list") == (200, {"archives": []})
    assert not fake.dispatched and not [c for c in fake.calls if c[0] != "GET"]
    # with a view password the projects need a sign-in like everything else
    h = hosted(STUDIO_VIEW_PASSWORD="view-pass")
    code, err = h["json"]("GET", "/api/ui/projects")
    assert code == 401 and err["login"] is True
    assert h["login"]("view-pass")[0] == 200 and h["json"]("GET", "/api/ui/projects")[0] == 200


def test_staleness_from_commit_history_and_the_edit_log(hosted, fake):
    h = hosted()
    h["login"]()
    # a later run re-made beat 2's clip but not the film: the film is out of date
    fake.put({f"{KEY}/media/clip-2.mp4": b"\0\0\0\x18ftypmp42" + b"\x07" * 6000}, time.time() - 300,
             "Assets: pw_tortoise_r3 (run 2)")
    data = h["json"]("GET", f"/api/projects/{KEY}?fresh=1")[1]
    film = data["derived"]["film"]
    assert film["state"] == "outdated" and "beat 2 clip" in film["reasons"][0]
    assert [f["mtime"] for f in data["derived"]["films"]][0] == pytest.approx(time.time() - 600, abs=5)
    # an edit (committed now, logged in studio.json) makes the keyframe made before it out of date
    assert h["login"]()[0] == 200
    code, data = h["json"]("PATCH", f"/api/projects/{KEY}", _change("visualPrompt", "Visual 2, at dusk.", "scene", S2))
    assert code == 200 and data["changed"] == 1
    b = data["derived"]["scenes"][1]
    assert b["keyframe"]["state"] == "outdated" and "visualPrompt edited" in b["keyframe"]["reasons"][0]
    assert data["derived"]["scenes"][0]["keyframe"]["state"] == "fresh"
    # without the history (API trouble) the app still answers, with a note and no time-based badges
    fake.put({"pw_other/x.txt": b"x"}, time.time())
    real = fake._api

    def broken(method, path, *a):
        return G_resp_error() if path == "commits" else real(method, path, *a)
    fake._api = broken
    code, data = h["json"]("GET", f"/api/projects/{KEY}?fresh=1")
    assert code == 200 and any("commit history could not be read" in n for n in data["notes"])
    assert data["derived"]["film"]["state"] in ("fresh", "outdated")


def G_resp_error():
    return Resp(500, {"message": "boom"})


# ---------------------------------------------------------------------------------------------------------- edits
def test_an_edit_is_one_commit_with_backup_and_log(hosted, fake):
    h = hosted()
    before_head, before_text = fake.head, fake.file(f"{KEY}/project.json")
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 403  # not signed in
    assert fake.head == before_head
    assert h["login"]()[0] == 200
    code, data = h["json"]("PATCH", f"/api/projects/{KEY}", _change())
    assert code == 200 and data["changed"] == 1 and data["project"]["title"] == "Fake Story II"
    assert data["commit"] == fake.head != before_head
    c = fake.commits[fake.head]
    assert c["parent"] == before_head and c["message"] == f"Studio: {KEY}: title"
    assert c["files"] == sorted([f"{KEY}/project.json", f"{KEY}/project.json.bak", f"{KEY}/studio.json"])
    assert fake.file(f"{KEY}/project.json.bak") == before_text
    p = json.loads(fake.file(f"{KEY}/project.json"))
    assert p["title"] == "Fake Story II" and p["updatedAt"] > 0
    edits = json.loads(fake.file(f"{KEY}/studio.json"))["edits"]
    assert edits[0]["field"] == "title" and edits[0]["old"] == "Fake Story"
    writes = [x for x in fake.calls if x[0] in ("POST", "PATCH")]
    assert writes and all(x[2]["Authorization"] == "Bearer test-token" for x in writes)
    assert writes[-1][3] == {"sha": fake.head, "force": False}
    # the same value again changes nothing and commits nothing
    code, data = h["json"]("PATCH", f"/api/projects/{KEY}", _change())
    assert code == 200 and data["changed"] == 0 and data["commit"] == fake.head
    # the whitelist still applies
    code, err = h["json"]("PATCH", f"/api/projects/{KEY}", _change("keyframeImage", "x"))
    assert code == 400 and err["error"]
    # clear: the reference goes, the file stays on the branch
    code, data = h["json"]("POST", f"/api/projects/{KEY}/clear", {"asset": "clip", "id": S2})
    assert code == 200 and "videoClipUrl" not in json.loads(fake.file(f"{KEY}/project.json"))["scenes"][1]
    assert fake.file(f"{KEY}/media/clip-2.mp4") is not None


def test_an_edit_racing_a_run_is_read_again_and_retried_once(hosted, fake):
    h = hosted()
    h["login"]()
    moves = []

    def run_saves_once():
        if not moves:
            moves.append(fake.put({"pw_other/new.txt": b"saved by a run"}, time.time(), "Assets: pw_other (run 7)"))
    fake.before_ref_update = run_saves_once
    code, data = h["json"]("PATCH", f"/api/projects/{KEY}", _change())
    assert code == 200 and data["changed"] == 1
    assert fake.commits[fake.head]["parent"] == moves[0]          # the retry was built on the run's commit
    assert fake.file("pw_other/new.txt") == b"saved by a run"      # which it keeps
    assert json.loads(fake.file(f"{KEY}/project.json"))["title"] == "Fake Story II"
    assert len([x for x in fake.calls if x[0] == "POST" and x[1].endswith("git/commits")]) == 2

    fake.before_ref_update = lambda: fake.put({"pw_other/busy.txt": str(time.time()).encode()}, time.time())
    before = fake.file(f"{KEY}/project.json")
    code, err = h["json"]("PATCH", f"/api/projects/{KEY}", _change(value="Third"))
    assert code == 409 and "changed twice" in err["error"]
    assert fake.file(f"{KEY}/project.json") == before


def test_edits_wait_while_a_run_of_the_folder_is_pending(hosted, fake):
    h = hosted()
    h["login"]()
    run = fake.add_run(MANIFEST, "queued")
    code, err = h["json"]("PATCH", f"/api/projects/{KEY}", _change())
    assert code == 409 and "queued or running" in err["error"] and err["job"]["url"] == run["html_url"]
    assert h["json"]("POST", f"/api/projects/{KEY}/clear", {"asset": "clip", "id": S1})[0] == 409
    data = h["json"]("GET", f"/api/projects/{KEY}")[1]
    assert data["job"]["status"] == "running" and data["job"]["queued"] is True
    run.update(status="completed", conclusion="success")
    fake.add_run(MANIFEST, "in_progress", dry=True)       # a dry run saves nothing: no lock
    fake.add_run("paperwing/runs/pw_other.json")           # another folder's run: no lock
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 200


def test_a_long_run_holds_edits_however_many_runs_started_after_it(hosted, fake):
    h = hosted()
    h["login"]()
    long_run = fake.add_run(MANIFEST, "in_progress")  # a 3-hour film run ...
    for i in range(120):  # ... and a busy session's dry runs and experiments after it, newest first
        fake.add_run(f"paperwing/runs/pw_other_{i % 7}.json", "completed", "success", dry=i % 2 == 0)
    assert long_run not in fake.runs[:50]
    code, err = h["json"]("PATCH", f"/api/projects/{KEY}", _change())
    assert code == 409 and err["job"]["url"] == long_run["html_url"], err
    asked = [c[4].get("status") for c in fake.calls if c[1].endswith("/actions/workflows/assets.yml/runs")]
    assert "in_progress" in asked and "queued" in asked
    long_run.update(status="completed", conclusion="success")
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 200


# ---------------------------------------------------------------------------------------------------------- runs
def test_plan_shows_the_manifest_estimate_and_budget(hosted):
    h = hosted()
    h["login"]()
    code, plan = h["json"]("POST", f"/api/projects/{KEY}/plan", {"manifest": MANIFEST})
    assert code == 200 and plan["manifest"]["path"] == MANIFEST and plan["target"] == KEY and plan["continues"]
    assert plan["budget"] == 14 and plan["spent"] == 3.25 and plan["budgetLeft"] == 10.75 and plan["minutes"] == 150
    assert plan["mode"] == "smart-complete" and plan["ref"] == "main" and plan["clips"] == [2, 2]
    est = plan["estimate"]                                    # what this folder is missing: only its mood cue
    assert 0 < est["usd"] < 0.5 and len(est["items"]) == 1 and "cue" in est["items"][0]
    assert plan["dryRunEstimate"]["usd"] > 0 and plan["dryRunEstimate"]["beats"] >= 2  # manifest.estimate's figure
    code, plan = h["json"]("POST", f"/api/projects/{KEY}/plan", {"manifest": "paperwing/runs/pw_tortoise.json"})
    assert code == 200 and plan["target"] == "pw_tortoise" and not plan["continues"] and not plan["targetExists"]
    assert h["json"]("POST", f"/api/projects/{KEY}/plan", {"manifest": "paperwing/runs/pw_red_r3.json"})[0] == 400


def test_run_dispatches_the_manifest_and_follows_the_actions_run(hosted, fake):
    h = hosted()
    code, err = h["json"]("POST", f"/api/projects/{KEY}/run", {"manifest": MANIFEST})
    assert code == 401 and "sign in" in err["error"].lower() and not fake.dispatched
    h["login"]()
    code, job = h["json"]("POST", f"/api/projects/{KEY}/run", {"manifest": MANIFEST})
    assert code == 202 and job["status"] == "running" and job["queued"] is True and job["key"] == KEY
    assert fake.dispatched == [{"ref": "main", "inputs": {"manifest": MANIFEST, "max_images": "12", "dry_run": "false"},
                                "return_run_details": True}]
    run_id = fake.runs[0]["id"]
    assert job["id"] == f"gh-{run_id}" and job["url"].endswith(f"/actions/runs/{run_id}") and job["replace"] is True
    # a second run of the same folder waits for the first (it would save over it)
    code, err = h["json"]("POST", f"/api/projects/{KEY}/run", {"manifest": MANIFEST})
    assert code == 409 and err["job"]["id"] == job["id"] and len(fake.dispatched) == 1
    # a dry run may queue behind it
    code, dry = h["json"]("POST", f"/api/projects/{KEY}/run", {"manifest": MANIFEST, "dry_run": True})
    assert code == 202 and dry["kind"] == "dry-run" and fake.dispatched[-1]["inputs"]["dry_run"] == "true"
    # status: the run's steps, then the run's own report from its log once it is done
    r = next(x for x in fake.runs if x["id"] == run_id)
    r["status"] = "in_progress"
    fake.jobs[run_id] = [{"id": 77, "name": "generate", "status": "in_progress", "conclusion": None, "steps": [
        {"name": "Install dependencies", "status": "completed", "conclusion": "success",
         "started_at": iso(time.time() - 60), "completed_at": iso(time.time() - 20)},
        {"name": "Generate", "status": "in_progress", "conclusion": None, "started_at": iso(time.time() - 20),
         "completed_at": None}]}]
    code, view = h["json"]("GET", f"/api/jobs/gh-{run_id}")
    assert code == 200 and view["status"] == "running" and view["queued"] is False
    assert any(line.startswith("✓ Install dependencies (40 s)") for line in view["lines"])
    assert "▶ Generate" in view["lines"]
    r.update(status="completed", conclusion="success")
    fake.jobs[run_id][0]["steps"][1].update(status="completed", conclusion="success", completed_at=iso(time.time()))
    fake.logs[77] = ("2026-12-04T10:00:00.0000000Z ##[group]Run python -m storyvid.assets\n"
                     "2026-12-04T10:00:01.0000000Z [paperwing] Fake Story: estimated $1.20, budget $14.00\n"
                     "2026-12-04T10:30:00.0000000Z [paperwing] 2 beats, 2 clips; spent $0.80 this run, $4.05 in all\n")
    h["app"].gh._jobs.pop(run_id)  # the 8-second step cache
    code, view = h["json"]("GET", f"/api/jobs/gh-{run_id}")
    assert view["status"] == "done" and view["finished"]
    assert "[paperwing] 2 beats, 2 clips; spent $0.80 this run, $4.05 in all" in view["lines"]
    assert h["json"]("GET", "/api/jobs/gh-1")[0] == 404 and h["json"]("GET", "/api/jobs/nope")[0] == 404


def test_export_and_the_fallback_when_github_does_not_name_the_run(hosted, fake, monkeypatch):
    h = hosted()
    h["login"]()
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    fake.dispatch_details = False
    code, job = h["json"]("POST", f"/api/projects/{KEY}/export", {})
    assert code == 202 and fake.dispatched[-1]["inputs"] == {"manifest": MANIFEST, "max_images": "12", "dry_run": "false"}
    assert job["id"] == f"gh-{fake.runs[0]['id']}"  # found among the newest runs by its run-name
    code, err = h["json"]("POST", "/api/projects/pw_other/export", {})
    assert code == 400 and "no manifest" in err["error"]


# ---------------------------------------------------------------------------------------------------------- access
def test_sign_in_cookie_and_rate_limit(hosted):
    h = hosted()
    code, err = h["login"]("wrong")
    assert code == 401 and "not right" in err["error"]
    code, hd, raw = h["call"]("POST", "/api/login", {"password": "edit-pass"})
    cookie = hd["Set-Cookie"]
    assert code == 200 and cookie.startswith("pw_studio=edit.") and "HttpOnly" in cookie and "SameSite=Strict" in cookie
    assert "Max-Age=1209600" in cookie and "Secure" not in cookie  # loopback only: browsers keep Secure for https
    state = h["json"]("GET", "/api/state")[1]
    assert state["readOnly"] is False and state["auth"]["canEdit"] is True
    # tampered or expired cookies are ignored
    value = h["jar"]["c"].split("=", 1)[1]
    role, exp, sig = value.split(".")
    for bad in (f"view.{exp}.{sig}", f"edit.{int(exp) + 1}.{sig}", f"edit.{exp}.{'0' * 64}",
                "pw_studio=" + h["app"].auth.token("edit", now=time.time() - H.SESSION_SECONDS - 5)):
        hdr = bad if bad.startswith("pw_studio=") else f"pw_studio={bad}"
        assert h["json"]("GET", "/api/state", headers={"Cookie": hdr}, cookie=False)[0] == 401
    # a new password (or secret) signs everyone out
    h2 = hosted(STUDIO_PASSWORD="new-pass")
    assert h2["json"]("GET", "/api/state", headers={"Cookie": h["jar"]["c"]}, cookie=False)[0] == 401
    # on https the cookie is Secure
    code, hd, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"},
                            headers={"Host": "studio.example.com", "Origin": "https://studio.example.com"})
    assert code == 200 and "; Secure" in hd["Set-Cookie"]
    # sign out
    code, hd, _ = h["call"]("POST", "/api/logout", {})
    assert code == 200 and "Max-Age=0" in hd["Set-Cookie"]
    assert h["json"]("GET", "/api/state")[0] == 401
    # five failures from one client lock it out for a while, even with the right password; others still get in
    for _ in range(H.FAILS_PER_CLIENT):
        assert h["login"]("guess")[0] == 401
    code, hd, raw = h["call"]("POST", "/api/login", {"password": "edit-pass"})
    assert code == 429 and int(hd["Retry-After"]) > 0
    code, hd, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"}, headers={"X-Forwarded-For": "10.0.0.9"})
    assert code == 200


def test_read_only_without_a_password_or_a_token(hosted, fake):
    h = hosted(STUDIO_PASSWORD="")
    state = h["json"]("GET", "/api/state")[1]
    assert state["readOnly"] is True and "STUDIO_PASSWORD is not set" in state["auth"]["reason"]
    assert h["login"]("")[0] == 401 and h["login"]("anything")[0] == 401
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 403
    assert h["json"]("POST", f"/api/projects/{KEY}/run", {})[0] == 403
    h = hosted(GITHUB_TOKEN="")
    assert h["login"]()[0] == 200
    data = h["json"]("GET", f"/api/projects/{KEY}")[1]
    assert data["readOnly"] is True and "GITHUB_TOKEN is not set" in data["auth"]["reason"]
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 403
    assert not fake.dispatched and not [c for c in fake.calls if c[0] != "GET"]
    reads = [c for c in fake.calls if c[1].startswith("https://api.github.com")]
    assert all("Authorization" not in c[2] for c in reads[-5:])  # no token: plain unauthenticated reads


def test_an_expired_token_keeps_the_app_viewable_and_turns_edits_off(hosted, fake):
    fake.refuse_token = "test-token"
    h = hosted()
    assert h["login"]()[0] == 200
    state = h["json"]("GET", "/api/state")[1]
    assert KEY in [p["key"] for p in state["projects"]]  # read again without the token
    data = h["json"]("GET", f"/api/projects/{KEY}")[1]
    assert data["readOnly"] is True and data["auth"]["tokenRefused"] is True
    assert "refused GITHUB_TOKEN" in data["auth"]["reason"]
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 403
    assert not fake.dispatched and not [c for c in fake.calls if c[0] != "GET"]
    with_token = [c for c in fake.calls if c[2].get("Authorization")]
    assert len(with_token) == 1  # refused once, then never sent again


def test_the_token_expiry_date_reaches_the_page(hosted, fake):
    fake.token_expiration = "2027-03-04 12:00:00 UTC"
    h = hosted()
    h["login"]()
    auth = h["json"]("GET", f"/api/projects/{KEY}")[1]["auth"]
    assert auth["tokenExpiresAt"] == 1804161600000 and auth["tokenRefused"] is False and auth["canEdit"] is True
    assert G.parse_expiration("2027-03-04 04:00:00 -0800") == 1804161600


def test_view_password_protects_reading(hosted):
    h = hosted(STUDIO_VIEW_PASSWORD="view-pass")
    for path in ("/api/state", f"/api/projects/{KEY}", f"/api/media/{KEY}/fake-story.mp4?ref={'a' * 40}"):
        code, err = h["json"]("GET", path)
        assert code == 401 and err["login"] is True
    assert h["json"]("POST", f"/api/projects/{KEY}/plan", {})[0] == 401
    assert h["login"]("view-pass")[0] == 200
    state = h["json"]("GET", "/api/state")[1]
    assert state["auth"]["role"] == "view" and state["readOnly"] is True
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 403
    assert h["login"]("edit-pass")[0] == 200  # the studio password opens both
    assert h["json"]("PATCH", f"/api/projects/{KEY}", _change())[0] == 200


def test_writes_only_from_this_app(hosted, fake):
    h = hosted()
    h["login"]()
    path = f"/api/projects/{KEY}"
    for headers, why in (({"Content-Type": "text/plain"}, "send JSON"),
                         ({"Origin": "https://evil.example"}, "cross-origin"),
                         ({"Origin": ""}, "missing Origin"),
                         ({"Origin": "http://studio.example.com", "Host": "studio.example.com"}, "cross-origin"),
                         ({"Sec-Fetch-Site": "cross-site"}, "cross-site")):
        code, _, raw = h["call"]("PATCH", path, _change(), headers=headers)
        assert code == 403 and why in json.loads(raw)["error"], headers
    code, _, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"}, headers={"Origin": "https://evil.example"})
    assert code == 403
    assert json.loads(fake.file(f"{KEY}/project.json"))["title"] == "Fake Story"
    # OPTIONS (a CORS preflight) is never granted
    assert h["call"]("OPTIONS", path)[0] in (405, 501)


def test_an_answer_given_before_the_body_is_read_keeps_the_connection_usable(hosted):
    """A refusal or a 404 answered without reading the request body used to leave it on a kept-alive connection,
    where it was parsed as the next request (a 400 page instead of the autosave that followed a failed Generate)."""
    import http.client
    h = hosted()
    h["login"]()
    host, port = h["base"].rsplit("/", 1)[1].split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    body = json.dumps({"scene": "x" * 5000})
    head = {"Content-Type": "application/json", "Origin": h["base"], "Cookie": h["jar"]["c"]}
    for path in ("/api/pipeline/keyframe", "/api/nowhere", "/api/logout", "/api/projects/nope/plan"):
        conn.request("POST", path, body, head)
        r = conn.getresponse()
        r.read()
        assert r.status in (200, 403, 404), (path, r.status)
        conn.request("GET", "/api/state", headers={"Cookie": h["jar"]["c"]})
        r = conn.getresponse()
        assert r.status in (200, 401) and json.loads(r.read())  # a real answer, not the body parsed as a request
    conn.close()


# ---------------------------------------------------------------------------------------------------------- media
def test_media_proxy_serves_ranges_with_a_video_type(hosted, fake):
    h = hosted()
    h["login"]()
    c = fake.head
    path = f"/api/media/{KEY}/fake-story.mp4?ref={c}"
    film = fake.file(f"{KEY}/fake-story.mp4")
    code, hd, raw = h["call"]("GET", path, headers={"Range": "bytes=0-99"})
    assert code == 206 and raw == film[:100] and hd["Content-Type"] == "video/mp4"
    assert hd["Content-Range"] == f"bytes 0-99/{len(film)}" and hd["Accept-Ranges"] == "bytes"
    assert "immutable" in hd["Cache-Control"]
    code, hd, raw = h["call"]("GET", path, headers={"Range": "bytes=1000-"})  # open-ended: one chunk at a time
    assert code == 206 and len(raw) == H.MEDIA_CHUNK and raw == film[1000:1000 + H.MEDIA_CHUNK]
    code, hd, raw = h["call"]("GET", path, headers={"Range": "bytes=-10"})
    assert code == 206 and raw == film[-10:]
    code, hd, _ = h["call"]("GET", path, headers={"Range": f"bytes={len(film) + 5}-"})
    assert code == 416
    code, hd, _ = h["call"]("GET", path)  # no range (a download): straight to GitHub
    assert code == 302 and hd["Location"] == f"{RAW}{c}/{KEY}/fake-story.mp4"
    # Vercel's rewrite form: /api/studio?__p=<path>
    code, hd, raw = h["call"]("GET", f"/api/studio?__p=media/{KEY}/fake-story.mp4&ref={c}", headers={"Range": "bytes=0-9"})
    assert code == 206 and raw == film[:10]
    assert h["json"]("GET", "/api/studio?__p=state")[1]["mode"] == "hosted"
    for bad in (f"/api/media/{KEY}/fake-story.mp4?ref=main", f"/api/media/{KEY}/project.json?ref={c}",
                f"/api/media/{KEY}/../pw_other/x.mp4?ref={c}", f"/api/media/{KEY}/%2E%2E/x.mp4?ref={c}"):
        assert h["call"]("GET", bad, headers={"Range": "bytes=0-9"})[0] == 404, bad


def test_local_preview_serves_the_pages_with_the_site_headers(hosted, monkeypatch, tmp_path):
    h = hosted()
    h["login"]()
    # once paperwing/ui is built: Paperwing's screens at /paperwing/, which / (and the retired /studio/ and /classic/)
    # opens; until then the classic page at / (the local web app's), with the site's headers
    monkeypatch.setattr(H, "UI_DIST", str(tmp_path / "missing"))
    code, hd, raw = h["call"]("GET", "/")
    assert code == 200 and b'id="lbVid"' in raw and h["call"]("GET", "/static/app.js")[0] == 200
    assert hd["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in hd["Content-Security-Policy"]
    assert h["call"]("GET", "/classic/")[1]["Location"] == "/"
    (tmp_path / "paperwing" / "assets").mkdir(parents=True)
    (tmp_path / "paperwing" / "index.html").write_text("<div id=root></div>")
    (tmp_path / "paperwing" / "assets" / "index-abc.js").write_text("console.log(1)")
    (tmp_path / "studio").mkdir()
    (tmp_path / "studio" / "index.html").write_text("<div id=studio></div>")
    monkeypatch.setattr(H, "UI_DIST", str(tmp_path))
    assert h["call"]("GET", "/")[1]["Location"] == "/paperwing/"
    assert h["call"]("GET", "/studio")[1]["Location"] == "/paperwing/"
    assert h["call"]("GET", "/studio/")[1]["Location"] == "/paperwing/"
    assert h["call"]("GET", "/classic")[1]["Location"] == h["call"]("GET", "/classic/x")[1]["Location"] == "/paperwing/"
    assert h["call"]("GET", "/paperwing/")[2] == b"<div id=root></div>"
    code, hd, raw = h["call"]("GET", "/paperwing/assets/index-abc.js")
    assert code == 200 and raw == b"console.log(1)" and hd["Content-Type"].startswith("text/javascript")
    assert h["call"]("GET", "/paperwing/assets/../../../etc/passwd")[0] == 404 and h["call"]("GET", "/nope.js")[0] == 404


# ---------------------------------------------------------------------------------------------------------- packaging
def test_the_function_imports_without_the_heavy_dependencies():
    """The Vercel function bundles api/requirements.txt (requests) only: numpy, skia, opencv and the TTS engines must
    not be needed to import it or to build a payload."""
    code = r"""
import importlib.abc, importlib.util, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split('.')[0] in ('numpy', 'scipy', 'skia', 'cv2', 'PIL', 'soundfile', 'kokoro_onnx', 'sherpa_onnx',
                                  'onnxruntime'):
            raise ImportError('blocked: ' + name)
sys.meta_path.insert(0, Block())
spec = importlib.util.spec_from_file_location('vc_studio', sys.argv[1])
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
from http.server import BaseHTTPRequestHandler
assert issubclass(mod.handler, BaseHTTPRequestHandler) and not hasattr(mod, 'app')
from paperwing.webapp import model
assert model.effective_scene_duration({'narrationDurationSec': 3.2}, False, {}) == 3.35
assert model.target_clip_seconds({'narrationDurationSec': 3.2}, 'auto', 'en') == 5
print('ok')
"""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "api", "studio.py")], capture_output=True,
                         text=True, cwd=ROOT, env=env, timeout=60)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr
    with open(os.path.join(ROOT, "api", "requirements.txt"), encoding="utf-8") as f:
        assert [ln.split(">")[0].strip() for ln in f if ln.strip() and not ln.startswith("#")] == ["requests"]
    with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as f:
        vc = json.load(f)
    assert vc["outputDirectory"] == "paperwing/ui/dist" and vc["buildCommand"] == "bash scripts/build_site.sh"
    excluded = vc["functions"]["api/studio.py"]["excludeFiles"]
    assert "paperwing/ui/**" in excluded  # its node_modules must stay out of the function's bundle
    dests = {r["source"]: r["destination"] for r in vc["rewrites"]}
    assert dests["/api/(.*)"] == "/api/studio?__p=$1" and not [s for s in dests if s.startswith("/classic")]
    moves = {r["source"]: (r["destination"], r["permanent"]) for r in vc["redirects"]}
    assert moves["/"] == ("/paperwing/", False)  # Paperwing's screens are the front door; not permanent, so it can change
    assert moves["/studio/"] == moves["/studio"] == ("/paperwing/", False)  # the unified studio is retired
    assert moves["/classic"] == moves["/classic/"] == moves["/classic/:path*"] == ("/paperwing/", False)  # and this
    with open(os.path.join(ROOT, "scripts", "build_site.sh"), encoding="utf-8") as f:
        assert "dist/classic/" not in f.read()  # not on the site


def test_model_fallbacks_match_the_port(monkeypatch):
    """Without skia the hosted function cannot import cinema.py; model.py's fallbacks must give the same numbers."""
    from paperwing import cinema, measure
    masters = {"t1": "media/master.wav"}
    scenes = [{"oneTakeTrackId": "t1", "oneTakeStartSec": 1.0, "oneTakeEndSec": 4.37},
              {"oneTakeTrackId": "t1", "oneTakeStartSec": 1.0, "oneTakeEndSec": 1.05, "narrationDurationSec": 3.21},
              {"narrationDurationSec": 0.5}, {"motionMode": "ai-video", "videoClipUrl": "c.mp4", "videoDurationSec": 8},
              {"durationSec": 9}, {}, {"narrationText": "One two three four five six seven eight nine ten eleven."}]
    want = [(cinema.get_effective_scene_duration(s, fin, masters),
             measure.compute_target_video_duration_sec(s, "auto", "en"),
             measure.compute_target_video_duration_sec(s, "8s", "en")) for s in scenes for fin in (False, True)]
    monkeypatch.setitem(sys.modules, "paperwing.cinema", None)
    monkeypatch.setitem(sys.modules, "paperwing.measure", None)
    got = [(model.effective_scene_duration(s, fin, masters), model.target_clip_seconds(s, "auto", "en"),
            model.target_clip_seconds(s, "8s", "en")) for s in scenes for fin in (False, True)]
    assert got == want
