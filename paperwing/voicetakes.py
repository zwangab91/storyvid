"""Record one beat's line again, alone, and put the take you choose into the film (a deviation, opt-in).

Paperwing's own fix for one misread line is its Generate Voice button on that beat (StageMotionAudio
.generateVoiceForScene: one TTS request for the line, a "pickup"); a change to the Pronunciation Guide instead makes
Auto Produce record the whole One-Take narration again, every chapter of every beat, which in a long film re-rolls
every name in it and every beat's length. The voice is a draw: Kuafu v12 read 夸父 right in eight beats and as kuā fú
in beat 32 with the same guide, so one more draw can come out wrong too. Here a manifest asks for several takes of a
beat's line (each exactly the request Paperwing's button sends) and keeps them all, so you can listen to them (or
read their pitch) and choose; the take you choose is put into the film:

    "voice_takes": {"32": 5}        # make 5 takes of beat 32's line (paid: one TTS request each)
    "use_voice_take": {"32": 3}     # put take 3 into the film (free)

A beat that plays a slice of a One-Take chapter keeps its place in the chapter: the take's speech (from 0.08 s
before its first loud sample to 0.14 s after its last, the margins Paperwing's slicer leaves) replaces the line's
speech in the chapter's master track, at the line's loudness, and the narrator's pauses on either side stay as
recorded; the beats after it in the chapter move by the difference in length. A beat without a slice (a pickup
already) just takes the new take as its narration, as Paperwing's button does. The clips stay.

A beat listed in "voice_takes" with no "use_voice_take" whose recorded line is out of date (the manifest's new
pronunciation guide changes it) gets its first new take, so the film never sends a stale line to Auto Produce
(which would record the whole narration again); one that is up to date keeps its line until you choose a take."""
from __future__ import annotations

import base64
import os

import numpy as np

from . import pipeline as P
from .cinema import get_scene_one_take_span
from .measure import measure_audio_duration

MAX_TAKES = 8  # a run may make this many takes of one beat
LEAD, TAIL = 0.08, 0.14  # seconds kept before the first and after the last loud sample (pipeline's One-Take trim)
FADE = 0.01


class VoiceTakeError(ValueError):
    pass


def parse(m: dict) -> tuple[dict[int, int], dict[int, int]]:
    """The manifest's "voice_takes" and "use_voice_take" as {beat: count} and {beat: take}; raises VoiceTakeError."""
    out = []
    for key, top in (("voice_takes", MAX_TAKES), ("use_voice_take", None)):
        v = m.get(key)
        if v is None:
            out.append({})
            continue
        if not isinstance(v, dict) or not v:
            raise VoiceTakeError(f'"{key}" must map beat numbers to {"a number of takes" if top else "a take"}, '
                                 f'e.g. {{"32": {3 if top else 2}}}')
        d = {}
        for b, n in v.items():
            try:
                beat = int(b)
            except (TypeError, ValueError):
                raise VoiceTakeError(f'"{key}": {b!r} is not a beat number') from None
            if isinstance(n, bool) or not isinstance(n, int) or n < 1 or (top and n > top):
                raise VoiceTakeError(f'"{key}": beat {beat} needs a whole number from 1'
                                     + (f" to {top}" if top else "") + f" (got {n!r})")
            d[beat] = n
        out.append(d)
    return out[0], out[1]


def check(project: dict, takes: dict[int, int], picks: dict[int, int], is_fresh) -> None:
    """Before anything is paid: every beat named exists and has a line, every take chosen exists or is being made,
    and no other beat's line is out of date (Auto Produce would then record the whole narration again)."""
    scenes = project.get("scenes") or []
    for beat in sorted(set(takes) | set(picks)):
        if not 1 <= beat <= len(scenes):
            raise VoiceTakeError(f"beat {beat}: the film has beats 1 to {len(scenes)}")
        s = scenes[beat - 1]
        if not (s.get("narrationText") or "").strip():
            raise VoiceTakeError(f"beat {beat} has no line to record")
        if beat in picks and picks[beat] > len(s.get("voiceTakes") or []) + takes.get(beat, 0):
            have = len(s.get("voiceTakes") or [])
            raise VoiceTakeError(f"beat {beat}: there is no take {picks[beat]} (it has {have}"
                                 + (f", and this run makes {takes[beat]} more" if beat in takes else "") + ")")
    if takes or picks:
        stale = [s["index"] for k, s in enumerate(scenes, 1) if (s.get("narrationText") or "").strip()
                 and k not in takes and k not in picks and not is_fresh(project, s)]
        if stale:
            raise VoiceTakeError(f"beat {', '.join(map(str, stale))}: the recorded line is out of date (its text or "
                                 "the pronunciation guide changed), so Auto Produce would record the whole narration "
                                 "again: give those beats voice takes too, or leave voice_takes out")


