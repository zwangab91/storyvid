"""Every frame of a video between two times, labelled, optionally zoomed into one region: to confirm a glitch row
or anything that looked off on a sheet, at full frame rate (references/inspection.md, "Watching every frame").

    python3 -I .claude/skills/paperwing-long-film/scripts/filmzoom.py <video.mp4> <t0> <t1> <out.png> \
        [--fps 30] [--crop x,y,w,h] [--width 384] [--cols 5]

<video.mp4> is the film's render (t0, t1 in film seconds) or one beat's clip in media/ (clip seconds; compare its
first frame with the keyframe). --fps defaults to 30, the render's own rate; --crop zooms into a region given as
fractions of the frame, e.g. 0.55,0.25,0.3,0.5 (x, y, width, height). At most 60 frames a sheet: keep t1 - t0 at
2 s or less. Needs ffmpeg, Pillow and the DejaVu font (any TrueType font through SHEETS_FONT).
"""
import argparse
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(description="Every frame between t0 and t1, labelled with its time.")
ap.add_argument("mp4"); ap.add_argument("t0", type=float); ap.add_argument("t1", type=float)
ap.add_argument("out"); ap.add_argument("--fps", type=float, default=30); ap.add_argument("--crop", default=None)
ap.add_argument("--width", type=int, default=384); ap.add_argument("--cols", type=int, default=5)
a = ap.parse_args()
font_path = os.environ.get("SHEETS_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
font = ImageFont.truetype(font_path, 17) if os.path.isfile(font_path) else ImageFont.load_default()
crop = [float(v) for v in a.crop.split(",")] if a.crop else None
tiles = []
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a.t0), "-to", str(a.t1), "-i", a.mp4, "-vf", f"fps={a.fps}",
                    os.path.join(td, "f%04d.png")], check=True)
    for i, f in enumerate(sorted(os.listdir(td))):
        im = Image.open(os.path.join(td, f)).convert("RGB")
        if crop:
            W, H = im.size; x, y, w, h = crop; im = im.crop((int(x * W), int(y * H), int((x + w) * W), int((y + h) * H)))
        tiles.append((f"{a.t0 + i / a.fps:.3f}", im.resize((a.width, int(im.height * a.width / im.width)))))
if not tiles: raise SystemExit(f"no frames between {a.t0} and {a.t1} in {a.mp4}")
if len(tiles) > 60: tiles = tiles[:60]; print("only the first 60 frames: narrow t0-t1")
w = a.width; h = tiles[0][1].height; rows = (len(tiles) + a.cols - 1) // a.cols
sheet = Image.new("RGB", (a.cols * (w + 4), rows * (h + 4)), "black"); d = ImageDraw.Draw(sheet)
for i, (lab, im) in enumerate(tiles):
    x = (i % a.cols) * (w + 4); y = (i // a.cols) * (h + 4); sheet.paste(im, (x, y))
    d.rectangle([x, y, x + 10 + 10 * len(lab), y + 22], fill="black"); d.text((x + 4, y + 2), lab, fill="yellow", font=font)
sheet.save(a.out); print(f"{a.out}: {len(tiles)} frames")
