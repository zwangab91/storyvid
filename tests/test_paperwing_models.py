"""Other models for a run's pictures and clips (both deviations, off unless a manifest sets them): "image_model" (Nano
Banana 3 for the sheets and keyframes), "clip_model" (another video model through fal.ai, paperwing/fal.py), and
PAPERWING_REMAKE, which makes a film's sheets, keyframes (or other assets) again. Offline, against
tests/paperwing_fake.py and a fake fal.ai."""
import base64
import json
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini, Resp, mp4  # noqa: E402
from paperwing import cinema, cloudrun as C, fal as F, manifest as M, pipeline as P  # noqa: E402
from paperwing.genai import Client, Ledger  # noqa: E402

FalClient = F.Fal  # the real client, over a fake session (the fixtures replace F.Fal for manifest runs)
from paperwing.measure import compute_target_video_duration_sec  # noqa: E402


def quiet(*a, **k):
    pass


def png(n: int) -> bytes:
    """A small PNG of its own colour for picture n."""
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (64, 36), ((n * 37) % 256, (n * 91) % 256, (n * 53) % 256)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def gem(monkeypatch):
    fake = FakeGemini(long_first_beat=False)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    fake.exported = []
    monkeypatch.setattr(cinema, "export_story_film",
                        lambda d, webm, mp4, log: fake.exported.append(os.path.basename(webm)))
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_BEATS", "PAPERWING_RETAKE", "PAPERWING_REMAKE",
                "PAPERWING_CLIPS", "PAPERWING_PARALLEL", "PAPERWING_REVIEW", "FAL_KEY"):
        monkeypatch.delenv(var, raising=False)
    return fake


def manifest(tmp_path, name="pw_test", **kw) -> str:
    m = {"kind": "paperwing", "pilot": "pilot-kuafu", "budget_usd": 60, "minutes": 60, **kw}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({k: v for k, v in m.items() if v is not None}), encoding="utf-8")
    return str(path)


def project(out) -> dict:
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def picture(out, ref):
    """A keyframe's bytes (a pilot's own pictures are named by their path in Paperwing's app)."""
    path = os.path.join(out, ref)
    return open(path, "rb").read() if os.path.isfile(path) else ref


def image_calls(calls):
    return [c for c in calls if "banana" in (c[0] or "") or "image" in (c[0] or "")]


def clip_calls(calls):
    return [c for c in calls if c[1].endswith("/interactions")]


# --------------------------------------------------------------------------- image_model and PAPERWING_REMAKE

def test_remake_redraws_a_films_pictures_with_the_image_model_and_keeps_its_clips(tmp_path, gem, monkeypatch):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)  # the film, made as Paperwing makes it
    assert {c[0] for c in image_calls(gem.calls)} == {"gemini-nano-banana-2.1"}
    before = project(out)
    pictures = {s["index"]: picture(out, s["keyframeImage"]) for s in before["scenes"]}
    n = len(gem.calls)
    nb3 = manifest(tmp_path, "pw_nb3", image_model="gemini-nano-banana-3", export=False)
    monkeypatch.setenv("PAPERWING_STAGES", "sheets keyframes")
    monkeypatch.setenv("PAPERWING_REMAKE", "keyframes sheets")
    sheets = len(before.get("characters") or []) or 1
    est = M.run(nb3, out, dry_run=True, log=quiet)
    assert est["estimated_usd"] == round((sheets + len(before["scenes"])) * M.IMAGE_USD, 2)
    assert project(out) == before and len(gem.calls) == n  # a dry run changes nothing
    r = M.run(nb3, out, log=quiet)
    new = gem.calls[n:]
    drawn = image_calls(new)
    assert {c[0] for c in drawn} == {"gemini-nano-banana-3"} and len(drawn) == sheets + len(before["scenes"])
    assert all(c[2]["generationConfig"]["imageConfig"] == {"aspectRatio": "16:9", "imageSize": "1K"} for c in drawn)
    assert not clip_calls(new) and r["spent_usd"] > 0 and not r["stopped"]
    after = project(out)
    for a, b in zip(before["scenes"], after["scenes"]):
        assert picture(out, b["keyframeImage"]) != pictures[a["index"]]
        assert b["keyframeStatus"] == "ready"
        assert {k: v for k, v in a.items() if k.startswith("video")} == \
            {k: v for k, v in b.items() if k.startswith("video")}  # the clips are the film's own
    spend = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))
    assert spend["by_model"]["gemini-nano-banana-3"] > 0
    # it applies to the run it is given to: without it, a re-run makes nothing again
    monkeypatch.delenv("PAPERWING_REMAKE")
    m = len(gem.calls)
    M.run(nb3, out, log=quiet)
    assert len(gem.calls) == m


