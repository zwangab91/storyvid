"""Opening a Paperwing Studio archive (paperwing/archive.py) and runs that start from one (a manifest's "archive"),
offline against tests/paperwing_fake.py, with AI Studio's own Kuafu (paperwing/runs/aistudio/kuafu)."""
import base64
import json
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini  # noqa: E402
from paperwing import archive as A, cinema, manifest as M  # noqa: E402
from paperwing.genai import Client  # noqa: E402

KUAFU = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs", "aistudio", "kuafu")


def quiet(*a, **k):
    pass


def scene_json(i: int) -> dict:
    with open(os.path.join(KUAFU, "project_manifest.json"), encoding="utf-8") as f:
        folder = json.load(f)["departments"]["scenes"][i]["folder"]
    with open(os.path.join(KUAFU, folder, "scene.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def gem(monkeypatch):
    fake = FakeGemini(long_first_beat=False)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    fake.exported = []
    monkeypatch.setattr(cinema, "export_story_film",
                        lambda d, webm, mp4, log: fake.exported.append(os.path.basename(webm)))
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_RETAKE", "PAPERWING_CLIPS", "PAPERWING_PARALLEL",
                "PAPERWING_BEATS"):
        monkeypatch.delenv(var, raising=False)
    return fake


def manifest(tmp_path, name="pw_arch", **kw) -> str:
    m = {"kind": "paperwing", "archive": os.path.abspath(KUAFU), "budget_usd": 60, "minutes": 60, **kw}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({k: v for k, v in m.items() if v is not None}), encoding="utf-8")
    return str(path)


def test_an_archive_opens_as_paperwings_load_from_drive(tmp_path):
    """The fields Paperwing's loadProjectFromDrive reads, from the files it reads them from; media copied, not
    re-encoded; the clips the copy lacks are left out, as a file missing from Drive is."""
    p = A.load_project(KUAFU, str(tmp_path))
    assert (p["language"], p["activeAudioLocale"], p["voiceName"]) == ("en", "en", "Charon")  # as it was saved
    assert p["sourceText"].startswith("远古时候，北方住着一位身材高大") and p["pronunciationGuide"] == ""
    assert p["groundingTrace"]["promptBeforeGrounding"].startswith("Story Title: Kuafu Chases the Sun (夸父逐日)")
    with open(os.path.join(KUAFU, "02_lookdev", "style_bible.json"), encoding="utf-8") as f:
        assert p["styleProfile"] == json.load(f)
    [kuafu] = p["characters"]
    assert kuafu["id"] == "kuafu" and kuafu["referenceSheetStatus"] == "ready"
    with open(os.path.join(KUAFU, "02_lookdev", "characters", "kuafu", "reference_sheet.jpg"), "rb") as a, \
            open(os.path.join(tmp_path, kuafu["referenceSheetImage"]), "rb") as b:
        assert a.read() == b.read()
    assert [s["index"] for s in p["scenes"]] == [1, 2, 3, 4, 5, 6]
    s1 = p["scenes"][0]
    assert s1["visualPrompt"] == scene_json(0)["visualPrompt"] and s1["motionPrompt"] == scene_json(0)["motionPrompt"]
    assert s1["keyframeStatus"] == "ready" and "videoClipUrl" not in s1 and s1["videoStatus"] == "idle"
    assert s1["narrationText"].startswith("Amid the ancient") and "narrationAudio" not in s1  # no English takes here
    assert p["audioLocales"]["zh"]["masterNarrationTracks"] and "masterNarrationTracks" not in p["audioLocales"]["en"]
    assert sorted(p["musicCues"]) == ["heroic-warm", "joyful-finale", "somber-tense"] and p["musicVolume"] == 0.28
    assert p["scenes"][5]["characterIds"] == [] and p["scenes"][5]["referenceMode"] == "style-only"


def test_prepare_switches_to_the_pictures_locale_and_leaves_out_what_is_remade(tmp_path):
    p = A.prepare(A.load_project(KUAFU, str(tmp_path)), "zh")
    assert (p["language"], p["voiceName"]) == ("zh", "Charon")
    for i, s in enumerate(p["scenes"]):
        zh = scene_json(i)["locales"]["zh"]
        assert s["narrationText"] == zh["narrationText"] == scene_json(i)["videoRenderedNarrationText"]
        assert s["narrationDurationSec"] == zh["narrationDurationSec"] and s["narrationStatus"] == "ready"
        assert s["keyframeImage"] and os.path.isfile(os.path.join(tmp_path, s["narrationAudio"]))
    assert sorted(p["masterNarrationTracks"]) == ["onetake-1796056021139-ch1", "onetake-1796056021139-ch2"]
    q = A.prepare(p, None, ["keyframes", "voices", "sheets", "music"])
    assert not any(s.get("keyframeImage") or s.get("narrationAudio") for s in q["scenes"])
    assert not q["characters"][0].get("referenceSheetImage") and not q.get("musicAudio")
    assert p["scenes"][0]["keyframeImage"]  # the project given is left as it was
    with pytest.raises(A.ArchiveError, match="unknown storyboard"):
        A.prepare(p, None, ["storyboard"])


