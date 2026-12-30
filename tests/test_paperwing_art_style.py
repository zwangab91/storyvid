"""Another art style for a run's pictures and clips (a manifest's "art_style"; paperwing/art_style.toml, art_style.py),
offline against tests/paperwing_fake.py, on the style trial's own project (paperwing/runs/styles)."""
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from paperwing_fake import FakeGemini  # noqa: E402
from paperwing import art_style as S, cinema, manifest as M, pipeline as P  # noqa: E402
from paperwing.genai import Client  # noqa: E402

RUNS = os.path.join(os.path.dirname(__file__), "..", "paperwing", "runs")
FAL = sorted(n for n in os.listdir(RUNS) if n.startswith(("pw_style_gpt_", "pw_style_kling_")))  # the same requests,
# drawn by GPT Image or Kling Image through fal.ai
TRIALS = sorted(n for n in os.listdir(RUNS) if n.startswith("pw_style_") and n not in FAL)
# words of Paperwing's own look that no request in another style may still carry
PAPER = re.compile(r"tissue|carle|caterpillar|scissor|acrylic|collage|cutouts?\b|cut-paper|cardboard|painted paper", re.I)


def quiet(*a, **k):
    pass


@pytest.fixture
def gem(monkeypatch):
    fake = FakeGemini(long_first_beat=False, seed_by_request=True)
    monkeypatch.setattr(M, "Client", lambda **kw: Client(session=fake, **{**kw, "api_key": "test"}))
    monkeypatch.setattr(cinema, "export_story_film", lambda *a, **k: None)
    for var in ("PAPERWING_STAGES", "PAPERWING_MINUTES", "PAPERWING_RETAKE", "PAPERWING_CLIPS", "PAPERWING_PARALLEL",
                "PAPERWING_BEATS", "PAPERWING_REMAKE"):
        monkeypatch.delenv(var, raising=False)
    return fake


def texts(fake) -> list[str]:
    """The text of every picture and clip request."""
    out = []
    for model, url, body in fake.calls:
        if url.endswith("/interactions"):
            out.append("\n".join(p["text"] for p in body["input"] if p.get("text")))
        elif "banana" in model or "image" in model:
            out.append("\n".join(p["text"] for c in (body["contents"] if isinstance(body["contents"], list)
                                                     else [body["contents"]]) for p in c["parts"] if p.get("text")))
    return out


