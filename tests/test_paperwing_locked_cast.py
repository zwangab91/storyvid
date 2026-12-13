"""A manifest's "locked_cast" (paperwing/manifest.py; Studio._pin_cast, Studio.put_locked_sheets): characters whose
design a film fixes, sent to the Director as Paperwing's locked cast, and a sheet copied from another saved film, offline
against tests/paperwing_fake.py (Gemini) and tests/gcs_fake.py (the bucket). The job's part: tests/test_cloudrun.py."""
import base64
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini, png  # noqa: E402
from paperwing import cinema, gcs, manifest as M, store as S  # noqa: E402
from paperwing.genai import Client  # noqa: E402
from tests.gcs_fake import STATIC_TOKEN, FakeGCS  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step. "
         "Halfway there the hare lay down in the shade. Soon he was fast asleep. "
         "The tortoise passed him without a sound. She kept going all afternoon. "
         "The hare woke as the sun went down. He ran as fast as he could. "
         "But the tortoise was already at the oak. Slow and steady wins the race.")
CFG = {"project": "proj", "projectNumber": "123456", "bucket": "proj-paperwing", "location": "us-east1",
       "serviceAccount": "paperwing-store@proj.iam.gserviceaccount.com", "pool": "paperwing"}
SHELL = "An old green tortoise with a domed shell painted in cinnabar spirals and a red scarf"
TORTOISE = {"id": "tortoise", "name": "Tortoise", "role": "Hero", "description": SHELL}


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


@pytest.fixture
def st():
    fake = FakeGCS(CFG["bucket"], CFG["serviceAccount"])
    return S.Store(gcs.Bucket(CFG["bucket"], gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake),
                              session=fake), log=quiet)


def saved_film(st, tmp_path, film="pw_one", sheet=True) -> bytes:
    """films/<film> v1: a film whose cast has the tortoise (with its sheet) and an owl. -> the sheet's bytes."""
    src = tmp_path / f"saved-{film}"
    (src / "media").mkdir(parents=True)
    data = png(seed=77)
    (src / "media" / "sheet-tortoise.png").write_bytes(data)
    tortoise = {**TORTOISE, "referenceSheetStatus": "ready"}
    if sheet:
        tortoise["referenceSheetImage"] = "media/sheet-tortoise.png"
    p = {"id": "custom-1", "title": "One", "slug": "one", "language": "en", "scenes": [],
         "characters": [tortoise, {"id": "owl", "name": "Owl", "role": "Sage", "description": "A grey owl"}]}
    (src / "project.json").write_text(json.dumps(p), encoding="utf-8")
    assert st.push(str(src), "films", film, by="test") == 1
    return data


def manifest(tmp_path, name="pw_test", **kw) -> str:
    (tmp_path / "story.txt").write_text(STORY, encoding="utf-8")
    m = {"kind": "paperwing", "budget_usd": 80, "minutes": 60, **kw}
    if not m.get("film"):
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


def director_calls(gem):
    return [b for _, _, b in gem.calls if "master children's picture-book director" in texts(b)]


def sheet_calls(gem) -> list[tuple[str, str | None]]:
    """(character name, the anchor sheet's base64 or None) for every character sheet drawn, in order."""
    out = []
    for _, _, body in gem.calls:
        parts = [p for c in body.get("contents") or [] for p in c.get("parts") or []]
        m = re.search(r'strictly for ONE character — "([^"]+)"', "".join(p.get("text", "") for p in parts))
        if m:
            out.append((m.group(1), next((p["inlineData"]["data"] for p in parts if "inlineData" in p), None)))
    return out


def fetched(st, tmp_path, locked, media=True) -> str:
    """What the Cloud Run job fetches before the run (job.fetch_cast), into a folder beside the film's."""
    folder = str(tmp_path / ".cast")
    M.fetch_locked_sheets(locked, st, folder, media=media, log=quiet)
    return folder


# --------------------------------------------------------------------------- the storyboard

