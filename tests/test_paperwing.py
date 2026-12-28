"""Tests for the Paperwing Studio port (paperwing/), offline against tests/paperwing_fake.py."""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing import pipeline as P  # noqa: E402
from paperwing.audio_param import AudioParam  # noqa: E402
from paperwing.genai import Client, Ledger, StopRun  # noqa: E402
from paperwing.measure import compute_target_video_duration_sec, measure_audio_duration  # noqa: E402
from paperwing.moods import compute_music_transition_profile, get_active_project_moods  # noqa: E402
from paperwing.studio import Studio, custom_project, pilot_project, run  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step. "
         "Halfway there the hare lay down in the shade. Soon he was fast asleep. "
         "The tortoise passed him without a sound. She kept going all afternoon. "
         "The hare woke as the sun went down. He ran as fast as he could. "
         "But the tortoise was already at the oak. Slow and steady wins the race.")


def test_js_number_helpers():
    assert P.to_fixed(1.005) == "1.00" and P.to_fixed(2.675) == "2.67" and P.to_fixed(0.125) == "0.13"
    assert P.js_round(2.5) == 3 and P.js_round(-2.5) == -2 and P.js_round(-0.5) == 0
    assert P.kebab("  Jing Wei--Bird ") == "jing-wei-bird" and P.kebab("Hare") == "hare"


def test_speech_estimates_and_target_durations():
    assert P.estimate_speech_seconds_server("", "en") == 5
    assert P.estimate_speech_seconds_server("one two three", "en") == 3
    assert P.estimate_speech_seconds_server("w " * 30, "en") == math.ceil(30 / 2.15 + 0.6)
    assert P.estimate_speech_seconds_server("精" * 31, "zh") == math.ceil(31 / 3.1 + 0.6)
    assert compute_target_video_duration_sec({"narrationDurationSec": 7.3}, "auto", "en") == 9
    assert compute_target_video_duration_sec({"narrationDurationSec": 9.1}, "auto", "en") == 10  # ceil(9.1 + 0.9)
    assert compute_target_video_duration_sec({"durationSec": 6.2, "narrationText": "a b"}, "auto", "en") == 7
    assert compute_target_video_duration_sec({"narrationDurationSec": 14.5}, "auto", "en") == 15
    assert compute_target_video_duration_sec({"durationSec": 6, "narrationText": "a b"}, "8s", "en") == 8
    assert P.normalize_omni_duration_sec(2) == 3 and P.normalize_omni_duration_sec("12s") == 12
    assert P.normalize_omni_duration_sec(None) == 6


def test_audio_param_matches_web_audio_semantics():
    g = AudioParam(0.0001, 1000, 5000)
    g.set_value_at_time(0.2, 0.0)
    g.linear_ramp_to_value_at_time(1.0, 1.0)
    g.advance(0.5)
    assert abs(g.value_at(0.5) - 0.6) < 1e-9
    cur = g.value_at(0.5)
    g.cancel_scheduled_values(0.5)  # the ramp to 1.0 at t=1 is gone ...
    g.set_value_at_time(cur, 0.5)
    g.linear_ramp_to_value_at_time(0.0, 1.5)
    out = g.finish()
    assert abs(out[250] - 0.4) < 1e-6  # ... but the part already played keeps it
    assert abs(out[1000] - 0.3) < 1e-6 and abs(out[1499] - 0.0006) < 1e-3 and out[3000] == 0.0
    g2 = AudioParam(0.5, 1000, 100)
    g2.set_value_at_time(0.1, 0.05)
    g2.set_value_at_time(0.9, 0.05)  # same type, same time: replaces
    assert len(g2.events) == 1 and abs(g2.finish()[60] - 0.9) < 1e-6 and g2.out[10] == 0.5


def test_music_transitions():
    assert compute_music_transition_profile("heroic-warm", "somber-tense")["kind"] == "v-fade"
    assert compute_music_transition_profile("heroic-warm", "joyful-finale")["kind"] == "crossfade"
    assert compute_music_transition_profile(None, "joyful-finale")["kind"] == "hold"
    p = {"scenes": [{"musicMood": "joyful-finale"}, {"musicMood": "x"}]}
    assert get_active_project_moods(p) == ["heroic-warm", "joyful-finale"]


def test_silence_valleys_on_speech():
    from paperwing_fake import speech_wav, scene_timings
    pcm = P.parse_wav_pcm16(speech_wav("One two three four. Five six seven. Eight nine."))
    v = P.detect_silence_valleys(pcm)["valleys"]
    t = scene_timings(["One two three four.", "Five six seven.", "Eight nine."])
    mids = [x["midpointSec"] for x in v]
    for (_, end), (start, _) in zip(t, t[1:]):
        assert any(abs(m - (end + start) / 2) < 0.06 for m in mids)


def test_pronunciation_guide():
    g = P.apply_pronunciation_guide("精卫衔石", "精卫=jīng wèi，衔 (xián)")
    assert g["spokenText"] == "jīng wèi衔石" and g["phoneticHint"] == "衔 (xián)"


