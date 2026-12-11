"""Find the misread word in every voice take of a beat and print its pitch, take by take, to choose the take.

    python3 -I pick.py <film dir> <beat> <t0> <t1> [--ref <wav>] [--out pick.png]

<t0>-<t1> is where the word is in the beat's line as the film plays it now (find it with pitch.py --near and pin it
with zoom.py). Each take ("voiceTakes", made by a manifest's "voice_takes") is aligned to that line (DTW on MFCCs),
so the same word is found in every take however its timing differs. Per take it prints the word's window and its
pitch (semitones from the line's median voice pitch) as one "start→end (lowest)" per voiced stretch (a syllable,
where a voiceless consonant separates them), and the take's speech length against the line's (the beat's slice
grows by that difference when the take goes in). The plot shows the window in each recording, the line first, and
decides: the numbers only sort the takes. --ref aligns against another recording instead (a take you trust).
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
    ap.add_argument("t0", type=float)
    ap.add_argument("t1", type=float)
    ap.add_argument("--ref", help="the recording the window is in (default: the line the film plays)")
    ap.add_argument("--out", help="PNG (default /tmp/pick_<beat>.png)")
    a = ap.parse_args()
    s = T.beat(a.dir, a.beat)
    ref = a.ref or T.line_wav(a.dir, s)
    rows = T.takes(a.dir, s)
    if not rows:
        print(f"beat {a.beat} has no takes: run its manifest with \"voice_takes\" and pull that version", file=sys.stderr)
        return 1
    rsnd = T.sound(ref)
    med = T.median_hz(rsnd)
    base = T.speech_len(rsnd)
    print(f"beat {a.beat}: {s.get('narrationText', '')}")
    print(f"  its clip {s.get('videoDurationSec', '?')}s, its slice of the chapter {s.get('narrationDurationSec', '?')}s "
          f"(the slice changes by a take's difference; over 13.8s is refused)")
    out_rows = [("line", ref, a.t0, a.t1)]
    tt, ff = T.f0(rsnd)
    st = T.semitones(ff, med)
    w = st[(tt >= a.t0) & (tt <= a.t1)]
    print(f"  line  : {a.t0:.2f}-{a.t1:.2f}s  {T.shapes(w):<40} speech {base:.2f}s")
    for k, path in rows:
        snd = T.sound(path)
        w0, w1 = T.Aligned(rsnd, snd).window(a.t0, a.t1)
        tt, ff = T.f0(snd)
        st = T.semitones(ff, med)
        n = T.speech_len(snd)
        print(f"  take {k}: {w0:.2f}-{w1:.2f}s  {T.shapes(st[(tt >= w0) & (tt <= w1)]):<40} "
              f"speech {n:.2f}s ({n - base:+.2f})")
        out_rows.append((f"take {k}", path, w0, w1))
    plt = T.plt()
    fig, axes = plt.subplots(len(out_rows), 1, figsize=(9, 1.9 * len(out_rows)), squeeze=False)
    for ax, (name, path, w0, w1) in zip(axes[:, 0], out_rows):
        tt, ff = T.f0(T.sound(path))
        st = T.semitones(ff, med)
        m = (tt >= w0 - 0.25) & (tt <= w1 + 0.25)
        ax.plot(tt[m], st[m], "o-", ms=2.5)
        ax.axvspan(w0, w1, color="gold", alpha=0.3, lw=0)
        ax.axhline(0, color="gray", lw=0.5)
        ax.set_ylim(-12, 15)
        ax.set_title(f"{name}: {w0:.2f}-{w1:.2f}s", loc="left", fontsize=9)
    plt.tight_layout()
    out = a.out or f"/tmp/pick_{a.beat}.png"
    plt.savefig(out, dpi=80)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
