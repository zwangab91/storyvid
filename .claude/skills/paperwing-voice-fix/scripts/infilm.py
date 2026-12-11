"""Does the rendered film play the beat's new line? Finds each beat's line in the film's sound track.

    python3 -I infilm.py <film dir> <film.mp4> <beat> [<beat> ...] [--before <old film dir>]

<film dir> is a pulled version with media and renders (store pull --renders). For each beat it looks for the beat's
line as the project now has it (its slice of the One-Take chapter, the take spliced in) in the film's sound around the
beat's cut, and prints how well it matches (correlation r, 1 = the same audio; the music under it keeps it a little
below) and where (seconds after the cut; a chapter's first line starts later when the film has a seam pause). With
--before, the line the older version played is looked for too: it should not be there (r near 0). r above ~0.9 for
the new line and below ~0.2 for the old one means the film carries the fix.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402

from paperwing.cinema import Film  # noqa: E402

SR = 16000


def pcm(path: str, start: float | None = None, dur: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{start:.3f}"] if start is not None else []) + ["-i", path]
    cmd += (["-t", f"{dur:.3f}"] if dur else []) + ["-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.float32)


def find(hay: np.ndarray, needle: np.ndarray) -> tuple[float, int]:
    """(best normalised correlation, offset in samples) of needle inside hay, by FFT."""
    n, m = len(hay), len(needle)
    if m > n:
        return 0.0, 0
    size = 1 << int(np.ceil(np.log2(n + m)))
    c = np.fft.irfft(np.fft.rfft(hay, size) * np.conj(np.fft.rfft(needle, size)), size)[:n - m + 1]
    sq = np.concatenate([[0.0], np.cumsum(hay.astype(np.float64) ** 2)])
    energy = np.sqrt(np.maximum(sq[m:] - sq[:-m], 1e-12)) * np.sqrt(float((needle.astype(np.float64) ** 2).sum()))
    r = c / energy
    i = int(np.argmax(r))
    return float(r[i]), i


def layout(root: str) -> tuple[dict, list[float]]:
    p = json.load(open(os.path.join(root, "project.json"), encoding="utf-8"))
    f = Film(copy.deepcopy(p), root, log=lambda *a: None)
    return p, list(f.starts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir")
    ap.add_argument("film")
    ap.add_argument("beats", type=int, nargs="+")
    ap.add_argument("--before", help="an older pulled version: its line for each beat should be gone")
    a = ap.parse_args()
    p, starts = layout(a.dir)
    old = json.load(open(os.path.join(a.before, "project.json"), encoding="utf-8")) if a.before else None
    bad = 0
    for b in a.beats:
        s = p["scenes"][b - 1]
        line = pcm(os.path.join(a.dir, s["narrationAudio"]))
        t0 = max(0.0, starts[b - 1] - 1.0)
        hay = pcm(a.film, t0, len(line) / SR + 5.0)
        r, i = find(hay, line)
        msg = f"beat {b}: new line r={r:.3f} at {t0 + i / SR - starts[b - 1]:+.2f}s after the cut"
        ok = r >= 0.9
        if old:
            o = os.path.join(a.before, old["scenes"][b - 1]["narrationAudio"])
            if os.path.exists(o):
                ro, io = find(hay, pcm(o)[:len(line)])
                msg += f" | old line r={ro:.3f}"
                ok = ok and ro < 0.2
            else:
                msg += " | old line: not in --before (pull it with its media)"
        print(msg + ("" if ok else "   <- check"))
        bad += not ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
