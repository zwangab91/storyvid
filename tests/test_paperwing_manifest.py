"""Manifest runs and the spend ledger (paperwing/manifest.py, paperwing/genai.py): what a run pays for, what it saves
and what it reports, offline against tests/paperwing_fake.py."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini, Resp  # noqa: E402
from paperwing import cinema, genai, manifest as M  # noqa: E402
from paperwing.genai import Client, GeminiError, Ledger  # noqa: E402
from paperwing.measure import compute_target_video_duration_sec  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step. "
         "Halfway there the hare lay down in the shade. Soon he was fast asleep. "
         "The tortoise passed him without a sound. She kept going all afternoon. "
         "The hare woke as the sun went down. He ran as fast as he could. "
         "But the tortoise was already at the oak. Slow and steady wins the race.")
RUNS = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs")


def quiet(*a, **k):
    pass


def director_calls(calls):
    return [c for c in calls if "master children's picture-book director" in json.dumps(c[2])]


@pytest.fixture
def gem(monkeypatch):
    """A fake Gemini behind every manifest run, and a stand-in export that records the films it was asked for."""
    fake = FakeGemini(long_first_beat=False)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    fake.exported = []
    monkeypatch.setattr(cinema, "export_story_film",
                        lambda d, webm, mp4, log: fake.exported.append(os.path.basename(webm)))
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_BEATS"):
        monkeypatch.delenv(var, raising=False)
    return fake


def manifest(tmp_path, name="pw_test", **kw) -> str:
    m = {"kind": "paperwing", "budget_usd": 60, "minutes": 60, **kw}
    m = {k: v for k, v in m.items() if v is not None}
    if m.get("custom"):
        (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
        m["custom"] = {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑", "language": "en",
                       "source": "story.txt"}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(m), encoding="utf-8")
    return str(path)


def project(out) -> dict:
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- re-runs pay only for what is missing

def test_fresh_rebuild_runs_of_some_stages_are_paid_for_once(tmp_path, gem, monkeypatch):
    """A fresh-rebuild manifest run with stages that leave out the storyboard (the studio's Make clips) used to stay
    "fresh" on every re-run and pay for everything again."""
    mf = manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild")
    out = str(tmp_path / "out")
    for stages in ("voices sheets keyframes", "videos"):
        monkeypatch.setenv("PAPERWING_STAGES", stages)
        r = M.run(mf, out, log=quiet)
        assert r["spent_usd"] > 0 and not r["stopped"]
        n = len(gem.calls)
        r = M.run(mf, out, log=quiet)
        assert len(gem.calls) == n and r["spent_usd"] == 0, stages
    p = project(out)
    assert p["autoProduce"]["mode"] == "fresh-rebuild" and "storyboardAt" not in p["autoProduce"]
    assert all(s.get("videoClipUrl") for s in p["scenes"]) and not director_calls(gem.calls)
    # the manifest still asks for the Director: the first run that includes the storyboard rebuilds it, once
    monkeypatch.delenv("PAPERWING_STAGES")
    M.run(mf, out, log=quiet)
    assert len(director_calls(gem.calls)) == 1 and "storyboardAt" in project(out)["autoProduce"]
    n = len(gem.calls)
    M.run(mf, out, log=quiet)
    assert len(gem.calls) == n


def test_a_fresh_rebuild_with_every_stage_is_unchanged(tmp_path, gem):
    mf = manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild")
    out = str(tmp_path / "out")
    assert M.run_mode(M.load(mf), M.new_project(M.load(mf))) == "fresh-rebuild"
    M.run(mf, out, log=quiet)
    p = project(out)
    assert len(director_calls(gem.calls)) == 1 and set(p["autoProduce"]) == {"mode", "storyboardAt"}
    assert all(s["id"].startswith("pilot-kuafu-s-") and s.get("videoClipUrl") for s in p["scenes"])
    assert gem.exported == ["kuafu-chases-the-sun.webm"]
    assert M.run_mode(M.load(mf), p) == "smart-complete"


def test_the_studios_rebuild_from_scratch_rebuilds_a_film_an_earlier_rebuild_made(tmp_path, gem):
    """A run the site starts is one press of Auto Produce, not a re-run of a manifest: on a film that a fresh rebuild
    made (every r3 film), "Rebuild From Scratch" used to carry on as "Complete Missing Steps" and make nothing."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild"), out, log=quiet)
    before = project(out)
    film = manifest(tmp_path, "film", film=True, mode="fresh-rebuild", export=True, budget_usd=120)
    assert M.run_mode(M.load(film), before) == "fresh-rebuild"
    n = len(director_calls(gem.calls))
    M.run(film, out, log=quiet)
    after = project(out)
    assert len(director_calls(gem.calls)) == n + 1
    assert after["autoProduce"]["storyboardAt"] > before["autoProduce"]["storyboardAt"]
    assert {s["id"] for s in after["scenes"]}.isdisjoint(s["id"] for s in before["scenes"])
    assert all(s.get("videoClipUrl") for s in after["scenes"])
    assert M.run_mode(M.load(film), after) == "fresh-rebuild"  # the next press rebuilds again
    smart = manifest(tmp_path, "film2", film=True, mode="smart-complete", export=True, budget_usd=200)
    n = len(gem.calls)
    M.run(smart, out, log=quiet)  # "Complete Missing Steps" on a finished film pays for nothing
    assert len(gem.calls) == n


def test_a_new_custom_story_gets_its_storyboard_before_any_other_stage(tmp_path, gem, monkeypatch):
    """Voicing or drawing the one-beat placeholder made it stop looking like one, so the Director never ran."""
    mf = manifest(tmp_path, custom=True)
    out = str(tmp_path / "out")
    for stages in ("voices", "keyframes", "sheets music", "videos"):
        monkeypatch.setenv("PAPERWING_STAGES", stages)
        with pytest.raises(M.ManifestError, match="storyboard"):
            M.run(mf, out, log=quiet)
        with pytest.raises(M.ManifestError, match="storyboard"):
            M.run(mf, out, dry_run=True, log=quiet)
    assert gem.calls == []
    monkeypatch.setenv("PAPERWING_STAGES", "storyboard voices sheets keyframes music")
    M.run(mf, out, log=quiet)
    assert len(director_calls(gem.calls)) == 1 and len(project(out)["scenes"]) > 1


# --------------------------------------------------------------------------- a retake makes one beat's clip again

def clip_calls(calls):
    return [c for c in calls if c[1].endswith("/interactions")]


def test_a_retake_makes_only_those_beats_clips_again_and_renders_the_film(tmp_path, gem, monkeypatch):
    """PAPERWING_RETAKE (the workflow's `retake`): a clip that drifted is made again with the request it was made with,
    and nothing else is paid for."""
    mf = manifest(tmp_path, pilot="pilot-kuafu")
    out = str(tmp_path / "out")
    M.run(mf, out, log=quiet)
    before = project(out)
    first = [c[2] for c in clip_calls(gem.calls)]
    n, films = len(gem.calls), len(gem.exported)
    # the estimate counts the retake, and a dry run changes nothing
    est = M.run(mf, out, dry_run=True, retake=(2,), log=quiet)["estimated_usd"]
    beat2 = next(s for s in before["scenes"] if s["index"] == 2)
    secs = compute_target_video_duration_sec(beat2, "auto", before["language"])
    assert est == round(secs * M.CLIP_USD_PER_SEC, 2) and project(out) == before and len(gem.calls) == n
    monkeypatch.setenv("PAPERWING_RETAKE", "2")
    r = M.run(mf, out, log=quiet)
    new = gem.calls[n:]
    assert len(new) == 1 and clip_calls(new) and r["spent_usd"] > 0 and not r["stopped"]
    assert new[0][2] in first  # the same request as the clip it replaces
    after = project(out)
    for a, b in zip(before["scenes"], after["scenes"]):
        same = {k: v for k, v in a.items() if not k.startswith("video")}
        assert same == {k: v for k, v in b.items() if not k.startswith("video")}
        assert (a.get("videoInteractionId") == b.get("videoInteractionId")) == (a["index"] != 2)
        assert b.get("videoClipUrl") and b["videoStatus"] == "ready"
    assert len(gem.exported) == films + 1  # the film is rendered again
    monkeypatch.delenv("PAPERWING_RETAKE")
    M.run(mf, out, log=quiet)  # without it, nothing is made again
    assert len(gem.calls) == n + 1


