"""Auto Produce (studio.run) against autoPipelineRunner.ts, and the stage buttons where they differ from it.

Offline, against tests/paperwing_fake.py; the fake's `fail` hook drives Paperwing's failure paths.
"""
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing import genai  # noqa: E402
from paperwing import studio as S  # noqa: E402
from paperwing.genai import Client, GeminiError, Ledger, StopRun  # noqa: E402
from paperwing.moods import derive_default_mood_prompt, resolve_audio_for_mood  # noqa: E402
from paperwing.studio import Studio, custom_project, run  # noqa: E402
from paperwing_fake import FakeGemini  # noqa: E402

STORY = "Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled."
# one sentence of 45 words: the fake reads it in ~17 s, and splitting it never shortens it (no sentence breaks)
LONG = " ".join(["run"] * 45)


def text(body) -> str:
    return json.dumps(body, ensure_ascii=False)


def is_sheet(c) -> bool:  # a cast sheet or the one project sheet
    return "banana" in c[0] and "visual development reference sheet" in text(c[2])


def is_keyframe(c) -> bool:
    return "banana" in c[0] and "storybook sce" in text(c[2]) and not is_sheet(c)


def is_split(c) -> bool:
    return "Split this single storybook scene" in text(c[2])


def is_tts(c) -> bool:
    return "tts" in (c[0] or "")


def is_clip(c) -> bool:
    return c[1].endswith("/interactions")


def is_music(c) -> bool:
    return "streamGenerateContent" in c[1]


def make(tmp_path, lines, characters=None, fail=None, budget=None, **project):
    """A project with its beats already written (no storyboard call), one beat per line."""
    fake = FakeGemini(fail=fail)
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json"), budget), session=fake, log=lambda *a: None)
    p = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
    p["scenes"] = [{"id": f"{p['id']}-b{i + 1}", "index": i + 1, "title": f"Beat {i + 1}", "narrationText": line,
                    "translationText": f"第{i + 1}拍", "visualPrompt": "A hare under a tree",
                    "motionPrompt": "The hare hops left to right", "backgroundTone": "daylight-paper",
                    "musicMood": "heroic-warm", "referenceMode": "full", "durationSec": 8, "keyframeStatus": "idle",
                    "videoStatus": "idle", "motionMode": "cutout-2d", "narrationStatus": "idle"}
                   for i, line in enumerate(lines)]
    if characters:
        p["characters"] = characters
        for s in p["scenes"]:
            s["characterIds"] = [c["id"] for c in characters]
    p.update(project)
    return Studio(p, str(tmp_path), ai, log=lambda *a: None), fake


CAST = [{"id": "hare", "name": "Hare", "role": "Boaster", "description": "A brown hare.", "referenceSheetStatus": "idle"},
        {"id": "tortoise", "name": "Tortoise", "role": "Hero", "description": "A green tortoise.",
         "referenceSheetStatus": "idle"}]


def no_generating(p) -> bool:
    flags = [p.get("referenceSheetStatus"), p.get("musicStatus")]
    flags += [c.get("status") for c in (p.get("musicCues") or {}).values()]
    flags += [c.get("referenceSheetStatus") for c in p.get("characters") or []]
    flags += [s.get(k) for s in p["scenes"] for k in ("narrationStatus", "keyframeStatus", "videoStatus")]
    return "generating" not in flags


# --------------------------------------------------------------------------- A4: the parameters Auto Produce forces


def test_auto_produce_forces_its_parameters(tmp_path):
    st, _ = make(tmp_path, ["The hare ran."], imageQuality="standard", videoClipDuration="8s")
    st.p.pop("voiceName")
    st.p.pop("useSearchGrounding", None)
    run(st, stages=())
    assert (st.p["imageQuality"], st.p["videoClipDuration"], st.p["voiceName"]) == ("high", "auto", "Zephyr")
    assert st.p["useSearchGrounding"] is True  # absent: on
    st.p["useSearchGrounding"] = None  # a stored null is not undefined: it stays off
    st.p["voiceName"] = "Puck"
    run(st, stages=())
    assert st.p["useSearchGrounding"] is None and st.p["voiceName"] == "Puck"