def test_an_archive_run_makes_only_what_the_archive_lacks_with_its_own_inputs(tmp_path, gem):
    """AI Studio's Kuafu without its clips: the run makes the six clips and nothing else, each from the archive's own
    keyframe, sheet, prompts and Chinese line, at the length its voice gives (Nov 30: voice + 1.0 s)."""
    out = str(tmp_path / "out")
    r = M.run(manifest(tmp_path, locale="zh", paperwing="b6556b2"), out, log=quiet)
    assert not r["stopped"]
    kinds = {c[1].rsplit("/", 1)[-1].split(":")[0] for c in gem.calls}
    assert kinds == {"interactions"}, kinds  # no storyboard, voice, sheet, keyframe or cue was paid for
    clips = [c[2] for c in gem.calls]
    assert [c["response_format"]["duration"] for c in clips] == ["11s", "11s", "10s", "10s", "10s", "11s"]
    with open(os.path.join(KUAFU, "02_lookdev", "characters", "kuafu", "reference_sheet.jpg"), "rb") as f:
        sheet = base64.b64encode(f.read()).decode()
    with open(os.path.join(KUAFU, "project_manifest.json"), encoding="utf-8") as f:
        listed = json.load(f)["departments"]["scenes"]
    for i, body in enumerate(clips):
        with open(os.path.join(KUAFU, listed[i]["keyframePath"]), "rb") as f:
            assert body["input"][0]["data"] == base64.b64encode(f.read()).decode()
        images = [x["data"] for x in body["input"] if x["type"] == "image"]
        assert (sheet in images) == (i < 5)  # beat 6 is scenery: no cast, no sheet
        text = body["input"][-1]["text"]
        zh = scene_json(i)["locales"]["zh"]
        assert scene_json(i)["motionPrompt"] in text and f'"{zh["translationText"]}"' in text  # Paperwing quotes the
        # English line in a Chinese film's clip request
    p = json.load(open(os.path.join(out, "project.json"), encoding="utf-8"))
    assert all(s["videoClipUrl"] for s in p["scenes"]) and gem.exported == ["kuafu-chases-the-sun.webm"]
    assert r["spent_usd"] == pytest.approx(r["estimated_usd"], rel=0.05)


def test_remade_keyframes_are_drawn_from_the_archives_prompts_and_sheet(tmp_path, gem, monkeypatch):
    monkeypatch.setenv("PAPERWING_STAGES", "keyframes")
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, locale="zh", paperwing="b6556b2", remake=["keyframes", "clips"]), out, log=quiet)
    drawn = [json.dumps(c[2], ensure_ascii=False) for c in gem.calls]
    assert len(drawn) == 6 and all("banana" in c[1] for c in gem.calls)
    for i, body in enumerate(drawn):
        assert json.dumps(scene_json(i)["visualPrompt"], ensure_ascii=False)[1:-1] in body
    assert all("apparent age, facial structure, surface" in b for b in drawn[:5])  # b6556b2's identity lock


def test_a_manifest_names_one_source_and_archive_options_only_with_an_archive(tmp_path):
    with pytest.raises(M.ManifestError, match='exactly one of "pilot", "custom", "archive" or "film"'):
        M.load(manifest(tmp_path, "pw_two", pilot="pilot-kuafu"))
    with pytest.raises(M.ManifestError, match='"remake" must be a list'):
        M.load(manifest(tmp_path, "pw_r", remake=["storyboard"]))
    with pytest.raises(M.ManifestError, match='"locale" must be one of'):
        M.load(manifest(tmp_path, "pw_l", locale="fr"))
    path = tmp_path / "pw_p.json"
    path.write_text(json.dumps({"kind": "paperwing", "pilot": "pilot-kuafu", "remake": ["clips"]}))
    with pytest.raises(M.ManifestError, match='go with "archive"'):
        M.load(str(path))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(M.ManifestError, match="not a Paperwing Studio archive"):
        M.load(manifest(tmp_path, "pw_e", archive=str(empty)))
    assert M.base_locale(M.load(manifest(tmp_path, "pw_b"))) == "en"  # as the archive was saved
    assert M.base_locale(M.load(manifest(tmp_path, "pw_z", locale="zh"))) == "zh"


def test_a_dry_run_of_an_archive_writes_nothing(tmp_path, gem):
    out = tmp_path / "out"
    r = M.run(manifest(tmp_path, locale="zh", paperwing="b6556b2"), str(out), dry_run=True, log=quiet)
    assert r["estimated_usd"] == pytest.approx(63 * M.CLIP_USD_PER_SEC, rel=0.01) and not gem.calls
    assert not os.listdir(out)