def run(name: str, tmp_path, monkeypatch, stages="sheets keyframes", **kw) -> dict:
    with open(os.path.join(RUNS, name), encoding="utf-8") as f:
        m = json.load(f)
    m.update(kw, archive=os.path.join(RUNS, m["archive"]))
    path = tmp_path / name
    path.write_text(json.dumps(m), encoding="utf-8")
    monkeypatch.setenv("PAPERWING_STAGES", stages)
    out = str(tmp_path / "out")
    M.run(str(path), out, log=quiet)
    with open(os.path.join(out, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def test_there_is_a_trial_manifest_for_the_painted_paper_and_for_every_style():
    styles = set()
    for n in TRIALS:
        with open(os.path.join(RUNS, n), encoding="utf-8") as f:
            styles.add(json.load(f).get("art_style"))
    assert styles == {None, *S.STYLES}


@pytest.mark.parametrize("name", TRIALS)
def test_a_trial_draws_every_sheet_and_keyframe_in_its_own_style(name, tmp_path, monkeypatch, gem):
    p = run(name, tmp_path, monkeypatch)
    assert all(s.get("keyframeImage") for s in p["scenes"]) and all(c.get("referenceSheetImage") for c in p["characters"])
    got = texts(gem)
    assert len(got) == len(p["scenes"]) + len(p["characters"])
    with open(os.path.join(RUNS, name), encoding="utf-8") as f:
        style = S.STYLES.get(json.load(f).get("art_style"))
    for t in got:
        assert "\0" not in t
        if style is None:
            assert "ERIC CARLE" in t
            continue
        assert not PAPER.search(re.sub(re.escape(style["never"]), "", t)), PAPER.search(t)
        assert f"- Medium: {style['medium']}." in t and style["never"] in t
        assert t.count("- PEOPLE") == 1 and (style["people"] or "THE PAPERWING HOUSE LOOK") in t
        assert ("THE PAPERWING HOUSE LOOK" in t) == (not style["people"])
        assert t.startswith("THE MEDIUM COMES FIRST. This picture is a " + style["frame"]) and style["stage"] in t
        others = t
        for v in style.values():
            others = others.replace(v, "") if isinstance(v, str) else others
        assert not style["people"] or not re.search(r"picture[- ]book|storybook", others, re.I)  # the house look says it
    if style is not None:
        sheets = [t for t in got if "character design" in t]
        assert all(f"a clear {style['view']} head-and-shoulders portrait" in t for t in sheets)
        frames = [t for t in got if "Backdrop guidance" in t]
        assert all(any(style[k] in t for k in ("daylight", "dusk", "night")) for t in frames)


def pictures(fake) -> list[list[dict]]:
    calls = [body["contents"] for model, url, body in fake.calls if "image" in model or "banana" in model]
    return [(c if isinstance(c, dict) else c[0])["parts"] for c in calls]


def test_a_styles_old_originals_follow_paperwings_own_images(tmp_path, monkeypatch, gem):
    run("pw_style_suzhou_print.json", tmp_path, monkeypatch)
    refs = S.STYLES["suzhou-print"]["refs"]
    assert len(refs) == 2 and len(S.originals("suzhou-print")) == 3 and S.originals("mural") == []
    want = [p["inlineData"]["data"] for p in S.originals("suzhou-print")[1:]]
    for parts in pictures(gem):
        assert [p["inlineData"]["data"] for p in parts[-2:]] == want
        assert parts[-3]["text"].startswith("OLD ORIGINALS, FOR THE MANNER ONLY: the last 2 images attached are")
        assert sum("OLD ORIGINALS" in (p.get("text") or "") for p in parts) == 1


@pytest.mark.parametrize("name", FAL)
def test_another_picture_model_gets_the_same_words_and_pictures(name, tmp_path, monkeypatch, gem):
    from test_paperwing_models import FakeFal
    from paperwing import fal as F
    fake, client = FakeFal(), F.Fal
    monkeypatch.setattr(F, "Fal", lambda log=print: client(key="fal-test", session=fake, log=log, sleep=lambda s: None))
    monkeypatch.setenv("FAL_KEY", "fal-test")
    p = run(name, tmp_path, monkeypatch)
    with open(os.path.join(RUNS, name), encoding="utf-8") as f:
        style = S.STYLES[json.load(f)["art_style"]]
    assert all(s.get("keyframeImage") for s in p["scenes"])
    subs = [args for _, _, args, _ in fake.submits()]
    assert len(subs) == len(p["scenes"]) + len(p["characters"]) and not texts(gem)
    for args in subs:
        assert args["prompt"].startswith("THE MEDIUM COMES FIRST") and f"- Medium: {style['medium']}." in args["prompt"]
        assert len(args.get("image_urls") or []) >= len(style["refs"])


def test_every_old_original_is_used_and_has_its_source_written_down():
    with open(os.path.join(RUNS, "..", "..", "docs", "stories", "style-trial.md"), encoding="utf-8") as f:
        doc = f.read()
    assert {r for s in S.STYLES.values() for r in s["refs"]} == set(os.listdir(S.REFS))
    assert all(f"`{r}`" in doc for r in os.listdir(S.REFS))


def test_the_clips_are_asked_for_in_the_style_too(tmp_path, monkeypatch, gem):
    run("pw_style_ink_light.json", tmp_path, monkeypatch, stages="sheets keyframes videos", budget_usd=60)
    clips = [t for t in texts(gem) if t.startswith(S.CLIP)]
    assert len(clips) == 6
    for t in clips:
        assert S.STYLES["ink-light"]["film"] in t and not PAPER.search(t)


def test_another_clip_model_gets_the_styles_words_too(tmp_path, monkeypatch, gem):
    from test_paperwing_models import FakeFal
    from paperwing import fal as F
    fake, client = FakeFal(), F.Fal
    monkeypatch.setattr(F, "Fal", lambda log=print: client(key="fal-test", session=fake, log=log, sleep=lambda s: None))
    monkeypatch.setenv("FAL_KEY", "fal-test")
    run("pw_style_mural.json", tmp_path, monkeypatch, stages="sheets keyframes videos", budget_usd=60,
        clip_model="kling-4.5-preview")
    subs = [args for _, _, args, _ in fake.submits()]
    assert len(subs) == 6
    for args in subs:
        assert args["resolution"] == "1080p" and args["start_image_url"] and isinstance(args["duration"], int)
        assert S.STYLES["mural"]["film"] in args["prompt"] and not PAPER.search(args["prompt"])


def test_every_old_original_has_a_size_the_picture_models_take():
    from PIL import Image
    used = {f for s in S.STYLES.values() for f in s.get("refs", [])}
    assert used
    for name in used:
        with Image.open(os.path.join(os.path.dirname(S.__file__), "style_refs", name)) as im:
            assert min(im.size) >= 300, f"{name} is {im.size}: Kling refuses a side under 300 pixels"
            assert 0.4 <= im.size[0] / im.size[1] <= 2.5, f"{name} is {im.size}: Kling refuses that shape"


def test_without_a_style_the_requests_are_paperwings(tmp_path, monkeypatch, gem):
    """The manifest key absent, no client stands between Paperwing's requests and Gemini."""
    m = M.load(os.path.join(RUNS, "pw_style_paper.json"))
    ch = M.Choices.from_manifest(m, env={})
    ai = object()
    assert ch.art_style is None and ch.styled(ai) is ai and ch.paperwing_clips


def test_a_request_that_still_speaks_of_paper_craft_stops_before_it_is_sent():
    sheet = 'Create a horizontal 16:9 picture-book character design & visual development reference sheet\n'
    with pytest.raises(S.StyleError, match="still asks for painted paper"):
        S.restyle(sheet + "A fox cut from orange tissue paper.\n" + P.compile_carle_style_block({}, False), "mural")
    kept = S.restyle(sheet + "A small fox.\n" + P.compile_carle_style_block(
        {"palette": [{"name": "Red", "hex": "#D63A2A", "usage": "sun"}]}, False), "paper-cut")
    assert "Color palette, hex" in kept and "#D63A2A" in kept and "openwork" in kept


def test_an_unknown_style_or_one_with_another_clip_model_is_refused(tmp_path):
    base = {"kind": "paperwing", "pilot": "pilot-kuafu", "budget_usd": 5, "minutes": 5}
    for extra, words in (({"art_style": "cubist"}, '"art_style" must be one of'),
                         ({"art_style": "ink", "clip_model": "kling-3.0"}, "does not go with")):
        path = tmp_path / "m.json"
        path.write_text(json.dumps({**base, **extra}), encoding="utf-8")
        with pytest.raises(M.ManifestError, match=words):
            M.load(str(path))


def test_a_bad_toml_is_refused(tmp_path):
    f = tmp_path / "art_style.toml"
    f.write_text('[x]\nname = "x"\n', encoding="utf-8")
    with pytest.raises(S.StyleError, match=r"\[x\] must have"):
        S.read(str(f))
    f.write_text("[x]\nrefs = ['nowhere.jpg']\n" + "".join(f'{k} = "words"\n' for k in S.FIELDS), encoding="utf-8")
    with pytest.raises(S.StyleError, match="not in style_refs/"):
        S.read(str(f))
