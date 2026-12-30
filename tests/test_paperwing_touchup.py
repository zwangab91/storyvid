"""Changing one part of a beat's picture (paperwing/touchup.py), offline: fal.ai is tests/test_paperwing_models.py's."""
import json
import os

import numpy as np
import pytest

from test_paperwing_manifest import gem, manifest, project, quiet  # noqa: F401  (gem is a fixture)
from test_paperwing_models import FalClient, fal  # noqa: F401  (fal is a fixture)
from paperwing import manifest as M, touchup as T

AREA = [[[10, 10], [60, 10], [60, 50], [10, 50]]]
MODEL = "fal:gpt-image-2.6"


def test_only_the_area_changes_and_its_edge_is_soft_inside_it():
    t = T.parse({"touch_up": {"4": {"change": "x", "area": AREA, "keep": [[[30, 20], [40, 20], [40, 30], [30, 30]]]}}})[4]
    may = T.area(t, 100, 80)
    assert may.sum() == 50 * 40 - 100 and may[10, 10] and not may[9, 10] and not may[25, 35]
    old, new = np.full((80, 100, 3), 10, np.uint8), np.full((80, 100, 3), 210, np.uint8)
    out = T.lay_on(old, new, may)
    assert (out[~may] == 10).all() and (out[38, 20] == 210).all()
    edge = out[38, 10:21, 0]
    assert (np.diff(edge.astype(int)) >= 0).all() and 10 <= edge[0] < 60 and edge[-1] == 210


def test_a_picture_comes_through_png_and_back_unchanged():
    a = np.random.default_rng(1).integers(0, 256, (48, 64, 3), np.uint8)
    assert (T.pixels(T.png(a)) == a).all() and T.pixels(T.png(a), (32, 24)).shape == (24, 32, 3)


@pytest.mark.parametrize("bad, says", [
    ({"0": {"change": "x", "area": AREA}}, "not a beat number"), ({"4": {"area": AREA}}, "needs the \"change\""),
    ({"4": {"change": "x"}}, "polygons"), ({"4": {"change": "x", "area": AREA[0]}}, "polygon"), ({"4": {"change": "x", "area": AREA, "takes": 9}}, "1 to 4"),
    ({"4": {"change": "x", "area": AREA, "use": 2}}, "cannot \"use\""), ({"4": {"change": "x", "mask": "a"}}, "takes")])
def test_a_wrong_touch_up_is_refused(bad, says):
    with pytest.raises(T.TouchUpError, match=says):
        T.parse({"touch_up": bad})


def test_a_touch_up_is_paid_for_once_and_another_take_is_free(tmp_path, gem, fal, monkeypatch):  # noqa: F811
    out = str(tmp_path / "out")
    M.run(manifest(tmp_path, pilot="pilot-kuafu", mode="fresh-rebuild"), out, log=quiet)
    p = project(out)
    s = p["scenes"][1]
    red = np.zeros((80, 112, 3), np.uint8)
    red[..., 0] = 200
    with open(os.path.join(out, "media", "mine.png"), "wb") as f:
        f.write(T.png(red))
    s["keyframeImage"] = p["coverImage"] = "media/mine.png"
    with open(os.path.join(out, "project.json"), "w", encoding="utf-8") as f:
        json.dump(p, f)
    touch = {"2": {"change": "Give him three staffs.", "area": AREA, "takes": 2}}
    monkeypatch.setenv("FAL_KEY", "fal-test")
    with pytest.raises(M.ManifestError, match="takes a mask"):
        M.run(manifest(tmp_path, "pw_t0", film=True, touch_up=touch), out, dry_run=True, log=quiet)
    mf = manifest(tmp_path, "pw_t", film=True, touch_up=touch, image_model=MODEL)
    monkeypatch.setenv("PAPERWING_STAGES", "keyframes")
    with pytest.raises(M.ManifestError, match="keyframes and videos"):  # its clip opened on the old picture
        M.run(mf, out, dry_run=True, log=quiet)
    monkeypatch.delenv("PAPERWING_STAGES")
    logs, n = [], len(gem.calls)
    est = M.run(mf, out, dry_run=True, log=logs.append)
    assert "touching up the picture of beat 2 (~$0.14)" in logs[0] and est["estimated_usd"] > 0.4 and not fal.calls
    answer = np.zeros((80, 112, 3), np.uint8)
    answer[..., 1] = 200
    monkeypatch.setattr(FalClient, "download", lambda self, url: (T.png(answer), "image/png"))
    monkeypatch.setattr(FalClient, "wait", lambda self, sub, what: {"images": [{"url": "a"}, {"url": "b"}]})
    M.run(mf, out, log=quiet)
    (_, url, args, _), = fal.submits()
    assert url.endswith("openai/gpt-image-2.6/sunburst/edit") and args["num_images"] == 2
    assert len(args["image_urls"]) == 1 and args["mask_url"] and args["image_size"] == {"width": 112, "height": 80}
    assert args["prompt"].startswith("Give him three staffs. Change only")
    q = project(out)
    s, e = q["scenes"][1], q["scenes"][1]["pictureEdits"][0]
    assert s["keyframeImage"] == e["takes"][0] == q["coverImage"] and e["from"] == "media/mine.png" and len(e["takes"]) == 2
    now = T.pixels(open(os.path.join(out, s["keyframeImage"]), "rb").read())
    assert (now[30, 30] == [0, 200, 0]).all() and (now[70, 90] == [200, 0, 0]).all()
    clips = [c for c in gem.calls[n:] if c[1].endswith("/interactions")]
    assert len(clips) == 1 and s["videoClipUrl"]  # the clip opens on the new picture
    n = len(gem.calls)
    assert M.run(mf, out, log=quiet)["spent_usd"] == 0 and len(fal.submits()) == 1 and len(gem.calls) == n
    touch["2"]["use"] = 2
    monkeypatch.setenv("PAPERWING_STAGES", "keyframes videos")
    M.run(manifest(tmp_path, "pw_t2", film=True, touch_up=touch, image_model=MODEL), out, log=quiet)
    s = project(out)["scenes"][1]
    assert s["keyframeImage"] == e["takes"][1] and len(fal.submits()) == 1 and len(s["pictureEdits"]) == 1
