"""Every character sheet of a pulled film in one grid (head and full figure, with id and name), to judge the cast as
a viewer would: does each design belong to the story's culture and era, the film's style, and the brand?

Usage: python3 -I castsheet.py <pulled film dir> <out.jpg> [--font <ttf/ttc>]
"""
import argparse
import json
import os

from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("film")
ap.add_argument("out")
ap.add_argument("--font", default=os.environ.get("STORYSHEET_FONT", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"))
a = ap.parse_args()

font = ImageFont.truetype(a.font, 22)
p = json.load(open(os.path.join(a.film, "project.json")))
tiles = []
for c in p.get("characters", []):
    img = c.get("referenceSheetImage") or ""
    path = os.path.join(a.film, img) if img and not img.startswith(("http", "data:")) else None
    if not path or not os.path.exists(path):
        print(f"{c.get('id')}: no sheet on disk ({str(img)[:60]})")
        continue
    im = Image.open(path).convert("RGB")
    im.thumbnail((420, 420))
    t = Image.new("RGB", (420, 450), "white")
    t.paste(im, ((420 - im.width) // 2, 30))
    ImageDraw.Draw(t).text((6, 2), f"{c.get('id')} {c.get('name')}"[:34], fill="black", font=font)
    tiles.append(t)
if not tiles:
    raise SystemExit("no sheets found: pull the film with its media")
cols = 4
rows = (len(tiles) + cols - 1) // cols
out = Image.new("RGB", (cols * 420, rows * 450), "white")
for i, t in enumerate(tiles):
    out.paste(t, ((i % cols) * 420, (i // cols) * 450))
out.save(a.out, quality=85)
print(a.out, len(tiles), "sheets")
