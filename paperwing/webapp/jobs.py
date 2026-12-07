"""Background jobs for the studio app: paid stage runs (only with GEMINI_API_KEY) and the free film export.

One job at a time per project; its log lines are kept in memory and polled by the page.
"""
from __future__ import annotations

import inspect
import os
import threading
import time
import traceback
import uuid

from .model import MOODS, Folder

STAGE_ORDER = ("storyboard", "voices", "sheets", "keyframes", "videos", "music")
try:
    from ..studio import MODES
except Exception:  # the viewer still works without the pipeline's dependencies
    MODES = ("smart-complete", "fresh-rebuild")

CLIENT_FACTORY = None  # tests put a fake Gemini here: a callable(ledger=, log=) -> genai.Client

# Rough prices, the same figures the manifest estimate uses (manifest.estimate imports them; genai.PRICES list prices,
# Omni and hydrogen estimated).
CLIP_USD_PER_SEC = 12.0 * 5792 / 1e6
IMAGE_USD = 0.045
CUE_USD = 0.04
STORYBOARD_USD = 0.6
VOICE_SESSION_USD = 0.12


class Job:
    def __init__(self, key: str, kind: str, label: str):
        self.id = uuid.uuid4().hex[:12]
        self.key = key
        self.kind = kind
        self.label = label
        self.status = "running"
        self.lines: list[str] = []
        self.started = time.time()
        self.finished: float | None = None
        self.result: dict = {}
        self._lock = threading.Lock()

    def log(self, msg):
        with self._lock:
            for line in str(msg).splitlines() or [""]:
                self.lines.append(line)
            if len(self.lines) > 5000:
                self.lines = self.lines[-5000:]

    def view(self, since: int = 0) -> dict:
        with self._lock:
            return {"id": self.id, "key": self.key, "kind": self.kind, "label": self.label, "status": self.status,
                    "started": self.started, "finished": self.finished, "result": self.result,
                    "total": len(self.lines), "since": since, "lines": self.lines[since:]}


class Jobs:
    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()

    def running_for(self, key: str) -> Job | None:
        with self.lock:
            return next((j for j in self.jobs.values() if j.key == key and j.status == "running"), None)

    def latest_for(self, key: str) -> Job | None:
        with self.lock:
            js = [j for j in self.jobs.values() if j.key == key]
        return max(js, key=lambda j: j.started) if js else None

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def start(self, key: str, kind: str, label: str, fn) -> Job:
        with self.lock:
            if any(j.key == key and j.status == "running" for j in self.jobs.values()):
                raise RuntimeError("a job is already running for this project")
            job = Job(key, kind, label)
            self.jobs[job.id] = job

        def target():
            try:
                job.result = fn(job) or {}
                if job.status == "running":
                    job.status = "done"
            except Exception as e:  # report every failure in the log; nothing is retried
                job.log(f"[error] {e}")
                job.log(traceback.format_exc(limit=4))
                job.status = "error"
            finally:
                job.finished = time.time()
        threading.Thread(target=target, name=f"studio-{kind}-{key}", daemon=True).start()
        return job


