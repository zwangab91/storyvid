"""A take's pitch laid over the film's line, word for word, to see whether the take reads any other syllable
differently from the line (a fix that brings a new misread is no fix).

    python3 -I overlay.py <film dir> <beat> <take> [<take> ...] [--out overlay.png]

One panel per take: the line's pitch (black) and the take's (red), the take's times mapped onto the line's (DTW on
MFCCs), in semitones from the line's median. Where the two contours part on a syllable other than the misread word,
look closer (zoom.py): the take may read that one wrong. Every take differs a little in level and speed; a syllable
whose shape changes (rise for fall, level for dip) is what matters.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tonelib as T  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir")
    ap.add_argument("beat", type=int)
    ap.add_argument("takes", type=int, nargs="+")
    ap.add_argument("--ref", help="the recording to lay the takes over (default: the line the film plays)")
    ap.add_argument("--out", help="PNG (default /tmp/overlay_<beat>.png)")
    a = ap.parse_args()
    s = T.beat(a.dir, a.beat)
    rsnd = T.sound(a.ref or T.line_wav(a.dir, s))
    med = T.median_hz(rsnd)
    rt, rf = T.f0(rsnd)
    plt = T.plt()
    fig, axes = plt.subplots(len(a.takes), 1, figsize=(16, 2.8 * len(a.takes)), squeeze=False)
    for ax, k in zip(axes[:, 0], a.takes):
        snd = T.sound(T.take_wav(a.dir, s, k))
        tt, tf = T.f0(snd)
        warped = T.Aligned(rsnd, snd).to_ref(tt)
        ax.plot(rt, T.semitones(rf, med), "o", ms=2, color="black", label="line")
        ax.plot(warped, T.semitones(tf, med), "o", ms=2, color="tab:red", alpha=0.7, label=f"take {k}")
        ax.set_ylim(-12, 16)
        ax.axhline(0, lw=0.5, color="gray")
        ax.legend(loc="upper right", fontsize=8)
        ax.set_xticks(np.arange(0, rsnd.xmax, 0.1), minor=True)
        ax.grid(True, which="both", axis="x", alpha=0.25)
        ax.set_title(f"beat {a.beat} take {k}: {s.get('narrationText', '')}", loc="left", fontsize=10)
    plt.tight_layout()
    out = a.out or f"/tmp/overlay_{a.beat}.png"
    plt.savefig(out, dpi=72)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
