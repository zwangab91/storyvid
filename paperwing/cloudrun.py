"""Film runs on Google Cloud Run (docs/CLOUD_RUN.md): start them, list them, read their logs.

The job `paperwing-run` (scripts/setup_cloud_run.sh makes it, .github/workflows/cloud-run.yml deploys its image) runs
paperwing/job.py, which makes one Paperwing manifest's film: load the film from the bucket, run the manifest
(python -m paperwing make), save every paid file as it lands and a version at the end. A run is started with the job's
inputs as environment overrides (MANIFEST, AREA, EXPERIMENT, FROM, NOTE, PAPERWING_STAGES, PAPERWING_RETAKE, PAPERWING_CLIPS,
PAPERWING_REVIEW, PAPERWING_BEATS, PAPERWING_REMAKE, DRY_RUN, NEW);
the image, the service account and the Gemini and fal.ai keys (Secret Manager) are the job's own and cannot be
overridden.

Who can start one: the storage service account (the Cloud Run workflow's identity in GitHub Actions, and the site's,
which follows runs, through the same keyless sign-in) holds roles/run.jobsExecutorWithOverrides on this job only, and
roles/run.viewer and roles/logging.viewer to follow runs. Standard library plus `requests`, so the Vercel function can import it.

    python -m paperwing.cloudrun start paperwing/runs/pw_tortoise_r3.json [--area experiments --experiment ID
                                       --from films/ID@N|new|new:films/ID --note TEXT --stages "videos" --retake "8"
                                       --remake "sheets keyframes" --review on|free|only|again|pairs --beats N|story --dry-run
                                       --new] [--check]
    python -m paperwing.cloudrun dispatch [--check]   the run the workflow's inputs (environment) describe
    python -m paperwing.cloudrun needs-deploy     does the job run this checkout's pipeline? (deploy before a run)
    python -m paperwing.cloudrun list | status EXECUTION | logs EXECUTION | wait EXECUTION | cancel EXECUTION
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time

from .gcs import StoreError, _epoch, _message, _session, credentials_from_env, load_config

RUN_API = "https://run.googleapis.com/v2"
LOGGING_API = "https://logging.googleapis.com/v2"
CONSOLE = "https://console.cloud.google.com"

STAGES = ("storyboard", "voices", "sheets", "keyframes", "videos", "music")
# What a run's behaviour comes from: the files the image is built from (cloudrun/Dockerfile and its .dockerignore),
# as git pathspecs. A change anywhere else (the site, docs, tests) needs no deploy.
IMAGE_PATHS = ("paperwing", "cloudrun", ":(exclude)paperwing/ui", ":(exclude)paperwing/parity",
               ":(exclude)paperwing/webapp")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")
MANIFEST = re.compile(r"^paperwing/runs/[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\.json$")
FROM = re.compile(r"^(?:new|(?:new:)?(?:films|experiments)/[A-Za-z0-9][A-Za-z0-9_.-]{0,100}(?:@[0-9]{1,6})?)$")
INPUTS = ("MANIFEST", "AREA", "EXPERIMENT", "FROM", "NOTE", "PAPERWING_STAGES", "PAPERWING_RETAKE", "PAPERWING_CLIPS",
          "PAPERWING_REVIEW", "DRY_RUN", "NEW", "FILM", "BUDGET_USD", "MINUTES", "MODE", "PAPERWING_PARALLEL",
          "EXPORT_ONLY", "PAPERWING_BEATS", "PAPERWING_REMAKE")
# A run the studio starts (paperwing/webapp/runs.py) names the film itself instead of a manifest (FILM): it works on the
# film as the bucket has it, and spends at most BUDGET_USD in this run
MODES = ("smart-complete", "fresh-rebuild")  # studio.MODES
MAX_RUN_USD = 100.0  # the most one run the studio starts may be given to spend
RUN_MINUTES = 150  # a studio run's time limit (the job's task timeout is 3 h)
REVIEW_MODES = ("off", "on", "free", "only", "again", "pairs")  # manifest.REVIEW_MODES
AS_IT_IS = ("only", "again", "pairs")  # review modes that judge the film as it is and make nothing
CLIP_WORDS = ("no-sheets", "settle", "heroic", "native")  # manifest.CLIP_WORDS (this module imports no pipeline)
REMAKE = ("voices", "sheets", "keyframes", "clips", "music")  # archive.REMAKE: what a run may make again
BEATS_RANGE = (5, 60)  # pipeline.BEATS_RANGE: the beats a run may ask the Director for (or "story")
DEFAULTS = {"region": "us-east1", "job": "paperwing-run"}


def settings(cfg: dict | None = None) -> dict:
    """paperwing/store.json's "cloudRun" section (scripts/setup_cloud_run.sh prints it), with the project's id."""
    cfg = cfg or load_config() or {}
    cr = {**DEFAULTS, **(cfg.get("cloudRun") or {})}
    cr["project"] = cfg.get("project")
    cr["configured"] = bool(cfg.get("cloudRun") and cfg.get("project"))
    return cr


def execution_link(execution: str, cfg: dict | None = None) -> str:
    """The execution's page in the Cloud console (its tasks and logs)."""
    cr = settings(cfg)
    return f"{CONSOLE}/run/jobs/executions/details/{cr['region']}/{execution}/tasks?project={cr['project']}"


