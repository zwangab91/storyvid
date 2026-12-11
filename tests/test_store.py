"""The bucket client (paperwing.gcs) and the film store (paperwing.store), against tests/gcs_fake.py: no network."""
from __future__ import annotations

import json
import os
import threading
import time

import pytest

from paperwing import gcs, store as S
from tests.gcs_fake import SA_TOKEN, STATIC_TOKEN, FakeGCS

CFG = {"project": "proj", "projectNumber": "123456", "bucket": "proj-paperwing", "location": "us-east1",
       "serviceAccount": "paperwing-store@proj.iam.gserviceaccount.com", "pool": "paperwing",
       "githubProvider": "github", "vercelProvider": "vercel"}


@pytest.fixture
def fake():
    return FakeGCS(CFG["bucket"], CFG["serviceAccount"])


@pytest.fixture
def st(fake):
    creds = gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake)
    return S.Store(gcs.Bucket(CFG["bucket"], creds, session=fake), log=lambda *a: None)


def project(clips: int = 2, beats: int = 3, title: str = "Kuafu") -> dict:
    return {"id": "custom-1", "title": title, "slug": "kuafu", "language": "en",
            "scenes": [{"id": f"s{i}", "videoClipUrl": f"media/video-{i}.mp4" if i <= clips else None}
                       for i in range(1, beats + 1)]}


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)


def film_folder(root, clips=2, spent=1.25):
    write(f"{root}/project.json", json.dumps(project(clips), indent=1))
    write(f"{root}/spend.json", json.dumps({"total_usd": spent, "calls": [{"usd": spent}]}))
    for i in range(1, clips + 1):
        write(f"{root}/media/video-{i}.mp4", f"clip {i}".encode() * 100)
    write(f"{root}/media/sheet-kuafu.jpg", b"\xff\xd8sheet")
    write(f"{root}/kuafu.mp4", b"film-render")
    write(f"{root}/project.json.bak", "old")  # scratch: never saved
    write(f"{root}/media/.DS_Store", b"x")
    return root


# ---------------------------------------------------------------------------------------------- client
def test_github_actions_credentials_exchange_the_oidc_token_once(fake):
    env = {"ACTIONS_ID_TOKEN_REQUEST_URL": "https://oidc.github.test/token?api-version=2.0",
           "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "gh-request-token"}
    creds = gcs.credentials_from_env(CFG, env, session=fake)
    assert creds.access_token() == SA_TOKEN
    assert creds.access_token() == SA_TOKEN  # cached: one exchange
    assert fake.oidc_audiences == [
        "https://iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/paperwing/providers/github"]
    assert fake.sts_subjects == ["github-jwt"]
    sts = [u for m, u in fake.calls if "sts.googleapis.com" in u]
    assert len(sts) == 1


def test_vercel_credentials_use_the_newest_request_token(fake):
    token = gcs.VercelToken()
    creds = gcs.Credentials(CFG, subject_token=token, provider="vercel", session=fake)
    with pytest.raises(gcs.StoreError):
        creds.access_token()
    token.offer("vercel-jwt-1")
    assert creds.access_token() == SA_TOKEN
    assert fake.sts_subjects == ["vercel-jwt-1"]
    assert creds.provider_name().endswith("/workloadIdentityPools/paperwing/providers/vercel")


def test_no_credentials_is_a_clear_error():
    with pytest.raises(gcs.StoreError, match="PAPERWING_GCS_TOKEN"):
        gcs.credentials_from_env(CFG, {}, vercel=False)


def test_signed_links_follow_google_v4_and_are_stable_for_six_hours(fake):
    creds = gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake)
    b = gcs.Bucket(CFG["bucket"], creds, session=fake)
    t = 1796342400
    a = b.signed_url("films/x/media/a b.1a2b3c4d.mp4", now=t + 10)
    assert a == b.signed_url("films/x/media/a b.1a2b3c4d.mp4", now=t + 6 * 3600 - 1)  # cached, same link
    assert len([u for m, u in fake.calls if "signBlob" in u]) == 1
    assert a.startswith("https://storage.googleapis.com/proj-paperwing/films/x/media/a%20b.1a2b3c4d.mp4?")
    assert "X-Goog-Algorithm=GOOG4-RSA-SHA256" in a and "X-Goog-Expires=43200" in a
    assert "X-Goog-Date=20261204T000000Z" in a
    assert b.signed_url("films/x/media/a b.1a2b3c4d.mp4", now=t + 6 * 3600) != a
    # The string signed is Google's canonical form (checked once against google-cloud-storage's own signer).
    seen = []
    gcs.sign_url("bkt", "o/n.mp4", "sa@p.iam.gserviceaccount.com", lambda d: seen.append(d) or b"\x01", t, 60)
    lines = seen[0].decode().split("\n")
    assert lines[:3] == ["GOOG4-RSA-SHA256", "20261204T000000Z", "20261204/auto/storage/goog4_request"]


