"""The hosted studio over the bucket (STUDIO_STORE=gcs; paperwing/webapp/bucket.py), offline: films saved with
paperwing.store into tests/gcs_fake.py, the hosted handler on an ephemeral port, the fake GitHub for runs."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from paperwing import gcs, store as S
from paperwing.webapp import github as G
from paperwing.webapp import hosted as H
from tests.gcs_fake import STATIC_TOKEN, FakeGCS
from tests.test_webapp_hosted import KEY, FakeGitHub, NoRedirect, project_files

BUCKET = "proj-paperwing"
SA = "paperwing-store@proj.iam.gserviceaccount.com"
CFG = {"bucket": BUCKET, "serviceAccount": SA, "projectNumber": "1", "pool": "paperwing"}


def write_folder(root: str, files: dict, key: str) -> str:
    for path, data in files.items():
        if not path.startswith(key + "/"):
            continue
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb" if isinstance(data, bytes) else "w") as f:
            f.write(data)
    return os.path.join(root, key)


@pytest.fixture()
def bucket(tmp_path):
    fake = FakeGCS(BUCKET, SA)
    st = S.Store(gcs.Bucket(BUCKET, gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake), session=fake),
                 log=lambda *a: None)
    files = project_files(time.time() - 600)
    folder = write_folder(str(tmp_path), files, KEY)
    st.push(folder, "films", KEY, by="test")
    with open(os.path.join(folder, "media", "clip-2.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 a new take")
    st.push(folder, "experiments", "tortoise-try", by="test", base=st.record("films", KEY), note="new motion prompt")
    return {"fake": fake, "st": st, "folder": folder}


@pytest.fixture()
def studio(bucket, monkeypatch):
    for name in list(os.environ):
        if name.startswith(("STUDIO_", "VERCEL_")) or name in ("GITHUB_TOKEN", "GEMINI_API_KEY"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(H, "FAIL_DELAY", 0)
    servers = []

    def start(**env):
        env = {"STUDIO_REPO": "owner/storyvid", "STUDIO_PASSWORD": "edit-pass", "STUDIO_STORE": "gcs",
               "STUDIO_WORKFLOW_REF": "main", **env}
        s = H.Settings(env)
        app = H.HostedApp(s, G.GitHub(s.repo, s.branch, s.token, session=FakeGitHub()), store=bucket["st"])
        srv = H.make_server(app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        servers.append(srv)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        jar = {}

        def js(method, path, body=None, headers=None):
            data = json.dumps(body).encode() if body is not None else None
            h = {"Origin": base} if method in ("POST", "PATCH") else {}
            if data is not None:
                h["Content-Type"] = "application/json"
            if jar.get("c"):
                h["Cookie"] = jar["c"]
            h.update(headers or {})
            req = urllib.request.Request(base + path, data=data, method=method, headers=h)
            try:
                with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as r:
                    code, hd, raw = r.status, dict(r.headers), r.read()
            except urllib.error.HTTPError as e:
                code, hd, raw = e.code, dict(e.headers), e.read()
            if "Set-Cookie" in hd:
                jar["c"] = hd["Set-Cookie"].split(";")[0]
            return code, json.loads(raw.decode() or "null")

        return {"app": app, "json": js, "base": base,
                "login": lambda: js("POST", "/api/login", {"password": "edit-pass"})}

    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()


def signed(url: str, obj_prefix: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return (u.netloc == "storage.googleapis.com" and u.path.startswith(f"/{BUCKET}/{obj_prefix}")
            and "X-Goog-Signature=" in u.query)


def test_films_and_experiments_are_listed_and_media_comes_from_signed_links(studio, bucket):
    h = studio()
    h["login"]()
    code, state = h["json"]("GET", "/api/state")
    assert code == 200 and state["storage"] == "bucket" and state["assetsBranch"] == f"gs://{BUCKET}"
    by_key = {p["key"]: p for p in state["projects"]}
    assert set(by_key) == {KEY, "exp~tortoise-try"}
    assert by_key[KEY]["version"] == 1 and by_key["exp~tortoise-try"]["note"] == "new motion prompt"
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    assert code == 200 and d["commit"] == "v1" and d["storage"]["version"] == 1 and d["storage"]["area"] == "films"
    assert signed(d["media"]["media/kf-1.jpg"], f"films/{KEY}/media/kf-1.")
    assert signed(d["media"]["fake-story.mp4"], f"renders/films/{KEY}/fake-story.mp4")
    assert "response-content-disposition=attachment" in d["downloads"]["fake-story.mp4"]
    assert d["media"]["/src/assets/images/pilot_kuafu_collage_1795424786895.jpg"].startswith(
        "https://raw.githubusercontent.com/owner/storyvid/main/paperwing/pilot_assets/")
    assert d["derived"]["spend"]["total_usd"] == 3.25 and d["derived"]["film"]["state"] != "missing"
    code, e = h["json"]("GET", "/api/projects/exp~tortoise-try")
    assert code == 200 and e["storage"]["parent"] == {"area": "films", "film": KEY, "version": 1}
    assert signed(e["media"]["media/clip-2.mp4"], "experiments/tortoise-try/media/clip-2.")
    assert signed(e["media"]["media/clip-1.mp4"], f"films/{KEY}/media/clip-1.")  # unchanged: the film's own file
    assert h["json"]("GET", "/api/projects/exp~..%2Fx")[0] == 404
    code, ui = h["json"]("GET", "/api/ui/projects")  # Paperwing's gallery: official films only
    folders = [p["storyvidFolder"] for p in ui["projects"]]  # Paperwing's pilots (as it ships them), then the films
    assert code == 200 and folders[-1] == KEY and set(folders[:-1]) == {None}
    film = ui["projects"][-1]
    assert signed(film["scenes"][0]["keyframeImage"], f"films/{KEY}/media/kf-1.")
    sto = film["storyvidStorage"]  # the Storage panel that replaces Paperwing's Drive panel
    assert sto["where"] == "bucket" and sto["area"] == "films" and sto["film"] == KEY and sto["version"] == 1
    assert sto["historyUrl"] == f"/paperwing/#versions={KEY}" and sto["what"]
    assert [x["name"] for x in sto["films"]][:2] == ["fake-story.mp4", "fake-story.webm"]  # the story's own film first
    assert "response-content-disposition=attachment" in sto["films"][0]["url"] and sto["films"][0]["bytes"] > 0
    # Open: the story's folder in Cloud Console, as Drive's panel opened its Drive folder
    assert sto["console"].startswith(f"https://console.cloud.google.com/storage/browser/{BUCKET}/films/{KEY}?project=")


def test_an_edit_is_a_new_version_and_history_restores_it(studio, bucket):
    h = studio()
    assert h["json"]("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "project", "field": "title", "value": "Renamed"}]})[0] in (401, 403)
    h["login"]()
    code, d = h["json"]("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "project", "field": "title", "value": "Renamed"}]})
    assert code == 200 and d["changed"] == 1 and d["storage"]["version"] == 2 and d["project"]["title"] == "Renamed"
    rec = bucket["st"].record("films", KEY)
    assert rec["what"] == "studio edit: title" and rec["by"] == "studio"
    assert json.loads(rec["records"]["studio.json"])["edits"][-1]["field"] == "title"
    assert rec["files"] == bucket["st"].record("films", KEY, 1)["files"]  # no media touched
    code, hist = h["json"]("GET", f"/api/projects/{KEY}/history")
    assert code == 200 and [v["version"] for v in hist["versions"]] == [2, 1] and hist["current"] == 2
    assert h["json"]("POST", f"/api/projects/{KEY}/restore", {"version": 2})[0] == 400  # not an earlier one
    code, d = h["json"]("POST", f"/api/projects/{KEY}/restore", {"version": 1})
    assert code == 200 and d["version"] == 3 and d["project"]["title"] == "Fake Story"
    assert bucket["st"].history("films", KEY)[-1]["what"] == "restored version 1"


def test_a_stale_edit_is_retried_on_the_new_version(studio, bucket, monkeypatch):
    h = studio()
    h["login"]()
    app = h["app"]
    real = app.folder
    calls = []

    def folder(key, fresh=False):  # the first read is overtaken by another save before the edit lands
        f = real(key, fresh)
        if not calls:
            st = bucket["st"]
            latest = st.record("films", KEY)
            st.save("films", KEY, {k: latest[k] for k in ("records", "files", "renders")}, latest["version"], "a run")
        calls.append(key)
        return f
    monkeypatch.setattr(app, "folder", folder)
    code, d = h["json"]("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "project", "field": "title", "value": "Second try"}]})
    assert code == 200 and d["storage"]["version"] == 3 and len(calls) >= 2


def test_an_experiment_gets_a_verdict_and_is_promoted_into_its_film(studio, bucket):
    h = studio()
    h["login"]()
    code, d = h["json"]("POST", "/api/projects/exp~tortoise-try/mark", {"verdict": "pass", "note": "clip 2 fixed"})
    assert code == 200 and d["storage"]["verdict"] == "pass" and d["storage"]["note"] == "clip 2 fixed"
    assert h["json"]("POST", "/api/projects/exp~tortoise-try/mark", {"verdict": "great"})[0] == 400
    assert h["json"]("POST", f"/api/projects/{KEY}/promote", {})[0] == 400  # a film is not an experiment
    code, r = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})
    assert code == 200 and r == {"key": KEY, "version": 2, "promoted": "exp~tortoise-try"}
    film = bucket["st"].record("films", KEY)
    assert film["parent"] == {"area": "experiments", "film": "tortoise-try", "version": 2}
    assert film["files"]["media/clip-2.mp4"]["object"].startswith(f"films/{KEY}/media/clip-2.")
    assert bucket["fake"].objects[film["files"]["media/clip-2.mp4"]["object"]]["data"].endswith(b"a new take")
    code, r = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})  # again: nothing new
    assert code == 409 and "already films/" in r["error"] and bucket["st"].record("films", KEY)["version"] == 2


def test_folder_patterns_list_experiments_by_their_id_or_the_film_they_came_from(studio, bucket):
    st, folder = bucket["st"], bucket["folder"]
    st.push(folder, "experiments", "tortoise-try2", by="test", base=st.record("experiments", "tortoise-try"))
    st.push(folder, "experiments", "pw_tortoise_r3-run7", by="test")  # started new: listed by its own id
    st.push(folder, "films", "hybrid_step1", by="test")
    st.push(folder, "experiments", "hybrid-try", by="test", base=st.record("films", "hybrid_step1"))
    h = studio(STUDIO_FOLDERS="pw_*")
    h["login"]()
    keys = {p["key"] for p in h["json"]("GET", "/api/state")[1]["projects"]}
    assert keys == {KEY, "exp~tortoise-try", "exp~tortoise-try2", "exp~pw_tortoise_r3-run7"}
    assert h["json"]("GET", "/api/projects/exp~tortoise-try2")[0] == 200
    assert h["json"]("GET", "/api/projects/exp~hybrid-try")[0] == 404
    assert h["json"]("GET", "/api/projects/hybrid_step1")[0] == 404
    code, v = h["json"]("GET", f"/api/ui/versions?key={KEY}")  # the versions page draws the same experiments
    assert code == 200 and {e["key"] for e in v["experiments"]} == {"exp~tortoise-try", "exp~tortoise-try2"}


def test_edits_work_without_a_github_token_but_runs_need_one(studio):
    h = studio()
    h["login"]()
    code, state = h["json"]("GET", "/api/state")
    assert state["auth"]["canEdit"] is True and state["auth"]["canRun"] is False and state["canRun"] is False
    code, d = h["json"]("POST", f"/api/projects/{KEY}/run", {"manifest": f"paperwing/runs/{KEY}.json"})
    assert code == 403


def test_the_vercel_oidc_token_of_each_request_is_kept_for_the_bucket(studio, monkeypatch):
    token = gcs.VercelToken()
    monkeypatch.setattr(gcs, "VERCEL_TOKEN", token)
    h = studio()
    h["json"]("GET", "/api/state", headers={"x-vercel-oidc-token": "oidc-abc"})
    assert token() == "oidc-abc"


def test_store_errors_reach_the_page_as_http_errors(studio, bucket):
    h = studio()
    h["login"]()
    bucket["fake"].fail_next = [403] * 4
    code, d = h["json"]("GET", "/api/state")
    assert code == 403 and "Google Cloud Storage" in d["error"]


class Router:
    """The session of a StudioReader in tests: the studio over real HTTP, the signed links from the fake bucket."""

    def __init__(self, fake):
        import requests
        self.fake = fake
        self.http = requests.Session()
        self.http.trust_env = False  # no proxy for the local server

    def get(self, url, **kw):
        return self.http.get(url, **kw) if url.startswith("http://127.0.0.1") else self.fake.get(url, **kw)


def test_a_read_token_lets_a_machine_read_without_signing_in(studio):
    h = studio(STUDIO_VIEW_PASSWORD="view-pass", STUDIO_READ_TOKEN="read-token")
    assert h["json"]("GET", "/api/state")[0] == 401
    code, state = h["json"]("GET", "/api/state", headers={"Authorization": "Bearer read-token"})
    assert code == 200 and state["auth"]["canEdit"] is False and len(state["projects"]) == 2
    assert h["json"]("GET", "/api/state", headers={"Authorization": "Bearer view-pass"})[0] == 401  # the token only
    assert h["json"]("GET", "/api/state", headers={"Authorization": "Basic eDp5"})[0] == 401
    code, _ = h["json"]("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "project", "field": "title", "value": "X"}]}, headers={"Authorization": "Bearer read-token"})
    assert code in (401, 403)  # never edits


def test_a_film_is_pulled_and_verified_through_the_studio(studio, bucket, tmp_path):
    h = studio(STUDIO_VIEW_PASSWORD="view-pass", STUDIO_READ_TOKEN="read-token")
    base = h["base"]
    rd = S.StudioReader(base, token="read-token", session=Router(bucket["fake"]), log=lambda *a: None)
    assert rd.films("films") == [KEY] and rd.films("experiments") == ["tortoise-try"]
    assert [v["version"] for v in rd.history("films", KEY)] == [1]
    out = str(tmp_path / "pulled")
    rec = rd.pull("experiments", "tortoise-try", out, renders=True)
    assert rec["version"] == 1
    with open(os.path.join(out, "media", "clip-2.mp4"), "rb") as f:
        assert f.read().endswith(b"a new take")
    assert rd.verify("experiments", "tortoise-try", out, download=True) == []
    assert rd.record("films", "no-such-film") is None
    with pytest.raises(gcs.StoreError):
        rd.save("films", KEY, {}, 1, by="x")
    assert S.main(["--studio", base, "restore", f"films/{KEY}@1"]) == 2
    bad = S.StudioReader(base, token="wrong", session=Router(bucket["fake"]), log=lambda *a: None)
    with pytest.raises(gcs.StoreError) as e:
        bad.history("films", KEY)
    assert e.value.status == 401


# ---------------------------------------------------------------------------------------------- the studio (/studio/)
from tests.test_webapp_hosted import S1, S2  # noqa: E402


def retake_clip_2(bucket):
    """A second version of the film whose scene 2 clip was rendered again under the same file name."""
    with open(os.path.join(bucket["folder"], "media", "clip-2.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 take two")
    bucket["st"].push(bucket["folder"], "films", KEY, by="test")


def test_takes_are_found_in_the_versions_and_an_earlier_one_goes_back_in_the_film(studio, bucket):
    retake_clip_2(bucket)
    h = studio()
    h["login"]()
    code, t = h["json"]("GET", f"/api/projects/{KEY}/takes")
    assert code == 200 and t["version"] == 2
    clips = t["scenes"][S2]["clip"]
    assert [c["version"] for c in clips] == [1, 2] and clips[0]["id"] != clips[1]["id"]
    assert all(signed(c["url"], f"films/{KEY}/media/clip-2.") for c in clips) and "object" not in clips[0]
    assert len(t["scenes"][S1]["clip"]) == 1 and clips[0]["shown"]["motionPrompt"] == "Motion 2"
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    assert d["review"]["current"][S2]["clip"] == clips[1]["id"]
    assert d["review"]["counts"] == {"waiting": 2, "retake": 0, "approved": 0, "missing": 0, "scenes": 2}
    anon = studio()  # not signed in
    assert anon["json"]("POST", f"/api/projects/{KEY}/take", {"scene": S2, "kind": "clip", "take": clips[0]["id"]})[0] \
        in (401, 403)
    code, d = h["json"]("POST", f"/api/projects/{KEY}/take",
                        {"scene": S2, "kind": "clip", "take": clips[0]["id"], "approve": True})
    assert code == 200 and d["changed"] == 1 and d["storage"]["version"] == 3
    s2 = next(s for s in d["project"]["scenes"] if s["id"] == S2)
    assert s2["videoClipUrl"] == f"media/clip-2.take-{clips[0]['id'][:8]}.mp4"  # the name holds take two: both kept
    assert d["review"]["current"][S2]["clip"] == clips[0]["id"] and d["review"]["counts"]["approved"] == 1
    rec = bucket["st"].record("films", KEY)
    assert rec["files"][s2["videoClipUrl"]]["object"] == bucket["st"].record("films", KEY, 1)["files"][
        "media/clip-2.mp4"]["object"]
    assert rec["files"]["media/clip-2.mp4"]["sha256"][:12] == clips[1]["id"]  # take two is still there
    assert signed(d["media"][s2["videoClipUrl"]], f"films/{KEY}/media/clip-2.")
    edit = json.loads(rec["records"]["studio.json"])["edits"][-1]
    assert edit["field"] == "take:clip" and edit["new"]["take"] == clips[0]["id"] and edit["new"]["fromVersion"] == 1
    code, t = h["json"]("GET", f"/api/projects/{KEY}/takes")  # still two takes: the same content under another name
    assert [c["id"] for c in t["scenes"][S2]["clip"]] == [c["id"] for c in clips]
    code, again = h["json"]("POST", f"/api/projects/{KEY}/take", {"scene": S2, "kind": "clip", "take": clips[0]["id"]})
    assert code == 200 and again["changed"] == 0
    assert h["json"]("POST", f"/api/projects/{KEY}/take", {"scene": S2, "kind": "clip", "take": "nope"})[0] == 400


def test_reviews_are_objects_of_their_own_and_retakes_wait_for_the_run(studio, bucket):
    h = studio()
    assert h["json"]("GET", f"/api/projects/{KEY}")[0] == 401  # reading needs a sign-in too
    assert h["json"]("POST", f"/api/projects/{KEY}/review", {"scene": S1, "kind": "clip"})[0] in (401, 403)
    h["login"]()
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    cur = d["review"]["current"]
    body = {"scene": S1, "kind": "clip", "take": cur[S1]["clip"], "status": "retake", "note": "the hare drifts",
            "notes": [{"at": 0.97, "text": "ears grow"}, {"at": 0.35, "text": "fine here"}]}
    code, r = h["json"]("POST", f"/api/projects/{KEY}/review", body)
    assert code == 200 and r["review"]["status"] == "retake" and [n["at"] for n in r["review"]["notes"]] == [0.35, 0.97]
    assert r["counts"] == {"waiting": 1, "retake": 1, "approved": 0, "missing": 0, "scenes": 2}
    assert r["retakes"] == [{"scene": S1, "kind": "clip"}]
    code, r = h["json"]("POST", f"/api/projects/{KEY}/review", {"scene": S2, "kind": "keyframe",
                                                                 "take": cur[S2]["keyframe"], "status": "retake"})
    assert r["retakes"] == [{"scene": S1, "kind": "clip"}, {"scene": S2, "kind": "keyframe"},
                            {"scene": S2, "kind": "clip"}]  # a new keyframe needs a new clip
    code, r = h["json"]("POST", f"/api/projects/{KEY}/review", {"scene": S2, "kind": "keyframe",
                                                                 "take": cur[S2]["keyframe"], "status": "approved"})
    assert r["counts"]["approved"] == 0 and r["counts"]["waiting"] == 1  # scene 2's clip itself is still unreviewed
    assert bucket["st"].latest_number("films", KEY) == 1  # reviews make no versions
    names = [n for n in bucket["fake"].objects if n.startswith(f"films/{KEY}/reviews/")]
    assert len(names) == 3
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    key = f"{S1}|clip|{cur[S1]['clip']}"
    assert d["review"]["reviews"][key]["note"] == "the hare drifts" and d["review"]["reviews"][key]["notes"][1][
        "text"] == "ears grow"
    for bad in ({**body, "status": "maybe"}, {**body, "kind": "voice"}, {**body, "notes": [{"at": 2, "text": "x"}]},
                {**body, "note": "x" * 2001}):
        assert h["json"]("POST", f"/api/projects/{KEY}/review", bad)[0] == 400
    long = {**body, "notes": [{"at": i / 20, "text": "n" * 400} for i in range(20)]}  # too long for metadata
    code, r = h["json"]("POST", f"/api/projects/{KEY}/review", long)
    assert code == 200 and len(r["reviews"][key]["notes"]) == 20


def test_a_golden_master_is_a_frozen_copy_of_a_versions_render(studio, bucket):
    h = studio()
    h["login"]()
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    assert d["master"] is None
    assert h["json"]("POST", "/api/projects/exp~tortoise-try/publish", {})[0] == 400
    assert h["json"]("POST", f"/api/projects/{KEY}/publish", {"version": 9})[0] == 400
    code, r = h["json"]("POST", f"/api/projects/{KEY}/publish", {"note": "first cut"})
    assert code == 200 and r["published"] == 1
    m = r["master"]
    assert m["version"] == 1 and m["note"] == "first cut" and m["title"] == "Fake Story"
    assert [f["name"] for f in m["files"]][0] == "fake-story.mp4"
    assert signed(m["files"][0]["url"], f"films/{KEY}/masters/000001/fake-story.mp4")
    assert "response-content-disposition=attachment" in m["files"][0]["download"]
    objs = bucket["fake"].objects
    render = objs[f"renders/films/{KEY}/fake-story.mp4"]["data"]
    assert objs[f"films/{KEY}/masters/000001/fake-story.mp4"]["data"] == render
    # a later render replaces renders/...: the master keeps its copy, and the old version can no longer be published
    retake_clip_2(bucket)
    with open(os.path.join(bucket["folder"], "fake-story.webm"), "wb") as f:
        f.write(b"\x1aE\xdf\xa3 the new cut")
    bucket["st"].push(bucket["folder"], "films", KEY, by="test")
    code, err = h["json"]("POST", f"/api/projects/{KEY}/publish", {"version": 1})
    assert code == 400 and "replaced by a later render" in err["error"]
    assert objs[f"films/{KEY}/masters/000001/fake-story.webm"]["data"].startswith(b"\x1aE\xdf\xa3w")
    code, r = h["json"]("POST", f"/api/projects/{KEY}/publish", {})
    assert code == 200 and r["published"] == 2 and r["master"]["version"] == 3
    code, ms = h["json"]("GET", f"/api/projects/{KEY}/masters")
    assert [m["master"] for m in ms["masters"]] == [1, 2] and ms["masters"][0]["note"] == "first cut"
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    assert d["master"]["master"] == 2 and d["master"]["count"] == 2


def test_without_a_github_token_a_save_asks_the_bucket_whether_a_run_is_going(studio, bucket):
    """Over the bucket, edits need only the studio password (docs/VERCEL.md). Without GITHUB_TOKEN the app cannot ask
    GitHub whether a run of the film is going, so a save asks the bucket instead: a run's open checkpoint on the
    latest version, written within the workflow's time limit, holds it; otherwise it is saved."""
    st = bucket["st"]
    h = studio()  # no GITHUB_TOKEN
    js = h["json"]
    h["login"]()
    code, body = js("GET", "/api/ui/projects")
    film = next(p for p in body["projects"] if p["storyvidFolder"] == KEY)
    film["scenes"][0]["narrationText"] = "The hare naps."
    sv = film["storyvidStorage"]
    gen = js("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                      "project": film})[1]["draftGen"]
    link = "https://github.com/owner/storyvid/actions/runs/777"
    cp = {"format": 1, "kind": "checkpoint", "state": "open", "area": "films", "film": KEY, "base": 1,
          "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": "2 clips", "link": link}
    st.put_working(st.checkpoint_object("films", KEY), cp)
    code, err = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen})
    assert code == 409 and err["job"]["url"] == link, (code, err)
    code, err = js("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "project", "field": "title", "value": "Renamed"}]})
    assert code == 409 and "queued or running" in err["error"]
    assert st.latest_number("films", KEY) == 1
    # a checkpoint older than any run can be (the workflow stops runs after 3 hours) is a run that died
    st.put_working(st.checkpoint_object("films", KEY), {**cp, "saved": time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 4 * 3600))})
    code, out = js("POST", "/api/ui/commit", {"key": KEY, "draftGen": gen})
    assert code == 200 and out["version"] == 2, out
    gh = h["app"].gh.session
    assert not [c for c in gh.calls if c[1].endswith("/actions/workflows/assets.yml/runs")]  # GitHub was not asked