# ---------------------------------------------------------------------------------------------- inputs
def check_inputs(env: dict) -> dict:
    """A run's inputs, checked as the workflow's "Check inputs" step does. -> the normalized inputs; raises ValueError
    with a sentence for the person who started it."""
    film = (env.get("FILM") or "").strip()
    manifest = (env.get("MANIFEST") or "").strip()
    if film:
        if manifest:
            raise ValueError("give MANIFEST or FILM, not both")
        if not ID.match(film) or ".." in film:
            raise ValueError(f"not a film id: {film}")
    elif not MANIFEST.match(manifest) or ".." in manifest:
        raise ValueError("MANIFEST must be a Paperwing manifest in paperwing/runs/ (e.g. paperwing/runs/pw_red_r3.json)")
    area = (env.get("AREA") or "films").strip()
    if area not in ("films", "experiments"):
        raise ValueError("AREA must be films or experiments")
    experiment = (env.get("EXPERIMENT") or "").strip()
    if experiment and (not ID.match(experiment) or ".." in experiment):
        raise ValueError(f"not an experiment id: {experiment}")
    if experiment and area != "experiments":
        raise ValueError("EXPERIMENT is for AREA=experiments")
    frm = (env.get("FROM") or "").strip()
    if frm and (not FROM.match(frm) or ".." in frm):
        raise ValueError("FROM must be films/<id>[@N], experiments/<id>[@N], new or new:films/<id>[@N]")
    if frm and area != "experiments":
        raise ValueError("FROM is for AREA=experiments (a film run continues the film's latest version)")
    stages = [s for s in re.split(r"[\s,]+", env.get("PAPERWING_STAGES") or "") if s]
    bad = [s for s in stages if s not in STAGES]
    if bad:
        raise ValueError(f"not a stage: {', '.join(bad)} (stages: {' '.join(STAGES)})")
    retake = [s for s in re.split(r"[\s,]+", str(env.get("PAPERWING_RETAKE") or "")) if s]
    bad = [s for s in retake if not re.fullmatch(r"[0-9]{1,3}", s) or int(s) < 1]
    if bad:
        raise ValueError(f"not a beat number to retake: {', '.join(bad)} (e.g. 8 or \"3 8\")")
    remake = [s for s in re.split(r"[\s,]+", str(env.get("PAPERWING_REMAKE") or "")) if s]
    bad = [s for s in remake if s not in REMAKE]
    if bad:
        raise ValueError(f"not something a run makes again: {', '.join(bad)} (choose from {' '.join(REMAKE)})")
    remake = [k for k in REMAKE if k in remake]
    clips = [s for s in re.split(r"[\s,]+", str(env.get("PAPERWING_CLIPS") or "")) if s]
    bad = [s for s in clips if s not in CLIP_WORDS]
    if bad:
        raise ValueError(f"not a clip option: {', '.join(bad)} (options: {' '.join(CLIP_WORDS)})")
    review = str(env.get("PAPERWING_REVIEW") or "").strip().lower()
    if review and review not in REVIEW_MODES:
        raise ValueError(f"not a review mode: {review} (modes: {' '.join(REVIEW_MODES)})")
    if review in AS_IT_IS and (stages or retake or remake):
        raise ValueError(f"review {review} judges the film as it is: give no stages, retakes or remakes with it")
    beats = str(env.get("PAPERWING_BEATS") or "").strip().lower()
    if beats and beats != "story" and not (beats.isdigit() and BEATS_RANGE[0] <= int(beats) <= BEATS_RANGE[1]):
        raise ValueError(f"PAPERWING_BEATS must be a whole number of beats from {BEATS_RANGE[0]} to {BEATS_RANGE[1]}, "
                         f"or story (the whole manuscript)")
    beats = str(int(beats)) if beats.isdigit() else beats
    if beats and review in AS_IT_IS:
        raise ValueError(f"review {review} judges the film as it is: give no beats with it")
    note = (env.get("NOTE") or "").strip()
    if len(note) > 2000:
        raise ValueError("NOTE is too long (2000 characters at most)")
    dry, new, export_only = _yes(env.get("DRY_RUN")), _yes(env.get("NEW")), _yes(env.get("EXPORT_ONLY"))
    budget, minutes, mode, parallel = (str(env.get(k) or "").strip() for k in ("BUDGET_USD", "MINUTES", "MODE",
                                                                                "PAPERWING_PARALLEL"))
    if film:
        if experiment or frm or new:
            raise ValueError("a FILM run works on that film as the bucket has it: give no EXPERIMENT, FROM or NEW")
        if mode and mode not in MODES:
            raise ValueError(f"MODE must be one of {', '.join(MODES)}")
        if export_only and (stages or retake or remake or review or beats or mode == "fresh-rebuild"):
            raise ValueError("EXPORT_ONLY renders the film as it is: give no stages, retakes, remakes, review, beats or "
                             "rebuild")
        if budget:
            try:
                usd = float(budget)
            except ValueError:
                usd = -1.0
            if not 0 < usd <= MAX_RUN_USD:
                raise ValueError(f"BUDGET_USD must be a number of dollars above 0 and at most {MAX_RUN_USD:.0f}")
            budget = f"{usd:.2f}"
        elif not (dry or export_only):
            raise ValueError("a FILM run needs BUDGET_USD: the most it may spend")
        if minutes and not (minutes.isdigit() and 1 <= int(minutes) <= 170):
            raise ValueError("MINUTES must be a whole number of minutes from 1 to 170")
        if parallel and not (parallel.isdigit() and 1 <= int(parallel) <= 8):
            raise ValueError("PAPERWING_PARALLEL must be a whole number from 1 to 8")
    elif budget or minutes or mode or parallel or export_only:
        raise ValueError("BUDGET_USD, MINUTES, MODE, PAPERWING_PARALLEL and EXPORT_ONLY go with FILM (a manifest has "
                         "its own)")
    return {"MANIFEST": manifest, "AREA": area, "EXPERIMENT": experiment, "FROM": frm, "NOTE": note,
            "PAPERWING_STAGES": " ".join(stages),
            "PAPERWING_RETAKE": " ".join(str(b) for b in sorted({int(s) for s in retake})),
            "PAPERWING_CLIPS": " ".join(sorted(set(clips))), "PAPERWING_REVIEW": review,
            "DRY_RUN": "true" if dry else "false", "NEW": "true" if new else "false",
            "FILM": film, "BUDGET_USD": budget, "MINUTES": minutes, "MODE": mode, "PAPERWING_PARALLEL": parallel,
            "EXPORT_ONLY": "true" if export_only else "false", "PAPERWING_BEATS": beats,
            "PAPERWING_REMAKE": " ".join(remake)}


