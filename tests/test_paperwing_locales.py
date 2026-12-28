"""Audio locales (src/utils/audioLocales.ts and AudioLocaleSwitcher's One-Take dub), offline against the fake."""
import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing import cinema, manifest as M  # noqa: E402
from paperwing import locales as L  # noqa: E402
from paperwing.genai import Client, Ledger  # noqa: E402
from paperwing.studio import Studio, custom_project, pilot_project, run  # noqa: E402
from paperwing_fake import FakeGemini  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once.")
VOICED = {"narrationAudio": "media/voice-x.wav", "narrationDurationSec": 4.2, "recordedNarrationText": None,
          "recordedPronunciationGuide": "", "oneTakeTrackId": "onetake-1-ch1", "oneTakeStartSec": 0.1,
          "oneTakeEndSec": 4.3, "pauseAfterSec": 0.6, "narrationStatus": "ready"}


def voiced_pilot():
    p = pilot_project("pilot-jingwei")
    for i, s in enumerate(p["scenes"]):
        s.update({**VOICED, "narrationAudio": f"media/voice-{s['id']}.wav", "recordedNarrationText": s["narrationText"],
                  "keyframeImage": f"media/keyframe-{s['id']}.png", "videoClipUrl": f"media/video-{s['id']}.mp4"})
    p["scenes"][0]["pronunciationNotes"] = "精卫=jīng wèi"
    p["masterNarrationTracks"] = {"onetake-1-ch1": "media/master-onetake-1-ch1.wav"}
    p["pronunciationGuide"] = "炎帝=yán dì"
    return p


def test_switching_locale_keeps_the_picture_and_round_trips_the_narration():
    p = voiced_pilot()
    before = copy.deepcopy(p)
    en = L.switch_project_audio_locale(p, "en")
    assert p == before  # pure
    assert (en["language"], en["activeAudioLocale"], en["voiceName"], en["pronunciationGuide"]) == ("en", "en", "Zephyr", "")
    assert "masterNarrationTracks" not in en
    for old, new in zip(before["scenes"], en["scenes"]):
        assert new["narrationText"] == old["translationText"].strip() and new["translationText"] == old["narrationText"]
        assert not any(k in new for k in L.AUDIO_FIELDS) and new["narrationStatus"] == "idle"
        for k in ("keyframeImage", "videoClipUrl", "durationSec", "id", "characterIds"):
            assert new.get(k) == old.get(k)
    zh_bundle = en["audioLocales"]["zh"]
    assert zh_bundle["voiceName"] == before["voiceName"] and zh_bundle["masterNarrationTracks"] == before["masterNarrationTracks"]
    assert L.count_locale_recorded_beats(en, "zh") == len(p["scenes"]) and L.count_locale_recorded_beats(en, "en") == 0
    assert L.has_locale_audio_recorded(en, "zh") and not L.has_locale_audio_recorded(en, "en")
    back = L.switch_project_audio_locale(en, "zh")
    assert (back["language"], back["voiceName"], back["pronunciationGuide"]) == ("zh", before["voiceName"], "炎帝=yán dì")
    assert back["masterNarrationTracks"] == before["masterNarrationTracks"]
    for old, new in zip(before["scenes"], back["scenes"]):
        assert {k: new.get(k) for k in L.SCENE_FIELDS} == {k: old.get(k) for k in L.SCENE_FIELDS}
        assert new["narrationStatus"] == "ready"
    assert set(back["audioLocales"]) == {"zh", "en"}  # en's (empty) script is kept for next time
    again = L.switch_project_audio_locale(back, "en", "Puck")
    assert again["voiceName"] == "Zephyr"  # the saved locale's voice wins over the default for a new one


def test_archive_refs():
    assert L.sanitize_archive_segment("  Hare & Tortoise!! ", "x") == "hare-tortoise"
    assert L.sanitize_archive_segment("精卫", "story") == "story"
    assert L.get_default_archive_ref(pilot_project("pilot-kuafu")) == {"series": "shanhaijing", "project": "kuafu",
                                                                       "autoSave": False}
    assert L.get_default_archive_ref({"id": "custom-1", "slug": "The Hare"}) == {"series": "custom",
                                                                                "project": "the-hare", "autoSave": False}