def make(studio, scene: dict, count: int, log) -> list[int]:
    """`count` more takes of the beat's line (Paperwing's Generate Voice request each), kept in its "voiceTakes";
    -> their numbers."""
    p = studio.p
    guide = studio._guide(scene)
    made = []
    for _ in range(count):
        res = P.generate_scene_narration(studio.ai, scene["narrationText"], p["language"], p["voiceName"],
                                         scene.get("musicMood"), guide or None, studio.paperwing)
        with studio.lock:
            s = studio.scene(scene["id"])
            k = len(s.get("voiceTakes") or []) + 1
            rel = studio.media(res["audioDataUrl"], studio.audio_name(f"voice-{s['id']}-take{k}"))
            dur = measure_audio_duration(res["audioDataUrl"])
            s.setdefault("voiceTakes", []).append({"take": k, "audio": rel, "durationSec": round(dur, 2),
                                                   "guide": guide, "spokenText": res.get("appliedSpokenText")})
            studio.save()
        log(f"[voice] beat {s['index']} take {k}: {dur:.2f}s")
        made.append(k)
    return made


def _read(path: str) -> dict:
    with open(path, "rb") as f:
        return P.parse_wav_pcm16(f.read())


def _mono(pcm: dict) -> np.ndarray:
    x = pcm["samples"].astype(np.float64) / 32768
    c = pcm["numChannels"]
    return x.reshape(-1, c).mean(axis=1) if c > 1 else x


def _bounds(x: np.ndarray, sr: int, amp: float, a: int, b: int) -> tuple[int, int] | None:
    """[first loud - LEAD, last loud + TAIL] inside samples [a, b)."""
    loud = np.nonzero(np.abs(x[a:b]) >= amp)[0]
    if not len(loud):
        return None
    return max(a, a + int(loud[0]) - int(LEAD * sr)), min(b, a + int(loud[-1]) + 1 + int(TAIL * sr))


def _amp(pcm: dict) -> tuple[float, float]:
    rms = P.detect_silence_valleys(pcm)["speechRms"]
    return max(0.008, min(0.022, rms * 0.14)), rms


def _level(x: np.ndarray, sr: int, amp: float) -> float:
    step = max(1, int(sr * 0.02))
    n = len(x) // step
    if not n:
        return 0.0
    r = np.sqrt((x[:n * step].reshape(n, step) ** 2).mean(axis=1))
    r = r[r > amp]
    return float(np.median(r)) if len(r) else 0.0


def _wav_url(x: np.ndarray, sr: int) -> str:
    pcm = np.clip(np.round(x * 32768), -32768, 32767).astype("<i2")
    return "data:audio/wav;base64," + base64.b64encode(P.encode_pcm16_to_wav(pcm, sr)).decode()


