"""The Paperwing house look for people (a manifest's "house_look"; paperwing/house_look.toml, house_look.py): the style
block's line (pipeline.house_look_line), the manifest's check, and a run that saves it with the film and sends it in
every picture request, offline against tests/paperwing_fake.py."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini  # noqa: E402
from paperwing import cinema, house_look as H, manifest as M, pipeline as P  # noqa: E402
from paperwing.genai import Client  # noqa: E402

STORY = ("Once a quick brown hare laughed at a slow green tortoise. The tortoise only smiled. "
         "She said they should race to the old oak. The hare agreed at once. The animals gathered at dawn. "
         "The fox waved a red leaf to start. The hare shot ahead like an arrow. The tortoise walked on, step by step. "
         "Halfway there the hare lay down in the shade. Soon he was fast asleep.")

# a style profile and the style block Paperwing's compileCarleStyleBlock makes of it (32bc637), in both modes
STYLE = {"paperTexture": "delicate", "edgeStyle": "hand-torn-deckle", "backdropStyle": "painted-wash",
         "characterBible": "Kuafu: a giant in a hemp tunic", "styleNotes": "Dawn light on torn paper hills.",
         "palette": [{"name": "Cinnabar", "hex": "#D63A2A", "usage": "the sun"},
                     {"name": "Indigo", "hex": "#1E3A5F", "usage": "night"}]}
HEAD = [
    'ART STYLE — ERIC CARLE "THE VERY HUNGRY CATERPILLAR" PICTURE-BOOK COLLAGE:',
    ("- Medium: Flat 2D hand-crafted collage made exclusively from translucent watercolor-washed tissue paper with light "
     "visible brush bristles and delicate paper fibers."),
    ("- Cutout craft: organic hand-torn deckle tissue edges revealing fine pale paper fibers along overlaps, glued onto "
     "flat illustration board with translucent color overlap where tissue pieces cross."),
    ("- Backdrop: edge-to-edge full-bleed hand-painted atmospheric tissue-paper sky wash extending completely to all "
     "four borders."),
]
STRICT = ("- Strict constraints: Edge-to-edge full-bleed 16:9 2D children’s picture-book collage illustration ONLY. "
          "Absolutely NO picture frames, NO painted borders, NO white/cream margins framing dark skies, NO blank "
          "rectangular background voids, NO 3D CGI, NO glossy plastic rendering, NO digital airbrush gradients, NO "
          "photographic realism, NO text, NO letters, NO captions, NO watermarks.")
WITH_BIBLE = HEAD + [
    ("- Character Design Lookup (apply ONLY to characters explicitly mentioned in the scene composition; never insert "
     "unmentioned characters): Kuafu: a giant in a hemp tunic."),
    "- Painted paper swatch palette: Cinnabar (#D63A2A) for the sun; Indigo (#1E3A5F) for night.",
    "- Art direction notes: Dawn light on torn paper hills.",
]
WITHOUT_BIBLE = HEAD + ["- Painted paper pigment hex palette (use colors naturally for this scene only): #D63A2A, #1E3A5F."]


def quiet(*a, **k):
    pass


# --------------------------------------------------------------------------------------------- the texts

def test_the_toml_has_the_people_text_and_each_folk_and_a_name_gives_its_text():
    assert H.NAMES == ("people", "chinese", "european")
    assert H.PEOPLE.startswith("PEOPLE, THE PAPERWING HOUSE LOOK (") and H.PEOPLE.endswith("mirrored people.")
    assert H.text("people") == H.PEOPLE
    assert H.text("chinese") == H.PEOPLE + " " + H.FOLK["chinese"]
    assert H.FOLK["chinese"].startswith("Ordinary people in this story are ancient Chinese village folk (East Asian)")
    assert H.FOLK["european"].startswith("Ordinary people in this story are European country folk")
    with pytest.raises(KeyError):
        H.text("martian")


def test_put_sets_the_text_and_its_name_and_off_takes_them_away():
    sp = dict(STYLE)
    assert H.put(sp, "chinese") and sp["houseLook"] == H.text("chinese") and sp["houseLookName"] == "chinese"
    assert not H.put(sp, "chinese")  # already so
    assert H.put(sp, "people") and sp["houseLook"] == H.PEOPLE and sp["houseLookName"] == "people"
    assert H.put(sp, "off") and sp == STYLE
    assert not H.put(sp, "off")


def test_a_bad_toml_is_refused_when_it_loads(tmp_path):
    def toml(text):
        f = tmp_path / "house_look.toml"
        f.write_text(text, encoding="utf-8")
        return str(f)
    for bad in ('people = ""', 'people = "x"\nfaces = "y"', 'people = "x"\n[folk.off]\ntext = "y"',
                'people = "x"\n[folk.Chinese]\ntext = "y"', 'people = "x"\n[folk.chinese]\nwords = "y"',
                'people = "x"\n[folk.people]\ntext = "y"', 'people = "x"\nfolk = "y"'):
        with pytest.raises(H.HouseLookError):
            H.load(toml(bad))
    assert H.load(toml('people = " x "\n[folk.norse]\ntext = "y"')) == ("x", {"norse": "y"})


# --------------------------------------------------------------------------------------------- the style block

def test_without_a_house_look_the_style_block_is_paperwings_in_both_modes():
    assert P.compile_carle_style_block(STYLE, True) == "\n".join(WITH_BIBLE + [STRICT])
    assert P.compile_carle_style_block(STYLE, False) == "\n".join(WITHOUT_BIBLE + [STRICT])
    for empty in ("", "   ", None):
        for mode in (True, False):
            assert P.compile_carle_style_block({**STYLE, "houseLook": empty}, mode) == \
                P.compile_carle_style_block(STYLE, mode)


def test_with_a_house_look_its_line_comes_before_the_strict_constraints_in_both_modes():
    sp = dict(STYLE)
    H.put(sp, "european")
    line = "- " + H.text("european")
    assert P.compile_carle_style_block(sp, True) == "\n".join(WITH_BIBLE + [line, STRICT])
    assert P.compile_carle_style_block(sp, False) == "\n".join(WITHOUT_BIBLE + [line, STRICT])


# --------------------------------------------------------------------------------------------- the manifest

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
    if not m.get("film"):
        m["custom"] = {"title": "The Tortoise and the Hare", "nativeTitle": "龟兔赛跑", "language": "en",
                       "source": "story.txt"}
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return str(path)


def project(out) -> dict:
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def picture_prompts(calls) -> list[str]:
    """The text of every picture request (the sheets and the keyframes)."""
    return ["".join(p.get("text", "") for c in body["contents"] for p in c["parts"])
            for model, _, body in calls if "image" in model or "banana" in model]


def test_the_manifest_names_an_entry_of_the_toml_or_off(tmp_path):
    for name in ("chinese", "european", "people", "off"):
        assert M.load(manifest(tmp_path, house_look=name))["_house_look"] == name
    assert "_house_look" not in M.load(manifest(tmp_path))
    for bad in ("Chinese", "martian", "", True, ["chinese"], None):
        with pytest.raises(M.ManifestError, match=r'"house_look" must name an entry of house_look.toml '
                                                  r'\(people, chinese, european\) or be "off"'):
            M.load(manifest(tmp_path, house_look=bad))


def test_a_run_saves_the_house_look_and_draws_every_picture_with_it(tmp_path, gem):
    """A new film with "house_look": "chinese": the text is saved with the film, every sheet and keyframe request
    carries it in its style block, and the storyboard the run made (the Director's new styleProfile) kept it."""
    out = str(tmp_path / "out")
    said = []
    r = M.run(manifest(tmp_path, house_look="chinese"), out, log=said.append)
    assert not r["stopped"]
    sp = project(out)["styleProfile"]
    assert sp["houseLook"] == H.text("chinese") == H.PEOPLE + " " + H.FOLK["chinese"]
    assert sp["houseLookName"] == "chinese"
    assert sp["styleNotes"] == "Paper" and sp["characterBible"] == "Hare and Tortoise"  # the Director's, from this run
    prompts = picture_prompts(gem.calls)
    sheets = [t for t in prompts if "character design & visual development reference sheet" in t]
    keyframes = [t for t in prompts if "\nScene composition: " in t]
    assert sheets and keyframes and len(sheets) + len(keyframes) == len(prompts)
    assert all("\n- " + H.text("chinese") + "\n- Strict constraints:" in t for t in prompts)
    assert any("people drawn in the house look (chinese)" in line for line in said)
    # a later run without the key keeps it: a fresh rebuild (the site's Rebuild From Scratch) and its new storyboard
    n = len(gem.calls)
    M.run(manifest(tmp_path, "rebuild", film=True, mode="fresh-rebuild", budget_usd=200), out, log=quiet)
    assert len(gem.calls) > n
    assert any("master children's picture-book director" in json.dumps(c[2]) for c in gem.calls[n:])
    assert project(out)["styleProfile"]["houseLook"] == H.text("chinese")
    again = picture_prompts(gem.calls[n:])
    assert again and all(H.text("chinese") in t for t in again)


def test_a_film_already_made_takes_the_house_look_and_off_takes_it_away(tmp_path, gem):
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path), out, log=quiet)
    assert "houseLook" not in project(out)["styleProfile"]
    assert all("HOUSE LOOK" not in t for t in picture_prompts(gem.calls))  # absent: Paperwing's style block
    said, n = [], len(gem.calls)
    M.run(manifest(tmp_path, "look", film=True, house_look="european"), out, log=said.append)
    assert len(gem.calls) == n  # nothing is drawn again: only pictures drawn from now on carry it
    assert project(out)["styleProfile"]["houseLook"] == H.text("european")
    assert "[paperwing] people drawn in the house look (european), saved with the film" in said
    M.run(manifest(tmp_path, "kept", film=True), out, log=quiet)
    assert project(out)["styleProfile"]["houseLookName"] == "european"
    said = []
    M.run(manifest(tmp_path, "off", film=True, house_look="off"), out, log=said.append)
    assert not {"houseLook", "houseLookName"} & set(project(out)["styleProfile"])
    assert "[paperwing] the house look taken off" in said