def voiced_custom(tmp_path, fake=None):
    fake = fake or FakeGemini()
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json")), session=fake, log=lambda *a: None)
    p = custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY)
    lines = [("The hare laughed at the tortoise.", "兔子嘲笑乌龟。"), ("The tortoise only smiled.", "乌龟只是笑了笑。"),
             ("They raced to the old oak.", "它们赛跑到老橡树。")]
    p["scenes"] = [{"id": f"{p['id']}-b{i + 1}", "index": i + 1, "title": f"Beat {i + 1}", "narrationText": en,
                    "translationText": zh, "visualPrompt": "v", "motionPrompt": "m", "backgroundTone": "daylight-paper",
                    "musicMood": "heroic-warm", "referenceMode": "full", "durationSec": 8, "keyframeStatus": "idle",
                    "videoStatus": "idle", "motionMode": "cutout-2d", "narrationStatus": "idle"}
                   for i, (en, zh) in enumerate(lines)]
    st = Studio(p, str(tmp_path), ai, log=lambda *a: None)
    run(st, stages=("voices",))
    for s in st.p["scenes"]:  # stand-ins for the picture, which the dub must not touch
        s.update({"keyframeImage": f"media/keyframe-{s['id']}.png", "videoClipUrl": f"media/video-{s['id']}.mp4",
                  "videoRenderedNarrationText": s["narrationText"]})
    st.save()
    return st, fake


def test_one_take_dub_records_the_other_locale_without_touching_the_picture(tmp_path):
    st, fake = voiced_custom(tmp_path)
    en_before = copy.deepcopy(st.p["scenes"])
    n = len(fake.calls)
    assert st.dub("zh", voice="Puck") is True
    dub_calls = fake.calls[n:]
    assert dub_calls and all("tts" in c[0] or c[0] == "gemini-4-hydrogen" for c in dub_calls)
    tts = [c for c in dub_calls if "tts" in c[0]]
    assert "兔子嘲笑乌龟" in json.dumps(tts[0][2], ensure_ascii=False)
    assert tts[0][2]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"
    # back in English with the English takes, the picture and the scene lengths exactly as they were
    p = st.p
    assert (p["language"], p["activeAudioLocale"], p["voiceName"]) == ("en", "en", "Zephyr")
    assert p["scenes"] == en_before
    zh = p["audioLocales"]["zh"]
    assert zh["voiceName"] == "Puck" and zh["language"] == "zh"
    for s in p["scenes"]:
        z = zh["scenes"][s["id"]]
        assert z["narrationText"] == s["translationText"] and z["translationText"] == s["narrationText"]
        assert z["narrationAudio"].endswith("-zh.wav") and os.path.isfile(os.path.join(st.out, z["narrationAudio"]))
        assert os.path.isfile(os.path.join(st.out, s["narrationAudio"])) and z["narrationAudio"] != s["narrationAudio"]
    assert all(t.endswith("-zh.wav") for t in zh["masterNarrationTracks"].values())
    # nothing for Auto Produce to redo in English, and a second dub finds every beat recorded
    n = len(fake.calls)
    run(st, stages=("voices", "videos"))
    assert st.dub("zh") is False and len(fake.calls) == n
    assert st.dub("zh", force=True) is True and len(fake.calls) > n


def test_the_dub_is_exported_as_its_own_film_with_its_captions_first(tmp_path):
    """Export renders the active locale: its narration, its line first in bilingual captions; same scene lengths."""
    st, _ = voiced_custom(tmp_path)
    lengths = [s["durationSec"] for s in st.p["scenes"]]
    st.dub("zh", restore=False)
    p = st.p
    assert p["language"] == "zh" and [s["durationSec"] for s in p["scenes"]] == lengths
    assert cinema.get_scene_caption_lines(p["scenes"][0], "bilingual", p["language"]) == [
        "兔子嘲笑乌龟。", "The hare laughed at the tortoise."]
    assert all(s["narrationAudio"].endswith("-zh.wav") for s in p["scenes"])


