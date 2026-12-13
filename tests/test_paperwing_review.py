"""The automatic review (paperwing/review.py): free frame checks on synthetic clips, the Gemini judge against
tests/paperwing_fake.py, a manifest's "review" modes, and how a review reaches the store and the versions page.
Offline: nothing here calls Gemini."""
import json
import os
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini  # noqa: E402
from paperwing import cinema, manifest as M, review as R, store as S  # noqa: E402
from paperwing.genai import Client, Ledger  # noqa: E402

W, H, FPS = 320, 180, 24
KUAFU = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs", "aistudio", "kuafu")


def quiet(*a, **k):
    pass


# ------------------------------------------------------------------ synthetic pictures and clips
def scene_picture(t: int, vertical: bool = False) -> np.ndarray:
    """A painted backdrop with a disc drifting slowly across it: frame t of an ordinary shot."""
    ramp = np.linspace(60, 200, H if vertical else W)
    img = np.empty((H, W, 3), np.uint8)
    img[...] = (ramp[:, None, None] if vertical else ramp[None, :, None]).astype(np.uint8)
    img[..., 2] = 90
    yy, xx = np.mgrid[0:H, 0:W]
    disc = (xx - (60 + (2 * t) % 200)) ** 2 + (yy - 90) ** 2 < 30 ** 2  # it keeps moving: back to the left
    img[disc] = (230, 200, 40)
    return img


def sheet_picture() -> np.ndarray:
    """A character sheet: a plain white page with a dark figure and colour swatches."""
    img = np.full((H, W, 3), 250, np.uint8)
    img[30:150, 40:110] = (40, 30, 30)
    img[30:150, 140:210] = (40, 30, 30)
    img[20:50, 250:300] = (214, 58, 42)
    img[60:90, 250:300] = (43, 122, 75)
    return img


def write_png(path: str, img: np.ndarray):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-i", "-",
                    "-frames:v", "1", path], input=img.tobytes(), check=True)


def write_clip(path: str, frames: list[np.ndarray]):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                    "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12",
                    "-pix_fmt", "yuv420p", path], input=b"".join(f.tobytes() for f in frames), check=True)


def film(tmp_path, clips: dict[int, list[np.ndarray]], narration_sec: float = 3.0, language: str = "en") -> str:
    """A finished project folder: one beat per clip, each with its keyframe (frame 0 of an ordinary shot) and a
    character whose sheet is sheet_picture()."""
    folder = tmp_path / "film"
    (folder / "media").mkdir(parents=True)
    write_png(str(folder / "media" / "sheet.png"), sheet_picture())
    write_png(str(folder / "media" / "key.png"), scene_picture(0))
    scenes = []
    for i, frames in clips.items():
        write_clip(str(folder / "media" / f"clip-{i}.mp4"), frames)
        scenes.append({"id": f"s{i}", "index": i, "title": f"Beat {i}", "narrationText": "夸父追日。" if language == "zh"
                       else "The giant runs.", "narrationDurationSec": narration_sec, "characterIds": ["kuafu"],
                       "keyframeImage": "media/key.png", "videoClipUrl": f"media/clip-{i}.mp4",
                       "videoDurationSec": len(frames) / FPS, "motionMode": "ai-video",
                       "visualPrompt": "Kuafu runs across the plain", "motionPrompt": "He runs left to right"})
    project = {"id": "p", "title": "Kuafu", "language": language, "scenes": scenes,
               "characters": [{"id": "kuafu", "name": "Kuafu (夸父)", "description": "A giant with a peach-wood staff",
                               "referenceSheetImage": "media/sheet.png"}]}
    (folder / "project.json").write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
    return str(folder)


def shot(n: int, vertical: bool = False, start: int = 0) -> list[np.ndarray]:
    return [scene_picture(start + t, vertical) for t in range(n)]


# ------------------------------------------------------------------ free checks
def test_free_checks_find_a_sheet_frame_a_cut_and_a_wrong_opening(tmp_path):
    good = shot(72)
    sheet = shot(72)
    sheet[30] = sheet_picture()  # one frame of the character sheet, 1.25 s in
    cut = shot(48) + shot(24, vertical=True)  # a hard cut to another shot at 2 s
    bust = [sheet_picture()] + shot(71, start=1)  # opens on the sheet instead of its keyframe
    folder = film(tmp_path, {1: good, 2: sheet, 3: cut, 4: bust}, narration_sec=2.0)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    checks = {s["index"]: R.free_checks(p, s, folder) for s in p["scenes"]}

    assert checks[1]["jumps"] == [] and checks[1]["opening"]["ok"]
    (j,) = checks[2]["jumps"]
    assert (j["kind"], j["t"]) == ("sheet", 1.25) and "Kuafu (夸父)'s character sheet" in j["what"] and j["shown"]
    assert [x["kind"] for x in checks[3]["jumps"]] == ["cut"] and checks[3]["jumps"][0]["t"] == 2.0
    assert checks[4]["opening"] == {"likeness": checks[4]["opening"]["likeness"], "ok": False}
    assert checks[4]["opening"]["likeness"] < R.OPENING_MIN <= checks[1]["opening"]["likeness"]

    # the film shows each clip for its narration (2 s plus Paperwing's preroll) and the dissolve into the next beat
    vis = checks[1]["visibleSec"]
    assert vis == pytest.approx(cinema.get_effective_scene_duration(p["scenes"][0], False) + cinema.CROSSFADE_DURATION_SEC)
    assert checks[3]["jumps"][0]["shown"] == (2.0 < vis)

    sev = {i: [(f["kind"], f["severity"]) for f in R.free_findings(c)] for i, c in checks.items()}
    assert sev[1] == [] and sev[2] == [("sheet", "major")] and sev[3] == [("cut", "minor")]
    assert ("keyframe", "major") in sev[4]


