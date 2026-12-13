"""A manifest's "recast" (paperwing/manifest.py: recast_from, check_recast, set_recast; archive.drop_sheet): a film
already made gives one character a new description, and only that character's sheet is drawn again, in the run that
then draws the keyframes and clips, offline against tests/paperwing_fake.py."""
import base64
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini  # noqa: E402
from paperwing import cinema, manifest as M  # noqa: E402
from paperwing.genai import Client, Ledger  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step. "
         "Halfway there the hare lay down in the shade. Soon he was fast asleep. "
         "The tortoise passed him without a sound. She kept going all afternoon. "
         "The hare woke as the sun went down. He ran as fast as he could. "
         "But the tortoise was already at the oak. Slow and steady wins the race.")
SHELL = "An old green tortoise with a domed shell painted in cinnabar spirals and a red scarf"


def quiet(*a, **k):
    pass


@pytest.fixture
def gem(monkeypatch):
    fake = FakeGemini(long_first_beat=False)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    monkeypatch.setattr(cinema, "export_story_film", lambda d, webm, mp4, log: None)
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_BEATS", "PAPERWING_REMAKE", "PAPERWING_RETAKE",
                "PAPERWING_LOCKED_SHEETS", "PAPERWING_REVIEW", "PAPERWING_PARALLEL", "PAPERWING_CLIPS"):
        monkeypatch.delenv(var, raising=False)
    return fake


def manifest(tmp_path, name="pw_test", **kw) -> str:
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    m = {"kind": "paperwing", "budget_usd": 80, "minutes": 60, **kw}
    if not any(m.get(k) for k in ("film", "archive", "pilot")):
        m["custom"] = {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑", "language": "en",
                       "source": "story.txt"}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return str(path)


def project(out) -> dict:
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def texts(x) -> str:
    """Every text in a request body, joined."""
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return "\n".join(texts(v) for v in x.values())
    if isinstance(x, list):
        return "\n".join(texts(v) for v in x)
    return ""


def sheet_calls(calls) -> list[tuple[str, str | None]]:
    """(character name, the anchor sheet's base64 or None) for every character sheet drawn, in order."""
    out = []
    for _, _, body in calls:
        parts = [p for c in body.get("contents") or [] for p in c.get("parts") or []]
        m = re.search(r'strictly for ONE character — "([^"]+)"', "".join(p.get("text", "") for p in parts))
        if m:
            out.append((m.group(1), next((p["inlineData"]["data"] for p in parts if "inlineData" in p), None)))
    return out


def keyframe_calls(calls) -> list[dict]:
    return [b for model, url, b in calls if ("image" in model or "banana" in model) and "ONE character" not in texts(b)]


def clip_calls(calls) -> list[dict]:
    return [b for _, url, b in calls if url.endswith("/interactions")]


def b64(out, rel) -> str:
    with open(os.path.join(out, rel), "rb") as f:
        return base64.b64encode(f.read()).decode()


@pytest.fixture
def film(tmp_path, gem) -> str:
    """A film made from the story: 8 beats, the hare and the tortoise in beats 1, 3, 5 and 7, every sheet drawn."""
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, "made"), out, log=quiet)
    p = project(out)
    assert [c["id"] for c in p["characters"]] == ["hare", "tortoise"]
    assert [s["index"] for s in p["scenes"] if "tortoise" in s.get("characterIds", [])] == [1, 3, 5, 7]
    assert all(c.get("referenceSheetImage") for c in p["characters"])
    assert all(s.get("videoClipUrl") for s in p["scenes"])
    return out


# --------------------------------------------------------------------------- the run

