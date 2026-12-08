"""The site's API (paperwing/webapp/hosted.py) over the bucket: sign-in, what it lists and serves, Promote, the
read-only routes for python -m paperwing.store --studio, the run check before a save, and how it is packaged for
Vercel. Paperwing's screens themselves: test_paperwing_ui.py and test_cloud_library.py."""
from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import time

import pytest

from paperwing import cloudrun as C
from paperwing import gcs, store as S
from paperwing.webapp import hosted as H
from tests.site_fixtures import BUCKET, KEY, bucket, save_change, signed, studio  # noqa: F401  (pytest fixtures)
from tests.test_cloudrun import CFG as RUN_CFG, FakeRun, Token

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def retitle(title):
    return lambda film: film.update(title=title)


# ---------------------------------------------------------------------------------------------- sign-in
def test_sign_in_cookie_and_rate_limit(studio):
    h = studio()
    code, err = h["login"]("wrong")
    assert code == 401 and "not right" in err["error"]
    code, hd, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"})
    cookie = hd["Set-Cookie"]
    assert code == 200 and cookie.startswith("pw_studio=edit.") and "HttpOnly" in cookie and "SameSite=Strict" in cookie
    assert "Max-Age=1209600" in cookie and "Secure" not in cookie  # loopback only: browsers keep Secure for https
    assert h["json"]("GET", "/api/ui/projects")[1]["readOnly"] is False
    # tampered or expired cookies are ignored
    value = h["jar"]["c"].split("=", 1)[1]
    role, exp, sig = value.split(".")
    for bad in (f"view.{exp}.{sig}", f"edit.{int(exp) + 1}.{sig}", f"edit.{exp}.{'0' * 64}",
                "pw_studio=" + h["app"].auth.token("edit", now=time.time() - H.SESSION_SECONDS - 5)):
        hdr = bad if bad.startswith("pw_studio=") else f"pw_studio={bad}"
        assert h["json"]("GET", "/api/ui/projects", headers={"Cookie": hdr}, cookie=False)[0] == 401
    # a new password (or secret) signs everyone out
    h2 = studio(STUDIO_PASSWORD="new-pass")
    assert h2["json"]("GET", "/api/ui/projects", headers={"Cookie": h["jar"]["c"]}, cookie=False)[0] == 401
    # on https the cookie is Secure
    code, hd, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"},
                            headers={"Host": "studio.example.com", "Origin": "https://studio.example.com"})
    assert code == 200 and "; Secure" in hd["Set-Cookie"]
    # sign out
    code, hd, _ = h["call"]("POST", "/api/logout", {})
    assert code == 200 and "Max-Age=0" in hd["Set-Cookie"]
    assert h["json"]("GET", "/api/ui/projects")[0] == 401
    # five failures from one client lock it out for a while, even with the right password; others still get in
    for _ in range(H.FAILS_PER_CLIENT):
        assert h["login"]("guess")[0] == 401
    code, hd, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"})
    assert code == 429 and int(hd["Retry-After"]) > 0
    code, _, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"}, headers={"X-Forwarded-For": "10.0.0.9"})
    assert code == 200


def test_read_only_without_a_password(studio, bucket):
    h = studio(STUDIO_PASSWORD="")
    code, ui = h["json"]("GET", "/api/ui/projects")
    assert code == 200 and ui["readOnly"] is True  # open to read: no password at all (local use)
    assert h["login"]("")[0] == 401 and h["login"]("anything")[0] == 401
    film = next(p for p in ui["projects"] if p["storyvidFolder"] == KEY)
    sv = film["storyvidStorage"]
    code, err = h["json"]("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                                   "project": film})
    assert code in (401, 403) and "STUDIO_PASSWORD is not set" in err["error"]
    assert h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})[0] in (401, 403)
    assert bucket["st"].latest_number("films", KEY) == 1


