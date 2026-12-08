"""Film runs on Cloud Run, offline: the inputs a run accepts (paperwing.cloudrun), the Admin API calls that start and
list runs (a fake Cloud Run), the job program that loads, runs and saves a film (paperwing.job, against
tests/gcs_fake.py with a stand-in for python -m paperwing make), the metadata-server sign-in, and the studio's run API."""
from __future__ import annotations

import json
import os
import sys
import textwrap
import time
import urllib.parse

import pytest

from paperwing import cloudrun as C
from paperwing import gcs, job as J, store as S
from tests.gcs_fake import STATIC_TOKEN, FakeGCS, Response

CFG = {"project": "proj", "projectNumber": "123456", "bucket": "proj-paperwing", "location": "us-east1",
       "serviceAccount": "paperwing-store@proj.iam.gserviceaccount.com", "pool": "paperwing",
       "cloudRun": {"region": "us-east1", "job": "paperwing-run", "registry": "us-east1-docker.pkg.dev/proj/paperwing",
                    "secret": "gemini-api-key", "runServiceAccount": "paperwing-run@proj.iam.gserviceaccount.com",
                    "deployServiceAccount": "paperwing-deploy@proj.iam.gserviceaccount.com"}}
JOB = "projects/proj/locations/us-east1/jobs/paperwing-run"


class Token:
    def access_token(self):
        return "tok"


class FakeRun:
    """run.googleapis.com/v2 (jobs:run, executions list/get/cancel) and logging.googleapis.com/v2/entries:list."""

    def __init__(self):
        self.executions: list[dict] = []  # newest first, as Cloud Run lists them
        self.calls: list[tuple] = []
        self.logs: dict[str, list[str]] = {}
        self.refuse: int | None = None

    def add(self, name, env, created="2026-12-07T10:00:00Z", started=None, finished=None, succeeded=0, failed=0,
            cancelled=0, running=0):
        e = {"name": f"{JOB}/executions/{name}", "createTime": created, "taskCount": 1,
             "template": {"containers": [{"image": "img", "env": [{"name": k, "value": v} for k, v in env.items()]
                                          + [{"name": "GEMINI_API_KEY", "valueSource": {"secretKeyRef": {}}}]}]},
             "succeededCount": succeeded, "failedCount": failed, "cancelledCount": cancelled,
             "runningCount": running, "logUri": f"https://console/logs/{name}"}
        if started:
            e["startTime"] = started
        if finished:
            e["completionTime"] = finished
        if failed:
            e["conditions"] = [{"type": "Completed", "state": "CONDITION_FAILED", "message": "Task failed: exit 1"}]
        self.executions.insert(0, e)
        return e

    def request(self, method, url, headers=None, timeout=None, json=None, params=None, data=None):
        self.calls.append((method, url, json, params))
        assert headers["Authorization"] == "Bearer tok"
        if self.refuse:
            return Response(self.refuse, {"error": {"message": "Permission denied on resource"}})
        u = urllib.parse.urlsplit(url)
        path = u.path
        if u.netloc == "run.googleapis.com" and method == "POST" and path == f"/v2/{JOB}:run":
            name = f"paperwing-run-{len(self.executions) + 1:05d}"
            env = {v["name"]: v["value"] for v in json["overrides"]["containerOverrides"][0]["env"]}
            e = self.add(name, env, created="2026-12-07T11:00:00Z")
            meta = {k: v for k, v in e.items() if k not in ("startTime", "completionTime")}
            meta["@type"] = "type.googleapis.com/google.cloud.run.v2.Execution"
            return Response(200, {"name": f"projects/proj/locations/us-east1/operations/op-{name}", "metadata": meta})
        if u.netloc == "run.googleapis.com" and method == "GET" and path == f"/v2/{JOB}/executions":
            size, start = int(params["pageSize"]), int(params.get("pageToken") or 0)
            page = self.executions[start:start + size]
            b = {"executions": page}
            if start + size < len(self.executions):
                b["nextPageToken"] = str(start + size)
            return Response(200, b)
        if u.netloc == "run.googleapis.com" and path.startswith(f"/v2/{JOB}/executions/"):
            name = path.rsplit("/", 1)[-1]
            cancel = name.endswith(":cancel")
            name = name.split(":")[0]
            e = next((e for e in self.executions if e["name"].endswith("/" + name)), None)
            if not e:
                return Response(404, {"error": {"message": "not found"}})
            if cancel:
                e.update(completionTime="2026-12-07T11:30:00Z", cancelledCount=1)
            return Response(200, e)
        if u.netloc == "logging.googleapis.com" and path == "/v2/entries:list":
            name = json["filter"].rsplit('"', 2)[-2]
            lines = self.logs.get(name, [])
            entries = [{"textPayload": t} for t in reversed(lines)][:json["pageSize"]]  # newest first
            return Response(200, {"entries": entries})
        return Response(404, {"error": {"message": f"no route {method} {url}"}})


