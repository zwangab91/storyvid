"""Editing a beat's clip instead of making it again (paperwing/clipedits.py), offline against tests/paperwing_fake.py."""
import base64
import json
import os
import shutil

import pytest

from test_paperwing_manifest import gem, manifest, project, quiet  # noqa: F401  (gem is a fixture)
from paperwing import clipedits as E, manifest as M


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """Where the first test that needs a finished film leaves it, for the others to copy."""
    return tmp_path_factory.mktemp("made") / "out"


@pytest.fixture
def film(tmp_path, gem, made):  # noqa: F811
    """A finished film of the test's own; gem.calls holds only the calls made after it."""
    if not made.exists():
        M.run(manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild"), str(made), log=quiet)
    out = str(tmp_path / "out")
    shutil.copytree(made, out)
    gem.calls.clear()
    gem.exported.clear()
    return out


def test_an_edit_sends_the_clip_and_the_change_and_is_paid_for_once(tmp_path, gem, film):  # noqa: F811
    was = project(film)["scenes"]
    with open(os.path.join(film, was[1]["videoClipUrl"]), "rb") as f:
        raw = f.read()
    mf, logs = manifest(tmp_path, "pw_edit", film=True, edit_clips={"2": "Remove the bird."}), []
    plan = M.run(mf, film, dry_run=True, log=logs.append)
    assert "editing the clip of beat 2" in logs[0] and 0.3 < plan["estimated_usd"] < 1.2 and not gem.calls
    r = M.run(mf, film, log=quiet)
    (model, url, body), = gem.calls  # the edit and nothing else
    assert model == "gemini-omni-1.2-flash" and url.endswith("/interactions")
    assert body["generation_config"] == {"video_config": {"task": "edit"}} and body["store"] is False
    video, text = body["input"]
    assert base64.b64decode(video["data"]) == raw and video["mime_type"] == "video/mp4"
    assert text["text"] == "Remove the bird. Keep everything else the same."
    assert r["spent_usd"] > 0.4 and gem.exported
    now = project(film)["scenes"]
    e, = now[1]["videoEdits"]
    assert now[1]["videoClipUrl"] == e["clip"] != was[1]["videoClipUrl"] == e["from"]
    assert os.path.isfile(os.path.join(film, e["clip"])) and now[1]["keyframeImage"] == was[1]["keyframeImage"]
    assert [s["videoClipUrl"] for s in now[2:]] == [s["videoClipUrl"] for s in was[2:]]
    again = M.run(mf, film, log=quiet)  # the same manifest: nothing more to pay for
    assert again["spent_usd"] == 0 and len(gem.calls) == 1
    M.run(manifest(tmp_path, "pw_edit2", film=True, edit_clips={"2": "Remove the fox."}), film, log=quiet)
    assert [x["text"] for x in project(film)["scenes"][1]["videoEdits"]] == ["Remove the bird.", "Remove the fox."]


def test_a_failed_edit_keeps_the_clip_and_the_budget_stops_the_rest(tmp_path, gem, film):  # noqa: F811
    was, logs = project(film), []
    gem.fail = lambda model, url, body: url.endswith("/interactions")
    r = M.run(manifest(tmp_path, "pw_edit", film=True, edit_clips={"2": "Remove the bird."}), film, log=logs.append)
    assert r["spent_usd"] == 0 and any("the beat keeps its clip" in x for x in logs)
    assert project(film)["scenes"][1] == was["scenes"][1]
    gem.fail = None
    with open(os.path.join(film, "spend.json"), encoding="utf-8") as f:
        spent = json.load(f)["total_usd"]
    r = M.run(manifest(tmp_path, "pw_edits", film=True, budget_usd=round(spent + 0.9, 2),
                       edit_clips={"1": "Remove the bird.", "2": "Remove the bird."}), film, log=quiet)
    assert r["stopped"] and "videoEdits" in project(film)["scenes"][0] and "videoEdits" not in project(film)["scenes"][1]


def test_an_edit_whose_answer_is_lost_is_counted_in_full(tmp_path, gem, film, monkeypatch):  # noqa: F811
    real = gem.post

    def torn(url, **kw):
        r = real(url, **kw)
        if url.endswith("/interactions"):
            r.json = lambda: (_ for _ in ()).throw(ValueError("cut off"))
        return r
    monkeypatch.setattr(gem, "post", torn)
    r = M.run(manifest(tmp_path, "pw_edit", film=True, edit_clips={"2": "Remove the bird."}), film, log=quiet)
    assert r["spent_usd"] > 0.4 and "videoEdits" not in project(film)["scenes"][1]


@pytest.mark.parametrize("kw, env, why", [
    ({"edit_clips": {}}, None, "must map beat numbers"),
    ({"edit_clips": {"x": "Remove it."}}, None, "not a beat number"),
    ({"edit_clips": {"2": " "}}, None, "in words"),
    ({"edit_clips": {"99": "Remove it."}}, None, "beats 1 to"),
    ({"edit_clips": {"2": "Remove it."}, "lines": {"2": ["他一直向前跑。", "He ran on and on."]}}, None, "in a later run"),
    ({"edit_clips": {"2": "Remove it."}}, "keyframes", "needs the stage videos"),
])
def test_edits_are_checked_before_any_call(tmp_path, gem, film, monkeypatch, kw, env, why):  # noqa: F811
    if env:
        monkeypatch.setenv("PAPERWING_STAGES", env)
    with pytest.raises(M.ManifestError, match=why):
        M.run(manifest(tmp_path, "pw_bad", film=True, **kw), film, dry_run=True, log=quiet)
    assert not gem.calls


def test_only_a_film_has_clips_to_edit(tmp_path):
    with pytest.raises(M.ManifestError, match='for a "film" manifest'):
        M.load(manifest(tmp_path, pilot="pilot-kuafu", edit_clips={"2": "Remove it."}))


def test_the_estimate_is_the_edited_clips_seconds():
    assert E.usd({"scenes": [{"videoDurationSec": 10}]}, {1: "x"}) == round(10 * 5792 * 13.5 / 1e6, 2)
