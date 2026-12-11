"""The pitch of a beat's narration, and of each of its voice takes, to check Mandarin tones by eye.

    python3 -I pitch.py <film dir> <beat> [--takes] [--near 邓林] [--out pitch.png]

<film dir> is a pulled version with media (store pull). One panel per recording: the line the film plays now (the
beat's slice of its One-Take chapter), then, with --takes, every take in the beat's "voiceTakes" (manifest
"voice_takes"). Each shows the pitch (F0) in semitones from the narrator's median and the loudness; one syllable is
one loudness bump, one character. Tone 1 is high and level, tone 2 rises, tone 3 dips low (often just low and
creaky), tone 4 falls from high. --near shades where the given characters roughly are (by their place in the line).
The panel titles give each take's speech length and its difference from the film's line: the slice grows by that
much when the take goes in, so prefer a take that fits the beat's clip (pick.py prints the clip's and the slice's lengths).
Needs `pip install praat-parselmouth matplotlib`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402

from paperwing import pipeline as P  # noqa: E402
from paperwing.voicetakes import _amp, _bounds, _mono  # noqa: E402

PUNCT = set("，。、；：？！“”‘’（）《》…—,.;:?!\"'()- \n")


def speech(path: str) -> tuple[float, float, float]:
    """(start, end, total) seconds of the speech in a WAV, trimmed as voice takes are."""
    with open(path, "rb") as f:
        pcm = P.parse_wav_pcm16(f.read())
    x, sr = _mono(pcm), pcm["sampleRate"]
    amp, _ = _amp(pcm)
    b = _bounds(x, sr, amp, 0, len(x)) or (0, len(x))
    return b[0] / sr, b[1] / sr, len(x) / sr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir")
    ap.add_argument("beat", type=int)
    ap.add_argument("--takes", action="store_true", help="also every take in the beat's voiceTakes")
    ap.add_argument("--near", help="characters to shade, e.g. 邓林")
    ap.add_argument("--out", help="PNG to write (default /tmp/pitch_<beat>.png)")
    a = ap.parse_args()
    try:
        import parselmouth
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("needs: pip install praat-parselmouth matplotlib", file=sys.stderr)
        return 2
    p = json.load(open(os.path.join(a.dir, "project.json"), encoding="utf-8"))
    s = p["scenes"][a.beat - 1]
    text = s.get("narrationText") or ""
    rows = [("film", s.get("narrationAudio"))]
    if a.takes:
        rows += [(f"take {t['take']}", t["audio"]) for t in s.get("voiceTakes") or []]
    rows = [(n, os.path.join(a.dir, r)) for n, r in rows if r and os.path.exists(os.path.join(a.dir, r))]
    if not rows:
        print(f"beat {a.beat}: no audio found (pull the version with its media)", file=sys.stderr)
        return 1
    chars = [c for c in text if c not in PUNCT]
    near = None
    if a.near:
        j = "".join(chars).find(a.near)
        if j >= 0:
            near = (j / len(chars), (j + len(a.near)) / len(chars))
    ref = None
    fig, axes = plt.subplots(len(rows), 1, figsize=(15, 2.6 * len(rows)), squeeze=False)
    base = None
    print(f"beat {a.beat}: {text}")
    for ax, (name, path) in zip(axes[:, 0], rows):
        t0, t1, total = speech(path)
        snd = parselmouth.Sound(path).convert_to_mono()
        pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=400)
        f, tt = pitch.selected_array["frequency"], pitch.xs()
        if ref is None:
            ref = float(np.median(f[f > 0])) if (f > 0).any() else 100.0
        st = np.where(f > 0, 12 * np.log2(np.maximum(f, 1) / ref), np.nan)
        inten = snd.to_intensity(time_step=0.01)
        length = t1 - t0
        if base is None:
            base = length
        diff = length - base
        title = f"{name}: speech {length:.2f}s" + ("" if name == "film" else f" ({'+' if diff >= 0 else ''}{diff:.2f}s)")
        print("  " + title)
        if near:
            ax.axvspan(t0 + max(0, near[0] - 0.12) * length, t0 + min(1, near[1] + 0.12) * length, color="gold",
                       alpha=0.25, lw=0)
        ax.plot(tt, st, "o-", ms=2, color="tab:blue")
        ax.axhline(0, color="gray", lw=0.5)
        ax.set_ylim(-12, 15)
        ax.set_xlim(max(0, t0 - 0.1), t1 + 0.1)
        ax.set_ylabel("semitones")
        ax.set_title(title, loc="left", fontsize=10)
        ax.set_xticks(np.arange(0, total, 0.1), minor=True)
        ax.grid(True, which="both", axis="x", alpha=0.25)
        a2 = ax.twinx()
        a2.plot(inten.xs(), inten.values[0], color="tab:orange", lw=0.8, alpha=0.6)
        a2.set_yticks([])
    axes[-1, 0].set_xlabel("seconds")
    plt.tight_layout()
    out = a.out or f"/tmp/pitch_{a.beat}.png"
    plt.savefig(out, dpi=80)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
