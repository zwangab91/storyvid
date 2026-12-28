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
before it starts to 0.14 s after it ends, the margins Paperwing's slicer leaves; speech is sustained loudness,
so a breath before the line is not taken for it) replaces the line's
speech in a new copy of the chapter's master track, at the line's loudness, and the narrator's pauses on either
side stay as recorded; the beats after it in the chapter move by the difference in length. The copy is always made
from the chapter as recorded (kept as "voiceTakeChapters"), with every chosen take of its beats, so choosing again
or in another order gives the same film. A beat without a slice (a pickup
already) just takes the new take as its narration, as Paperwing's button does. The clips stay.

A beat listed in "voice_takes" with no "use_voice_take" whose recorded line is out of date (the manifest's new
pronunciation guide changes it, or its new "lines" entry: the run sets that line before the takes, so they read it)
gets its first new take that fits, so the film never sends a stale line to Auto Produce (which would record the whole
narration again); one that is up to date keeps its line until you choose a take. Each take keeps the text it read,
and a take of an earlier line is refused."""
from __future__ import annotations

import base64
import os

import numpy as np

from . import pipeline as P
from .cinema import get_scene_one_take_span
from .measure import measure_audio_duration
from .studio import MAX_SINGLE_SHOT_VOICE_SEC, media_stem

MAX_TAKES = 8  # a run may make this many takes of one beat
LEAD, TAIL = 0.08, 0.14  # seconds kept before the first and after the last loud sample (pipeline's One-Take trim)
FADE = 0.01
FRAME, RUN = 0.01, 3  # speech: 10 ms frames whose RMS reaches the threshold, RUN of them in a row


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
                                                   "guide": guide, "spokenText": res.get("appliedSpokenText"),
                                                   "text": scene["narrationText"]})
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
    """[speech start - LEAD, speech end + TAIL] inside samples [a, b). Speech is where the 10 ms loudness (RMS)
    stays at or above amp for 30 ms or more: a breath or a click before a line crosses amp with a few samples
    (Kuafu's beats 32 and 39 start with one) and is not speech, so the narrator's breath and pause stay."""
    step = max(1, int(sr * FRAME))
    n = (b - a) // step
    if n < RUN:
        return None
    r = np.sqrt((x[a:a + n * step].reshape(n, step) ** 2).mean(axis=1)) >= amp
    run = np.convolve(r.astype(int), np.ones(RUN, dtype=int), "valid") == RUN  # frames i..i+RUN-1 all loud
    starts = np.nonzero(run)[0]
    if not len(starts):
        return None
    first, last = int(starts[0]) * step, (int(starts[-1]) + RUN) * step
    return max(a, a + first - int(LEAD * sr)), min(b, a + last + int(TAIL * sr))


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


def _own(studio, base: str) -> str:
    """The path Paperwing's One-Take session wrote a narration file under (Studio.media's naming)."""
    return f"media/{media_stem(studio.audio_name(base))}.wav"


def _recorded(studio, tid: str, scenes: list[dict]) -> dict:
    """The chapter as its One-Take session recorded it: {"master": path, "spans": {scene id: [start, end]}}. Kept in
    the project ("voiceTakeChapters") from the first take put into the chapter; a chapter with no take in it yet is
    as recorded now. A chapter a take went into before that record was kept is found in Paperwing's own files, which
    a take never overwrites (its master, and each beat's slice of it): the slices follow one another, so each span
    is the one before it moved by what the takes changed, and each is checked against the master."""
    p = studio.p
    rec = (p.get("voiceTakeChapters") or {}).get(tid)
    if rec:
        return rec
    if not any(s.get("voiceTake") for s in scenes):
        return {"master": p["masterNarrationTracks"][tid],
                "spans": {s["id"]: [s["oneTakeStartSec"], s["oneTakeEndSec"]] for s in scenes}}
    master = _own(studio, f"master-{tid}")
    if not os.path.exists(os.path.join(studio.out, master)):
        raise VoiceTakeError(f"chapter {tid}: its master track as recorded ({master}) is missing")
    mp = _read(os.path.join(studio.out, master))
    x, sr = _mono(mp), mp["sampleRate"]
    spans, shift = {}, 0.0
    for s in scenes:
        a, b = s["oneTakeStartSec"] - shift, s["oneTakeEndSec"] - shift
        if s.get("voiceTake"):
            own = _own(studio, f"voice-{s['id']}")
            if not os.path.exists(os.path.join(studio.out, own)):
                raise VoiceTakeError(f"beat {s['index']}: its slice as recorded ({own}) is missing")
            sp = _read(os.path.join(studio.out, own))
            b = a + P.js_round(len(_mono(sp)) / sp["sampleRate"] * 1000) / 1000
            shift += (s["oneTakeEndSec"] - s["oneTakeStartSec"]) - (b - a)
        a, b = P.js_round(a * 1000) / 1000, P.js_round(b * 1000) / 1000
        own = os.path.join(studio.out, _own(studio, f"voice-{s['id']}"))
        if os.path.exists(own):  # Paperwing's slice is this stretch of the master (with its edge fades)
            y = _mono(_read(own))
            e = int(0.05 * sr)
            # Paperwing's slicer cuts at floor(a·sr) and a take's slice here at round(a·sr): a start such as
            # 8.29 s (198959.99… samples at 24 kHz) puts them one sample apart, so the slice may sit one off
            i0, r = int(round(a * sr)), -1.0
            for i in (i0, i0 - 1, i0 + 1):
                z = x[max(0, i):max(0, i) + len(y)]
                if i >= 0 and len(z) == len(y) and len(y) > 2 * e:
                    r = max(r, float(np.corrcoef(z[e:-e], y[e:-e])[0, 1]))
            if r < 0.999:
                raise VoiceTakeError(f"beat {s['index']}: chapter {tid} as recorded does not match its slice")
        spans[s["id"]] = [a, b]
    return {"master": master, "spans": spans}


def _take_segment(studio, take: dict, sr: int, level: float) -> tuple[np.ndarray, float]:
    """The take's speech at sample rate sr, at the given loudness, with short fades; and the gain it took."""
    tp = _read(os.path.join(studio.out, take["audio"]))
    tx = _mono(tp)
    if tp["sampleRate"] != sr:  # the TTS model answers at 24 kHz; should one ever differ, resample it
        n = int(round(len(tx) * sr / tp["sampleRate"]))
        tx = np.interp(np.linspace(0, len(tx) - 1, n), np.arange(len(tx)), tx)
    t_amp, _ = _amp({**tp, "samples": np.round(tx * 32768).astype(np.int16), "numChannels": 1, "sampleRate": sr,
                     "durationSec": len(tx) / sr})
    new = _bounds(tx, sr, t_amp, 0, len(tx))
    if not new:
        raise VoiceTakeError(f"take {take['take']} has no speech")
    seg = tx[new[0]:new[1]].copy()
    lv = _level(seg, sr, t_amp)
    gain = min(2.0, max(0.5, level / lv)) if level > 0 and lv > 0 else 1.0
    seg *= gain
    f = min(len(seg) // 2, int(FADE * sr))
    if f:
        ramp = np.linspace(0.0, 1.0, f)
        seg[:f] *= ramp
        seg[-f:] *= ramp[::-1]
    return seg, gain


def _rebuild(studio, tid: str, log, beat: str | None = None) -> None:
    """The chapter's master track made again from its recording, with every chosen take of its beats in place of
    their lines (so the order takes are chosen in, or choosing again, never matters), and every span moved to suit."""
    p = studio.p
    scenes = sorted((s for s in p["scenes"] if s.get("oneTakeTrackId") == tid
                     and isinstance(s.get("oneTakeStartSec"), (int, float))), key=lambda s: s["oneTakeStartSec"])
    rec = _recorded(studio, tid, scenes)
    mp = _read(os.path.join(studio.out, rec["master"]))
    sr = mp["sampleRate"]
    x = _mono(mp)
    amp, _ = _amp(mp)
    out, cursor, shift, spans, notes = [], 0, 0, {}, []
    for s in scenes:
        a0, b0 = rec["spans"][s["id"]]
        a, b = int(round(a0 * sr)), min(len(x), int(round(b0 * sr)))
        k = s.get("voiceTake")
        if not k:
            spans[s["id"]] = (a0 + shift / sr, b0 + shift / sr)
            continue
        old = _bounds(x, sr, amp, a, b)
        if not old:
            raise VoiceTakeError(f"beat {s['index']}: no speech found in its slice of the chapter")
        lo, hi = old
        seg, gain = _take_segment(studio, s["voiceTakes"][k - 1], sr, _level(x[lo:hi], sr, amp))
        out += [x[cursor:lo], seg]
        cursor = hi
        delta = len(seg) - (hi - lo)
        spans[s["id"]] = (a0 + shift / sr, b0 + (shift + delta) / sr)
        shift += delta
        notes.append((s, k, delta / sr, gain))
    for s, k, _, _ in notes:
        a, b = spans[s["id"]]
        if b - a > MAX_SINGLE_SHOT_VOICE_SEC:
            raise VoiceTakeError(f"beat {s['index']}: with take {k} its narration lasts {b - a:.1f}s, over the "
                                 f"{MAX_SINGLE_SHOT_VOICE_SEC}s Paperwing allows one shot (Auto Produce would record "
                                 "the whole narration again): choose a shorter take")
    out.append(x[cursor:])
    y = np.concatenate(out)
    picks = "-".join(f"{s['index']}t{k}" for s, k, _, _ in notes)
    rel = studio.media(_wav_url(y, sr), studio.audio_name(f"master-{tid}-{picks}")) if notes else rec["master"]
    p.setdefault("voiceTakeChapters", {})[tid] = rec
    p["masterNarrationTracks"] = {**p["masterNarrationTracks"], tid: rel}
    for s in scenes:
        a, b = (P.js_round(v * 1000) / 1000 for v in spans[s["id"]])
        s["oneTakeStartSec"], s["oneTakeEndSec"] = a, b
        if s.get("voiceTake"):
            piece = y[int(round(a * sr)):int(round(b * sr))]
            s["narrationAudio"] = studio.media(_wav_url(piece, sr),
                                               studio.audio_name(f"voice-{s['id']}-in{s['voiceTake']}"))
            s["narrationDurationSec"] = P.js_round((b - a) * 100) / 100
    for s, k, d, gain in notes:
        if beat and s["id"] != beat:
            continue
        log(f"[voice] beat {s['index']}: take {k} in its One-Take chapter ({tid}), "
            f"{'+' if d >= 0 else ''}{d:.2f}s against the line as recorded, level x{gain:.2f}")


def put(studio, scene: dict, k: int, log) -> None:
    """Put take k of the beat into the film (see the module's notes)."""
    p = studio.p
    with studio.lock:
        s = studio.scene(scene["id"])
        takes = s.get("voiceTakes") or []
        if not 1 <= k <= len(takes):
            raise VoiceTakeError(f"beat {s['index']} has no take {k}")
        take = takes[k - 1]
        if take.get("text") is not None and take["text"] != s.get("narrationText"):
            raise VoiceTakeError(f"beat {s['index']}: take {k} reads an earlier line ({take['text']}): choose a take "
                                 "of the beat's line as it is now")
        masters = p.get("masterNarrationTracks") or {}
        span = get_scene_one_take_span(s, masters)
        common = {"recordedNarrationText": s["narrationText"], "recordedPronunciationGuide": take.get("guide") or "",
                  "narrationStatus": "ready", "narrationError": None}
        if not span:  # a pickup: the take is the beat's narration, as Paperwing's button leaves it
            if take["durationSec"] > MAX_SINGLE_SHOT_VOICE_SEC:
                raise VoiceTakeError(f"beat {s['index']}: take {k} lasts {take['durationSec']:.1f}s, over the "
                                     f"{MAX_SINGLE_SHOT_VOICE_SEC}s Paperwing allows one shot: choose a shorter take")
            s.update({**common, "voiceTake": k, "narrationAudio": take["audio"],
                      "narrationDurationSec": take["durationSec"],
                      "oneTakeTrackId": None, "oneTakeStartSec": None, "oneTakeEndSec": None})
            studio.save()
            log(f"[voice] beat {s['index']}: take {k} ({take['durationSec']:.2f}s), as a pickup")
            return
        before = s.get("voiceTake")
        s["voiceTake"] = k
        try:
            _rebuild(studio, span["trackId"], log, s["id"])
        except Exception:
            s["voiceTake"] = before
            raise
        s.update(common)
        studio.save()


def apply(studio, takes: dict[int, int], picks: dict[int, int], is_fresh, log) -> None:
    """Make the takes, then put in the ones chosen (or, for a beat whose line is out of date, its first new take)."""
    for beat in sorted(set(takes) | set(picks)):
        s = studio.p["scenes"][beat - 1]
        made = make(studio, s, takes[beat], log) if beat in takes else []
        s = studio.p["scenes"][beat - 1]
        if beat in picks:
            put(studio, s, picks[beat], log)
        elif made and not is_fresh(studio.p, s):
            for i, k in enumerate(made):  # the first new take that fits the beat
                try:
                    put(studio, s, k, log)
                except VoiceTakeError:
                    if i == len(made) - 1:
                        raise
                    continue
                log(f"[voice] beat {beat}: its line was out of date, so take {k} goes in for now "
                    f"(choose one with \"use_voice_take\")")
                break
        elif made:
            log(f"[voice] beat {beat}: the film keeps its line; choose a take with \"use_voice_take\"")


HOLD_SEC = 0.5  # a dub's narration may outlast its beat's clip by this much (manifest.dub_holds)


def apply_dub(studio, takes: dict[int, int], picks: dict[int, int], hold, log) -> None:
    """A dub's takes (its "voice_takes" and "use_voice_take"; Studio.dub, in the dub's locale): make them, then put in
    the ones chosen. A beat given takes and no choice whose line is out of date, or whose narration outlasts its clip
    by more than HOLD_SEC (`hold(project, scene)`: seconds), gets the first new take with which it no longer does
    (else the one that outlasts it least); one that fits keeps its line until you choose a take."""
    from .studio import is_scene_voice_fresh
    check(studio.p, takes, picks, lambda p, s: True)  # the whole dub, recorded again when lines are stale, comes first
    for beat in sorted(set(takes) | set(picks)):
        s = studio.p["scenes"][beat - 1]
        made = make(studio, s, takes[beat], log) if beat in takes else []
        s = studio.p["scenes"][beat - 1]
        if beat in picks:
            put(studio, s, picks[beat], log)
            continue
        if not made:
            continue
        stale = not is_scene_voice_fresh(studio.p, s)
        if not stale and (hold is None or hold(studio.p, s) <= HOLD_SEC):
            log(f"[voice] beat {beat}: the dub keeps its line; choose a take with \"use_voice_take\"")
            continue
        best = None  # with no `hold` to measure by: the first take that fits, as for the film's own line
        for k in made:
            try:
                put(studio, studio.scene(s["id"]), k, log)
            except VoiceTakeError:
                continue
            h = round(hold(studio.p, studio.scene(s["id"])), 2) if hold else 0.0
            if best is None or h < best[1]:
                best = (k, h)
            if h <= HOLD_SEC:
                break
        if best is None:
            raise VoiceTakeError(f"beat {beat}: none of its new takes fits (each is over the "
                                 f"{MAX_SINGLE_SHOT_VOICE_SEC}s Paperwing allows one shot)")
        if studio.scene(s["id"]).get("voiceTake") != best[0]:
            put(studio, studio.scene(s["id"]), best[0], log)
        log(f"[voice] beat {beat}: take {best[0]} goes into the dub, "
            + (f"its narration now within its clip ({best[1]:+.2f}s)" if best[1] <= HOLD_SEC else
               f"the take that outlasts its clip least ({best[1]:+.2f}s)")
            + (" (its line was out of date)" if stale else "") + "; choose another with \"use_voice_take\"")


def usd(takes: dict[int, int], each: float) -> float:
    return round(sum(takes.values()) * each, 2)