def test_pilots_load():
    p = pilot_project("pilot-jingwei")
    assert p["voiceName"] == "Kore" and p["language"] == "zh" and p["sourceText"]
    assert pilot_project("pilot-kuafu")["voiceName"] == "Charon"


def test_budget_stop(tmp_path):
    from paperwing_fake import FakeGemini
    ledger = Ledger(str(tmp_path / "spend.json"), budget_usd=0.01)
    ai = Client(api_key="test", ledger=ledger, session=FakeGemini(), log=lambda *a: None)
    with pytest.raises(StopRun):
        P.generate_storyboard(ai, "T", "T", "en", STORY)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    from paperwing_fake import FakeGemini
    out = str(tmp_path_factory.mktemp("pw"))
    fake = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(os.path.join(out, "spend.json")), session=fake, log=lambda *a: None)
    st = Studio(custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY), out, ai, log=lambda *a: None)
    run(st)
    return st, fake, out


def test_studio_end_to_end(made):
    st, fake, out = made
    p = st.p
    models = [c[0] for c in fake.calls]
    # Stage 1: the over-long first beat was split by the storyboard itself (est > 13.8 s)
    assert any("Split this single storybook scene" in json.dumps(c[2]) for c in fake.calls[:3])
    assert all(P.estimate_speech_seconds_server(s["narrationText"], "en") <= 13.8 for s in p["scenes"])
    assert [c["id"] for c in p["characters"]] == ["hare", "tortoise"]
    assert all(set(s.get("characterIds", [])) <= {"hare", "tortoise"} for s in p["scenes"])
    # One-Take: master tracks and slices that tile them
    assert p.get("masterNarrationTracks")
    sliced = [s for s in p["scenes"] if s.get("oneTakeTrackId")]
    assert len(sliced) >= len(p["scenes"]) - 1
    for s in p["scenes"]:
        assert s["narrationAudio"] and os.path.isfile(os.path.join(out, s["narrationAudio"]))
        assert s["durationSec"] == max(3, min(15, math.ceil(s["narrationDurationSec"] + 0.9)))
    # Stage 2: one sheet per character; the second is anchored on the first
    sheet_calls = [c for c in fake.calls if "banana" in c[0] and "reference sheet strictly for ONE" in json.dumps(c[2])]
    assert len(sheet_calls) == 2
    assert "inlineData" in json.dumps(sheet_calls[1][2]["contents"][0]["parts"][0])
    # Stage 3 and 4: every beat has a keyframe and a clip as long as its voice + 0.9 s, rounded up
    for s in p["scenes"]:
        assert s["keyframeImage"] and s["videoClipUrl"] and s["motionMode"] == "ai-video"
        assert s["videoDurationSec"] == compute_target_video_duration_sec(s, "auto", "en")
    vids = [c for c in fake.calls if c[1].endswith("/interactions")]
    assert len(vids) == len(p["scenes"])
    tagged = [s for s in p["scenes"] if s.get("characterIds")]
    assert tagged and all(v[2]["model"] == "gemini-omni-1.2-flash" for v in vids)
    # Stage 5: a cue per active mood
    moods = get_active_project_moods(p)
    assert all(p["musicCues"][m].get("audio") for m in moods)
    assert models.count("lyria-3-clip-preview") == len(moods)
    assert st.ai.ledger.total > 0


def test_resume_does_nothing_new(made):
    st, fake, out = made
    n = len(fake.calls)
    run(Studio.open(out, st.ai, log=lambda *a: None))
    assert len(fake.calls) == n


def test_film_timeline_and_audio(made):
    from paperwing.cinema import Film, TITLE_CARD_DURATION_SEC, END_CARD_DURATION_SEC
    st, _, out = made
    film = Film(st.p, out, log=lambda *a: None)
    assert abs(film.total - (TITLE_CARD_DURATION_SEC + sum(a["durationSec"] for a in film.assets)
                             + END_CARD_DURATION_SEC)) < 1e-9
    for t in (0.0, 1.0, 2.5, film.starts[1] + 0.3, film.starts[-1] + 1.0, film.end_start + 0.5, film.total - 0.01):
        f = film.frame(t)
        assert f.shape == (720, 1280, 4) and f[..., :3].std() > 1
    mix = film.audio()
    assert mix.shape == (int(math.ceil(film.total * 48000)), 2) and np.abs(mix).max() <= 1.0
    # narration is audible inside the first scene; music alone is quiet at the very start
    s0 = int(film.starts[0] * 48000)
    assert np.abs(mix[s0:s0 + 48000 * 2]).max() > 0.2
    assert np.abs(mix[:2400]).max() < 0.05


