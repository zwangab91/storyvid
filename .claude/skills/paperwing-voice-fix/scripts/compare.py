"""One labelled video for the owner: each fixed beat as the film played it before, then as it plays now.

    python3 -I compare.py --before <dir> <film.mp4> --after <dir> <film.mp4> --out compare.mp4 \
        --beat 32 "夸父 heard as kuā fú" "夸父 kuā fù" --beat 36 "邓林 heard as dēng lín" "邓林 dèng lín" \
        [--before-name "main film v12"] [--after-name "fix"] [--width 1280]

Each --beat is cut whole (from its cut to the next, as paperwing.cinema.Film lays the film out) from both renders and
gets a banner: "Scene 32  BEFORE (<before-name>): <before text>" in red, then "... AFTER (<after-name>): <after
text>" in green. The banner needs a font with Chinese: WenQuanYi Zen Hei or Noto Sans SC (PAPERWING_FONTS), else
whatever fontconfig finds for zh.
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from paperwing.cinema import Film  # noqa: E402


def font() -> str:
    fonts = os.environ.get("PAPERWING_FONTS", os.path.expanduser("~/.cache/paperwing/fonts"))
    for c in ["/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", *glob.glob(f"{fonts}/**/NotoSansSC*.ttf", recursive=True)]:
        if os.path.exists(c):
            return c
    try:
        return subprocess.run(["fc-match", "-f", "%{file}", ":lang=zh"], capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return ""


def span(root: str, beat: int) -> tuple[float, float]:
    p = json.load(open(os.path.join(root, "project.json"), encoding="utf-8"))
    f = Film(copy.deepcopy(p), root, log=lambda *a: None)
    return f.starts[beat - 1], (f.starts[beat] if beat < len(f.starts) else f.total)


def esc(path: str) -> str:
    """A path inside an ffmpeg filter argument."""
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("[", "\\[").replace("]", "\\]")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--before", nargs=2, required=True, metavar=("DIR", "MP4"))
    ap.add_argument("--after", nargs=2, required=True, metavar=("DIR", "MP4"))
    ap.add_argument("--beat", nargs=3, action="append", required=True, metavar=("N", "BEFORE", "AFTER"))
    ap.add_argument("--before-name", default="before")
    ap.add_argument("--after-name", default="fix")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ff = font()
    if not ff:
        print("no font with Chinese found: install fonts-wqy-zenhei or set PAPERWING_FONTS", file=sys.stderr)
        return 1
    parts = []
    with tempfile.TemporaryDirectory(prefix="compare-") as d:
        for n, before_text, after_text in a.beat:
            b = int(n)
            for which, (root, mp4), name, text, colour in (
                    ("BEFORE", a.before, a.before_name, before_text, "0xB03A2E"),
                    ("AFTER", a.after, a.after_name, after_text, "0x2B7A4B")):
                t0, t1 = span(root, b)
                label = os.path.join(d, f"{b}{which}.txt")
                with open(label, "w", encoding="utf-8") as fh:
                    fh.write(f"Scene {b}  {which} ({name}):  {text}")
                out = os.path.join(d, f"{len(parts):02d}.mp4")
                vf = (f"scale={a.width}:-2,drawtext=fontfile='{esc(ff)}':textfile='{esc(label)}':fontsize="
                      f"{round(a.width / 38)}:fontcolor=white:box=1:boxcolor={colour}@0.85:boxborderw=14:"
                      f"x=(w-tw)/2:y=28")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", mp4, "-t", f"{t1 - t0 + 0.3:.3f}",
                                "-vf", vf, "-r", "24", "-c:v", "libx264", "-crf", "23", "-preset", "medium",
                                "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", out], check=True)
                parts.append(out)
                print(f"beat {b} {which.lower()}: {t0:.2f}-{t1:.2f}s of {os.path.basename(mp4)}")
        lst = os.path.join(d, "list.txt")
        with open(lst, "w") as fh:
            fh.writelines(f"file '{x}'\n" for x in parts)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", a.out],
                       check=True)
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