def test_view_password_protects_reading(studio, bucket):
    h = studio(STUDIO_VIEW_PASSWORD="view-pass")
    for path in ("/api/ui/projects", f"/api/ui/versions?key={KEY}", "/api/films", f"/api/projects/{KEY}/history"):
        code, err = h["json"]("GET", path)
        assert code == 401 and err["login"] is True, path
    assert h["json"]("POST", "/api/ui/plan", {})[0] == 401
    assert h["login"]("view-pass")[0] == 200
    code, ui = h["json"]("GET", "/api/ui/projects")
    assert code == 200 and ui["readOnly"] is True
    film = next(p for p in ui["projects"] if p["storyvidFolder"] == KEY)
    sv = film["storyvidStorage"]
    assert h["json"]("POST", "/api/ui/save", {"key": KEY, "base": sv["version"], "draftGen": sv["draftGen"],
                                              "project": film})[0] == 403
    assert h["login"]("edit-pass")[0] == 200  # the studio password opens both
    code, out = save_change(h, retitle("Renamed"))
    assert code == 200 and out["version"] == 2 and bucket["st"].record("films", KEY)["by"] == "studio"


def test_writes_only_from_this_site(studio, bucket):
    h = studio()
    h["login"]()
    for headers, why in (({"Content-Type": "text/plain"}, "send JSON"),
                         ({"Origin": "https://evil.example"}, "cross-origin"),
                         ({"Origin": ""}, "missing Origin"),
                         ({"Origin": "http://studio.example.com", "Host": "studio.example.com"}, "cross-origin"),
                         ({"Sec-Fetch-Site": "cross-site"}, "cross-site")):
        code, _, raw = h["call"]("POST", "/api/ui/discard", {"key": KEY}, headers=headers)
        assert code == 403 and why in json.loads(raw)["error"], headers
    code, _, _ = h["call"]("POST", "/api/login", {"password": "edit-pass"}, headers={"Origin": "https://evil.example"})
    assert code == 403
    assert h["call"]("OPTIONS", "/api/ui/save")[0] in (405, 501)  # a CORS preflight is never granted
    assert h["call"]("PATCH", f"/api/projects/{KEY}", {})[0] in (405, 501)  # no other way in
    assert bucket["st"].latest_number("films", KEY) == 1


def test_an_answer_given_before_the_body_is_read_keeps_the_connection_usable(studio):
    """A refusal or a 404 answered without reading the request body used to leave it on a kept-alive connection,
    where it was parsed as the next request (a 400 page instead of the autosave that followed a failed Generate)."""
    h = studio()
    h["login"]()
    host, port = h["base"].rsplit("/", 1)[1].split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    body = json.dumps({"scene": "x" * 5000})
    head = {"Content-Type": "application/json", "Origin": h["base"], "Cookie": h["jar"]["c"]}
    for path in ("/api/pipeline/keyframe", "/api/nowhere", "/api/logout", "/api/projects/nope/promote"):
        conn.request("POST", path, body, head)
        r = conn.getresponse()
        r.read()
        assert r.status in (200, 403, 404), (path, r.status)
        conn.request("GET", "/api/films", headers={"Cookie": h["jar"]["c"]})
        r = conn.getresponse()
        assert r.status in (200, 401) and json.loads(r.read())  # a real answer, not the body parsed as a request
    conn.close()


def test_a_read_token_lets_a_machine_read_without_signing_in(studio):
    h = studio(STUDIO_VIEW_PASSWORD="view-pass", STUDIO_READ_TOKEN="read-token")
    assert h["json"]("GET", "/api/films")[0] == 401
    code, got = h["json"]("GET", "/api/films", headers={"Authorization": "Bearer read-token"})
    assert code == 200 and got == {"films": [KEY]}
    assert h["json"]("GET", "/api/films", headers={"Authorization": "Bearer view-pass"})[0] == 401  # the token only
    assert h["json"]("GET", "/api/films", headers={"Authorization": "Basic eDp5"})[0] == 401
    code, _ = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {},
                        headers={"Authorization": "Bearer read-token"})
    assert code == 401  # never writes


def test_the_vercel_oidc_token_of_each_request_is_kept_for_the_bucket(studio, monkeypatch):
    token = gcs.VercelToken()
    monkeypatch.setattr(gcs, "VERCEL_TOKEN", token)
    h = studio()
    h["json"]("GET", "/api/films", headers={"x-vercel-oidc-token": "oidc-abc"})
    assert token() == "oidc-abc"