def test_the_opt_in_peak_limit_only_touches_the_peaks(made):
    from paperwing.cinema import Film, limit_peaks
    rng = np.random.default_rng(1)
    quiet = rng.uniform(-0.3, 0.3, (48000, 2))
    assert limit_peaks(quiet, -2.0) is quiet  # nothing above the ceiling: the mix is left as it is
    loud = quiet.copy()
    loud[20000:20010] = 0.99  # one short loud peak
    out = limit_peaks(loud, -2.0)
    assert np.abs(out).max() <= 10 ** (-2 / 20) + 1e-12
    assert np.array_equal(out[:15000], loud[:15000]) and np.array_equal(out[25000:], loud[25000:])  # only near it
    st, _, out_dir = made
    plain = Film(st.p, out_dir, log=lambda *a: None).audio()
    ceiling = 20 * np.log10(np.abs(plain).max()) - 3  # 3 dB under the fake film's loudest sample
    limited = Film(st.p, out_dir, log=lambda *a: None, peak_limit=ceiling).audio()
    assert np.abs(limited).max() <= 10 ** (ceiling / 20) + 1e-6


def test_a_caption_line_never_starts_with_a_closing_mark():
    """Chinese captions wrap between any two characters; a closing mark stays on the line before (愚公 v22 beat 6
    had a line "、王屋？”", beat 31 a lone "。"), an opening mark goes down with its word, English is untouched."""
    from paperwing.cinema import keep_punctuation_attached
    assert keep_punctuation_attached(["要搬走太行", "、王屋？”"]) == ["要搬走太行、", "王屋？”"]
    assert keep_punctuation_attached(["他们一筐一筐地挑着土", "。"]) == ["他们一筐一筐地挑着土。"]
    assert keep_punctuation_attached(["智叟笑着说：“", "你太老了”"]) == ["智叟笑着说：", "“你太老了”"]
    assert keep_punctuation_attached(["他说：", "”好。"]) == ["他说：”", "好。"]
    english = ["The old man said, “We will dig,", "and our children will dig after us.”"]
    assert keep_punctuation_attached(english) == english
    assert keep_punctuation_attached(["一行"]) == ["一行"]


def test_a_chinese_captions_last_line_never_holds_one_or_two_characters():
    """A filled Chinese caption could end on a line like "了。”" (渔夫 beat 26); its last two lines are split again,
    at a sentence's end near the middle if there is one, else a comma, else evenly. English is untouched."""
    from paperwing.cinema import balance_last_line, wrap_canvas_text

    class Mono:  # every character 28 px wide
        def measure_text(self, t):
            return 28 * len(t)

    ctx = Mono()
    w = 28 * 24
    # 渔夫 beat 15: the question and its answer stay together, the flounder's reply goes down whole
    text = "比目鱼问：“她想要什么？”渔夫小声说：“一座小房子。”比目鱼说：“回家去吧，她已经有了。”"
    assert wrap_canvas_text(ctx, text, 28 * (len(text) - 4)) == ["比目鱼问：“她想要什么？”渔夫小声说：“一座小房子。”",
                                                                 "比目鱼说：“回家去吧，她已经有了。”"]  # not "有了。”"
    # no sentence end near the middle: a comma
    lines = balance_last_line(ctx, ["只有老伴不放心她包着蓝头巾，指指门口的小土堆你连这", "个。"], w)
    assert lines == ["只有老伴不放心她包着蓝头巾，", "指指门口的小土堆你连这个。"]
    # no mark at all: the most even split that fits
    assert balance_last_line(ctx, ["一" * 24, "二三"], w) == ["一" * 13, "一" * 11 + "二三"]
    # three characters or more, one line, or English: untouched
    assert balance_last_line(ctx, ["一" * 24, "二三四"], w) == ["一" * 24, "二三四"]
    assert balance_last_line(ctx, ["一行"], w) == ["一行"]
    english = "The old man said, we will dig, and our children will dig after us, and theirs after them."
    assert wrap_canvas_text(ctx, english, 28 * (len(english) - 6))[-1] == "them."


def test_the_opt_in_loudness_target_brings_the_film_to_it(tmp_path):
    """"loudnessTarget" scales the mix to the target before the peak limiter, measured as the review measures it."""
    from paperwing.cinema import Film, measure_loudness, resolve_loudness
    t = np.arange(48000 * 4) / 48000
    tone = (0.05 * np.sin(2 * np.pi * 440 * t))[:, None].repeat(2, axis=1)
    before = measure_loudness(tone, str(tmp_path))
    assert before is not None and before < -20
    film = Film.__new__(Film)
    film.loudness, film.log = -14.0, (lambda *a: None)
    after = measure_loudness(film.match_loudness(tone, str(tmp_path)), str(tmp_path))
    assert abs(after - -14.0) < 0.3
    assert resolve_loudness({}) is None and resolve_loudness({"loudnessTarget": -14}) == -14.0
    assert resolve_loudness({"loudnessTarget": -14}, "off") is None and resolve_loudness({}, -16) == -16.0
    assert resolve_loudness({"loudnessTarget": -40}) is None  # out of range: the mix as it comes


