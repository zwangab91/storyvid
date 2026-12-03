"""Run the Paperwing port from an asset manifest ("kind": "paperwing"), as storyvid's "Generate assets" workflow does.

    {
      "kind": "paperwing",
      "pilot": "pilot-jingwei",                       # one of Paperwing's pilots, with its own storyboard
      "custom": {"title": "...", "nativeTitle": "...", "language": "en", "source": "tortoise_and_hare.txt"},
      "mode": "fresh-rebuild",                        # Auto Produce mode: "smart-complete" (default) keeps a pilot's
                                                      # storyboard; "fresh-rebuild" re-runs the Director on the
                                                      # manuscript and makes everything new (first run only)
      "budget_usd": 12,                               # stop starting paid calls past this spend
      "minutes": 150,                                 # ... or after this long, so the run can save and be resumed
      "export": true                                  # render the film (WebM as Paperwing exports it, plus MP4)
    }

Give either "pilot" or "custom" ("source" is relative to the manifest). The output folder holds project.json, media/,
spend.json and the film; running the manifest again resumes and pays only for what is missing (a fresh rebuild that
stopped part-way continues as "smart-complete", so nothing already made is paid for twice).
"""
from __future__ import annotations

import json
import os
import time

from .genai import Client, Ledger, StopRun
from .measure import estimate_speech_seconds
from .studio import MODES, Studio, custom_project, pilot_project, run as run_studio


class ManifestError(Exception):
    pass


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("kind") != "paperwing":
        raise ManifestError("not a paperwing manifest")
    if bool(m.get("pilot")) == bool(m.get("custom")):
        raise ManifestError('give exactly one of "pilot" or "custom"')
    if m.get("mode", "smart-complete") not in MODES:
        raise ManifestError(f'"mode" must be one of {list(MODES)}')
    m["_dir"] = os.path.dirname(os.path.abspath(path))
    return m


def new_project(m: dict) -> dict:
    if m.get("pilot"):
        return pilot_project(m["pilot"])
    c = m["custom"]
    with open(os.path.join(m["_dir"], c["source"]), encoding="utf-8") as f:
        text = f.read().strip()
    return custom_project(c["title"], c.get("nativeTitle") or c["title"], c.get("language", "en"), text)


def run_mode(m: dict, project: dict) -> str:
    """The manifest's Auto Produce mode for this run: a fresh rebuild happens once per output folder."""
    mode = m.get("mode", "smart-complete")
    if mode == "fresh-rebuild" and (project.get("autoProduce") or {}).get("mode") == "fresh-rebuild":
        return "smart-complete"
    return mode


def estimate(project: dict, mode: str = "smart-complete") -> dict:
    lang = project["language"]
    storyboard = mode == "fresh-rebuild" or not project.get("isPilot")
    if not storyboard:
        secs = [estimate_speech_seconds(s["narrationText"], lang) for s in project["scenes"]]
    else:  # the Director aims at 5–8 beats of 6–10 s (more for a long manuscript)
        total = estimate_speech_seconds(project["sourceText"], lang)
        secs = [8.0] * max(5, round(total / 8.0))
    video = sum(min(15, s + 1) for s in secs)
    images = len(secs) + len(project.get("characters") or []) + (3 if storyboard else 0)
    usd = video * 12.0 * 5792 / 1e6 + images * 0.045 + 0.6 + 0.12
    return {"beats": len(secs), "video_seconds": round(video), "images": images, "usd": round(usd, 2)}


def run(manifest_path: str, out_dir: str, dry_run: bool = False, api_key: str | None = None, log=print) -> dict:
    m = load(manifest_path)
    os.makedirs(out_dir, exist_ok=True)
    pj = os.path.join(out_dir, "project.json")
    fresh = not os.path.isfile(pj)
    project = new_project(m) if fresh else json.load(open(pj, encoding="utf-8"))
    mode = run_mode(m, project)
    est = estimate(project, mode)
    budget = m.get("budget_usd")
    log(f"[paperwing] {project['title']} ({project['nativeTitle']}), {'pilot ' + project['id'] if project.get('isPilot') else 'custom story'}, {mode}: "
        f"about {est['beats']} beats, {est['video_seconds']} s of Omni video, {est['images']} images; "
        f"estimated ${est['usd']:.2f}" + (f", budget ${budget:.2f}" if budget else ""))
    if dry_run:
        return {"estimated_usd": est["usd"], "spent_usd": 0.0}
    minutes = float(os.environ.get("PAPERWING_MINUTES") or m.get("minutes") or 0) or None
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60 if minutes else None)
    before = ledger.total
    ai = Client(api_key=api_key, ledger=ledger, log=log)
    studio = Studio(project, out_dir, ai, log) if fresh else Studio.open(out_dir, ai, log)
    stopped = None
    try:
        run_studio(studio, mode=mode)
    except StopRun as e:
        stopped = str(e)
        log(f"[paperwing] stopped: {e}. Run the manifest again to continue.")
    p = studio.p
    done = all(s.get("videoClipUrl") for s in p["scenes"])
    log(f"[paperwing] {len(p['scenes'])} beats, {sum(1 for s in p['scenes'] if s.get('videoClipUrl'))} clips; "
        f"spent ${ledger.total - before:.2f} this run, ${ledger.total:.2f} in all")
    if m.get("export", True) and done and not stopped:
        slug = p["slug"]
        try:
            from .cinema import export_story_film
            export_story_film(out_dir, os.path.join(out_dir, f"{slug}.webm"), os.path.join(out_dir, f"{slug}.mp4"), log)
        except Exception as e:  # the paid work is saved either way; the film can be exported again locally
            log(f"[paperwing] export failed: {e}")
    return {"estimated_usd": est["usd"], "spent_usd": round(ledger.total - before, 4), "stopped": stopped}