def test_a_film_manifest_works_on_the_film_in_its_folder(tmp_path, gem, monkeypatch):
    """The studio's runs (paperwing/job.py writes a "film" manifest after loading the film from the bucket): Auto
    Produce on the project as it is, in the project's own language; export_only renders it and pays for nothing."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)  # the film as an earlier run left it
    p = project(out)
    n, films = len(gem.calls), len(gem.exported)
    film = manifest(tmp_path, "site", film=True)
    assert M.base_locale(M.load(film), p) == p["language"] == "zh"
    r = M.run(film, out, log=quiet)  # nothing is missing: Complete Missing Steps pays for nothing
    assert r["spent_usd"] == 0 and len(gem.calls) == n and len(gem.exported) == films + 1
    monkeypatch.setenv("PAPERWING_RETAKE", "2")
    r = M.run(film, out, log=quiet)
    assert len(gem.calls) == n + 1 and clip_calls(gem.calls[n:]) and r["spent_usd"] > 0
    monkeypatch.delenv("PAPERWING_RETAKE")
    render = manifest(tmp_path, "render", film=True, export_only=True)
    assert M.run(render, out, dry_run=True, log=quiet) == {"estimated_usd": 0.0, "spent_usd": 0.0}
    r = M.run(render, out, log=quiet)
    assert r["spent_usd"] == 0 and len(gem.calls) == n + 1 and len(gem.exported) == films + 3
    with pytest.raises(M.ManifestError, match="there is none"):  # the job writes the film into the folder first
        M.run(film, str(tmp_path / "empty"), log=quiet)
    with pytest.raises(M.ManifestError, match="no film to render"):
        M.run(render, str(tmp_path / "empty2"), log=quiet)
    p = project(out)
    p["scenes"][1].pop("videoClipUrl")
    json.dump(p, open(os.path.join(out, "project.json"), "w", encoding="utf-8"))
    with pytest.raises(M.ManifestError, match="no clip for beat 2"):  # a film with a beat to make is not rendered
        M.run(render, out, log=quiet)
    monkeypatch.setenv("PAPERWING_STAGES", "videos")
    with pytest.raises(M.ManifestError, match="as it is"):
        M.run(render, out, log=quiet)
    for bad in ({"film": "yes"}, {"film": True, "pilot": "pilot-kuafu"}, {"film": True, "export_only": "yes"}):
        with pytest.raises(M.ManifestError):
            M.load(manifest(tmp_path, "bad", **bad))


def test_a_film_manifest_can_give_the_run_a_new_story_text(tmp_path, gem):
    """An experiment rebuilds a film from a new text without changing the film: "story" sets the project's story
    text (Paperwing's Source Story Manuscript) at the start of the run, and a fresh rebuild's Director reads it."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    longer = "很久很久以前，有一个巨人。" * 60
    (tmp_path / "long.txt").write_text(longer + "\n", encoding="utf-8")
    mf = manifest(tmp_path, "long", film=True, story="long.txt", mode="fresh-rebuild", beats="story")
    plan = M.run(mf, out, dry_run=True, log=quiet)
    assert project(out)["sourceText"] != longer  # a dry run changes nothing
    assert plan["estimated_usd"] > 0
    lines = []
    M.run(mf, out, log=lines.append)
    p = project(out)
    assert p["sourceText"] == longer and any("story text from long.txt" in x for x in lines)
    director = [c for c in gem.calls if longer[:40] in json.dumps(c[2], ensure_ascii=False)]
    assert director, "the Director never read the new text"
    for bad, why in (({"pilot": "pilot-kuafu", "story": "long.txt"}, "goes with"),
                     ({"film": True, "story": "missing.txt"}, "cannot read"),
                     ({"film": True, "story": 3}, "must name")):
        with pytest.raises(M.ManifestError, match=why):
            M.load(manifest(tmp_path, "bad", **bad))
    (tmp_path / "blank.txt").write_text("  \n", encoding="utf-8")
    with pytest.raises(M.ManifestError, match="is empty"):
        M.load(manifest(tmp_path, "bad", film=True, story="blank.txt"))


def test_a_film_manifest_can_give_beats_new_lines(tmp_path, gem):
    """"lines" sets beats' narration and caption translation at the start of the run, as typed into Paperwing's
    storyboard stage: Paperwing's own rules then record the voiceover again and make only those beats' clips again."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    before = project(out)
    n = len(gem.calls)
    line = ["夸父拄着木杖，一步一步向前走。", "Leaning on his staff, Kuafu walked on, step by step."]
    mf = manifest(tmp_path, "lines", film=True, lines={"2": line})
    plan = M.run(mf, out, dry_run=True, log=quiet)
    assert project(out) == before and len(gem.calls) == n and plan["estimated_usd"] > 0  # the estimate counts it
    said = []
    M.run(mf, out, log=said.append)
    after = project(out)
    b2 = next(s for s in after["scenes"] if s["index"] == 2)
    assert [b2["narrationText"], b2["translationText"]] == line and b2["videoRenderedNarrationText"] == line[0]
    assert b2["recordedNarrationText"] == line[0] and any("new lines for beat 2" in x for x in said)
    made = clip_calls(gem.calls[n:])
    assert len(made) == 1  # beat 2's clip, for its new line; every other beat keeps its line and clip
    for a, b in zip(before["scenes"], after["scenes"]):
        assert (a.get("videoInteractionId") == b.get("videoInteractionId")) == (a["index"] != 2)
        if a["index"] != 2:
            assert a["narrationText"] == b["narrationText"]
    n = len(gem.calls)
    M.run(mf, out, log=quiet)  # the lines are the film's now: nothing is made again
    assert len(gem.calls) == n
    for bad, why in (({"pilot": "pilot-kuafu", "lines": {"2": line}}, "goes with"),
                     ({"film": True, "lines": {"two": line}}, "not a beat number"),
                     ({"film": True, "lines": {"2": ["only one"]}}, "two texts"),
                     ({"film": True, "lines": {"2": ["", "x"]}}, "two texts"),
                     ({"film": True, "lines": []}, "must map")):
        with pytest.raises(M.ManifestError, match=why):
            M.load(manifest(tmp_path, "bad", **bad))
    with pytest.raises(M.ManifestError, match="no beat 99"):
        M.run(manifest(tmp_path, "far", film=True, lines={"99": line}), out, log=quiet)
    with pytest.raises(M.ManifestError, match="fresh rebuild"):
        M.run(manifest(tmp_path, "fresh", film=True, mode="fresh-rebuild", lines={"2": line}), out, log=quiet)
    assert len(gem.calls) == n


def test_a_film_manifest_can_give_beats_new_motion_used_by_their_retakes(tmp_path, gem):
    """"motion" sets beats' motion prompts as typed into Paperwing's storyboard stage. Paperwing makes a clip again only
    for a new line, so the beat keeps its clip until it is retaken; the retake's request carries the new motion. A new
    translation alone changes only the caption."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    before, n = project(out), len(gem.calls)
    b2 = next(s for s in before["scenes"] if s["index"] == 2)
    words = "Kuafu takes one slow step forward, keeping his staff in the same hand."
    mf = manifest(tmp_path, "motion", film=True, motion={"2": words},
                  lines={"3": [next(s for s in before["scenes"] if s["index"] == 3)["narrationText"], "A new caption."]})
    said = []
    M.run(mf, out, log=said.append)
    after = project(out)
    assert len(gem.calls) == n and any("new motion for beat 2 (beat 2 keep their clips" in x for x in said)
    assert next(s for s in after["scenes"] if s["index"] == 2)["motionPrompt"] == words
    assert next(s for s in after["scenes"] if s["index"] == 3)["translationText"] == "A new caption."
    assert not any("new lines" in x for x in said)  # a caption is not a line: no voice, no clip
    M.run(mf, out, retake=(2,), log=quiet)
    made = clip_calls(gem.calls[n:])
    assert len(made) == 1 and words in json.dumps(made[0][2]) and b2["motionPrompt"] not in json.dumps(made[0][2])
    for bad, why in (({"pilot": "pilot-kuafu", "motion": {"2": words}}, "goes with"),
                     ({"film": True, "motion": {"2": ""}}, "a text"),
                     ({"film": True, "motion": ["x"]}, "must map")):
        with pytest.raises(M.ManifestError, match=why):
            M.load(manifest(tmp_path, "bad", **bad))
    with pytest.raises(M.ManifestError, match="no beat 99"):
        M.run(manifest(tmp_path, "far", film=True, motion={"99": words}), out, log=quiet)


def test_a_film_manifest_can_give_beats_a_new_cast_used_by_their_retakes(tmp_path, gem):
    """"cast" sets beats' characterIds as ticked in Paperwing's storyboard stage (an empty list: style-only, the
    storyboard's rule). Nothing is made again by itself; the beat's retake sends its clip only the new cast's sheets."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    before, n = project(out), len(gem.calls)
    b = next(s for s in before["scenes"] if s.get("characterIds"))
    k = b["index"]
    images = lambda call: sum(1 for x in call[2]["input"] if x.get("type") == "image")
    mf = manifest(tmp_path, "cast", film=True, cast={str(k): []})
    said = []
    M.run(mf, out, log=said.append)
    after = next(s for s in project(out)["scenes"] if s["index"] == k)
    assert len(gem.calls) == n and any(f"new cast for beat {k}" in x for x in said)
    assert after["characterIds"] == [] and after["referenceMode"] == "style-only"
    assert after["videoClipUrl"] == b["videoClipUrl"]  # kept until it is retaken
    M.run(mf, out, retake=(k,), log=quiet)
    made = clip_calls(gem.calls[n:])
    assert len(made) == 1 and images(made[0]) == 1  # the keyframe alone: no sheet
    M.run(manifest(tmp_path, "back", film=True, cast={str(k): b["characterIds"]}), out, retake=(k,), log=quiet)
    again = clip_calls(gem.calls[n:])
    assert len(again) == 2 and images(again[1]) == 1 + len(b["characterIds"][:4])
    assert next(s for s in project(out)["scenes"] if s["index"] == k)["referenceMode"] == "full"
    for bad, why in (({"pilot": "pilot-kuafu", "cast": {"2": []}}, "goes with"),
                     ({"film": True, "cast": {"2": "kuafu"}}, "list of character ids"),
                     ({"film": True, "cast": {"2": [""]}}, "list of character ids"),
                     ({"film": True, "cast": {"x": []}}, "not a beat number"),
                     ({"film": True, "cast": {}}, "must map")):
        with pytest.raises(M.ManifestError, match=why):
            M.load(manifest(tmp_path, "bad", **bad))
    with pytest.raises(M.ManifestError, match="no character nobody"):
        M.run(manifest(tmp_path, "who", film=True, cast={"2": ["nobody"]}), out, log=quiet)
    with pytest.raises(M.ManifestError, match="no beat 99"):
        M.run(manifest(tmp_path, "far", film=True, cast={"99": []}), out, log=quiet)


def test_a_film_manifest_can_give_a_beat_a_new_picture(tmp_path, gem):
    """"visual" sets a beat's visual prompt as an owner edits it and presses the keyframe's Generate: that beat's
    keyframe is drawn again from it and animated again, once; nothing else is made again."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    before, n = project(out), len(gem.calls)
    words = "Five village children who each look different, running across the meadow."
    mf = manifest(tmp_path, "visual", film=True, visual={"3": words})
    said = []
    M.run(mf, out, dry_run=True, log=said.append)
    assert any(" 1 images" in x for x in said) and len(gem.calls) == n and project(out) == before
    M.run(mf, out, dry_run=True, retake=(3,), log=quiet)  # a retake of the same beat is planned before the edit
    said = []
    M.run(mf, out, log=said.append)
    after = project(out)
    new = gem.calls[n:]
    drawn = [c for c in new if words in json.dumps(c[2])]
    assert len(clip_calls(new)) == 1 and len([c for c in drawn if not c[1].endswith("/interactions")]) == 1
    assert any("new picture for beat 3" in x for x in said)
    for a, b in zip(before["scenes"], after["scenes"]):
        assert (a.get("videoInteractionId") == b.get("videoInteractionId")) == (a["index"] != 3)
    assert next(s for s in after["scenes"] if s["index"] == 3)["visualPrompt"] == words
    n = len(gem.calls)
    M.run(mf, out, log=quiet)  # the picture is the film's now
    assert len(gem.calls) == n
    with pytest.raises(M.ManifestError, match="goes with"):
        M.load(manifest(tmp_path, "bad", pilot="pilot-kuafu", visual={"3": words}))


def test_a_retake_is_refused_where_it_cannot_mean_what_it_says(tmp_path, gem, monkeypatch):
    mf = manifest(tmp_path, pilot="pilot-kuafu")
    out = str(tmp_path / "out")
    with pytest.raises(M.ManifestError, match="no film yet"):
        M.run(mf, out, retake=(1,), log=quiet)
    with pytest.raises(M.ManifestError, match="fresh rebuild"):  # it makes every clip again anyway
        M.retake_scenes(M.new_project(M.load(mf)), (1,), "fresh-rebuild")
    M.run(mf, out, log=quiet)
    n = len(gem.calls)
    with pytest.raises(M.ManifestError, match="no beat 99"):
        M.run(mf, out, retake=(2, 99), log=quiet)
    monkeypatch.setenv("PAPERWING_STAGES", "voices music")
    with pytest.raises(M.ManifestError, match="videos stage"):
        M.run(mf, out, retake=(2,), log=quiet)
    monkeypatch.delenv("PAPERWING_STAGES")
    for bad in ("x", "0", "2.5"):
        monkeypatch.setenv("PAPERWING_RETAKE", bad)
        with pytest.raises(M.ManifestError, match="not a beat number"):
            M.run(mf, out, log=quiet)
    assert len(gem.calls) == n and all(s.get("videoClipUrl") for s in project(out)["scenes"])
    assert M.retake_from_env({"PAPERWING_RETAKE": "8, 3 8"}) == (3, 8) and M.retake_from_env({}) is None


def clip_parts(body):
    """An Omni clip request -> (how many images it sends, its text)."""
    images = [i for i in body["input"] if i["type"] == "image"]
    return len(images), next(i["text"] for i in body["input"] if i["type"] == "text")


def test_clip_options_change_only_the_clips_they_are_asked_for(tmp_path, gem, monkeypatch):
    """The manifest's "clips" / PAPERWING_CLIPS (the workflow's `clips`): "heroic" adds HEROIC_RULE to Paperwing's clip
    text and changes nothing else in the request (the same keyframe and sheets); unset, every clip is Paperwing's."""
    from paperwing import pipeline as P
    monkeypatch.delenv("PAPERWING_CLIPS", raising=False)
    mf = manifest(tmp_path, pilot="pilot-kuafu")
    out = str(tmp_path / "out")
    M.run(mf, out, log=quiet)
    first = [c[2] for c in clip_calls(gem.calls)]
    assert any(clip_parts(b)[0] > 1 for b in first)  # beats whose tagged characters have sheets
    assert all("DYNAMIC ARTICULATION REQUIREMENT" in clip_parts(b)[1] for b in first)
    assert all(P.HEROIC_RULE not in clip_parts(b)[1] for b in first)
    beat = next(s["index"] for s, b in zip(sorted(project(out)["scenes"], key=lambda s: s["index"]), first)
                if clip_parts(b)[0] > 1)
    old = first[beat - 1]
    n = len(gem.calls)
    monkeypatch.setenv("PAPERWING_CLIPS", "heroic")
    M.run(mf, out, retake=(beat,), log=quiet)
    new = [c[2] for c in gem.calls[n:]]
    assert len(new) == 1 and clip_calls(gem.calls[n:])
    assert new[0]["input"][:-1] == old["input"][:-1]  # the same keyframe and sheets
    assert clip_parts(new[0])[1].replace("\n" + P.HEROIC_RULE, "") == clip_parts(old)[1]
    assert {k: v for k, v in new[0].items() if k != "input"} == {k: v for k, v in old.items() if k != "input"}
    # --clips "" (the command line) is Paperwing's request whatever the environment says
    n = len(gem.calls)
    M.run(mf, out, retake=(beat,), clips="", log=quiet)
    assert gem.calls[n][2] == old


def test_clip_options_are_checked_before_any_call(tmp_path, gem, monkeypatch):
    monkeypatch.delenv("PAPERWING_CLIPS", raising=False)
    out = str(tmp_path / "out")
    for bad in ("no-sheets", "settle", ["heroic", 3], "native"):  # no-sheets and settle were removed in Dec 2026
        with pytest.raises(M.ManifestError, match="clip option"):
            M.run(manifest(tmp_path, pilot="pilot-kuafu", clips=bad), out, log=quiet)
    monkeypatch.setenv("PAPERWING_CLIPS", "faster")
    with pytest.raises(M.ManifestError, match="PAPERWING_CLIPS: not a clip option: faster"):
        M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert not gem.calls
    m = {"clips": ["heroic"]}
    assert M.clips_from(m, env={}) == {"heroic": True, "native": False}
    assert M.clips_from(m, env={"PAPERWING_CLIPS": "native"}) == {"heroic": False, "native": True}
    assert M.clips_from(m, env={"PAPERWING_CLIPS": "native"}, given="") == {"heroic": False, "native": False}
    assert M.clips_from({}, env={}) == {"heroic": False, "native": False}  # Paperwing's request
    assert M.clips_from({"clips": "native heroic"}, env={}) == {"heroic": True, "native": True}
    assert M.clips_text({"heroic": True, "native": True}) == "heroic native"
    assert M.clips_text({"heroic": False, "native": False}) == ""


def test_a_nov30_run_sends_the_requests_ai_studios_kuafu_was_made_with(tmp_path, gem):
    """The manifest's "paperwing": "b6556b2": the Director's Nov 30 instructions and schema, the Nov 30 narration
    style, "facial structure" in the keyframe's identity lock and clips of the voiceover plus 1.0 s; absent, 32bc637's
    requests (the parity check compares both with Paperwing's own code)."""
    import math
    runs = {}
    for version in (None, "b6556b2"):
        n = len(gem.calls)
        out = str(tmp_path / f"out-{version}")
        M.run(manifest(tmp_path, f"pw_{version}", custom=True, mode="fresh-rebuild", paperwing=version), out, log=quiet)
        runs[version] = (gem.calls[n:], project(out))
    for version, (calls, p) in runs.items():
        nov30 = version == "b6556b2"
        director = json.dumps(director_calls(calls)[0][2], ensure_ascii=False)
        assert ("as many poetic, visually distinct beats as needed" in director) == nov30
        assert ("5 to 8 cohesive visual beats" in director) == (not nov30)
        assert ("Concise display name for this character or form." in director) == nov30  # b6556b2's schema notes
        styles = [c[2]["contents"][0]["parts"][0]["speechMetadata"]["style"] for c in calls if "tts" in c[0]]
        assert styles and all(("natural unhurried pacing" in s) == nov30 for s in styles)
        locks = [t for t in (json.dumps(c[2]) for c in calls if "banana" in c[0])
                 if "dedicated reference sheet exactly" in t]
        assert locks and all(("apparent age, facial structure, surface" in t) == nov30 for t in locks)
        voiced = [s for s in p["scenes"] if s.get("narrationDurationSec")]
        pad = 1.0 if nov30 else 0.9
        assert voiced and all(s["durationSec"] == max(3, min(15, math.ceil(s["narrationDurationSec"] + pad)))
                              for s in voiced)
        asked = sorted(int(c[2]["response_format"]["duration"].rstrip("s")) for c in clip_calls(calls))
        assert asked == sorted(compute_target_video_duration_sec(s, "auto", "en", version or "32bc637")
                               for s in p["scenes"])
    with pytest.raises(M.ManifestError, match='"paperwing" must be one of'):
        M.run(manifest(tmp_path, "pw_bad", custom=True, paperwing="nov30"), str(tmp_path / "bad"), log=quiet)
    assert compute_target_video_duration_sec({"narrationDurationSec": 9.05}, "auto", "en", "b6556b2") == 11
    assert compute_target_video_duration_sec({"narrationDurationSec": 9.05}, "auto", "en") == 10


# --------------------------------------------------------------------------- the film is rendered, failures are seen

def test_a_run_that_stops_after_every_clip_still_renders_the_film(tmp_path, gem, monkeypatch):
    out = str(tmp_path / "out")
    monkeypatch.setenv("PAPERWING_STAGES", "voices sheets keyframes videos")
    r = M.run(manifest(tmp_path, "pw_a", pilot="pilot-kuafu", export=False), out, log=quiet)
    assert not r["stopped"] and gem.exported == [] and all(s.get("videoClipUrl") for s in project(out)["scenes"])
    monkeypatch.delenv("PAPERWING_STAGES")
    # the budget runs out at the mood cues, after every beat has its clip: the film (free) is still rendered
    mf = manifest(tmp_path, "pw_b", pilot="pilot-kuafu", budget_usd=round(r["spent_usd"] + 0.01, 4))
    r = M.run(mf, out, log=quiet)
    assert r["stopped"] and "budget" in r["stopped"]
    assert gem.exported == ["kuafu-chases-the-sun.webm"]


def test_a_failed_export_fails_the_make_command_after_saving(tmp_path, gem, monkeypatch, capsys):
    from paperwing import __main__ as cli

    def boom(*a, **k):
        raise RuntimeError("no fonts here")
    monkeypatch.setattr(cinema, "export_story_film", boom)
    out = str(tmp_path / "out")
    assert cli.main(["make", manifest(tmp_path, pilot="pilot-kuafu"), "--out", out]) == 1
    err = capsys.readouterr().err
    assert "the film was not rendered" in err and "no fonts here" in err
    p = project(out)  # the paid work is saved before the command fails
    assert all(s.get("videoClipUrl") and os.path.isfile(os.path.join(out, s["videoClipUrl"])) for s in p["scenes"])
    assert json.load(open(os.path.join(out, "spend.json")))["total_usd"] > 0


def test_a_manifest_can_limit_the_soundtracks_peaks(tmp_path, gem, monkeypatch):
    asked = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log, **kw: asked.append(kw))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert asked == [{}]  # absent: Paperwing's mix, no limiter
    M.run(manifest(tmp_path, "pw_b", pilot="pilot-kuafu", peak_limit=-2), out, log=quiet)
    assert asked[-1] == {"peak_limit": -2.0}
    for bad in ("-2", 0, -10, True):
        with pytest.raises(M.ManifestError, match="peak_limit"):
            M.load(manifest(tmp_path, "pw_bad", pilot="pilot-kuafu", peak_limit=bad))