def test_remake_is_refused_where_it_cannot_mean_what_it_says(tmp_path, gem, monkeypatch):
    out = str(tmp_path / "out")
    mf = manifest(tmp_path)
    monkeypatch.setenv("PAPERWING_REMAKE", "keyframes")
    with pytest.raises(M.ManifestError, match="no film yet"):
        M.run(mf, out, log=quiet)
    monkeypatch.delenv("PAPERWING_REMAKE")
    M.run(mf, out, log=quiet)
    n = len(gem.calls)
    monkeypatch.setenv("PAPERWING_REMAKE", "keyframes clips")
    monkeypatch.setenv("PAPERWING_STAGES", "keyframes")
    with pytest.raises(M.ManifestError, match="clips need the stage videos"):
        M.run(mf, out, log=quiet)
    monkeypatch.delenv("PAPERWING_STAGES")
    monkeypatch.setenv("PAPERWING_REMAKE", "pictures")
    with pytest.raises(M.ManifestError, match="not something a run makes again"):
        M.run(mf, out, log=quiet)
    with pytest.raises(M.ManifestError, match="fresh rebuild"):
        M.check_remake(("keyframes",), "fresh-rebuild")
    assert len(gem.calls) == n
    assert M.remake_from_env({"PAPERWING_REMAKE": "keyframes, sheets"}) == ("sheets", "keyframes")
    assert M.remake_from_env({}) is None
    for bad in ({"image_model": "gemini-nano-banana-9"}, {"clip_model": "veo-9"}):
        with pytest.raises(M.ManifestError):
            M.load(manifest(tmp_path, "bad", **bad))


def test_the_image_model_is_paperwings_unless_a_run_names_another():
    assert P._image_model("high") == "gemini-nano-banana-2.1"
    assert P._image_model("standard") == "gemini-3.1-flash-lite-image"
    assert P._image_model("standard", "gemini-nano-banana-3") == "gemini-nano-banana-3"
    assert P._image_config("gemini-3.1-flash-lite-image") == {"imageConfig": {"aspectRatio": "16:9"}}


# --------------------------------------------------------------------------- clip_model through fal.ai

class FakeFal:
    """fal.ai's storage and queue. `fail`: answer the request's status with an error. `upload_status`: the upload's."""

    def __init__(self, fail=None, upload_status=200, error="content checker refused it"):
        self.calls = []
        self.fail = fail
        self.error = error
        self.upload_status = upload_status
        self.polls = {}
        self.lock = threading.Lock()

    def post(self, url, json=None, headers=None, timeout=None):
        with self.lock:
            self.calls.append(("POST", url, json, headers))
            n = len(self.calls)
        assert headers["Authorization"] == "Key fal-test"
        if url.startswith(F.REST + "/storage/upload/initiate"):
            if self.upload_status != 200:
                return Resp({"detail": "no"}, status=self.upload_status)
            return Resp({"upload_url": f"https://upload.example/{n}", "file_url": f"https://files.example/{n}/{json['file_name']}"})
        assert url.startswith(F.QUEUE + "/")
        rid = f"req-{n}"
        base = f"{F.QUEUE}/owner/app/requests/{rid}"
        return Resp({"request_id": rid, "status_url": base + "/status", "response_url": base, "queue_position": 0})

    def put(self, url, data=None, headers=None, timeout=None):
        self.calls.append(("PUT", url, len(data or b""), headers))
        return Resp({}, status=200)

    def get(self, url, headers=None, timeout=None):
        self.calls.append(("GET", url, None, headers))
        if url.startswith("https://media.example/img-"):
            return Resp(content=png(int(url.rsplit("-", 1)[1].split(".")[0])), ctype="image/png")
        if url.startswith("https://media.example/"):
            secs = int(url.rsplit("-", 1)[1].split(".")[0])
            return Resp(content=mp4(secs), ctype="video/mp4")
        rid = url.split("/requests/")[1].split("/")[0]
        submitted = next(c for c in self.calls if c[0] == "POST" and c[1].startswith(F.QUEUE)
                         and f"req-{self.calls.index(c) + 1}" == rid)
        if url.endswith("/status"):
            k = self.polls[rid] = self.polls.get(rid, 0) + 1
            if k == 1:
                return Resp({"status": "IN_QUEUE", "queue_position": 1})
            if self.fail and self.fail(submitted[2]):
                return Resp({"status": "COMPLETED", "error": self.error, "error_type": "content"})
            return Resp({"status": "COMPLETED", "metrics": {"inference_time": 40}})
        if "duration" not in submitted[2]:  # a picture
            return Resp({"images": [{"url": f"https://media.example/img-{self.calls.index(submitted) + 1}.png"}]})
        secs = int(submitted[2]["duration"])
        return Resp({"video": {"url": f"https://media.example/clip-{secs}.mp4", "content_type": "video/mp4"}})

    def submits(self):
        return [c for c in self.calls if c[0] == "POST" and c[1].startswith(F.QUEUE)]