@pytest.mark.parametrize("mode", ["smart-complete", "fresh-rebuild"])
def test_auto_produce_sends_the_locked_cast_and_the_film_keeps_it_exactly(tmp_path, gem, mode):
    fox = {"id": "fox", "name": "Fox", "description": "A slim red fox with a white-tipped tail"}  # no role
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, mode=mode, locked_cast=[TORTOISE, fox]), out, log=quiet)
    [body] = director_calls(gem)
    text = texts(body)
    assert "LOCKED RECURRING CHARACTER CAST (MUST PRESERVE EXACT IDs & VISUAL IDENTITIES):" in text
    assert f'- id="tortoise" | name="Tortoise" | role="Hero" | locked visual identity: {SHELL}' in text
    assert '- id="fox" | name="Fox" | role="" | locked visual identity: A slim red fox with a white-tipped tail' in text
    assert "CRITICAL LOCKED CAST CONTINUITY" in text
    p = project(out)
    cast = {c["id"]: c for c in p["characters"]}
    assert [c["id"] for c in p["characters"]] == ["hare", "tortoise", "fox"]  # the left-out fox is added at the end
    assert {k: cast["tortoise"][k] for k in TORTOISE} == TORTOISE  # not the Director's "Green tortoise"
    assert (cast["fox"]["name"], cast["fox"]["role"], cast["fox"]["description"]) == ("Fox", "", fox["description"])
    assert cast["hare"]["description"] == "Brown hare"  # the rest of the cast is the Director's
    assert p["storyboardRaw"]["characters"][1]["description"] == "Green tortoise"  # what the Director returned
    # built as a new storyboard is: the Director's bible and notes, not the placeholder's
    assert p["styleProfile"]["characterBible"] == "Hare and Tortoise" and p["styleProfile"]["styleNotes"] == "Paper"
    # every sheet drawn, the tortoise's from the locked description (no sheet_from)
    assert sorted(n for n, _ in sheet_calls(gem)) == ["Fox", "Hare", "Tortoise"]
    tortoise_sheet = next(texts(b) for _, _, b in gem.calls if 'ONE character — "Tortoise"' in texts(b))
    assert SHELL in tortoise_sheet and all(c.get("referenceSheetImage") for c in p["characters"])


def test_the_director_renaming_a_locked_character_keeps_the_locked_id_in_its_beats(tmp_path, gem):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, locked_cast=[{"id": "the-hare", "name": "Hare", "description": "A tall grey hare"}]),
          out, log=quiet)
    p = project(out)
    assert [c["id"] for c in p["characters"]] == ["the-hare", "tortoise"]
    assert p["characters"][0]["description"] == "A tall grey hare" and p["characters"][0]["role"] == "Protagonist"
    tags = [s.get("characterIds") for s in p["scenes"]]
    assert ["the-hare", "tortoise"] in tags and not any("hare" in (t or []) for t in tags)


def test_without_the_option_the_storyboard_and_cast_are_paperwings(tmp_path, gem):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    [body] = director_calls(gem)
    assert "LOCKED" not in texts(body)
    p = project(out)
    assert [c["description"] for c in p["characters"]] == ["Brown hare", "Green tortoise"]
    assert not any("referenceSheetFrom" in c for c in p["characters"])


# --------------------------------------------------------------------------- a sheet from another film