def test_a_finding_the_film_never_shows_needs_no_retake(tmp_path):
    late = shot(96)
    late[90] = sheet_picture()  # at 3.75 s, after the film has moved on (narration 1 s)
    folder = film(tmp_path, {1: late}, narration_sec=1.0)
    out = R.review(folder, free_only=True, log=quiet)
    (b,) = out["beats"]
    (f,) = [x for x in b["findings"] if x["kind"] == "sheet"]
    assert f["severity"] == "major" and not f["shown"] and b["verdict"] == "ok"
    assert out["summary"] == "1/1 clips ok (free checks only); 0.1 min (target 5-10)"
    assert out["model"] is None and out["usd"] == 0
    saved = json.load(open(os.path.join(folder, "review.json"), encoding="utf-8"))
    assert saved["beats"][0]["clip"] == "media/clip-1.mp4" and saved["freeOnly"]


def test_a_clip_shorter_than_its_beat_is_reported_as_held(tmp_path):
    folder = film(tmp_path, {1: shot(24)}, narration_sec=4.0)  # a 1 s clip under 4 s of narration
    (b,) = R.review(folder, free_only=True, log=quiet)["beats"]
    held = [f for f in b["findings"] if "last frame is held" in f["what"]]
    assert held and held[0]["severity"] == "minor" and b["verdict"] == "ok"


def test_a_clip_that_freezes_is_found_as_a_place_to_look(tmp_path):
    frozen = shot(24) + [scene_picture(24)] * 60 + shot(12, start=25)  # stands still from 1 s to 3.5 s
    brief = shot(24) + [scene_picture(24)] * 30 + shot(42, start=25)  # still for 1.25 s
    folder = film(tmp_path, {1: shot(96), 2: frozen, 3: brief}, narration_sec=4.0)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    checks = {s["index"]: R.free_checks(p, s, folder) for s in p["scenes"]}

    assert checks[1]["still"]["sec"] < R.STILL_MINOR_SEC and checks[1]["still"]["movement"] > R.STILL_LEVEL
    assert checks[2]["still"]["sec"] == pytest.approx(2.5, abs=0.3)
    assert checks[2]["still"]["t"] == pytest.approx(1, abs=0.3)
    assert R.STILL_MINOR_SEC <= checks[3]["still"]["sec"] < 1.6
    # some beats are meant to be still (standing steady, a held look, settling at the end): a still stretch is only a
    # place to look, and whether the beat should move there is the clip judge's question (its direction)
    sev = {i: [f["severity"] for f in R.free_findings(c) if f["kind"] == "motion"] for i, c in checks.items()}
    assert sev == {1: [], 2: ["minor"], 3: ["minor"]}
    (f,) = [x for x in R.free_findings(checks[2]) if x["kind"] == "motion"]
    assert f["what"].startswith("nothing moves for ") and "right if the beat's direction asks for stillness" in f["what"]
    # a still stretch only counts in what the film shows: past it, the clip may stand still
    late = shot(96) + [scene_picture(96)] * 72  # still from 4 s; the film shows about 3.4 s of it
    assert R.still_stretch(np.array([0.0] * 10 + [5.0] * 50), 24, 2.0)["sec"] < R.STILL_MINOR_SEC
    folder2 = film(tmp_path / "b", {1: late}, narration_sec=1.0)
    p2 = json.load(open(os.path.join(folder2, "project.json"), encoding="utf-8"))
    assert R.free_checks(p2, p2["scenes"][0], folder2)["still"]["sec"] < R.STILL_MINOR_SEC


