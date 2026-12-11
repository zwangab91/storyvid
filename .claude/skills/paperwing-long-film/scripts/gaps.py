"""The silence between two lines of narration at every scene change, measured on the export's own voice mix.

    python3 -I gaps.py <film dir> [--seam-pause natural|off|SEC]

<film dir> is a pulled version with media (store pull). The film is laid out exactly as the render lays it out
(paperwing.cinema.Film: the film's own "seamPause", or --seam-pause for this check), its music is left out, and at
each cut the script finds the last word before it and the first word after it. A gap under 0.5 s is a line running
into the next; a One-Take chapter seam (where one chapter of narration meets the next) is marked "seam", since
that is where Paperwing's timing leaves about 0.1 s unless the film has a seam pause (manifest "seam_pause": true).
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402

from paperwing.cinema import SAMPLE_RATE, Film, is_one_take_seam  # noqa: E402

TIGHT = 0.5  # seconds: below this a line runs into the next


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir")
    ap.add_argument("--seam-pause", help="natural, off or seconds (default: the film's own)")
    a = ap.parse_args()
    sp = a.seam_pause
    if sp not in (None, "natural", "off"):
        sp = float(sp)
    p = json.load(open(os.path.join(a.dir, "project.json"), encoding="utf-8"))
    film = Film(copy.deepcopy(p), a.dir, log=lambda *x: None, seam_pause=sp)
    for x in film.assets:  # the voices alone
        x["musicKey"] = x["musicUrl"] = None
        if x["visual"] is not None and getattr(x["visual"], "is_video", False):
            x["visual"].close()
    mix = film.audio().mean(axis=1)
    hop = SAMPLE_RATE // 100
    n = len(mix) // hop
    rms = np.sqrt((mix[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    voiced = rms[rms > 0.005]
    thr = max(0.006, float(np.percentile(voiced, 75)) * 0.10) if len(voiced) else 0.006
    loud = rms >= thr
    scenes = p["scenes"]
    print(f"{p.get('title', '')}: {len(scenes)} beats, {film.total:.1f} s; seam pause: "
          f"{'off (Paperwing)' if not film.seam_pause else f'{film.seam_pause:g} s'}")
    print(f"{'cut':>7}  {'gap':>5}  {'voice in':>8}")
    gaps = []
    for i in range(len(scenes) - 1):
        cut = film.starts[i + 1]
        c = int(round(cut * 100))
        lo = c
        while lo > 0 and not loud[lo - 1]:
            lo -= 1
        hi = c
        while hi < n and not loud[hi]:
            hi += 1
        gap, lead = (hi - lo) / 100, (hi - c) / 100
        seam = is_one_take_seam(scenes[i], scenes[i + 1], film.masters)
        gaps.append((i, gap, seam))
        flag = "  <- tight" if gap < TIGHT else ""
        print(f"{scenes[i].get('index', i + 1):>3}→{scenes[i + 1].get('index', i + 2):<3}  {gap:5.2f}  {lead:8.2f}"
              f"{'  seam' if seam else ''}{flag}")
    g = np.array([x[1] for x in gaps]) if gaps else np.array([0.0])
    tight = [scenes[i].get("index", i + 1) for i, gap, _ in gaps if gap < TIGHT]
    seams = sum(1 for x in gaps if x[2])
    print(f"\ngaps: min {g.min():.2f}  median {np.median(g):.2f}  max {g.max():.2f}; {seams} chapter seams; "
          f"{len(tight)} under {TIGHT} s" + (f" (after beat {', '.join(map(str, tight))})" if tight else ""))
    if tight and not film.seam_pause and all(x[2] for x in gaps if x[1] < TIGHT):
        print('every tight cut is a chapter seam: "seam_pause": true in the film\'s manifest fixes them (free)')
    return 0


if __name__ == "__main__":
    sys.exit(main())