def test_the_opt_in_title_order_leads_an_english_film_with_its_english_title():
    """Paperwing's cards lead with the Chinese title ("nativeTitle") whatever the narration's language; "titleOrder":
    "narration" leads with the narration's title on a non-Chinese film, and changes nothing on a Chinese one."""
    from paperwing.cinema import _titles, resolve_title_order
    en, zh = "Jack and the Beanstalk", "杰克与魔豆"
    assert _titles("bilingual", en, zh, "en") == (zh, en)  # Paperwing's
    assert _titles("bilingual", en, zh, "en", "narration") == (en, zh)
    assert _titles("en", en, zh, "en", "narration") == (en, None) and _titles("en", en, zh, "en") == (en, None)
    assert _titles("bilingual", "Houyi", "后羿射日", "zh", "narration") == _titles("bilingual", "Houyi", "后羿射日", "zh")
    assert _titles("bilingual", en, en, "en", "narration") == (en, None)
    assert resolve_title_order({}) is None and resolve_title_order({"titleOrder": "narration"}) == "narration"
    assert resolve_title_order({"titleOrder": "narration"}, "off") is None
    assert resolve_title_order({}, "narration") == "narration" and resolve_title_order({"titleOrder": True}) is None


def test_the_manifest_title_order_is_saved_with_the_film():
    from paperwing.manifest import ManifestError, apply_title_order, title_order_from
    p, logs = {}, []
    assert not apply_title_order(p, {}, logs.append) and p == {}
    assert apply_title_order(p, {"title_order": "narration"}, logs.append) and p["titleOrder"] == "narration"
    assert not apply_title_order(p, {"title_order": "narration"}, logs.append)
    assert apply_title_order(p, {"title_order": False}, logs.append) and "titleOrder" not in p
    with pytest.raises(ManifestError):
        title_order_from({"title_order": "english"})


def test_peak_limit_lowers_its_ceiling_until_the_encoded_film_is_under_minus_1_dbtp(tmp_path):
    from paperwing.cinema import fit_true_peak, encoded_true_peak
    rng = np.random.default_rng(2)
    mix = rng.uniform(-0.3, 0.3, (48000 * 2, 2))
    mix[30000:30400] = rng.uniform(-1.0, 1.0, (400, 2))  # a loud burst
    seen, logs = [], []

    def overshooting_encoder(m):  # a stand-in for AAC: 1.2 dB over the mix's loudest sample
        seen.append(20 * np.log10(np.abs(m).max()))
        return round(seen[-1] + 1.2, 1)

    out = fit_true_peak(mix, -2.0, str(tmp_path), logs.append, measure=overshooting_encoder)
    assert out.dtype == np.float32 and len(seen) == 2  # measured at -2 (true peak -0.8), lowered once, measured again
    assert abs(seen[0] + 2.0) < 1e-3 and seen[1] + 1.2 <= -1.0 and "instead of -2.00" in logs[0]
    calm = lambda m: -1.5  # already under -1: the mix is limited at the manifest's ceiling and nothing more
    assert np.array_equal(fit_true_peak(mix, -2.0, str(tmp_path), logs.append, measure=calm),
                          fit_true_peak(mix, -2.0, str(tmp_path), logs.append, measure=lambda m: None))
    # the real measurement: the soundtrack encoded as the export encodes it (Opus and AAC), read by ffmpeg's meter
    half = (mix * 0.5).astype(np.float32)  # loudest sample about -6 dBFS
    tp = encoded_true_peak(half, str(tmp_path))
    assert tp is not None and -8.0 < tp < 0.0 and os.listdir(tmp_path) == []


def test_pilot_run_keeps_paperwings_storyboard(tmp_path):
    from paperwing_fake import FakeGemini
    fake = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json")), session=fake, log=lambda *a: None)
    st = Studio(pilot_project("pilot-red-riding-hood"), str(tmp_path), ai, log=lambda *a: None)
    run(st)
    p = st.p
    assert not any("scenes" in json.dumps((c[2].get("generationConfig") or {}).get("responseSchema") or {})[:200]
                   for c in fake.calls if c[2] and "generationConfig" in c[2] and "tts" not in c[0])
    assert p["scenes"][0]["keyframeImage"].startswith("/src/assets/images/")  # the pilot's own art is kept
    assert P.resolve_image_to_inline_data(p["scenes"][0]["keyframeImage"])["mimeType"] == "image/jpeg"
    assert all(s.get("videoClipUrl") for s in p["scenes"])
    first_video = next(c for c in fake.calls if c[1].endswith("/interactions"))
    assert len(first_video[2]["input"]) == 3  # frame 0 + Red's sheet + the prompt
    from paperwing.cinema import Film
    film = Film(p, str(tmp_path), log=lambda *a: None)
    assert film.assets[0]["visual"].is_video and film.frame(1.0).shape == (720, 1280, 4)