def test_a_clip_is_judged_by_whether_it_follows_its_direction_still_or_not(tmp_path, fake):
    frozen = shot(24) + [scene_picture(24)] * 60 + shot(12, start=25)  # stands still from 1 s to 3.5 s
    folder = film(tmp_path, {1: frozen, 2: frozen}, narration_sec=4.0)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    p["scenes"][0]["motionPrompt"] = "Start: he stands tall and still. End: he stands steady, towering calmly."
    with open(os.path.join(folder, "project.json"), "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False)

    def judge(body):  # standing still follows beat 1's direction, not beat 2's ("He runs left to right")
        calm = "stands tall and still" in body["contents"][0]["parts"][-1]["text"]
        return {"opensOnKeyframe": True, "props": "", "motion": 4, "direction": 5 if calm else 1, "summary": "",
                "issues": [] if calm else [{"t": 1.0, "kind": "direction", "severity": "major",
                                            "what": "he stands frozen where he should run"}]}
    fake.judge_clip = judge
    out = R.review(folder, client(fake), log=quiet)
    calm, runs = out["beats"]
    assert calm["verdict"] == "ok" and [f["severity"] for f in calm["findings"] if f["kind"] == "motion"] == ["minor"]
    assert runs["verdict"] == "retake" and any(f["kind"] == "direction" for f in runs["findings"])
    assert "clips that do not follow their direction in beat 2" in out["dimensions"]["correctness"]["why"]
    assert out["dimensions"]["correctness"]["score"] <= 3

    # a judgment saved before the judge was asked about the direction (no "v") is asked again, once
    saved = json.load(open(os.path.join(folder, "review.json"), encoding="utf-8"))
    for b in saved["beats"]:
        b["judge"].pop("v")
    with open(os.path.join(folder, "review.json"), "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False)
    assert R.reusable(p, folder)["beats"] == {}
    fake.calls.clear()
    R.review(folder, client(fake), log=quiet)
    assert len([c for c in fake.calls if c[2]["generationConfig"].get("responseSchema") == R.CLIP_SCHEMA]) == 2
    assert set(R.reusable(p, folder)["beats"]) == {1, 2}


def test_strips_show_each_major_problem_the_film_shows_frame_by_frame(tmp_path):
    clip = shot(72)
    clip[30] = sheet_picture()  # 1.25 s in: a major problem the film shows
    late = shot(96)
    late[90] = sheet_picture()  # 3.75 s in, after the film has moved on: no strip
    folder = film(tmp_path, {1: clip, 2: late}, narration_sec=1.0)
    R.review(folder, free_only=True, log=quiet)
    out = str(tmp_path / "strips")
    (path,) = R.strips(folder, out, log=quiet)
    assert path == os.path.join(out, "b1-1.25s-sheet.png") and not os.listdir(os.path.join(folder, "media")).count("b1")
    w, h = (int(v) for v in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of",
                                            "csv=p=0", path], capture_output=True, text=True, check=True)
            .stdout.strip().split(","))
    tw, cols = R.STRIP_WIDTH, R.STRIP_ROW // R.STRIP_WIDTH
    th = round(tw * H / W / 2) * 2  # an even height for the encoder
    rows = -(-(1 + FPS) // cols)  # the keyframe, then the 24 frames of the second around 1.25 s
    assert (w, h) == (cols * tw + (cols - 1) * 2, rows * th + (rows - 1) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    grid = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(float)
    tile = lambda i: grid[(i // cols) * (th + 2):][:th, (i % cols) * (tw + 2):][:, :tw]
    white = [i for i in range(1 + FPS) if tile(i).mean() > 150]  # the sheet is a white page
    assert white == [1 + 12]  # frames from 0.75 s: frame 30 (1.25 s) is the 13th, after the keyframe


# ------------------------------------------------------------------ the judge
@pytest.fixture
def fake():
    return FakeGemini(long_first_beat=False)


def client(fake, budget=5.0, path=None):
    return Client(session=fake, api_key="test", ledger=Ledger(path, budget))


def test_the_judge_sees_the_clip_its_keyframe_and_sheets_and_its_findings_decide_the_beat(tmp_path, fake):
    folder = film(tmp_path, {1: shot(72), 2: shot(72)}, narration_sec=1.0)

    def judge(body):
        parts = body["contents"][0]["parts"]
        last = parts[-1]["text"]
        if "Kuafu runs" not in last:
            raise AssertionError("no prompts in the request")
        return {"opensOnKeyframe": True, "props": "staff: right hand 0-1.2 s, left hand 1.3-3 s", "motion": 2,
                "direction": 2, "summary": "the staff changes hands",
                "issues": [{"t": 1.25, "kind": "prop", "severity": "major", "what": "the staff jumps to the left hand"},
                           {"t": 3.6, "kind": "anatomy", "severity": "major", "what": "a melting hand"},
                           {"t": 0.5, "kind": "bogus", "severity": "huge", "what": "x"}]}
    fake.judge_clip = judge
    out = R.review(folder, client(fake), log=quiet)

    calls = [c for c in fake.calls if c[2]["generationConfig"]["responseSchema"] == R.CLIP_SCHEMA]
    assert len(calls) == 2  # one per clip
    # and the story; no narration (no takes recorded) and no film judge (nothing rendered)
    assert len([c for c in fake.calls if c[0] == R.REVIEW_MODEL]) == 3
    parts = calls[0][2]["contents"][0]["parts"]
    kinds = [next(iter(p)) for p in parts]
    assert kinds.count("inlineData") == 3  # keyframe, sheet, clip
    video = [p for p in parts if p.get("inlineData", {}).get("mimeType") == "video/mp4"]
    assert video and video[0]["videoMetadata"] == {"fps": R.JUDGE_FPS}
    assert any("must never appear" in p.get("text", "") for p in parts)
    vis = out["beats"][0]["free"]["visibleSec"]
    assert f"The film shows the first {vis:.1f} s of this clip." in parts[-1]["text"]
    cfg = calls[0][2]["generationConfig"]
    assert cfg["responseMimeType"] == "application/json" and cfg["responseSchema"] == R.CLIP_SCHEMA

    b = out["beats"][0]
    assert b["verdict"] == "retake" and b["judge"]["motion"] == 2 and "right hand" in b["judge"]["props"]
    # the clip is judged for following its direction, with the narration that says how big the moment is
    assert b["judge"]["direction"] == 2 and "direction" in cfg["responseSchema"]["required"]
    assert "Narration over this beat: The giant runs." in parts[-1]["text"]
    assert "still is right" in parts[-1]["text"] and "Score \"direction\"" in parts[-1]["text"]
    assert "acting" not in cfg["responseSchema"]["properties"] and b["judge"]["v"] == R.CLIP_JUDGE
    late = [f for f in b["findings"] if f["kind"] == "anatomy"]
    assert late and not late[0]["shown"] and vis < 3.6  # past what the film shows
    odd = [f for f in b["findings"] if f["what"] == "x"][0]
    assert (odd["kind"], odd["severity"]) == ("other", "minor")
    assert out["summary"].startswith("0/2 clips ok; 0.2 min (target 5-10): b1 1.25s the staff jumps to the left hand; "
                                     "b2 1.25s")
    assert "text: letters, characters, signs" in parts[-1]["text"]
    assert out["usd"] > 0 and out["model"] == R.REVIEW_MODEL


def test_a_chinese_film_has_its_names_read_back(tmp_path, fake):
    folder = film(tmp_path, {1: shot(48)}, language="zh")
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    p["pronunciationGuide"] = "夸父 (Kuā Fù — 父 is fourth tone), 精卫 = jīng wèi, Hare (rhymes with air)"
    p["scenes"][0]["narrationAudio"] = "media/voice-1.wav"
    from paperwing_fake import speech_wav
    with open(os.path.join(folder, "media", "voice-1.wav"), "wb") as f:
        f.write(speech_wav("夸父追日。"))
    with open(os.path.join(folder, "project.json"), "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False)
    assert R.terms_of(p) == ["夸父", "精卫"]

    fake.judge_voice = lambda body: {"score": 2, "delivery": "a little fast", "readings": [
        {"beat": 1, "term": "夸父", "heard": "kuā fǔ", "expected": "kuā fù", "ok": False, "note": ""}]}
    out = R.review(folder, client(fake), log=quiet)
    voice = [c for c in fake.calls if "readings" in json.dumps(c[2].get("generationConfig", {}))]
    assert len(voice) == 1
    parts = voice[0][2]["contents"][0]["parts"]
    assert any(p.get("inlineData", {}).get("mimeType") == "audio/wav" for p in parts)
    assert "夸父 (Kuā Fù" in parts[-1]["text"] and "夸父、精卫" in parts[0]["text"]
    assert "多音字" in parts[-1]["text"]  # it looks for tricky words of its own, beyond the listed ones
    assert out["summary"] == "1/1 clips ok; 0.2 min (target 5-10): narration: 夸父 read kuā fǔ (should be kuā fù) in b1"
    d = out["dimensions"]
    assert d["correctness"]["score"] == 2 and "夸父 read kuā fǔ" in d["correctness"]["why"]
    assert "a little fast" in d["narration"]["why"]
    tl = R.timeline(p)
    film_usd = R.FILM_USD + R.FILM_USD_PER_MIN * (tl[-1]["end"] + cinema.END_CARD_DURATION_SEC) / 60
    assert R.estimate_usd(p) == pytest.approx(round(R.CLIP_USD + R.VOICE_USD + R.STORY_USD + film_usd, 2))
    assert R.estimate_usd(p, free_only=True) == 0


def test_a_budget_stop_keeps_what_was_checked(tmp_path, fake):
    folder = film(tmp_path, {1: shot(48), 2: shot(48)}, narration_sec=1.0)
    out = R.review(folder, client(fake, budget=0.0), log=quiet)
    assert out["stopped"] and all("free" in b and "error" in b["judge"] for b in out["beats"][:1])
    assert not [c for c in fake.calls if c[0] == R.REVIEW_MODEL]
    assert os.path.isfile(os.path.join(folder, "review.json"))


def test_a_review_is_current_only_while_the_film_keeps_its_clips(tmp_path):
    folder = film(tmp_path, {1: shot(24)}, narration_sec=1.0)
    out = R.review(folder, free_only=True, log=quiet)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    assert R.current(out, p)
    p["scenes"][0]["videoClipUrl"] = "media/clip-1-retake.mp4"
    assert not R.current(out, p) and not R.current("not json", p)
    rec = {"records": {"review.json": json.dumps(out), "project.json": json.dumps(p)}}
    assert S.check_of(rec) == ""
    p["scenes"][0]["videoClipUrl"] = "media/clip-1.mp4"
    rec["records"]["project.json"] = json.dumps(p)
    assert S.check_of(rec) == out["summary"]


# ------------------------------------------------------------------ the whole film
def write_master(folder: str, seconds: float, freeze=(7.0, 10.5), silence=(3.0, 5.0), amp=0.1):
    """A rendered film: moving pictures that stand still for `freeze`, a tone that stops for `silence`."""
    n = int(seconds * FPS)
    frames = [scene_picture(t if not freeze[0] * FPS <= t < freeze[1] * FPS else int(freeze[0] * FPS)) for t in
              range(n)]
    sr = 48000
    t = np.arange(int(seconds * sr)) / sr
    tone = (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    tone[int(silence[0] * sr):int(silence[1] * sr)] = 0
    wav = os.path.join(folder, "tone.f32")
    tone.tofile(wav)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                    "-i", "-", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", wav, "-c:v", "libx264", "-preset",
                    "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", os.path.join(folder, "kuafu.mp4")],
                   input=b"".join(f.tobytes() for f in frames), check=True)
    os.remove(wav)


def two_beat_film(tmp_path, language="en") -> str:
    folder = film(tmp_path, {1: shot(48), 2: shot(48)}, narration_sec=4.0, language=language)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    p["slug"] = "kuafu"
    p["sourceText"] = "Kuafu chased the sun to Yu Valley and drank the Yellow River dry."
    p["styleProfile"] = {"paperTexture": "rich-acrylic", "edgeStyle": "torn-deckle"}
    with open(os.path.join(folder, "project.json"), "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False)
    return folder


def test_the_whole_film_is_measured_against_the_target_length_and_for_sound_and_picture(tmp_path):
    folder = two_beat_film(tmp_path)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    tl = R.timeline(p)
    assert [b["start"] for b in tl] == [cinema.TITLE_CARD_DURATION_SEC, round(cinema.TITLE_CARD_DURATION_SEC + 4.15, 2)]
    write_master(folder, tl[-1]["end"] + cinema.END_CARD_DURATION_SEC)
    film = R.film_checks(p, folder)
    assert film["film"] == "kuafu.mp4" and film["minutes"] == pytest.approx(0.25, abs=0.01)
    assert film["loudness"] < -18 and film["peak"] < -1
    (fz,) = film["freezes"]
    assert fz[0] == pytest.approx(7.0, abs=0.1) and R.beat_at(tl, fz[0]) == 2
    (sl,) = film["silences"]
    assert sl[0] == pytest.approx(3.0, abs=0.1) and R.beat_at(tl, sl[0]) == 1
    kinds = {(f["kind"], f["severity"]) for f in R.film_findings(film)}
    assert kinds == {("duration", "major"), ("technical", "minor"), ("coherence", "major")}
    assert R.duration_score(0.25) == 1 and R.duration_score(7) == 5 and R.duration_score(3) == 3
    assert R.duration_score(14) == 4

    out = R.review(folder, free_only=True, log=quiet)
    d = out["dimensions"]
    assert list(d) == list(R.DIMENSIONS)
    assert d["duration"]["score"] == 1 and "0.2 min; the target is 5-10" in d["duration"]["why"]
    assert d["coherence"]["score"] == 3 and "stands still in beat 2" in d["coherence"]["why"]
    assert d["technical"]["score"] == 3 and d["style"]["score"] is None  # nothing judged without the judge
    assert out["scores"].startswith("coherence=3,duration=1") and "technical=3" in out["scores"]


def test_a_review_again_keeps_what_did_not_change_and_tells_a_retake_by_its_content(tmp_path, fake):
    folder = two_beat_film(tmp_path)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    write_master(folder, R.timeline(p)[-1]["end"] + cinema.END_CARD_DURATION_SEC, freeze=(0, 0), silence=(0, 0))
    first = R.review(folder, client(fake), log=quiet)
    assert first["usd"] > 0 and "reused" not in first and R.estimate_usd(p, folder=folder) == 0

    fake.calls.clear()
    again = R.review(folder, client(fake), log=quiet)
    assert not [c for c in fake.calls if c[0] == R.REVIEW_MODEL] and again["usd"] == 0
    assert set(again["reused"]) == {"b1", "b2", "narration", "story", "film"} and again["dimensions"] == first["dimensions"]

    # a retake keeps the clip's file name: by name the old review looks current, by content it is not
    rel = p["scenes"][1]["videoClipUrl"]
    write_clip(os.path.join(folder, rel), shot(48, start=30))
    new_sha = R._sha(os.path.join(folder, rel))
    assert new_sha != first["beats"][1]["clipSha"]
    assert R.current(first, p) and not R.current(first, p, {rel: new_sha})
    rec = {"records": {"review.json": json.dumps(first), "project.json": json.dumps(p)},
           "files": {rel: {"sha256": new_sha}}}
    assert S.check_of(rec) == ""
    rec["files"][rel]["sha256"] = first["beats"][1]["clipSha"]
    assert S.check_of(rec) == first["summary"]
    assert R.estimate_usd(p, folder=folder) == R.CLIP_USD

    fake.calls.clear()
    third = R.review(folder, client(fake), log=quiet)
    assert len([c for c in fake.calls if c[0] == R.REVIEW_MODEL]) == 1  # beat 2's new clip only
    assert set(third["reused"]) == {"b1", "narration", "story", "film"} and third["beats"][1]["clipSha"] == new_sha
    assert R.review(folder, free_only=True, log=quiet).get("reused") is None  # free checks keep nothing


def test_the_film_and_story_judges_score_every_dimension(tmp_path, fake):
    folder = two_beat_film(tmp_path)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    tl = R.timeline(p)
    write_master(folder, tl[-1]["end"] + cinema.END_CARD_DURATION_SEC, freeze=(0, 0), silence=(0, 0), amp=0.3)
    fake.judge_clip = lambda body: {"opensOnKeyframe": True, "props": "", "motion": 4, "summary": "",
                                    "issues": [{"t": 0.5, "kind": "identity", "severity": "major",
                                                "what": "his topknot becomes a hat"}]}
    fake.judge_film = lambda body: {"summary": "a gentle film", "scores": [
        {"dimension": "identity", "score": 5, "why": "steady"}, {"dimension": "coherence", "score": 4, "why": "ok"},
        {"dimension": "style", "score": 4, "why": "collage"}, {"dimension": "engaging", "score": 2, "why": "slow"},
        {"dimension": "aesthetics", "score": 4, "why": "pretty"}, {"dimension": "music", "score": 3, "why": "loud"},
        {"dimension": "narration", "score": 4, "why": "warm"}, {"dimension": "match", "score": 3, "why": "beat 2"},
        {"dimension": "bogus", "score": 9, "why": "x"}],
        "issues": [{"t": 8.0, "kind": "match", "severity": "major", "what": "the river is not shown"}]}
    fake.judge_story = lambda body: {"summary": "", "issues": [], "storyScores": [
        {"dimension": "plot", "score": 4, "why": "clear"}, {"dimension": "language", "score": 3, "why": "flat"},
        {"dimension": "faithfulness", "score": 5, "why": "true"}]}
    out = R.review(folder, client(fake), log=quiet)

    film_call = [c for c in fake.calls if c[2]["generationConfig"]["responseSchema"] == R.FILM_SCHEMA]
    (fc,) = film_call
    parts = fc[2]["contents"][0]["parts"]
    video = [x for x in parts if x.get("inlineData", {}).get("mimeType") == "video/mp4"]
    assert video and video[0]["videoMetadata"] == {"fps": R.FILM_FPS}
    assert any(x.get("text", "").startswith("Character sheet of Kuafu") for x in parts)
    text = parts[-1]["text"]
    assert "beat 1, 2.6-6.8 s: The giant runs." in text and "Eric Carle" in text and "torn-deckle" in text
    assert all(f"- {k}:" in text for k in R.FILM_SCORES)
    story_call = [c for c in fake.calls if c[2]["generationConfig"]["responseSchema"] == R.STORY_SCHEMA]
    story_text = story_call[0][2]["contents"][0]["parts"][0]["text"]
    assert "Yellow River dry" in story_text and "age-fit" not in story_text and "broad audience" in story_text
    assert "children" not in text and "broad audience" in parts[0]["text"]

    (issue,) = out["film"]["judge"]["issues"]
    assert issue["beat"] == 2 and issue["kind"] == "match"
    d = {k: v["score"] for k, v in out["dimensions"].items()}
    assert d == {"identity": 2, "correctness": 3, "coherence": 4, "style": 4, "engaging": 2, "duration": 1,
                 "aesthetics": 4, "music": 3, "narration": 4, "story": 3, "technical": 5}
    assert "clips drift off-model in beats 1, 2" in out["dimensions"]["identity"]["why"]
    assert out["scores"].startswith("identity=2,correctness=3,coherence=4")
    assert "b2 the river is not shown" in out["summary"]
    assert len([c for c in fake.calls if c[0] == R.REVIEW_MODEL]) == 2 + 2  # two clips, the story, the film


# ------------------------------------------------------------------ manifests
def test_review_modes_come_from_the_manifest_or_the_run():
    assert M.review_from({}, env={}) == "off"
    assert M.review_from({"review": True}, env={}) == "on"
    assert M.review_from({"review": "free"}, env={}) == "free"
    assert M.review_from({"review": True}, env={"PAPERWING_REVIEW": "Only"}) == "only"
    for bad in ({"review": "yes"}, {"review": 1}):
        with pytest.raises(M.ManifestError):
            M.review_from(bad, env={})
    with pytest.raises(M.ManifestError):
        M.review_from({}, env={"PAPERWING_REVIEW": "judge"})


@pytest.fixture
def gem(monkeypatch):
    fake = FakeGemini(long_first_beat=False)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log: None)
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_RETAKE", "PAPERWING_CLIPS", "PAPERWING_PARALLEL",
                "PAPERWING_REVIEW"):
        monkeypatch.delenv(var, raising=False)
    return fake


def manifest(tmp_path, name="pw_rev", **kw) -> str:
    m = {"kind": "paperwing", "archive": os.path.abspath(KUAFU), "budget_usd": 60, "minutes": 60, "locale": "zh",
         "paperwing": "b6556b2", **kw}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(m), encoding="utf-8")
    return str(path)


def test_a_run_reviews_its_film_and_review_only_reviews_a_finished_one(tmp_path, gem, monkeypatch):
    out = str(tmp_path / "out")
    est = M.run(manifest(tmp_path, review=True), out, dry_run=True, log=quiet)["estimated_usd"]
    plain = M.run(manifest(tmp_path), out, dry_run=True, log=quiet)["estimated_usd"]
    assert est == pytest.approx(plain + R.planned_usd(6))  # six clips, the narration, the story and the film

    M.run(manifest(tmp_path, review="free"), out, log=quiet)
    first = json.load(open(os.path.join(out, "review.json"), encoding="utf-8"))
    assert first["freeOnly"] and len(first["beats"]) == 6 and not [c for c in gem.calls if c[0] == R.REVIEW_MODEL]

    gem.calls.clear()
    spent = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))["total_usd"]
    monkeypatch.setenv("PAPERWING_REVIEW", "only")
    project = json.load(open(os.path.join(out, "project.json"), encoding="utf-8"))
    assert M.run(manifest(tmp_path), out, dry_run=True, log=quiet)["estimated_usd"] == R.estimate_usd(project)
    rendered = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log: rendered.append(os.path.basename(mp4)))
    r = M.run(manifest(tmp_path), out, log=quiet)
    assert rendered == [f"{project['slug']}.mp4"]  # no film here: rendered again from the clips before the review
    # nothing but the review: six clips, the narration and the story (the fake export renders no film to judge)
    assert {c[0] for c in gem.calls} == {R.REVIEW_MODEL} and len(gem.calls) == 8
    assert r["spent_usd"] > 0
    after = json.load(open(os.path.join(out, "spend.json"), encoding="utf-8"))["total_usd"]
    assert after == pytest.approx(spent + r["spent_usd"])
    again = json.load(open(os.path.join(out, "review.json"), encoding="utf-8"))
    assert not again["freeOnly"] and again["model"] == R.REVIEW_MODEL

    with pytest.raises(M.ManifestError, match="no film to review"):
        M.run(manifest(tmp_path), str(tmp_path / "empty"), log=quiet)
    monkeypatch.setenv("PAPERWING_RETAKE", "3")
    with pytest.raises(M.ManifestError, match="as it is"):
        M.run(manifest(tmp_path), out, log=quiet)