@pytest.fixture
def fal(monkeypatch):
    fake = FakeFal()
    monkeypatch.setattr(F, "Fal", lambda log=print: FalClient(key="fal-test", session=fake, log=log,
                                                                     sleep=lambda s: None))
    return fake


def test_a_clip_model_makes_the_retaken_clips_through_fal_with_paperwings_inputs(tmp_path, gem, fal, monkeypatch):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    before = project(out)
    n = len(gem.calls)
    kling = manifest(tmp_path, "pw_kling", clip_model="kling-3.0")
    monkeypatch.setenv("PAPERWING_RETAKE", "2 3")
    # a dry run needs no key, and prices the clips at the model's list price
    est = M.run(kling, out, dry_run=True, log=quiet)["estimated_usd"]
    secs = {s["index"]: compute_target_video_duration_sec(s, "auto", before["language"])
            for s in before["scenes"] if s["index"] in (2, 3)}
    assert est == round(sum(secs.values()) * F.MODELS["kling-3.0"]["usd_per_sec"], 2)
    with pytest.raises(M.ManifestError, match="FAL_KEY is not set"):  # before paying for anything
        M.run(kling, out, log=quiet)
    assert len(gem.calls) == n and project(out) == before
    monkeypatch.setenv("FAL_KEY", "fal-test")
    r = M.run(kling, out, log=quiet)
    assert not clip_calls(gem.calls[n:]) and len(gem.calls) == n  # nothing went to Omni
    subs = fal.submits()
    assert [s[1] for s in subs] == [f"{F.QUEUE}/fal-ai/kling-video/v3/pro/image-to-video"] * 2
    after = project(out)
    by = {s["index"]: s for s in after["scenes"]}
    for (_, _, args, _), beat in zip(subs, (2, 3)):
        assert args["start_image_url"].startswith("https://files.example/") and args["generate_audio"] is False
        assert args["duration"] == str(secs[beat])
        tagged = [c for c in before.get("characters") or [] if c["id"] in (by[beat].get("characterIds") or [])
                  and c.get("referenceSheetImage")]
        assert len(args.get("elements") or []) == len(tagged)
        if tagged:  # the sheets go as Kling's elements, and the text names them as Kling does
            assert '@Element1: model sheet of "' in args["prompt"] and "Image 2" not in args["prompt"]
        assert len(args["prompt"]) <= 2500  # Kling's limit: the compact form of Paperwing's text
        assert by[beat]["videoInteractionId"].startswith("fal:req-") and by[beat]["videoStatus"] == "ready"
    assert any(args.get("elements") for _, _, args, _ in subs)  # the pilot's Kuafu is tagged and has a sheet
    spend = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))
    recs = [c for c in spend["calls"] if c["model"] == "fal:kling-3.0"]
    assert [c["usd"] for c in recs] == [round(secs[b] * 0.112, 4) for b in (2, 3)]
    assert r["spent_usd"] == pytest.approx(sum(c["usd"] for c in recs), abs=1e-3)
    assert len(gem.exported) >= 2  # the film is rendered again with the new clips


def test_a_clip_fal_refuses_is_marked_and_the_run_goes_on(tmp_path, gem, monkeypatch):
    fake = FakeFal(fail=lambda args: args["duration"] and True, upload_status=500)
    monkeypatch.setattr(F, "Fal", lambda log=print: FalClient(key="fal-test", session=fake, log=log,
                                                                     sleep=lambda s: None))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    monkeypatch.setenv("FAL_KEY", "fal-test")
    monkeypatch.setenv("PAPERWING_RETAKE", "2")
    r = M.run(manifest(tmp_path, "pw_wan", clip_model="wan-3.0"), out, log=quiet)
    (_, _, args, _), = fake.submits()
    assert args["start_image_url"].startswith("data:image/")  # the upload failed: the image goes in the request
    assert args["resolution"] == "720p" and args["audio"] is False and isinstance(args["duration"], int)
    assert "elements" not in args and "IMAGE ROLES" not in args["prompt"]  # Wan takes no sheets beside the frame
    beat = next(s for s in project(out)["scenes"] if s["index"] == 2)
    assert beat["videoStatus"] == "error" and "content checker" in beat["videoError"]
    spend = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))
    rec = next(c for c in spend["calls"] if c["model"] == "fal:wan-3.0")
    assert rec["failed"] and rec["usd"] > 0  # fal does not say a failed request is free: it stays counted
    assert r["spent_usd"] > 0