def workflow_inputs(env: dict) -> dict:
    """The Cloud Run workflow's inputs (.github/workflows/cloud-run.yml passes them as MANIFEST, DRY_RUN, AREA, EXPERIMENT,
    FROM, NOTE, STAGES, RETAKE, REMAKE, CLIPS, REVIEW, BEATS) as a run's inputs: from=new on a film means the film has nothing saved yet (NEW)."""
    area = (env.get("AREA") or "films").strip()
    frm = (env.get("FROM") or "").strip()
    new = area == "films" and frm == "new"
    return {"MANIFEST": env.get("MANIFEST") or "", "AREA": area, "EXPERIMENT": env.get("EXPERIMENT") or "",
            "FROM": "" if new else frm, "NOTE": env.get("NOTE") or "", "PAPERWING_STAGES": env.get("STAGES") or "",
            "PAPERWING_RETAKE": env.get("RETAKE") or "", "PAPERWING_CLIPS": env.get("CLIPS") or "",
            "PAPERWING_REVIEW": env.get("REVIEW") or "", "PAPERWING_BEATS": env.get("BEATS") or "",
            "PAPERWING_REMAKE": env.get("REMAKE") or "", "DRY_RUN": env.get("DRY_RUN") or "", "NEW": new}


def needs_deploy(deployed: str | None, ref: str = "HEAD", run=subprocess.run) -> tuple[bool, str]:
    """Whether the job must be deployed before a run of `ref` (a git commit of this checkout, which needs the history
    back to the deployed commit): yes when the job has no commit label, when its commit is not in this checkout, or
    when IMAGE_PATHS changed between the two. -> (deploy?, why)."""
    if not deployed:
        return True, "the job has no commit label (never deployed from GitHub): deploy"
    known = run(["git", "cat-file", "-e", f"{deployed}^{{commit}}"], capture_output=True)
    if known.returncode:
        return True, f"the job runs commit {deployed}, which this checkout does not have: deploy"
    diff = run(["git", "diff", "--quiet", deployed, ref, "--", *IMAGE_PATHS], capture_output=True)
    if diff.returncode == 0:
        return False, f"the job runs commit {deployed}; the pipeline has not changed since: no deploy needed"
    if diff.returncode == 1:
        return True, f"the job runs commit {deployed}; the pipeline changed since: deploy"
    return True, f"could not compare {deployed} with {ref} ({(diff.stderr or b'').decode().strip()}): deploy"