def test_stored_null_grounding_sends_no_search(tmp_path):
    fake = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(), session=fake, log=lambda *a: None)
    proj = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
    proj["useSearchGrounding"] = None
    run(Studio(proj, str(tmp_path), ai, log=lambda *a: None), stages=("storyboard",), mode="fresh-rebuild")
    assert not any("googleSearch" in text(c[2].get("tools")) for c in fake.calls if c[2])


# --------------------------------------------------------------------------- A1: the clip step only animates


def test_clip_step_animates_keyframed_beats_only(tmp_path):
    """A keyframe that failed leaves its beat without a clip until the next run: the clip step never draws, voices or
    splits, and asks for each clip at the 'auto' length even when the project says 8s."""
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked.", "The fox watched."],
                    fail=lambda m, u, b: "banana" in (m or "") and '\\"Beat 2\\"' in text(b),
                    videoClipDuration="8s")
    run(st, stages=("voices", "sheets", "keyframes", "videos"))
    p = st.p
    first_clip = next(i for i, c in enumerate(fake.calls) if is_clip(c))
    assert not any("banana" in c[0] or is_tts(c) or is_split(c) for c in fake.calls[first_clip:])
    clips = [c for c in fake.calls if is_clip(c)]
    assert len(clips) == 2
    b2 = p["scenes"][1]
    assert b2["keyframeStatus"] == "error" and not b2.get("videoClipUrl") and b2["videoStatus"] == "idle"
    want = [max(3, min(15, math.ceil(s["narrationDurationSec"] + 0.9))) for s in (p["scenes"][0], p["scenes"][2])]
    assert [c[2]["response_format"]["duration"] for c in clips] == [f"{w}s" for w in want]  # not the project's 8s
    assert p["coverImage"] == p["scenes"][0]["keyframeImage"]  # prev.coverImage || the first keyframe


# --------------------------------------------------------------------------- A2: auto-split in the narration step


def test_auto_split_nests_three_levels_the_button_two(tmp_path):
    st, fake = make(tmp_path / "auto", [LONG])
    run(st, stages=("voices",))
    assert sum(map(is_split, fake.calls)) == 1 + 2 + 4
    assert len(st.p["scenes"]) == 8 and all(s["narrationStatus"] == "ready" for s in st.p["scenes"])
    assert all(s["id"].startswith(f"{st.p['id']}-split-") for s in st.p["scenes"])
    btn, fake2 = make(tmp_path / "button", [LONG])
    btn.stage1_voices()
    assert sum(map(is_split, fake2.calls)) == 1 + 2
    assert len(btn.p["scenes"]) == 4


def test_auto_split_locks_sub_beats_at_voice_plus_one_second(tmp_path, monkeypatch):
    real = S.measure_audio_duration
    monkeypatch.setattr(S, "measure_audio_duration", lambda url: 8.05 if real(url) < 13 else real(url))
    st, _ = make(tmp_path / "auto", ["The hare ran fast. " * 8 + "The end."])
    run(st, stages=("voices",))
    subs = st.p["scenes"]
    assert len(subs) >= 2 and all(s["narrationDurationSec"] == 8.05 and s["durationSec"] == 10 for s in subs)
    assert all("oneTakeTrackId" not in s and "pauseAfterSec" not in s for s in subs)
    btn, _ = make(tmp_path / "button", ["The hare ran fast. " * 8 + "The end."])
    btn.stage1_voices()
    assert all(s["durationSec"] == 9 for s in btn.p["scenes"])  # StageStoryBeats: ceil(d + 0.9)


