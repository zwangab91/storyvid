"""What the site's Generate buttons start: Paperwing's Auto Produce and the Screening Room's .mp4 render as runs of the
Cloud Run job, and tickets for the studio's Gemini service, which makes one scene's picture, clip or sound at a time.

  POST /api/ui/run/estimate  {key, mode, review}           what Auto Produce would make and pay for, and a budget;
                                                           with a new storyboard, the same for each Film length
  POST /api/ui/run/start     {key, kind, mode, budget, review, parallel, beats, draftGen, force}
                                                           kind "produce": Auto Produce on Cloud Run (the job's FILM
                                                           run, paperwing/job.py); "export": render the film (.mp4 and
                                                           .webm) from its clips, at no cost. The film's draft is saved
                                                           as a version first: a run works on the film as saved.
  GET  /api/ui/run?key=                                    the film's newest run, its progress (the run's checkpoint in
                                                           the bucket: the film as the run has it so far) and its log
  POST /api/ui/run/cancel    {key, execution}              stop the run (what it made is saved; no version is made)
  POST /api/ui/ticket        {key}                         a ticket for the Gemini service (paperwing/ticket.py)
  POST /api/ui/fix-budget    {key, capUsd}                 what the film's one-scene fixes may spend (paperwing/fixes.py)

Every write needs the studio password (the edit role): the view password can read progress, never spend. A film that
is locked as Golden Master starts nothing, and while a run of a film is going no ticket is given for it (the run's
version would go on top of what a fix made).
"""
from __future__ import annotations

import json
import math
import os
import time

from .. import cloudrun as CR
from .. import fixes, ticket
from .. import gcs as G
from ..estimate import estimate, review_planned_usd
from .bucket import BucketFolder
from .cloud_library import refuse_if_locked
from .paperwing_ui import BadSave, PaperwingUI

MODES = ("smart-complete", "fresh-rebuild")
PARALLEL = 3  # Auto Produce on the site overlaps independent calls three at a time (a deviation: Paperwing makes one
             # call at a time); the dialog can turn it off
# The dialog's Film length, when the run makes a storyboard: how many beats the Director is asked for (a run's "beats",
# a deviation; paperwing/manifest.py): "story", as many as the story text needs (pipeline.story_beats: a beat for about
# every 8 s of it read aloud), or None, Paperwing's "5 to 8", which condenses any text into a film of about a minute
LENGTHS = ("story", None)
BEAT_SEC = 9  # about how long a beat runs in the film (Dec 9 films: 8.6 s), for the dialog's minutes
LOG_LINES = 12
LOG_EVERY = 10.0  # seconds between reads of a run's log (Cloud Logging allows 60 reads a minute per project)
_logs: dict[str, tuple[float, list[str]]] = {}


def service_url(cfg: dict) -> str | None:
    """The Gemini service's address: PAPERWING_SERVICE_URL, else Cloud Run's address for it."""
    if os.environ.get("PAPERWING_SERVICE_URL"):
        return os.environ["PAPERWING_SERVICE_URL"].rstrip("/")
    cr = cfg.get("cloudRun") or {}
    if not (cr.get("service") and cfg.get("projectNumber") and cr.get("region")):
        return None
    return f"https://{cr['service']}-{cfg['projectNumber']}.{cr['region']}.run.app"


def _priced(est: dict, review: bool) -> dict:
    """An estimate with its review, total and suggested budget: room for the estimate's error (a clip's length, a
    retried pickup), a third more, at least a dollar more, rounded up to the next 50 cents."""
    review_usd = review_planned_usd(est["beats"]) if review else 0.0
    total = round(est["usd"] + review_usd, 2)
    suggested = min(CR.MAX_RUN_USD, max(1.0, math.ceil(max(total * 4 / 3, total + 1.0) * 2) / 2))
    return {"estimate": est, "reviewUsd": round(review_usd, 2), "totalUsd": total, "suggestedBudgetUsd": suggested}


def _money(v, what: str, top: float) -> float:
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 < v <= top or math.isnan(v):
        raise BadSave(400, f"{what} must be a number of dollars above 0 and at most {top:.0f}.")
    return round(float(v), 2)



def _spent(rec: dict | None) -> float:
    """What a version's (or a checkpoint's) spend.json adds up to: the sum of its calls."""
    try:
        spend = json.loads(((rec or {}).get("records") or {}).get("spend.json") or "{}")
        return sum(float(c.get("usd") or 0) for c in spend.get("calls") or [])
    except (ValueError, TypeError, AttributeError):
        return 0.0