def test_every_fal_model_is_asked_within_what_it_takes():
    for name, m in F.MODELS.items():
        lo, hi = m["seconds"]
        for asked in (2, 8, 13, 40):
            s = F.seconds_for(name, asked)
            assert lo <= s <= hi
            args = F.request_for(name, "https://f/k.jpg", "text", s, ["https://f/s.jpg"])
            assert args[m["frame"]] == "https://f/k.jpg" and args["duration"] == (str(s) if m["duration"] == "text" else s)
            assert ("elements" in args) == (m.get("sheets") == "elements")


def test_the_omni_clip_text_is_paperwings():
    """pipeline.clip_prompt with Paperwing's labels is the text the Omni request sends (the parity check compares the
    whole request with Paperwing's); another model's labels change only the names of the sheets."""
    refs = [{"name": "Kuafu", "description": "a giant"}]
    omni = P.clip_prompt("runs", 9, "v", "narr", "trans", "zh", refs, ["Kuafu"])
    assert "- Image 2: Character Model Reference Sheet for \"Kuafu\"" in omni and "sheet of Image 2+." in omni
    kling = P.clip_prompt("runs", 9, "v", "narr", "trans", "zh", refs, ["Kuafu"], label=lambda n: f"@Element{n - 1}",
                          rest="the @Element sheets")
    assert kling.replace("@Element1", "Image 2").replace("the @Element sheets", "Image 2+") == omni
    assert "IMAGE ROLES" not in P.clip_prompt("runs", 9, "v", "narr", "trans", "zh", refs, [])


def test_a_model_with_a_prompt_limit_gets_paperwings_text_in_its_compact_form(tmp_path):
    """Kling 3.0 refuses more than 2,500 characters (a 422 its schema does not mention); Paperwing's clip text for a
    beat with a described character runs to about 3,500. The scene's own words go whole, the fixed rules shortly."""
    refs = [{"name": "Kuafu", "description": "A towering giant with terracotta paper skin. " * 12, "image": None}]
    motion = "Start: Kuafu stands. Middle: the snakes weave. End: he nods."
    narr = "Two yellow snakes hung from Kuafu's ears. " * 6
    full = P.clip_prompt(motion, 10, "v", narr, None, "en", refs, ["Kuafu"], label=lambda n: f"@Element{n - 1}",
                         rest="the @Element sheets")
    assert len(full) > 2500
    led = Ledger(str(tmp_path / "spend.json"), budget_usd=10)
    fake = FakeFal()
    f = FalClient(key="fal-test", session=fake, log=quiet, sleep=lambda s: None)
    kf = "data:image/png;base64," + base64.b64encode(png(1)).decode()
    sheet = "data:image/png;base64," + base64.b64encode(png(2)).decode()
    F.generate_scene_video(led, f, "kling-3.0", kf, motion, 10, {}, visual_prompt="v", narration_text=narr,
                           character_references=[{**refs[0], "image": sheet}])
    sent = fake.submits()[0][2]["prompt"]
    assert len(sent) <= 2500 and motion in sent and narr.strip() in sent and refs[0]["description"].strip() in sent
    assert '@Element1: model sheet of "Kuafu"' in sent and "Image 2" not in sent
    rec = json.load(open(tmp_path / "spend.json", encoding="utf-8"))["calls"][0]
    assert rec["prompt"] == f"compact: {len(sent)} of Paperwing's {len(full)} characters"
    # a model without a limit gets Paperwing's text as it is
    F.generate_scene_video(led, f, "minimax-h3", kf, motion, 10, {}, visual_prompt="v", narration_text=narr,
                           character_references=refs)
    assert fake.submits()[1][2]["prompt"] == P.clip_prompt(motion, 10, "v", narr, None, "en", refs, [])
    # however long the scene's words, the text fits, and the choreography stays whole
    huge = [{"name": n, "description": "painted paper " * 200} for n in ("Kuafu", "Sun", "Crow", "River")]
    for zh in (False, True):
        t = F.compact_clip_prompt(2500, motion, 12, "v", "beat " * 600, "节拍" * 600 if zh else None,
                                  "zh" if zh else "en", huge, ["Kuafu", "Sun"])
        assert len(t) <= 2500 and motion in t and all(f"- {r['name']}: painted" in t for r in huge)


def test_the_workflow_passes_remake_to_the_run():
    env = {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "EXPERIMENT": "x"}
    assert C.check_inputs(C.workflow_inputs({**env, "REMAKE": "keyframes, sheets"}))["PAPERWING_REMAKE"] == \
        "sheets keyframes"
    assert C.check_inputs(env)["PAPERWING_REMAKE"] == ""
    with pytest.raises(ValueError, match="not something a run makes again"):
        C.check_inputs({**env, "PAPERWING_REMAKE": "pictures"})
    with pytest.raises(ValueError, match="review only"):
        C.check_inputs({**env, "PAPERWING_REMAKE": "keyframes", "PAPERWING_REVIEW": "only"})
    assert C.REMAKE == M.A.REMAKE