# ------------------------------------------------------------------ the store
def test_a_version_carries_its_review_and_who_gave_its_verdict(tmp_path):
    from tests.gcs_fake import STATIC_TOKEN, FakeGCS
    from paperwing import gcs
    cfg = {"project": "proj", "projectNumber": "1", "bucket": "b", "location": "us", "serviceAccount": "sa@x",
           "pool": "p", "githubProvider": "g", "vercelProvider": "v"}
    fk = FakeGCS(cfg["bucket"], cfg["serviceAccount"])
    st = S.Store(gcs.Bucket(cfg["bucket"], gcs.Credentials(cfg, static_token=STATIC_TOKEN, session=fk), session=fk),
                 log=quiet)
    folder = film(tmp_path, {1: shot(24)}, narration_sec=1.0)
    st.push(folder, "experiments", "kuafu-try", by="t", base=None)
    R.review(folder, free_only=True, log=quiet)
    n = st.push(folder, "experiments", "kuafu-try", by="t")
    rec = st.record("experiments", "kuafu-try", n)
    assert "review.json" in rec["records"] and "automatic check" in rec["what"]
    h = st.history("experiments", "kuafu-try")[-1]
    assert h["check"] == "1/1 clips ok (free checks only); 0.1 min (target 5-10)" and h["scores"] == "duration=1"

    st.mark("experiments", "kuafu-try", "Claude, dispatched by owner via GitHub Actions", verdict="fail")
    h = st.history("experiments", "kuafu-try")[-1]
    assert h["verdict"] == "fail" and h["verdictBy"].startswith("Claude")
    st.mark("experiments", "kuafu-try", "owner via GitHub Actions", note="looked again")  # a note keeps the verdict's
    h = st.history("experiments", "kuafu-try")[-1]
    assert (h["verdict"], h["verdictBy"], h["note"]) == ("fail", "Claude, dispatched by owner via GitHub Actions",
                                                         "looked again")
    st.mark("experiments", "kuafu-try", "owner via GitHub Actions", verdict="pass")
    assert st.history("experiments", "kuafu-try")[-1]["verdictBy"] == "owner via GitHub Actions"
    with open(os.path.join(folder, "notes.txt"), "w") as f:  # a run's next version keeps the verdict and who gave it
        f.write("a later run")
    st.push(folder, "experiments", "kuafu-try", by="t")
    h = st.history("experiments", "kuafu-try")[-1]
    assert (h["verdict"], h["verdictBy"]) == ("pass", "owner via GitHub Actions")

    # the clip judge's measurements are kept as text records too, and named in the version's summary
    for name in ("rejudge.json", "pairs.json"):
        with open(os.path.join(folder, name), "w") as f:
            json.dump({"format": 1}, f)
    n = st.push(folder, "experiments", "kuafu-try", by="t")
    rec = st.record("experiments", "kuafu-try", n)
    assert {"rejudge.json", "pairs.json"} <= set(rec["records"]) and not {"rejudge.json", "pairs.json"} & set(
        rec.get("renders") or {})
    assert "clip judge asked again" in rec["what"] and "clips judged side by side" in rec["what"]