@pytest.mark.parametrize("what", ["split", "sub-voice"])
def test_a_failed_split_ends_the_run(tmp_path, what):
    """Paperwing's splitOverLengthBeat has no try: a failed split or sub-beat voice reaches the run's catch, the run
    ends with an error, and nothing after it (sheets, keyframes, clips, cues) is paid for."""
    tts = []

    def fail(m, u, b):
        if what == "split":
            return "Split this single storybook scene" in text(b)
        if "tts" in (m or ""):
            tts.append(1)
            return len(tts) > 1  # the One-Take take works; the first sub-beat's voice fails
        return False
    st, fake = make(tmp_path, ["The hare ran.", LONG], characters=[dict(c) for c in CAST], fail=fail)
    with pytest.raises(GeminiError):
        run(st)
    assert any(is_split(c) for c in fake.calls)
    assert not any("banana" in c[0] or is_clip(c) or is_music(c) for c in fake.calls)
    assert no_generating(st.p)
    if what == "split":  # the long beat keeps its take
        assert len(st.p["scenes"]) == 2 and st.p["scenes"][1]["narrationStatus"] == "ready"


def test_split_failure_in_the_button_marks_the_beat(tmp_path):
    st, fake = make(tmp_path, ["The hare ran.", LONG], fail=lambda m, u, b: "Split this single" in text(b))
    st.stage1_voices()
    assert st.p["scenes"][1]["narrationStatus"] == "error" and "fake failure" in st.p["scenes"][1]["narrationError"]


def test_an_empty_split_keeps_the_long_beat(tmp_path, monkeypatch):
    monkeypatch.setattr(Studio, "_split_beats", lambda self, scene, parts=None: [])
    st, _ = make(tmp_path / "auto", [LONG])
    run(st, stages=("voices",))
    assert len(st.p["scenes"]) == 1 and st.p["scenes"][0]["narrationStatus"] == "ready"
    btn, _ = make(tmp_path / "button", [LONG])
    btn.stage1_voices()
    assert btn.p["scenes"][0]["narrationStatus"] == "error"


# --------------------------------------------------------------------------- A3: no sheets drawn in the keyframe step


def test_keyframe_step_sends_a_failed_sheet_as_words_only(tmp_path):
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked."], characters=[dict(c) for c in CAST],
                    fail=lambda m, u, b: "banana" in (m or "") and "CHARACTER SPECIFICATION" in text(b)
                    and "A green tortoise." in text(b))
    run(st, stages=("sheets", "keyframes"))
    sheets = [c for c in fake.calls if "CHARACTER SPECIFICATION" in text(c[2])]
    assert len(sheets) == 2  # one each; the tortoise's failure is not retried for the keyframes
    tortoise = next(c for c in st.p["characters"] if c["id"] == "tortoise")
    assert tortoise["referenceSheetStatus"] == "error" and not tortoise.get("referenceSheetImage")
    kf = [c for c in fake.calls if is_keyframe(c)]
    assert len(kf) == 2
    parts = kf[0][2]["contents"][0]["parts"]
    assert sum("inlineData" in x for x in parts) == 1  # the hare's sheet; the tortoise in words
    assert "A green tortoise." in text(kf[0][2])


def test_keyframe_button_draws_missing_sheets_first(tmp_path):
    st, fake = make(tmp_path, ["The hare ran."], characters=[dict(c) for c in CAST])
    st.stage3_keyframes()
    assert sum(1 for c in fake.calls if "CHARACTER SPECIFICATION" in text(c[2])) == 2
    assert not st.p.get("coverImage")  # only Auto Produce sets the cover


# --------------------------------------------------------------------------- A5: no retries unless asked