# ---------------------------------------------------------------------------------------------- what it serves
def test_films_and_experiments_are_listed_and_media_comes_from_signed_links(studio, bucket):
    h = studio()
    h["login"]()
    assert h["json"]("GET", "/api/films")[1] == {"films": [KEY]}
    assert h["json"]("GET", "/api/films?area=experiments")[1] == {"films": ["tortoise-try"]}
    assert h["json"]("GET", "/api/films?area=nowhere")[0] == 400
    code, ui = h["json"]("GET", "/api/ui/projects")  # Paperwing's Library: official films only
    folders = [p["storyvidFolder"] for p in ui["projects"]]  # Paperwing's pilots (as it ships them), then the films
    assert code == 200 and folders[-1] == KEY and set(folders[:-1]) == {None}
    film = ui["projects"][-1]
    assert signed(film["scenes"][0]["keyframeImage"], f"films/{KEY}/media/kf-1.")
    assert film["referenceSheetImage"].startswith(
        "https://raw.githubusercontent.com/owner/storyvid/main/paperwing/pilot_assets/")  # Paperwing's pilot art
    sto = film["storyvidStorage"]  # the Google Cloud panel that replaces Paperwing's Drive panel
    assert sto["where"] == "bucket" and sto["area"] == "films" and sto["film"] == KEY and sto["version"] == 1
    assert sto["historyUrl"] == f"/paperwing/#versions={KEY}" and sto["what"]
    assert [x["name"] for x in sto["films"]][:2] == ["fake-story.mp4", "fake-story.webm"]  # the story's own film first
    assert "response-content-disposition=attachment" in sto["films"][0]["url"] and sto["films"][0]["bytes"] > 0
    assert sto["console"].startswith(f"https://console.cloud.google.com/storage/browser/{BUCKET}/films/{KEY}?project=")
    code, e = h["json"]("GET", "/api/ui/project?key=exp~tortoise-try")  # an experiment opens read-only
    clips = [s["videoClipUrl"] for s in e["project"]["scenes"]]
    assert code == 200 and signed(clips[1], "experiments/tortoise-try/media/clip-2.")
    assert signed(clips[0], f"films/{KEY}/media/clip-1.")  # unchanged: the film's own file
    assert h["json"]("GET", "/api/ui/project?key=exp~..%2Fx")[0] == 404
    assert h["json"]("GET", "/api/projects/nope/history")[0] == 404


def test_paperwings_generate_and_export_calls_are_refused_for_now(studio, bucket):
    h = studio()
    h["login"]()
    for path in ("/api/pipeline/keyframe", "/api/archive/save", "/api/export/mp4/start"):
        code, err = h["json"]("POST", path, {"x": 1})
        assert code == 403 and "Cloud Run" in err["error"], path
    assert h["json"]("GET", "/api/archive/list")[1] == {"archives": []}  # no Drive here
    assert h["json"]("GET", "/api/archive/cast-library")[1] == {"entries": []}
    assert bucket["st"].latest_number("films", KEY) == 1


def test_an_experiment_is_promoted_into_its_film(studio, bucket):
    h = studio()
    assert h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})[0] == 401
    h["login"]("edit-pass")
    assert h["json"]("POST", f"/api/projects/{KEY}/promote", {})[0] == 400  # a film is not an experiment
    code, r = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})
    assert code == 200 and r == {"key": KEY, "version": 2, "promoted": "exp~tortoise-try"}
    film = bucket["st"].record("films", KEY)
    assert film["parent"] == {"area": "experiments", "film": "tortoise-try", "version": 1}
    assert film["files"]["media/clip-2.mp4"]["object"].startswith(f"films/{KEY}/media/clip-2.")
    assert bucket["fake"].objects[film["files"]["media/clip-2.mp4"]["object"]]["data"].endswith(b"a new take")
    code, r = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})  # again: nothing new
    assert code == 409 and "already films/" in r["error"] and bucket["st"].record("films", KEY)["version"] == 2
    code, hist = h["json"]("GET", f"/api/projects/{KEY}/history")
    assert code == 200 and [v["version"] for v in hist["versions"]] == [2, 1] and hist["current"] == 2


