"""One beat's own clip (the raw clip in media/, before the render) as one sheet: its keyframe first, labelled K, then
a frame every 1/FPS s, each labelled with its time in the clip. To compare a take with its keyframe and with other
takes of the same beat (pull each version with media), or to look closely at a moment the render's sheets or
glitch.py pointed at.

    python3 -I .claude/skills/paperwing-long-film/scripts/clipsheet.py <film dir> <beat> <out.png> \
        [--fps 2] [--t0 S --t1 S] [--crop x,y,w,h] [--width 384] [--cols 5] [--nokey]

--crop zooms into a region given as fractions of the frame (x, y, width, height), e.g. 0.6,0.2,0.4,0.8 for the
right part. For the render (captions as viewers see them, film seconds) use filmzoom.py instead. Needs ffmpeg,
Pillow and the DejaVu font (any TrueType font through SHEETS_FONT).
"""
import argparse
import json
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(description="A beat's clip as one sheet, keyframe first.")
ap.add_argument("film", help="pulled film folder (project.json, media/)")
ap.add_argument("beat", type=int)
ap.add_argument("out")
ap.add_argument("--fps", type=float, default=2)
ap.add_argument("--width", type=int, default=384)
ap.add_argument("--cols", type=int, default=5)
ap.add_argument("--t0", type=float, default=0)
ap.add_argument("--t1", type=float, default=None)
ap.add_argument("--crop", default=None, help="x,y,w,h as fractions of the frame")
ap.add_argument("--nokey", action="store_true", help="leave out the keyframe tile")
a = ap.parse_args()

with open(os.path.join(a.film, "project.json"), encoding="utf-8") as f:
    scene = [s for s in json.load(f)["scenes"] if int(s["index"]) == a.beat][0]
clip = os.path.join(a.film, scene["videoClipUrl"])
key = os.path.join(a.film, scene.get("keyframeImage") or "")
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     clip]))
t1 = min(a.t1 if a.t1 is not None else dur, dur - 0.02)
font = ImageFont.truetype(os.environ.get("SHEETS_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), 18)
crop = [float(v) for v in a.crop.split(",")] if a.crop else None


def prep(im):
    if crop:
        w, h = im.size
        x, y, cw, ch = crop
        im = im.crop((int(x * w), int(y * h), int((x + cw) * w), int((y + ch) * h)))
    return im.resize((a.width, int(im.height * a.width / im.width)))


tiles = []
if not a.nokey and scene.get("keyframeImage") and os.path.isfile(key):
    tiles.append(("K", prep(Image.open(key).convert("RGB"))))
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a.t0), "-to", str(t1), "-i", clip, "-vf", f"fps={a.fps}",
                    os.path.join(td, "f%04d.png")], check=True)
    for i, name in enumerate(sorted(os.listdir(td))):
        tiles.append((f"{a.t0 + i / a.fps:.2f}s", prep(Image.open(os.path.join(td, name)).convert("RGB"))))

pad = 4
w = a.width
h = max(t[1].height for t in tiles)
rows = (len(tiles) + a.cols - 1) // a.cols
sheet = Image.new("RGB", (a.cols * (w + pad), rows * (h + pad)), "black")
draw = ImageDraw.Draw(sheet)
for i, (label, im) in enumerate(tiles):
    x = (i % a.cols) * (w + pad)
    y = (i // a.cols) * (h + pad)
    sheet.paste(im, (x, y))
    draw.rectangle([x, y, x + 8 + 11 * len(label), y + 24], fill="black")
    draw.text((x + 4, y + 2), label, fill="yellow", font=font)
sheet.save(a.out)
print(f"{a.out}: beat {a.beat}, {len(tiles)} tiles, clip {dur:.2f} s")