def test_the_dry_run_says_it_and_the_estimate_is_the_same(tmp_path, gem):
    out = str(tmp_path / "out")
    plain, looked = [], []
    a = M.run(manifest(tmp_path), out, dry_run=True, log=plain.append)
    b = M.run(manifest(tmp_path, "look", house_look="chinese"), out, dry_run=True, log=looked.append)
    assert a == b and gem.calls == [] and not os.path.exists(os.path.join(out, "project.json"))
    assert "house look" not in plain[0]
    assert "; people drawn in the house look (chinese)" in looked[0]
    assert looked[0].replace("; people drawn in the house look (chinese)", "") == plain[0]
    M.run(manifest(tmp_path, "made", house_look="people"), out, log=quiet)
    said = []
    M.run(manifest(tmp_path, "film", film=True), out, dry_run=True, log=said.append)
    assert "; people drawn in the house look (people)" in said[0]  # the film's own
    said = []
    M.run(manifest(tmp_path, "off", film=True, house_look="off"), out, dry_run=True, log=said.append)
    assert "; the house look taken off" in said[0]
    assert project(out)["styleProfile"]["houseLookName"] == "people"  # a dry run changes nothing


def test_a_storyboard_the_run_makes_ends_with_the_runs_house_look(tmp_path):
    """Studio.stage1_storyboard gives the Director's new styleProfile the run's house look (Studio.house_look) itself,
    and keeps the film's own when the run gives none."""
    from paperwing.genai import Ledger
    from paperwing.studio import Studio, custom_project
    fake = FakeGemini(long_first_beat=False)
    ai = Client(api_key="test", ledger=Ledger(), session=fake, log=quiet)
    studio = Studio(custom_project("The Tortoise and the Hare", "龟兔赛跑", "en", STORY), str(tmp_path / "a"), ai, quiet)
    studio.house_look = "european"
    assert "houseLook" not in studio.p["styleProfile"]
    studio.stage1_storyboard(auto_mode="fresh-rebuild")
    assert studio.p["styleProfile"]["houseLook"] == H.text("european")
    assert project(str(tmp_path / "a"))["styleProfile"]["houseLookName"] == "european"
    studio.house_look = None  # a later run without the key: the film's own is kept
    studio.stage1_storyboard(auto_mode="fresh-rebuild")
    assert studio.p["styleProfile"]["houseLookName"] == "european"