class Runs:
    def __init__(self, ui: PaperwingUI):
        self.ui = ui
        self.app = ui.app

    # ------------------------------------------------------------------ helpers
    def _film(self, key) -> BucketFolder:
        return self.ui._film(key)

    def _project(self, f: BucketFolder) -> tuple[dict, bool]:
        """The film as a run would start it: its draft (saved as a version before the run starts), else its latest
        version. -> (project, has a draft)."""
        d, _ = self.ui.draft_of(f)
        rec = d if d is not None else f.rec
        return json.loads((rec.get("records") or {}).get("project.json") or "{}"), d is not None

    def _active(self, f: BucketFolder) -> dict | None:
        try:
            return self.app.run_before_save(f.key)
        except G.StoreError as e:
            raise BadSave(503, f"Could not check whether a run of this film is going ({e.message}); try again in a "
                               "minute.")

    # ------------------------------------------------------------------ Auto Produce
    def estimate(self, body: dict, role) -> dict:
        f = self._film(body.get("key"))
        mode = body.get("mode") if body.get("mode") in MODES else "smart-complete"
        project, draft = self._project(f)
        if not project.get("scenes") and not project.get("sourceText"):
            raise BadSave(400, "This story has no text to make a film from yet.")
        review = body.get("review") is not False
        est = _priced(estimate(project, mode), review)
        spent = round(sum(float(c.get("usd") or 0) for c in json.loads(
            (f.rec.get("records") or {}).get("spend.json") or "{}").get("calls", [])), 2)
        out = {"key": f.key, "film": f.film, "mode": mode, **est, "maxBudgetUsd": CR.MAX_RUN_USD,
               "draft": draft, "spentUsd": spent, "parallel": PARALLEL, "latest": f.version}
        if est["estimate"]["storyboard"]:  # the Director will be asked: what each Film length would make and cost
            out["lengths"] = [{"beats": b, **(est if b is None else _priced(estimate(project, mode, beats=b), review))}
                              for b in LENGTHS]
            for x in out["lengths"]:
                x["minutes"] = round((x["estimate"]["beats"] * BEAT_SEC + 6) / 60, 1)
        return out

    def start(self, body: dict, role) -> dict:
        app = self.app
        self.ui._editor(role)
        f = self._film(body.get("key"))
        refuse_if_locked(app.st, f.area, f.film)
        kind = body.get("kind")
        if kind not in ("produce", "export"):
            raise BadSave(400, "kind is produce (Auto Produce) or export (render the film)")
        active = self._active(f)
        if active:
            raise BadSave(409, "A run of this film is going already.", job=app.run_view(active, f.key))
        inputs = {"FILM": f.film, "AREA": "films"}
        if kind == "produce":
            mode = body.get("mode") if body.get("mode") in MODES else "smart-complete"
            budget = _money(body.get("budget"), "The budget", CR.MAX_RUN_USD)
            parallel = body.get("parallel", PARALLEL)
            if parallel not in (1, 2, 3, 4) or isinstance(parallel, bool):
                raise BadSave(400, "parallel is 1 to 4")
            review = "on" if body.get("review") is not False else ""
            beats = body.get("beats")
            if beats not in LENGTHS:
                raise BadSave(400, 'beats is "story" (as many as the story text needs) or null (Paperwing\'s 5 to 8)')
            inputs.update(BUDGET_USD=f"{budget:.2f}", MODE=mode, PAPERWING_REVIEW=review,
                          PAPERWING_PARALLEL=str(parallel) if parallel > 1 else "",
                          PAPERWING_BEATS="" if beats is None else str(beats),
                          NOTE=f"Auto Produce from the studio ({mode}, budget ${budget:.2f}"
                               + (", beats from the story text" if beats else "") + ")")
        else:
            project, _ = self._project(f)
            missing = [s.get("index") or i + 1 for i, s in enumerate(project.get("scenes") or [])
                       if not s.get("videoClipUrl")]
            if not project.get("scenes") or missing:
                raise BadSave(400, "Every beat needs its clip before the film can be rendered" +
                              (f" (beat {', '.join(str(m) for m in missing[:6])} has none)." if missing else "."))
            inputs.update(EXPORT_ONLY="true", NOTE="Render the film from the studio")
        saved = None
        d, gen = self.ui.draft_of(f)
        if d is not None:  # the run works on the film as saved: the draft becomes its next version first
            got = self.ui.commit({"key": f.key, "draftGen": body.get("draftGen", gen), "force": body.get("force"),
                                  "label": "before Auto Produce" if kind == "produce" else "before rendering"}, role)
            saved = got.get("version")
        try:
            run = app.cloud.start(inputs)
        except ValueError as e:
            raise BadSave(400, str(e))
        with app._cloud_lock:
            app._cloud_runs = None  # the next look at the runs sees this one
        return {"key": f.key, "run": run, "savedVersion": saved}

    def status(self, key: str) -> dict:
        app = self.app
        f = self._film(key)
        try:
            runs = [r for r in app.cloud_runs(4.0) if r.get("target") == f"{f.area}/{f.film}" and not r["dryRun"]]
        except G.StoreError as e:
            if e.status not in (403, 404):
                raise
            runs = []
        run = runs[0] if runs else None
        out = {"key": f.key, "latest": f.version, "run": run, "active": bool(run and run["status"] != "completed")}
        if run and out["active"]:
            cp, _ = app.st.working(app.st.checkpoint_object(f.area, f.film))
            if cp and cp.get("state") == "open":
                out["progress"] = self._progress(f, cp)
            out["log"] = self._log(run["execution"])
        return out

    def _progress(self, f: BucketFolder, cp: dict) -> dict:
        """What the run has made so far, from its checkpoint: the film as the run has it, with links to the files it
        has uploaded (a file not uploaded yet is null, as one not made), so the page can show it on every screen while
        the run goes; what this run has spent (spend.json goes on from the version the run started from, so the film's
        total less that version's) and the film's total."""
        app = self.app
        base = cp.get("base") or 0
        cf = BucketFolder(app.st, f.area, f.film, {**cp, "version": base}, app.pilot_url)
        try:
            project = self.ui.links(cf, cf.load())
        except (FileNotFoundError, ValueError, TypeError, AttributeError):
            project = None
        start = f.rec if base == f.version else (app.st.record(f.area, f.film, base) if base else None)
        total = _spent(cp)
        return {"saved": cp.get("saved"), "what": cp.get("what"), "base": base, "project": project,
                "spentUsd": round(max(0.0, total - _spent(start)), 2), "filmSpentUsd": round(total, 2)}

    def _log(self, execution: str) -> list[str]:
        got = _logs.get(execution)
        if got and time.time() - got[0] < LOG_EVERY:
            return got[1]
        try:
            lines = [line for line in self.app.cloud.logs(execution, 60) if line.strip()][-LOG_LINES:]
        except G.StoreError:
            lines = got[1] if got else []
        if len(_logs) > 50:
            _logs.clear()
        _logs[execution] = (time.time(), lines)
        return lines

    def cancel(self, body: dict, role) -> dict:
        app = self.app
        self.ui._editor(role)
        f = self._film(body.get("key"))
        execution = str(body.get("execution") or "")
        run = next((r for r in app.cloud_runs(0.0) if r["execution"] == execution), None)
        if run is None or run.get("target") != f"{f.area}/{f.film}":
            raise BadSave(404, "no such run of this film")
        if run["status"] == "completed":
            return {"key": f.key, "run": run}
        try:
            got = app.cloud.cancel(execution)
        except ValueError as e:
            raise BadSave(400, str(e))
        with app._cloud_lock:
            app._cloud_runs = None
        return {"key": f.key, "run": got}

    # ------------------------------------------------------------------ one-scene fixes
    def ticket(self, body: dict, role) -> dict:
        app = self.app
        self.ui._editor(role)
        f = self._film(body.get("key"))
        refuse_if_locked(app.st, f.area, f.film)
        url = service_url(getattr(app.st.b.creds, "cfg", None) or G.load_config() or {})
        if not url:
            raise BadSave(503, "The studio's Gemini service is not set up yet (scripts/setup_cloud_run.sh).")
        active = self._active(f)
        if active:
            raise BadSave(409, "A run of this film is going: its version comes first. Generate after it finishes.",
                          job=app.run_view(active, f.key))
        creds = app.st.b.creds
        token, expires = ticket.issue(creds.sign, creds.service_account, f.area, f.film)
        led, _ = fixes.read(app.st.b, f.area, f.film)
        return {"key": f.key, "token": token, "expires": expires, "url": url, "budget": fixes.summary(led)}

    def fix_budget(self, body: dict, role) -> dict:
        app = self.app
        f = self._film(body.get("key"))
        if "capUsd" not in body:  # a read: what the fixes have spent
            led, _ = fixes.read(app.st.b, f.area, f.film)
            return {"key": f.key, "budget": fixes.summary(led)}
        self.ui._editor(role)
        cap = body.get("capUsd")
        if not isinstance(cap, (int, float)) or isinstance(cap, bool) or not 0 <= cap <= fixes.MAX_CAP:
            raise BadSave(400, f"The fix budget must be between $0 and ${fixes.MAX_CAP:.0f}.")
        led = fixes.set_cap(app.st.b, f.area, f.film, float(cap), by="studio")
        return {"key": f.key, "budget": fixes.summary(led), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


__all__ = ["Runs", "service_url"]
