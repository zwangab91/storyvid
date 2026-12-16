"""Where something pops, vanishes, flickers or morphs inside a beat's own clip (the raw clip in media/, before the
render): a quick scan of remade clips before the film is rendered, or of a take you might put back.

    python3 -I .claude/skills/paperwing-long-film/scripts/glitch.py <film dir> [<beat> ...] [--fps 12] [--top 3]

It measures the temporal acceleration |f(t) - (f(t-1) + f(t+1)) / 2| per 16x16 block of a small grey copy of the clip
at FPS frames a second. Smooth motion and camera moves cancel out; a thing that appears or vanishes in one step, or a
shape that jitters, does not. Prints, per beat, the TOP highest peaks: time in the clip, score (x the clip's median)
and the block's region (x,y fractions of the frame). A pointer to look at (filmzoom.py on the clip's mp4, around
that time), not a verdict: a fast wingbeat scores, a slow melt does not. No beats: every beat with a clip.
For the whole rendered film at its own frame rate, use sheets.py (glitch.tsv).
"""
import argparse
import json
import os
import subprocess

import numpy as np

ap = argparse.ArgumentParser(description="Peaks of abrupt change inside each beat's clip.")
ap.add_argument("film", help="pulled film folder (project.json, media/)")
ap.add_argument("beats", nargs="*", type=int, help="beats to scan (default: all)")
ap.add_argument("--fps", type=float, default=12, help="frames a second scanned (default 12)")
ap.add_argument("--top", type=int, default=3, help="peaks printed per beat (default 3)")
a = ap.parse_args()
fps, top, film, want = a.fps, a.top, a.film, a.beats or None
p = json.load(open(os.path.join(film, "project.json"), encoding="utf-8"))
W, H, B = 256, 144, 16
for s in p["scenes"]:
    if want and s["index"] not in want: continue
    clip = os.path.join(film, s.get("videoClipUrl") or "")
    if not os.path.isfile(clip): continue
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    if len(f) < 5: continue
    acc = np.abs(f[1:-1] - (f[:-2] + f[2:]) / 2)
    blk = acc.reshape(len(acc), H // B, B, W // B, B).mean(axis=(2, 4))
    score = blk.max(axis=(1, 2))
    med = float(np.median(score)) or 1.0
    order = np.argsort(-score)
    picked = []
    for k in order:
        if any(abs(k - j) < fps * 0.5 for j in picked): continue
        picked.append(k)
        if len(picked) >= top: break
    out = []
    for k in picked:
        by, bx = np.unravel_index(np.argmax(blk[k]), blk[k].shape)
        t = (k + 1) / fps
        out.append(f"{t:5.2f}s x{score[k] / med:4.1f} at ({bx * B / W:.2f},{by * B / H:.2f})")
    print(f"beat {s['index']:>2}: " + " | ".join(out))