def test_manifest_dub_runs_after_the_film_and_exports_master_locale(tmp_path, monkeypatch):
    fake = FakeGemini()
    made = []

    def client(**kw):
        made.append(kw)
        return Client(session=fake, **{**kw, "api_key": "test"})
    monkeypatch.setattr(M, "Client", client)
    exported = []

    def export(project_dir, webm, mp4, log):
        with open(os.path.join(project_dir, "project.json"), encoding="utf-8") as f:
            p = json.load(f)
        exported.append((os.path.basename(webm), p["language"], p["voiceName"], p["scenes"][0]["narrationText"]))
    monkeypatch.setattr(cinema, "export_story_film", export)
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    mf = tmp_path / "pw_test.json"
    mf.write_text(json.dumps({"kind": "paperwing", "budget_usd": 30, "minutes": 60,
                              "dub": [{"locale": "zh", "voice": "Puck"}],
                              "custom": {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑",
                                         "language": "en", "source": "story.txt"}}))
    out = tmp_path / "out"
    r = M.run(str(mf), str(out), log=lambda *a: None)
    assert r["dubbed"] == ["zh"] and not r["stopped"]
    assert all("retries" not in kw for kw in made)  # CI makes one attempt per call, as Paperwing
    p = json.load(open(out / "project.json", encoding="utf-8"))
    assert [e[:3] for e in exported] == [("the-tortoise-and-the-hare.webm", "en", "Zephyr"), ("master_zh.webm", "zh", "Puck")]
    assert exported[1][3] == p["scenes"][0]["translationText"]
    assert p["language"] == "en" and L.count_locale_recorded_beats(p, "zh") == len(p["scenes"])
    n = len(fake.calls)
    r2 = M.run(str(mf), str(out), log=lambda *a: None)
    assert len(fake.calls) == n and r2["dubbed"] == ["zh"] and len(exported) == 4


def test_manifest_dub_validation_and_estimate(tmp_path):
    def manifest(**kw):
        mf = tmp_path / "m.json"
        mf.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", **kw}))
        return str(mf)
    for bad in (["zh"], ["fr"], ["en", "en"], "en"):
        with pytest.raises(M.ManifestError):
            M.load(manifest(dub=bad))
    plain = M.run(manifest(), str(tmp_path / "a"), dry_run=True, log=lambda *a: None)["estimated_usd"]
    dubbed = M.run(manifest(dub=["en"]), str(tmp_path / "b"), dry_run=True, log=lambda *a: None)["estimated_usd"]
    assert 0.05 < dubbed - plain < 0.5