def test_a_fal_clip_is_counted_against_the_budget_before_it_is_asked(tmp_path):
    led = Ledger(str(tmp_path / "spend.json"), budget_usd=0.5)
    fake = FakeFal()
    f = FalClient(key="fal-test", session=fake, log=quiet, sleep=lambda s: None)
    kf = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake").decode()
    with pytest.raises(M.StopRun):
        F.generate_scene_video(led, f, "seedance-2.5", kf, "runs", 9, {})  # 9 s x $0.473 > $0.50
    assert not fake.calls and led.total == 0


# --------------------------------------------------------------------------- image_model through fal.ai

def test_a_fal_image_model_draws_the_films_pictures_from_paperwings_own_requests(tmp_path, gem, fal, monkeypatch):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    before = project(out)
    sheets = len(before.get("characters") or []) or 1
    pictures = {s["index"]: picture(out, s["keyframeImage"]) for s in before["scenes"]}
    n = len(gem.calls)
    flux = manifest(tmp_path, "pw_flux", image_model="fal:flux-3.1", export=False)
    monkeypatch.setenv("PAPERWING_STAGES", "sheets keyframes")
    monkeypatch.setenv("PAPERWING_REMAKE", "sheets keyframes")
    est = M.run(flux, out, dry_run=True, log=quiet)["estimated_usd"]  # a dry run needs no key
    assert est == round((sheets + len(before["scenes"])) * F.image_usd("flux-3.1", 2), 2)
    with pytest.raises(M.ManifestError, match='"image_model": fal:flux-3.1 is asked through fal.ai'):
        M.run(flux, out, log=quiet)
    assert project(out) == before and len(gem.calls) == n
    monkeypatch.setenv("FAL_KEY", "fal-test")
    r = M.run(flux, out, log=quiet)
    assert not image_calls(gem.calls[n:])  # no picture went to Gemini (its other calls still do)
    subs = fal.submits()
    assert len(subs) == sheets + len(before["scenes"])
    assert all(a["aspect_ratio"] == "16:9" and a["resolution"] == "1k" and a["enable_prompt_expansion"] is False
               for _, _, a, _ in subs)
    edits = [a for _, u, a, _ in subs if u.endswith("/blackforestlabs/flux-3.1/edit-image")]
    assert edits and all(a["image_urls"] and all(x.startswith("https://files.example/") for x in a["image_urls"])
                         for a in edits)
    assert all("image_urls" not in a for _, u, a, _ in subs if u.endswith("/text-to-image"))
    after = project(out)
    for a, b in zip(before["scenes"], after["scenes"]):
        assert b["keyframeStatus"] == "ready" and picture(out, b["keyframeImage"]) != pictures[a["index"]]
        assert any(f"Scene composition: {b['visualPrompt']}" in x["prompt"] for x in edits + [s[2] for s in subs])
        assert {k: v for k, v in a.items() if k.startswith("video")} == \
            {k: v for k, v in b.items() if k.startswith("video")}
    spend = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))
    recs = [c for c in spend["calls"] if c["model"] == "fal:flux-3.1"]
    assert len(recs) == len(subs) and all(c["usd"] == 0.03 and c["request_id"].startswith("req-") for c in recs)
    assert r["spent_usd"] >= 0.03 * len(subs)


def test_a_see_through_picture_is_laid_on_white():
    import io
    from PIL import Image
    im = Image.new("RGBA", (64, 36), (0, 0, 0, 0))
    im.paste((200, 30, 20, 255), (0, 0, 32, 36))
    im.paste((0, 0, 0, 128), (32, 0, 48, 36))
    png = io.BytesIO()
    im.save(png, "PNG")
    out = Image.open(io.BytesIO(F.on_white(png.getvalue())))
    assert out.mode == "RGB" and out.size == (64, 36)
    assert out.getpixel((5, 5)) == (200, 30, 20) and out.getpixel((60, 5)) == (255, 255, 255)
    assert all(abs(v - 127) < 4 for v in out.getpixel((40, 5)))
    plain = io.BytesIO()
    im.convert("RGB").save(plain, "PNG")
    assert F.on_white(plain.getvalue()) == plain.getvalue() and F.on_white(b"\xff\xd8jpeg") == b"\xff\xd8jpeg"
    broken = png.getvalue()[:40]
    assert F.on_white(broken) == broken


