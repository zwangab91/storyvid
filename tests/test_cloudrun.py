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
                  "NOTE": "", "PAPERWING_STAGES": "videos music", "PAPERWING_RETAKE": "", "PAPERWING_CLIPS": "",
                  "PAPERWING_REVIEW": "", "DRY_RUN": "true", "NEW": "false", "FILM": "", "BUDGET_USD": "",
                  "MINUTES": "", "MODE": "", "PAPERWING_PARALLEL": "", "EXPORT_ONLY": "false",
                  "PAPERWING_BEATS": "", "PAPERWING_REMAKE": ""}
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "Only"})["PAPERWING_REVIEW"] == "only"
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "pairs"})["PAPERWING_REVIEW"] == "pairs"
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json", "PAPERWING_RETAKE": "8, 3 8"})["PAPERWING_RETAKE"] == "3 8"
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json",
                           "PAPERWING_CLIPS": "native, heroic native"})["PAPERWING_CLIPS"] == "heroic native"
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json", "PAPERWING_BEATS": "Story"})["PAPERWING_BEATS"] == "story"
    assert C.check_inputs({"MANIFEST": "paperwing/runs/a.json", "PAPERWING_BEATS": "035"})["PAPERWING_BEATS"] == "35"
    assert C.target_of(ok) == ("films", "pw_red_r3")
    exp = C.check_inputs({"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "experiments",
                          "EXPERIMENT": "red-try", "FROM": "films/pw_red_r3@4"})
    assert C.target_of(exp) == ("experiments", "red-try")
    for bad in ({"MANIFEST": "elsewhere/x.json"}, {"MANIFEST": "paperwing/runs/../store.json"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "drafts"},
                {"MANIFEST": "paperwing/runs/a.json", "EXPERIMENT": "x"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "EXPERIMENT": "../x"},
                {"MANIFEST": "paperwing/runs/a.json", "AREA": "experiments", "FROM": "gs://elsewhere"},
                {"MANIFEST": "paperwing/runs/a.json", "FROM": "new"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_STAGES": "render"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_RETAKE": "0"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_RETAKE": "beat 8"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_CLIPS": "no sheets"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "judge"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "only", "PAPERWING_RETAKE": "3"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "again", "PAPERWING_RETAKE": "3"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "pairs", "PAPERWING_BEATS": "story"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "only", "PAPERWING_STAGES": "videos"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_BEATS": "4"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_BEATS": "61"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_BEATS": "many"},
                {"MANIFEST": "paperwing/runs/a.json", "PAPERWING_REVIEW": "only", "PAPERWING_BEATS": "story"}):
        with pytest.raises(ValueError):
            C.check_inputs(bad)


def test_a_run_the_studio_starts_names_its_film_and_its_budget():
    ok = C.check_inputs({"FILM": "custom-moon", "BUDGET_USD": "7.5", "MODE": "smart-complete",
                         "PAPERWING_PARALLEL": "3", "PAPERWING_REVIEW": "on", "NOTE": "Auto Produce in the studio"})
    assert C.target_of(ok) == ("films", "custom-moon")
    assert (ok["MANIFEST"], ok["BUDGET_USD"], ok["MINUTES"], ok["PAPERWING_PARALLEL"]) == ("", "7.50", "", "3")
    exp = C.check_inputs({"FILM": "moon-try", "AREA": "experiments", "BUDGET_USD": "2"})
    assert C.target_of(exp) == ("experiments", "moon-try")
    render = C.check_inputs({"FILM": "custom-moon", "EXPORT_ONLY": "true"})  # free: no budget needed
    assert render["EXPORT_ONLY"] == "true" and render["BUDGET_USD"] == ""
    assert C.check_inputs({"FILM": "custom-moon", "DRY_RUN": "true"})["BUDGET_USD"] == ""
    for bad in ({"FILM": "custom-moon"},  # a paid run needs its budget
                {"FILM": "custom-moon", "BUDGET_USD": "0"}, {"FILM": "custom-moon", "BUDGET_USD": "500"},
                {"FILM": "custom-moon", "BUDGET_USD": "lots"},
                {"FILM": "custom-moon", "MANIFEST": "paperwing/runs/pw_red_r3.json", "BUDGET_USD": "1"},
                {"FILM": "../x", "BUDGET_USD": "1"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "AREA": "experiments", "EXPERIMENT": "other"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "AREA": "experiments", "FROM": "films/x"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "NEW": "true"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "MODE": "everything"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "MINUTES": "600"},
                {"FILM": "custom-moon", "BUDGET_USD": "1", "PAPERWING_PARALLEL": "9"},
                {"FILM": "custom-moon", "EXPORT_ONLY": "true", "PAPERWING_STAGES": "videos"},
                {"FILM": "custom-moon", "EXPORT_ONLY": "true", "PAPERWING_REVIEW": "on"},
                {"FILM": "custom-moon", "EXPORT_ONLY": "true", "PAPERWING_BEATS": "story"},
                {"MANIFEST": "paperwing/runs/pw_red_r3.json", "BUDGET_USD": "5"},  # a manifest has its own
                {"MANIFEST": "paperwing/runs/pw_red_r3.json", "EXPORT_ONLY": "true"}):
        with pytest.raises(ValueError):
            C.check_inputs(bad)


def test_the_films_workflow_inputs_become_a_runs_inputs():
    env = {"MANIFEST": "paperwing/runs/pw_red_r3.json", "DRY_RUN": "true", "AREA": "films", "FROM": "new",
           "STAGES": "videos", "EXPERIMENT": "", "NOTE": ""}
    run = C.check_inputs(C.workflow_inputs(env))  # from=new on a film: the film is new
    assert (run["NEW"], run["FROM"], run["PAPERWING_STAGES"], run["DRY_RUN"]) == ("true", "", "videos", "true")
    assert C.check_inputs(C.workflow_inputs({**env, "RETAKE": "8"}))["PAPERWING_RETAKE"] == "8"
    assert C.check_inputs(C.workflow_inputs({**env, "CLIPS": "heroic"}))["PAPERWING_CLIPS"] == "heroic"
    assert C.check_inputs(C.workflow_inputs({**env, "REVIEW": "free"}))["PAPERWING_REVIEW"] == "free"
    assert C.check_inputs(C.workflow_inputs({**env, "BEATS": "story"}))["PAPERWING_BEATS"] == "story"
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
                   "NOTE": "", "PAPERWING_STAGES": "videos", "PAPERWING_RETAKE": "", "PAPERWING_CLIPS": "",
                   "PAPERWING_REVIEW": "", "DRY_RUN": "false", "NEW": "false", "FILM": "", "BUDGET_USD": "",
                   "MINUTES": "", "MODE": "", "PAPERWING_PARALLEL": "", "EXPORT_ONLY": "false",
                   "PAPERWING_BEATS": "", "PAPERWING_REMAKE": ""}
    assert "GEMINI_API_KEY" not in env and body["overrides"]["taskCount"] == 1  # the key is the job's own
    assert e["id"] == "cr-paperwing-run-00001" and e["status"] == "queued" and e["target"] == "films/pw_red_r3"
    assert e["url"] == ("https://console.cloud.google.com/run/jobs/executions/details/us-east1/paperwing-run-00001/"
                        "tasks?project=proj")
    # an experiment without an id gets one here, so the studio can find its run
    e = cloud.start({"MANIFEST": "paperwing/runs/pw_red_r3.json", "AREA": "experiments", "NOTE": "warmer light"})
    assert e["experiment"].startswith("pw_red_r3-") and e["target"] == f"experiments/{e['experiment']}"
    with pytest.raises(ValueError):
        cloud.start({"MANIFEST": "paperwing/runs/x.json", "FROM": "films/x"})
    # a run the studio starts: the film itself, in either area, with its budget; its title says what it does
    e = cloud.start({"FILM": "moon-try", "AREA": "experiments", "BUDGET_USD": "3", "MODE": "fresh-rebuild"})
    env = {v["name"]: v["value"] for v in run.calls[-1][2]["overrides"]["containerOverrides"][0]["env"]}
    assert (env["FILM"], env["EXPERIMENT"], env["BUDGET_USD"], env["MODE"]) == ("moon-try", "", "3.00", "fresh-rebuild")
    assert e["target"] == "experiments/moon-try" and e["experiment"] == "moon-try" and e["film"] == "moon-try"
    assert e["title"] == "moon-try: Auto Produce from the studio (experiment moon-try)" and e["budget"] == "3.00"
    e = cloud.start({"FILM": "custom-moon", "EXPORT_ONLY": "true"})
    assert e["title"] == "custom-moon: render the film from the studio" and e["exportOnly"] is True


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
                            "beats": os.environ.get("PAPERWING_BEATS"),
                            "locked": os.environ.get("PAPERWING_LOCKED_SHEETS"),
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
    json.dump({"total_usd": 0.5 * len(p["scenes"]), "calls": [{"model": "m", "usd": 0.5} for _ in p["scenes"]]},
              open(os.path.join(out, "spend.json"), "w"))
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