def test_a_film_manifest_dubs_a_finished_film_with_its_own_lines_and_guide(tmp_path, monkeypatch):
    """A "film" manifest's "dub" records the other language over the finished picture; its "lines" are recorded in
    place of the captions and its "pronunciation" is that language's guide. The picture and the film's own language
    are untouched; a re-run records nothing; a changed guide or line records the dub again."""
    fake = FakeGemini()
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    exported = []

    def export(project_dir, webm, mp4, log):
        with open(os.path.join(project_dir, "project.json"), encoding="utf-8") as f:
            p = json.load(f)
        exported.append((os.path.basename(webm), p["language"], [s["narrationText"] for s in p["scenes"]]))
    monkeypatch.setattr(cinema, "export_story_film", export)
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    first = tmp_path / "pw_test.json"
    first.write_text(json.dumps({"kind": "paperwing", "budget_usd": 30, "minutes": 60,
                                 "custom": {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑",
                                            "language": "en", "source": "story.txt"}}))
    out = tmp_path / "out"
    M.run(str(first), str(out), log=lambda *a: None)
    made = json.load(open(out / "project.json", encoding="utf-8"))
    n_beats = len(made["scenes"])

    def film(name, **dub):
        mf = tmp_path / f"{name}.json"
        mf.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 30,
                                  "dub": [{"locale": "zh", "voice": "Puck", **dub}]}, ensure_ascii=False))
        return str(mf)
    dub = film("dub", lines={"1": "从前，有只兔子笑话乌龟。"}, pronunciation="乌龟 (wū guī)")
    plan = M.run(dub, str(out), dry_run=True, log=lambda *a: None)
    assert 0.05 < plan["estimated_usd"] < 0.5  # one One-Take chapter, nothing else
    assert json.load(open(out / "project.json", encoding="utf-8")) == made  # a dry run changes nothing
    n = len(fake.calls)
    logs = []
    r = M.run(dub, str(out), log=logs.append)
    assert r["dubbed"] == ["zh"] and not r["stopped"]
    assert any("zh with its own lines dub" in line for line in logs)
    tts = [c for c in fake.calls[n:] if "tts" in c[0]]
    sent = json.dumps(tts, ensure_ascii=False)
    assert "从前，有只兔子笑话乌龟。" in sent and "乌龟 (wū guī)" in sent
    p = json.load(open(out / "project.json", encoding="utf-8"))
    for k in ("language", "voiceName", "pronunciationGuide"):
        assert (p.get(k) or "") == (made.get(k) or "")  # the switch back gives a film without a guide ""
    keep = ("narrationText", "translationText", "narrationAudio", "videoClipUrl", "keyframeImage", "durationSec")
    assert [{k: s.get(k) for k in keep} for s in p["scenes"]] == [{k: s.get(k) for k in keep} for s in made["scenes"]]
    zh = p["audioLocales"]["zh"]
    assert (zh["voiceName"], zh["pronunciationGuide"]) == ("Puck", "乌龟 (wū guī)")
    lines = [zh["scenes"][s["id"]]["narrationText"] for s in p["scenes"]]
    assert lines[0] == "从前，有只兔子笑话乌龟。"
    assert lines[1:] == [s["translationText"].strip() for s in made["scenes"][1:]]  # beats it gives no line: captions
    assert zh["scenes"][p["scenes"][0]["id"]]["translationText"] == made["scenes"][0]["narrationText"]
    assert exported[-1] == ("master_zh.webm", "zh", lines) and L.count_locale_recorded_beats(p, "zh") == n_beats
    n = len(fake.calls)
    assert M.run(dub, str(out), dry_run=True, log=lambda *a: None)["estimated_usd"] == 0
    M.run(dub, str(out), log=lambda *a: None)
    assert len(fake.calls) == n  # recorded: nothing to pay for
    for changed in (film("guide", lines={"1": "从前，有只兔子笑话乌龟。"}, pronunciation="乌龟 = 乌圭"),
                    film("line", lines={"1": "很久以前，兔子笑话乌龟。"}, pronunciation="乌龟 = 乌圭")):
        assert M.run(changed, str(out), dry_run=True, log=lambda *a: None)["estimated_usd"] > 0
        n = len(fake.calls)
        M.run(changed, str(out), log=lambda *a: None)
        assert any("tts" in c[0] for c in fake.calls[n:])
    p = json.load(open(out / "project.json", encoding="utf-8"))
    assert p["audioLocales"]["zh"]["scenes"][p["scenes"][0]["id"]]["narrationText"] == "很久以前，兔子笑话乌龟。"
    assert p["language"] == "en" and p["scenes"][0]["narrationText"] == made["scenes"][0]["narrationText"]
    # refused: the film's own language, a beat it does not have, an unknown key, a guide that is not a text
    for bad, why in (({"locale": "en"}, "made in"), ({"locale": "zh", "lines": {"99": "x"}}, "no beat 99"),
                     ({"locale": "zh", "line": {"1": "x"}}, "unknown line"),
                     ({"locale": "zh", "pronunciation": ["x"]}, "must be a text"),
                     ({"locale": "zh", "lines": {"one": "x"}}, "not a beat number"),
                     ({"locale": "zh", "lines": {"1": " "}}, "needs a line")):
        mf = tmp_path / "bad.json"
        mf.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 30, "dub": [bad]}))
        with pytest.raises(M.ManifestError, match=why):
            M.run(str(mf), str(out), dry_run=True, log=lambda *a: None)
    with pytest.raises(M.ManifestError, match="go with"):  # lines need a film's beats
        first.write_text(json.dumps({**json.loads(first.read_text()), "dub": [{"locale": "zh", "lines": {"1": "x"}}]}))
        M.load(str(first))