def _yes(v) -> bool:
    return str(v or "").strip().lower() in ("1", "true", "yes", "on")


def target_of(inputs: dict) -> tuple[str, str]:
    """The film or experiment a run saves to: films/<manifest name>, or experiments/<EXPERIMENT>; a FILM run, the film
    it names in its AREA."""
    if inputs.get("FILM"):
        return inputs.get("AREA") or "films", inputs["FILM"]
    name = os.path.basename(inputs["MANIFEST"])[:-len(".json")]
    if inputs.get("AREA") == "experiments":
        return "experiments", inputs.get("EXPERIMENT") or name
    return "films", name


# ---------------------------------------------------------------------------------------------- the API
class CloudRun:
    """The job's executions through the Cloud Run Admin API (v2) and their logs through Cloud Logging. `creds` is
    gcs.Credentials (anything with access_token()); `session` anything with requests.Session's `request`."""

    def __init__(self, cfg: dict | None = None, creds=None, session=None, timeout: float = 20.0):
        self.cfg = cfg or load_config() or {}
        self.cr = settings(self.cfg)
        if not self.cr["configured"]:
            raise StoreError(500, "Cloud Run is not set up: run scripts/setup_cloud_run.sh and add its \"cloudRun\" "
                                  "settings to paperwing/store.json")
        self.creds = creds or credentials_from_env(self.cfg)
        self._session = session
        self.timeout = timeout

    @property
    def session(self):
        if self._session is None:
            self._session = _session()
        return self._session

    @property
    def job_path(self) -> str:
        return f"projects/{self.cr['project']}/locations/{self.cr['region']}/jobs/{self.cr['job']}"

    def call(self, method: str, url: str, ok=(200,), **kw) -> dict:
        r = self.session.request(method, url, headers={"Authorization": f"Bearer {self.creds.access_token()}"},
                                 timeout=self.timeout, **kw)
        if r.status_code not in ok:
            status = r.status_code if r.status_code in (400, 401, 403, 404, 409, 429) else 502
            raise StoreError(status, f"Cloud Run: {_message(r)}")
        return r.json() if r.content else {}

    def start(self, inputs: dict) -> dict:
        """Start one execution with these inputs (check_inputs first). -> the execution as `view` gives it."""
        inputs = check_inputs(inputs)
        if inputs["AREA"] == "experiments" and not inputs["EXPERIMENT"] and not inputs["FILM"]:  # named here, so the
            # run can be found
            name = target_of(inputs)[1]
            inputs["EXPERIMENT"] = f"{name[:90]}-{secrets.token_hex(3)}"
        env = [{"name": k, "value": inputs[k]} for k in INPUTS]
        op = self.call("POST", f"{RUN_API}/{self.job_path}:run",
                       json={"overrides": {"containerOverrides": [{"env": env}], "taskCount": 1}})
        meta = op.get("metadata") or {}
        execution = (meta.get("name") or "").rsplit("/", 1)[-1]
        if not execution:
            raise StoreError(502, "Cloud Run started the job but did not name the execution")
        now = time.time()
        return self.view({**meta, "name": meta.get("name"), "createTime": meta.get("createTime")}, inputs, now)

    def deployed_commit(self) -> str | None:
        """The commit the job's image was built from (the deploy workflow labels the job with it)."""
        try:
            return (self.call("GET", f"{RUN_API}/{self.job_path}").get("labels") or {}).get("commit")
        except StoreError:
            return None

    def executions(self, limit: int = 50) -> list[dict]:
        """The job's newest executions (Cloud Run lists them newest first), as `view` gives them."""
        out, token = [], None
        while len(out) < limit:
            params = {"pageSize": min(100, limit - len(out))}
            if token:
                params["pageToken"] = token
            b = self.call("GET", f"{RUN_API}/{self.job_path}/executions", params=params)
            out += [self.view(e) for e in b.get("executions") or []]
            token = b.get("nextPageToken")
            if not token:
                break
        return out

    def execution(self, execution: str) -> dict:
        check_execution(execution)
        return self.view(self.call("GET", f"{RUN_API}/{self.job_path}/executions/{execution}"))

    def cancel(self, execution: str) -> dict:
        check_execution(execution)
        self.call("POST", f"{RUN_API}/{self.job_path}/executions/{execution}:cancel", json={})
        return self.execution(execution)

    def active(self, area: str, film: str, exclude: str | None = None) -> list[dict]:
        """Executions not finished yet that save to area/film (dry runs save nothing and do not count)."""
        return [e for e in self.executions(50) if e["status"] != "completed" and not e["dryRun"]
                and e["execution"] != exclude and e["target"] == f"{area}/{film}"]

    def logs(self, execution: str, limit: int = 300) -> list[str]:
        """The execution's log lines (oldest first), as Cloud Logging has them: a few seconds behind the run."""
        check_execution(execution)
        flt = (f'resource.type="cloud_run_job" AND resource.labels.job_name="{self.cr["job"]}" AND '
               f'labels."run.googleapis.com/execution_name"="{execution}"')
        b = self.call("POST", f"{LOGGING_API}/entries:list", json={
            "resourceNames": [f"projects/{self.cr['project']}"], "filter": flt, "orderBy": "timestamp desc",
            "pageSize": max(1, min(1000, limit))})
        lines = []
        for e in reversed(b.get("entries") or []):
            text = e.get("textPayload")
            if text is None and isinstance(e.get("jsonPayload"), dict):
                text = e["jsonPayload"].get("message") or json.dumps(e["jsonPayload"])
            if text is not None:
                lines.append(str(text).rstrip("\n"))
        return lines

    def view(self, e: dict, inputs: dict | None = None, now: float | None = None) -> dict:
        """An execution as the site follows runs (webapp/hosted.py run_before_save), with its inputs."""
        execution = (e.get("name") or "").rsplit("/", 1)[-1]
        if inputs is None:
            inputs = {}
            for c in ((e.get("template") or {}).get("containers") or [])[:1]:
                inputs = {v["name"]: v.get("value", "") for v in c.get("env") or [] if v.get("name") in INPUTS}
        manifest = inputs.get("MANIFEST") or None
        film = inputs.get("FILM") or None
        area = inputs.get("AREA") or "films"
        target = "/".join(target_of({**inputs, "AREA": area})) if manifest or film else None
        created = _epoch(e.get("createTime")) or now
        started = _epoch(e.get("startTime"))
        finished = _epoch(e.get("completionTime"))
        if finished:
            status = "completed"
            tasks = int(e.get("taskCount") or 1)
            conclusion = ("success" if int(e.get("succeededCount") or 0) >= tasks else
                          "cancelled" if int(e.get("cancelledCount") or 0) else "failure")
        else:
            status = "in_progress" if started or int(e.get("runningCount") or 0) else "queued"
            conclusion = None
        dry = _yes(inputs.get("DRY_RUN"))
        export_only = _yes(inputs.get("EXPORT_ONLY"))
        what = (f"{film}: " + ("render the film" if export_only else "Auto Produce") + " from the studio") if film \
            else manifest or execution
        title = (f"{what}{' (dry run)' if dry else ''}"
                 + (f" (experiment {inputs.get('EXPERIMENT') or film})" if area == "experiments" else ""))
        failed = next((c.get("message") for c in e.get("conditions") or []
                       if c.get("type") == "Completed" and c.get("state") == "CONDITION_FAILED"), None)
        return {"id": f"cr-{execution}", "execution": execution, "runner": "cloud-run", "manifest": manifest,
                "dryRun": dry, "area": area,
                "experiment": (inputs.get("EXPERIMENT") or film) if area == "experiments" else None, "from": inputs.get("FROM") or None, "note": inputs.get("NOTE") or None,
                "stages": inputs.get("PAPERWING_STAGES") or None, "retake": inputs.get("PAPERWING_RETAKE") or None,
                "remake": inputs.get("PAPERWING_REMAKE") or None,
                "clips": inputs.get("PAPERWING_CLIPS") or None, "review": inputs.get("PAPERWING_REVIEW") or None,
                "film": film, "budget": inputs.get("BUDGET_USD") or None, "mode": inputs.get("MODE") or None,
                "parallel": inputs.get("PAPERWING_PARALLEL") or None, "exportOnly": export_only,
                "beats": inputs.get("PAPERWING_BEATS") or None,
                "target": target, "status": status,
                "conclusion": conclusion, "message": failed, "url": execution_link(execution, self.cfg),
                "logs": e.get("logUri"), "created": created, "started": started, "updated": finished or started,
                "title": title}