def test_a_publish_that_stopped_after_its_copies_never_lends_its_film_to_another_versions_master(bucket,
                                                                                                 monkeypatch):
    """masters/<n>/ left by a publish that stopped before its record (the function's time ran out) is not taken as
    the next master's film when it holds other bytes; copies name the generation the version recorded; and a record
    whose reply was lost is not published a second time."""
    from paperwing.webapp import review as R
    st, fake = bucket["st"], bucket["fake"]
    upload = st.b.upload

    def stopped(name, *a, **kw):
        if "/masters/" in name and name.endswith(".json"):
            raise gcs.StoreError(504, "the function ran out of time")
        return upload(name, *a, **kw)
    monkeypatch.setattr(st.b, "upload", stopped)
    with pytest.raises(gcs.StoreError):
        R.publish(st, KEY, 1, by="test")
    left = f"films/{KEY}/masters/000001/fake-story.mp4"
    assert left in fake.objects and R.masters(st, KEY) == []
    assert all(q.get("sourceGeneration") for src, dst, q in fake.copies if "/masters/" in dst)
    monkeypatch.setattr(st.b, "upload", upload)
    # the film is rendered again and saved as version 2; publishing it must give version 2's bytes
    with open(os.path.join(bucket["folder"], "fake-story.mp4"), "wb") as f:
        f.write(b"\0\0\0\x18ftypmp42 the new cut")
    v2 = st.push(bucket["folder"], "films", KEY, by="test")
    m = R.publish(st, KEY, v2, by="test")
    assert m["version"] == v2
    for name, e in m["renders"].items():
        assert fake.objects[e["object"]]["data"] == fake.objects[f"renders/films/{KEY}/{name}"]["data"], name
    assert m["renders"]["fake-story.mp4"]["object"] != left and fake.objects[left]["data"] != b"\0\0\0\x18ftypmp42 " \
                                                                                              b"the new cut"
    assert [x["master"] for x in R.masters(st, KEY)] == [m["master"]]

    # the record is written but its reply is lost, and the retry is refused as already there: still one master
    def lost(name, *a, **kw):
        upload(name, *a, **kw)
        if "/masters/" in name and name.endswith(".json"):
            raise gcs.PreconditionFailed("already there")
    monkeypatch.setattr(st.b, "upload", lost)
    again = R.publish(st, KEY, v2, by="test", note="second")
    assert [x["master"] for x in R.masters(st, KEY)] == [m["master"], again["master"]]
    assert again["master"] == m["master"] + 1


