"""Port of the measuring helpers in Paperwing's src/utils/apiClient.ts (which run in the browser there).

measureAudioDuration decodes the voiceover, trims trailing silence below 0.008 and adds 0.25 s, rounded up to a tenth;
measureVideoDuration reads the clip's duration rounded to whole seconds.
"""
from __future__ import annotations

import math
import re
import struct

from .pipeline import NOV30, PAPERWING, data_url_bytes, js_round, parse_wav_pcm16


def estimate_speech_seconds(text: str, language: str) -> int:
    t = text.strip()
    if not t:
        return 5
    if language == "zh":
        return max(3, math.ceil(len(re.sub(r"\s+", "", t)) / 3.1 + 0.6))
    return max(3, math.ceil(len([w for w in re.split(r"\s+", t) if w]) / 2.15 + 0.6))


def compute_target_video_duration_sec(scene: dict, mode: str, language: str, paperwing: str = PAPERWING) -> int:
    if mode and mode != "auto":
        digits = re.sub(r"[^0-9]", "", mode)
        if digits:
            return max(3, min(15, int(digits)))
    nd = scene.get("narrationDurationSec")
    if nd and nd > 0:
        # strictly single-shot 3–15 s Omni Flash clip covering narration + dissolve tail (b6556b2: + 1.0 s)
        return max(3, min(15, math.ceil(nd + shot_padding(paperwing))))
    est = estimate_speech_seconds(scene.get("narrationText") or "", language)
    longest = max(scene.get("durationSec") or 6, est)
    return max(3, min(15, longest if paperwing == NOV30 else math.ceil(longest)))


def shot_padding(paperwing: str = PAPERWING) -> float:
    """What a beat's clip adds to its voiceover: 0.9 s (b6556b2: 1.0 s)."""
    return 1.0 if paperwing == NOV30 else 0.9


def measure_audio_duration(url: str) -> float:
    """The browser decodes the WAV and trims trailing silence (threshold 0.008 ≈ -42 dB) before adding 0.25 s."""
    import numpy as np  # here, not at the top: the studio web app's hosted function imports this module without numpy
    raw, _ = data_url_bytes(url)
    try:
        pcm = parse_wav_pcm16(raw)
    except Exception:
        return 6.0
    ch0 = pcm["samples"][::pcm["numChannels"]].astype(np.float64) / 32768
    loud = np.nonzero(np.abs(ch0) >= 0.008)[0]
    last = int(loud[-1]) if len(loud) else 0
    total = len(ch0) / pcm["sampleRate"]
    trimmed = min(total, last / pcm["sampleRate"] + 0.25)
    return max(2.5, math.ceil(trimmed * 10) / 10)


def mp4_duration(raw: bytes) -> float | None:
    """Duration from the movie header (mvhd) of an MP4."""
    def boxes(buf, start, end):
        i = start
        while i + 8 <= end:
            size, kind = struct.unpack_from(">I4s", buf, i)
            hdr = 8
            if size == 1:
                size = struct.unpack_from(">Q", buf, i + 8)[0]
                hdr = 16
            elif size == 0:
                size = end - i
            yield kind, i + hdr, i + size
            i += size
    for kind, a, b in boxes(raw, 0, len(raw)):
        if kind == b"moov":
            for k2, a2, b2 in boxes(raw, a, b):
                if k2 == b"mvhd":
                    ver = raw[a2]
                    if ver == 1:
                        scale, dur = struct.unpack_from(">IQ", raw, a2 + 20)
                    else:
                        scale, dur = struct.unpack_from(">II", raw, a2 + 12)
                    return dur / scale if scale else None
    return None


def measure_video_duration(url: str) -> int | None:
    raw, _ = data_url_bytes(url)
    d = mp4_duration(raw)
    return js_round(d) if d and d > 0 else None