def test_the_committed_manifests_load(tmp_path):
    for name in ("pw_kuafu_aistudio", "pw_kuafu_aistudio_keyframes", "pw_kuafu_aistudio_prompts",
                 "pw_kuafu_aistudio_prompts_guide"):
        m = M.load(os.path.join(KUAFU, "..", "..", f"{name}.json"))
        assert m["_archive"] == os.path.normpath(KUAFU) and M.base_locale(m) == "zh"
    shutil.rmtree(tmp_path, ignore_errors=True)


def test_a_prompts_only_run_keeps_none_of_the_archives_media(tmp_path, gem):
    """"remake" of every kind: AI Studio's text (storyboard, cast and style bible, music prompts) and nothing else. The
    run voices, draws, animates and scores everything; its folder holds no file of the archive's, the cover is its own
    first keyframe, and no locale bundle still points at the archive's takes."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, locale="zh", paperwing="b6556b2", remake=list(A.REMAKE)), out, log=quiet)
    p = json.load(open(os.path.join(out, "project.json"), encoding="utf-8"))
    archive_bytes = set()
    for root, _dirs, files in os.walk(KUAFU):
        for n in files:
            if n.endswith((".jpg", ".png", ".wav", ".mp3")):
                with open(os.path.join(root, n), "rb") as f:
                    archive_bytes.add(f.read())
    media = os.listdir(os.path.join(out, "media"))
    assert media and not [n for n in media if open(os.path.join(out, "media", n), "rb").read() in archive_bytes]
    assert p["coverImage"] == p["scenes"][0]["keyframeImage"]
    assert p["characters"][0]["referenceSheetImage"] and all(s["videoClipUrl"] for s in p["scenes"])
    assert all(c.get("audio") for c in p["musicCues"].values()) and p["masterNarrationTracks"]
    assert [s["narrationText"] for s in p["scenes"]] == [scene_json(i)["locales"]["zh"]["narrationText"]
                                                         for i in range(6)]  # the words are AI Studio's
    for bundle in p["audioLocales"].values():
        for saved in (bundle.get("scenes") or {}).values():
            assert not saved.get("narrationAudio") or saved["narrationAudio"] in [s["narrationAudio"] for s in p["scenes"]]
    image_calls = [c for c in gem.calls if "imageConfig" in json.dumps(c[2])]
    assert len(image_calls) == 7 and gem.exported  # one cast sheet and six keyframes


def test_a_pronunciation_guide_re_voices_the_film_and_keeps_its_pictures(tmp_path, gem):
    """A manifest's "pronunciation" is Paperwing's Pronunciation Guide: set on the project as an owner types it, so
    Auto Produce records the One-Take again with the hint in the voice's style and keeps every keyframe and clip."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, locale="zh", paperwing="b6556b2"), out, log=quiet)
    before = json.load(open(os.path.join(out, "project.json"), encoding="utf-8"))
    hint = "夸父 (Kuā Fù — 父 is fourth tone fù as in 父亲 / not fǔ)"
    path = manifest(tmp_path, "pw_fu", locale="zh", paperwing="b6556b2", pronunciation=hint)
    gem.calls.clear()
    est = M.run(path, out, dry_run=True, log=quiet)["estimated_usd"]
    assert est == pytest.approx(M.VOICE_SESSION_USD) and not gem.calls  # only the voice session is counted
    r = M.run(path, out, log=quiet)
    assert not r["stopped"]
    bodies = [json.dumps(c[2], ensure_ascii=False) for c in gem.calls]
    assert not [b for b in bodies if '"interactions"' in b or "imageConfig" in b or "response_format" in b]
    styles = [p["speechMetadata"]["style"] for c in gem.calls for part in c[2].get("contents", [])
              for p in part.get("parts", []) if "speechMetadata" in p]
    assert styles and all(f"Pronunciation guidance (follow exact readings and tones): {hint}." in s for s in styles)
    p = json.load(open(os.path.join(out, "project.json"), encoding="utf-8"))
    assert p["pronunciationGuide"] == hint
    with_kuafu = [s for s in p["scenes"] if "夸父" in s["narrationText"]]
    assert len(with_kuafu) == 4 and all(s["recordedPronunciationGuide"] == hint for s in with_kuafu)
    for a, b in zip(before["scenes"], p["scenes"]):
        assert (a["keyframeImage"], a["videoClipUrl"]) == (b["keyframeImage"], b["videoClipUrl"])
    assert p["masterNarrationTracks"] != before["masterNarrationTracks"] and gem.exported[-1].endswith(".webm")
    gem.calls.clear()
    M.run(path, out, log=quiet)  # the guide is already the project's: nothing to record again
    assert not gem.calls
    with pytest.raises(M.ManifestError, match='"pronunciation" must be text'):
        M.load(manifest(tmp_path, "pw_bad", pronunciation=["夸父"]))