def test_a_dubs_voice_takes_go_into_that_languages_chapter_and_fit_the_beat_that_outlasts_its_clip(tmp_path):
    """Studio.dub with takes: a beat's line in the dub's language recorded alone (its language and voice), kept as
    that language's own; a beat whose narration outlasts its clip gets the take that fits it best, spliced into the
    dub's One-Take chapter. The film's own narration, chapters and picture are untouched; a chosen take, free."""
    st, fake = voiced_custom(tmp_path)
    assert st.dub("zh", voice="Puck") is True
    for s in st.p["scenes"]:
        s["videoDurationSec"] = 30.0
    st.save()
    def own(p):  # the film's own narration and picture (a switch stamps updatedAt)
        return {k: v for k, v in p.items() if k not in ("audioLocales", "updatedAt")}
    en = copy.deepcopy(own(st.p))
    zh0 = copy.deepcopy(st.p["audioLocales"]["zh"])
    sid = st.p["scenes"][1]["id"]
    tid = zh0["scenes"][sid]["oneTakeTrackId"]
    assert tid in zh0["masterNarrationTracks"]
    logs = []
    st.log = logs.append
    n = len(fake.calls)
    assert st.dub("zh", takes={2: 2}, hold=M.dub_hold) is False  # the line fits: takes only, the dub keeps it
    tts = [c for c in fake.calls[n:] if "tts" in c[0]]
    assert len(tts) == len(fake.calls[n:]) == 2
    assert all("乌龟只是笑了笑。" in json.dumps(c[2], ensure_ascii=False) for c in tts)
    assert all(c[2]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"
               for c in tts)
    zh = st.p["audioLocales"]["zh"]
    assert [t["take"] for t in zh["scenes"][sid]["voiceTakes"]] == [1, 2] and "voiceTake" not in zh["scenes"][sid]
    assert all(t["audio"].endswith("-zh.wav") for t in zh["scenes"][sid]["voiceTakes"])
    assert zh["masterNarrationTracks"] == zh0["masterNarrationTracks"] and any("keeps its line" in x for x in logs)
    assert own(st.p) == en
    # its clip made short: the take that outlasts it least goes into the dub's chapter
    st.p["scenes"][1]["videoDurationSec"] = en["scenes"][1]["videoDurationSec"] = 1.0
    st.save()
    n = len(fake.calls)
    st.dub("zh", takes={2: 1}, hold=M.dub_hold)
    assert len(fake.calls) - n == 1
    zh = st.p["audioLocales"]["zh"]
    assert zh["scenes"][sid]["voiceTake"] in (1, 2, 3) and any("outlasts its clip least" in x for x in logs)
    assert zh["masterNarrationTracks"][tid] != zh0["masterNarrationTracks"][tid]
    assert zh["masterNarrationTracks"][tid].endswith("-zh.wav")
    assert zh["voiceTakeChapters"][tid]["master"] == zh0["masterNarrationTracks"][tid]
    assert own(st.p) == en
    held = dict(M.dub_holds(st.p, "zh"))
    assert 2 in held and held[2] == M.dub_hold(L.switch_project_audio_locale(st.p, "zh"),
                                               L.switch_project_audio_locale(st.p, "zh")["scenes"][1])
    # a take chosen: free, and back to the recording with none
    k = zh["scenes"][sid]["voiceTake"] % 3 + 1
    n = len(fake.calls)
    st.dub("zh", picks={2: k}, hold=M.dub_hold)
    assert len(fake.calls) == n and st.p["audioLocales"]["zh"]["scenes"][sid]["voiceTake"] == k
    # the dub recorded again (forced): new chapters, no take chosen for the old ones
    st.dub("zh", force=True)
    assert "voiceTake" not in st.p["audioLocales"]["zh"]["scenes"][sid]
    assert not st.p["audioLocales"]["zh"].get("voiceTakeChapters") and not st.p.get("voiceTakeChapters")