def test_the_library_lists_every_film_with_its_stages_spend_reviews_and_master(studio, bucket):
    h = studio()
    h["login"]()
    h["json"]("POST", f"/api/projects/{KEY}/publish", {})
    code, lib = h["json"]("GET", "/api/library")
    assert code == 200 and lib["storage"] == "bucket"
    by = {f["key"]: f for f in lib["films"]}
    film, exp = by[KEY], by["exp~tortoise-try"]
    assert film["area"] == "films" and film["master"]["master"] == 1 and film["master"]["version"] == 1
    assert film["stages"]["clips"]["done"] == 2 and film["spent"] == 3.25 and film["budget"] > 0
    assert film["reviews"]["waiting"] == 2 and film["running"] is None and signed(film["coverUrl"], f"films/{KEY}/")
    assert exp["area"] == "experiments" and exp["origin"] == KEY and "master" not in exp


def test_the_studios_run_clears_marked_retakes_first_and_sends_its_stages(studio, bucket):
    h = studio(GITHUB_TOKEN="tok")
    h["login"]()
    fake_gh = h["app"].gh.session
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    take = d["review"]["current"][S1]["clip"]
    h["json"]("POST", f"/api/projects/{KEY}/review", {"scene": S1, "kind": "clip", "take": take, "status": "retake"})
    code, plan = h["json"]("POST", f"/api/projects/{KEY}/plan", {"kind": "clips"})
    assert code == 200 and plan["kind"] == "clips" and plan["stages"] == ["videos"]
    assert plan["retakes"] == [{"scene": S1, "kind": "clip"}]
    assert any("1 Omni clip" in i for i in plan["estimate"]["items"]) and plan["estimate"]["usd"] > 0
    assert bucket["st"].latest_number("films", KEY) == 1  # the plan changes nothing
    assert h["json"]("POST", f"/api/projects/{KEY}/plan", {"kind": "everything"})[0] == 400
    code, job = h["json"]("POST", f"/api/projects/{KEY}/run", {"kind": "clips", "studio": True})
    assert code == 202
    assert fake_gh.dispatched[-1]["inputs"]["stages"] == "videos"
    rec = bucket["st"].record("films", KEY)
    assert rec["version"] == 2
    p = json.loads(rec["records"]["project.json"])
    s1 = next(s for s in p["scenes"] if s["id"] == S1)
    assert "videoClipUrl" not in s1 and s1["videoStatus"] == "idle"
    edit = json.loads(rec["records"]["studio.json"])["edits"][-1]
    assert edit["field"] == "clear:clip" and edit["retake"] is True
    code, d = h["json"]("GET", f"/api/projects/{KEY}")
    assert d["review"]["retakes"] == [] and d["derived"]["scenes"][0]["clip"]["state"] == "missing"
    code, t = h["json"]("GET", f"/api/projects/{KEY}/takes")  # the old take is still there to go back to
    assert [c["id"] for c in t["scenes"][S1]["clip"]] == [take]
    assert h["json"]("POST", f"/api/projects/{KEY}/run", {"studio": True})[0] == 409  # one run at a time