def test_a_manifest_can_set_the_films_seam_pause(tmp_path, gem, monkeypatch):
    """"seam_pause" is saved with the film ("seamPause"), so every later render (the site's too) keeps it; the export
    reads it from the project. Absent, the film keeps what it has; false takes it off."""
    asked = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log, **kw: asked.append(kw))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert "seamPause" not in project(out) and asked == [{}]  # absent: Paperwing's timing
    M.run(manifest(tmp_path, "on", film=True, seam_pause=True), out, log=quiet)
    assert project(out)["seamPause"] is True and asked[-1] == {}  # not an export argument: the film carries it
    M.run(manifest(tmp_path, "kept", film=True), out, log=quiet)
    assert project(out)["seamPause"] is True
    M.run(manifest(tmp_path, "render", film=True, export_only=True, seam_pause=1.2), out, log=quiet)
    assert project(out)["seamPause"] == 1.2
    M.run(manifest(tmp_path, "off", film=True, seam_pause=False), out, log=quiet)
    assert "seamPause" not in project(out)
    for bad in ("long", 0, 5, -1, [1]):
        with pytest.raises(M.ManifestError, match="seam_pause"):
            M.load(manifest(tmp_path, "pw_bad", pilot="pilot-kuafu", seam_pause=bad))
    assert M.seam_pause_from({"seam_pause": "natural"}) is True