def test_a_fal_picture_that_fails_is_asked_for_once(tmp_path):
    fake = FakeFal(fail=lambda args: True, error="model not found")
    led = Ledger(str(tmp_path / "spend.json"))
    ai = Client(api_key="test", session=FakeGemini(), ledger=led)
    router = F.ImageRouter(ai, FalClient(key="fal-test", session=fake, log=quiet, sleep=lambda s: None))
    with pytest.raises(F.FalError, match="not found"):  # pipeline._api asks again on "v1" after "not found"
        P.generate_scene_keyframe(router, "T", "Scene", "a hill", "daylight-paper", {}, "high", reference_mode="style-only",
                                  image_model="fal:seedream-5.5")
    assert len(fake.submits()) == 1  # ...which is not sent to fal again
    rec, = [c for c in led.records if c["model"] == "fal:seedream-5.5"]
    assert rec["failed"] and rec["usd"] == F.image_usd("seedream-5.5", 0)


def test_every_fal_image_model_is_asked_as_its_schema_says():
    for name, m in F.IMAGE_MODELS.items():
        endpoint, args = F.image_request(name, "p", [f"u{i}" for i in range(12)])
        assert endpoint == m["edit"] and len(args["image_urls"]) == min(12, m["max_refs"]) and args["prompt"] == "p"
        endpoint, args = F.image_request(name, "p", [])
        assert endpoint == m["t2i"] and "image_urls" not in args
        assert F.image_usd(name, 2) == round(m["usd"] + 2 * m["usd_per_ref"], 4)
        assert M.image_model_from({"image_model": f"fal:{name}"}) == f"fal:{name}"
    with pytest.raises(M.ManifestError):
        M.image_model_from({"image_model": "flux-3.1"})  # a fal model is named with fal:


# --------------------------------------------------------------------------- heroic, native and takes (deviations)

MOTION = "Start: Kuafu kneels above the river. Middle: He drinks it dry. End: He rises, clutching his chest."


def test_heroic_adds_one_paragraph_to_paperwings_clip_text_and_its_compact_form():
    refs = [{"name": "Kuafu", "description": "a giant"}]
    plain = P.clip_prompt(MOTION, 9, "v", "narr", "trans", "zh", refs, ["Kuafu"])
    big = P.clip_prompt(MOTION, 9, "v", "narr", "trans", "zh", refs, ["Kuafu"], heroic=True)
    assert P.HEROIC_RULE not in plain and big.replace("\n" + P.HEROIC_RULE, "") == plain
    assert P.clip_prompt(MOTION, 9, "v", "narr", "trans", "zh", refs, ["Kuafu"], heroic=False) == plain
    small = F.compact_clip_prompt(2500, MOTION, 9, "v", "narr " * 300, None, "en", refs, ["Kuafu"])
    loud = F.compact_clip_prompt(2500, MOTION, 9, "v", "narr " * 300, None, "en", refs, ["Kuafu"], heroic=True)
    assert "Play it BIG" in loud and "Play it BIG" not in small and len(loud) <= 2500


def test_native_writes_the_beat_as_a_timed_shot_for_models_like_seedance(tmp_path):
    refs = [{"name": "Kuafu", "description": "A towering giant."}]
    t = F.native_clip_prompt(MOTION, 12, "v", "他喝干了河", "He drank the river dry.", "zh", refs)
    lines = t.split("\n")
    assert lines[0].startswith("Use the first frame as the exact opening frame of one continuous 12-second shot")
    assert ["Timeline:", "0-3 seconds: Kuafu kneels above the river.", "3-9 seconds: He drinks it dry.",
            "9-12 seconds: He rises, clutching his chest."] == lines[lines.index("Timeline:"):lines.index("Timeline:") + 4]
    assert "Camera: static, locked-off shot" in t and "Kuafu: A towering giant." in lines
    assert 'Story moment, told only in pictures: "He drank the river dry."' in lines  # a Chinese film: the English
    assert "IMAGE ROLES" not in t and "References:" not in t and lines[-1].startswith("No cuts, no zoom")
    assert "Performance:" not in t and not t.endswith("frozen acting.")
    big = F.native_clip_prompt(MOTION, 12, "v", "n", None, "en", refs, ["Kuafu"], heroic=True)
    assert "Kuafu moves with the scale and power of their legend" in big and big.endswith("No small, timid or frozen acting.")
    assert "9-12 seconds: He rises, clutching his chest." in big.split("\n")
    assert "References: Image 2 is Kuafu's model sheet" in big
    pan = F.native_clip_prompt("The camera pans as Kuafu runs.", 8, "v", "n", None, "en", [])
    assert "Action: The camera pans as Kuafu runs." in pan and "Camera: follow" in pan and "no zoom" not in pan
    # sent as it is to the model, and recorded as native
    led = Ledger(str(tmp_path / "spend.json"), budget_usd=20)
    fake = FakeFal()
    f = FalClient(key="fal-test", session=fake, log=quiet, sleep=lambda s: None)
    kf = "data:image/png;base64," + base64.b64encode(png(1)).decode()
    F.generate_scene_video(led, f, "seedance-2.5", kf, MOTION, 10, {}, visual_prompt="v", narration_text="n",
                           character_references=refs, native=True, heroic=True)
    (_, url, args, _), = fake.submits()
    assert url.endswith(F.MODELS["seedance-2.5"]["endpoint"])
    assert args["prompt"] == F.native_clip_prompt(MOTION, 10, "v", "n", None, "en", refs, [], heroic=True)
    rec = json.load(open(tmp_path / "spend.json", encoding="utf-8"))["calls"][0]
    assert rec["prompt"] == "native"


