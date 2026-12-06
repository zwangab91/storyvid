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
    assert code == 200 and [p["storyvidFolder"] for p in ui["projects"]] == [KEY]
    assert signed(ui["projects"][0]["scenes"][0]["keyframeImage"], f"films/{KEY}/media/kf-1.")
    sto = ui["projects"][0]["storyvidStorage"]  # the Storage panel that replaces Paperwing's Drive panel
    assert sto["where"] == "bucket" and sto["area"] == "films" and sto["film"] == KEY and sto["version"] == 1
    assert sto["historyUrl"] == f"/classic/#/{KEY}/history" and sto["what"]
    assert [x["name"] for x in sto["films"]][:2] == ["fake-story.mp4", "fake-story.webm"]  # the story's own film first
    assert "response-content-disposition=attachment" in sto["films"][0]["url"]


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