def test_calls_are_not_retried_by_default(monkeypatch):
    """@google/genai 3.7.0 without retryOptions makes one attempt; Client(retries=N) is the opt-in deviation."""
    slept = []
    monkeypatch.setattr(genai.time, "sleep", slept.append)

    def flaky():  # busy twice, then a real answer
        fake = FakeGemini(fail=lambda m, u, b: len(fake.calls) <= 2, fail_status=503)
        return fake
    fake = flaky()
    with pytest.raises(GeminiError, match="503"):
        Client(api_key="t", session=fake, log=lambda *a: None).generate_content("gemini-3.8-flash-tts", "Hello.")
    assert len(fake.calls) == 1 and not slept
    fake = flaky()
    out = Client(api_key="t", session=fake, log=lambda *a: None, retries=3).generate_content("gemini-3.8-flash-tts",
                                                                                             "Hello.")
    assert len(fake.calls) == 3 and slept == [15, 30] and out["candidates"]

    class Down:
        calls = []

        def post(self, *a, **k):
            self.calls.append(1)
            raise ConnectionError("no route")
    down = Down()
    with pytest.raises(GeminiError, match="network error"):
        Client(api_key="t", session=down, log=lambda *a: None).generate_content("gemini-3.8-flash-tts", "Hello.")
    assert len(down.calls) == 1


# --------------------------------------------------------------------------- A6: no cast list (one project sheet)


def test_legacy_sheet_failure_is_not_fatal_and_style_only_uses_the_beat_before(tmp_path):
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked.", "The fox watched."],
                    fail=lambda m, u, b: "banana" in (m or "") and ("visual development reference sheet" in text(b)
                                                                    or '\\"Beat 2\\"' in text(b)))
    for s in st.p["scenes"]:
        s["referenceMode"] = "style-only"
    run(st, stages=("sheets", "keyframes"))
    p = st.p
    assert p["referenceSheetStatus"] == "error" and "fake failure" in p["referenceSheetError"]
    assert [bool(s.get("keyframeImage")) for s in p["scenes"]] == [True, False, True]
    kf3 = [c for c in fake.calls if is_keyframe(c) and '\\"Beat 3\\"' in text(c[2])][0]
    assert sum("inlineData" in x for x in kf3[2]["contents"][0]["parts"]) == 0  # beat 2 (just before) has none


# --------------------------------------------------------------------------- B1 and the cue bookkeeping


def _cue_project(tmp_path, fail=None):
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked."], fail=fail)
    st.p["scenes"][1]["musicMood"] = "somber-tense"
    st.p["musicCues"] = {"heroic-warm": {"prompt": "HEROIC PROMPT", "status": "idle"},
                         "somber-tense": {"prompt": "SOMBER PROMPT", "status": "idle"}}
    return st, fake


def test_auto_music_fills_music_audio_from_the_first_cue_it_gets(tmp_path):
    fail = lambda m, u, b: "streamGenerateContent" in u and "HEROIC PROMPT" in text(b)  # noqa: E731
    st, _ = _cue_project(tmp_path / "auto", fail)
    run(st, stages=("music",))
    p = st.p
    assert p["musicCues"]["heroic-warm"]["status"] == "error"
    assert p["musicAudio"] == p["musicCues"]["somber-tense"]["audio"] and p["musicStatus"] == "ready"
    assert resolve_audio_for_mood(p, "heroic-warm")["key"] == "legacy-default"
    btn, _ = _cue_project(tmp_path / "button", fail)
    btn.stage5_music()
    assert not btn.p.get("musicAudio")  # the Screening Room button keeps musicAudio for heroic-warm only


def test_cue_updates_store_the_derived_prompt(tmp_path):
    st, _ = make(tmp_path, ["The hare ran."])
    st.p["musicCues"] = {"somber-tense": {"prompt": "", "status": "idle"}}
    st._cue("somber-tense", {"status": "error", "error": "x"})
    want = derive_default_mood_prompt(st.p["musicPrompt"], "somber-tense", "en")
    assert want and st.p["musicCues"]["somber-tense"] == {"prompt": want, "status": "error", "error": "x"}


def test_a_stopped_run_leaves_nothing_generating(tmp_path):
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked."], characters=[dict(c) for c in CAST],
                    budget=0.2)
    with pytest.raises(StopRun):
        run(st)
    assert no_generating(st.p)