def test_native_needs_a_clip_model_and_the_workflow_takes_the_new_words(tmp_path, gem, monkeypatch):
    with pytest.raises(M.ManifestError, match='"native" asks for a clip_model'):
        M.run(manifest(tmp_path, clips=["native"]), str(tmp_path / "out"), log=quiet)
    monkeypatch.setenv("PAPERWING_CLIPS", "native")
    with pytest.raises(M.ManifestError, match='"native" asks for a clip_model'):
        M.run(manifest(tmp_path), str(tmp_path / "out"), log=quiet)
    for bad in (0, 5, "2", True):
        with pytest.raises(M.ManifestError, match='"takes" must be'):
            M.load(manifest(tmp_path, takes=bad))
    assert not gem.calls
    env = {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "EXPERIMENT": "x"}
    assert C.check_inputs({**env, "PAPERWING_CLIPS": "native heroic"})["PAPERWING_CLIPS"] == "heroic native"
    assert C.CLIP_WORDS == M.CLIP_WORDS


def test_takes_make_each_clip_more_than_once_and_the_judge_picks_one(tmp_path, gem, monkeypatch):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    assert not any("videoTakes" in s for s in project(out)["scenes"])  # Paperwing's one clip a beat
    monkeypatch.setenv("PAPERWING_RETAKE", "2")
    one = M.run(manifest(tmp_path, "pw_one", clips=["heroic"]), out, dry_run=True, log=quiet)["estimated_usd"]
    mf = manifest(tmp_path, "pw_takes", clips=["heroic"], takes=2)
    two = M.run(mf, out, dry_run=True, log=quiet)["estimated_usd"]
    beat = next(s for s in project(out)["scenes"] if s["index"] == 2)
    secs = compute_target_video_duration_sec(beat, "auto", project(out)["language"])
    assert two - one == pytest.approx(secs * M.CLIP_USD_PER_SEC + 2 * M.REVIEW_CLIP_USD, abs=0.011)
    judged = []

    def judge(body):  # the first take plays the beat small, the second big
        judged.append(body)
        if len(judged) == 1:
            return {"opensOnKeyframe": True, "props": "", "motion": 2, "direction": 2, "summary": "stiff",
                    "issues": [{"t": 0.5, "kind": "direction", "severity": "major", "what": "he barely moves"}]}
        return {"opensOnKeyframe": True, "props": "", "motion": 4, "direction": 4, "summary": "mighty", "issues": []}
    gem.judge_clip = judge
    n = len(gem.calls)
    M.run(mf, out, log=quiet)
    clips = [c[2] for c in clip_calls(gem.calls[n:])]
    assert len(clips) == 2 and all("HEROIC PERFORMANCE (CRITICAL)" in str(b) for b in clips)
    assert len(judged) == 2, [t.get("judgeError") for t in project(out)["scenes"][1].get("videoTakes") or []]
    beat = next(s for s in project(out)["scenes"] if s["index"] == 2)
    assert beat["videoClipUrl"] == f"media/video-{beat['id']}-take2.mp4" and beat["videoStatus"] == "ready"
    takes = beat["videoTakes"]
    assert [t["chosen"] for t in takes] == [False, True] and [t["direction"] for t in takes] == [2, 4]
    assert takes[0]["majors"] > takes[1]["majors"] and all(os.path.isfile(os.path.join(out, t["clip"])) for t in takes)
    spend = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))
    assert sum(1 for c in spend["calls"] if c.get("purpose") == "review clip 2") >= 2
    # a run of one clip a beat leaves no stale takes behind
    M.run(manifest(tmp_path, "pw_one2"), out, log=quiet)
    assert "videoTakes" not in next(s for s in project(out)["scenes"] if s["index"] == 2)


