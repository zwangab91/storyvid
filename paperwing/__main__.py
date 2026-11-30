"""Command line for the Paperwing Studio port.

    python -m paperwing new  OUT --pilot pilot-jingwei
    python -m paperwing new  OUT --title "The Tortoise and the Hare" --language en --source story.txt
    python -m paperwing run  OUT [--stages storyboard,voices,sheets,keyframes,videos,music] [--budget 12] [--minutes 160]
    python -m paperwing export OUT [--webm film.webm] [--mp4 film.mp4]
    python -m paperwing status OUT

`run` needs GEMINI_API_KEY. It runs the studio's stages in order, skipping what is already done, so running it again
after a stop (budget, time limit, an error) carries on where it left off. Spend is logged to OUT/spend.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from .genai import Client, Ledger, StopRun
from .studio import STAGES, Studio, custom_project, pilot_project, run


def _log(msg):
    print(msg, flush=True)


def cmd_new(a):
    if os.path.isfile(os.path.join(a.out, "project.json")) and not a.force:
        _log(f"{a.out}/project.json exists; keeping it (use --force to start over)")
        return
    if a.pilot:
        project = pilot_project(a.pilot)
    else:
        with open(a.source, encoding="utf-8") as f:
            text = f.read().strip()
        project = custom_project(a.title, a.native_title or a.title, a.language, text)
    os.makedirs(a.out, exist_ok=True)
    Studio(project, a.out, Client(api_key="", ledger=Ledger()), _log)
    _log(f"new project {project['id']} ({project['title']}) in {a.out}")


def cmd_run(a):
    ledger = Ledger(os.path.join(a.out, "spend.json"), a.budget,
                    time.time() + a.minutes * 60 if a.minutes else None)
    studio = Studio.open(a.out, Client(ledger=ledger, log=_log), _log)
    stages = tuple(s.strip() for s in a.stages.split(",")) if a.stages else STAGES
    try:
        run(studio, stages)
    except StopRun as e:
        _log(f"[stopped] {e}; spent ${ledger.total:.2f}. Run again to continue.")
    _status(studio.p, ledger)


def _status(p, ledger=None):
    sc = p["scenes"]
    chars = p.get("characters") or []
    _log(f"{p['title']}: {len(sc)} beats; voices {sum(1 for s in sc if s.get('narrationAudio'))}, "
         f"sheets {sum(1 for c in chars if c.get('referenceSheetImage'))}/{len(chars)}, "
         f"keyframes {sum(1 for s in sc if s.get('keyframeImage'))}, videos {sum(1 for s in sc if s.get('videoClipUrl'))}, "
         f"cues {sum(1 for c in (p.get('musicCues') or {}).values() if c and c.get('audio'))}"
         + (f"; spent ${ledger.total:.2f}" if ledger else ""))
    errs = [(s["index"], s.get(k)) for s in sc for k in ("narrationError", "keyframeError", "videoError") if s.get(k)]
    for i, e in errs[:10]:
        _log(f"  beat {i}: {e}")


def cmd_status(a):
    with open(os.path.join(a.out, "project.json"), encoding="utf-8") as f:
        p = json.load(f)
    _status(p, Ledger(os.path.join(a.out, "spend.json")))


def cmd_export(a):
    from .cinema import export_story_film
    export_story_film(a.out, a.webm, a.mp4, _log)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m paperwing")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    n.add_argument("out")
    n.add_argument("--pilot")
    n.add_argument("--title")
    n.add_argument("--native-title")
    n.add_argument("--language", choices=("en", "zh"), default="en")
    n.add_argument("--source")
    n.add_argument("--force", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("out")
    r.add_argument("--stages")
    r.add_argument("--budget", type=float)
    r.add_argument("--minutes", type=float)
    e = sub.add_parser("export")
    e.add_argument("out")
    e.add_argument("--webm")
    e.add_argument("--mp4")
    s = sub.add_parser("status")
    s.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "new" and not a.pilot and not (a.title and a.source):
        ap.error("new needs --pilot, or --title and --source")
    {"new": cmd_new, "run": cmd_run, "export": cmd_export, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
