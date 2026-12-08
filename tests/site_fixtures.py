"""Fixtures shared by the site's tests: a film and an experiment saved with paperwing.store into tests/gcs_fake.py,
and the site (paperwing/webapp/hosted.py) over them on an ephemeral port."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from paperwing import gcs, store as S
from paperwing.webapp import hosted as H
from tests.gcs_fake import STATIC_TOKEN, FakeGCS

KEY = "pw_tortoise_r3"  # a real manifest (paperwing/runs/pw_tortoise_r3.json) makes this film
PILOT_ART = "/src/assets/images/pilot_kuafu_collage_1795424786895.jpg"
S1, S2 = "custom-1-s-1796000000000-1", "custom-1-s-1796000000000-2"
BUCKET = "proj-paperwing"
SA = "paperwing-store@proj.iam.gserviceaccount.com"
CFG = {"bucket": BUCKET, "serviceAccount": SA, "projectNumber": "1", "pool": "paperwing"}


def jpg(tag: str) -> bytes:
    return b"\xff\xd8\xff\xe0" + tag.encode() + b"\xff\xd9"


def project_files() -> dict:
    """A small film's folder, as `python -m paperwing make` leaves it: {path under KEY/: content}."""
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
    files = {"project.json": json.dumps(project, ensure_ascii=False, indent=1),
             "spend.json": json.dumps(spend),
             "media/sheet-tortoise.jpg": jpg("sheet"),
             "fake-story.mp4": b"\0\0\0\x18ftypmp42" + b"f" * 8192,
             "fake-story.webm": b"\x1aE\xdf\xa3" + b"w" * 4096,
             "master_en.mp4": b"\0\0\0\x18ftypmp42" + b"e" * 4096}  # a manifest "dub": the English film
    for i in (1, 2):
        files[f"media/kf-{i}.jpg"] = jpg(f"kf{i}")
        files[f"media/voice-{i}.wav"] = bytes(range(256)) * 8
        files[f"media/clip-{i}.mp4"] = b"\0\0\0\x18ftypmp42" + bytes([i]) * 5000
    return files


def write_folder(root: str, files: dict) -> str:
    for rel, data in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb" if isinstance(data, bytes) else "w") as f:
            f.write(data)
    return root


def signed(url: str, obj_prefix: str) -> bool:
    """A signed link into the fake bucket, to an object under this prefix."""
    u = urllib.parse.urlsplit(url)
    return (u.netloc == "storage.googleapis.com" and u.path.startswith(f"/{BUCKET}/{obj_prefix}")
            and "X-Goog-Signature=" in u.query)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@pytest.fixture()
def bucket(tmp_path):
    """films/pw_tortoise_r3 v1, and experiments/tortoise-try v1 made from it with a new take of clip 2."""
    fake = FakeGCS(BUCKET, SA)
    st = S.Store(gcs.Bucket(BUCKET, gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake), session=fake),
                 log=lambda *a: None)
    folder = write_folder(str(tmp_path / KEY), project_files())
    st.push(folder, "films", KEY, by="test")
    with open(os.path.join(folder, "media", "clip-2.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 a new take")
    st.push(folder, "experiments", "tortoise-try", by="test", base=st.record("films", KEY), note="new motion prompt")
    return {"fake": fake, "st": st, "folder": folder}


class NoRuns:
    """The Cloud Run job's executions, before any (CloudRun.executions)."""

    def executions(self, limit=50):
        return []


@pytest.fixture()
def studio(bucket, monkeypatch):
    """studio(**env) -> the site over the bucket: {"app", "base", "call", "json", "login", "jar"}."""
    for name in list(os.environ):
        if name.startswith(("STUDIO_", "VERCEL_")) or name == "GEMINI_API_KEY":
            monkeypatch.delenv(name)
    monkeypatch.setattr(H, "FAIL_DELAY", 0)
    servers = []

    def start(cloud=None, **env):
        env = {"STUDIO_REPO": "owner/storyvid", "STUDIO_PASSWORD": "edit-pass", **env}
        app = H.HostedApp(H.Settings(env), store=bucket["st"], cloud=cloud or NoRuns())
        srv = H.make_server(app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        servers.append(srv)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        jar = {}

        def call(method, path, body=None, headers=None, cookie=True):
            data = json.dumps(body).encode() if body is not None else None
            h = {"Origin": base} if method == "POST" else {}
            if data is not None:
                h["Content-Type"] = "application/json"
            if cookie and jar.get("c"):
                h["Cookie"] = jar["c"]
            h.update(headers or {})
            req = urllib.request.Request(base + path, data=data, method=method, headers=h)
            try:
                with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as r:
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


def save_change(h, change) -> tuple[int, dict]:
    """Make a change to the film in Paperwing's screens (kept in its draft), then Save Version."""
    js = h["json"]
    film = next(p for p in js("GET", "/api/ui/projects")[1]["projects"] if p["storyvidFolder"] == KEY)
    change(film)
    sv = film["storyvidStorage"]
    code, out = js("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                            "project": film})
    assert code == 200, out
    return js("POST", "/api/ui/commit", {"key": KEY, "draftGen": out["draftGen"]})


__all__ = ["BUCKET", "CFG", "KEY", "PILOT_ART", "S1", "S2", "NoRedirect", "NoRuns", "bucket", "jpg", "project_files",
           "save_change", "signed", "studio", "write_folder"]