def test_a_review_only_run_pulls_the_rendered_film_too(jobenv, monkeypatch):
    st, go = jobenv["st"], jobenv["go"]
    assert go(1, NEW="true")[0] == 0
    real, renders = st.pull, []
    monkeypatch.setattr(st, "pull", lambda *a, **k: renders.append(k.get("renders", False)) or real(*a, **k))
    assert go(2, PAPERWING_REVIEW="only")[0] == 0
    assert go(3)[0] == 0
    assert go(4, AREA="experiments", EXPERIMENT="judged", PAPERWING_REVIEW="only")[0] == 0
    assert renders == [True, False, True]


def test_a_failed_run_still_saves_what_it_made_and_reports_the_failure(jobenv, monkeypatch):
    st, go = jobenv["st"], jobenv["go"]
    monkeypatch.setenv("FAKE_EXIT", "1")
    rc, _ = go(1, NEW="true", FAKE_EXIT="1")
    assert rc == 1 and st.latest_number("films", "pw_red_r3") == 1


def test_a_studio_run_works_on_the_film_as_saved_with_its_own_manifest(jobenv, capsys):
    st, go = jobenv["st"], jobenv["go"]
    assert go(1, NEW="true")[0] == 0  # films/pw_red_r3 v1: one clip, $0.50 spent (FAKE_MAKE's spend.json)
    # the studio names the film, not a manifest; the job writes the manifest beside the film's folder
    rc, calls = go(2, MANIFEST="", FILM="pw_red_r3", BUDGET_USD="4", MODE="fresh-rebuild", PAPERWING_PARALLEL="2",
                   NOTE="Auto Produce in the studio")
    assert rc == 0 and calls[0]["seen"] == ["video-1.mp4"]
    path = calls[0]["argv"][0]
    m = json.loads(open(path).read())
    assert m == {"kind": "paperwing", "film": True, "minutes": 150, "export": True, "mode": "fresh-rebuild",
                 "export_only": False, "budget_usd": 4.5}  # this run's $4 on top of the $0.50 spent
    assert os.path.dirname(calls[0]["argv"][2]) == os.path.dirname(path)  # beside the film's folder, not in it
    rec = st.record("films", "pw_red_r3")
    assert rec["version"] == 2 and rec["note"] == "Auto Produce in the studio"
    assert not any("manifest" in k for k in rec["files"])
    assert "this run may spend $4.00 (the film had spent $0.50)" in capsys.readouterr().out
    rc, calls = go(3, MANIFEST="", FILM="pw_red_r3", EXPORT_ONLY="true")
    assert rc == 0 and json.loads(open(calls[0]["argv"][0]).read())["export_only"] is True
    assert calls[0]["beats"] is None  # unset: the manifest's own "beats", else Paperwing's 5 to 8
    rc, calls = go(5, MANIFEST="", FILM="pw_red_r3", BUDGET_USD="9", MODE="fresh-rebuild", PAPERWING_BEATS="story")
    assert rc == 0 and calls[0]["beats"] == "story"  # the studio's Film length reaches the make command
    # a film the bucket does not have is refused: the studio runs only films it has saved
    rc, calls = go(4, MANIFEST="", FILM="not-saved", BUDGET_USD="1")
    assert rc == 3 and calls == [] and "has no versions" in capsys.readouterr().out


