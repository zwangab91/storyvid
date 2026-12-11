"""Shared helpers for the voice-fix scripts: a pulled film's beat, its recordings, pitch in semitones, and the
alignment of one reading of a line to another (DTW on MFCCs). Needs `pip install praat-parselmouth matplotlib`."""
from __future__ import annotations

import json
import os
import sys

import numpy as np

try:
    import parselmouth
except ImportError:  # pragma: no cover - the scripts say what to install
    print("needs: pip install praat-parselmouth matplotlib", file=sys.stderr)
    raise SystemExit(2)

PUNCT = set("，。、；：？！“”‘’（）《》…—,.;:?!\"'()- \n")


def beat(root: str, n: int) -> dict:
    """Scene n (1-based, the number the site shows) of a pulled film."""
    p = json.load(open(os.path.join(root, "project.json"), encoding="utf-8"))
    if not 1 <= n <= len(p["scenes"]):
        raise SystemExit(f"beat {n}: the film has {len(p['scenes'])} beats")
    return p["scenes"][n - 1]


def line_wav(root: str, s: dict) -> str:
    """The beat's line as the film plays it now (its slice of the One-Take chapter)."""
    path = os.path.join(root, s.get("narrationAudio") or "")
    if not s.get("narrationAudio") or not os.path.exists(path):
        raise SystemExit("no narration audio found: pull the version with its media (store pull, without --no-media)")
    return path


def take_wav(root: str, s: dict, k: int) -> str:
    for t in s.get("voiceTakes") or []:
        if int(t["take"]) == k:
            return os.path.join(root, t["audio"])
    have = [t["take"] for t in s.get("voiceTakes") or []]
    raise SystemExit(f"beat has no take {k} (takes: {have or 'none; run the manifest with \"voice_takes\" first'})")


def takes(root: str, s: dict) -> list[tuple[int, str]]:
    return [(int(t["take"]), os.path.join(root, t["audio"])) for t in s.get("voiceTakes") or []
            if os.path.exists(os.path.join(root, t["audio"]))]


def sound(path: str):
    return parselmouth.Sound(path).convert_to_mono()


def f0(snd, step: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    """(times, Hz with 0 where unvoiced)."""
    p = snd.to_pitch_ac(time_step=step, pitch_floor=60, pitch_ceiling=400)
    return np.array(p.xs()), p.selected_array["frequency"]


def median_hz(snd) -> float:
    _, f = f0(snd)
    return float(np.median(f[f > 0])) if (f > 0).any() else 100.0


def semitones(f: np.ndarray, ref_hz: float) -> np.ndarray:
    return np.where(f > 0, 12 * np.log2(np.maximum(f, 1) / ref_hz), np.nan)


def feats(snd) -> tuple[np.ndarray, np.ndarray]:
    """MFCCs without c0 (loudness), standardised, and their times: what the alignment compares."""
    m = snd.to_mfcc(number_of_coefficients=12, window_length=0.025, time_step=0.01)
    a = m.to_array()[1:].T
    return (a - a.mean(0)) / (a.std(0) + 1e-9), np.array(m.xs())


def dtw(A: np.ndarray, B: np.ndarray) -> list[tuple[int, int]]:
    """The cheapest monotone pairing of frames of A with frames of B."""
    n, m = len(A), len(B)
    d = np.sqrt(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
    D = np.full((n + 1, m + 1), np.inf)
    D[0, 0] = 0
    for i in range(1, n + 1):
        Di, Dp, di = D[i], D[i - 1], d[i - 1]
        for j in range(1, m + 1):
            Di[j] = di[j - 1] + min(Dp[j], Di[j - 1], Dp[j - 1])
    i, j, path = n, m, []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        k = int(np.argmin([D[i - 1, j - 1], D[i - 1, j], D[i, j - 1]]))
        i, j = (i - 1, j - 1) if k == 0 else (i - 1, j) if k == 1 else (i, j - 1)
    return path[::-1]


class Aligned:
    """A take aligned to the reference line: where a stretch of the reference is in the take, and the take's times
    mapped onto the reference's time axis."""

    def __init__(self, ref_snd, take_snd):
        rA, self.rx = feats(ref_snd)
        tA, self.tx = feats(take_snd)
        path = dtw(rA, tA)
        self.ri = np.array([a for a, _ in path])
        self.ti = np.array([b for _, b in path])

    def window(self, t0: float, t1: float) -> tuple[float, float]:
        sel = (self.rx[self.ri] >= t0) & (self.rx[self.ri] <= t1)
        if not sel.any():
            return t0, t1
        return float(self.tx[self.ti[sel]].min()), float(self.tx[self.ti[sel]].max())

    def to_ref(self, t: np.ndarray) -> np.ndarray:
        tx, fx = self.tx[self.ti], self.rx[self.ri]
        order = np.argsort(tx, kind="stable")
        tx, fx = tx[order], fx[order]
        ux, idx = np.unique(tx, return_index=True)
        fmap = np.array([fx[i:j].mean() for i, j in zip(idx, list(idx[1:]) + [len(fx)])])
        return np.interp(t, ux, fmap)


def speech_len(snd) -> float:
    """Seconds from the first loud sample to the last (a rough speech length, to compare takes)."""
    x = snd.values[0]
    loud = np.abs(x) > 0.01
    thr = max(0.008, min(0.022, float(np.sqrt(np.mean(x[loud] ** 2))) * 0.14)) if loud.any() else 0.01
    idx = np.nonzero(np.abs(x) >= thr)[0]
    return (idx[-1] - idx[0]) / snd.sampling_frequency if len(idx) else 0.0


def voiced_runs(st: np.ndarray, gap: int = 2, least: int = 5) -> list[np.ndarray]:
    """The voiced stretches of a pitch track (split where it is unvoiced for `gap` frames or more): usually one per
    syllable where a consonant is voiceless (k, f, sh, t), but two syllables joined by l, m, n, y or w run together."""
    out, cur, off = [], [], 0
    for v in st:
        if np.isnan(v):
            off += 1
            if off >= gap and cur:
                out.append(np.array(cur))
                cur = []
        else:
            off = 0
            cur.append(v)
    if cur:
        out.append(np.array(cur))
    return [r for r in out if len(r) >= least]


def shapes(st: np.ndarray) -> str:
    """Each voiced stretch as start→end (lowest), e.g. "+5.1→+4.0 | +8.3→-7.0": level, falling, rising, dipping."""
    rs = voiced_runs(st)
    if not rs:
        return "no pitch"
    return " | ".join(f"{r[:2].mean():+.1f}→{r[-2:].mean():+.1f}" + (f" ({r.min():+.1f})" if r.min() < min(
        r[:2].mean(), r[-2:].mean()) - 1.5 else "") for r in rs)


def plt():
    import logging
    import matplotlib
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    matplotlib.use("Agg")
    import matplotlib.pyplot as p
    p.rcParams["font.sans-serif"] = ["WenQuanYi Zen Hei", "Noto Sans CJK SC", "Noto Sans SC", "DejaVu Sans"]
    return p