def test_a_take_that_shows_the_sheet_loses_to_a_stiffer_clean_one(tmp_path):
    """Kuafu's first takes (Dec 9): beat 3's two takes tied on four majors and acting 2; movement picked the one that
    opened on the character sheet. A problem a viewer cannot unsee rules a take out first; then the direction followed
    best, not the most movement (a beat may ask for stillness)."""
    from paperwing.choices import Choices, TAKE_SEVERE

    class St:  # the studio as Choices._use_take sees it
        log = staticmethod(quiet)

        def update_scene(self, sid, patch):
            got.update(patch)
    got = {}
    sheet = {"clip": "a.mp4", "durationSec": 9, "interactionId": None, "verdict": "retake", "majors": 4, "severe": 1,
             "direction": 3}
    stiff = {"clip": "b.mp4", "durationSec": 9, "interactionId": None, "verdict": "retake", "majors": 4, "severe": 0,
             "direction": 2}
    Choices(takes=2)._use_take(St(), {"id": "s3", "narrationText": "n"}, [sheet, stiff])
    assert got["videoClipUrl"] == "b.mp4" and [t["chosen"] for t in got["videoTakes"]] == [False, True]
    # otherwise tied: the take that follows the beat's direction better wins, however little it moves
    calm = {**stiff, "clip": "c.mp4", "direction": 5, "movement": 6.0}
    busy = {**stiff, "clip": "d.mp4", "direction": 3, "movement": 90.0}
    Choices(takes=2)._use_take(St(), {"id": "s2", "narrationText": "n"}, [busy, calm])
    assert got["videoClipUrl"] == "c.mp4"
    assert "sheet" in TAKE_SEVERE and "motion" not in TAKE_SEVERE


# --------------------------------------------------------------------------- models.toml and a run's choices

def test_models_toml_is_read_and_checked(tmp_path):
    """Every model a run may name, with its settings, comes from models.toml; an entry the pipeline cannot use is
    refused when the file loads, naming the entry."""
    from paperwing import models
    assert set(F.MODELS) == set(models.CLIPS) and all(f"fal:{n}" in models.PICTURES for n in F.IMAGE_MODELS)
    assert models.PICTURES["gemini-nano-banana-3"]["provider"] == "gemini"
    assert F.request_for("wan-3.0", "u", "t", 8, [])["duration"] == 8  # "number"
    assert F.request_for("kling-3.0", "u", "t", 8, [])["duration"] == "8"  # "text"
    good = open(models.PATH, encoding="utf-8").read()
    assert models.load(models.PATH)[1] == models.CLIPS
    for bad, says in ((good.replace('max_refs = 5', 'max_refs = 5\nmax_ref = 3'), "unknown setting max_ref"),
                      (good.replace('seconds = [4, 30]', 'seconds = [30, 4]', 1), "seconds must be"),
                      (good.replace('duration = "number"', 'duration = "int"', 1), "duration must be"),
                      (good.replace('[pictures."fal:flux-3.1"]', '[pictures."flux-3.1"]'), 'named "fal:<name>"'),
                      (good.replace('usd_per_sec = 0.06\n', 'usd_per_sec = "cheap"\n'), "wrong kind of value"),
                      (good.replace('endpoint = "minimax/h3/image-to-video"\n', ''), "endpoint is missing"),
                      (good + '\n[films]\npictures = "x"\n', "unknown table films")):
        path = tmp_path / "models.toml"
        path.write_text(bad, encoding="utf-8")
        with pytest.raises(models.ModelsError, match=says):
            models.load(str(path))


def test_a_run_that_chooses_nothing_is_paperwings(monkeypatch):
    """No model, clip option or take set: the studio gets no choices and asks Gemini exactly as Paperwing does."""
    from paperwing import genai as G
    from paperwing.choices import Choices
    plain = Choices.from_manifest({}, env={})
    assert plain.paperwing and plain.paperwing_clips and plain.for_run() is None
    assert Choices.from_manifest({"clips": ["heroic"]}, env={}).paperwing_clips is False
    nb3 = Choices.from_manifest({"image_model": "gemini-nano-banana-3"}, env={})
    assert nb3.paperwing_clips and not nb3.paperwing
    monkeypatch.setattr(G, "PRICES", dict(G.PRICES))
    monkeypatch.setattr(G, "UPCOMING", dict(G.UPCOMING))
    G.PRICES.pop("gemini-nano-banana-3", None)
    assert nb3.for_run() is nb3 and nb3.fal is None  # a Gemini model: no fal.ai key needed
    assert G.PRICES["gemini-nano-banana-3"]["image_out"] == 30.0 and G.UPCOMING["gemini-nano-banana-3"] == 0.05
    monkeypatch.delenv("FAL_KEY", raising=False)
    with pytest.raises(M.ManifestError, match="FAL_KEY is not set"):
        Choices.from_manifest({"clip_model": "minimax-h3"}, env={}).for_run()


def test_every_manifest_names_models_that_models_toml_has():
    runs = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs")
    named = 0
    for name in sorted(os.listdir(runs)):
        if name.endswith(".json") and json.load(open(os.path.join(runs, name), encoding="utf-8")).get("kind") == "paperwing":
            m = M.load(os.path.join(runs, name))  # checks "image_model", "clip_model", "clips" and "takes"
            named += bool(m.get("image_model") or m.get("clip_model"))
    assert named >= 12