def test_manifest_dry_run(tmp_path):
    from paperwing.manifest import run as run_manifest
    here = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs")
    for name in ("pw_jingwei_r3", "pw_kuafu_r3", "pw_red_r3", "pw_tortoise_r3", "pw_red_r3_parallel"):
        r = run_manifest(os.path.join(here, name + ".json"), str(tmp_path / name), dry_run=True, log=lambda *a: None)
        assert 3 < r["estimated_usd"] < 16 and r["spent_usd"] == 0


def test_fresh_rebuild_redirects_a_pilot_once(tmp_path):
    """Auto Produce "Fresh rebuild" re-runs the Director on the pilot's manuscript; a resumed manifest run does not."""
    from paperwing_fake import FakeGemini
    from paperwing import manifest as M
    fake = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json")), session=fake, log=lambda *a: None)
    st = Studio(pilot_project("pilot-kuafu"), str(tmp_path), ai, log=lambda *a: None)
    old_ids = [s["id"] for s in st.p["scenes"]]
    run(st, mode="fresh-rebuild")
    p = st.p
    director = [c for c in fake.calls if "master children's picture-book director" in json.dumps(c[2])]
    assert len(director) == 1
    body = director[0][2]
    assert "5 to 8 cohesive visual beats" in body["systemInstruction"]["parts"][0]["text"]
    assert body["contents"][0]["parts"][0]["text"].startswith("Story Title: Kuafu Chases the Sun (夸父逐日)\nNative Language: Chinese (Mandarin)\nSource Story:\n远古时候")
    assert not set(old_ids) & {s["id"] for s in p["scenes"]}
    assert all(s["id"].startswith("pilot-kuafu-s-") for s in p["scenes"])
    assert p["autoProduce"]["mode"] == "fresh-rebuild"
    assert all(s.get("videoClipUrl") and s.get("keyframeImage") and not s["keyframeImage"].startswith("/src/")
               for s in p["scenes"])
    # the manifest's second pass continues as "Complete Missing Steps" and finds nothing to do
    assert M.run_mode({"mode": "fresh-rebuild"}, p) == "smart-complete"
    n = len(fake.calls)
    run(Studio.open(str(tmp_path), ai, log=lambda *a: None), mode=M.run_mode({"mode": "fresh-rebuild"}, p))
    assert len(fake.calls) == n


def test_grounding_default_differs_between_button_and_auto_produce(tmp_path):
    """Unset useSearchGrounding: the Story Beats button sends Boolean(undefined) = no grounding; Auto Produce's
    resolveAutoParameters turns it on."""
    from paperwing_fake import FakeGemini

    def grounding_calls(mode):
        fake = FakeGemini()
        ai = Client(api_key="test", ledger=Ledger(str(tmp_path / f"{mode}.json")), session=fake, log=lambda *a: None)
        proj = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
        assert proj.get("useSearchGrounding") is None
        st = Studio(proj, str(tmp_path / mode), ai, log=lambda *a: None)
        if mode == "button":
            st.stage1_storyboard()
        else:
            run(st, stages=("storyboard",), mode="fresh-rebuild")
        return [c[2].get("tools") for c in fake.calls if "Verify the canonical source text" in json.dumps(c[2])]

    assert grounding_calls("button") == []
    assert grounding_calls("auto") == [[{"googleSearch": {}}]]


def test_locked_cast_is_sent_and_kept(tmp_path):
    from paperwing_fake import FakeGemini
    fake = FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json")), session=fake, log=lambda *a: None)
    proj = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
    proj["castLocked"] = True
    proj["characters"] = [{"id": "hare", "name": "Hare", "role": "Boaster", "description": "A grey hare in a red scarf.",
                           "referenceSheetImage": "media/sheet-hare.jpg", "referenceSheetStatus": "ready"}]
    st = Studio(proj, str(tmp_path), ai, log=lambda *a: None)
    st.stage1_storyboard()
    director = next(c for c in fake.calls if "master children's picture-book director" in json.dumps(c[2]))
    text = director[2]["contents"][0]["parts"][0]["text"]
    assert 'LOCKED RECURRING CHARACTER CAST' in text and 'id="hare" | name="Hare"' in text
    assert "CRITICAL LOCKED CAST CONTINUITY" in director[2]["systemInstruction"]["parts"][0]["text"]
    hare = next(c for c in st.p["characters"] if c["id"] == "hare")
    assert hare["description"] == "A grey hare in a red scarf." and hare["referenceSheetImage"] == "media/sheet-hare.jpg"
    assert st.p["styleProfile"]["characterBible"] == proj["styleProfile"]["characterBible"]


def test_fresh_rebuild_manifest_estimate(tmp_path):
    from paperwing import manifest as M
    mf = tmp_path / "pw_kuafu_fresh.json"
    mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "mode": "fresh-rebuild", "budget_usd": 9}))
    r = M.run(str(mf), str(tmp_path / "out"), dry_run=True, log=lambda *a: None)
    keep = M.estimate(pilot_project("pilot-kuafu"))
    fresh = M.estimate(pilot_project("pilot-kuafu"), "fresh-rebuild")
    assert fresh["beats"] >= 5 and r["estimated_usd"] == fresh["usd"] and keep["beats"] == 5
    with pytest.raises(M.ManifestError):
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "mode": "rebuild"}))
        M.load(str(bad))