def test_only_that_sheet_is_drawn_again_from_the_new_description_then_the_visual_beats_with_it(tmp_path, gem, film):
    before = project(film)
    sheets = {c["id"]: c["referenceSheetImage"] for c in before["characters"]}
    hare_sheet, old_tortoise = b64(film, sheets["hare"]), b64(film, sheets["tortoise"])
    n = len(gem.calls)
    fix = manifest(tmp_path, "fix", film=True, budget_usd=200, recast={"tortoise": f"  {SHELL} "},
                   visual={"3": "The tortoise smiles under the old oak"})
    lines = []
    M.run(fix, film, log=lines.append)
    new = gem.calls[n:]
    # one sheet, the tortoise's, from the new description, anchored on the film's first sheet (the hare's)
    assert sheet_calls(new) == [("Tortoise", hare_sheet)]
    [sheet] = [b for _, _, b in new if 'ONE character — "Tortoise"' in texts(b)]
    assert SHELL in texts(sheet) and "Green tortoise" not in texts(sheet)
    p = project(film)
    t = next(c for c in p["characters"] if c["id"] == "tortoise")
    assert (t["description"], t["referenceSheetStatus"]) == (SHELL, "ready")
    new_tortoise = b64(film, t["referenceSheetImage"])
    assert new_tortoise != old_tortoise
    assert p["characters"][0] == before["characters"][0] and b64(film, sheets["hare"]) == hare_sheet
    # the same run draws and animates beat 3 again ("visual"), with the new sheet and description
    [key] = keyframe_calls(new)
    assert new_tortoise in json.dumps(key) and old_tortoise not in json.dumps(key) and SHELL in texts(key)
    assert len(clip_calls(new)) == 1
    # the other beats with the tortoise keep their keyframes and clips
    for b in (1, 5, 7):
        s, was = p["scenes"][b - 1], before["scenes"][b - 1]
        assert (s["keyframeImage"], s["videoClipUrl"]) == (was["keyframeImage"], was["videoClipUrl"])
    assert ("[paperwing] recast tortoise (Tortoise): a new description, so its sheet is drawn again; beat 3 gets a "
            "new keyframe with it; beats 1, 5, 7 keep their keyframes and clips, drawn with the old sheet "
            '(a "visual" draws a beat again)') in lines
    # the same manifest run again draws nothing
    n, lines = len(gem.calls), []
    assert M.run(fix, film, log=lines.append)["spent_usd"] == 0
    assert len(gem.calls) == n and project(film)["characters"] == p["characters"]
    assert "[paperwing] recast tortoise (Tortoise): the film already has this description, and its sheet" in lines


def test_a_dry_run_counts_the_sheet_and_changes_nothing(tmp_path, gem, film):
    with open(os.path.join(film, "project.json"), "rb") as f:
        was = f.read()
    n = len(gem.calls)
    plain = M.run(manifest(tmp_path, "plain", film=True, budget_usd=200), film, dry_run=True, log=quiet)
    lines = []
    est = M.run(manifest(tmp_path, "fix", film=True, budget_usd=200, recast={"tortoise": SHELL}), film, dry_run=True,
                log=lines.append)
    assert abs(est["estimated_usd"] - plain["estimated_usd"] - M.IMAGE_USD) < 0.011  # one sheet
    assert ", 1 images, " in lines[0] and "beats 1, 3, 5, 7 keep their keyframes and clips" in lines[1]
    with open(os.path.join(film, "project.json"), "rb") as f:
        assert f.read() == was
    assert len(gem.calls) == n


def test_a_stopped_run_leaves_the_sheet_missing_and_the_next_run_draws_it(tmp_path, gem, film, monkeypatch):
    spent = Ledger(os.path.join(film, "spend.json")).total
    monkeypatch.setenv("PAPERWING_STAGES", "sheets")  # the sheet alone, to look at before the keyframes
    n = len(gem.calls)
    # a budget already spent: the run stops at its first paid call, the sheet, after the description has changed
    stop = manifest(tmp_path, "stop", film=True, budget_usd=spent, recast={"hare": "A tall grey hare"})
    assert M.run(stop, film, log=quiet)["stopped"] and len(gem.calls) == n
    p = project(film)
    h = p["characters"][0]
    assert h["description"] == "A tall grey hare" and "referenceSheetImage" not in h
    assert p["referenceSheetImage"] == p["characters"][1]["referenceSheetImage"]  # the project's copy: the sheet left
    lines = []
    M.run(manifest(tmp_path, "fix", film=True, budget_usd=spent + 5, recast={"hare": "A tall grey hare"}), film,
          log=lines.append)
    assert [name for name, _ in sheet_calls(gem.calls[n:])] == ["Hare"]
    assert "[paperwing] recast hare (Hare): the film already has this description, and its sheet, missing, is drawn" \
        in lines
    p = project(film)
    assert p["referenceSheetImage"] == p["characters"][0]["referenceSheetImage"]  # mirrored as the sheet lands