# ------------------------------------------------------------------ judging the judge (review modes again and pairs)
def judge_calls(fake) -> list:
    return [c for c in fake.calls if c[0] == R.REVIEW_MODEL]


def test_the_clip_judge_asked_again_shows_how_often_its_verdict_changes(tmp_path, fake):
    folder = film(tmp_path, {1: shot(72), 2: shot(72)}, narration_sec=2.0)
    R.review(folder, client(fake), log=quiet)
    stored = open(os.path.join(folder, "review.json"), encoding="utf-8").read()
    asked = []

    def judge(body):
        asked.append(body)
        n = len(asked)  # beat 1 round 1, beat 1 round 2, beat 2 round 1, beat 2 round 2
        issues = [{"t": 0.5, "kind": "identity", "severity": "major", "what": "his hair turns white"}] if n == 4 else []
        return {"opensOnKeyframe": True, "issues": issues, "props": "", "motion": 4, "direction": 3 if n == 2 else 4,
                "summary": "fine"}
    fake.judge_clip = judge
    fake.calls.clear()
    r = R.rejudge(folder, client(fake), log=quiet, rounds=2)
    assert len(judge_calls(fake)) == 4  # nothing reused: every clip judged twice
    assert [[j["round"] for j in b["judgments"]] for b in r["beats"]] == [[0, 1, 2], [0, 1, 2]]
    assert r["beats"][1]["judgments"][2]["verdict"] == "retake" and r["beats"][1]["judgments"][2]["majors"] == ["identity"]
    assert r["stability"] == {"beats": 2, "freshFlips": [2], "storedFlips": [], "directionChanged": [1],
                              "retakes": {"0": 0, "1": 0, "2": 1}}
    assert r["usd"] > 0 and json.load(open(os.path.join(folder, "rejudge.json")))["rounds"] == 2
    assert open(os.path.join(folder, "review.json"), encoding="utf-8").read() == stored  # the review is unchanged
    assert R.rejudge_usd(json.load(open(os.path.join(folder, "project.json"))), 2) == pytest.approx(4 * R.CLIP_USD)


