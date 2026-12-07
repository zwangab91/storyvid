"""The Library cards' small copies of rendered films (paperwing/previews.py): made once per film content, kept under
renders/previews/ with a long Cache-Control, and handed to the cards by the studio."""
from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from paperwing import previews as P
from paperwing import store as S
from tests.test_webapp_bucket import BUCKET, bucket, signed, studio  # noqa: F401 (fixtures)
from tests.test_webapp_hosted import KEY

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")


def tiny_film(path: str, seconds: int = 3):
    """A film like the export's: one keyframe for the whole clip (the real ones have one every 8 s)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=25:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=duration={seconds}", "-c:v", "libx264", "-g", "250",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", path], check=True)


def probe(path: str, *args: str) -> str:
    return subprocess.run(["ffprobe", "-v", "error", *args, "-of", "csv=p=0", path],
                          check=True, capture_output=True, text=True).stdout


@needs_ffmpeg
def test_a_small_copy_has_a_keyframe_every_second_and_a_storyboard_sheet(tmp_path):
    src = str(tmp_path / "film.mp4")
    tiny_film(src)
    out = P.make(src, str(tmp_path / "out"))
    sheet = next(n for n in out if n != P.PREVIEW)
    assert set(out) == {P.PREVIEW, sheet}
    assert P.STORYBOARD.match(sheet).groups() == ("160", "90", "10", "1", "3")  # a frame a second, 3 of them
    keys = probe(out[P.PREVIEW], "-select_streams", "v", "-skip_frame", "nokey", "-show_entries", "frame=pts_time")
    assert [round(float(k.strip(","))) for k in keys.split()] == [0, 1, 2]
    assert probe(out[P.PREVIEW], "-select_streams", "v", "-show_entries", "stream=height").strip() == "360"
    assert probe(out[P.PREVIEW], "-select_streams", "a", "-show_entries", "stream=channels").strip() == "1"
    assert probe(out[sheet], "-show_entries", "stream=width,height").strip() == "1600,90"  # one row of ten tiles


@needs_ffmpeg
def test_previews_are_made_once_per_film_and_reach_the_library_cards(studio, bucket):  # noqa: F811
    st, fake = bucket["st"], bucket["fake"]
    tiny_film(os.path.join(bucket["folder"], "fake-story.mp4"))  # the film is rendered again: version 2
    st.push(bucket["folder"], "films", KEY, by="test")
    h = studio()
    h["login"]()

    def card_films():
        code, ui = h["json"]("GET", "/api/ui/projects")
        assert code == 200
        return {f["name"]: f for f in ui["projects"][-1]["storyvidStorage"]["films"]}

    assert not any("preview" in f for f in card_films().values())  # none made yet: the card plays the film
    # the story's film gets its copy; the English dub here is not a real film, which stops only its own
    assert P.ensure(st, "films", KEY, log=lambda *a: None) == (1, ["master_en.mp4"])
    sha = st.record("films", KEY)["renders"]["fake-story.mp4"]["sha256"]
    made = sorted(n for n in fake.objects if n.startswith(P.PREFIX))
    assert [n.rsplit("/", 1)[0] + "/" for n in made] == [P.folder(sha)] * 2
    assert all(fake.objects[n]["cacheControl"] == P.CACHE for n in made)

    assert P.ensure(st, "films", KEY, log=lambda *a: None) == (0, ["master_en.mp4"])  # nothing made again
    assert S.main(["previews", f"films/{KEY}"], store=st) == 2  # the CLI (the workflow's step) says one failed
    assert sorted(n for n in fake.objects if n.startswith(P.PREFIX)) == made

    films = card_films()
    pv = films["fake-story.mp4"]["preview"]
    assert signed(pv["url"], f"{P.folder(sha)}{P.PREVIEW}")
    assert "response-content-disposition" not in pv["url"]  # played in the page, not downloaded
    sb = pv["storyboard"]
    assert signed(sb["url"], f"{P.folder(sha)}storyboard_160x90_c10_s1_n3.jpg")
    assert {k: sb[k] for k in ("w", "h", "cols", "step", "count")} == {"w": 160, "h": 90, "cols": 10, "step": 1,
                                                                        "count": 3}
    assert "preview" not in films["fake-story.webm"]  # the copy is made from the MP4


def test_the_index_reads_the_storyboard_layout_from_its_name(bucket):  # noqa: F811
    fake = bucket["fake"]
    fake.put(f"{P.PREFIX}0123456789abcdef/{P.PREVIEW}", b"mp4")
    fake.put(f"{P.PREFIX}0123456789abcdef/storyboard_160x90_c10_s2_n150.jpg", b"jpg")
    fake.put(f"{P.PREFIX}fedcba9876543210/notes.txt", b"other")
    idx = P.index(bucket["st"].b)
    assert idx["0123456789abcdef"]["storyboard"] == {
        "object": f"{P.PREFIX}0123456789abcdef/storyboard_160x90_c10_s2_n150.jpg", "w": 160, "h": 90, "cols": 10,
        "step": 2.0, "count": 150}
    assert idx["fedcba9876543210"] == {}
    entry = {"sha256": "0123456789abcdef" + "0" * 48}
    assert P.for_entry(bucket["st"].b, entry, idx)["storyboard"]["count"] == 150
    assert P.for_entry(bucket["st"].b, {"sha256": "f" * 64}, idx) is None


def test_a_preview_is_made_from_the_render_its_version_recorded_never_a_later_one(bucket, monkeypatch):  # noqa: F811
    """Preview names are create-only and named by the content's sha256: a copy of a later render filed under an older
    version's name would stay wrong for good. ensure reads the render at the generation the version recorded and
    checks its sha256; a render replaced since is reported as not made."""
    st, fake = bucket["st"], bucket["fake"]
    seen = []

    def make(src, out):
        with open(src, "rb") as f:
            seen.append(f.read())
        os.makedirs(out, exist_ok=True)
        files = {P.PREVIEW: os.path.join(out, P.PREVIEW), "storyboard_160x90_c10_s1_n1.jpg": os.path.join(out, "s.jpg")}
        for path in files.values():
            with open(path, "wb") as f:
                f.write(seen[-1])
        return files
    monkeypatch.setattr(P, "make", make)
    v1 = st.record("films", KEY, 1)
    old = v1["renders"]["fake-story.mp4"]
    with open(os.path.join(bucket["folder"], "fake-story.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 a later render")
    st.push(bucket["folder"], "films", KEY, by="test")  # version 2 replaced the render object
    later = b"\0\0\0\x18ftypmp42 a later render"
    made, failed = P.ensure(st, "films", KEY, 1, log=lambda *a: None)
    assert "fake-story.mp4" in failed and later not in seen
    assert not any(n.startswith(P.folder(old["sha256"])) for n in fake.objects)
    # a record without a generation (older records): the sha256 check stops it all the same
    record = st.record
    monkeypatch.setattr(st, "record", lambda *a, **k: {**v1, "renders": {
        "fake-story.mp4": {k: v for k, v in old.items() if k != "generation"}}})
    assert P.ensure(st, "films", KEY, 1, log=lambda *a: None) == (0, ["fake-story.mp4"])
    assert not any(n.startswith(P.folder(old["sha256"])) for n in fake.objects)
    monkeypatch.setattr(st, "record", record)
    made, failed = P.ensure(st, "films", KEY, log=lambda *a: None)  # the latest version: its own render
    new = st.record("films", KEY)["renders"]["fake-story.mp4"]
    assert (made, failed) == (1, []) and seen[-1] == later == fake.objects[new["object"]]["data"]
    assert fake.objects[P.folder(new["sha256"]) + P.PREVIEW]["data"] == later