def test_paperwing_stages_limits_a_manifest_run_to_some_stages_in_paperwings_order():
    from paperwing import manifest as M
    assert M.stages_from_env({}) is None and M.stages_from_env({"PAPERWING_STAGES": " "}) is None
    assert M.stages_from_env({"PAPERWING_STAGES": "music keyframes,storyboard"}) == ("storyboard", "keyframes", "music")
    assert M.stages_from_env({"PAPERWING_STAGES": "videos"}) == ("videos",)
    with pytest.raises(M.ManifestError):
        M.stages_from_env({"PAPERWING_STAGES": "videos export"})


# --------------------------------------------------------------------------- seam pauses (a deviation, opt-in)

def _seam_project():
    """Four beats in two One-Take chapters: beats 1-2 play track A, beats 3-4 track B (a seam between 2 and 3)."""
    def beat(i, track, a, b, clip):
        return {"id": f"s{i}", "index": i, "oneTakeTrackId": track, "oneTakeStartSec": a, "oneTakeEndSec": b,
                "motionMode": "ai-video", "videoClipUrl": f"media/clip-{i}.mp4", "videoDurationSec": clip,
                "pauseAfterSec": None}
    scenes = [beat(1, "A", 0.0, 6.0, 8), beat(2, "A", 6.0, 11.5, 7), beat(3, "B", 0.0, 6.2, 7), beat(4, "B", 6.2, 12.0, 8)]
    scenes[0]["pauseAfterSec"] = 1.3
    scenes[2]["pauseAfterSec"] = 0.9
    return {"scenes": scenes, "masterNarrationTracks": {"A": "media/a.wav", "B": "media/b.wav"}}


def test_seam_pause_timings():
    from paperwing.cinema import scene_timings, resolve_seam_pause, get_effective_scene_duration, is_one_take_seam
    p = _seam_project()
    m = p["masterNarrationTracks"]
    plain = scene_timings(p)
    # off (absent, False, "off", 0): exactly Paperwing's getEffectiveSceneDuration, nothing added
    assert [t["durationSec"] for t in plain] == [get_effective_scene_duration(s, i == 3, m) for i, s in enumerate(p["scenes"])]
    assert all(t["padBeforeSec"] == 0 and t["clipDelaySec"] == 0 for t in plain)
    for off in (None, False, "off", 0):
        assert resolve_seam_pause({**p, "seamPause": off}) is None
    # true / "natural": the median of the recorded pauses (1.3, 0.9 -> 1.1), held to 0.6-1.5; a number as given
    assert resolve_seam_pause({**p, "seamPause": True}) == resolve_seam_pause(p, "natural") == 1.1
    assert resolve_seam_pause({"scenes": [{"pauseAfterSec": 3.0}], "seamPause": True}) == 1.5
    assert resolve_seam_pause({"scenes": [{}], "seamPause": True}) == 1.0
    assert resolve_seam_pause(p, 0.8) == 0.8
    with pytest.raises(ValueError):
        resolve_seam_pause({**p, "seamPause": "long"})
    # only the chapter seam (2 -> 3) is one; 1 -> 2 and 3 -> 4 continue the take
    s = p["scenes"]
    assert [is_one_take_seam(s[i], s[i + 1], m) for i in range(3)] == [False, True, False]
    t = scene_timings(p, seam_pause=1.2)
    assert [x["durationSec"] for x in t][0::3] == [plain[0]["durationSec"], plain[3]["durationSec"]]
    # beat 2's clip (7 s) covers its 5.5 s scene + 0.9 s dissolve + 0.6 s: the first half goes there in full
    assert t[1]["durationSec"] == pytest.approx(plain[1]["durationSec"] + 0.6)
    # the rest is silence at the start of beat 3; its 7 s clip has 7 - (6.2 + 0.9) = -0.1 s to spare, so it starts
    # 0.6 s late (holding its first frame under the dissolve), never later than its voice
    assert t[2]["padBeforeSec"] == pytest.approx(0.6) and t[2]["clipDelaySec"] == pytest.approx(0.6)
    assert t[2]["durationSec"] == pytest.approx(plain[2]["durationSec"] + 0.6)
    assert sum(x["durationSec"] for x in t) == pytest.approx(sum(x["durationSec"] for x in plain) + 1.2)
    # a short clip before the seam: what it cannot cover moves after the seam
    p2 = _seam_project()
    p2["scenes"][1]["videoDurationSec"] = 6  # 6 - (5.5 + 0.9) < 0: no room at all
    t2 = scene_timings(p2, seam_pause=1.2)
    assert t2[1]["durationSec"] == plain[1]["durationSec"] and t2[2]["padBeforeSec"] == pytest.approx(1.2)
    assert t2[2]["clipDelaySec"] == pytest.approx(1.2)