def test_a_manifest_can_set_the_films_music_loop(tmp_path, gem, monkeypatch):
    """"music_loop": "seamless" is saved with the film ("musicLoop") as "seam_pause" is, so every later render keeps
    it; absent, the film keeps what it has; false takes it off. `export --music-loop` overrides it for one render."""
    from paperwing import __main__ as cli
    asked = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log, **kw: asked.append(kw))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert "musicLoop" not in project(out) and asked == [{}]  # absent: Paperwing's loop
    M.run(manifest(tmp_path, "on", film=True, music_loop="seamless"), out, log=quiet)
    assert project(out)["musicLoop"] == "seamless" and asked[-1] == {}  # the film carries it, not the export call
    M.run(manifest(tmp_path, "kept", film=True, seam_pause=True), out, log=quiet)
    assert project(out)["musicLoop"] == "seamless" and project(out)["seamPause"] is True
    M.run(manifest(tmp_path, "off", film=True, music_loop=False), out, log=quiet)
    assert "musicLoop" not in project(out) and project(out)["seamPause"] is True
    M.run(manifest(tmp_path, "render", film=True, export_only=True, music_loop="seamless"), out, log=quiet)
    assert project(out)["musicLoop"] == "seamless"
    for bad in (True, "on", 1, "Seamless", ["seamless"]):
        with pytest.raises(M.ManifestError, match="music_loop"):
            M.load(manifest(tmp_path, "pw_bad", pilot="pilot-kuafu", music_loop=bad))
    assert M.music_loop_from({"music_loop": False}) is None
    del asked[:]
    cli.main(["export", out])
    cli.main(["export", out, "--music-loop", "off"])
    cli.main(["export", out, "--music-loop", "seamless"])
    assert asked == [{}, {"music_loop": "off"}, {"music_loop": "seamless"}]