def test_transient_failures_are_retried_and_preconditions_reported(fake, monkeypatch):
    monkeypatch.setattr(gcs.time, "sleep", lambda s: None)
    creds = gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake)
    b = gcs.Bucket(CFG["bucket"], creds, session=fake)
    fake.fail_next = [503, 429]
    b.upload("films/x/a.txt", b"one")
    assert b.read("films/x/a.txt") == b"one"
    with pytest.raises(gcs.PreconditionFailed):
        b.upload("films/x/a.txt", b"two")
    assert b.read("films/x/a.txt") == b"one"
    assert b.meta("films/x/none") is None


class LostReply:
    """The fake bucket, but the next upload that `match`es lands and its reply is lost (a 503 after the write, as a
    timeout or a dropped connection looks to the client), so the client retries it."""

    def __init__(self, fake, match):
        self.fake, self.match, self.armed = fake, match, False

    def request(self, method, url, **kw):
        r = self.fake.request(method, url, **kw)
        if self.armed and "/upload/" in url and self.match((kw.get("params") or {}).get("name", "")) and \
                r.status_code == 200:
            self.armed = False
            return type(r)(503, {"error": {"message": "backend error"}})
        return r

    def get(self, url, **kw):
        return self.fake.get(url, **kw)


def test_a_save_whose_reply_was_lost_is_not_a_conflict_or_a_second_version(fake, tmp_path, monkeypatch):
    monkeypatch.setattr(gcs.time, "sleep", lambda s: None)
    lossy = LostReply(fake, lambda name: "/versions/" in name or name.startswith("renders/drafts/"))
    st = S.Store(gcs.Bucket(CFG["bucket"], gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=lossy),
                            session=lossy), log=lambda *a: None)
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    rec = st.record("films", "f")
    same = {k: rec[k] for k in ("records", "files", "renders")}
    lossy.armed = True  # a studio Save Version: that number or nothing
    assert st.save("films", "f", dict(same), 1, by="studio", what="exact", exact=True) == 2
    lossy.armed = True  # a run's push: on top of whatever is latest
    write(f"{src}/media/video-3.mp4", b"clip three")
    assert st.push(src, "films", "f", by="run") == 3
    assert [h["version"] for h in st.history("films", "f")] == [1, 2, 3]
    # a draft written over the generation it read
    name = st.draft_object("films", "f")
    g1 = st.put_working(name, {"state": "open", "base": 3, "what": "scene 1: words"}, "0")
    lossy.armed = True
    g2 = st.put_working(name, {"state": "open", "base": 3, "what": "scene 1: words, picture prompt"}, g1)
    assert g2 != g1 and st.working(name) == ({"state": "open", "base": 3, "what": "scene 1: words, picture prompt"},
                                             g2)
    # someone else's write is still a conflict
    with pytest.raises(gcs.PreconditionFailed):
        st.put_working(name, {"state": "open", "base": 3, "what": "another window"}, g1)
    with pytest.raises(S.Conflict):
        st.save("films", "f", dict(same), 1, by="studio", what="stale", exact=True)


def test_on_vercel_one_stalled_storage_call_cannot_use_up_the_functions_time(fake):
    b = gcs.open_bucket(CFG, env={"VERCEL": "1"}, session=fake)
    assert b.timeout <= 15 and b.timeout * b.retries < 40
    b = gcs.open_bucket(CFG, env={"PAPERWING_GCS_TOKEN": "t"}, session=fake)
    assert b.timeout == 60 and b.retries == 3  # GitHub Actions and local use: large media, no 60 s limit