def test_a_sheet_from_another_film_is_copied_not_drawn_and_the_others_anchor_on_it(tmp_path, gem, st, monkeypatch):
    data = saved_film(st, tmp_path)
    locked = [{**TORTOISE, "sheet_from": "films/pw_one"}]  # the latest version: v1
    mf = manifest(tmp_path, locked_cast=locked)
    monkeypatch.setenv("PAPERWING_LOCKED_SHEETS", fetched(st, tmp_path, M.load(mf)["_locked_cast"]))
    out = str(tmp_path / "out")
    lines = []
    M.run(mf, out, log=lines.append)
    p = project(out)
    t = next(c for c in p["characters"] if c["id"] == "tortoise")
    assert t["referenceSheetImage"] == "media/sheet-tortoise-films-pw_one-v1.png"
    assert (t["referenceSheetStatus"], t["referenceSheetFrom"]) == ("ready", "films/pw_one@1")
    with open(os.path.join(out, t["referenceSheetImage"]), "rb") as f:
        assert f.read() == data  # the very same picture
    b64 = base64.b64encode(data).decode()
    assert sheet_calls(gem) == [("Hare", b64)]  # only the hare is drawn, anchored on the copied sheet
    keyframes = [b for model, _, b in gem.calls if ("image" in model or "banana" in model)
                 and "ONE character" not in texts(b) and b64 in json.dumps(b)]
    assert keyframes  # the tortoise's beats are drawn with it
    assert any("sheet copied from films/pw_one@1: media/sheet-tortoise.png" in x for x in lines)
    # running the manifest again, or a "film" fix manifest that repeats the locked cast, pays for nothing
    n = len(gem.calls)
    before = project(out)["characters"]
    assert M.run(mf, out, log=quiet)["spent_usd"] == 0
    fix = manifest(tmp_path, "fix", film=True, locked_cast=locked, budget_usd=200)
    lines = []
    assert M.run(fix, out, log=lines.append)["spent_usd"] == 0
    assert len(gem.calls) == n and project(out)["characters"] == before
    assert any("tortoise (keeps its sheet from films/pw_one@1)" in x for x in lines)


def test_a_fresh_rebuild_keeps_the_copied_sheet_and_anchors_every_new_sheet_on_it(tmp_path, gem, st, monkeypatch):
    data = saved_film(st, tmp_path)
    b64 = base64.b64encode(data).decode()
    locked = [{**TORTOISE, "sheet_from": "films/pw_one@1"}]
    monkeypatch.setenv("PAPERWING_LOCKED_SHEETS", fetched(st, tmp_path, M.load(manifest(tmp_path, locked_cast=locked))
                                                          ["_locked_cast"]))
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, mode="fresh-rebuild", locked_cast=locked), out, log=quiet)
    assert sheet_calls(gem) == [("Hare", b64)]
    # the site's Rebuild From Scratch as a "film" manifest with the same locked cast: a new storyboard, the same sheet
    n = len(director_calls(gem))
    M.run(manifest(tmp_path, "rebuild", film=True, mode="fresh-rebuild", locked_cast=locked, budget_usd=200), out,
          log=quiet)
    assert len(director_calls(gem)) == n + 1
    assert sheet_calls(gem) == [("Hare", b64)] * 2
    t = next(c for c in project(out)["characters"] if c["id"] == "tortoise")
    assert t["referenceSheetImage"] == "media/sheet-tortoise-films-pw_one-v1.png" and t["description"] == SHELL
    # a fresh pass of the sheets alone: the copied sheet is still the anchor, and still not drawn
    monkeypatch.setenv("PAPERWING_STAGES", "sheets")
    M.run(manifest(tmp_path, "sheets", film=True, mode="fresh-rebuild", locked_cast=locked, budget_usd=300), out,
          log=quiet)
    assert sheet_calls(gem) == [("Hare", b64)] * 3


def test_remade_sheets_put_the_copied_sheet_back(tmp_path, gem, st, monkeypatch):
    data = saved_film(st, tmp_path)
    b64 = base64.b64encode(data).decode()
    locked = [{**TORTOISE, "sheet_from": "films/pw_one@1"}]
    mf = manifest(tmp_path, locked_cast=locked)
    monkeypatch.setenv("PAPERWING_LOCKED_SHEETS", fetched(st, tmp_path, M.load(mf)["_locked_cast"]))
    out = str(tmp_path / "out")
    M.run(mf, out, log=quiet)
    os.remove(os.path.join(out, "media", "sheet-tortoise-films-pw_one-v1.png"))
    monkeypatch.setenv("PAPERWING_REMAKE", "sheets")
    monkeypatch.setenv("PAPERWING_STAGES", "sheets")
    M.run(manifest(tmp_path, "fix", film=True, locked_cast=locked, budget_usd=200), out, log=quiet)
    assert sheet_calls(gem) == [("Hare", b64)] * 2  # the tortoise's is copied in again, first, so it anchors
    t = next(c for c in project(out)["characters"] if c["id"] == "tortoise")
    with open(os.path.join(out, t["referenceSheetImage"]), "rb") as f:
        assert f.read() == data and t["referenceSheetFrom"] == "films/pw_one@1"