def test_a_manifest_can_set_a_beats_music_mood(tmp_path, gem):
    """"mood": {"2": "somber-tense"} sets the beat's music mood as Paperwing's storyboard stage does; free: no
    paid call; a bad mood or a beat the film does not have is refused."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    calls = len(gem.calls)
    before = {s["index"]: s.get("musicMood") for s in project(out)["scenes"]}
    want = "somber-tense" if before[2] != "somber-tense" else "joyful-finale"
    M.run(manifest(tmp_path, "mood", film=True, mood={"2": want}), out, log=quiet)
    after = {s["index"]: s.get("musicMood") for s in project(out)["scenes"]}
    assert after[2] == want and {k: v for k, v in after.items() if k != 2} == {k: v for k, v in before.items() if k != 2}
    assert len(gem.calls) == calls  # nothing made again
    for bad in ({"2": "happy"}, {"x": "heroic-warm"}, {}, ["heroic-warm"]):
        with pytest.raises(M.ManifestError, match="mood"):
            M.load(manifest(tmp_path, "pw_bad", film=True, mood=bad))
    with pytest.raises(M.ManifestError, match="mood"):
        M.load(manifest(tmp_path, "pw_bad2", pilot="pilot-kuafu", mood={"2": "heroic-warm"}))
    with pytest.raises(M.ManifestError, match="99"):
        M.run(manifest(tmp_path, "mood99", film=True, mood={"99": "heroic-warm"}), out, log=quiet)


def test_a_manifest_can_set_the_films_loudness(tmp_path, gem, monkeypatch):
    """"loudness": -14 is saved with the film ("loudnessTarget") as "music_loop" is; absent, the film keeps what it
    has; false takes it off. `export --loudness` overrides it for one render."""
    from paperwing import __main__ as cli
    asked = []
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log, **kw: asked.append(kw))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert "loudnessTarget" not in project(out) and asked == [{}]  # absent: the mix as it comes
    M.run(manifest(tmp_path, "on", film=True, loudness=-14), out, log=quiet)
    assert project(out)["loudnessTarget"] == -14 and asked[-1] == {}  # the film carries it, not the export call
    M.run(manifest(tmp_path, "kept", film=True, music_loop="seamless"), out, log=quiet)
    assert project(out)["loudnessTarget"] == -14 and project(out)["musicLoop"] == "seamless"
    M.run(manifest(tmp_path, "off", film=True, loudness=False), out, log=quiet)
    assert "loudnessTarget" not in project(out)
    M.run(manifest(tmp_path, "render", film=True, export_only=True, loudness=-16), out, log=quiet)
    assert project(out)["loudnessTarget"] == -16
    for bad in (True, "-14", -30, -5, [-14]):
        with pytest.raises(M.ManifestError, match="loudness"):
            M.load(manifest(tmp_path, "pw_bad", pilot="pilot-kuafu", loudness=bad))
    del asked[:]
    cli.main(["export", out])
    cli.main(["export", out, "--loudness", "off"])
    cli.main(["export", out, "--loudness", "-14"])
    assert asked == [{}, {"loudness": "off"}, {"loudness": -14.0}]


# --------------------------------------------------------------------------- caps

def test_a_paid_run_needs_a_budget_and_a_time_limit(tmp_path, gem):
    out = str(tmp_path / "out")
    for kw, field in (({"budget_usd": None}, "budget_usd"), ({"minutes": None}, "minutes"),
                      ({"budget_usd": 0}, "budget_usd"), ({"minutes": -5}, "minutes"),
                      ({"budget_usd": "12"}, "budget_usd"), ({"budget_usd": True}, "budget_usd")):
        mf = manifest(tmp_path, pilot="pilot-kuafu", **kw)
        with pytest.raises(M.ManifestError, match=field):
            M.run(mf, out, log=quiet)
        assert M.run(mf, out, dry_run=True, log=quiet)["spent_usd"] == 0  # a dry run says what it would cost
    assert gem.calls == []
    assert M.caps({"budget_usd": 9, "minutes": 150}, {"PAPERWING_MINUTES": "30"}) == (9.0, 30.0)
    with pytest.raises(M.ManifestError, match="PAPERWING_MINUTES"):
        M.caps({"budget_usd": 9, "minutes": 150}, {"PAPERWING_MINUTES": "0"})
    for name in sorted(os.listdir(RUNS)):
        if name.endswith(".json"):
            m = M.load(os.path.join(RUNS, name))
            budget, minutes = M.caps(m)
            assert budget > 0 and minutes > 0, name


# --------------------------------------------------------------------------- the dry-run estimate

def test_the_estimate_prices_only_what_is_missing(tmp_path, gem, monkeypatch):
    mf = manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild")
    out = str(tmp_path / "out")
    est = M.estimate(M.new_project(M.load(mf)), "fresh-rebuild")
    assert est["beats"] >= 7 and est["video_seconds"] >= 11 * est["beats"]  # Omni's clips run 10-14 s
    assert M.run(mf, out, dry_run=True, log=quiet)["estimated_usd"] == est["usd"]
    monkeypatch.setenv("PAPERWING_STAGES", "storyboard voices sheets keyframes music")
    M.run(mf, out, log=quiet)
    p = project(out)
    # what is left is the clips, priced at each beat's own length
    monkeypatch.setenv("PAPERWING_STAGES", "videos")
    left = M.estimate(p, M.run_mode(M.load(mf), p), stages=M.stages_from_env())
    targets = sum(compute_target_video_duration_sec(s, "auto", p["language"]) for s in p["scenes"])
    assert left["video_seconds"] == targets and left["images"] == 0
    assert M.run(mf, out, dry_run=True, log=quiet)["estimated_usd"] == left["usd"] > 0
    M.run(mf, out, log=quiet)
    monkeypatch.delenv("PAPERWING_STAGES")
    assert M.run(mf, out, dry_run=True, log=quiet)["estimated_usd"] == 0  # a finished film costs nothing more


# --------------------------------------------------------------------------- the spend ledger

OMNI_BODY = {"model": "gemini-omni-1.2-flash", "input": [{"type": "text", "text": "Animate"}], "background": False,
             "store": False, "stream": False,
             "response_format": {"type": "video", "aspect_ratio": "16:9", "duration": "10s", "resolution": "720p"}}


class Session:
    """Answers every POST with `post` and every GET with `get` (callables)."""

    def __init__(self, post, get=None):
        self._post, self._get, self.posts = post, get, []

    def post(self, url, headers=None, json=None, timeout=None, stream=False):
        self.posts.append((url, json))
        return self._post()

    def get(self, url, headers=None, timeout=None):
        return self._get()


class Unreadable(Resp):
    def json(self):
        raise ValueError("Expecting value: line 1 column 1 (char 0)")


def test_an_accepted_paid_call_is_recorded_even_when_reading_it_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(genai.time, "sleep", lambda s: None)
    path = str(tmp_path / "spend.json")

    def reset():
        raise ConnectionError("connection reset by peer")

    def broken_stream():
        yield "data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": "x"}]}}]})
        raise ConnectionError("stream cut")

    ledger = Ledger(path, budget_usd=5)
    cases = [  # Omni accepted the clip and is making it, then the poll fails
        (lambda: Resp({"id": "int-7", "status": "in_progress"}), reset,
         lambda ai: ai.interactions_create(dict(OMNI_BODY), purpose="video (10s)")),
        # the image came back but its body cannot be read
        (lambda: Unreadable({}), None,
         lambda ai: ai.generate_content("gemini-nano-banana-2.1", "a hare", {}, purpose="keyframe")),
        # Lyria's stream breaks part-way
        (lambda: Resp(lines=broken_stream()), None,
         lambda ai: ai.generate_content_stream("lyria-3-clip-preview", "a tune", {}, purpose="cue")),
    ]
    for post, get, call in cases:
        ai = Client(api_key="test", ledger=ledger, session=Session(post, get), log=quiet)
        with pytest.raises(Exception):
            call(ai)
    calls = json.load(open(path))["calls"]
    assert [c["model"] for c in calls] == ["gemini-omni-1.2-flash", "gemini-nano-banana-2.1", "lyria-3-clip-preview"]
    assert all(c["unconfirmed"] and c["usd"] > 0 for c in calls)
    assert calls[0]["interaction"] == "int-7" and calls[0]["usd"] >= 10 * 5792 * 12.0 / 1e6
    # the next budget check counts them
    assert Ledger(path, budget_usd=5).total == ledger.total >= 0.7
    # an HTTP error is not a paid call, and is not recorded
    err = Resp({"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "Interpolation duration"}}, status=400)
    ai = Client(api_key="test", ledger=ledger, session=Session(lambda: err), log=quiet)
    with pytest.raises(GeminiError):
        ai.interactions_create(dict(OMNI_BODY), purpose="video (10s)")
    assert len(json.load(open(path))["calls"]) == 3


def test_a_completed_call_is_confirmed_at_its_real_price(tmp_path):
    fake = FakeGemini()
    ledger = Ledger(str(tmp_path / "spend.json"))
    ai = Client(api_key="test", ledger=ledger, session=fake, log=quiet)
    body = dict(OMNI_BODY, input=[{"type": "text", "text": "Animate"}], response_format=dict(
        OMNI_BODY["response_format"], duration="4s"))
    sent = json.dumps(body, sort_keys=True)
    ai.interactions_create(body, purpose="video (4s)")
    assert json.dumps(fake.calls[-1][2], sort_keys=True) == sent  # the request body is untouched
    ai.generate_content("gemini-nano-banana-2.1", "a hare", {"responseModalities": ["IMAGE"]}, purpose="keyframe")
    rec = json.load(open(tmp_path / "spend.json"))["calls"]
    assert not any("unconfirmed" in r for r in rec)
    assert rec[0]["interaction"].startswith("int-") and rec[0]["tokens"]["video_out"] == 4 * 5792
    assert rec[1]["usd"] == round((2000 * 1.5 + 1290 * 30.0) / 1e6, 5)


def test_spend_json_is_replaced_whole(tmp_path):
    path = tmp_path / "spend.json"
    ledger = Ledger(str(path))
    ledger.add("lyria-3-clip-preview", "cue heroic-warm")
    ledger.records.append({"model": "x", "usd": 0.0, "bad": object()})  # cannot be written: fails part-way through
    with pytest.raises(TypeError):
        ledger.save()
    assert [c["purpose"] for c in json.load(open(path))["calls"]] == ["cue heroic-warm"]
    assert sorted(os.listdir(tmp_path)) == ["spend.json"]


def test_omni_records_say_their_price_is_an_estimate():
    rec = Ledger().add("gemini-omni-1.2-flash", "video (10s)",
                       {"total_input_tokens": 3000, "total_output_tokens": 57920,
                        "output_tokens_by_modality": [{"modality": "video", "tokens": 57920}]})
    assert rec["price_is_estimate"] is True
    assert genai.PRICES["gemini-omni-1.2-flash"]["estimate"] is True


def test_beats_ask_the_director_for_as_many_beats_as_the_story_text_needs(tmp_path, gem, monkeypatch):
    """The manifest's "beats" / PAPERWING_BEATS (the studio's Film length, the workflow's `beats`): "story" asks the
    Director for a beat per ~8 s of the manuscript read aloud (pipeline.story_beats) and to tell all of it, in place of
    Paperwing's "5 to 8" sentence, a number for that many; nothing else in the request changes. Unset, Paperwing's."""
    from paperwing import pipeline as P
    runs = {}
    for beats in (None, "story", 12):
        n = len(gem.calls)
        out = str(tmp_path / f"out-{beats}")
        M.run(manifest(tmp_path, f"pw_{beats}", custom=True, mode="fresh-rebuild", beats=beats), out, log=quiet)
        runs[beats] = (director_calls(gem.calls[n:]), project(out))
    text = lambda body: body["systemInstruction"]["parts"][0]["text"]  # noqa: E731
    (plain,), p = runs[None]
    assert "5 to 8 cohesive visual beats" in text(plain[2]) and "beats" not in p["autoProduce"]
    lines = text(plain[2]).split("\n")
    for beats, n in (("story", P.story_beats(STORY, "en")), (12, 12)):
        (asked,), p = runs[beats]
        got = text(asked[2]).split("\n")
        assert got[1] == P.beats_rule(n) and f"about {n} cohesive visual beats" in got[1]
        assert got[:1] + got[2:] == lines[:1] + lines[2:]  # every other instruction is Paperwing's
        assert {k: v for k, v in asked[2].items() if k != "systemInstruction"} == \
            {k: v for k, v in plain[2].items() if k != "systemInstruction"}
        assert p["autoProduce"]["beats"] == beats
    # a longer story text, more beats; within 5 to 60
    assert P.story_beats("word " * 100, "en") < P.story_beats("word " * 400, "en") <= P.BEATS_RANGE[1]
    assert P.story_beats("短。", "zh") == P.BEATS_RANGE[0]
    zh = "夸父追赶太阳，一直追到禺谷。" * 40  # 560 characters: about 3 min read aloud
    assert P.story_beats(zh, "zh") == round(P.estimate_speech_seconds_server(zh, "zh") / P.STORY_BEAT_SEC)


def test_beats_are_checked_and_priced_and_only_change_a_new_storyboard(tmp_path, gem, monkeypatch):
    from paperwing import pipeline as P
    out = str(tmp_path / "out")
    for bad in (4, 61, "lots", True, 12.5):
        with pytest.raises(M.ManifestError, match="whole number of beats"):
            M.run(manifest(tmp_path, pilot="pilot-kuafu", beats=bad), out, log=quiet)
    monkeypatch.setenv("PAPERWING_BEATS", "9000")
    with pytest.raises(M.ManifestError, match="PAPERWING_BEATS must be"):
        M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    assert not gem.calls
    m = {"beats": 12}
    assert M.beats_from(m, env={}) == 12 and M.beats_from({}, env={}) is None
    assert M.beats_from(m, env={"PAPERWING_BEATS": "story"}) == "story"
    assert M.beats_from(m, env={"PAPERWING_BEATS": "story"}, given="") is None  # --beats "": Paperwing's
    assert M.beats_from({}, env={}, given="20") == 20
    # the estimate prices the beats asked for, when the run makes a storyboard
    from paperwing.estimate import estimate
    from paperwing.studio import pilot_project
    pr = pilot_project("pilot-kuafu")
    pr["sourceText"] = "夸父追赶太阳，一直追到禺谷。" * 40
    want = P.story_beats(pr["sourceText"], "zh")
    rebuild = estimate(pr, "fresh-rebuild", beats="story")
    assert rebuild["storyboard"] and rebuild["beats"] == want > estimate(pr, "fresh-rebuild")["beats"]
    assert rebuild["usd"] > estimate(pr, "fresh-rebuild")["usd"]
    assert estimate(pr, "smart-complete", beats="story") == estimate(pr, "smart-complete")  # keeps its storyboard
    # a run that keeps its storyboard sends no Director call and says the beats are not used
    monkeypatch.delenv("PAPERWING_BEATS")
    lines = []
    M.run(manifest(tmp_path, pilot="pilot-kuafu", beats="story"), out, log=lines.append)
    assert not director_calls(gem.calls)
    assert any("is for a new storyboard, and this run keeps the film's" in x for x in lines)


# --------------------------------------------------------------------------- voice takes (voicetakes.py)

def _tts_calls(gem):
    return [c for c in gem.calls if "tts" in c[0]]


def test_a_new_caption_goes_with_a_chosen_voice_take_but_a_new_line_does_not(tmp_path, gem):
    """A beat whose voice take was chosen can get a new caption (the narration as it was) in the same run, free;
    a new narration with a take is refused (the line first, then its takes)."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    sc = project(out)["scenes"]
    k = next(i for i in range(1, len(sc) - 1) if sc[i].get("oneTakeTrackId")
             and sc[i + 1].get("oneTakeTrackId") == sc[i]["oneTakeTrackId"]) + 1
    M.run(manifest(tmp_path, "pw_takes", film=True, voice_takes={str(k): 2}), out, log=quiet)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 2}), out, log=quiet)
    before = project(out)
    calls = len(gem.calls)
    line = [sc[k - 1]["narrationText"], "A better caption."]
    M.run(manifest(tmp_path, "pw_cap", film=True, use_voice_take={str(k): 2}, lines={str(k): line}), out, log=quiet)
    after = project(out)
    assert len(gem.calls) == calls and after["scenes"][k - 1]["translationText"] == "A better caption."
    assert after["masterNarrationTracks"] == before["masterNarrationTracks"]
    with pytest.raises(M.ManifestError, match="cannot go with"):
        M.run(manifest(tmp_path, "pw_cap", film=True, use_voice_take={str(k): 2},
                       lines={str(k): ["A new line.", "A new line."]}), out, dry_run=True, log=quiet)