def test_a_pickup_beat_meets_its_neighbours_at_a_seam():
    """A line recorded on its own (a one-beat chapter is a pickup) has no One-Take span, but the cut into it or out of
    it is as tight as a chapter seam (houyi-long v1: 0.29 s before its last line), so it gets the pause too."""
    from paperwing.cinema import scene_timings, is_one_take_seam
    p = _seam_project()
    m = p["masterNarrationTracks"]
    pick = {"id": "s5", "index": 5, "narrationAudio": "media/pickup-5.wav", "narrationDurationSec": 4.0,
            "motionMode": "ai-video", "videoClipUrl": "media/clip-5.mp4", "videoDurationSec": 8, "pauseAfterSec": None}
    silent = {"id": "s6", "index": 6, "motionMode": "ai-video", "videoClipUrl": "media/clip-6.mp4",
              "videoDurationSec": 6, "pauseAfterSec": None}
    p["scenes"] = p["scenes"] + [pick, dict(pick, id="s7", index=7), silent]
    s = p["scenes"]
    # 2 -> 3 a chapter seam, 4 -> 5 into a pickup, 5 -> 6 between two pickups; never into or out of a silent beat
    assert [is_one_take_seam(s[i], s[i + 1], m) for i in range(6)] == [False, True, False, True, True, False]
    assert not is_one_take_seam(dict(pick, narrationAudio=None), s[5], m)
    t, plain = scene_timings(p, seam_pause=1.0), scene_timings(p)
    assert [x["padBeforeSec"] > 0 for x in t] == [False, False, True, False, True, True, False]
    assert sum(x["durationSec"] for x in t) == pytest.approx(sum(x["durationSec"] for x in plain) + 3.0)


def test_seam_pause_in_the_render_and_the_review_timeline(made):
    """The fake film is two One-Take chapters: the voice after the seam starts the pause later, nothing before it moves,
    and the review's timeline is the render's."""
    import copy
    from paperwing.cinema import Film
    from paperwing import review as R
    st, _, out = made
    p = copy.deepcopy(st.p)
    tracks = [s.get("oneTakeTrackId") for s in p["scenes"]]
    seams = [i for i in range(1, len(tracks)) if tracks[i] and tracks[i - 1] and tracks[i] != tracks[i - 1]]
    assert len(seams) == 1
    k = seams[0]  # the first beat of the second chapter
    quiet_music = lambda f: [a.update(musicKey=None, musicUrl=None) for a in f.assets]  # noqa: E731
    plain = Film(p, out, log=lambda *a: None)
    paused = Film({**p, "seamPause": 1.0}, out, log=lambda *a: None)
    assert paused.seam_pause == 1.0 and plain.seam_pause is None
    pads = [a["padBeforeSec"] for a in paused.assets]
    assert pads[k] > 0 and sum(1 for x in pads if x) == 1
    assert paused.total == pytest.approx(plain.total + 1.0, abs=0.02)
    # the review maps the film's time to beats as the render places them
    assert [b["start"] for b in R.timeline({**p, "seamPause": 1.0})] == [round(x, 2) for x in paused.starts]
    assert [b["start"] for b in R.timeline(p)] == [round(x, 2) for x in plain.starts]
    # the voice of beat k+1 starts pad seconds after its scene does (music removed: the voice alone)
    quiet_music(plain), quiet_music(paused)
    a, b = plain.audio().mean(axis=1), paused.audio().mean(axis=1)

    def first_voice(mix, t):
        i = int(t * 48000)
        loud = np.nonzero(np.abs(mix[i:i + 48000 * 4]) > 0.02)[0]
        return loud[0] / 48000
    assert first_voice(b, paused.starts[k]) == pytest.approx(first_voice(a, plain.starts[k]) + pads[k], abs=0.01)
    # before the seam nothing moves
    n = int(plain.starts[k - 1] * 48000)
    assert np.allclose(a[:n], b[:n])
    # the held clip: the frame drawn at the scene's start and one just before its delay ends are the same picture
    assert paused.frame(paused.starts[k] + 0.95).shape == (720, 1280, 4)


# --------------------------------------------------------------------------- seamless music loops (a deviation, opt-in)

SR = 48000


def _padded_cue(seconds=1.95, lead=0.05, trail=0.0, seed=7):
    """A cue as Lyria's decode: 50 ms of encoder silence, then music (noise here, so head and tail are unrelated, as
    in a real cue), ending at full level (louder than its body, as the warm and somber cues do)."""
    body = np.random.default_rng(seed).uniform(-0.2, 0.2, (int(seconds * SR), 2)).astype(np.float32)
    body[-int(0.5 * SR):] *= 2.5
    z = lambda s: np.zeros((int(round(s * SR)), 2), np.float32)  # noqa: E731
    return np.concatenate([z(lead), body, z(trail)])


def _rms10(x):
    """RMS of each 10 ms window."""
    k = len(x) // 480
    return np.sqrt((x[:k * 480].astype(np.float64).reshape(k, 480, -1) ** 2).mean(axis=(1, 2)))