def test_a_locked_cast_sheet_from_another_film_is_fetched_beside_the_films_folder(jobenv, tmp_path, capsys):
    """A manifest's "locked_cast" with "sheet_from" (paperwing/manifest.py): before the run the job reads that version's
    record and downloads only the one sheet, into a folder beside the film's, and names it to the make command."""
    st, go, fake = jobenv["st"], jobenv["go"], jobenv["fake"]
    src = tmp_path / "houyi"
    (src / "media").mkdir(parents=True)
    sheet = b"\x89PNG hou-yi's sheet" * 64
    (src / "media" / "sheet-hou-yi.png").write_bytes(sheet)
    (src / "media" / "video-1.mp4").write_bytes(b"a clip the run must not fetch" * 64)
    (src / "project.json").write_text(json.dumps({"id": "custom-1", "title": "Houyi", "scenes": [
        {"id": "s1", "videoClipUrl": "media/video-1.mp4"}], "characters": [
        {"id": "hou-yi", "name": "后羿", "role": "Archer", "description": "A tall archer with a red bow",
         "referenceSheetImage": "media/sheet-hou-yi.png", "referenceSheetStatus": "ready"}]}), encoding="utf-8")
    assert st.push(str(src), "films", "pw_houyi", by="test") == 1
    hou_yi = {"id": "hou-yi", "name": "后羿", "description": "A tall archer with a red bow", "sheet_from": "films/pw_houyi"}
    runs = os.path.join("paperwing", "runs")
    with open(os.path.join(runs, "pw_change.json"), "w", encoding="utf-8") as f:
        json.dump({"kind": "paperwing", "pilot": "x", "locked_cast": [hou_yi]}, f)
    fake.calls.clear()
    rc, calls = go(1, MANIFEST="paperwing/runs/pw_change.json", NEW="true")
    assert rc == 0
    folder, out = calls[0]["locked"], calls[0]["argv"][2]
    assert os.path.dirname(folder) == os.path.dirname(out) and os.path.basename(folder) == ".pw_change.cast"
    with open(os.path.join(folder, "cast.json"), encoding="utf-8") as f:
        [got] = json.load(f)["sheets"]
    assert (got["id"], got["from"], got["sheet"]) == ("hou-yi", "films/pw_houyi@1", "media/sheet-hou-yi.png")
    with open(os.path.join(folder, got["file"]), "rb") as f:
        assert f.read() == sheet
    read = [u for m, u in fake.calls if m == "GET" and gcs._q("films/pw_houyi/media/") in u]
    assert len(read) == 1 and gcs._q("films/pw_houyi/media/sheet-hou-yi.") in read[0]  # that sheet, not the version
    assert set(st.record("films", "pw_change")["files"]) == {"media/video-1.mp4"}  # the version keeps none of it
    # a dry run reads the record, not the picture, and still says what it would copy
    rc, calls = go(2, MANIFEST="paperwing/runs/pw_change.json", DRY_RUN="true")
    with open(os.path.join(calls[0]["locked"], "cast.json"), encoding="utf-8") as f:
        assert rc == 0 and json.load(f)["sheets"][0]["file"] is None
    assert "hou-yi's sheet is films/pw_houyi@1's media/sheet-hou-yi.png" in capsys.readouterr().out
    # a character the version does not have refuses the run before it starts
    with open(os.path.join(runs, "pw_bad.json"), "w", encoding="utf-8") as f:
        json.dump({"kind": "paperwing", "pilot": "x", "locked_cast": [{**hou_yi, "id": "chang-e"}]}, f)
    rc, calls = go(3, MANIFEST="paperwing/runs/pw_bad.json", NEW="true")
    assert rc == 3 and calls == [] and "films/pw_houyi@1 has no character 'chang-e'" in capsys.readouterr().out
    rc, calls = go(4, NEW="true")  # a manifest without one: nothing fetched, nothing named
    assert rc == 0 and calls[0]["locked"] is None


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


def test_the_clip_options_the_workflow_accepts_are_the_ones_a_run_knows():
    from paperwing import manifest as M
    assert C.CLIP_WORDS == M.CLIP_WORDS
