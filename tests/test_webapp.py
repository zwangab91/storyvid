"""The studio web app (paperwing/webapp), offline: a tiny fake project in a temp folder, the server on an ephemeral port
in a thread, plain HTTP against it. Nothing here calls Gemini; paid runs are only checked to be refused without a key."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from paperwing.webapp import model, server  # noqa: E402

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _jpg(path):
    # a tiny valid JPEG (1x1), enough for serving and snapshot placement
    data = bytes.fromhex(
        "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c"
        "20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100"
        "000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300041105122131410613516107227114"
        "328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a6364656667"
        "68696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5"
        "d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100003f00fbd3ffd9")
    with open(path, "wb") as f:
        f.write(data)


def _mp4(path, seconds=2):
    if HAVE_FFMPEG:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=320x180:rate=12:d={seconds}",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path], check=True)
    else:
        with open(path, "wb") as f:
            f.write(os.urandom(4096))


def make_project(root: str) -> str:
    d = os.path.join(root, "pw_fake_r1")
    os.makedirs(os.path.join(d, "media"))
    _jpg(os.path.join(d, "media", "sheet-hero.jpg"))
    for i in (1, 2):
        _jpg(os.path.join(d, "media", f"kf-{i}.jpg"))
        with open(os.path.join(d, "media", f"voice-{i}.wav"), "wb") as f:
            f.write(bytes(range(256)) * 8)  # 2048 bytes with a known pattern, for range checks
        _mp4(os.path.join(d, "media", f"clip-{i}.mp4"))
    narr = ["A small hero sets out at dawn.", "The hero comes home at dusk."]
    project = {
        "id": "custom-1", "slug": "fake-story", "title": "Fake Story", "nativeTitle": "假故事", "language": "en",
        "isPilot": False, "sourceText": "Once upon a time.", "voiceName": "Kore", "imageQuality": "standard",
        "videoClipDuration": "auto", "captionMode": "bilingual", "musicVolume": 0.28, "useSearchGrounding": True,
        "styleProfile": {"paperTexture": "rich-acrylic", "edgeStyle": "crisp-scissor", "backdropStyle": "archival-cream",
                         "characterBible": "A hero.", "styleNotes": "Paper.",
                         "palette": [{"name": "Red", "hex": "D63A2A", "usage": "cloak"}]},
        "characters": [{"id": "hero", "name": "Hero", "role": "lead", "description": "Small, brave.",
                        "referenceSheetImage": "media/sheet-hero.jpg", "referenceSheetStatus": "ready"}],
        "musicCues": {}, "masterNarrationTracks": {},
        "scenes": [{
            "id": f"custom-1-s-1796000000000-{i}", "index": i, "title": f"Beat {i}", "narrationText": narr[i - 1],
            "translationText": "", "visualPrompt": f"Visual {i}", "motionPrompt": f"Motion {i}",
            "backgroundTone": "daylight-paper", "musicMood": "heroic-warm", "characterIds": ["hero"],
            "referenceMode": "auto", "durationSec": 6, "motionMode": "ai-video",
            "narrationAudio": f"media/voice-{i}.wav", "narrationDurationSec": 3.2, "recordedNarrationText": narr[i - 1],
            "recordedPronunciationGuide": "", "keyframeImage": f"media/kf-{i}.jpg",
            "videoClipUrl": f"media/clip-{i}.mp4", "videoDurationSec": 4, "videoRenderedNarrationText": narr[i - 1],
        } for i in (1, 2)],
    }
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump(project, f, ensure_ascii=False)
    old = time.time() - 600  # media made ten minutes ago, so edits now come after it
    for root_, _, names in os.walk(d):
        for n in names:
            os.utime(os.path.join(root_, n), (old, old))
    return d


@pytest.fixture()
def live(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(server, "FRAME_CACHE", str(tmp_path / "frames"))
    folder = make_project(str(tmp_path / "projects"))
    srv = server.make_server([str(tmp_path / "projects")], "127.0.0.1", 0)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, method=method, headers=dict(headers or {}))
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def js(method, path, body=None):
        code, _, raw = call(method, path, body)
        return code, json.loads(raw.decode() or "null")

    yield {"base": base, "call": call, "json": js, "folder": folder, "srv": srv, "key": "pw_fake_r1"}
    srv.shutdown()
    srv.server_close()


def _project(folder):
    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def test_page_and_list(live):
    code, headers, raw = live["call"]("GET", "/")
    assert code == 200 and b"Paperwing Studio" in raw and "text/html" in headers["Content-Type"]
    assert live["call"]("GET", "/static/app.js")[0] == 200
    assert live["call"]("GET", "/static/app.css")[0] == 200
    code, state = live["json"]("GET", "/api/state")
    assert code == 200 and state["mode"] == "live" and state["hasKey"] is False
    [p] = state["projects"]
    assert p["key"] == "pw_fake_r1" and p["title"] == "Fake Story" and p["beats"] == 2 and p["clips"] == 2


def test_get_project_reports_every_stage(live):
    code, data = live["json"]("GET", "/api/projects/pw_fake_r1")
    assert code == 200 and data["project"]["slug"] == "fake-story"
    d = data["derived"]
    assert [s["voice"]["state"] for s in d["scenes"]] == ["fresh", "fresh"]
    assert [s["keyframe"]["state"] for s in d["scenes"]] == ["fresh", "fresh"]
    assert [s["clip"]["state"] for s in d["scenes"]] == ["fresh", "fresh"]
    assert d["stages"]["voice"] == {"done": 2, "total": 2, "complete": True, "redo": 0, "outdated": 0, "errors": 0}
    assert d["sheets"]["hero"]["state"] == "fresh"
    assert d["stages"]["music"]["done"] == 0 and d["film"]["state"] == "missing"
    assert d["runtime"] > 2.6 + 3.5
    assert live["json"]("GET", "/api/projects/nope")[0] == 404


def test_patch_writes_atomically_with_backup_and_log(live):
    folder = live["folder"]
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [
        {"target": "project", "field": "title", "value": "Fake Story II"},
        {"target": "project", "field": "styleProfile.palette", "value": [{"name": "Sky", "hex": "#4a90d9", "usage": "sky"}]},
        {"target": "project", "field": "castLocked", "value": True},
        {"target": "character", "id": "hero", "field": "description", "value": "Small, brave, red cloak."},
        {"target": "cue", "id": "somber-tense", "field": "prompt", "value": "Low cello."},
    ]})
    assert code == 200 and data["changed"] == 5
    p = _project(folder)
    assert p["title"] == "Fake Story II" and p["castLocked"] is True
    assert p["styleProfile"]["palette"] == [{"name": "Sky", "hex": "#4A90D9", "usage": "sky"}]
    assert p["characters"][0]["description"] == "Small, brave, red cloak."
    assert p["musicCues"]["somber-tense"]["prompt"] == "Low cello."
    with open(os.path.join(folder, "project.json.bak"), encoding="utf-8") as f:
        assert json.load(f)["title"] == "Fake Story"
    with open(os.path.join(folder, "studio.json"), encoding="utf-8") as f:
        edits = json.load(f)["edits"]
    assert [e["field"] for e in edits][:2] == ["title", "styleProfile.palette"] and edits[0]["old"] == "Fake Story"
    assert not [n for n in os.listdir(folder) if n.endswith(".tmp")]
    # the same value again changes nothing
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1",
                              {"changes": [{"target": "project", "field": "title", "value": "Fake Story II"}]})
    assert code == 200 and data["changed"] == 0


@pytest.mark.parametrize("change", [
    {"target": "project", "field": "keyframeImage", "value": "x"},             # not a knob
    {"target": "scene", "id": "custom-1-s-1796000000000-1", "field": "videoClipUrl", "value": "x"},
    {"target": "project", "field": "voiceName", "value": "Nobody"},            # not an allowed value
    {"target": "scene", "id": "custom-1-s-1796000000000-1", "field": "characterIds", "value": ["villain"]},
    {"target": "scene", "id": "missing", "field": "title", "value": "x"},
    {"target": "project", "field": "styleProfile.palette", "value": [{"name": "x", "hex": "red"}]},
    {"target": "project", "field": "useSearchGrounding", "value": "yes"},
])
def test_patch_rejects_anything_but_whitelisted_knobs(live, change):
    before = open(os.path.join(live["folder"], "project.json"), "rb").read()
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [change]})
    assert code == 400 and data["error"]
    assert open(os.path.join(live["folder"], "project.json"), "rb").read() == before


def test_numbers_are_clamped(live):
    sid = "custom-1-s-1796000000000-2"
    code, _ = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [
        {"target": "scene", "id": sid, "field": "durationSec", "value": 40},
        {"target": "project", "field": "musicVolume", "value": 1.7}]})
    p = _project(live["folder"])
    assert code == 200 and p["scenes"][1]["durationSec"] == 15 and p["musicVolume"] == 1.0


def test_staleness_follows_paperwing_and_the_edit_log(live):
    s1, s2 = "custom-1-s-1796000000000-1", "custom-1-s-1796000000000-2"
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [
        {"target": "scene", "id": s1, "field": "narrationText", "value": "A small hero sets out at first light."},
        {"target": "scene", "id": s2, "field": "visualPrompt", "value": "Visual 2, at dusk."}]})
    assert code == 200
    a, b = data["derived"]["scenes"]
    # Paperwing's own freshness rules: the voice and the clip of an edited narration are remade on the next run
    assert a["voice"]["state"] == "redo" and "narration text changed" in a["voice"]["reasons"][0]
    assert a["clip"]["state"] == "redo"
    assert a["keyframe"]["state"] == "fresh"
    # an edited visual prompt keeps its keyframe in Paperwing; the app marks it (and its clip) out of date
    assert b["keyframe"]["state"] == "outdated" and "visualPrompt edited" in b["keyframe"]["reasons"][0]
    assert b["clip"]["state"] == "outdated" and "its keyframe is out of date" in b["clip"]["reasons"]
    assert b["voice"]["state"] == "fresh"
    st = data["derived"]["stages"]
    assert st["voice"]["redo"] == 1 and st["keyframes"]["outdated"] == 1 and st["clips"]["redo"] == 1
    # the sheet: a description edit marks it, and the keyframes that use it
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [
        {"target": "character", "id": "hero", "field": "description", "value": "Taller now."}]})
    d = data["derived"]
    assert d["sheets"]["hero"]["state"] == "outdated"
    assert d["scenes"][0]["keyframe"]["state"] == "outdated"
    assert any("hero's sheet is out of date" in r for r in d["scenes"][0]["keyframe"]["reasons"])
    # editing the narration back makes the voice fresh again, as in Paperwing
    code, data = live["json"]("PATCH", "/api/projects/pw_fake_r1", {"changes": [
        {"target": "scene", "id": s1, "field": "narrationText", "value": "A small hero sets out at dawn."}]})
    assert data["derived"]["scenes"][0]["voice"]["state"] == "fresh"


def test_paperwing_freshness_functions_are_used():
    from paperwing import studio
    p = {"pronunciationGuide": ""}
    s = {"narrationAudio": "media/v.wav", "narrationDurationSec": 14.5, "narrationText": "x", "recordedNarrationText": "x",
         "recordedPronunciationGuide": ""}
    assert studio.is_scene_voice_fresh(p, s) is False
    assert model._voice_fresh(p, s) is False
    s["narrationDurationSec"] = 5
    assert model._voice_fresh(p, s) is True
    assert model._video_fresh({"videoClipUrl": "a", "videoRenderedNarrationText": "y", "narrationText": "x"}) is False


def test_clear_drops_the_reference_and_keeps_the_file(live):
    folder = live["folder"]
    s1 = "custom-1-s-1796000000000-1"
    code, data = live["json"]("POST", "/api/projects/pw_fake_r1/clear", {"asset": "clip", "id": s1})
    assert code == 200
    sc = _project(folder)["scenes"][0]
    assert "videoClipUrl" not in sc and sc["videoStatus"] == "idle" and sc["motionMode"] == "cutout-2d"
    assert os.path.isfile(os.path.join(folder, "media", "clip-1.mp4"))
    assert data["derived"]["scenes"][0]["clip"]["state"] == "missing"
    code, data = live["json"]("POST", "/api/projects/pw_fake_r1/clear", {"asset": "sheet", "id": "hero"})
    assert code == 200 and "referenceSheetImage" not in _project(folder)["characters"][0]
    assert os.path.isfile(os.path.join(folder, "media", "sheet-hero.jpg"))
    assert live["json"]("POST", "/api/projects/pw_fake_r1/clear", {"asset": "project", "id": None})[0] == 400
    with open(os.path.join(folder, "studio.json"), encoding="utf-8") as f:
        assert [e["field"] for e in json.load(f)["edits"]] == ["clear:clip", "clear:sheet"]


def test_range_requests(live):
    call = live["call"]
    path = "/files/pw_fake_r1/media/voice-1.wav"
    code, h, raw = call("GET", path)
    assert code == 200 and len(raw) == 2048 and h["Accept-Ranges"] == "bytes" and h["Content-Type"] == "audio/wav"
    code, h, raw = call("GET", path, headers={"Range": "bytes=10-19"})
    assert code == 206 and raw == bytes(range(10, 20)) and h["Content-Range"] == "bytes 10-19/2048"
    code, h, raw = call("GET", path, headers={"Range": "bytes=2040-"})
    assert code == 206 and raw == bytes(range(248, 256)) and h["Content-Length"] == "8"
    code, h, raw = call("GET", path, headers={"Range": "bytes=-4"})
    assert code == 206 and raw == bytes(range(252, 256))
    code, h, _ = call("GET", path, headers={"Range": "bytes=5000-6000"})
    assert code == 416 and h["Content-Range"] == "bytes */2048"
    code, h, raw = call("HEAD", path)
    assert code == 200 and h["Content-Length"] == "2048" and raw == b""
    # nothing outside the project folder is served
    assert call("GET", "/files/pw_fake_r1/..%2F..%2Fetc%2Fpasswd")[0] == 404
    assert call("GET", "/files/pw_fake_r1/media/../../../../etc/passwd")[0] == 404
    assert call("GET", "/files/pw_fake_r1/project.json")[0] == 200  # inside the folder: fine to read
    assert call("GET", "/pilot/pilot_kuafu_collage_1795424786895.jpg")[0] == 200
    assert call("GET", "/pilot/..%2F..%2F__init__.py")[0] == 404


def test_paid_runs_need_a_key_and_a_cap(live, monkeypatch):
    code, est = live["json"]("POST", "/api/projects/pw_fake_r1/estimate", {"stages": ["videos"], "mode": "smart-complete"})
    assert code == 200 and est["usd"] == 0 and "nothing to make" in est["items"][0]
    live["json"]("POST", "/api/projects/pw_fake_r1/clear", {"asset": "clip", "id": "custom-1-s-1796000000000-2"})
    code, est = live["json"]("POST", "/api/projects/pw_fake_r1/estimate", {"stages": ["videos"]})
    assert code == 200 and est["usd"] > 0 and "1 Omni clip" in est["items"][0]
    code, est = live["json"]("POST", "/api/projects/pw_fake_r1/estimate", {"stages": PIPE, "mode": "fresh-rebuild"})
    assert code == 200 and est["usd"] > 1
    assert live["json"]("POST", "/api/projects/pw_fake_r1/estimate", {"stages": ["paint"]})[0] == 400
    assert live["json"]("POST", "/api/projects/pw_fake_r1/estimate", {"mode": "yolo"})[0] == 400
    code, err = live["json"]("POST", "/api/projects/pw_fake_r1/run", {"stages": ["videos"], "budget_usd": 1})
    assert code == 403 and "GEMINI_API_KEY" in err["error"]
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    code, err = live["json"]("POST", "/api/projects/pw_fake_r1/run", {"stages": ["videos"]})
    assert code == 400 and "spend cap" in err["error"]


PIPE = ["storyboard", "voices", "sheets", "keyframes", "videos", "music"]


def test_edits_wait_while_a_job_runs(live):
    app = live["srv"].app
    release = threading.Event()
    job = app.jobs.start("pw_fake_r1", "test", "Test job", lambda j: (j.log("working"), release.wait(10)) and {})
    try:
        code, err = live["json"]("PATCH", "/api/projects/pw_fake_r1",
                                 {"changes": [{"target": "project", "field": "title", "value": "x"}]})
        assert code == 409
        assert live["json"]("POST", "/api/projects/pw_fake_r1/clear", {"asset": "clip", "id": "x"})[0] == 409
        code, view = live["json"]("GET", f"/api/jobs/{job.id}?since=0")
        assert code == 200 and view["status"] == "running" and view["lines"] == ["working"]
        assert live["json"]("GET", "/api/projects/pw_fake_r1")[1]["job"]["id"] == job.id
    finally:
        release.set()
    for _ in range(100):
        if job.status != "running":
            break
        time.sleep(0.02)
    assert job.status == "done"
    assert live["json"]("PATCH", "/api/projects/pw_fake_r1",
                        {"changes": [{"target": "project", "field": "title", "value": "x"}]})[0] == 200


@pytest.mark.skipif(not HAVE_FFMPEG, reason="needs ffmpeg")
def test_other_sites_cannot_edit_or_spend(live, monkeypatch):
    """A page on another site can send a "simple" cross-origin POST without a preflight. The server refuses any
    write that is not JSON, comes from another Origin, or names a Host other than loopback (DNS rebinding)."""
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    path = f"/api/projects/{live['key']}"
    before = _project(live["folder"])

    def raw(method, url, data, headers):
        req = urllib.request.Request(live["base"] + url, data=data, method=method)
        for k, v in headers.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    body = json.dumps({"changes": [{"path": "title", "value": "Hijacked"}]}).encode()
    run = json.dumps({"stages": ["music"], "budget_usd": 5, "minutes": 5}).encode()
    assert raw("PATCH", path, body, {"Content-Type": "text/plain"}) == 403
    assert raw("POST", path + "/run", run, {"Content-Type": "text/plain"}) == 403
    assert raw("POST", path + "/run", run, {"Content-Type": "application/json", "Origin": "https://evil.example"}) == 403
    assert raw("PATCH", path, body, {"Content-Type": "application/json", "Host": "evil.example:8765"}) == 403
    assert _project(live["folder"]) == before and not live["srv"].app.jobs.running_for(live["key"])
    # The page itself (same origin, JSON) still works.
    port = live["srv"].server_address[1]
    assert raw("POST", path + "/estimate", json.dumps({"stages": ["music"]}).encode(),
               {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"}) == 200


def test_clip_frames(live):
    code, h, raw = live["call"]("GET", "/api/frame/pw_fake_r1?src=media/clip-1.mp4&pct=65")
    assert code == 200 and h["Content-Type"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
    assert live["call"]("GET", "/api/frame/pw_fake_r1?src=media/nope.mp4&pct=65")[0] == 404


def test_manifests_for_round_folders():
    ms = server.manifests_for("pw_kuafu_r2")
    names = [m["name"] for m in ms]
    assert names[0] == "pw_kuafu_r3" and "pw_kuafu" in names and not any(m["continues"] for m in ms)
    assert ms[0]["dispatch"].startswith("gh workflow run assets.yml --ref ")
    assert "-f manifest=paperwing/runs/pw_kuafu_r3.json -f max_images=12 -f dry_run=false" in ms[0]["dispatch"]
    assert server.manifests_for("pw_kuafu")[0]["continues"] is True
    assert server.manifests_for("no_such_story") == []


@pytest.mark.skipif(not HAVE_FFMPEG, reason="needs ffmpeg")
def test_snapshot_build(tmp_path, monkeypatch):
    from paperwing.webapp import snapshot
    monkeypatch.setattr(snapshot, "CACHE", str(tmp_path / "cache"))
    folder = make_project(str(tmp_path / "projects"))
    with open(os.path.join(folder, "fake-story.mp4"), "wb") as f:
        f.write(open(os.path.join(folder, "media", "clip-1.mp4"), "rb").read())
    with open(os.path.join(folder, "fake-story.webm"), "wb") as f:
        f.write(b"webm")
    out = tmp_path / "snap"
    res = snapshot.build([str(tmp_path / "projects")], str(out), log=lambda *a: None)
    html = (out / "index.html").read_text(encoding="utf-8")
    assert '<script src="data.js"></script>' in html and (out / "static" / "app.js").is_file()
    raw = (out / "data.js").read_text(encoding="utf-8")
    data = json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))
    assert data["state"]["readOnly"] is True and data["state"]["projects"][0]["key"] == "pw_fake_r1"
    media = data["media"]["pw_fake_r1"]
    assert media["media/clip-1.mp4"] == "p/pw_fake_r1/media/clip-1.mp4" and (out / media["media/kf-2.jpg"]).is_file()
    assert media["fake-story.mp4"] == "p/pw_fake_r1/fake-story.mp4" and "fake-story.webm" not in media
    assert [f["file"] for f in data["projects"]["pw_fake_r1"]["derived"]["films"]] == ["fake-story.mp4"]
    frames = data["frames"]["pw_fake_r1"]["media/clip-2.mp4"]
    assert sorted(int(k) for k in frames) == [0, 35, 65, 97] and all((out / v).is_file() for v in frames.values())
    assert set(data["estimates"]["pw_fake_r1"]) == {"smart-complete", "fresh-rebuild"}
    assert res["files"] > 10
    # a video over the size cap is re-encoded to fit
    big = tmp_path / "big.mp4"
    shutil.copy(os.path.join(folder, "media", "clip-1.mp4"), big)
    how = snapshot._video(str(big), str(tmp_path / "small.mp4"), fit_mb=os.path.getsize(big) / 1048576 * 0.9,
                          video_kbps=0, log=lambda *a: None)
    assert how.startswith("re-encoded") and (tmp_path / "small.mp4").is_file()


def test_paid_run_goes_through_the_port_with_a_cap(live, monkeypatch):
    """A run from the page, against the fake Gemini: the music stage makes the cues and logs the spend."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from paperwing_fake import FakeGemini
    from paperwing.genai import Client
    from paperwing.webapp import jobs
    fake = FakeGemini()
    monkeypatch.setattr(jobs, "CLIENT_FACTORY", lambda ledger, log: Client(api_key="test", ledger=ledger, session=fake,
                                                                          log=log))
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    code, job = live["json"]("POST", "/api/projects/pw_fake_r1/run",
                             {"stages": ["music"], "mode": "smart-complete", "budget_usd": 1.0, "minutes": 5})
    assert code == 202 and job["status"] == "running" and job["label"] == "Run: music"
    for _ in range(300):
        code, view = live["json"]("GET", f"/api/jobs/{job['id']}?since=0")
        if view["status"] != "running":
            break
        time.sleep(0.05)
    assert view["status"] == "done", view["lines"]
    assert view["result"]["spent_usd"] > 0 and any("spent" in line for line in view["lines"])
    code, data = live["json"]("GET", "/api/projects/pw_fake_r1")
    assert data["derived"]["cues"]["heroic-warm"]["state"] == "fresh" and data["derived"]["spend"]["calls"] >= 1
    with open(os.path.join(live["folder"], "spend.json"), encoding="utf-8") as f:
        assert json.load(f)["calls"]
