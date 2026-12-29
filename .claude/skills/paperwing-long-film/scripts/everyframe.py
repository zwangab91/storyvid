"""A rendered film, or its raw clips, as contact sheets of EVERY frame: the every-frame watch
(references/inspection.md, "Watching every frame"). Nothing is sampled; only exact repeats of the frame before are left
out (a 30-a-second render of 24-a-second clips repeats every fifth).

    python3 -I .claude/skills/paperwing-long-film/scripts/everyframe.py <film dir> <film.mp4> <out dir> [--beats "3 4 5"]
    python3 -I .claude/skills/paperwing-long-film/scripts/everyframe.py <film dir> --clips <out dir> [--beats "3 4 5"]

<film dir> is a pulled version (store pull; --clips needs its media). Sheets are 25 frames (5 x 5) of 512 x 288, read
left to right then down, each frame labelled with its film time in seconds (--clips: the clip's own time, for the
seconds the film uses). Writes:

    <out dir>/bNN_01.jpg, bNN_02.jpg, ...   the sheets (read them with the Read tool, in order; ~4,700 tokens each)
    <out dir>/index.tsv                     beat, start, end, frames, distinct frames, number of sheets

A 6.5-minute film is about 430 sheets, half a minute to make on four cores. Needs ffmpeg, numpy, Pillow and the DejaVu
font (any TrueType font through SHEETS_FONT).
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from paperwing.cinema import Film  # noqa: E402

TW, TH, COLS, ROWS = 512, 288, 5, 5
SAME = 0.12     # mean difference (0-255) under which a frame is an exact repeat of the one before


def probe(path: str, entry: str) -> str:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entry, "-of",
                           "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip().strip(",")


def rate(path: str) -> float:
    num, _, den = probe(path, "stream=r_frame_rate").partition("/")
    return float(num) / float(den or 1)


def sheets(job: tuple) -> tuple:
    """Every frame of one beat: `path` from frame k0 to frame k1, labelled from k0 / fps."""
    beat, path, k0, k1, fps, out, font_path = job
    font = ImageFont.truetype(font_path, 13) if os.path.isfile(font_path) else ImageFont.load_default()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{max(0.0, k0 / fps - 0.001):.4f}", "-i",
                          path, "-frames:v", str(k1 - k0), "-vf", f"scale={TW}:{TH}", "-f", "rawvideo", "-pix_fmt",
                          "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, TH, TW, 3)
    keep = [k for k in range(len(a)) if not k or np.abs(a[k].astype(np.int16) - a[k - 1]).mean() > SAME]
    n = 0
    for s in range(0, len(keep), COLS * ROWS):
        n += 1
        sheet = Image.new("RGB", (COLS * TW, ROWS * TH)); d = ImageDraw.Draw(sheet)
        for j, k in enumerate(keep[s:s + COLS * ROWS]):
            x, y = (j % COLS) * TW, (j // COLS) * TH
            sheet.paste(Image.fromarray(a[k]), (x, y))
            label = f"{(k0 + k) / fps:.2f}"
            d.rectangle([x, y, x + 9 * len(label), y + 15], fill="black")
            d.text((x + 2, y), label, fill="yellow", font=font)
            d.rectangle([x, y, x + TW - 1, y + TH - 1], outline="black")
        sheet.save(os.path.join(out, f"b{beat:02d}_{n:02d}.jpg"), quality=88)
    return beat, k0 / fps, k1 / fps, len(a), len(keep), n


def main() -> None:
    ap = argparse.ArgumentParser(description="Every frame of a film or its clips as contact sheets.")
    ap.add_argument("film", help="pulled film folder (project.json, media/)")
    ap.add_argument("mp4", nargs="?", help="the film's render (leave out with --clips)")
    ap.add_argument("out", help="output folder")
    ap.add_argument("--clips", action="store_true", help="the raw clips in media/ instead of a render")
    ap.add_argument("--beats", default=None, help='only these beats, e.g. "3 4 5"')
    a = ap.parse_args()
    if bool(a.mp4) == a.clips:
        ap.error("give the render's .mp4, or --clips, not both")
    only = {int(x) for x in a.beats.split()} if a.beats else None
    os.makedirs(a.out, exist_ok=True)
    font = os.environ.get("SHEETS_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    with open(os.path.join(a.film, "project.json"), encoding="utf-8") as f:
        film = Film(json.load(f), a.film, log=lambda *x, **k: None)
    jobs = []
    if a.clips:
        for asset in film.assets:
            clip = asset["scene"].get("videoClipUrl")
            if clip:
                path = os.path.join(a.film, clip); fps = rate(path)
                jobs.append((asset["scene"]["index"], path, 0, max(1, round(asset["durationSec"] * fps)), fps))
    else:
        fps = rate(a.mp4)
        edges = [0.0, *film.starts[1:], float(probe(a.mp4, "format=duration"))]
        jobs = [(x["scene"]["index"], a.mp4, round(edges[i] * fps), round(edges[i + 1] * fps), fps)
                for i, x in enumerate(film.assets)]
    jobs = [(*j, a.out, font) for j in jobs if only is None or j[0] in only]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as ex:
        rows = list(ex.map(sheets, jobs))
    with open(os.path.join(a.out, "index.tsv"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(f"{r[0]}\t{r[1]:.2f}\t{r[2]:.2f}\t{r[3]}\t{r[4]}\t{r[5]}\n")
    print(f"{len(rows)} beats, {sum(r[3] for r in rows)} frames, {sum(r[4] for r in rows)} distinct, "
          f"{sum(r[5] for r in rows)} sheets in {a.out}")


if __name__ == "__main__":
    main()