def test_set_recast_drops_one_sheet_and_moves_the_projects_copy():
    p = {"referenceSheetImage": "media/a.png", "referenceSheetStatus": "ready",
         "characters": [{"id": "a", "description": "A", "referenceSheetImage": "media/a.png",
                         "referenceSheetStatus": "ready", "referenceSheetFrom": "films/pw_x@1"},
                        {"id": "b", "description": "B", "referenceSheetImage": "media/b.png",
                         "referenceSheetStatus": "ready"}]}
    assert M.set_recast(p, {"a": "A"}) == [] and p["characters"][0]["referenceSheetImage"] == "media/a.png"
    [a] = M.set_recast(p, {"a": "A2"})
    assert a == {"id": "a", "description": "A2", "referenceSheetStatus": "idle"}
    assert p["referenceSheetImage"] == "media/b.png" and p["characters"][1]["referenceSheetImage"] == "media/b.png"
    M.set_recast(p, {"b": "B2"})
    assert "referenceSheetImage" not in p and p["referenceSheetStatus"] == "idle"


# --------------------------------------------------------------------------- refusals

@pytest.mark.parametrize("bad, says", [
    ({"recast": {}}, '"recast" must map character ids to new descriptions'),
    ({"recast": ["tortoise"]}, '"recast" must map character ids to new descriptions'),
    ({"recast": {"tortoise": 3}}, "\"recast\": 'tortoise' needs a new description, a text"),
    ({"recast": {"tortoise": "  "}}, "\"recast\": 'tortoise' needs a new description, a text"),
    ({"recast": {"tortoise": SHELL}, "paperwing": "b6556b2"}, '"recast" needs Paperwing 32bc637\'s requests'),
    ({"recast": {"tortoise": SHELL}, "locked_cast": [{"id": "tortoise", "name": "Tortoise", "description": SHELL,
                                                      "sheet_from": "films/pw_one@1"}]},
     "\"recast\": tortoise's sheet is copied from films/pw_one@1"),
    ({"recast": {"tortoise": SHELL}, "locked_cast": [{"id": "tortoise", "name": "Tortoise",
                                                      "description": "Green tortoise"}]},
     '"recast": "locked_cast" gives tortoise another description'),
    ({"recast": {"tortoise": SHELL}, "archive": "nowhere"}, "not of an archive"),
])
def test_the_recast_is_checked_when_the_manifest_is_read(tmp_path, bad, says):
    with pytest.raises(M.ManifestError, match=re.escape(says)):
        M.load(manifest(tmp_path, **({} if bad.get("archive") else {"film": True}), **bad))


def test_a_locked_character_with_the_same_description_may_be_recast(tmp_path):
    m = M.load(manifest(tmp_path, film=True, recast={"tortoise": SHELL},
                        locked_cast=[{"id": "tortoise", "name": "Tortoise", "description": SHELL}]))
    assert m["_recast"] == {"tortoise": SHELL}


@pytest.mark.parametrize("kw, stages, says", [
    ({"film": True, "recast": {"owl": "A grey owl", "tortoise": SHELL}}, None,
     "\"recast\": The Tortoise and the Hare has no character 'owl' (its cast: hare, tortoise)"),
    ({"film": True, "mode": "fresh-rebuild", "recast": {"tortoise": SHELL}}, None, "this run is a fresh rebuild"),
    ({"mode": "fresh-rebuild", "recast": {"tortoise": SHELL}}, None, "this run is a fresh rebuild"),
    ({"film": True, "recast": {"tortoise": SHELL}}, "keyframes videos",
     "\"recast\" needs the sheets stage (this run's stages: keyframes videos)"),
])
def test_a_run_where_the_recast_cannot_act_is_refused_before_any_call(tmp_path, gem, film, monkeypatch, kw, stages,
                                                                       says):
    if stages:
        monkeypatch.setenv("PAPERWING_STAGES", stages)
    n, was = len(gem.calls), project(film)
    for dry in (True, False):
        with pytest.raises(M.ManifestError, match=re.escape(says)):
            M.run(manifest(tmp_path, "fix", budget_usd=200, **kw), film, dry_run=dry, log=quiet)
    assert len(gem.calls) == n and project(film) == was


def test_a_folder_without_a_film_is_refused(tmp_path, gem):
    for kw in ({"recast": {"tortoise": SHELL}}, {"pilot": "pilot-jingwei", "recast": {"jingwei": SHELL}}):
        with pytest.raises(M.ManifestError, match="has no film yet, so there is no character to draw again"):
            M.run(manifest(tmp_path, "new", **kw), str(tmp_path / "new"), dry_run=True, log=quiet)
    assert gem.calls == []