def test_a_new_line_with_voice_takes_is_recorded_alone_into_its_chapter(tmp_path, gem):
    """A new narration ("lines") with "voice_takes" for the same beat: the run sets the line first, records takes of
    it (Paperwing's Generate Voice request, the new text), puts the first that fits into the beat's place in its
    One-Take chapter, and makes only that beat's clip again; the other beats' lines are not recorded again. A take of
    the earlier line cannot be chosen afterwards."""
    from paperwing.studio import is_scene_voice_fresh
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    p0 = project(out)
    sc = p0["scenes"]
    k = next(i for i in range(1, len(sc) - 1) if sc[i].get("oneTakeTrackId")
             and sc[i + 1].get("oneTakeTrackId") == sc[i]["oneTakeTrackId"]) + 1  # a beat inside a chapter
    tid = sc[k - 1]["oneTakeTrackId"]
    M.run(manifest(tmp_path, "pw_old", film=True, voice_takes={str(k): 1}), out, log=quiet)  # a take of the old line
    new = ["The wind blew, and out came a little golden monkey.", "A little golden monkey."]
    m = manifest(tmp_path, "pw_new", film=True, lines={str(k): new}, voice_takes={str(k): 2})
    est = M.run(m, out, dry_run=True, log=quiet)
    assert est["estimated_usd"] > round(2 * M.VOICE_TAKE_USD, 2)  # the takes and the beat's clip
    n = len(_tts_calls(gem))
    M.run(m, out, log=quiet)
    tts = _tts_calls(gem)[n:]
    assert len(tts) == 2 and all(new[0] in c[2]["contents"][0]["parts"][0]["text"] for c in tts)
    p1 = project(out)
    s1 = p1["scenes"][k - 1]
    assert s1["narrationText"] == new[0] and s1["voiceTake"] == 2
    assert [t.get("text") for t in s1["voiceTakes"]] == [sc[k - 1]["narrationText"], new[0], new[0]]
    assert p1["masterNarrationTracks"][tid] != p0["masterNarrationTracks"][tid]
    assert all(is_scene_voice_fresh(p1, s) for s in p1["scenes"] if s["narrationText"].strip())
    assert all(a.get("oneTakeTrackId") == b.get("oneTakeTrackId") for a, b in zip(p1["scenes"], sc))
    remade = [i + 1 for i, (a, b) in enumerate(zip(p1["scenes"], sc))
              if a.get("videoRenderedNarrationText") != b.get("videoRenderedNarrationText")]
    assert remade == [k] and s1["videoRenderedNarrationText"] == new[0]
    with pytest.raises(M.ManifestError, match="earlier line"):
        M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 1}), out, log=quiet)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 3}), out, log=quiet)
    assert project(out)["scenes"][k - 1]["voiceTake"] == 3