def test_trim_cue_silence():
    from paperwing.cinema import trim_cue_silence
    cue = _padded_cue()
    assert np.array_equal(trim_cue_silence(cue), cue[int(0.05 * SR):])  # the 50 ms of padding, nothing else
    long_tail = _padded_cue(lead=0.4, trail=0.4)
    assert len(trim_cue_silence(long_tail)) == len(long_tail) - 2 * int(0.25 * SR)  # never more than 250 ms an end
    quiet = cue.copy()
    quiet[:int(0.05 * SR)] = 0.002  # -54 dBFS: music, not padding
    assert np.array_equal(trim_cue_silence(quiet), quiet)
    silent = np.zeros((SR, 2), np.float32)
    assert trim_cue_silence(silent) is silent and len(trim_cue_silence(silent[:0])) == 0


def test_seamless_loop_has_no_seam():
    from paperwing.cinema import seamless_loop, trim_cue_silence
    raw = _padded_cue()
    c = trim_cue_silence(raw)
    m, n = len(c), 5 * len(raw)
    xf = min(int(1.5 * SR), m // 4)
    out = seamless_loop(c, n)
    assert out.shape == (n, 2) and out.dtype == c.dtype
    # the cue once from its start, then L = head fading in over tail fading out, then the body, round and round
    t = (np.arange(xf) / xf)[:, None] * (math.pi / 2)
    L = np.concatenate([c[:xf] * np.sin(t) + c[m - xf:] * np.cos(t), c[xf:m - xf]])
    assert np.array_equal(out[:m - xf], c[:m - xf])
    assert np.allclose(out[m - xf:], L[np.arange(n - (m - xf)) % len(L)], atol=1e-6)
    # Paperwing's loop of the decoded cue drops to silence at every loop point; the seamless one never dips
    plain = _rms10(raw[np.arange(n) % len(raw)])
    smooth = _rms10(out)
    for j in (1, 2, 3):
        w = j * len(raw) // 480
        assert plain[w:w + 4].min() < 1e-6
    assert smooth.min() > 0.08  # the body's own level is ~0.115 (uniform noise of +-0.2); the tail is louder
    # a short cue crossfades over a quarter of itself; a tiny one is looped as it is
    short = c[:SR // 2]
    assert np.allclose(seamless_loop(short, 3 * SR)[:len(short) - len(short) // 4], short[:len(short) - len(short) // 4])
    tiny = c[:5]
    assert np.array_equal(seamless_loop(tiny, 23), tiny[np.arange(23) % 5])


def test_music_loop_in_the_render(made, tmp_path, monkeypatch):
    """Absent (or anything but "seamless", or export --music-loop off): Paperwing's loop, the same mix as before, with
    its silence at every loop point. "seamless": no dip anywhere in the music."""
    import copy
    from paperwing import cinema
    from paperwing.cinema import Film, resolve_music_loop
    st, _, out = made
    wav = str(tmp_path / "cue.wav")
    raw = _padded_cue()
    cinema._write_wav_f32(wav, raw, SR)
    assert resolve_music_loop({}) is None and resolve_music_loop({"musicLoop": "seamless"}) == "seamless"
    assert resolve_music_loop({"musicLoop": "seamless"}, "off") is None and resolve_music_loop({}, "seamless")
    assert resolve_music_loop({"musicLoop": True}) is None

    def music_only(project, **kw):
        f = Film(copy.deepcopy(project), out, log=lambda *a: None, **kw)
        for a in f.assets:  # one cue under every beat, no voices: the music alone at a steady level
            a.update(musicKey="cue", musicUrl=wav, masterSpan=None, narrationPath=None)
        return f, f.audio()

    p = st.p
    f, plain = music_only(p)
    assert f.music_loop is None and f.end_start > 4 * len(raw) / SR
    with monkeypatch.context() as mp:  # Paperwing's path never reaches the seamless code
        for name in ("seamless_loop", "trim_cue_silence"):
            mp.setattr(cinema, name, lambda *a, **k: (_ for _ in ()).throw(AssertionError("not Paperwing's loop")))
        assert np.array_equal(music_only(p)[1], plain)
        assert np.array_equal(music_only({**p, "musicLoop": "smooth"})[1], plain)
        assert np.array_equal(music_only({**p, "musicLoop": "seamless"}, music_loop="off")[1], plain)
    f, smooth = music_only({**p, "musicLoop": "seamless"})
    assert f.music_loop == "seamless"
    a, b = int(3.0 * SR) // 480, int(f.end_start * SR) // 480  # after the opening fade-in, before the end card
    loops = [k * len(raw) // 480 for k in range(1, 99) if a < k * len(raw) // 480 < b - 4]
    assert len(loops) >= 3
    r = _rms10(plain)
    assert all(r[w:w + 4].min() < 1e-6 for w in loops)  # the 50 ms of padding, every ~2 s here (every ~31 s in a film)
    assert _rms10(smooth)[a:b].min() > 0.3 * np.median(_rms10(smooth)[a:b])
