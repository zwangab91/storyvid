"""A close look at a few syllables: spectrogram, pitch and loudness, to find where each syllable starts and ends and
read its tone.

    python3 -I zoom.py <film dir> <beat> <t0> <t1> [--take K T0 T1] ... [--out zoom.png]

The first panel is <t0>-<t1> of the beat's line as the film plays it; each --take adds that take's own window (the
one pick.py prints). Syllables are usually split by a dip in loudness (red), but a glide (y-, w-: 荫 yīn, 王 wáng)
or a vowel start barely dips: there the boundary shows in the spectrogram as the formants jumping. Read the pitch
(blue, semitones from the line's median) inside one syllable only; the jump between two syllables is not a tone.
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
    ap.add_argument("--take", nargs=3, action="append", default=[], metavar=("K", "T0", "T1"))
    ap.add_argument("--out", help="PNG (default /tmp/zoom_<beat>.png)")
    a = ap.parse_args()
    s = T.beat(a.dir, a.beat)
    line = T.line_wav(a.dir, s)
    items = [("line", line, a.t0, a.t1)] + [(f"take {k}", T.take_wav(a.dir, s, int(k)), float(x), float(y))
                                            for k, x, y in a.take]
    med = T.median_hz(T.sound(line))
    plt = T.plt()
    fig, axes = plt.subplots(len(items), 1, figsize=(10, 2.6 * len(items)), squeeze=False)
    for ax, (name, path, t0, t1) in zip(axes[:, 0], items):
        snd = T.sound(path)
        part = snd.extract_part(t0, t1, preserve_times=True)
        tt, f = T.f0(snd, step=0.005)
        m = (tt >= t0) & (tt <= t1)
        sp = part.to_spectrogram(window_length=0.008, maximum_frequency=5000)
        ax.pcolormesh(sp.x_grid(), sp.y_grid(), 10 * np.log10(sp.values + 1e-12), shading="auto", cmap="Greys",
                      vmin=-25)
        a2 = ax.twinx()
        a2.plot(tt[m], T.semitones(f[m], med), "o-", ms=2, color="tab:blue")
        a2.set_ylim(-12, 15)
        a2.axhline(0, lw=0.5, color="gray")
        it = part.to_intensity(time_step=0.005)
        a3 = ax.twinx()
        a3.plot(it.xs(), it.values[0], color="tab:red", lw=1)
        a3.set_yticks([])
        ax.set_title(f"{name}: {t0:.2f}-{t1:.2f}s", loc="left", fontsize=9)
        ax.set_xlim(t0, t1)
        ax.set_xticks(np.arange(round(t0, 1), t1, 0.05), minor=True)
        ax.grid(True, which="both", axis="x", alpha=0.3)
    plt.tight_layout()
    out = a.out or f"/tmp/zoom_{a.beat}.png"
    plt.savefig(out, dpi=80)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
