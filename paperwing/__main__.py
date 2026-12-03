"""Command line for the Paperwing Studio port.

    python -m paperwing new  OUT --pilot pilot-jingwei
    python -m paperwing new  OUT --title "The Tortoise and the Hare" --language en --source story.txt
    python -m paperwing run  OUT [--stages storyboard,voices,sheets,keyframes,videos,music] [--budget 12] [--minutes 160]
                                 [--mode smart-complete|fresh-rebuild]
    python -m paperwing export OUT [--webm film.webm] [--mp4 film.mp4]
    python -m paperwing status OUT
    python -m paperwing studio [--projects DIR ...] [--port 8765] [--host 127.0.0.1]
    python -m paperwing studio --snapshot OUT_DIR --projects DIR ... [--fit-mb 30] [--video-kbps N]

`run` needs GEMINI_API_KEY. It runs the studio's stages in order, as Paperwing's Auto Produce does. With
--mode smart-complete (the default, "Complete Missing Steps") it skips what is already done, so running it again
after a stop (budget, time limit, an error) carries on where it left off; --mode fresh-rebuild ("Fresh rebuild")
re-runs the Director on the manuscript, even for a pilot, and remakes every asset. Spend is logged to OUT/spend.json.

`studio` opens the web app (paperwing/webapp/): every stage of each project folder on one page, with its knobs.
A project folder is a folder holding project.json; --projects takes such folders or folders of them (default: the
current directory). Paid stage runs from the page need GEMINI_API_KEY in the server's environment and ask for a spend
cap; without a key the page shows the "Generate assets" workflow command instead. --snapshot writes a static,
read-only copy of the app and the projects' media (no server needed; works from file:// and as a web page).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from .genai import Client, Ledger, StopRun
from .studio import MODES, STAGES, Studio, custom_project, pilot_project, run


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
        run(studio, stages, mode=a.mode)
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


def cmd_studio(a):
    dirs = a.projects or ["."]
    if a.snapshot:
        from .webapp.snapshot import build
        build(dirs, a.snapshot, fit_mb=a.fit_mb, video_kbps=a.video_kbps, log=_log)
        return 0
    from .webapp.server import serve
    return serve(dirs, a.host, a.port)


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
    r.add_argument("--mode", choices=MODES, default="smart-complete",
                   help="Auto Produce mode: smart-complete (Complete Missing Steps) or fresh-rebuild")
    e = sub.add_parser("export")
    e.add_argument("out")
    e.add_argument("--webm")
    e.add_argument("--mp4")
    s = sub.add_parser("status")
    s.add_argument("out")
    w = sub.add_parser("studio", help="the web app: every stage of a film, with its knobs")
    w.add_argument("--projects", nargs="+", help="project folders, or folders of them (default: .)")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--snapshot", metavar="OUT_DIR", help="write a static read-only build instead of serving")
    w.add_argument("--fit-mb", type=float, default=30.0,
                   help="snapshot: re-encode any video over this many MB to fit (default 30; 0 keeps every file)")
    w.add_argument("--video-kbps", type=int, default=0,
                   help="snapshot: re-encode every clip and film at this bitrate for a lighter build (default: off)")
    a = ap.parse_args(argv)
    if a.cmd == "new" and not a.pilot and not (a.title and a.source):
        ap.error("new needs --pilot, or --title and --source")
    return {"new": cmd_new, "run": cmd_run, "export": cmd_export, "status": cmd_status,
            "studio": cmd_studio}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