def two_films(tmp_path):
    """This film and another version of it: the same clip for beat 1, another clip (and line) for beat 2."""
    this = film(tmp_path / "this", {1: shot(72), 2: shot(72)}, narration_sec=2.0)
    other = film(tmp_path / "other", {1: shot(72), 2: shot(60, start=40)}, narration_sec=2.0)
    with open(os.path.join(this, "media", "clip-1.mp4"), "rb") as f:
        same = f.read()
    with open(os.path.join(other, "media", "clip-1.mp4"), "wb") as f:
        f.write(same)
    p = json.load(open(os.path.join(other, "project.json"), encoding="utf-8"))
    p["scenes"][1]["narrationText"] = "The giant runs on."
    json.dump(p, open(os.path.join(other, "project.json"), "w", encoding="utf-8"))
    return this, other


def test_two_clips_of_a_beat_are_judged_side_by_side_in_both_orders(tmp_path, fake):
    this, other = two_films(tmp_path)
    p, o = (json.load(open(os.path.join(d, "project.json"), encoding="utf-8")) for d in (this, other))
    assert [s["index"] for s, _ in R.pairs_of(p, this, o, other)] == [2]  # beat 1's clip is the same in both
    seen = []

    def judge(body):
        parts = body["contents"][0]["parts"]
        seen.append(parts)
        return {"clipA": "a", "clipB": "b", "decisive": "steadier", "keepA": len(seen) == 2, "keepB": True,
                "verdict": "B, clearly" if len(seen) == 1 else "A, a little"}
    fake.judge_pair = judge
    r = R.compare(this, other, client(fake), log=quiet, other_name="experiments/kuafu-long@1")
    assert len(judge_calls(fake)) == 2 and len(r["beats"]) == 1
    b = r["beats"][0]
    # the other's clip first (this one is B: +2 toward this), then this one first (A, a little: +1 toward this)
    assert [c["first"] for c in b["calls"]] == ["other", "this"] and [c["toward"] for c in b["calls"]] == [2, 1]
    assert b["preference"] == 1.5 and b["agree"] and b["lineChanged"]
    assert [c["keepThis"] for c in b["calls"]] == [True, True] and [c["keepOther"] for c in b["calls"]] == [False, True]
    assert r["summary"] == {"pairs": 1, "thisBetter": 1, "otherBetter": 0, "same": 0, "bothOrders": 1, "agree": 1,
                            "positionBias": 0.5}
    assert json.load(open(os.path.join(this, "pairs.json")))["other"] == "experiments/kuafu-long@1"
    # a viewer's judge: the sheets and two silent clips, as long as each film shows them; no keyframe, no prompts
    for parts in seen:
        videos = [x for x in parts if x.get("inlineData", {}).get("mimeType") == "video/mp4"]
        images = [x for x in parts if x.get("inlineData", {}).get("mimeType", "").startswith("image/")]
        assert len(videos) == 2 and len(images) == 1
        text = "\n".join(x.get("text", "") for x in parts)
        assert "He runs left to right" not in text and "Kuafu runs across the plain" not in text
        assert "This beat's line: The giant runs." in text
    with open(os.path.join(tmp_path, "a.mp4"), "wb") as f:
        f.write(__import__("base64").b64decode(seen[0][[i for i, x in enumerate(seen[0]) if x.get("text") == "Clip B:"][0]
                                                         + 1]["inlineData"]["data"]))
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of",
                            "json", os.path.join(tmp_path, "a.mp4")], capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    assert [s["codec_type"] for s in info["streams"]] == ["video"]
    shown = min(72 / FPS, R.visible_seconds(p, p["scenes"][1]))  # what the film shows of it, at most the whole clip
    assert float(info["format"]["duration"]) == pytest.approx(shown, abs=0.15)