def test_a_film_made_without_the_option_is_told_what_locked_cast_would_change(tmp_path, gem, st, monkeypatch):
    saved_film(st, tmp_path)
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    locked = [{**TORTOISE, "sheet_from": "films/pw_one@1"}, {"id": "owl", "name": "Owl", "description": "A grey owl"}]
    fix = manifest(tmp_path, "fix", film=True, locked_cast=locked, budget_usd=200)
    monkeypatch.setenv("PAPERWING_LOCKED_SHEETS", fetched(st, tmp_path, M.load(fix)["_locked_cast"]))
    before, n, lines = project(out), len(gem.calls), []
    M.run(fix, out, log=lines.append)
    assert len(gem.calls) == n and project(out)["characters"] == before["characters"]
    line = next(x for x in lines if "locked cast:" in x)
    assert "tortoise (the film has another name or description for it" in line
    assert "keeps the sheet it has, not films/pw_one@1's: remake its sheets to put that one in" in line
    assert "owl (not in the film's cast" in line


# --------------------------------------------------------------------------- fetching, dry runs, refusals

def test_fetching_reads_one_record_and_one_sheet_and_refuses_what_the_bucket_lacks(tmp_path, st):
    data = saved_film(st, tmp_path)
    saved_film(st, tmp_path, "pw_bare", sheet=False)
    folder = str(tmp_path / "cast")
    got = M.fetch_locked_sheets([{**TORTOISE, "sheet_from": "films/pw_one"}], st, folder, log=quiet)
    [s] = got["sheets"]
    assert (s["from"], s["sheet"], s["file"]) == ("films/pw_one@1", "media/sheet-tortoise.png",
                                                   "films/pw_one/v1/media/sheet-tortoise.png")
    files = sorted(os.path.relpath(os.path.join(d, f), folder) for d, _, fs in os.walk(folder) for f in fs)
    assert files == ["cast.json", "films/pw_one/v1/media/sheet-tortoise.png"]
    with open(os.path.join(folder, s["file"]), "rb") as f:
        assert f.read() == data
    dry = M.fetch_locked_sheets([{**TORTOISE, "sheet_from": "films/pw_one@1"}], st, str(tmp_path / "dry"),
                                media=False, log=quiet)
    assert dry["sheets"][0]["file"] is None and os.listdir(tmp_path / "dry") == ["cast.json"]
    for e, says in (({**TORTOISE, "sheet_from": "films/pw_two"}, "films/pw_two is not saved"),
                    ({**TORTOISE, "sheet_from": "films/pw_one@4"}, "films/pw_one@4 is not saved"),
                    ({**TORTOISE, "id": "hare", "sheet_from": "films/pw_one"}, "has no character 'hare' (its cast: "
                                                                                 "tortoise, owl)"),
                    ({**TORTOISE, "sheet_from": "films/pw_bare"}, "films/pw_bare@1 has no sheet of tortoise")):
        with pytest.raises(M.ManifestError, match=re.escape(says)):
            M.fetch_locked_sheets([e], st, str(tmp_path / "x"), log=quiet)