def test_folder_patterns_list_experiments_by_their_id_or_the_film_they_came_from(studio, bucket):
    st, folder = bucket["st"], bucket["folder"]
    st.push(folder, "experiments", "tortoise-try2", by="test", base=st.record("experiments", "tortoise-try"))
    st.push(folder, "experiments", "pw_tortoise_r3-run7", by="test")  # started new: listed by its own id
    st.push(folder, "films", "other_film", by="test")
    st.push(folder, "experiments", "other-try", by="test", base=st.record("films", "other_film"))
    h = studio(STUDIO_FOLDERS="pw_*")
    h["login"]()
    assert h["json"]("GET", "/api/films")[1] == {"films": [KEY]}
    assert h["json"]("GET", "/api/films?area=experiments")[1] == {
        "films": ["pw_tortoise_r3-run7", "tortoise-try", "tortoise-try2"]}
    assert h["json"]("GET", "/api/ui/project?key=exp~tortoise-try2")[0] == 200
    assert h["json"]("GET", "/api/ui/project?key=exp~other-try")[0] == 404
    assert h["json"]("GET", "/api/ui/project?key=other_film")[0] == 404
    code, v = h["json"]("GET", f"/api/ui/versions?key={KEY}")  # the versions page draws the same experiments
    assert code == 200 and {e["key"] for e in v["experiments"]} == {"exp~tortoise-try", "exp~tortoise-try2"}


def test_store_errors_reach_the_page_as_http_errors(studio, bucket):
    h = studio()
    h["login"]()
    bucket["fake"].fail_next = [403] * 4
    code, d = h["json"]("GET", "/api/films")
    assert code == 403 and "Google Cloud Storage" in d["error"]


class Router:
    """The session of a StudioReader in tests: the site over real HTTP, the signed links from the fake bucket."""

    def __init__(self, fake):
        import requests
        self.fake = fake
        self.http = requests.Session()
        self.http.trust_env = False  # no proxy for the local server

    def get(self, url, **kw):
        return self.http.get(url, **kw) if url.startswith("http://127.0.0.1") else self.fake.get(url, **kw)


def test_a_film_is_pulled_and_verified_through_the_site(studio, bucket, tmp_path):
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


# ---------------------------------------------------------------------------------------------- runs
def test_a_save_waits_while_a_cloud_run_run_of_the_film_is_going(studio, bucket):
    run = FakeRun()
    cloud = C.CloudRun(RUN_CFG, creds=Token(), session=run)
    h = studio(cloud=cloud)
    h["login"]()
    film = {"MANIFEST": f"paperwing/runs/{KEY}.json", "AREA": "films", "DRY_RUN": "false"}
    run.add("r-dry", {**film, "DRY_RUN": "true"}, started="2026-12-07T09:40:00Z")  # a dry run saves nothing
    run.add("r-other", {**film, "MANIFEST": "paperwing/runs/pw_red_r3.json"}, running=1)  # another film's
    run.add("r-exp", {**film, "AREA": "experiments", "EXPERIMENT": "t-try"}, running=1)  # an experiment's
    run.add("r-done", film, started="2026-12-07T09:00:00Z", finished="2026-12-07T09:20:00Z", succeeded=1)
    assert h["app"].run_before_save(KEY) is None
    run.add("r-going", film, started="2026-12-07T09:50:00Z", running=1)
    code, err = save_change(h, retitle("Renamed"))
    assert code == 409 and "A run of this film is going" in err["error"]
    assert err["job"]["id"] == "cr-r-going" and err["job"]["status"] == "running" and "r-going" in err["job"]["url"]
    code, err = h["json"]("POST", "/api/projects/exp~tortoise-try/promote", {})
    assert code == 409 and err["job"]["key"] == KEY
    assert bucket["st"].latest_number("films", KEY) == 1
    run.executions[0].update(completionTime="2026-12-07T10:30:00Z", succeededCount=1)  # it finished
    h["app"]._cloud_runs = None
    code, out = h["json"]("POST", "/api/ui/commit", {"key": KEY, "draftGen": h["json"](
        "GET", f"/api/ui/project?key={KEY}")[1]["project"]["storyvidStorage"]["draftGen"]})
    assert code == 200 and out["version"] == 2
    # before the owner had set Cloud Run up (refused), a save is not held up by it
    run.refuse = 403
    h["app"]._cloud_runs = None
    assert h["app"].run_before_save(KEY) is None