def test_a_dub_entrys_voice_takes_are_planned_priced_and_never_record_the_whole_dub_again(tmp_path, monkeypatch):
    """A "film" manifest's dub entry with "voice_takes": the estimate is the takes alone; a new line for a beat with
    takes records only that line; "use_voice_take" is free; bad entries are refused before anything is paid."""
    fake = FakeGemini()
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    monkeypatch.setattr(cinema, "export_story_film", lambda *a, **kw: None)
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    first = tmp_path / "pw_test.json"
    first.write_text(json.dumps({"kind": "paperwing", "budget_usd": 30, "minutes": 60,
                                 "custom": {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑",
                                            "language": "en", "source": "story.txt"}}))
    out = tmp_path / "out"
    M.run(str(first), str(out), log=lambda *a: None)

    def film(name, **dub):
        mf = tmp_path / f"{name}.json"
        mf.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 30,
                                  "dub": [{"locale": "zh", "voice": "Kore", **dub}]}, ensure_ascii=False))
        return str(mf)
    M.run(film("dub"), str(out), log=lambda *a: None)
    made = json.load(open(out / "project.json", encoding="utf-8"))
    sid = made["scenes"][0]["id"]
    logs = []
    plan = M.run(film("takes", voice_takes={"1": 2}), str(out), dry_run=True, log=logs.append)
    assert plan["estimated_usd"] == round(2 * M.VOICE_TAKE_USD, 2) and any("zh dub: 2 voice takes of beat 1" in x
                                                                           for x in logs)
    line = "兔子跑了，乌龟慢慢爬。"
    assert M.run(film("fit", lines={"1": line}, voice_takes={"1": 2}), str(out), dry_run=True,
                 log=lambda *a: None)["estimated_usd"] == round(2 * M.VOICE_TAKE_USD, 2)
    n = len(fake.calls)
    r = M.run(film("fit", lines={"1": line}, voice_takes={"1": 2}), str(out), log=lambda *a: None)
    tts = [c for c in fake.calls[n:] if "tts" in c[0]]
    assert r["dubbed"] == ["zh"] and len(tts) == 2 and all(line in json.dumps(c, ensure_ascii=False) for c in tts)
    p = json.load(open(out / "project.json", encoding="utf-8"))
    z = p["audioLocales"]["zh"]["scenes"][sid]
    assert z["narrationText"] == z["recordedNarrationText"] == line and z["voiceTake"] == 1  # the stale line's fix
    assert p["scenes"] == made["scenes"] and not any(s.get("voiceTakes") for s in p["scenes"])
    n = len(fake.calls)
    M.run(film("use", lines={"1": line}, use_voice_take={"1": 2}), str(out), log=lambda *a: None)
    assert len(fake.calls) == n
    assert json.load(open(out / "project.json", encoding="utf-8"))["audioLocales"]["zh"]["scenes"][sid][
        "voiceTake"] == 2
    for bad, why in (({"voice_takes": {"99": 1}}, "beats 1 to"), ({"use_voice_take": {"1": 9}}, "no take 9"),
                     ({"voice_takes": {"1": 0}}, "whole number")):
        with pytest.raises(M.ManifestError, match=why):
            M.run(film("bad", lines={"1": line}, **bad), str(out), dry_run=True, log=lambda *a: None)


def test_the_run_names_the_beats_whose_dub_outlasts_its_clip():
    p = voiced_pilot()
    for s in p["scenes"]:
        s["videoDurationSec"] = 6.0
    dub = L.switch_project_audio_locale(p, "en")
    for i, s in enumerate(dub["scenes"]):
        s.update({**VOICED, "narrationAudio": f"media/voice-{s['id']}-en.wav", "oneTakeStartSec": i * 5.0,
                  "oneTakeEndSec": i * 5.0 + (9.0 if i == 1 else 4.0), "recordedNarrationText": s["narrationText"]})
    dub["masterNarrationTracks"] = {"onetake-1-ch1": "media/master-onetake-1-ch1-en.wav"}
    back = L.switch_project_audio_locale(L.snapshot_current_audio_locale(dub), "zh")
    held = M.dub_holds(back, "en")
    assert [b for b, _ in held] == [dub["scenes"][1]["index"]] and held[0][1] > 3
    assert back["language"] == "zh"


def test_cli_dub_and_locale_export(tmp_path, monkeypatch):
    from paperwing import __main__ as cli
    st, fake = voiced_custom(tmp_path)
    monkeypatch.setattr(cli, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    seen = []
    monkeypatch.setattr(cinema, "export_story_film",
                        lambda d, webm, mp4, log: seen.append((os.path.basename(webm),
                                                               json.load(open(os.path.join(d, "project.json")))["language"])))
    cli.main(["dub", str(tmp_path), "--locale", "zh"])
    p = json.load(open(tmp_path / "project.json", encoding="utf-8"))
    assert p["language"] == "en" and L.count_locale_recorded_beats(p, "zh") == len(p["scenes"])
    cli.main(["export", str(tmp_path), "--locale", "zh"])
    assert seen == [("master_zh.webm", "zh")]
    assert json.load(open(tmp_path / "project.json", encoding="utf-8"))["language"] == "en"


def test_a_manifest_run_of_some_stages_makes_pictures_first_and_clips_second(tmp_path, monkeypatch):
    """PAPERWING_STAGES (the studio's Make pictures, then Make clips): no clip, film or dub until the clips run."""
    fake = FakeGemini()
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    exported = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log: exported.append(os.path.basename(webm)))
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    mf = tmp_path / "pw_test.json"
    mf.write_text(json.dumps({"kind": "paperwing", "budget_usd": 30, "minutes": 60, "dub": ["zh"],
                              "custom": {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑",
                                         "language": "en", "source": "story.txt"}}))
    out = tmp_path / "out"
    monkeypatch.setenv("PAPERWING_STAGES", "storyboard voices sheets keyframes music")
    r = M.run(str(mf), str(out), log=lambda *a: None)
    p = json.load(open(out / "project.json", encoding="utf-8"))
    assert not r["stopped"] and r["dubbed"] == [] and exported == []
    assert p["scenes"] and all(s.get("keyframeImage") and s.get("narrationAudio") for s in p["scenes"])
    assert not any(s.get("videoClipUrl") for s in p["scenes"]) and any(
        (c or {}).get("audio") for c in (p.get("musicCues") or {}).values())
    n = len(fake.calls)
    monkeypatch.setenv("PAPERWING_STAGES", "videos")
    r = M.run(str(mf), str(out), log=lambda *a: None)
    p = json.load(open(out / "project.json", encoding="utf-8"))
    assert all(s.get("videoClipUrl") for s in p["scenes"]) and r["dubbed"] == ["zh"]
    assert exported == ["the-tortoise-and-the-hare.webm", "master_zh.webm"]
    assert len(fake.calls) > n