@pytest.fixture
def run():
    return FakeRun()


@pytest.fixture
def cloud(run):
    return C.CloudRun(CFG, creds=Token(), session=run)


# ---------------------------------------------------------------------------------------------- inputs
def test_inputs_are_checked_as_the_workflow_checks_them():
    ok = C.check_inputs({"MANIFEST": "paperwing/runs/pw_red_r3.json", "PAPERWING_STAGES": "videos, music",
                         "DRY_RUN": True})
    assert ok == {"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "films", "EXPERIMENT": "", "FROM": "",
                  "NOTE": "", "PAPERWING_STAGES": "videos music", "DRY_RUN": "true", "NEW": "false"}
    assert C.target_of(ok) == ("films", "pw_red_r3")
    exp = C.check_inputs({"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "experiments",
                          "EXPERIMENT": "red-try", "FROM": "films/pw_red_r3@4"})
    assert C.target_of(exp) == ("experiments", "red-try")
    for bad in ({"MANIFEST": "hybrid/assets/x.json"}, {"MANIFEST": "paperwing/runs/../store.json"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "drafts"},
                {"MANIFEST": "paperwing/runs/a.json", "EXPERIMENT": "x"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "EXPERIMENT": "../x"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "FROM": "gs://elsewhere"},
                {"MANIFEST": "paperwing/runs/a.json", "FROM": "new"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_STAGES": "render"}):
        with pytest.raises(ValueError):
            C.check_inputs(bad)


def test_the_films_workflow_inputs_become_a_runs_inputs():
    env = {"MANIFEST": "paperwing/runs/pw_red_r3.json", "DRY_RUN": "true", "AREA": "films", "FROM": "new",
           "STAGES": "videos", "EXPERIMENT": "", "NOTE": ""}
    run = C.check_inputs(C.workflow_inputs(env))  # from=new on a film: the film is new
    assert (run["NEW"], run["FROM"], run["PAPERWING_STAGES"], run["DRY_RUN"]) == ("true", "", "videos", "true")
    run = C.check_inputs(C.workflow_inputs({**env, "AREA": "experiments", "FROM": "new:films/pw_red_r3",
                                            "EXPERIMENT": "timing", "DRY_RUN": "false"}))
    assert (run["NEW"], run["FROM"], run["DRY_RUN"]) == ("false", "new:films/pw_red_r3", "false")
    assert C.target_of(run) == ("experiments", "timing")
    with pytest.raises(ValueError):  # a film run continues the film: films/<id> is for experiments
        C.check_inputs(C.workflow_inputs({**env, "FROM": "films/pw_red_r3"}))


def test_dispatch_check_needs_no_sign_in(monkeypatch, tmp_path, capsys):
    (tmp_path / "paperwing" / "runs").mkdir(parents=True)
    (tmp_path / "paperwing" / "runs" / "pw_red_r3.json").write_text("{}")
    monkeypatch.chdir(tmp_path)
    for k, v in {"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "experiments", "EXPERIMENT": "timing",
                 "FROM": "new:films/pw_red_r3", "DRY_RUN": "true"}.items():
        monkeypatch.setenv(k, v)
    assert C.main(["dispatch", "--check"]) == 0
    assert capsys.readouterr().out == "ok: paperwing/runs/pw_red_r3.json -> experiments/timing (dry run)\n"
    monkeypatch.setenv("MANIFEST", "paperwing/runs/missing.json")
    assert C.main(["dispatch", "--check"]) == 2


def test_a_run_deploys_first_only_when_the_job_runs_other_pipeline_code():
    def git(results):
        calls = []

        def run(argv, capture_output=True):
            calls.append(argv)
            return type("R", (), {"returncode": results.pop(0)})()
        return run, calls
    assert C.needs_deploy(None)[0] is True
    run, calls = git([1])  # the deployed commit is not in this checkout
    assert C.needs_deploy("abc123", run=run)[0] is True and calls[0][:3] == ["git", "cat-file", "-e"]
    run, calls = git([0, 0])
    deploy, why = C.needs_deploy("abc123", "HEAD", run=run)
    assert deploy is False and "no deploy needed" in why
    assert calls[1][:5] == ["git", "diff", "--quiet", "abc123", "HEAD"] and "paperwing" in calls[1]
    assert ":(exclude)paperwing/webapp" in calls[1]  # the site is not in the image
    run, _ = git([0, 1])
    assert C.needs_deploy("abc123", run=run)[0] is True


# ---------------------------------------------------------------------------------------------- the API
def test_a_run_starts_with_its_inputs_as_the_jobs_environment(cloud, run):
    e = cloud.start({"MANIFEST": "paperwing/runs/pw_red_r3.json", "PAPERWING_STAGES": "videos"})
    method, url, body, _ = run.calls[-1]
    assert (method, url) == ("POST", f"https://run.googleapis.com/v2/{JOB}:run")
    env = {v["name"]: v["value"] for v in body["overrides"]["containerOverrides"][0]["env"]}
    assert env == {"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "films", "EXPERIMENT": "", "FROM": "",
                   "NOTE": "", "PAPERWING_STAGES": "videos", "DRY_RUN": "false", "NEW": "false"}
    assert "GEMINI_API_KEY" not in env and body["overrides"]["taskCount"] == 1  # the key is the job's own
    assert e["id"] == "cr-paperwing-run-00001" and e["status"] == "queued" and e["target"] == "films/pw_red_r3"
    assert e["url"] == ("https://console.cloud.google.com/run/jobs/executions/details/us-east1/paperwing-run-00001/"
                        "tasks?project=proj")
    # an experiment without an id gets one here, so the studio can find its run
    e = cloud.start({"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "experiments", "NOTE": "warmer light"})
    assert e["experiment"].startswith("pw_red_r3-") and e["target"] == f"experiments/{e['experiment']}"
    with pytest.raises(ValueError):
        cloud.start({"MANIFEST": "paperwing/runs/x.json", "FROM": "films/x"})


def test_executions_read_as_runs_and_only_unfinished_ones_of_a_film_are_active(cloud, run):
    film = {"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "films", "DRY_RUN": "false"}
    run.add("r-done", film, started="2026-12-07T09:00:00Z", finished="2026-12-07T09:20:00Z", succeeded=1)
    run.add("r-failed", film, started="2026-12-07T09:30:00Z", finished="2026-12-07T09:31:00Z", failed=1)
    run.add("r-dry", {**film, "DRY_RUN": "true"}, started="2026-12-07T09:40:00Z")
    run.add("r-exp", {**film, "AREA": "experiments", "EXPERIMENT": "red-try"}, started="2026-12-07T09:45:00Z")
    run.add("r-going", film, started="2026-12-07T09:50:00Z", running=1)
    run.add("r-queued", {**film, "MANIFEST": "paperwing/runs/pw_kuafu_r3.json"})
    got = {e["execution"]: e for e in cloud.executions(3)}  # paged: 3 at a time
    assert list(got) == ["r-queued", "r-going", "r-exp"]
    allx = {e["execution"]: e for e in cloud.executions(50)}
    assert (allx["r-done"]["status"], allx["r-done"]["conclusion"]) == ("completed", "success")
    assert allx["r-done"]["updated"] - allx["r-done"]["started"] == 20 * 60
    assert allx["r-failed"]["conclusion"] == "failure" and allx["r-failed"]["message"] == "Task failed: exit 1"
    assert allx["r-going"]["status"] == "in_progress" and allx["r-queued"]["status"] == "queued"
    assert allx["r-exp"]["experiment"] == "red-try" and allx["r-exp"]["target"] == "experiments/red-try"
    assert allx["r-dry"]["dryRun"] and allx["r-dry"]["title"] == "paperwing/runs/pw_red_r3.json (dry run)"
    assert [e["execution"] for e in cloud.active("films", "pw_red_r3")] == ["r-going"]
    assert cloud.active("films", "pw_red_r3", exclude="r-going") == []
    assert [e["execution"] for e in cloud.active("experiments", "red-try")] == ["r-exp"]
    e = cloud.cancel("r-going")
    assert e["conclusion"] == "cancelled"
    with pytest.raises(S.StoreError):
        cloud.execution("../jobs/other")


def test_logs_come_oldest_first_and_cli_prints_runs(cloud, run, capsys):
    run.add("r1", {"MANIFEST": "paperwing/runs/pw_red_r3.json"}, started="2026-12-07T09:00:00Z", running=1)
    run.logs["r1"] = ["[job] start", "[paperwing] storyboard", "[paperwing] clip 1"]
    assert cloud.logs("r1", 2) == ["[paperwing] storyboard", "[paperwing] clip 1"]
    flt = run.calls[-1][2]["filter"]
    assert 'resource.type="cloud_run_job"' in flt and 'execution_name"="r1"' in flt
    assert C.main(["list"], cloud=cloud) == 0
    assert "r1" in capsys.readouterr().out
    assert C.main(["start", "paperwing/runs/pw_red_r3.json", "--dry-run"], cloud=cloud) == 0
    assert "started paperwing-run-00002" in capsys.readouterr().out
    assert C.main(["start", "paperwing/runs/../x.json"], cloud=cloud) == 2
    run.refuse = 403
    assert C.main(["list"], cloud=cloud) == 1
    assert "Permission denied" in capsys.readouterr().err


def test_without_its_settings_cloud_run_says_how_to_set_it_up():
    with pytest.raises(S.StoreError, match="setup_cloud_run.sh"):
        C.CloudRun({k: v for k, v in CFG.items() if k != "cloudRun"}, creds=Token())


# ---------------------------------------------------------------------------------------------- sign-in, who saved
def test_on_cloud_run_tokens_come_from_the_metadata_server(monkeypatch):
    calls = []

    class Meta:
        def request(self, method, url, headers=None, timeout=None, **kw):
            calls.append((url, headers))
            return Response(200, {"access_token": "meta-token", "expires_in": 3599, "token_type": "Bearer"})
    creds = gcs.credentials_from_env(CFG, {"CLOUD_RUN_JOB": "paperwing-run"}, session=Meta())
    assert creds.access_token() == "meta-token" and creds.access_token() == "meta-token"
    assert calls == [("http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
                      {"Metadata-Flavor": "Google"})]  # once: cached until near its end
    for name in ("GITHUB_RUN_ID", "GITHUB_SHA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLOUD_RUN_EXECUTION", "paperwing-run-abc12")
    monkeypatch.setenv("PAPERWING_COMMIT", "0123456789ab")
    ctx = S.run_context()
    assert ctx["by"] == "Cloud Run execution paperwing-run-abc12" and ctx["commit"] == "0123456789ab"
    assert ctx["link"].endswith("/run/jobs/executions/details/us-east1/paperwing-run-abc12/tasks?"
                                "project=gen-lang-client-0687362599")


# ---------------------------------------------------------------------------------------------- the job
FAKE_MAKE = textwrap.dedent('''
    import json, os, sys
    manifest, out = sys.argv[1], sys.argv[sys.argv.index("--out") + 1]
    os.makedirs(os.path.join(out, "media"), exist_ok=True)
    log = os.path.join(os.path.dirname(os.path.dirname(out)), "calls.txt")
    seen = sorted(os.listdir(os.path.join(out, "media")))
    with open(log, "a") as f:
        f.write(json.dumps({"argv": sys.argv[1:], "seen": seen, "stages": os.environ.get("PAPERWING_STAGES"),
                            "key": os.environ.get("GEMINI_API_KEY")}) + "\\n")
    if "--dry-run" in sys.argv:
        print("[paperwing] dry run: estimate $1.00")
        sys.exit(0)
    p = {"id": "custom-1", "title": "Red", "scenes": [{"id": "s1", "videoClipUrl": "media/video-1.mp4"}]}
    if os.path.exists(os.path.join(out, "project.json")):
        p = json.load(open(os.path.join(out, "project.json")))
        p["scenes"].append({"id": f"s{len(p['scenes']) + 1}", "videoClipUrl": f"media/video-{len(p['scenes']) + 1}.mp4"})
    for s in p["scenes"]:
        path = os.path.join(out, s["videoClipUrl"])
        if not os.path.exists(path):
            open(path, "wb").write(("clip " + s["id"]).encode() * 50)
    json.dump(p, open(os.path.join(out, "project.json"), "w"))
    json.dump({"total_usd": 0.5 * len(p["scenes"]), "calls": []}, open(os.path.join(out, "spend.json"), "w"))
    sys.exit(int(os.environ.get("FAKE_EXIT") or 0))
''')


class NoOthers:
    def __init__(self, active=()):
        self._active = list(active)

    def active(self, area, film, exclude=None):
        return [a for a in self._active if a["execution"] != exclude]


@pytest.fixture
def jobenv(tmp_path, monkeypatch):
    fake = FakeGCS(CFG["bucket"], CFG["serviceAccount"])
    st = S.Store(gcs.Bucket(CFG["bucket"], gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake),
                            session=fake), log=lambda *a: None)
    repo = tmp_path / "repo"
    (repo / "paperwing" / "runs").mkdir(parents=True)
    (repo / "paperwing" / "runs" / "pw_red_r3.json").write_text(json.dumps({"kind": "paperwing", "pilot": "x"}))
    (repo / "paperwing" / "runs" / "hybrid.json").write_text(json.dumps({"kind": "hybrid"}))
    script = tmp_path / "fake_make.py"
    script.write_text(FAKE_MAKE)
    monkeypatch.chdir(repo)
    for name in ("CLOUD_RUN_EXECUTION", "GITHUB_RUN_ID"):
        monkeypatch.delenv(name, raising=False)
    work = tmp_path / "work"

    def go(n=1, **env):
        env = {"MANIFEST": "paperwing/runs/pw_red_r3.json", "GEMINI_API_KEY": "k", "PAPERWING_WATCH_SECONDS": "0.05",
               "PATH": os.environ.get("PATH", ""), **env}
        rc = J.main(env, st=st, cloud=NoOthers(env.pop("_active", ())), workdir=str(work / f"w{n}"),
                    make_cmd=[sys.executable, str(script)])
        calls = [json.loads(x) for x in (work / f"w{n}" / "calls.txt").read_text().splitlines()] \
            if (work / f"w{n}" / "calls.txt").exists() else []
        return rc, calls
    return {"st": st, "go": go, "fake": fake}


def test_a_film_with_nothing_in_the_bucket_is_refused_unless_it_is_new(jobenv, capsys):
    st, go = jobenv["st"], jobenv["go"]
    rc, calls = go(1)
    assert rc == 3 and calls == [] and "from=new" in capsys.readouterr().out
    rc, calls = go(2, DRY_RUN="true")  # a dry run costs nothing: it may estimate a film made from scratch
    assert rc == 0 and calls[0]["argv"][-1] == "--dry-run" and st.latest_number("films", "pw_red_r3") == 0
    rc, calls = go(3, NEW="true", PAPERWING_STAGES="videos")
    assert rc == 0 and calls[0]["stages"] == "videos" and calls[0]["key"] == "k"
    assert calls[0]["argv"] == ["paperwing/runs/pw_red_r3.json", "--out", calls[0]["argv"][2]]
    h = st.history("films", "pw_red_r3")
    assert [x["version"] for x in h] == [1] and h[0]["clips"] == 1


def test_a_run_continues_the_films_latest_version_and_saves_one_more(jobenv):
    st, go = jobenv["st"], jobenv["go"]
    assert go(1, NEW="true")[0] == 0
    rc, calls = go(2)  # a fresh machine: the film's files come from the bucket before the run
    assert rc == 0 and calls[0]["seen"] == ["video-1.mp4"]
    assert [h["clips"] for h in st.history("films", "pw_red_r3")] == [1, 2]


def test_an_experiment_starts_from_the_film_and_keeps_its_parent_and_note(jobenv):
    st, go = jobenv["st"], jobenv["go"]
    assert go(1, NEW="true")[0] == 0
    rc, calls = go(2, AREA="experiments", EXPERIMENT="red-try", NOTE="warmer light")
    assert rc == 0 and calls[0]["seen"] == ["video-1.mp4"]
    rec = st.record("experiments", "red-try")
    assert rec["parent"] == {"area": "films", "film": "pw_red_r3", "version": 1} and rec["note"] == "warmer light"
    rc, _ = go(3, AREA="experiments", EXPERIMENT="other", FROM="experiments/nothing-here")
    assert rc == 3  # its start has no versions: refused rather than made from scratch
    rc, calls = go(4, AREA="experiments", EXPERIMENT="scratch", FROM="new")
    assert rc == 0 and calls[0]["seen"] == [] and st.record("experiments", "scratch")["parent"] is None
    # from scratch, as a branch of the film: nothing pulled, but its parent is the film's version
    rc, calls = go(5, AREA="experiments", EXPERIMENT="timing", FROM="new:films/pw_red_r3")
    rec = st.record("experiments", "timing")
    assert rc == 0 and calls[0]["seen"] == []
    assert rec["parent"] == {"area": "films", "film": "pw_red_r3", "version": 1}
    assert set(rec["files"]) == {"media/video-1.mp4"}  # only what its own run made, uploaded as its own
    assert rec["files"]["media/video-1.mp4"]["object"].startswith("experiments/timing/")
    rc, calls = go(6, AREA="experiments", EXPERIMENT="timing2", FROM="new:films/not-in-bucket")
    assert rc == 0 and st.record("experiments", "timing2")["parent"] is None  # nothing to link: plain from scratch


def test_a_failed_run_still_saves_what_it_made_and_reports_the_failure(jobenv, monkeypatch):
    st, go = jobenv["st"], jobenv["go"]
    monkeypatch.setenv("FAKE_EXIT", "1")
    rc, _ = go(1, NEW="true", FAKE_EXIT="1")
    assert rc == 1 and st.latest_number("films", "pw_red_r3") == 1


def test_the_job_refuses_what_it_cannot_run(jobenv, capsys):
    go = jobenv["go"]
    assert go(1, GEMINI_API_KEY="")[0] == 2 and "GEMINI_API_KEY" in capsys.readouterr().out
    assert go(2, MANIFEST="paperwing/runs/hybrid.json")[0] == 2
    assert go(3, MANIFEST="paperwing/runs/missing.json")[0] == 2
    assert go(4, MANIFEST="../etc/passwd")[0] == 2
    other = {"execution": "paperwing-run-x", "url": "https://console/x"}
    rc, calls = go(5, NEW="true", _active=[other])
    assert rc == 3 and calls == [] and "paperwing-run-x" in capsys.readouterr().out
    rc, _ = go(6, NEW="true", _active=[other], CLOUD_RUN_EXECUTION="paperwing-run-x")  # itself does not count
    assert rc == 0


# ---------------------------------------------------------------------------------------------- the studio
def test_the_studio_starts_runs_on_cloud_run_and_follows_them(tmp_path, monkeypatch):
    from paperwing.webapp import github as GH
    from paperwing.webapp import hosted as H
    from tests.test_webapp_hosted import FakeGitHub
    from tests.test_webapp_bucket import write_folder
    from tests.test_webapp_hosted import KEY, project_files

    fake = FakeGCS(CFG["bucket"], CFG["serviceAccount"])
    st = S.Store(gcs.Bucket(CFG["bucket"], gcs.Credentials(CFG, static_token=STATIC_TOKEN, session=fake),
                            session=fake), log=lambda *a: None)
    st.push(write_folder(str(tmp_path), project_files(time.time() - 600), KEY), "films", KEY, by="test")
    run = FakeRun()
    s = H.Settings({"STUDIO_REPO": "owner/storyvid", "STUDIO_PASSWORD": "edit-pass", "STUDIO_STORE": "gcs"})
    app = H.HostedApp(s, GH.GitHub(s.repo, s.branch, s.token, session=FakeGitHub()), store=st,
                      cloud=C.CloudRun(CFG, creds=Token(), session=run))
    assert app.runner == "cloud-run" and app.can_run("edit") and not app.can_run("view")
    assert app.read_only_reason("edit") is None and app.auth_info("edit")["runner"] == "cloud-run"
    f = app.folder(KEY)
    manifest = app._manifest(KEY, None)["path"]
    job = app.dispatch(f, None, False, "clips")
    env = {v["name"]: v["value"] for v in run.calls[-1][2]["overrides"]["containerOverrides"][0]["env"]}
    assert env["MANIFEST"] == manifest and env["PAPERWING_STAGES"] == "videos" and env["DRY_RUN"] == "false"
    assert job["id"].startswith("cr-") and job["runner"] == "cloud-run" and job["key"] == KEY
    assert job["status"] == "running" and job["queued"]
    with pytest.raises(H.Busy):  # one run of a film at a time
        app.dispatch(f, None, False, "clips")
    assert app.run_before_save(KEY)["execution"] == job["execution"]
    exp = app.dispatch(f, None, False, "all", options={"area": "experiments", "experiment": "t-try", "note": "n"})
    assert exp["key"] == "exp~t-try"
    run.logs[job["execution"]] = ["[job] loading", "[paperwing] clip 1 of 3"]
    view = app.run_view(app.cloud.execution(job["execution"]), detail=True)
    assert view["lines"][-1] == "[paperwing] clip 1 of 3" and any("Cloud Run execution" in x for x in view["lines"])
    # before the owner has set Cloud Run up, a save is not blocked (the bucket's own answer is used) and a film's page
    # still loads, with a note instead of its run
    run.refuse = 403
    app._cloud_runs = None
    assert app.run_before_save(KEY) is None
    page = app.payload(app.folder(KEY), "edit")
    assert page["job"] is None and any("Run status unavailable" in n for n in page["notes"])
    assert app.plan(app.folder(KEY), None, "clips")["activeRun"] is None
    assert app.library("edit")
    gh = H.HostedApp(H.Settings({"STUDIO_STORE": "gcs", "STUDIO_RUNNER": "github", "STUDIO_PASSWORD": "p"}),
                     GH.GitHub("o/r", "generated-assets", None, session=FakeGitHub()), store=st)
    assert gh.runner == "github" and not gh.can_run("edit")  # Actions needs GITHUB_TOKEN
