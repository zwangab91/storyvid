"""The film read as a story: each beat's line (and its translation) beside three frames of its clip (10 / 50 / 90 %),
eight beats a page, in story order. A beat with no clip yet shows its keyframe. Read the pages against the story's
ledger (who exists now, their ages, sizes, counts and states) and ask of every beat: given what the story has told us
so far, can this picture exist now? (SKILL.md, Phase 3 step 5.)

    python3 -I .claude/skills/paperwing-long-film/scripts/storysheet.py <pulled project dir> <out dir>

Writes <out dir>/p01.jpg, p02.jpg, ...; read them with the Read tool. The folder must be pulled with media. Needs
ffmpeg and a CJK font (WenQuanYi Zen Hei; set STORYSHEET_FONT to another .ttc/.ttf).
"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
F = os.environ.get("STORYSHEET_FONT", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc")
font = ImageFont.truetype(F, 22); small = ImageFont.truetype(F, 18)
sc = sorted(json.load(open(f"{d}/project.json", encoding="utf-8"))["scenes"], key=lambda s: int(s["index"]))
W, H = 400, 225
tmp = tempfile.mkdtemp()
def frame(v, t, path):
    subprocess.run(["ffmpeg", "-v", "0", "-y", "-ss", f"{t:.2f}", "-i", v, "-frames:v", "1", "-vf", f"scale={W}:{H}", path])
    return Image.open(path) if os.path.exists(path) else Image.new("RGB", (W, H), "gray")
def wrap(text, f, width, draw):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=f) > width: lines.append(cur); cur = ch
        else: cur += ch
    if cur: lines.append(cur)
    return lines
rows = []
for s in sc:
    v = os.path.join(d, s.get("videoClipUrl") or "")
    imgs = []
    if s.get("videoClipUrl") and os.path.exists(v):
        dur = float(subprocess.check_output(["ffprobe", "-v", "0", "-show_entries", "format=duration", "-of", "csv=p=0", v]))
        for k, p in enumerate((0.1, 0.5, 0.9)):
            imgs.append(frame(v, dur * p, f"{tmp}/{s['index']}_{k}.png"))
    else:  # no clip yet: the keyframe, or grey
        k = os.path.join(d, s.get("keyframeImage") or "")
        im = Image.open(k).convert("RGB").resize((W, H)) if s.get("keyframeImage") and os.path.exists(k) \
            else Image.new("RGB", (W, H), "gray")
        imgs = [im, Image.new("RGB", (W, H), "white"), Image.new("RGB", (W, H), "white")]
    row = Image.new("RGB", (3 * W + 620, H + 8), "white")
    for k, im in enumerate(imgs): row.paste(im, (k * W, 4))
    dr = ImageDraw.Draw(row)
    y = 6
    dr.text((3 * W + 10, y), f"{s['index']}. {s.get('title','')}", font=font, fill="black"); y += 30
    for ln in wrap(s.get("narrationText") or "", font, 600, dr)[:4]: dr.text((3 * W + 10, y), ln, font=font, fill="black"); y += 27
    for ln in wrap(s.get("translationText") or "", small, 600, dr)[:4]: dr.text((3 * W + 10, y), ln, font=small, fill="#555"); y += 22
    rows.append(row)
for p in range(0, len(rows), 8):
    page = Image.new("RGB", (rows[0].width, sum(r.height for r in rows[p:p+8])), "white")
    y = 0
    for r in rows[p:p+8]: page.paste(r, (0, y)); y += r.height
    page.save(f"{out}/p{p//8+1:02d}.jpg", quality=82)
print(out, (len(rows) + 7) // 8, "pages")