def test_voice_takes_record_one_line_again_and_put_the_chosen_take_into_its_chapter(tmp_path, gem):
    """"voice_takes" records a beat's line alone (Paperwing's Generate Voice request) and keeps every take; the film
    keeps its line until "use_voice_take" puts one in (free), into the beat's place in its One-Take chapter: the
    beats after it in the chapter move by the difference, the other chapters and every clip stay as they were."""
    import wave
    from paperwing.studio import is_scene_voice_fresh
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    p0 = project(out)
    sc = p0["scenes"]
    k = next(i for i in range(1, len(sc) - 1) if sc[i].get("oneTakeTrackId")
             and sc[i + 1].get("oneTakeTrackId") == sc[i]["oneTakeTrackId"]) + 1  # a beat inside a chapter
    tid = sc[k - 1]["oneTakeTrackId"]
    n = len(_tts_calls(gem))
    est = M.run(manifest(tmp_path, "pw_takes", film=True, voice_takes={str(k): 3}), out, dry_run=True, log=quiet)
    assert est["estimated_usd"] == round(3 * M.VOICE_TAKE_USD, 2)  # nothing else is missing
    M.run(manifest(tmp_path, "pw_takes", film=True, voice_takes={str(k): 3}), out, log=quiet)
    tts = _tts_calls(gem)[n:]
    assert len(tts) == 3 and all(c[2]["contents"][0]["parts"][0]["text"].strip() for c in tts)
    p1 = project(out)
    s1 = p1["scenes"][k - 1]
    assert [t["take"] for t in s1["voiceTakes"]] == [1, 2, 3]
    assert all(os.path.isfile(os.path.join(out, t["audio"])) for t in s1["voiceTakes"])
    # the line was up to date, so the film keeps it until a take is chosen
    assert {x: s1[x] for x in ("narrationAudio", "oneTakeEndSec")} == {x: sc[k - 1][x] for x in ("narrationAudio",
                                                                                                 "oneTakeEndSec")}
    assert p1["masterNarrationTracks"] == p0["masterNarrationTracks"]
    calls = len(gem.calls)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 2}), out, log=quiet)
    assert len(gem.calls) == calls  # free
    p2 = project(out)
    s2 = p2["scenes"][k - 1]
    assert s2["voiceTake"] == 2 and p2["masterNarrationTracks"][tid] != p0["masterNarrationTracks"][tid]
    assert all(is_scene_voice_fresh(p2, s) for s in p2["scenes"] if s["narrationText"].strip())
    assert all(a.get("videoClipUrl") == b.get("videoClipUrl") for a, b in zip(p2["scenes"], sc))

    def frames(rel):
        with wave.open(os.path.join(out, rel)) as w:
            return w.getframerate(), w.getnframes()
    sr, before = frames(p0["masterNarrationTracks"][tid])
    _, after = frames(p2["masterNarrationTracks"][tid])
    delta = (after - before) / sr
    assert s2["oneTakeStartSec"] == sc[k - 1]["oneTakeStartSec"]
    assert abs(s2["oneTakeEndSec"] - (sc[k - 1]["oneTakeEndSec"] + delta)) < 0.002
    for a, b in zip(p2["scenes"][k:], sc[k:]):
        if b.get("oneTakeTrackId") == tid:
            assert abs(a["oneTakeStartSec"] - (b["oneTakeStartSec"] + delta)) < 0.002
        else:
            assert (a.get("oneTakeStartSec"), a.get("oneTakeEndSec")) == (b.get("oneTakeStartSec"),
                                                                          b.get("oneTakeEndSec"))
    for a, b in zip(p2["scenes"][:k - 1], sc[:k - 1]):
        assert (a.get("oneTakeStartSec"), a.get("oneTakeEndSec")) == (b.get("oneTakeStartSec"), b.get("oneTakeEndSec"))
    # take 2 again: the same film (the chapter is always made from its recording)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 2}), out, log=quiet)
    p3 = project(out)
    assert p3["masterNarrationTracks"] == p2["masterNarrationTracks"]
    assert p3["scenes"][k - 1]["oneTakeEndSec"] == s2["oneTakeEndSec"]
    assert p3["voiceTakeChapters"][tid]["master"] == p0["masterNarrationTracks"][tid]

    def samples(p):
        with wave.open(os.path.join(out, p["masterNarrationTracks"][tid])) as w:
            return w.readframes(w.getnframes())
    want = samples(p2)
    # take 3 (made slower here: every fourth sample twice), then take 2 again: the same master as take 2 alone,
    # sample for sample
    t3 = os.path.join(out, p3["scenes"][k - 1]["voiceTakes"][2]["audio"])
    with wave.open(t3) as w:
        params, pcm3 = w.getparams(), w.readframes(w.getnframes())

    def stretch(every):
        with wave.open(t3, "wb") as w:
            w.setparams(params)
            w.writeframes(b"".join(pcm3[i:i + 2] * (2 if i // 2 % every == 0 else 1)
                                     for i in range(0, len(pcm3), 2)))
    stretch(4)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 3}), out, log=quiet)
    s3 = project(out)["scenes"][k - 1]
    assert s3["oneTakeEndSec"] > s2["oneTakeEndSec"] + 0.3 and s3["voiceTake"] == 3
    assert samples(project(out)) != want
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 2}), out, log=quiet)
    assert samples(project(out)) == want
    # a chapter a take went into before its recording was kept (as commit 86f9f0b left Kuafu's chapter 8): found
    # again from Paperwing's own master and slices, with the same result
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        raw = json.load(f)
    raw.pop("voiceTakeChapters")
    with open(os.path.join(out, "project.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False)
    M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 2}), out, log=quiet)
    assert samples(project(out)) == want and project(out)["scenes"][k - 1]["oneTakeEndSec"] == s2["oneTakeEndSec"]
    # a take that would make the beat longer than Paperwing's one shot (13.8 s) is refused, and nothing changes
    stretch(1)  # twice as long
    with pytest.raises(M.ManifestError, match="over the 13.8s"):
        M.run(manifest(tmp_path, "pw_use", film=True, use_voice_take={str(k): 3}), out, log=quiet)
    assert samples(project(out)) == want and project(out)["scenes"][k - 1]["voiceTake"] == 2