def test_judge_tests_run_from_a_film_manifest_and_change_nothing_else(tmp_path, gem, monkeypatch):
    this, other = two_films(tmp_path)
    path = tmp_path / "pw_judge.json"
    path.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 10,
                                "rejudge_rounds": 3, "compare_with": "experiments/kuafu-long@1"}), encoding="utf-8")
    project = json.load(open(os.path.join(this, "project.json"), encoding="utf-8"))
    monkeypatch.setenv("PAPERWING_REVIEW", "again")
    assert M.run(str(path), this, dry_run=True, log=quiet)["estimated_usd"] == R.rejudge_usd(project, 3)
    r = M.run(str(path), this, log=quiet)
    assert len(gem.calls) == 6 and r["spent_usd"] > 0  # two clips, three times each, and nothing else
    assert json.load(open(os.path.join(this, "rejudge.json")))["rounds"] == 3

    pulled = []

    def pull(ref, folder, proj, out_dir, log):
        import shutil
        pulled.append(ref)
        shutil.copytree(other, folder, dirs_exist_ok=True)
        return json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    monkeypatch.setattr(M, "pull_compared", pull)
    monkeypatch.setenv("PAPERWING_REVIEW", "pairs")
    gem.calls.clear()
    assert M.run(str(path), this, dry_run=True, log=quiet)["estimated_usd"] == R.compare_usd(1) and not gem.calls
    M.run(str(path), this, log=quiet)
    assert pulled == ["experiments/kuafu-long@1"] * 2 and len(gem.calls) == 2
    # a dry run has no clips to compare: it counts every beat both have a clip for
    bare = tmp_path / "records-only"
    bare.mkdir()
    (bare / "project.json").write_text(json.dumps(project), encoding="utf-8")
    assert M.run(str(path), str(bare), dry_run=True, log=quiet)["estimated_usd"] == R.compare_usd(2)
    assert json.load(open(os.path.join(this, "pairs.json")))["summary"]["pairs"] == 1
    assert json.load(open(os.path.join(this, "project.json"), encoding="utf-8")) == project

    bad = tmp_path / "pw_bad.json"
    for extra, match in (({"rejudge_rounds": 9}, "rejudge_rounds"), ({"compare_with": "no such/ref"}, "compare_with")):
        bad.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 10, **extra}))
        with pytest.raises(M.ManifestError, match=match):
            M.run(str(bad), this, dry_run=True, log=quiet)
    bad.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 10}))
    with pytest.raises(M.ManifestError, match="compare_with"):
        M.run(str(bad), this, dry_run=True, log=quiet)
    monkeypatch.setenv("PAPERWING_RETAKE", "2")
    with pytest.raises(M.ManifestError, match="as it is"):
        M.run(str(path), this, dry_run=True, log=quiet)