def check_execution(execution: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", execution or ""):
        raise StoreError(400, f"not an execution name: {execution!r}")


# ---------------------------------------------------------------------------------------------- command line
def _when(t: float | None) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(t)) + "Z" if t else "-"


def _line(e: dict) -> str:
    state = e["status"] if e["status"] != "completed" else e["conclusion"]
    took = ""
    if e["started"] and e["updated"] and e["status"] == "completed":
        took = f" {int(e['updated'] - e['started']) // 60} min"
    return f"{e['execution']:<24} {state:<11}{took:<8} {_when(e['created'])}  {e['title']}"


def main(argv=None, cloud: CloudRun | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m paperwing.cloudrun", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="start a run of a Paperwing manifest on Cloud Run")
    s.add_argument("manifest")
    s.add_argument("--area", default="films", choices=("films", "experiments"))
    s.add_argument("--experiment", default="")
    s.add_argument("--from", dest="frm", default="")
    s.add_argument("--note", default="")
    s.add_argument("--stages", default="")
    s.add_argument("--retake", default="", help="beats whose clips to make again, e.g. \"8\" or \"3 8\"")
    s.add_argument("--remake", default="", help="what to make again for the whole film, e.g. \"sheets keyframes\"")
    s.add_argument("--clips", default="", help="how the run's clips are asked for: no-sheets, settle, heroic, "
                                               "native (with a clip_model), any together "
                                               "(default: Paperwing's request)")
    s.add_argument("--review", default="", help="on (review the film when the run ends), free (only the free checks), "
                                                "only (review the film as it is, nothing else), again (ask the clip "
                                                "judge again about every clip), pairs (judge each clip beside the "
                                                "manifest's compare_with version's); default: the manifest's")
    s.add_argument("--beats", default="", help="ask the Director for about N beats (5-60), or story (the whole "
                                               "manuscript), when the run makes a storyboard; default: the manifest's")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--new", action="store_true", help="the film (or the experiment's start) has nothing saved yet, "
                                                      "and that is intended: start it from scratch")
    s.add_argument("--check", action="store_true", help="check the inputs and say where the run would save; start "
                                                        "nothing (needs no Google sign-in)")
    s = sub.add_parser("dispatch", help="the Cloud Run workflow: start the run its inputs (environment variables) describe")
    s.add_argument("--check", action="store_true", help="check them and say where the run would save; start nothing")
    s = sub.add_parser("needs-deploy", help="exit 0 and print whether the job runs other code than this checkout "
                                            "(writes deploy=true|false to GITHUB_OUTPUT)")
    s.add_argument("--ref", default="HEAD")
    s = sub.add_parser("list")
    s.add_argument("--limit", type=int, default=20)
    for name in ("status", "logs", "wait", "cancel"):
        s = sub.add_parser(name)
        s.add_argument("execution")
        if name == "logs":
            s.add_argument("--tail", type=int, default=200)
        if name == "wait":
            s.add_argument("--minutes", type=float, default=240.0)
    a = ap.parse_args(argv)
    try:
        run = None
        if a.cmd == "start":
            run = {"MANIFEST": a.manifest, "AREA": a.area, "EXPERIMENT": a.experiment, "FROM": a.frm, "NOTE": a.note,
                   "PAPERWING_STAGES": a.stages, "PAPERWING_RETAKE": a.retake, "PAPERWING_CLIPS": a.clips,
                   "PAPERWING_REVIEW": a.review, "PAPERWING_BEATS": a.beats, "PAPERWING_REMAKE": a.remake,
                   "DRY_RUN": a.dry_run, "NEW": a.new}
        elif a.cmd == "dispatch":
            run = workflow_inputs(os.environ)
        if run is not None and a.check:
            inputs = check_inputs(run)
            if not os.path.isfile(inputs["MANIFEST"]):
                raise ValueError(f"no such manifest: {inputs['MANIFEST']}")
            area, film = target_of(inputs)
            print(f"ok: {inputs['MANIFEST']} -> {area}/{film}" + (" (dry run)" if inputs["DRY_RUN"] == "true" else "")
                  + (f"; retaking the clip of beat {inputs['PAPERWING_RETAKE']}" if inputs["PAPERWING_RETAKE"] else "")
                  + (f"; making again: {inputs['PAPERWING_REMAKE']}" if inputs["PAPERWING_REMAKE"] else "")
                  + (f"; clips: {inputs['PAPERWING_CLIPS']}" if inputs["PAPERWING_CLIPS"] else "")
                  + (f"; review: {inputs['PAPERWING_REVIEW']}" if inputs["PAPERWING_REVIEW"] else "")
                  + (f"; beats: {inputs['PAPERWING_BEATS']}" if inputs["PAPERWING_BEATS"] else ""))
            return 0
        cloud = cloud or CloudRun()
        if a.cmd == "needs-deploy":
            deploy, why = needs_deploy(cloud.deployed_commit(), a.ref)
            print(why)
            out = os.environ.get("GITHUB_OUTPUT")
            if out:
                with open(out, "a", encoding="utf-8") as f:
                    f.write(f"deploy={'true' if deploy else 'false'}\n")
            return 0
        if run is not None:
            e = cloud.start(run)
            print(f"started {e['execution']}: {e['title']}\n  saves to {e['target']}\n  {e['url']}")
            commit = cloud.deployed_commit()
            print(f"  the job runs commit {commit}" if commit else
                  "  (the job has no commit label: it is not deployed yet, or was deployed by hand)")
            out = os.environ.get("GITHUB_OUTPUT")
            if out:
                with open(out, "a", encoding="utf-8") as f:
                    f.write(f"execution={e['execution']}\nurl={e['url']}\n")
        elif a.cmd == "list":
            for e in cloud.executions(a.limit):
                print(_line(e))
        elif a.cmd == "status":
            e = cloud.execution(a.execution)
            print(_line(e))
            print(f"  saves to {e['target']}\n  {e['url']}")
            if e["message"]:
                print(f"  {e['message']}")
            return 0 if e["conclusion"] in (None, "success") else 1
        elif a.cmd == "logs":
            for line in cloud.logs(a.execution, a.tail):
                print(line)
        elif a.cmd == "wait":
            deadline = time.time() + a.minutes * 60
            while True:
                e = cloud.execution(a.execution)
                if e["status"] == "completed":
                    print(_line(e))
                    return 0 if e["conclusion"] == "success" else 1
                if time.time() > deadline:
                    print(f"{a.execution} is still {e['status'].replace('_', ' ')}")
                    return 2
                time.sleep(30)
        elif a.cmd == "cancel":
            print(_line(cloud.cancel(a.execution)))
    except ValueError as e:
        print(f"[cloudrun] {e}", file=sys.stderr)
        return 2
    except StoreError as e:
        print(f"[cloudrun] {e.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
