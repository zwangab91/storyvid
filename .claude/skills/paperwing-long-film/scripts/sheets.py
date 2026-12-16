"""A rendered film, whole, as contact sheets of every frame at 8 a second, beat by beat, and a scan of every frame
for sudden changes: the dense inspection (references/inspection.md, "Watching every frame").

    python3 -I .claude/skills/paperwing-long-film/scripts/sheets.py <film dir> <film.mp4> <out dir> [--fps 8] [--beats "3 4 5"]

<film dir> is a pulled version with media (store pull) and <film.mp4> its render (the one viewers see, captions
burned in). For every beat, from its start to its end in the film, the sheets hold a frame every 1/FPS s, 20 frames
(4 x 5) a sheet, each labelled with the film time and the time inside the beat (`b12 +3.25`); the first tile of a
beat's first sheet is its keyframe (`K keyframe`), the picture the clip was asked to start from. Writes:

    <out dir>/bNN_1.jpg, bNN_2.jpg, ...   the sheets (read them with the Read tool, in order)
    <out dir>/index.tsv                   beat, start, end (film seconds), its sheet files
    <out dir>/glitch.tsv                  per beat, up to four moments where part of the picture changes abruptly
                                          from one frame to the next (every frame of the mp4, 1 s in from each end so
                                          the dissolves don't count, the caption band left out): film time, beat time,
                                          score (x the film's median), region (x,y fractions of the frame)

A glitch row is a pointer, not a verdict: falling leaves and blinks score too, and a slow morph scores nothing. Open
each row at full frame rate with filmzoom.py. --beats limits the sheets and rows to those beats (the whole film is
still decoded). Needs ffmpeg, numpy, Pillow and the DejaVu font (any TrueType font through SHEETS_FONT).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser(description="Every frame of a rendered film as contact sheets, plus glitch.tsv.")
ap.add_argument("film", help="pulled film folder (project.json, media/)")
ap.add_argument("mp4", help="the film's render")
ap.add_argument("out", help="output folder")
ap.add_argument("--fps", type=float, default=8.0, help="frames a second on the sheets (default 8)")
ap.add_argument("--beats", default=None, help='only these beats, e.g. "3 4 5"')
a = ap.parse_args()

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from paperwing.cinema import Film  # noqa: E402

film, mp4, out, fps = a.film, a.mp4, a.out, a.fps
only = set(int(x) for x in a.beats.split()) if a.beats else None
os.makedirs(out, exist_ok=True)
p = json.load(open(os.path.join(film, "project.json"), encoding="utf-8"))
F = Film(p, film, log=lambda *a, **k: None)
beats = []
for i, asset in enumerate(F.assets):
    st = F.starts[i]; beats.append((asset["scene"], st, st + asset["durationSec"]))
font_path = os.environ.get("SHEETS_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
font = ImageFont.truetype(font_path, 17) if os.path.isfile(font_path) else ImageFont.load_default()
TW, COLS, ROWS = 384, 4, 5
idx = open(os.path.join(out, "index.tsv"), "w")
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"fps={fps},scale={TW}:-2", "-q:v", "3",
                    os.path.join(td, "f%05d.jpg")], check=True)
    frames = sorted(os.listdir(td))
    for sc, st, en in beats:
        b = sc["index"]; tiles = []
        if only is not None and b not in only: continue
        key = os.path.join(film, sc.get("keyframeImage") or "")
        if os.path.isfile(key):
            im = Image.open(key).convert("RGB"); tiles.append(("K keyframe", im.resize((TW, int(im.height * TW / im.width)))))
        k0 = int(np.ceil(st * fps)); k1 = int(np.floor(en * fps))
        for k in range(k0, k1 + 1):
            if k >= len(frames): break
            t = k / fps
            tiles.append((f"{t:6.2f}  b{b} +{t - st:4.2f}", Image.open(os.path.join(td, frames[k])).convert("RGB")))
        names = []
        for n in range(0, len(tiles), COLS * ROWS):
            chunk = tiles[n:n + COLS * ROWS]; h = max(t[1].height for t in chunk)
            sheet = Image.new("RGB", (COLS * (TW + 4), ((len(chunk) + COLS - 1) // COLS) * (h + 4)), "black")
            d = ImageDraw.Draw(sheet)
            for j, (lab, im) in enumerate(chunk):
                x = (j % COLS) * (TW + 4); y = (j // COLS) * (h + 4); sheet.paste(im, (x, y))
                d.rectangle([x, y, x + 10 + 10 * len(lab), y + 22], fill="black"); d.text((x + 4, y + 2), lab, fill="yellow", font=font)
            name = f"b{b:02d}_{n // (COLS * ROWS) + 1}.jpg"; sheet.save(os.path.join(out, name), quality=85); names.append(name)
        idx.write(f"{b}\t{st:.2f}\t{en:.2f}\t{' '.join(names)}\n")
idx.close()
# every frame: abrupt local changes (temporal acceleration per 16x16 block), outside the dissolves
W, H, B = 256, 144, 16
r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", mp4], capture_output=True, text=True).stdout.strip()
n_, d_ = r.split("/"); vfps = float(n_) / float(d_)
proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                        stdout=subprocess.PIPE)
size = W * H; prev2 = prev1 = None; scores = []; blocks = []
cut = int(H * 0.78)  # leave out the caption band so caption changes don't count
while True:
    buf = proc.stdout.read(size)
    if len(buf) < size: break
    cur = np.frombuffer(buf, np.uint8).reshape(H, W).astype(np.float32)
    if prev2 is not None:
        acc = np.abs(prev1 - (prev2 + cur) / 2); acc[cut:, :] = 0
        blk = acc.reshape(H // B, B, W // B, B).mean(axis=(1, 3)); scores.append(float(blk.max())); blocks.append(np.unravel_index(np.argmax(blk), blk.shape))
    prev2, prev1 = prev1, cur
proc.wait()
score = np.array(scores); nframes = len(scores) + 2
med = float(np.median(score)) or 1.0
with open(os.path.join(out, "glitch.tsv"), "w") as g:
    g.write("beat\tfilm time\tbeat time\tscore (x film median)\tregion x,y (fractions)\n")
    for sc, st, en in beats:
        if only is not None and sc["index"] not in only: continue
        lo = int((st + 1.0) * vfps); hi = int((en - 1.0) * vfps)
        if hi <= lo: continue
        seg = score[lo:hi]; order = np.argsort(-seg); picked = []
        for k in order:
            if seg[k] / med < 2.0 or len(picked) >= 4: break
            if any(abs(k - j) < vfps * 0.4 for j in picked): continue
            picked.append(k)
        for k in sorted(picked):
            kk = lo + k; by, bx = blocks[kk]; t = (kk + 1) / vfps
            g.write(f"{sc['index']}\t{t:.2f}\t{t - st:.2f}\t{seg[k] / med:.1f}\t{bx * B / W:.2f},{by * B / H:.2f}\n")
print(f"{out}: {len(beats)} beats; video {vfps:.2f} fps, {nframes} frames scanned")