def test_a_dry_run_says_what_it_would_copy_and_a_paid_run_needs_the_sheet_fetched(tmp_path, gem, st, monkeypatch):
    saved_film(st, tmp_path)
    locked = [{**TORTOISE, "sheet_from": "films/pw_one@1"}]
    mf = manifest(tmp_path, locked_cast=locked)
    lines = []
    plain = M.run(manifest(tmp_path, "plain"), str(tmp_path / "plain"), dry_run=True, log=quiet)
    est = M.run(mf, str(tmp_path / "a"), dry_run=True, log=lines.append)  # no bucket: what would be copied
    assert gem.calls == [] and abs(plain["estimated_usd"] - est["estimated_usd"] - M.IMAGE_USD) < 0.011  # one sheet
    assert ("; locked cast: tortoise (sheet copied from films/pw_one@1, which the Cloud Run job fetches from the bucket "
            "before the run)") in lines[0]
    monkeypatch.setenv("PAPERWING_LOCKED_SHEETS", fetched(st, tmp_path, M.load(mf)["_locked_cast"], media=False))
    lines = []
    M.run(mf, str(tmp_path / "b"), dry_run=True, log=lines.append)  # the job's dry run: the record, no picture
    assert "; locked cast: tortoise (sheet copied from films/pw_one@1: media/sheet-tortoise.png, " in lines[0]
    with pytest.raises(M.ManifestError, match="the sheet of tortoise from another film has not been fetched"):
        M.run(mf, str(tmp_path / "c"), log=quiet)
    monkeypatch.delenv("PAPERWING_LOCKED_SHEETS")
    with pytest.raises(M.ManifestError, match="has not been fetched"):
        M.run(mf, str(tmp_path / "d"), log=quiet)
    assert gem.calls == []  # refused before any call


@pytest.mark.parametrize("bad, says", [
    ({"locked_cast": {"id": "x"}}, "must be a list of characters"),
    ({"locked_cast": []}, "must be a list of characters"),
    ({"locked_cast": ["hou-yi"]}, "entry 1 must be an object"),
    ({"locked_cast": [{"id": "x", "name": "X"}]}, '"description" must be a text'),
    ({"locked_cast": [{"id": "x", "name": " ", "description": "d"}]}, '"name" must be a text'),
    ({"locked_cast": [{"id": "hou yi", "name": "X", "description": "d"}]}, "is not a character id"),
    ({"locked_cast": [{"id": "Hou-Yi", "name": "X", "description": "d"}]}, "is not a character id"),
    ({"locked_cast": [{"id": "hou_yi", "name": "X", "description": "d"}]}, "is not a character id"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d"}, {"id": "x", "name": "Y", "description": "e"}]},
     "'x' is listed twice"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "sheet": "a.png"}]}, "unknown sheet"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "role": 3}]}, '"role" must be a text'),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "sheet_from": "pw_one"}]}, "must name a saved"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "sheet_from": "films/pw_one@v2"}]}, "saved version"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "sheet_from": "new:films/pw_one"}]}, "saved"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d", "sheet_from": "drafts/pw_one"}]}, "saved"),
    ({"locked_cast": [{"id": "x", "name": "X", "description": "d"}], "paperwing": "b6556b2"}, "had no locked cast"),
])
def test_the_locked_cast_is_checked_when_the_manifest_is_read(tmp_path, gem, bad, says):
    with pytest.raises(M.ManifestError, match=re.escape(says)):
        M.load(manifest(tmp_path, **bad))


def test_a_valid_locked_cast_reads_as_given():
    m = {"locked_cast": [{"id": "hou-yi", "name": " 后羿 ", "role": "Archer", "description": "Tall, a red bow ",
                          "sheet_from": "experiments/houyi-try@2"}, {"id": "chang-e", "name": "嫦娥", "description": "d"}]}
    assert M.locked_cast_from(m) == [
        {"id": "hou-yi", "name": "后羿", "role": "Archer", "description": "Tall, a red bow",
         "sheet_from": "experiments/houyi-try@2"},
        {"id": "chang-e", "name": "嫦娥", "role": None, "description": "d", "sheet_from": None}]