def test_a_save_asks_the_bucket_whether_a_run_started_some_other_way_is_going(studio, bucket):
    """A run's open checkpoint on the film's latest version, written within the job's time limit, holds a save even
    when Cloud Run does not list the run; an older one is a run that died."""
    st = bucket["st"]
    h = studio()
    h["login"]()
    link = "https://console.cloud.google.com/run/jobs/executions/details/us-east1/paperwing-run-x/tasks?project=p"
    cp = {"format": 1, "kind": "checkpoint", "state": "open", "area": "films", "film": KEY, "base": 1,
          "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": "2 clips", "link": link}
    st.put_working(st.checkpoint_object("films", KEY), cp)
    code, err = save_change(h, retitle("Renamed"))
    assert code == 409 and err["job"]["url"] == link, (code, err)
    assert st.latest_number("films", KEY) == 1
    st.put_working(st.checkpoint_object("films", KEY), {**cp, "saved": time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 4 * 3600))})
    code, out = save_change(h, retitle("Renamed"))
    assert code == 200 and out["version"] == 2, out


# ---------------------------------------------------------------------------------------------- local server, packaging
def test_the_local_server_serves_the_pages_with_the_site_headers(studio, monkeypatch, tmp_path):
    h = studio()
    monkeypatch.setattr(H, "UI_DIST", str(tmp_path))
    assert h["call"]("GET", "/")[1]["Location"] == "/paperwing/"
    code, _, raw = h["call"]("GET", "/paperwing/")
    assert code == 404 and b"build_site.sh" in raw  # not built yet
    (tmp_path / "paperwing" / "assets").mkdir(parents=True)
    (tmp_path / "paperwing" / "index.html").write_text("<div id=root></div>")
    (tmp_path / "paperwing" / "assets" / "index-abc.js").write_text("console.log(1)")
    assert h["call"]("GET", "/paperwing")[1]["Location"] == "/paperwing/"
    code, hd, raw = h["call"]("GET", "/paperwing/")
    assert code == 200 and raw == b"<div id=root></div>"
    assert hd["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in hd["Content-Security-Policy"]
    code, hd, raw = h["call"]("GET", "/paperwing/assets/index-abc.js")
    assert code == 200 and raw == b"console.log(1)" and hd["Content-Type"].startswith("text/javascript")
    assert h["call"]("GET", "/paperwing/assets/../../../etc/passwd")[0] == 404 and h["call"]("GET", "/nope.js")[0] == 404
    assert h["call"]("GET", "/studio/")[0] == h["call"]("GET", "/classic/")[0] == 404  # retired, gone
    # Vercel's rewrite form: /api/studio?__p=<path>
    h["login"]()
    assert h["json"]("GET", "/api/studio?__p=films")[1] == {"films": [KEY]}


def test_the_function_imports_without_the_heavy_dependencies():
    """The Vercel function bundles api/requirements.txt (requests) only: numpy, skia, opencv and the TTS engines must
    not be needed to import it."""
    code = r"""
import importlib.abc, importlib.util, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split('.')[0] in ('numpy', 'scipy', 'skia', 'cv2', 'PIL', 'soundfile', 'kokoro_onnx', 'sherpa_onnx',
                                  'onnxruntime'):
            raise ImportError('blocked: ' + name)
sys.meta_path.insert(0, Block())
spec = importlib.util.spec_from_file_location('vc_studio', sys.argv[1])
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
from http.server import BaseHTTPRequestHandler
assert issubclass(mod.handler, BaseHTTPRequestHandler) and not hasattr(mod, 'app')
print('ok')
"""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "api", "studio.py")], capture_output=True,
                         text=True, cwd=ROOT, env=env, timeout=60)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr
    with open(os.path.join(ROOT, "api", "requirements.txt"), encoding="utf-8") as f:
        assert [ln.split(">")[0].strip() for ln in f if ln.strip() and not ln.startswith("#")] == ["requests"]
    with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as f:
        vc = json.load(f)
    assert vc["outputDirectory"] == "paperwing/ui/dist" and vc["buildCommand"] == "bash scripts/build_site.sh"
    assert "paperwing/ui/**" in vc["functions"]["api/studio.py"]["excludeFiles"]  # node_modules stay out
    assert {r["source"]: r["destination"] for r in vc["rewrites"]} == {"/api/(.*)": "/api/studio?__p=$1"}
    moves = {r["source"]: (r["destination"], r["permanent"]) for r in vc["redirects"]}
    assert moves == {"/": ("/paperwing/", False), "/paperwing": ("/paperwing/", False)}  # one site, one front door