# --------------------------------------------------------------------------- the stage buttons (A7, A9, A10)


def test_sub_beat_fallbacks_differ_between_auto_produce_and_the_buttons(tmp_path):
    st, _ = make(tmp_path, ["The hare ran."])
    parent = dict(st.p["scenes"][0], backgroundTone="moonlit-indigo", musicMood="somber-tense",
                  referenceMode="style-only")
    beats = [{"title": "A", "narrationText": "a", "backgroundTone": "daylight-paper", "musicMood": "",
              "referenceMode": "", "durationSec": "7.5"},
             {"title": "B", "narrationText": "b", "backgroundTone": "warm-dusk", "durationSec": None}]
    auto = st._sub_scenes(beats, parent, "auto")
    btn = st._sub_scenes(beats, parent, "story-beats")
    assert [s["backgroundTone"] for s in auto] == ["moonlit-indigo", "warm-dusk"]
    assert [s["backgroundTone"] for s in btn] == ["daylight-paper", "warm-dusk"]
    assert [s["referenceMode"] for s in auto] == ["style-only", "style-only"]
    assert [s["referenceMode"] for s in btn] == ["auto", "auto"]
    assert [s["musicMood"] for s in auto] == ["heroic-warm", "somber-tense"]  # "" ?? parent -> "" -> default
    assert [s["musicMood"] for s in btn] == ["somber-tense", "somber-tense"]  # "" || parent
    assert [s["durationSec"] for s in auto] == [7.5, 6] and [s["durationSec"] for s in btn] == [7.5, 8]
    motion = st._sub_scenes(beats, parent, "motion", also_render_video=True)
    assert motion[0]["id"].startswith(f"{st.p['id']}-auto-") and motion[0]["videoStatus"] == "generating"


def test_render_all_clips_button_skips_beats_that_have_one(tmp_path):
    st, fake = make(tmp_path, ["The hare ran.", "The tortoise walked."])
    run(st, stages=("voices", "sheets", "keyframes", "videos"))
    n = len(fake.calls)
    st.p["scenes"][0]["narrationText"] = "The hare ran away."  # clip now stale: Auto Produce redoes it
    st.p["scenes"][0]["recordedNarrationText"] = "The hare ran away."
    st.stage4_videos()
    assert len(fake.calls) == n
    run(st, stages=("videos",))
    assert sum(map(is_clip, fake.calls[n:])) == 1


def test_regenerate_all_sheets_anchors_on_the_sheets_held_before(tmp_path):
    st, fake = make(tmp_path, ["The hare ran."], characters=[dict(c) for c in CAST])
    st.stage2_cast_sheets()
    first = [c for c in fake.calls if "CHARACTER SPECIFICATION" in text(c[2])]
    assert "inlineData" not in text(first[0][2]) and "inlineData" in text(first[1][2])
    old = {c["id"]: open(st.path(c["referenceSheetImage"]), "rb").read() for c in st.characters()}
    n = len(fake.calls)
    st.stage2_cast_sheets(only_missing=False)
    redo = [c for c in fake.calls[n:] if "CHARACTER SPECIFICATION" in text(c[2])]
    import base64
    sent = [base64.b64decode(next(x["inlineData"]["data"] for x in c[2]["contents"][0]["parts"] if "inlineData" in x))
            for c in redo]
    # the hare (owner of the craft anchor) is anchored on the tortoise's sheet, the tortoise on the hare's old one
    assert sent == [old["tortoise"], old["hare"]]


def test_custom_story_carries_paperwings_new_project_fields():
    p = custom_project("The Tortoise & the Hare!", "龟兔赛跑", "zh", STORY)
    assert p["activeAudioLocale"] == "zh" and p["castLocked"] is False
    assert p["archiveRef"] == {"series": "custom", "project": "the-tortoise-the-hare", "autoSave": False}
    assert p["scenes"][0]["referenceMode"] == "auto"