def test_a_judge_call_that_failed_is_asked_again_not_kept_as_its_answer(tmp_path, fake):
    folder = film(tmp_path, {1: shot(72), 2: shot(72)}, narration_sec=1.0)
    p = json.load(open(os.path.join(folder, "project.json"), encoding="utf-8"))
    R.review(folder, client(fake), log=quiet)
    saved = json.load(open(os.path.join(folder, "review.json"), encoding="utf-8"))
    kept = R.reusable(p, folder)
    answered = {k for k in ("narration", "story", "film") if kept[k]}
    assert answered  # nothing changed: what was judged is kept
    # the same review, but each of those judges' calls was refused (a 429 spending cap): none of them is kept
    for k in ("narration", "story"):
        saved[k] = {"error": "429 RESOURCE_EXHAUSTED: spending cap"}
    saved["film"]["judge"] = {"error": "429 RESOURCE_EXHAUSTED: spending cap"}
    with open(os.path.join(folder, "review.json"), "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False)
    kept = R.reusable(p, folder)
    assert kept["narration"] is None and kept["story"] is None and kept["film"] is None


def test_a_versions_film_judge_scores_are_kept_for_its_rounds_and_left_out_once_its_clips_change():
    """The versions page draws each round's eight film-judge scores (the long-film bar: 4 on all eight)."""
    p = {"scenes": [{"index": 1, "videoClipUrl": "media/clip-1.mp4"}]}
    sc = {k: {"score": 4, "why": "ok"} for k in S.JUDGE_DIMS}
    sc["coherence"] = {"score": 3, "why": "the bow vanishes"}
    review = {"summary": "1/1 clips ok", "scores": "identity=4", "beats": [{"index": 1, "clip": "media/clip-1.mp4"}],
              "film": {"judge": {"scores": sc}}}
    rec = {"records": {"review.json": json.dumps(review), "project.json": json.dumps(p)}}
    want = "identity=4,coherence=3,style=4,engaging=4,aesthetics=4,music=4,narration=4,match=4"
    assert S.judge_of(rec) == want and S.Store.summary(rec)["judge"] == want
    del sc["match"]  # a judge that did not score all eight says nothing
    rec["records"]["review.json"] = json.dumps(review)
    assert S.judge_of(rec) == "" and "judge" not in S.Store.summary(rec)
    sc["match"] = {"score": 4}
    p["scenes"][0]["videoClipUrl"] = "media/clip-1-retake.mp4"  # a retake since: the review is about other clips
    rec["records"].update({"review.json": json.dumps(review), "project.json": json.dumps(p)})
    assert S.judge_of(rec) == ""