# ---------------------------------------------------------------------------------------------- store
def test_push_saves_a_version_with_content_named_media_and_pull_restores_the_folder(st, fake, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    n = st.push(src, "films", "pw_kuafu_r3", by="test")
    assert n == 1
    rec = st.record("films", "pw_kuafu_r3")
    assert set(rec["records"]) == {"project.json", "spend.json"}
    assert set(rec["files"]) == {"media/video-1.mp4", "media/video-2.mp4", "media/sheet-kuafu.jpg"}
    obj = rec["files"]["media/video-1.mp4"]["object"]
    assert obj.startswith("films/pw_kuafu_r3/media/video-1.") and obj.endswith(".mp4") and len(obj.split(".")[-2]) == 8
    assert rec["renders"]["kuafu.mp4"]["object"] == "renders/films/pw_kuafu_r3/kuafu.mp4"
    assert not any(".bak" in n or "DS_Store" in n for n in fake.objects)
    # a content-named file never changes: its links may be cached as long as they live; the render is replaced
    assert fake.objects[obj]["cacheControl"] == f"private, max-age={gcs.LINK_EXPIRES}, immutable"
    assert not fake.objects["renders/films/pw_kuafu_r3/kuafu.mp4"].get("cacheControl")
    h = st.history("films", "pw_kuafu_r3")
    assert [x["version"] for x in h] == [1]
    assert h[0]["usd"] == 1.25 and h[0]["beats"] == 3 and h[0]["clips"] == 2 and h[0]["by"] == "test"
    assert h[0]["what"] == "2 clips, 1 new file; rendered kuafu.mp4; $1.25 spent"  # the files by what they are

    dst = str(tmp_path / "dst")
    st.pull("films", "pw_kuafu_r3", dst)
    assert not os.path.exists(f"{dst}/kuafu.mp4")  # renders only when asked
    assert open(f"{dst}/media/video-2.mp4", "rb").read() == open(f"{src}/media/video-2.mp4", "rb").read()
    assert open(f"{dst}/project.json").read() == open(f"{src}/project.json").read()
    assert os.path.getmtime(f"{dst}/media/video-1.mp4") == pytest.approx(os.path.getmtime(f"{src}/media/video-1.mp4"))
    st.pull("films", "pw_kuafu_r3", dst, renders=True)
    assert st.verify("films", "pw_kuafu_r3", dst, download=True) == []
    assert st.films() == ["pw_kuafu_r3"]


def test_nothing_new_saves_nothing_and_a_re_render_adds_a_file_without_overwriting(st, fake, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    assert st.push(src, "films", "f", by="t") is None
    before = set(fake.objects)
    write(f"{src}/media/video-2.mp4", b"a better clip")
    assert st.push(src, "films", "f", by="t") == 2
    new = set(fake.objects) - before
    assert len([n for n in new if "/media/video-2." in n]) == 1
    v1, v2 = st.record("films", "f", 1), st.record("films", "f", 2)
    assert v1["files"]["media/video-2.mp4"]["object"] != v2["files"]["media/video-2.mp4"]["object"]
    assert v1["files"]["media/video-1.mp4"] == v2["files"]["media/video-1.mp4"]
    old = str(tmp_path / "old")
    st.pull("films", "f", old, version=1)
    assert open(f"{old}/media/video-2.mp4", "rb").read() == b"clip 2" * 100
    assert v2["parent"] == {"area": "films", "film": "f", "version": 1}


def test_a_studio_edit_on_a_stale_version_is_refused(st, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    rec = st.record("films", "f")
    rec2 = {k: rec[k] for k in ("records", "files", "renders")}
    st.save("films", "f", dict(rec2), 1, "studio edit", exact=True)
    with pytest.raises(S.Conflict):
        st.save("films", "f", dict(rec2), 1, "studio edit", exact=True)
    assert st.save("films", "f", dict(rec2), 1, "a run") == 3  # a run's own save goes on top


def test_restore_brings_back_an_old_version_but_keeps_the_spend(st, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    write(f"{src}/project.json", json.dumps(project(title="Changed")))
    write(f"{src}/spend.json", json.dumps({"total_usd": 3.0, "calls": []}))
    st.push(src, "films", "f", by="t")
    n = st.restore("films", "f", 1, by="owner")
    rec = st.record("films", "f", n)
    assert n == 3 and rec["restoredFrom"] == 1 and rec["what"] == "restored version 1"
    assert json.loads(rec["records"]["project.json"])["title"] == "Kuafu"
    assert json.loads(rec["records"]["spend.json"])["total_usd"] == 3.0


def test_set_story_saves_the_film_again_with_only_its_story_text_changed(st, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    before = st.record("films", "f")
    story = tmp_path / "kuafu_zh.txt"
    story.write_text("\n远古的时候，北方住着一个巨人。\n", encoding="utf-8")
    assert S.main(["story", "films/f", str(story), "--by", "Claude"], store=st) == 0
    rec = st.record("films", "f")
    assert rec["version"] == 2 and rec["by"] == "Claude" and rec["what"] == f"story text from {story}"
    p = json.loads(rec["records"]["project.json"])
    assert p["sourceText"] == "远古的时候，北方住着一个巨人。"
    assert {k: v for k, v in p.items() if k not in ("sourceText", "updatedAt")} == \
        json.loads(before["records"]["project.json"])
    assert rec["files"] == before["files"] and rec["renders"] == before["renders"]
    assert rec["records"]["spend.json"] == before["records"]["spend.json"]
    assert st.set_story("films", "f", "远古的时候，北方住着一个巨人。", "Claude") == 2  # the same text: no new version

    st.put_working(st.draft_object("films", "f"), {"state": "open", "base": 2, "what": "scene 1: words"}, "0")
    with pytest.raises(S.Conflict, match="unsaved changes"):
        st.set_story("films", "f", "another text", "Claude")
    assert st.latest_number("films", "f") == 2


def test_an_experiment_starts_from_a_film_reuses_its_files_and_is_promoted_by_copying(st, fake, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    work = str(tmp_path / "work")
    base = st.pull("films", "f", work)
    uploads = len(fake.storage_calls("POST"))
    write(f"{work}/media/video-1.mp4", b"new animation prompt")
    write(f"{work}/kuafu.mp4", b"experiment render")
    n = st.push(work, "experiments", "f-anim-1", by="t", base=base, note="shorter animation prompts")
    assert n == 1
    rec = st.record("experiments", "f-anim-1")
    assert rec["parent"] == {"area": "films", "film": "f", "version": 1}
    assert rec["files"]["media/video-2.mp4"]["object"].startswith("films/f/")  # unchanged: not uploaded again
    assert rec["files"]["media/video-1.mp4"]["object"].startswith("experiments/f-anim-1/")
    assert rec["renders"]["kuafu.mp4"]["object"] == "renders/experiments/f-anim-1/kuafu.mp4"
    assert len(fake.storage_calls("POST")) - uploads == 3  # one clip, one render, one version
    assert st.history("experiments", "f-anim-1")[0]["note"] == "shorter animation prompts"

    st.mark("experiments", "f-anim-1", "owner", verdict="pass")
    assert st.history("experiments", "f-anim-1")[-1]["verdict"] == "pass"
    m = st.transfer("experiments", "f-anim-1", "films", "f", by="owner")
    film = st.record("films", "f", m)
    assert m == 2 and film["parent"] == {"area": "experiments", "film": "f-anim-1", "version": 2}
    assert all(e["object"].startswith("films/f/") for e in film["files"].values())
    # the experiment's render goes beside the film's own, which version 1 records: nothing is overwritten
    e = film["renders"]["kuafu.mp4"]
    assert e["object"] == f"renders/films/f/kuafu.{e['sha256'][:8]}.mp4"
    assert fake.objects[e["object"]]["data"] == b"experiment render"
    assert fake.objects["renders/films/f/kuafu.mp4"]["data"] == b"film-render"
    assert all(q.get("sourceGeneration") for src, dst, q in fake.copies if src.startswith("renders/"))
    assert "experiments/f-anim-1/media/" in film["what"] or film["what"].startswith("promoted from experiments/f-anim-1")
    with pytest.raises(S.Conflict):
        st.transfer("films", "f", "experiments", "f-anim-1", by="t", new_only=True)
    check = str(tmp_path / "check")
    st.pull("films", "f", check, renders=True)
    assert open(f"{check}/media/video-1.mp4", "rb").read() == b"new animation prompt"


def test_a_fresh_experiment_is_a_branch_of_the_film_but_holds_only_what_its_run_made(st, tmp_path):
    """from=new:films/<id>: started from scratch (a timing test), still drawn under the film it branches from."""
    st.push(film_folder(str(tmp_path / "src")), "films", "f", by="t")
    run = str(tmp_path / "run")  # nothing pulled: the run makes everything again
    write(f"{run}/project.json", json.dumps(project(clips=0)))
    write(f"{run}/media/video-7.mp4", b"made by the fresh run")
    write(f"{run}/spend.json", json.dumps({"total_usd": 0.75, "calls": []}))
    stop = threading.Event()
    base = S.link_only(st.record("films", "f"))
    t = threading.Thread(target=lambda: st.watch(run, "experiments", "f-par", stop, interval=0.02, base=base))
    t.start()
    try:
        deadline = time.time() + 5
        while "media/video-7.mp4" not in (st.checkpoint("experiments", "f-par") or {}).get("files", {}) and \
                time.time() < deadline:
            time.sleep(0.02)
    finally:
        stop.set()
        t.join(5)
    cp = st.checkpoint("experiments", "f-par")
    assert cp["fresh"] and cp["parent"] == {"area": "films", "film": "f", "version": 1}
    assert set(cp["files"]) == {"media/video-7.mp4"}  # none of the film's files carried in
    # the runner "dies"; the next run resumes the checkpoint and its push (no --base) keeps it fresh
    nxt = str(tmp_path / "next")
    assert S.main(["resume", "experiments/f-par", nxt], store=st) == 0
    assert st.push(nxt, "experiments", "f-par", by="t", note="parallel 3") == 1
    rec = st.record("experiments", "f-par")
    assert rec["parent"] == {"area": "films", "film": "f", "version": 1} and "fresh" not in rec
    assert set(rec["files"]) == {"media/video-7.mp4"} and rec["renders"] == {}
    assert S.usd_of(rec) == 0.75 and "kuafu.mp4" not in rec["renders"]
    # the CLI: --base with --fresh links without carrying files; without it, the film's files come along
    other = str(tmp_path / "other")
    write(f"{other}/project.json", json.dumps(project(clips=0)))
    assert S.main(["push", other, "experiments/f-cli", "--base", "films/f@1", "--fresh"], store=st) == 0
    rec = st.record("experiments", "f-cli")
    assert rec["parent"]["film"] == "f" and set(rec["files"]) == set()
    assert S.main(["push", other, "experiments/f-carry", "--base", "films/f@1"], store=st) == 0
    assert "media/video-1.mp4" in st.record("experiments", "f-carry")["files"]


def test_an_experiment_is_not_promoted_twice_even_after_a_verdict_but_new_work_is(st, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    work = str(tmp_path / "work")
    base = st.pull("films", "f", work)
    write(f"{work}/media/video-1.mp4", b"try one")
    st.push(work, "experiments", "f-try", by="t", base=base)
    assert st.already_promoted("f-try", "f") is None
    assert st.promote("f-try", "f", by="owner") == 2
    with pytest.raises(S.Conflict, match="already films/f@2"):  # a copy of version 2 would add nothing
        st.promote("f-try", "f", by="owner")
    st.mark("experiments", "f-try", "owner", verdict="pass", note="better")  # same files, a new experiment version
    assert st.already_promoted("f-try", "f") == 2
    with pytest.raises(S.Conflict):
        st.promote("f-try", "f", by="owner")
    st.restore("films", "f", 1, by="owner")  # the film moved on (version 3): going back to the try is a restore
    with pytest.raises(S.Conflict, match="continue from version 2"):
        st.promote("f-try", "f", by="owner")
    write(f"{work}/media/video-1.mp4", b"try two")  # new work in the experiment: promotable again
    st.push(work, "experiments", "f-try", by="t")
    assert st.already_promoted("f-try", "f") is None
    assert st.promote("f-try", "f", by="owner") == 4
    assert S.main(["promote", "experiments/f-try", "films/f"], store=st) == 2  # the CLI refuses it too


def test_a_promotion_that_is_not_saved_leaves_the_films_render_as_its_versions_record_it(st, fake, tmp_path,
                                                                                         monkeypatch):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    film_render = st.record("films", "f")["renders"]["kuafu.mp4"]
    work = str(tmp_path / "work")
    base = st.pull("films", "f", work)
    write(f"{work}/kuafu.mp4", b"experiment render")
    st.push(work, "experiments", "f-try", by="t", base=base)

    def refused(*a, **kw):  # e.g. someone saved first, or the function's time ran out before the version
        raise S.Conflict("saved by someone else")
    monkeypatch.setattr(st, "save", refused)
    with pytest.raises(S.Conflict):
        st.promote("f-try", "f", by="owner")
    obj = fake.objects[film_render["object"]]
    assert obj["data"] == b"film-render" and obj["generation"] == film_render["generation"]
    monkeypatch.undo()
    check = str(tmp_path / "check")
    st.pull("films", "f", check, renders=True)  # the film's latest version still has its rendered film
    assert open(f"{check}/kuafu.mp4", "rb").read() == b"film-render"
    # a render the version recorded that was replaced since is left out of a copy, never copied as another film
    fake.put("renders/experiments/f-try/kuafu.mp4", b"a later render")
    assert st.copy_into(st.record("experiments", "f-try"), "films", "g")["renders"] == {}


def test_a_replaced_render_is_reported_gone_when_an_old_version_is_pulled(st, tmp_path):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")
    write(f"{src}/kuafu.mp4", b"render two")
    st.push(src, "films", "f", by="t")
    old = str(tmp_path / "old")
    st.pull("films", "f", old, version=1, renders=True)
    assert not os.path.exists(f"{old}/kuafu.mp4")
    assert os.path.exists(f"{old}/media/video-1.mp4")


def test_the_watcher_keeps_one_checkpoint_and_the_run_ends_as_one_version(st, tmp_path):
    root = str(tmp_path / "run")
    write(f"{root}/project.json", json.dumps(project(clips=0)))
    stop = threading.Event()
    saved = []
    cp_name = st.checkpoint_object("films", "w")
    t = threading.Thread(target=lambda: saved.append(
        st.watch(root, "films", "w", stop, interval=0.05, project_every=3600)))
    t.start()
    try:
        time.sleep(0.3)
        assert st.checkpoint("films", "w") is None  # only the project changed, and project_every has not passed
        write(f"{root}/media/video-1.mp4", b"clip")
        write(f"{root}/spend.json", json.dumps({"total_usd": 0.5, "calls": []}))
        deadline = time.time() + 5
        while not st.checkpoint("films", "w") and time.time() < deadline:
            time.sleep(0.02)
        cp = st.checkpoint("films", "w")
        assert cp and S.usd_of(cp) == 0.5 and cp["base"] == 0 and cp["state"] == "open"
        assert "media/video-1.mp4" in cp["files"]  # uploaded as it landed
        write(f"{root}/media/video-2.mp4", b"clip two")
        deadline = time.time() + 5
        while "media/video-2.mp4" not in (st.checkpoint("films", "w") or {}).get("files", {}) and \
                time.time() < deadline:
            time.sleep(0.02)
        write(f"{root}/kuafu.webm", b"render in progress")  # renders wait for the final push
    finally:
        stop.set()
        t.join(5)
    assert saved and saved[0] >= 2
    assert st.history("films", "w") == []  # checkpoints are not versions
    assert "kuafu.webm" not in st.checkpoint("films", "w")["renders"]
    uploads = len([c for c in st.b.session.storage_calls("POST") if "/upload/" in c])
    assert st.push(root, "films", "w", by="final") == 1  # the run's end: one version
    rec = st.record("films", "w")
    assert {"media/video-1.mp4", "media/video-2.mp4"} <= set(rec["files"]) and "kuafu.webm" in rec["renders"]
    assert "state" not in rec and "kind" not in rec
    media_uploads = [c for c in st.b.session.storage_calls("POST")[uploads:] if "/media/" in c]
    assert media_uploads == []  # the checkpoint's uploads were reused
    assert st.checkpoint("films", "w") is None  # closed
    closed, _ = st.working(cp_name)
    assert closed["state"] == "saved" and closed["savedAs"] == 1


def watch_until(st, root, done, film="f"):
    stop = threading.Event()
    t = threading.Thread(target=lambda: st.watch(root, "films", film, stop, interval=0.02))
    t.start()
    try:
        deadline = time.time() + 5
        while not (st.checkpoint("films", film) and done(st.checkpoint("films", film))) and time.time() < deadline:
            time.sleep(0.02)
    finally:
        stop.set()
        t.join(5)


def test_a_run_that_died_before_saving_resumes_from_its_checkpoint(st, tmp_path, capsys):
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")  # version 1
    run = str(tmp_path / "run")
    st.pull("films", "f", run)
    write(f"{run}/media/video-9.mp4", b"paid in the run that died")
    write(f"{run}/spend.json", json.dumps({"total_usd": 3.25, "calls": []}))
    watch_until(st, run, lambda cp: "media/video-9.mp4" in cp["files"])  # then the runner "dies": no final push
    assert st.latest_number("films", "f") == 1 and st.checkpoint("films", "f")["base"] == 1
    nxt = str(tmp_path / "next")
    assert S.main(["resume", "films/f", nxt], store=st) == 0
    assert open(f"{nxt}/media/video-9.mp4", "rb").read() == b"paid in the run that died"
    assert S.usd_of({"records": {"spend.json": open(f"{nxt}/spend.json").read()}}) == 3.25
    assert st.push(nxt, "films", "f", by="t") == 2
    assert S.main(["resume", "films/f", str(tmp_path / "again")], store=st) == 1  # nothing left to resume
    # a push on top of an open checkpoint takes its files into that version and closes it
    write(f"{nxt}/media/video-10.mp4", b"x")
    watch_until(st, nxt, lambda cp: "media/video-10.mp4" in cp["files"])
    assert st.checkpoint("films", "f")["base"] == 2
    st.push(src, "films", "f", by="someone else")
    assert st.checkpoint("films", "f") is None and "media/video-10.mp4" in st.record("films", "f")["files"]


def test_a_dead_runs_checkpoint_is_carried_onto_a_version_the_studio_saved_after_it(st, tmp_path):
    """The run died after paying for a clip; then the studio saved version 2 (a new title, scene 1's words). The next
    run still gets the clip, the money spent and the studio's change, and its version keeps all three."""
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")  # version 1
    run = str(tmp_path / "run")
    st.pull("films", "f", run)
    p = project()
    p["scenes"][2]["videoClipUrl"] = "media/video-3.mp4"
    write(f"{run}/project.json", json.dumps(p, indent=1))
    write(f"{run}/media/video-3.mp4", b"paid in the run that died")
    write(f"{run}/spend.json", json.dumps({"total_usd": 4.25, "calls": [
        {"usd": 1.25}, {"model": "veo", "purpose": "clip s3", "usd": 3.0}]}))
    watch_until(st, run, lambda cp: "media/video-3.mp4" in cp["files"])  # then the runner dies: no final push
    rec = st.record("films", "f")  # the studio saves version 2 on top of version 1
    q = json.loads(rec["records"]["project.json"])
    q["title"] = "Kuafu Chases the Sun"
    q["scenes"][0]["narrationText"] = "He ran."
    st.save("films", "f", {**{k: rec[k] for k in ("files", "renders")},
                           "records": {**rec["records"], "project.json": json.dumps(q)}}, 1, by="studio",
            what="title; scene 1: words", exact=True)
    cp = st.checkpoint("films", "f")
    assert cp and cp["base"] == 2 and cp["carriedFrom"] == 1
    nxt = str(tmp_path / "next")
    assert S.main(["resume", "films/f", nxt], store=st) == 0
    assert open(f"{nxt}/media/video-3.mp4", "rb").read() == b"paid in the run that died"
    got = json.load(open(f"{nxt}/project.json"))
    assert got["title"] == "Kuafu Chases the Sun" and got["scenes"][0]["narrationText"] == "He ran."
    assert got["scenes"][2]["videoClipUrl"] == "media/video-3.mp4"
    spend = json.load(open(f"{nxt}/spend.json"))
    assert spend["total_usd"] == 4.25 and len(spend["calls"]) == 2
    assert st.push(nxt, "films", "f", by="t") == 3
    v3 = st.record("films", "f")
    p3 = json.loads(v3["records"]["project.json"])
    assert p3["title"] == "Kuafu Chases the Sun" and p3["scenes"][2]["videoClipUrl"] == "media/video-3.mp4"
    assert "media/video-3.mp4" in v3["files"] and S.usd_of(v3) == 4.25
    assert st.checkpoint("films", "f") is None  # closed by the save


def test_a_three_way_merge_keeps_both_sides_and_the_latest_wins_a_clash():
    base = {"title": "A", "scenes": [{"id": "s1", "text": "x", "clip": None}, {"id": "s2", "text": "y"}]}
    latest = {"title": "B", "scenes": [{"id": "s1", "text": "x2", "clip": None}, {"id": "s2", "text": "y"}]}
    mine = {"title": "A", "scenes": [{"id": "s1", "text": "x", "clip": "c1"}, {"id": "s2", "text": "y3"}], "n": 1}
    assert S.merge3(base, latest, mine) == {
        "title": "B", "scenes": [{"id": "s1", "text": "x2", "clip": "c1"}, {"id": "s2", "text": "y3"}], "n": 1}
    assert S.merge3({"t": 1}, {"t": 2}, {"t": 3}) == {"t": 2}  # both changed it: the latest version's
    re_cut = {"scenes": [{"id": "s9"}]}  # the run rebuilt the storyboard and the studio did not touch the scenes
    assert S.merge3(base, {**base, "title": "B"}, {**base, **re_cut})["scenes"] == re_cut["scenes"]
    assert S.merge3(base, latest, {**base, **re_cut})["scenes"] == latest["scenes"]  # both did: the latest


SAFETY = ("400 : Unable to show the generated video. The video was filtered out because it violated Google's "
          "[Generative AI Prohibited Use policy](https://policies.google.com/terms/generative-ai/use-policy). Try "
          "rephrasing the prompt.")


def test_a_runs_version_says_what_it_made_and_what_failed(st, tmp_path):
    """pw_jingwei_r3's run: scene 3's clip was refused by the safety filter, and its version said only "project
    updated". The note now counts what the run made by what it is, and names each failure in plain words."""
    src = film_folder(str(tmp_path / "src"))
    st.push(src, "films", "f", by="t")  # version 1
    run = str(tmp_path / "run")
    st.pull("films", "f", run)
    p = project(clips=2, beats=4)
    p["scenes"][0]["keyframeImage"] = "media/keyframe-1.png"
    p["scenes"][2].update({"videoStatus": "error", "videoError": SAFETY})
    p["scenes"][3].update({"videoStatus": "error", "videoError": "Keyframe illustration failed before video render.",
                           "keyframeStatus": "error", "keyframeError": "400 : Interpolation duration 12 seconds "
                                                                       "exceeds maximum duration 10 seconds"})
    p["characters"] = [{"id": "c1", "name": "Jingwei", "referenceSheetImage": "media/sheet-jingwei.png"}]
    p["musicCues"] = {"heroic-warm": {"audio": "media/music-heroic-warm.wav", "status": "ready"}}
    write(f"{run}/project.json", json.dumps(p, indent=1))
    for rel in ("media/keyframe-1.png", "media/sheet-jingwei.png", "media/music-heroic-warm.wav", "media/notes.txt"):
        write(f"{run}/{rel}", rel.encode())
    write(f"{run}/spend.json", json.dumps({"total_usd": 2.0, "calls": [{"usd": 1.25}, {"usd": 0.75}]}))
    assert st.push(run, "films", "f", by="run") == 2
    what = st.record("films", "f")["what"]
    assert what == ("1 keyframe, 1 cast sheet, 1 music cue, 1 new file; $0.75 spent; "
                    "scene 3 clip failed: refused by the safety filter; "
                    "scene 4 keyframe failed: the clip was too long for the model; "
                    "scene 4 clip failed: no keyframe to start from"), what
    # a run that only changed the project says what changed, in words; a failure it did not cause is not repeated
    p["scenes"][1]["motionPrompt"] = "The bird circles."
    p["castLocked"] = True
    write(f"{run}/project.json", json.dumps(p, indent=1))
    assert st.push(run, "films", "f", by="run") == 3
    assert st.record("films", "f")["what"] == "scene 2: motion prompt; cast locked"


def test_project_fields_and_errors_read_as_words():
    assert S.field_name("motionPrompt") == "motion prompt" and S.field_name("videoClipUrl") == "clip"
    assert S.field_name("keyframePromptOverride") == "keyframe prompt override"  # not in the table: split
    assert S.field_name("clear:clip") == "clip cleared" and S.field_name("take:keyframe") == "earlier keyframe put back"
    assert S.field_name("styleProfile.palette") == "style palette"
    assert S.describe_project({"scenes": [{"id": "s1"}], "sourceText": "a"},
                              {"scenes": [{"id": "s1", "videoStatus": "error", "videoError": "x"}],
                               "sourceText": "b"}) == "scene 1: clip; story"
    assert S.plain_error(SAFETY) == "refused by the safety filter"
    assert S.plain_error("429 RESOURCE_EXHAUSTED: quota") == "too many requests (rate limited)"
    assert S.plain_error("Image model did not return an illustration frame.") == \
        "Image model did not return an illustration frame"
    assert len(S.plain_error("x" * 300)) == 80


def test_a_working_copy_is_replaced_only_from_the_generation_it_was_read_at(st):
    name = st.draft_object("films", "f")
    assert st.working(name) == (None, "0")
    g1 = st.put_working(name, {"state": "open", "base": 1, "what": "scene 1: words"}, "0")
    with pytest.raises(gcs.PreconditionFailed):
        st.put_working(name, {"state": "open", "base": 1}, "0")  # someone made one meanwhile
    g2 = st.put_working(name, {"state": "open", "base": 1, "what": "scene 2: words"}, g1)
    with pytest.raises(gcs.PreconditionFailed):
        st.put_working(name, {"state": "saved"}, g1)  # a stale writer
    rec, gen = st.working(name)
    assert gen == g2 and rec["what"] == "scene 2: words"
    assert st.drafts()["f"]["state"] == "open" and st.drafts()["f"]["base"] == 1
    assert st.films() == []  # a draft is not a film


def test_ids_and_paths_are_checked():
    assert S.parse_ref("films/pw_kuafu_r3@4") == ("films", "pw_kuafu_r3", 4)
    assert S.parse_ref("pw_kuafu_r3") == ("films", "pw_kuafu_r3", None)
    for bad in ("films/../x", "secret/x", "films/a/b", "films/x@v2", "films/"):
        with pytest.raises(gcs.StoreError):
            S.parse_ref(bad)
    for bad in ("../x", "/etc/passwd", "media/../../x"):
        with pytest.raises(gcs.StoreError):
            S.safe_rel(bad)
    assert S.content_object("films/f", "media/a.b.mp4", "1a2b3c4d99") == "films/f/media/a.b.1a2b3c4d.mp4"
    assert S.skipped("project.json.tmp") and S.skipped("media/x.mp4.part-1a2b") and not S.skipped("media/x.mp4")


def test_an_archive_is_written_once_kept_as_it_is_and_read_back_checked(st, fake, tmp_path):
    src = tmp_path / "rec"
    write(src / "index.html", b"<html>record</html>")
    write(src / "clips" / "a.mp4", b"clip a")
    write(src / ".DS_Store", b"junk")
    r = st.archive(str(src), "calibration/kuafu-2026-12", "Claude")
    assert r["files"] == 2 and sorted(r["saved"]) == ["clips/a.mp4", "index.html"] and r["kept"] == []
    obj = fake.objects["archive/calibration/kuafu-2026-12/clips/a.mp4"]
    assert obj["data"] == b"clip a" and obj["metadata"]["sha256"] == S.sha256_file(str(src / "clips" / "a.mp4"))
    assert "archive/calibration/kuafu-2026-12/.DS_Store" not in fake.objects
    # Again with one file more: the rest stay as they are.
    write(src / "clips" / "b.mp4", b"clip b")
    gen = obj["generation"]
    r = st.archive(str(src), "calibration/kuafu-2026-12", "Claude")
    assert r["saved"] == ["clips/b.mp4"] and len(r["kept"]) == 2
    assert fake.objects["archive/calibration/kuafu-2026-12/clips/a.mp4"]["generation"] == gen
    # A changed file is refused, never written over; the archive keeps the first bytes.
    write(src / "index.html", b"<html>changed</html>")
    with pytest.raises(S.StoreError, match="differ from the archive"):
        st.archive(str(src), "calibration/kuafu-2026-12", "Claude")
    assert fake.objects["archive/calibration/kuafu-2026-12/index.html"]["data"] == b"<html>record</html>"
    # Read back, every sha256 checked.
    out = tmp_path / "out"
    assert st.unarchive("calibration/kuafu-2026-12", str(out)) == 3
    assert (out / "clips" / "b.mp4").read_bytes() == b"clip b"
    fake.objects["archive/calibration/kuafu-2026-12/clips/b.mp4"]["data"] = b"rot"
    with pytest.raises(S.StoreError, match="sha256"):
        st.unarchive("calibration/kuafu-2026-12", str(tmp_path / "out2"))
    for bad in ("../films/x", "Films", "a//b", ""):
        with pytest.raises(S.StoreError, match="not an archive name"):
            st.archive(str(src), bad, "Claude")
    with pytest.raises(S.NotFound):
        st.unarchive("nothing-here", str(tmp_path / "out3"))