def has_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def estimate_run(project: dict, derived: dict, stages: list[str], mode: str) -> dict:
    """What a run of these stages would make and roughly cost (Complete Missing Steps skips what is fresh)."""
    lang = project.get("language") or "en"
    items, usd = [], 0.0
    fresh = mode == "fresh-rebuild"
    if fresh and "storyboard" in stages:
        try:
            from ..manifest import estimate as manifest_estimate
            est = manifest_estimate(project, mode, stages=stages)
            items = [f"new storyboard from the manuscript: about {est['beats']} beats"]
            if est["images"]:
                items.append(f"about {est['images']} images (cast sheets and keyframes)")
            if est["video_seconds"]:
                items.append(f"about {est['video_seconds']} s of Omni video")
            extra = [x for x, on in (("voices", "voices" in stages), ("mood cues", est["cues"])) if on]
            if extra:
                items.append(f"{' and '.join(extra)} for every beat")
            return {"usd": est["usd"], "items": items,
                    "note": "manifest.estimate for a fresh rebuild (the same figure a manifest dry run prints)"}
        except Exception:
            pass
    scenes = derived["scenes"]
    if "storyboard" in stages and (fresh or not project.get("scenes")):
        items.append("storyboard (Director, with search grounding)" if project.get("useSearchGrounding") is not False
                     else "storyboard (Director)")
        usd += STORYBOARD_USD
    if "voices" in stages:
        n = len(scenes) if fresh else sum(1 for s in scenes if s["voice"]["state"] in ("missing", "redo"))
        if n:
            items.append(f"One-Take narration for {n} beat{'s' * (n != 1)}")
            usd += VOICE_SESSION_USD
    if "sheets" in stages:
        chars = project.get("characters") or []
        n = len(chars) if fresh else sum(1 for c in chars if not c.get("referenceSheetImage"))
        if not chars and (fresh or not project.get("referenceSheetImage")):
            n = 1
        if n:
            items.append(f"{n} cast sheet{'s' * (n != 1)}")
            usd += n * IMAGE_USD
    if "keyframes" in stages:
        n = len(scenes) if fresh else sum(1 for s in scenes if s["keyframe"]["state"] == "missing")
        if n:
            items.append(f"{n} keyframe{'s' * (n != 1)}")
            usd += n * IMAGE_USD
    if "videos" in stages:
        todo = [s for s in scenes if fresh or s["clip"]["state"] in ("missing", "redo")]
        secs = sum(s["clip"]["target"] for s in todo)
        if todo:
            items.append(f"{len(todo)} Omni clip{'s' * (len(todo) != 1)}, about {secs} s of video")
            usd += secs * CLIP_USD_PER_SEC
    if "music" in stages:
        used = derived["usedMoods"]
        n = len(used) if fresh else sum(1 for m in used if derived["cues"][m]["state"] == "missing")
        if n:
            items.append(f"{n} mood cue{'s' * (n != 1)}")
            usd += n * CUE_USD
    del lang
    return {"usd": round(usd, 2), "items": items or ["nothing to make: every selected stage is done"],
            "note": "rough: list prices per call, Omni and hydrogen prices are estimates"}


def run_stages(folder: Folder, stages: list[str], mode: str, budget_usd: float | None, minutes: float | None):
    """The job body for a paid run: the port's Auto Produce over the chosen stages, with a spend cap for this run."""
    def body(job: Job):
        from ..genai import Client, Ledger, StopRun
        from ..studio import Studio, run
        ledger = Ledger(os.path.join(folder.path, "spend.json"))
        before = ledger.total
        if budget_usd is not None:
            ledger.budget = before + float(budget_usd)
        if minutes:
            ledger.deadline = time.time() + float(minutes) * 60
        job.log(f"[studio] {', '.join(stages)} ({mode}); spent so far ${before:.2f}"
                + (f"; cap for this run ${float(budget_usd):.2f}" if budget_usd is not None else ""))
        ai = (CLIENT_FACTORY or Client)(ledger=ledger, log=job.log)
        studio = Studio.open(folder.path, ai, job.log)
        kwargs = {}
        params = inspect.signature(run).parameters
        if "mode" in params:
            kwargs["mode"] = mode
        elif mode != "smart-complete":
            raise RuntimeError("this version of paperwing.studio.run has no fresh-rebuild mode")
        try:
            run(studio, tuple(s for s in STAGE_ORDER if s in stages), **kwargs)
        except StopRun as e:
            job.log(f"[stopped] {e}")
            job.status = "stopped"
        spent = round(ledger.total - before, 4)
        job.log(f"[studio] spent ${spent:.2f} this run, ${ledger.total:.2f} in all")
        return {"spent_usd": spent}
    return body


def export_film(folder: Folder, slug: str):
    def body(job: Job):
        from ..cinema import export_story_film
        webm = os.path.join(folder.path, f"{slug}.webm")
        mp4 = os.path.join(folder.path, f"{slug}.mp4")
        job.log(f"[export] {slug}: WebM and MP4 (free; drawn locally)")
        export_story_film(folder.path, webm, mp4, job.log)
        job.log("[export] done")
        return {"files": [os.path.basename(webm), os.path.basename(mp4)]}
    return body


__all__ = ["Job", "Jobs", "MODES", "MOODS", "STAGE_ORDER", "estimate_run", "export_film", "has_key", "run_stages"]
