"""A dub's lines against the finished film's clips: will each line, read aloud, end inside its beat's clip?

A dub (a "film" manifest's "dub" with its own "lines") is recorded over a picture that is already made. Each scene
then lasts exactly its slice of the new One-Take, so a line that runs longer than its beat's clip makes the film hold
the clip's last frame (the run's log names such beats afterwards, manifest.dub_holds). This predicts each line's slice
before anything is paid for, from the pace of our own films:

  en  slice ~ 2.91 s + 0.316 s a word       (Zephyr, Red Riding Hood + Tortoise, 49 beats, spread 1.39 s)
  zh  slice ~ 1.30 s + 0.27 s a character   (Charon, Kuafu's 42 beats, spread 0.69 s)
  zh  slice ~ 0.356 s a character          (--voice Kore, the seven Chinese long films' 329 beats, spread 0.83 s:
                                            slower than Charon; use --margin 1.0 with it)

plus 0.45 s on the last beat (the film's tail). A beat whose clip is less than --margin seconds longer than the
prediction is marked !!. With --caps, it prints each beat's word (or character) cap instead: the longest line that
keeps the margin, beside the film's own line and its caption, a starting point for writing.

  python3 -I dubfit.py <film dir> <dub manifest or {"1": "line"} json> [--locale en] [--voice Kore] [--margin 0.8]
  python3 -I dubfit.py <film dir> --caps [--locale en] [--voice Kore] [--margin 0.8]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

PACE = {"en": (2.91, 0.316), "zh": (1.30, 0.27)}  # intercept, seconds a word (en) or character (zh)
VOICE_PACE = {("zh", "Kore"): (-0.03, 0.356)}  # a narrator whose pace differs from the language's default
TAIL = 0.45


def units(text: str, locale: str) -> int:
    if locale == "zh":
        return len(re.findall(r"[一-鿿]", text))
    return sum(len(w.split("-")) for w in re.findall(r"[A-Za-z0-9'’-]+", text))


def predict(text: str, locale: str, last: bool, voice: str | None = None) -> float:
    a, b = VOICE_PACE.get((locale, voice), PACE[locale])
    return a + b * units(text, locale) + (TAIL if last else 0.0)


def cap(clip: float, locale: str, last: bool, margin: float, voice: str | None = None) -> int:
    a, b = VOICE_PACE.get((locale, voice), PACE[locale])
    return max(0, math.floor((clip - margin - a - (TAIL if last else 0.0)) / b))


def dub_lines(path: str, locale: str) -> dict[int, str]:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and "dub" in raw:
        entry = next((d for d in raw["dub"] if isinstance(d, dict) and d.get("locale") == locale), None)
        if not entry or not entry.get("lines"):
            sys.exit(f"{path}: no {locale} dub with lines")
        raw = entry["lines"]
    return {int(k): v for k, v in raw.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", help="a film folder (project.json), e.g. from paperwing.store pull --no-media")
    ap.add_argument("lines", nargs="?", help="the dub manifest, or a JSON of {beat: line}")
    ap.add_argument("--locale", default="en", choices=sorted(PACE))
    ap.add_argument("--voice", help="the dub's narrator, for its own pace (known: Kore for zh)")
    ap.add_argument("--margin", type=float, default=0.8, help="seconds of clip to keep after the line (default 0.8)")
    ap.add_argument("--caps", action="store_true", help="print each beat's cap and the film's lines instead")
    a = ap.parse_args(argv)
    with open(os.path.join(a.film, "project.json"), encoding="utf-8") as f:
        p = json.load(f)
    scenes = p["scenes"]
    word = "characters" if a.locale == "zh" else "words"
    if a.caps or not a.lines:
        for i, s in enumerate(scenes):
            clip = float(s.get("videoDurationSec") or 0)
            print(f"#{s.get('index', i + 1):>2}  clip {clip:4.1f} s  cap {cap(clip, a.locale, i == len(scenes) - 1, a.margin, a.voice):>2} "
                  f"{word}\n     {s.get('narrationText', '')}\n     {s.get('translationText', '')}")
        return 0
    lines = dub_lines(a.lines, a.locale)
    tight, total, film = [], 0.0, 0.0
    for i, s in enumerate(scenes):
        b = s.get("index", i + 1)
        if b not in lines:
            print(f"   #{b:>2}  (no line: the dub reads its caption)")
            continue
        last = i == len(scenes) - 1
        clip = float(s.get("videoDurationSec") or 0)
        pred = predict(lines[b], a.locale, last, a.voice)
        total += pred
        film += (s.get("oneTakeEndSec") or 0) - (s.get("oneTakeStartSec") or 0)
        margin = clip - pred
        mark = "!!" if margin < a.margin else "  "
        if margin < a.margin:
            tight.append(b)
        print(f"{mark} #{b:>2} {units(lines[b], a.locale):>2} {word[0]}  ~{pred:4.1f} s  clip {clip:4.1f}  "
              f"margin {margin:+.1f}  {lines[b]}")
    print(f"about {total:.0f} s read aloud against the film's {film:.0f} s; "
          + (f"tight: {', '.join(map(str, tight))}" if tight else "every line fits"))
    return 1 if tight else 0


if __name__ == "__main__":
    sys.exit(main())