def test_voice_take_bounds_leave_a_breath_before_the_line():
    """Speech is sustained loudness: a breath before a line (a few samples over the threshold, quiet on the whole)
    is not taken for its start, so the narrator's breath and pause before it stay in the chapter."""
    import numpy as np
    from paperwing import voicetakes as V
    sr = 24000
    rng = np.random.default_rng(1)
    x = np.zeros(sr * 2)
    x[int(0.10 * sr):int(0.35 * sr)] = rng.normal(0, 0.003, int(0.25 * sr))  # a breath
    x[int(0.15 * sr)] = 0.02  # one of its peaks over the threshold
    t = np.arange(int(1.0 * sr)) / sr
    x[int(0.5 * sr):int(1.5 * sr)] = 0.2 * np.sin(2 * np.pi * 150 * t)  # the line
    lo, hi = V._bounds(x, sr, 0.0097, 0, len(x))
    assert abs(lo / sr - (0.5 - V.LEAD)) < 0.011 and abs(hi / sr - (1.5 + V.TAIL)) < 0.011


def test_voice_takes_for_a_line_the_new_guide_changes(tmp_path, gem):
    """A guide entry that changes one beat's line makes that beat stale: with voice takes for it, its first new take
    goes in (Auto Produce then has nothing to record); without, the run refuses rather than let Auto Produce record
    the whole narration again."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    sc = project(out)["scenes"]
    others = "".join(s["narrationText"] for s in sc[1:])
    text = sc[0]["narrationText"]
    term = next(text[i:i + 2] for i in range(len(text) - 1)
                if all("一" <= c <= "鿿" for c in text[i:i + 2]) and text[i:i + 2] not in others)
    guide = ((project(out).get("pronunciationGuide") or "") + f"; {term} = {term[::-1]}").strip("; ")
    with pytest.raises(M.ManifestError, match="out of date"):
        M.run(manifest(tmp_path, "pw_g", film=True, pronunciation=guide, voice_takes={"2": 1}), out, log=quiet)
    n = len(_tts_calls(gem))
    M.run(manifest(tmp_path, "pw_g", film=True, pronunciation=guide, voice_takes={"1": 2}), out, log=quiet)
    tts = _tts_calls(gem)[n:]  # the two takes and no One-Take chapter
    assert len(tts) == 2 and all(term[::-1] in c[2]["contents"][0]["parts"][0]["text"] for c in tts)
    p = project(out)
    assert p["scenes"][0]["voiceTake"] == 1 and p["pronunciationGuide"] == guide


def test_a_chapter_found_from_its_slices_allows_paperwings_floor_cut(tmp_path):
    """Paperwing cuts each beat's slice at floor(start·sr); a start of 8.29 s is 198959.99… samples at 24 kHz, one
    sample before round(start·sr). The chapter is still found from its master and slices (牛郎织女's beat 45)."""
    import types
    import numpy as np
    from paperwing import pipeline as P, voicetakes as V
    sr = 24000
    rng = np.random.default_rng(7)
    x = (rng.standard_normal(int(16 * sr)) * 3000).astype(np.int16)
    media = tmp_path / "media"
    media.mkdir()
    master = {"samples": x, "sampleRate": sr, "numChannels": 1, "durationSec": len(x) / sr}
    (media / "master-ch.wav").write_bytes(P.encode_pcm16_to_wav(x, sr))
    spans = [(0.0, 8.29), (8.29, 15.5)]
    assert int(round(8.29 * sr)) == int(8.29 * sr) + 1  # the case: floor and round disagree
    scenes = []
    for n, (a, b) in enumerate(spans, 1):
        sl = P.slice_pcm_with_fade(master, a, b)
        (media / f"voice-s{n}.wav").write_bytes(P.encode_pcm16_to_wav(sl["samples"], sr))
        scenes.append({"id": f"s{n}", "index": n, "oneTakeTrackId": "ch", "oneTakeStartSec": a, "oneTakeEndSec": b})
    scenes[0]["voiceTake"] = 1  # a take is being put into the chapter for the first time
    scenes[0]["oneTakeEndSec"] = 8.29
    studio = types.SimpleNamespace(p={"masterNarrationTracks": {"ch": "media/master-ch.wav"}}, out=str(tmp_path),
                                   audio_name=lambda base: base)
    rec = V._recorded(studio, "ch", scenes)
    assert rec["master"] == "media/master-ch.wav" and rec["spans"]["s2"] == [8.29, 15.5]
    # a slice that is not the master's is still refused
    (media / "voice-s2.wav").write_bytes(P.encode_pcm16_to_wav(x[::-1][:int(7.21 * sr)].copy(), sr))
    with pytest.raises(V.VoiceTakeError, match="does not match its slice"):
        V._recorded(studio, "ch", scenes)


def test_voice_takes_are_checked(tmp_path, gem):
    out = str(tmp_path / "out")
    for bad in ({"32": 0}, {"x": 2}, {"3": 9}, [3], {"3": True}):
        with pytest.raises(M.ManifestError, match="voice_takes"):
            M.load(manifest(tmp_path, "pw_bad", film=True, voice_takes=bad))
    with pytest.raises(M.ManifestError, match="use_voice_take"):
        M.load(manifest(tmp_path, "pw_bad", film=True, use_voice_take={"3": -1}))
    with pytest.raises(M.ManifestError, match="film"):
        M.load(manifest(tmp_path, "pw_bad", pilot="pilot-kuafu", voice_takes={"3": 2}))
    with pytest.raises(M.ManifestError, match="there is none"):
        M.run(manifest(tmp_path, "pw_new", film=True, voice_takes={"1": 1}), out, log=quiet)
    M.run(manifest(tmp_path, pilot="pilot-kuafu"), out, log=quiet)
    n = len(project(out)["scenes"])
    with pytest.raises(M.ManifestError, match=f"beats 1 to {n}"):
        M.run(manifest(tmp_path, "pw_b", film=True, voice_takes={str(n + 1): 1}), out, log=quiet)
    with pytest.raises(M.ManifestError, match="no take 2"):
        M.run(manifest(tmp_path, "pw_b", film=True, use_voice_take={"1": 2}), out, log=quiet)
    line = project(out)["scenes"][0]["narrationText"] + "。"
    M.run(manifest(tmp_path, "pw_b", film=True, voice_takes={"1": 1}), out, log=quiet)
    with pytest.raises(M.ManifestError, match="cannot go with"):
        M.run(manifest(tmp_path, "pw_b", film=True, lines={"1": [line, "x"]}, use_voice_take={"1": 1}), out,
              log=quiet)