def test_once_a_film_has_clips_a_scene_without_one_waits_for_the_run_not_for_you():
    from paperwing.webapp import review as R
    project = {"scenes": [{"id": "a"}, {"id": "b"}, {"id": "c"}]}
    current = {"a": {"keyframe": "k1", "clip": "c1"}, "b": {"keyframe": "k2", "clip": None},
               "c": {"keyframe": "k3", "clip": None}}
    revs = {"a|clip|c1": {"status": "approved"}, "c|keyframe|k3": {"status": "retake"}}
    assert R.review_counts(project, current, revs) == {"waiting": 0, "retake": 1, "approved": 1, "missing": 1,
                                                       "scenes": 3}
    stills = {k: {"keyframe": v["keyframe"], "clip": None} for k, v in current.items()}  # before any clip: yours to look at
    assert R.review_counts(project, stills, revs) == {"waiting": 2, "retake": 1, "approved": 0, "missing": 0, "scenes": 3}


def test_a_run_with_nothing_to_pay_for_still_renders_a_stale_film(studio, bucket, monkeypatch):
    """manifest.run renders the film whenever every scene has a clip, so after the words change (or a take is
    swapped) the studio's Run has a free render to offer instead of "nothing to make"."""
    from paperwing.webapp import model
    h = studio(GITHUB_TOKEN="tok")
    h["login"]()
    code, plan = h["json"]("POST", f"/api/projects/{KEY}/plan", {"kind": "clips"})
    assert code == 200 and plan["clips"] == [2, 2] and plan["estimate"]["items"][0].startswith("nothing to make")
    monkeypatch.setattr(model, "TOLERANCE", 0.0)  # the fixture's render and the edit land within the same second
    code, d = h["json"]("PATCH", f"/api/projects/{KEY}", {"changes": [
        {"target": "scene", "id": S1, "field": "narrationText", "value": "A new first line."}]})
    assert code == 200 and d["derived"]["film"]["state"] == "outdated"
    code, plan = h["json"]("POST", f"/api/projects/{KEY}/plan", {"kind": "clips"})
    assert plan["estimate"]["items"][-1] == "the film rendered again from its clips (no paid calls)"
    assert not any(i.startswith("nothing to make") for i in plan["estimate"]["items"])
