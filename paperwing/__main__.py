"""Command line for the Paperwing Studio port.

    python -m paperwing make MANIFEST --out OUT [--dry-run] [--parallel N] [--retake "8"] [--clips "heroic"]
                                                                       a film from a manifest in paperwing/runs/
    python -m paperwing new  OUT --pilot pilot-jingwei
    python -m paperwing new  OUT --title "The Tortoise and the Hare" --language en --source story.txt
    python -m paperwing run  OUT [--stages storyboard,voices,sheets,keyframes,videos,music] [--budget 12] [--minutes 160]
                                 [--mode smart-complete|fresh-rebuild] [--parallel N]
    python -m paperwing export OUT [--webm film.webm] [--mp4 film.mp4] [--locale en]
    python -m paperwing dub  OUT --locale en [--voice Puck] [--force] [--stay] [--budget 1] [--minutes 20]
    python -m paperwing status OUT
    python -m paperwing review OUT [--free] [--beats "3 5"] [--budget 1]
    python -m paperwing review OUT --strips DIR [--span 0.5] [--width 640]
    python -m paperwing studio [--port 8765] [--host 127.0.0.1]

`make` is how every film is made (the Cloud Run job, paperwing/job.py, runs it): it creates OUT from the manifest
the first time, or continues OUT's project.json, runs Auto Produce within the manifest's budget_usd and minutes, and
renders the film when every beat has a clip (paperwing/manifest.py). --dry-run prints the plan and estimate and calls
nothing. --retake "3 8" makes those beats' clips again (one paid clip each; a deviation, off unless given, as is
PAPERWING_RETAKE). --clips "heroic" changes how the run's clips are asked for (as PAPERWING_CLIPS and the
manifest's "clips", which it overrides; a deviation, off unless given). --beats 35 (or "story", the whole manuscript)
asks the Director for that many beats when the run makes a storyboard (as PAPERWING_BEATS and the manifest's "beats",
which it overrides; a deviation, off unless given). Exit 1 if the manifest is refused or the film could not be rendered (everything paid for is still
in OUT).

`run` needs GEMINI_API_KEY. It runs the studio's stages in order, as Paperwing's Auto Produce does. With
--mode smart-complete (the default, "Complete Missing Steps") it skips what is already done, so running it again
after a stop (budget, time limit, an error) carries on where it left off; --mode fresh-rebuild ("Fresh rebuild")
re-runs the Director on the manuscript, even for a pilot, and remakes every asset. Spend is logged to OUT/spend.json.
Calls are not retried, as in Paperwing (a re-run is the retry); `--retries N` opts in to retrying failed calls.
`--parallel N` (1-8; default 1, one call at a time as Paperwing) runs up to N independent paid steps at once: the cast
sheets after the first, and each beat's clip as soon as its keyframe is drawn, with the mood cues beside them. The
requests are the same; only when they start changes (a deviation, off by default).

`dub` records a second narration over the same picture, as Paperwing's audio-locale switcher does: it switches the
project to --locale (the first time, each beat's translation becomes its line and its old line the caption), records
one One-Take session in that language (TTS and alignment only; no beat is split, no clip or scene length changes),
and switches back, so the project stays in the language its picture was made in (--stay keeps the dub active).
`export --locale en` exports that locale's film (Paperwing names it master_en) and switches back.

`studio` serves the site locally (paperwing/webapp/hosted.py): Paperwing's screens, built into paperwing/ui/dist by
bash scripts/build_site.sh, over the films in the bucket (PAPERWING_GCS_TOKEN signs in; STUDIO_PASSWORD to edit).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

from .genai import Client, Ledger, StopRun
from .locales import LOCALES, count_locale_recorded_beats, get_project_audio_locale
from .studio import MODES, STAGES, Studio, custom_project, pilot_project, run


def _log(msg):
    print(msg, flush=True)


def _parallel(text: str) -> int:
    """--parallel: a whole number from 1 to 8 (manifest.MAX_PARALLEL)."""
    n = int(text) if text.strip().isascii() and text.strip().isdigit() else 0
    if not 1 <= n <= 8:
        raise argparse.ArgumentTypeError(f"must be a whole number from 1 to 8 (got {text!r})")
    return n


def _beats(text: str | None) -> tuple[int, ...] | None:
    """--retake: beat numbers, as PAPERWING_RETAKE takes them (manifest.retake_from_env checks them)."""
    from .manifest import retake_from_env
    return retake_from_env({"PAPERWING_RETAKE": text}) if text else None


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


def cmd_make(a):
    from .manifest import ManifestError, run as run_manifest
    out = a.out or os.path.join("generated", os.path.splitext(os.path.basename(a.manifest))[0])
    try:
        r = run_manifest(a.manifest, out, a.dry_run, parallel=a.parallel, retake=_beats(a.retake), clips=a.clips,
                         beats=a.beats)
    except ManifestError as e:
        print(f"[paperwing] error: {e}", file=sys.stderr, flush=True)
        return 1
    if r.get("export_failed"):  # everything paid for is saved; the film is not
        print(f"[paperwing] error: the film was not rendered ({'; '.join(r['export_failed'])})", file=sys.stderr,
              flush=True)
        return 1
    return 0


def cmd_run(a):
    ledger = Ledger(os.path.join(a.out, "spend.json"), a.budget,
                    time.time() + a.minutes * 60 if a.minutes else None)
    studio = Studio.open(a.out, Client(ledger=ledger, log=_log, retries=a.retries), _log)
    stages = tuple(s.strip() for s in a.stages.split(",")) if a.stages else STAGES
    try:
        if a.parallel > 1:  # the opt-in deviation; unset, run() is called exactly as it always was
            run(studio, stages, mode=a.mode, parallel=a.parallel)
        else:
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
    if p.get("audioLocales"):
        active = get_project_audio_locale(p)
        _log("  audio locales: " + ", ".join(
            f"{loc}{' (active)' if loc == active else ''} {count_locale_recorded_beats(p, loc)}/{len(sc)} beats"
            for loc in LOCALES if loc == active or loc in p["audioLocales"]))
    errs = [(s["index"], s.get(k)) for s in sc for k in ("narrationError", "keyframeError", "videoError") if s.get(k)]
    for i, e in errs[:10]:
        _log(f"  beat {i}: {e}")


def cmd_status(a):
    with open(os.path.join(a.out, "project.json"), encoding="utf-8") as f:
        p = json.load(f)
    _status(p, Ledger(os.path.join(a.out, "spend.json")))


def _seam_arg(v: str):
    """export --seam-pause: natural, off, or seconds."""
    if v in ("natural", "off"):
        return v
    try:
        x = float(v)
    except ValueError:
        raise argparse.ArgumentTypeError("natural, off, or a number of seconds") from None
    if not 0 < x <= 5:
        raise argparse.ArgumentTypeError("a number of seconds above 0, at most 5")
    return x


def _loudness_arg(v: str):
    if v == "off":
        return v
    try:
        x = float(v)
    except ValueError:
        raise argparse.ArgumentTypeError("a number of LUFS from -24 to -10, or off") from None
    if not -24 <= x <= -10:
        raise argparse.ArgumentTypeError("a number of LUFS from -24 to -10, or off")
    return x


def cmd_export(a):
    from .cinema import export_story_film
    extra = {k: v for k, v in (("peak_limit", a.peak_limit), ("seam_pause", a.seam_pause),
                               ("music_loop", a.music_loop), ("loudness", a.loudness),
                               ("title_order", a.title_order), ("caption_mode", a.captions)) if v is not None}
    if not a.locale:
        export_story_film(a.out, a.webm, a.mp4, _log, **extra)
        return
    studio = Studio.open(a.out, Client(api_key="", ledger=Ledger()), _log)
    base = get_project_audio_locale(studio.p)
    studio.switch_audio_locale(a.locale)
    try:
        export_story_film(a.out, a.webm or os.path.join(a.out, f"master_{a.locale}.webm"), a.mp4, _log, **extra)
    finally:
        if base != a.locale:
            studio.switch_audio_locale(base)


def cmd_dub(a):
    ledger = Ledger(os.path.join(a.out, "spend.json"), a.budget,
                    time.time() + a.minutes * 60 if a.minutes else None)
    before = ledger.total
    studio = Studio.open(a.out, Client(ledger=ledger, log=_log, retries=a.retries), _log)
    try:
        studio.dub(a.locale, voice=a.voice, force=a.force, restore=not a.stay)
    except StopRun as e:
        _log(f"[stopped] {e}")
    _log(f"[dub] spent ${ledger.total - before:.2f}; export it with: python -m paperwing export {a.out} "
         f"--locale {a.locale} --webm master_{a.locale}.webm --mp4 master_{a.locale}.mp4")
    _status(studio.p, ledger)


def cmd_review(a):
    from .review import compare, rejudge, review, strips
    if a.strips:
        strips(a.out, a.strips, span=a.span, width=a.width, log=_log)
        return 0
    if a.again or a.compare:
        ai = Client(ledger=Ledger(os.path.join(a.out, "spend.json"), a.budget,
                                  time.time() + a.minutes * 60 if a.minutes else None), log=_log)
        if a.again:
            rejudge(a.out, ai, _log, rounds=a.again)
        if a.compare:
            compare(a.out, a.compare, ai, _log, other_name=a.compare)
        return 0
    beats = {int(b) for b in re.split(r"[\s,]+", a.beats or "") if b} or None
    ai = None
    if not a.free:
        ai = Client(ledger=Ledger(os.path.join(a.out, "spend.json"), a.budget,
                                  time.time() + a.minutes * 60 if a.minutes else None), log=_log)
    r = review(a.out, ai, _log, free_only=a.free, beats=beats)
    return 1 if any(b["verdict"] == "retake" for b in r["beats"]) else 0


def cmd_studio(a):
    from .webapp.hosted import serve
    return serve(a.host, a.port)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m paperwing")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("make", help="make (or continue) a manifest's film: how every film is made")
    k.add_argument("manifest")
    k.add_argument("--out", help="the film's folder (default: generated/<manifest name>)")
    k.add_argument("--dry-run", action="store_true", help="print the plan and the estimate; call nothing")
    k.add_argument("--parallel", type=_parallel, metavar="N",
                   help="up to N (1-8) paid steps at once, overriding PAPERWING_PARALLEL and the manifest's "
                        "\"parallel\" (default: the manifest's, else one at a time as Paperwing)")
    k.add_argument("--retake", metavar="BEATS",
                   help="make these beats' clips again, e.g. \"8\" or \"3 8\" (one paid clip each), overriding "
                        "PAPERWING_RETAKE")
    k.add_argument("--clips", metavar="OPTIONS",
                   help="how the run's clips are asked for, for experiments: \"heroic\" (the action played big), "
                        "\"native\" (with a clip_model: that model's own kind of prompt), or both; overrides "
                        "PAPERWING_CLIPS and the manifest's \"clips\" (default: Paperwing's request)")
    k.add_argument("--beats", metavar="N",
                   help="ask the Director for about N beats (5-60), or \"story\" for the whole manuscript, when the "
                        "run makes a storyboard; overrides PAPERWING_BEATS and the manifest's \"beats\" (default: "
                        "Paperwing's 5 to 8)")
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
    r.add_argument("--retries", type=int, default=0,
                   help="retry a failed call up to N times (default 0, as Paperwing; a deviation when set)")
    r.add_argument("--parallel", type=_parallel, default=1, metavar="N",
                   help="up to N (1-8) independent paid steps at once: later cast sheets together, each clip as soon "
                        "as its keyframe is drawn, mood cues alongside (default 1, as Paperwing; a deviation when set)")
    e = sub.add_parser("export")
    e.add_argument("out")
    e.add_argument("--webm")
    e.add_argument("--mp4")
    e.add_argument("--locale", choices=LOCALES, help="export this audio locale's film, then switch back")
    e.add_argument("--peak-limit", type=float, metavar="DB",
                   help="limit the soundtrack's peaks to DB dBFS, e.g. -2, or lower if the encoded film's true peak "
                        "would pass -1 dBTP (a deviation: Paperwing has no limiter)")
    e.add_argument("--seam-pause", type=_seam_arg, metavar="SEC",
                   help="for this export, a pause where one One-Take chapter meets the next: natural (the narrator's "
                        "median pause between beats), seconds, or off (default: the film's own \"seamPause\"; a "
                        "deviation: Paperwing joins chapters with about 0.1 s between the voices)")
    e.add_argument("--music-loop", choices=("seamless", "off"),
                   help="for this export, how the mood cues loop: seamless (padding trimmed, tail crossfaded into "
                        "head) or off (default: the film's own \"musicLoop\"; a deviation: Paperwing loops each cue "
                        "as decoded, with a short silence at every loop)")
    e.add_argument("--loudness", type=_loudness_arg, metavar="LUFS",
                   help="for this export, bring the soundtrack to LUFS (-24 to -10, e.g. -14; peaks limited after), "
                        "or off (default: the film's own \"loudnessTarget\"; a deviation: Paperwing exports the mix "
                        "as it comes)")
    e.add_argument("--title-order", choices=("narration", "off"),
                   help="for this export, which title leads the title and end cards: narration (the title in the "
                        "narration's language, the other below it) or off (default: the film's own \"titleOrder\"; a "
                        "deviation: Paperwing leads with the Chinese title, also on an English film)")
    e.add_argument("--captions", choices=("native", "bilingual", "en", "zh", "off"),
                   help="for this export, the Screening Room's Captions choice: native (the narration's line), "
                        "bilingual, en, zh or off (default: the film's own \"captionMode\")")
    d = sub.add_parser("dub", help="record a second narration (audio locale) over the same picture")
    d.add_argument("out")
    d.add_argument("--locale", choices=LOCALES, required=True)
    d.add_argument("--voice", help="the narrator for this locale (default: its saved voice, else Zephyr/Kore)")
    d.add_argument("--force", action="store_true", help="record again even if every beat has a take")
    d.add_argument("--stay", action="store_true", help="leave the dub as the active locale")
    d.add_argument("--budget", type=float)
    d.add_argument("--minutes", type=float)
    d.add_argument("--retries", type=int, default=0)
    s = sub.add_parser("status")
    s.add_argument("out")
    v = sub.add_parser("review", help="check a finished film's clips (and a Chinese film's names) and write "
                                      "OUT/review.json; exit 1 if a beat needs a retake")
    v.add_argument("out")
    v.add_argument("--free", action="store_true", help="only the checks that cost nothing (no Gemini call)")
    v.add_argument("--beats", help="only these beats, e.g. \"3 5\"")
    v.add_argument("--budget", type=float, default=2.0, help="stop starting calls past this spend (default $2)")
    v.add_argument("--minutes", type=float, default=30)
    v.add_argument("--strips", metavar="DIR", help="review nothing: from OUT/review.json, write a close-up of each "
                                                   "major problem the film shows to DIR (free)")
    v.add_argument("--again", type=int, metavar="N", help="review nothing: ask the clip judge N more times about "
                                                          "every clip, to see how steady it is (OUT/rejudge.json)")
    v.add_argument("--compare", metavar="OTHER", help="review nothing: judge each beat's clip side by side with the "
                                                      "same beat's clip in the project folder OTHER, in both orders "
                                                      "(OUT/pairs.json)")
    v.add_argument("--span", type=float, default=1.0, help="with --strips: the seconds around each problem (default 1)")
    v.add_argument("--width", type=int, default=240, help="with --strips: each frame's width in pixels (default 240, "
                                                           "8 to a row; 640 shows details, 3 to a row)")
    w = sub.add_parser("studio", help="serve the site locally: Paperwing's screens over the films in the bucket")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args(argv)
    if a.cmd == "new" and not a.pilot and not (a.title and a.source):
        ap.error("new needs --pilot, or --title and --source")
    return {"make": cmd_make, "new": cmd_new, "run": cmd_run, "export": cmd_export, "dub": cmd_dub, "status": cmd_status,
            "review": cmd_review, "studio": cmd_studio}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