def test_a_dubs_captions_set_that_languages_film_alone_and_the_film_keeps_its_own(tmp_path, monkeypatch):
    """A dub entry's "captions" (e.g. "zh": a Chinese dub's film with Chinese text only) is that film's Captions choice,
    as an owner sets it in the Screening Room before exporting it; the main film and the saved project keep theirs.
    A manifest's own "captions" is saved with the film as its "captionMode"."""
    fake = FakeGemini()
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    exported = []

    def export(project_dir, webm, mp4, log, **kw):
        with open(os.path.join(project_dir, "project.json"), encoding="utf-8") as f:
            p = json.load(f)
        exported.append((os.path.basename(webm), p["language"], kw.get("caption_mode"), p.get("captionMode")))
    monkeypatch.setattr(cinema, "export_story_film", export)
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    first = tmp_path / "pw_test.json"
    first.write_text(json.dumps({"kind": "paperwing", "budget_usd": 30, "minutes": 60,
                                 "custom": {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑",
                                            "language": "en", "source": "story.txt"}}))
    out = tmp_path / "out"
    M.run(str(first), str(out), log=lambda *a: None)
    dub = tmp_path / "dub.json"
    dub.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 30,
                               "dub": [{"locale": "zh", "lines": {"1": "从前，有只兔子笑话乌龟。"}, "captions": "zh"}]},
                              ensure_ascii=False))
    exported.clear()
    M.run(str(dub), str(out), log=lambda *a: None)
    assert exported == [("the-tortoise-and-the-hare.webm", "en", None, "bilingual"),
                        ("master_zh.webm", "zh", "zh", "bilingual")]
    p = json.load(open(out / "project.json", encoding="utf-8"))
    assert p["captionMode"] == "bilingual" and p["language"] == "en"
    # the Chinese-only film's lines and cards: the dub's own line alone, the Chinese title alone
    zh = L.switch_project_audio_locale(p, "zh")
    assert cinema.get_scene_caption_lines(zh["scenes"][0], "zh", "zh") == ["从前，有只兔子笑话乌龟。"]
    assert cinema._titles("zh", p["title"], p["nativeTitle"], "zh", "narration") == ("龟兔赛跑", None)
    # a film's own captions: saved as its "captionMode", as the Screening Room's choice
    own = tmp_path / "own.json"
    own.write_text(json.dumps({"kind": "paperwing", "film": True, "budget_usd": 5, "minutes": 30, "captions": "en"}))
    logs, exported[:] = [], []
    M.run(str(own), str(out), log=logs.append)
    assert json.load(open(out / "project.json", encoding="utf-8"))["captionMode"] == "en"
    assert exported[0][3] == "en" and any("captions: en" in line for line in logs)
    for bad, why in (({"kind": "paperwing", "film": True, "captions": "chinese"}, '"captions" must be one of'),
                     ({"kind": "paperwing", "film": True, "dub": [{"locale": "zh", "captions": "cn"}]},
                      'zh: "captions" must be one of')):
        mf = tmp_path / "bad.json"
        mf.write_text(json.dumps({"budget_usd": 5, "minutes": 30, **bad}))
        with pytest.raises(M.ManifestError, match=why):
            M.run(str(mf), str(out), dry_run=True, log=lambda *a: None)
    with pytest.raises(ValueError, match="captions must be one of"):
        cinema.Film({"scenes": [{}]}, str(out), caption_mode="cn")