def put(studio, scene: dict, k: int, log) -> None:
    """Put take k of the beat into the film (see the module's notes)."""
    p = studio.p
    with studio.lock:
        s = studio.scene(scene["id"])
        takes = s.get("voiceTakes") or []
        if not 1 <= k <= len(takes):
            raise VoiceTakeError(f"beat {s['index']} has no take {k}")
        take = takes[k - 1]
        tp = _read(os.path.join(studio.out, take["audio"]))
        masters = p.get("masterNarrationTracks") or {}
        span = get_scene_one_take_span(s, masters)
        common = {"recordedNarrationText": s["narrationText"], "recordedPronunciationGuide": take.get("guide") or "",
                  "narrationStatus": "ready", "narrationError": None, "voiceTake": k}
        if not span:  # a pickup: the take is the beat's narration, as Paperwing's button leaves it
            s.update({**common, "narrationAudio": take["audio"], "narrationDurationSec": take["durationSec"],
                      "oneTakeTrackId": None, "oneTakeStartSec": None, "oneTakeEndSec": None})
            studio.save()
            log(f"[voice] beat {s['index']}: take {k} ({take['durationSec']:.2f}s), as a pickup")
            return
        tid = span["trackId"]
        mp = _read(os.path.join(studio.out, masters[tid]))
        sr = mp["sampleRate"]
        mx, tx = _mono(mp), _mono(tp)
        if tp["sampleRate"] != sr:  # the TTS model answers at 24 kHz; should one ever differ, resample it
            n = int(round(len(tx) * sr / tp["sampleRate"]))
            tx = np.interp(np.linspace(0, len(tx) - 1, n), np.arange(len(tx)), tx)
        m_amp, _ = _amp(mp)
        t_amp, _ = _amp({**tp, "samples": np.round(tx * 32768).astype(np.int16), "numChannels": 1,
                         "sampleRate": sr})
        a, b = int(round(span["startSec"] * sr)), min(len(mx), int(round(span["endSec"] * sr)))
        old = _bounds(mx, sr, m_amp, a, b)
        new = _bounds(tx, sr, t_amp, 0, len(tx))
        if not old or not new:
            raise VoiceTakeError(f"beat {s['index']}: no speech found in "
                                 + ("its slice of the chapter" if not old else f"take {k}"))
        lo, hi = old
        seg = tx[new[0]:new[1]].copy()
        lv_old, lv_new = _level(mx[lo:hi], sr, m_amp), _level(seg, sr, t_amp)
        gain = min(2.0, max(0.5, lv_old / lv_new)) if lv_old > 0 and lv_new > 0 else 1.0
        seg *= gain
        f = min(len(seg) // 2, int(FADE * sr))
        if f:
            ramp = np.linspace(0.0, 1.0, f)
            seg[:f] *= ramp
            seg[-f:] *= ramp[::-1]
        out = np.concatenate([mx[:lo], seg, mx[hi:]])
        delta = (len(seg) - (hi - lo)) / sr
        mrel = studio.media(_wav_url(out, sr), studio.audio_name(f"master-{tid}-{s['id']}-take{k}"))
        masters = {**masters, tid: mrel}
        p["masterNarrationTracks"] = masters
        end = span["endSec"] + delta
        for o in p["scenes"]:
            if o is s or o.get("oneTakeTrackId") != tid or not isinstance(o.get("oneTakeStartSec"), (int, float)):
                continue
            if o["oneTakeStartSec"] >= span["endSec"] - 0.001:
                o["oneTakeStartSec"] = P.js_round((o["oneTakeStartSec"] + delta) * 1000) / 1000
                o["oneTakeEndSec"] = P.js_round((o["oneTakeEndSec"] + delta) * 1000) / 1000
        end = P.js_round(end * 1000) / 1000
        piece = out[a:int(round(end * sr))]
        srel = studio.media(_wav_url(piece, sr), studio.audio_name(f"voice-{s['id']}-in{k}"))
        s.update({**common, "narrationAudio": srel, "oneTakeEndSec": end,
                  "narrationDurationSec": P.js_round((end - span["startSec"]) * 100) / 100})
        studio.save()
    log(f"[voice] beat {s['index']}: take {k} put into its One-Take chapter ({tid}), "
        f"{'+' if delta >= 0 else ''}{delta:.2f}s, level x{gain:.2f}")


def apply(studio, takes: dict[int, int], picks: dict[int, int], is_fresh, log) -> None:
    """Make the takes, then put in the ones chosen (or, for a beat whose line is out of date, its first new take)."""
    for beat in sorted(set(takes) | set(picks)):
        s = studio.p["scenes"][beat - 1]
        made = make(studio, s, takes[beat], log) if beat in takes else []
        s = studio.p["scenes"][beat - 1]
        if beat in picks:
            put(studio, s, picks[beat], log)
        elif made and not is_fresh(studio.p, s):
            log(f"[voice] beat {beat}: its line was out of date, so take {made[0]} goes in for now "
                f"(choose one with \"use_voice_take\")")
            put(studio, s, made[0], log)
        elif made:
            log(f"[voice] beat {beat}: the film keeps its line; choose a take with \"use_voice_take\"")


def usd(takes: dict[int, int], each: float) -> float:
    return round(sum(takes.values()) * each, 2)
