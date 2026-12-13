"""An automatic review of a finished film: opt-in, and not part of Paperwing (ARCHITECTURE.md, "Automatic review").
It reads the project folder and writes review.json beside project.json; it changes nothing in the film. It scores the
owner's evaluation dimensions 1-5 (DIMENSIONS: identity, correctness, coherence, style, engaging, duration, aesthetics,
music, narration, story, and our technical) from the evidence below (`dimensions`).

Free checks (ffmpeg and numpy, no calls), for every beat with a clip:
  - jumps: a frame that differs from the one before far more than the clip's usual motion does: a hard cut inside the
    shot, or a frame of something else flashing in. A frame that looks more like one of the beat's character sheets
    than like the frame before it is the sheet itself (Omni sometimes emits it).
  - opening: how much the clip's first frame looks like its keyframe, as grey pictures (so a colour shift does not
    count): Omni is asked to open on the keyframe, and sometimes opens on something else (a portrait bust).
  - hold: a clip shorter than the time the film shows it, so the film holds its last frame.
  - still: the longest stretch of what the film shows in which nothing moves (the grey picture changes by less than
    STILL_LEVEL a second): a frozen character, a clip that turns into a still picture. A clip that moves only a little
    (a character who barely acts) is the judge's to find: compression shimmer keeps such a picture changing. A still
    stretch is only a minor finding, a place to look: some beats are meant to be still (standing steady, a held look,
    settling at the end), and whether this one should move there is a question of following the beat's direction,
    which the clip judge answers.
Each finding carries the clip time, and whether the film shows that moment at all (the export cuts a clip at the end of
its narration, plus the dissolve into the next beat). And for the rendered film: its length against TARGET_MINUTES,
loudness, true peak, silences, frozen and black pictures, each placed in its beat.

The judges (unless free_only), one Gemini call each (REVIEW_MODEL): per clip, the clip as video with its keyframe, the
tagged characters' sheets and descriptions, and the beat's prompts and narration (identity drift, extra characters, the
sheet in the picture, props changing hands, anatomy, cuts, motion, the direction not followed, garbled text, the
opening), with a score for how faithfully the clip performs the beat's direction (still where it asks for stillness); the narration, every beat's take
(how names, rare words and polyphonic characters were read, and the delivery); the story, as text (plot, faithfulness,
language); and the whole film at 1 frame a second with its sound (identity across beats, coherence, style,
engagement, aesthetics, music, narration, picture matching the words). A beat needs a retake when a major finding
falls in the part of the clip the film shows.

How far to trust the judges: measured against the owner's own calls on 76 Kuafu clips in December 2026
(docs/calibration/kuafu-judges-2026-12/: the owner's answers, the judges' answers, the findings report and how to
rebuild them). Of the clips the clip judge would remake, about one in five are ones the owner would; the pair judge
(`compare`, both orders) matched the owner on 22 of 30. A change to a judge's questions is measured there, on labels it
was not written from, before a run relies on it (that README, "Recommendations").
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time

from .cinema import (CROSSFADE_DURATION_SEC, END_CARD_CROSSFADE_SEC, END_CARD_DURATION_SEC, TITLE_CARD_DURATION_SEC,
                     resolve_seam_pause, scene_timings)
from .estimate import REVIEW_CLIP_USD as CLIP_USD, REVIEW_FILM_USD as FILM_USD, \
    REVIEW_FILM_USD_PER_MIN as FILM_USD_PER_MIN, REVIEW_PAIR_USD as PAIR_USD, REVIEW_STORY_USD as STORY_USD, \
    REVIEW_VOICE_USD as VOICE_USD, review_planned_usd
from .genai import Client, GeminiError, StopRun, response_text

REVIEW_MODEL = "gemini-4-hydrogen"
# CLIP_USD (one clip watched at JUDGE_FPS with its references), VOICE_USD (the narration call), STORY_USD (the story
# judge), FILM_USD and FILM_USD_PER_MIN (the film judge): estimates, in paperwing/estimate.py; the ledger records the
# real price
JUDGE_FPS = 4
THUMB = (64, 36)  # grey frames for the jump check
COLOUR = (160, 90)  # colour frames for the sheet and keyframe comparisons
JUMP_ABS, JUMP_REL = 12.0, 8.0  # a jump: mean grey change over 12 levels and 8x the clip's median frame change
FLASH_MAX_SEC = 0.5  # a jump that comes back to the picture before it within this long is a flash, not a cut
# a still stretch: the grey picture (THUMB) changes by less than STILL_LEVEL grey levels a second, averaged over
# STILL_SMOOTH_SEC, for at least STILL_MINOR_SEC (a minor finding). Measured on Kuafu's clip bake-off (Dec 2026): clips
# that act stay above it the whole time (Omni's lowest 0.5 s window: 5.5); Kling's beat 2, frozen with the staff at his
# mouth, stays under it for 2.7 s. Of 92 clips of our films and the bake-offs, only two of Kling's have one.
STILL_LEVEL, STILL_SMOOTH_SEC, STILL_MINOR_SEC = 5.0, 0.5, 1.0
# the clip judge's questions: a saved judgment asked with other questions is not reused (`reusable`). 2 (Dec 10 2026):
# the clip scored for following its beat's direction (`direction`, which replaced the acting score), with the beat's
# narration, so still is right where the direction asks for stillness and a big moment must be played big. Measured
# against the owner in docs/calibration/kuafu-judges-2026-12/ (Dec 11 2026); a 3 is measured there before it is used
CLIP_JUDGE = 2
OPENING_MIN = 0.8  # correlation of the first frame's grey picture with the keyframe's below which it did not open on it
# (measured: 0.92-1.00 for clips that open on their keyframe, colour shifts included; 0.51 for one that opens on a bust)
KINDS = ("identity", "extra-character", "sheet", "prop", "anatomy", "cut", "keyframe", "motion", "direction", "text",
         "other")
# The owner's evaluation dimensions (Dec 2026), in their order, then one of ours; each is scored 1-5 (review.json
# "dimensions") from the evidence named in ARCHITECTURE.md, "Automatic review".
DIMENSIONS = ("identity", "correctness", "coherence", "style", "engaging", "duration", "aesthetics", "music",
              "narration", "story", "technical")
TARGET_MINUTES = (5.0, 10.0)  # the owner's target length of a film
FILM_SCORES = ("identity", "coherence", "style", "engaging", "aesthetics", "music", "narration", "match")
FILM_KINDS = ("identity", "continuity", "transition", "style", "pacing", "music", "narration", "match", "text",
              "other")
STORY_SCORES = ("plot", "faithfulness", "language")
STORY_KINDS = ("plot", "faithfulness", "language", "translation", "other")
FILM_FPS = 1
INLINE_MAX = 18 * 1024 * 1024  # a request's inline data stays under Gemini's 20 MB
LOUDNESS = (-18.0, -11.0)  # integrated LUFS outside this range: noticeably quieter or louder than YouTube's -14
CJK = re.compile(r"[㐀-鿿]{2,}")


class ReviewError(Exception):
    pass


# --------------------------------------------------------------------------- free checks

def _probe(path: str) -> tuple[float, float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    num, den = (info["streams"][0]["r_frame_rate"] or "24/1").split("/")
    return float(num) / float(den or 1), float(info["format"]["duration"])


def _frames(path: str, size: tuple[int, int], grey: bool):
    import numpy as np
    w, h = size
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h},format={'gray' if grey else 'rgb24'}",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    shape = (-1, h, w) if grey else (-1, h, w, 3)
    return np.frombuffer(raw, np.uint8).reshape(shape).astype(np.float32)


def _image(path: str, size: tuple[int, int]):
    """An image as RGB at `size`, decoded by ffmpeg (the Cloud Run image has no Pillow)."""
    import numpy as np
    w, h = size
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h},format=rgb24", "-frames:v", "1",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32)


def visible_seconds(project: dict, scene: dict) -> float:
    """How much of a beat's clip the film shows: the beat's length in the export, plus the dissolve into the next beat
    (the end card's, for the last), during which the clip keeps playing."""
    scenes = project["scenes"]
    k = next((i for i, s in enumerate(scenes) if s is scene or (s.get("id") and s.get("id") == scene.get("id"))),
             len(scenes) - 1)
    t = scene_timings(project, seam_pause=resolve_seam_pause(project))[k]  # with the film's seam pauses, if any
    last = k == len(scenes) - 1
    return round(t["durationSec"] - t["clipDelaySec"] + (END_CARD_CROSSFADE_SEC if last else CROSSFADE_DURATION_SEC), 2)


def free_checks(project: dict, scene: dict, folder: str) -> dict:
    """The checks that cost nothing: jumps, the opening frame and the hold (module docstring)."""
    import numpy as np
    clip = os.path.join(folder, scene["videoClipUrl"])
    fps, length = _probe(clip)
    grey = _frames(clip, THUMB, True)
    colour = _frames(clip, COLOUR, False)
    n = min(len(grey), len(colour))
    visible = visible_seconds(project, scene)
    out = {"clipSec": round(length, 2), "visibleSec": visible, "jumps": [], "opening": None, "holdSec": 0.0,
           "still": None}
    if n >= 2:
        d = np.abs(np.diff(grey[:n], axis=0)).mean(axis=(1, 2))
        median = float(np.median(d))
        out["still"] = still_stretch(d, fps, visible)
        sheets = []
        for c in project.get("characters") or []:
            if c.get("id") in (scene.get("characterIds") or []) and c.get("referenceSheetImage"):
                p = os.path.join(folder, c["referenceSheetImage"])
                if os.path.isfile(p):
                    sheets.append((c.get("name") or c["id"], _image(p, COLOUR)))
        returned = -1  # the last frame of a flash already reported: the jump back from it is not another finding
        for i in np.where(d > max(JUMP_ABS, JUMP_REL * max(median, 0.5)))[0]:
            k = int(i) + 1  # the frame that jumped
            if k <= returned:
                continue
            t = round(k / fps, 2)
            prev = float(np.abs(colour[k] - colour[k - 1]).mean())
            like = min(((float(np.abs(colour[k] - s).mean()), name) for name, s in sheets), default=None)
            back = next((r for r in range(k + 1, min(n, k + 1 + int(fps * FLASH_MAX_SEC)))
                         if float(np.abs(colour[r] - colour[k - 1]).mean()) < prev / 2), None)
            frames = (back or n) - k
            if back:
                returned = back
            many = "a frame" if frames == 1 else f"{frames} frames"
            if like and like[0] < prev:
                what, kind = f"{many} of {like[1]}'s character sheet", "sheet"
            elif back:
                what, kind = f"{many} of something else flash{'es' if frames == 1 else ''} in", "flash"
            else:
                what, kind = "a hard cut inside the shot", "cut"
            out["jumps"].append({"t": t, "kind": kind, "what": what, "frames": frames if kind != "cut" else None,
                                 "change": round(float(d[i]), 1), "usual": round(median, 1), "shown": t < visible})
    kf = scene.get("keyframeImage")
    if kf and os.path.isfile(os.path.join(folder, kf)) and n:
        key = _image(os.path.join(folder, kf), THUMB).mean(axis=2)  # grey, as the frames
        a, b = grey[0] - grey[0].mean(), key - key.mean()
        corr = float((a * b).mean() / ((a.std() * b.std()) or 1e-6))
        out["opening"] = {"likeness": round(corr, 2), "ok": corr >= OPENING_MIN}
    out["holdSec"] = round(max(0.0, visible - length), 2)
    return out


def still_stretch(d, fps: float, visible: float) -> dict:
    """The longest still stretch of the shown part of a clip, from its frame-to-frame grey changes `d` (d[i]: frame i
    to i+1): {"sec", "t" (its start), "movement" (the shown part's mean change, grey levels a second)}."""
    import numpy as np
    shown = d[:max(1, min(len(d), int(visible * fps)))] * fps  # grey levels a second
    w = max(1, int(round(fps * STILL_SMOOTH_SEC)))
    smooth = np.convolve(shown, np.ones(w) / w, mode="same") if len(shown) >= w else shown
    best = run = start = at = 0
    for i, still in enumerate(smooth < STILL_LEVEL):
        if not still:
            run = 0
            continue
        if run == 0:
            start = i
        run += 1
        if run > best:
            best, at = run, start
    return {"sec": round(best / fps, 2), "t": round(at / fps, 2), "movement": round(float(shown.mean()), 1)}


def free_findings(free: dict) -> list[dict]:
    """The free checks as findings: {"t", "kind", "severity", "what", "shown", "source": "free"}."""
    out = []
    for j in free.get("jumps") or []:
        major = j["kind"] in ("sheet", "flash")
        out.append({"t": j["t"], "kind": "sheet" if j["kind"] == "sheet" else "cut", "shown": j["shown"],
                    "severity": "major" if major else "minor", "what": j["what"], "source": "free"})
    op = free.get("opening")
    if op and not op["ok"]:
        out.append({"t": 0.0, "kind": "keyframe", "severity": "major", "shown": True, "source": "free",
                    "what": f"the clip does not open on its keyframe (likeness {op['likeness']})"})
    st = free.get("still")
    if st and st["sec"] >= STILL_MINOR_SEC:
        out.append({"t": st["t"], "kind": "motion", "severity": "minor", "shown": True, "source": "free",
                    "what": f"nothing moves for {st['sec']:g} s (from {st['t']:g} s): right if the beat's direction "
                            "asks for stillness here, frozen if it asks for action"})
    if free.get("holdSec", 0) > 0.5:
        out.append({"t": free["clipSec"], "kind": "other", "severity": "minor", "shown": True, "source": "free",
                    "what": f"the clip ends {free['holdSec']} s before the film moves on; its last frame is held"})
    return out


# --------------------------------------------------------------------------- the whole film, free

def timeline(project: dict) -> list[dict]:
    """Where each beat is in the rendered film (the title card first): [{"index", "start", "end"}] in seconds."""
    scenes = project["scenes"]
    timings = scene_timings(project, seam_pause=resolve_seam_pause(project))  # as the render places them
    t, out = TITLE_CARD_DURATION_SEC, []
    for i, s in enumerate(scenes):
        d = timings[i]["durationSec"]
        out.append({"index": s.get("index", i + 1), "start": round(t, 2), "end": round(t + d, 2)})
        t += d
    return out


def beat_at(tl: list[dict], t: float):
    """The beat on screen at film time t, or "title" / "end"."""
    if not tl or t < tl[0]["start"]:
        return "title"
    for b in tl:
        if t < b["end"]:
            return b["index"]
    return "end"


def master_film(project: dict, folder: str) -> str | None:
    """The rendered film in the project's own language (the export's <slug>.mp4, else .webm)."""
    for ext in (".mp4", ".webm"):
        p = os.path.join(folder, f"{project.get('slug') or ''}{ext}")
        if project.get("slug") and os.path.isfile(p):
            return p
    return None


def _scan(path: str, length: float) -> dict:
    """One ffmpeg pass over a film: loudness (EBU R128), true peak, silences, frozen and black pictures. A silence or
    freeze still going when the film ends has no end in ffmpeg's log: it ends with the film (`length`)."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                          "-vf", "freezedetect=n=-50dB:d=1.5,blackdetect=d=0.3:pix_th=0.08",
                          "-af", "ebur128=peak=true,silencedetect=noise=-45dB:d=1.5", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    num = r"(-?\d+(?:\.\d+)?)"
    out: dict = {"loudness": None, "peak": None, "silences": [], "freezes": [], "black": []}
    m = re.search(r"Integrated loudness:\s*I:\s*" + num, err)
    if m:
        out["loudness"] = float(m.group(1))
    m = re.search(r"True peak:\s*Peak:\s*" + num, err)
    if m:
        out["peak"] = float(m.group(1))
    for key, name in (("silences", "silence"), ("freezes", "freeze")):
        starts = re.findall(name + r"_start: " + num, err)
        ends = re.findall(name + r"_end: " + num, err) + [str(length)]
        out[key] = [[round(float(a), 2), round(float(b), 2)] for a, b in zip(starts, ends)]
    for a, b in re.findall(r"black_start:" + num + r" black_end:" + num, err):
        out["black"].append([round(float(a), 2), round(float(b), 2)])
    return out


def film_checks(project: dict, folder: str, target=TARGET_MINUTES) -> dict:
    """The film's length against the target, and the free technical checks of the rendered film (spans in film
    seconds, only those inside the story: the title and end cards are still by design)."""
    tl = timeline(project)
    story_end = tl[-1]["end"] if tl else TITLE_CARD_DURATION_SEC
    out = {"film": None, "minutes": round((story_end + END_CARD_DURATION_SEC) / 60, 2), "target": list(target),
           "timeline": tl, "loudness": None, "peak": None, "silences": [], "freezes": [], "black": []}
    path = master_film(project, folder)
    if not path:
        return out
    out["film"] = os.path.relpath(path, folder)
    length = _probe(path)[1]
    out["minutes"] = round(length / 60, 2)
    scan = _scan(path, length)
    lo, hi = (tl[0]["start"], story_end) if tl else (0.0, 0.0)
    for k in ("silences", "freezes", "black"):
        scan[k] = [[max(a, lo), min(b, hi)] for a, b in scan[k] if min(b, hi) - max(a, lo) > 0.25]
    out.update(scan)
    return out


def duration_score(minutes: float, target=TARGET_MINUTES) -> int:
    lo, hi = target
    if lo <= minutes <= hi:
        return 5
    return max(1, round(5 * (minutes / lo if minutes < lo else hi / minutes)))


def film_findings(film: dict) -> list[dict]:
    """The film's free checks as findings: {"t" (film seconds or None), "beat", "kind", "severity", "what"}."""
    out, tl = [], film.get("timeline") or []
    lo, hi = film["target"]
    if not lo <= film["minutes"] <= hi:
        out.append({"t": None, "beat": None, "kind": "duration", "severity": "major", "source": "free",
                    "what": f"the film runs {film['minutes']:.1f} min; the target is {lo:g}-{hi:g} min"})
    if film.get("loudness") is not None and not LOUDNESS[0] <= film["loudness"] <= LOUDNESS[1]:
        out.append({"t": None, "beat": None, "kind": "technical", "severity": "minor", "source": "free",
                    "what": f"loudness {film['loudness']:g} LUFS (YouTube plays films at -14)"})
    if film.get("peak") is not None and film["peak"] > -1.0:
        out.append({"t": None, "beat": None, "kind": "technical", "source": "free",
                    "severity": "major" if film["peak"] > -0.1 else "minor",
                    "what": f"true peak {film['peak']:g} dBFS: the sound may clip (keep it under -1)"})
    for key, sev, what in (("black", "major", "a black picture"), ("freezes", "minor", "the picture stands still"),
                           ("silences", "minor", "silence")):
        for a, b in film.get(key) or []:
            out.append({"t": a, "beat": beat_at(tl, a), "kind": "coherence" if key == "freezes" else "technical",
                        "severity": "major" if key == "freezes" and b - a >= 3 else sev, "source": "free",
                        "what": f"{what} for {b - a:.1f} s"})
    return out


# --------------------------------------------------------------------------- the judge

CLIP_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "opensOnKeyframe": {"type": "BOOLEAN", "description": "The first frame shows the keyframe's composition."},
        "issues": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "t": {"type": "NUMBER", "description": "Seconds from the start of the clip."},
            "kind": {"type": "STRING", "enum": list(KINDS)},
            "severity": {"type": "STRING", "enum": ["minor", "major"]},
            "what": {"type": "STRING", "description": "One sentence a film editor can act on."}},
            "required": ["t", "kind", "severity", "what"]}},
        "props": {"type": "STRING", "description": "Each held prop, and which hand (the character's own left or "
                                                   "right) holds it from when to when."},
        "motion": {"type": "INTEGER", "description": "1 (broken) to 5 (natural, well-timed motion)."},
        "direction": {"type": "INTEGER", "description": "1 (the scene motion not performed: frozen, or something "
                                                         "else happens) to 5 (every action of the scene motion played "
                                                         "in order, at the scale the narration's moment asks, still "
                                                         "where it asks for stillness)."},
        "summary": {"type": "STRING"}},
    "required": ["opensOnKeyframe", "issues", "props", "motion", "direction", "summary"]}

VOICE_SCHEMA = {
    "type": "OBJECT",
    "properties": {"readings": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "beat": {"type": "INTEGER"},
        "term": {"type": "STRING"},
        "heard": {"type": "STRING", "description": "Pinyin with tone marks, as actually spoken."},
        "expected": {"type": "STRING", "description": "The standard reading in this story, pinyin with tone marks."},
        "ok": {"type": "BOOLEAN"},
        "note": {"type": "STRING"}}, "required": ["beat", "term", "heard", "expected", "ok"]}},
        "score": {"type": "INTEGER", "description": "Pronunciation, 1 (many wrong readings) to 5 (every reading "
                                                    "right)."},
        "delivery": {"type": "STRING", "description": "Pace, warmth, clarity and emotion of the reading, briefly."}},
    "required": ["readings", "score"]}

SCORE_ITEM = {"type": "OBJECT", "properties": {
    "dimension": {"type": "STRING"}, "score": {"type": "INTEGER", "description": "1 (poor) to 5 (excellent)."},
    "why": {"type": "STRING", "description": "One or two sentences, with the moments that decided it."}},
    "required": ["dimension", "score", "why"]}

FILM_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "scores": {"type": "ARRAY", "items": {**SCORE_ITEM, "properties": {
            **SCORE_ITEM["properties"], "dimension": {"type": "STRING", "enum": list(FILM_SCORES)}}}},
        "issues": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "t": {"type": "NUMBER", "description": "Seconds from the start of the film."},
            "kind": {"type": "STRING", "enum": list(FILM_KINDS)},
            "severity": {"type": "STRING", "enum": ["minor", "major"]},
            "what": {"type": "STRING"}}, "required": ["t", "kind", "severity", "what"]}},
        "summary": {"type": "STRING"}},
    "required": ["scores", "issues", "summary"]}

STORY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "storyScores": {"type": "ARRAY", "items": {**SCORE_ITEM, "properties": {
            **SCORE_ITEM["properties"], "dimension": {"type": "STRING", "enum": list(STORY_SCORES)}}}},
        "issues": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "beat": {"type": "INTEGER", "description": "The beat number, or 0 for the whole story."},
            "kind": {"type": "STRING", "enum": list(STORY_KINDS)},
            "severity": {"type": "STRING", "enum": ["minor", "major"]},
            "what": {"type": "STRING"}}, "required": ["beat", "kind", "severity", "what"]}},
        "summary": {"type": "STRING"}},
    "required": ["storyScores", "issues", "summary"]}


def _inline(path: str, mime: str) -> dict:
    with open(path, "rb") as f:
        return {"inlineData": {"mimeType": mime, "data": base64.b64encode(f.read()).decode()}}


def _mime(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
            ".wav": "audio/wav", ".mp3": "audio/mpeg", ".mp4": "video/mp4"}.get(ext, "application/octet-stream")


def clip_request(project: dict, scene: dict, folder: str, visible: float) -> list[dict]:
    """The judge's parts for one beat: its keyframe, its characters' sheets and descriptions, the clip, the questions."""
    cast = [c for c in project.get("characters") or [] if c.get("id") in (scene.get("characterIds") or [])]
    parts: list[dict] = [{"text": "You review one AI-generated animation clip for a narrated picture-book film, against "
                                  "the references it was made from. The keyframe below was given as the clip's first "
                                  "frame."}]
    if scene.get("keyframeImage"):
        parts += [{"text": "Keyframe:"}, _inline(os.path.join(folder, scene["keyframeImage"]), _mime(scene["keyframeImage"]))]
    for c in cast:
        if c.get("referenceSheetImage"):
            parts += [{"text": f"Character sheet of {c.get('name') or c['id']} (a reference only: it must never appear "
                               "in the clip itself):"},
                      _inline(os.path.join(folder, c["referenceSheetImage"]), _mime(c["referenceSheetImage"]))]
    parts.append({**_inline(os.path.join(folder, scene["videoClipUrl"]), "video/mp4"),
                  "videoMetadata": {"fps": JUDGE_FPS}})
    lines = "\n".join(f"- {c.get('name') or c['id']}: {c.get('description') or ''}" for c in cast) or "(no characters)"
    parts.append({"text": f"""Characters, as written:
{lines}

Scene picture: {scene.get('visualPrompt') or ''}
Scene motion: {scene.get('motionPrompt') or ''}
Narration over this beat: {scene.get('narrationText') or ''}

Watch the whole clip frame by frame and report every problem, with the time in seconds from the start:
1. identity: a character's face, hair, build, costume, colours or accessories drift from the sheet and description
   (asymmetric details count: which wrist or ear wears what).
2. extra-character: a second copy of a character, an extra head or limb, a character who should not be there.
3. sheet: anything from the character sheet appearing in the picture: a frontal portrait bust, a turnaround or model
   pose, colour swatches, a plain sheet background, even for a single frame.
4. prop: follow every held prop the whole time and say which hand (the character's own left or right, told apart by the
   asymmetric accessories) holds it. A prop that switches hands without a visible handover, vanishes, duplicates,
   changes shape or teleports is a major problem.
5. anatomy: broken hands or limbs, melting or morphing bodies.
6. cut: a hard cut or sudden camera jump inside the shot.
7. keyframe: the clip does not open on the keyframe's composition.
8. motion: sliding feet, rubbery or weightless movement, bodies moving in ways bodies cannot.
9. direction: the clip does not do what the scene motion asks, in the order it asks (its Start, Middle and End): an
   action missing, wrong or done by the wrong character; a character still where the scene motion asks for action,
   or moving where it asks for stillness (standing steady, resting, a pause, a held look, settling at the end: there,
   still is right); the beat's main action played small and ordinary when the narration makes the moment big (these
   are myths and fables: a giant who drinks a river dry or strides over a mountain must look mighty, not like a person
   sipping water or taking a step). Major when a viewer would see that the beat does not show what the story says.
10. text: letters, characters, signs, signatures or watermarks in the picture (a picture-book film has none), above
   all garbled or invented writing.
Score "direction" for how faithfully the clip performs the scene motion (5: every action played, in order, at the scale
the narration's moment asks, and still where it asks for stillness; 3: the actions happen but small, stiff, in part or
out of order; 1: the scene motion not performed: frozen, or something else happens).
Mark a problem major when a viewer would notice it at normal speed; minor otherwise. Do not report the paper-collage
style itself, small texture shimmer, or camera moves that the scene motion asks for.
The film shows the first {visible:.1f} s of this clip."""})
    return parts


def judge_clip(ai: Client, project: dict, scene: dict, folder: str, visible: float) -> dict:
    res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": clip_request(project, scene, folder, visible)}], {
        "responseMimeType": "application/json", "responseSchema": CLIP_SCHEMA, "temperature": 0.2},
        purpose=f"review clip {scene.get('index')}")
    data = json.loads(response_text(res) or "{}")
    issues = []
    for x in data.get("issues") or []:
        try:
            t = round(float(x.get("t") or 0), 2)
        except (TypeError, ValueError):
            t = 0.0
        issues.append({"t": t, "kind": x.get("kind") if x.get("kind") in KINDS else "other",
                       "severity": "major" if x.get("severity") == "major" else "minor",
                       "what": str(x.get("what") or "")[:400], "shown": t < visible, "source": "judge"})
    if data.get("opensOnKeyframe") is False and not any(i["kind"] == "keyframe" for i in issues):
        issues.append({"t": 0.0, "kind": "keyframe", "severity": "major", "shown": True, "source": "judge",
                       "what": "the clip does not open on its keyframe"})
    motion, direction = data.get("motion"), data.get("direction")
    return {"issues": issues, "props": str(data.get("props") or "")[:600],
            "motion": motion if isinstance(motion, int) and 1 <= motion <= 5 else None,
            "direction": direction if isinstance(direction, int) and 1 <= direction <= 5 else None,
            "summary": str(data.get("summary") or "")[:600], "v": CLIP_JUDGE}


def terms_of(project: dict) -> list[str]:
    """The words whose reading the narration check asks about: the cast's names in Chinese characters, and the terms of
    the pronunciation guide (the left side of "A = B", the leading word of a hint)."""
    found: list[str] = []
    for c in project.get("characters") or []:
        found += CJK.findall(f"{c.get('name') or ''} {c.get('nativeName') or ''}")
    for entry in re.split(r"[,，;；\n]+", project.get("pronunciationGuide") or ""):
        m = re.match(r"^\s*([^\s(（:：=＝→]+)", entry)
        if m and CJK.search(m.group(1)):
            found.append(m.group(1))
    return list(dict.fromkeys(found))


def judge_voice(ai: Client, project: dict, folder: str, terms: list[str]) -> dict:
    """How the narration reads its words: every beat's take, the listed terms (cast names, guide terms) and every
    other name, place, classical or rare word and polyphonic character the judge finds in the lines (柘木 zhè mù, say,
    which no guide lists)."""
    beats = [s for s in project["scenes"] if s.get("narrationAudio")
             and os.path.isfile(os.path.join(folder, s["narrationAudio"]))]
    if not beats:
        return {"readings": [], "terms": terms, "score": None, "delivery": ""}
    zh = project.get("language") == "zh"
    lang = "Mandarin" if zh else "English" if project.get("language") == "en" else (project.get("language") or "")
    listed = f" Words to check in particular: {'、'.join(terms)}." if terms else ""
    parts: list[dict] = [{"text": f"You check the {lang} narration of a picture-book film for correct "
                                  f"readings.{listed}"}]
    for s in beats:
        parts += [{"text": f"Beat {s.get('index')}, written line: {s.get('narrationText') or ''}"},
                  _inline(os.path.join(folder, s["narrationAudio"]), _mime(s["narrationAudio"]))]
    guide = (project.get("pronunciationGuide") or "").strip()
    how = ("give the pinyin with tone marks as you actually hear it (not as it should be), and the standard reading "
           "of that word in this story. Third tones before another third tone are heard as second tones: count that "
           "as correct." if zh else "say how it is actually pronounced and how it should be.")
    parts.append({"text": "Find in the written lines every name, place, classical or rare word"
                          + (" and every polyphonic character (多音字)" if zh else "")
                          + ", plus the words listed above. For each place one of them is spoken, " + how
                          + " Also list any other word you hear read wrongly, with ok false. Then score the "
                            "pronunciation 1-5 and describe the delivery (pace, warmth, clarity, emotion) briefly."
                          + (f" The film's pronunciation guide says: {guide}" if guide else "")})
    res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": parts}], {
        "responseMimeType": "application/json", "responseSchema": VOICE_SCHEMA, "temperature": 0.0},
        purpose="review narration")
    data = json.loads(response_text(res) or "{}")
    readings = [{"beat": r.get("beat"), "term": str(r.get("term") or ""), "heard": str(r.get("heard") or ""),
                 "expected": str(r.get("expected") or ""), "ok": bool(r.get("ok")), "note": str(r.get("note") or "")}
                for r in data.get("readings") or []]
    return {"readings": readings, "terms": terms, "score": _score(data.get("score")),
            "delivery": str(data.get("delivery") or "")[:400]}


def _score(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 5 else None


def _scores(items, allowed) -> dict:
    out = {}
    for x in items or []:
        d = x.get("dimension")
        if d in allowed and _score(x.get("score")) is not None:
            out[d] = {"score": x["score"], "why": str(x.get("why") or "")[:500]}
    return out


def film_proxy(path: str, out: str) -> str:
    """The film at FILM_FPS frames a second, small, with its sound: what the film judge watches (Gemini samples a
    video at 1 frame a second anyway), small enough to send inline."""
    for scale, crf in (("640:-2", 30), ("426:-2", 36)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"fps={FILM_FPS},scale={scale}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "48k", "-ac", "1", out], check=True)
        if os.path.getsize(out) * 4 / 3 < INLINE_MAX:
            return out
    raise ReviewError(f"the film is too long to send in one request ({os.path.getsize(out) >> 20} MB)")


def film_request(project: dict, folder: str, proxy: str, tl: list[dict]) -> list[dict]:
    """The film judge's parts: the cast's sheets, the intended style, the beats' place and words, the film."""
    parts: list[dict] = [{"text": "You review a finished AI-made animated picture-book film for a broad "
                                  "audience (adults as much as families), as a demanding film editor would."}]
    for c in project.get("characters") or []:
        if c.get("referenceSheetImage") and os.path.isfile(os.path.join(folder, c["referenceSheetImage"])):
            parts += [{"text": f"Character sheet of {c.get('name') or c['id']}: {c.get('description') or ''}"},
                      _inline(os.path.join(folder, c["referenceSheetImage"]), _mime(c["referenceSheetImage"]))]
    style = project.get("styleProfile") or {}
    look = "; ".join(f"{k}: {v}" for k, v in style.items() if isinstance(v, str) and v)
    beats = "\n".join(f"- beat {b['index']}, {b['start']:.1f}-{b['end']:.1f} s: {s.get('narrationText') or ''}"
                       + (f" / {s['translationText']}" if s.get("translationText") else "")
                       for b, s in zip(tl, project["scenes"]))
    parts.append({**_inline(proxy, "video/mp4"), "videoMetadata": {"fps": FILM_FPS}})
    parts.append({"text": f"""The film opens on a title card ({TITLE_CARD_DURATION_SEC:g} s) and ends on an end card; between
them each beat is one animated shot under its narration, joined by short dissolves, with mood music underneath.
Intended look: a hand-painted tissue-paper collage picture book in the manner of Eric Carle (textured painted papers,
cut and torn shapes, bold colour on a light ground). {look}
Beats and their narration:
{beats}

Score the whole film 1-5 on each of:
- identity: every character looks the same in every beat (face, build, costume, colours, accessories), matching the
  sheets; no character changes species, age or design between beats.
- coherence: one continuous story: props, setting, time of day and positions carry over between beats; no abrupt cut
  inside a shot, no action stopped mid-motion when the film moves on, no frozen picture; a proper ending.
- style: the intended look, held in every beat (no shift to 3D, photo or flat vector looks).
- engaging: would a viewer keep watching: the hook in the first 15 s, pacing, variety of shots, emotional arc, payoff.
- aesthetics: composition, colour, light and beauty of the pictures; no broken anatomy or garbled text.
- music: the score fits each beat's mood, changes smoothly, and sits under the narration without covering it.
- narration: the reading's pace, warmth, clarity and emotion, and its sync with what is on screen.
- match: what the picture shows matches what the narration says at that moment.
List every problem with its time in seconds from the start of the film. Do not report the paper-collage texture
itself, or the title and end cards being still."""})
    return parts


def judge_film(ai: Client, project: dict, folder: str, film: dict) -> dict:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        proxy = film_proxy(os.path.join(folder, film["film"]), os.path.join(tmp, "film.mp4"))
        res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": film_request(
            project, folder, proxy, film["timeline"])}], {
            "responseMimeType": "application/json", "responseSchema": FILM_SCHEMA, "temperature": 0.2},
            purpose="review film")
    data = json.loads(response_text(res) or "{}")
    issues = []
    for x in data.get("issues") or []:
        try:
            t = round(float(x.get("t") or 0), 1)
        except (TypeError, ValueError):
            t = 0.0
        issues.append({"t": t, "beat": beat_at(film["timeline"], t),
                       "kind": x.get("kind") if x.get("kind") in FILM_KINDS else "other",
                       "severity": "major" if x.get("severity") == "major" else "minor",
                       "what": str(x.get("what") or "")[:400], "source": "film"})
    return {"scores": _scores(data.get("scores"), FILM_SCORES), "issues": issues,
            "summary": str(data.get("summary") or "")[:600]}


def story_request(project: dict) -> list[dict]:
    lines = "\n".join(f"{s.get('index', i + 1)}. {s.get('narrationText') or ''}"
                       + (f"\n   ({s['translationText']})" if s.get("translationText") else "")
                       for i, s in enumerate(project["scenes"]))
    cast = "\n".join(f"- {c.get('name') or c.get('id')}: {c.get('description') or ''}"
                      for c in project.get("characters") or [])
    source = (project.get("sourceText") or "").strip()
    return [{"text": f"""You review the story of a narrated picture-book film for a broad audience (adults as much as families).
Title: {project.get('title') or ''} {project.get('nativeTitle') or ''}
Language of the narration: {project.get('language') or ''}
{"Source text it retells:" + chr(10) + source if source else "It is a new story (no source text)."}

Cast:
{cast or "(none)"}

The narration, beat by beat (a translation in brackets, when the film has one):
{lines}

Score 1-5:
- plot: a clear beginning, a goal or problem, rising stakes, a turn and a satisfying ending; every beat earns its place.
- faithfulness: true to the source text and to the traditional tale (names, events, cultural and period details); for
  a new story, consistent with itself.
- language: natural, vivid, rhythmic narration in its language; the translation is accurate.
List every problem with its beat (0 for the whole story)."""}]


def judge_story(ai: Client, project: dict) -> dict:
    res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": story_request(project)}], {
        "responseMimeType": "application/json", "responseSchema": STORY_SCHEMA, "temperature": 0.2},
        purpose="review story")
    data = json.loads(response_text(res) or "{}")
    issues = [{"beat": x.get("beat") or None, "kind": x.get("kind") if x.get("kind") in STORY_KINDS else "other",
               "severity": "major" if x.get("severity") == "major" else "minor",
               "what": str(x.get("what") or "")[:400], "source": "story"} for x in data.get("issues") or []]
    return {"scores": _scores(data.get("storyScores"), STORY_SCORES), "issues": issues,
            "summary": str(data.get("summary") or "")[:600]}


# --------------------------------------------------------------------------- the review

def estimate_usd(project: dict, free_only: bool = False, folder: str | None = None) -> float:
    """What review() will spend on the film in this project (the ledger records the real price); with `folder`, less
    what its last review judged and can keep (`reusable`)."""
    if free_only:
        return 0.0
    scenes = project.get("scenes") or []
    keep = reusable(project, folder) if folder else {"beats": {}, "narration": None, "story": None, "film": None}
    clips = sum(1 for s in scenes if s.get("videoClipUrl") and s.get("index") not in keep["beats"])
    voice = VOICE_USD if any(s.get("narrationAudio") for s in scenes) and not keep["narration"] else 0.0
    film = 0.0
    if all(s.get("videoClipUrl") for s in scenes) and scenes and not keep["film"]:  # rendered when every beat has a clip
        tl = timeline(project)
        film = FILM_USD + FILM_USD_PER_MIN * (tl[-1]["end"] + END_CARD_DURATION_SEC) / 60
    return round(clips * CLIP_USD + voice + (0.0 if keep["story"] else STORY_USD) + film, 2)


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def clip_sha(folder: str, scene: dict) -> str | None:
    """The clip's content hash: a retake keeps the clip's file name, so the name alone does not say it is the same."""
    p = os.path.join(folder, scene["videoClipUrl"]) if scene.get("videoClipUrl") else None
    return _sha(p) if p and os.path.isfile(p) else None


def narration_key(project: dict, folder: str) -> str:
    terms = terms_of(project) if project.get("language") == "zh" else []
    takes = [(s.get("index"), s.get("narrationText") or "", _sha(os.path.join(folder, s["narrationAudio"]))
              if s.get("narrationAudio") and os.path.isfile(os.path.join(folder, s["narrationAudio"])) else None)
             for s in project.get("scenes") or []]
    return _key(project.get("language"), takes, terms)


def story_key(project: dict) -> str:
    return _key(story_request(project)[0]["text"])


def _answered(judgment) -> bool:
    """A judge's saved result that is an answer, not a failed call's {"error": ...}."""
    return isinstance(judgment, dict) and bool(judgment) and "error" not in judgment


def reusable(project: dict, folder: str) -> dict:
    """What the folder's last review judged and still holds, so a review again pays only for what changed: a beat's
    clip judgment while the clip is the same (by content) and was asked this CLIP_JUDGE's questions, the narration's
    while every take and line is, the story's while its text is, the film's while the rendered film is. Only judgments
    by this REVIEW_MODEL are kept."""
    keep = {"beats": {}, "narration": None, "story": None, "film": None}
    try:
        with open(os.path.join(folder, "review.json"), encoding="utf-8") as f:
            prev = json.load(f)
    except (OSError, ValueError):
        return keep
    if not isinstance(prev, dict) or prev.get("model") != REVIEW_MODEL:
        return keep
    scenes = {s.get("index"): s for s in project.get("scenes") or []}
    for b in prev.get("beats") or []:
        s = scenes.get(b.get("index"))
        if not (s and b.get("judge")) or b["judge"].get("v") != CLIP_JUDGE:  # asked other questions: ask again
            continue
        # by content; a review from before clipSha (the first two, Dec 8 2026) by the clip's file name, as current() did
        if (b["clipSha"] == clip_sha(folder, s)) if b.get("clipSha") else (b.get("clip") == s.get("videoClipUrl")):
            keep["beats"][b["index"]] = b
    # a judge that failed (a refused call: {"error": ...}) is asked again, never kept as its answer
    if _answered(prev.get("narration")) and prev.get("narrationKey") == narration_key(project, folder):
        keep["narration"] = prev["narration"]
    if _answered(prev.get("story")) and prev.get("storyKey") == story_key(project):
        keep["story"] = prev["story"]
    film, path = prev.get("film") or {}, master_film(project, folder)
    if _answered(film.get("judge")) and film.get("sha") and path and film["sha"] == _sha(path):
        keep["film"] = film["judge"]
    return keep


def planned_usd(beats: int) -> float:
    """estimate_usd for a film not made yet: `beats` clips, about 10 s each."""
    return review_planned_usd(beats)


def beat_verdict(findings: list[dict]) -> str:
    return "retake" if any(f["severity"] == "major" and f["shown"] for f in findings) else "ok"


def _shown_major(rv: dict, kinds) -> list:
    return [b["index"] for b in rv["beats"] if any(f["severity"] == "major" and f["shown"] and f["kind"] in kinds
                                                   for f in b.get("findings") or [])]


def dimensions(rv: dict) -> dict:
    """Each of DIMENSIONS scored 1-5 (None: not judged in this review), with the reasons. A judge's score is capped
    by what the checks found: 3 when one beat has a major problem of that kind in what the film shows, 2 when more;
    "correctness" also by the beats whose clip does not follow its direction (a major "direction" problem, or the
    clip judge's direction score 1 or 2)."""
    film = rv.get("film") or {}
    fs = (film.get("judge") or {}).get("scores") or {}
    ss = (rv.get("story") or {}).get("scores") or {}
    voice = rv.get("narration") or {}
    found = film.get("findings") or []
    out: dict = {}

    def judged(*pairs):  # (score dict or None, label) -> the lowest score and its reason
        got = [(x["score"], f"{label}: {x['why']}" if label else x["why"]) for x, label in pairs if x]
        return min(got, key=lambda g: g[0]) if got else (None, "")

    def cap(score, why, beats, what):
        if not beats:
            return score, why
        c = 3 if len(beats) == 1 else 2
        note = f"{what} in beat{'s' if len(beats) > 1 else ''} {', '.join(str(b) for b in beats)}"
        return (min(score, c) if score is not None else c), (f"{note}. {why}" if why else note)

    sc, why = judged((fs.get("identity"), ""))
    out["identity"] = cap(sc, why, _shown_major(rv, ("identity", "extra-character", "sheet")), "clips drift off-model")
    wrong = [r for r in voice.get("readings") or [] if not r["ok"]]
    pron = {"score": voice["score"], "why": "; ".join(f"{r['term']} read {r['heard']} (should be {r['expected']})"
                                                     for r in wrong[:4]) or "every reading right"} \
        if voice.get("score") else None
    sc, why = judged((pron, "pronunciation"), (ss.get("faithfulness"), "faithfulness"), (fs.get("match"), "picture"))
    sc, why = cap(sc, why, _shown_major(rv, ("text",)), "garbled text in the picture")
    astray = sorted(set(_shown_major(rv, ("direction",))) | {
        b["index"] for b in rv["beats"] if (b.get("judge") or {}).get("direction") in (1, 2)})
    out["correctness"] = cap(sc, why, astray, "clips that do not follow their direction")
    sc, why = judged((fs.get("coherence"), ""))
    freezes = [f["beat"] for f in found if f["kind"] == "coherence" and f["severity"] == "major"]
    out["coherence"] = cap(sc, why, freezes, "the picture stands still")
    for k in ("style", "music"):
        out[k] = judged((fs.get(k), ""))
    out["engaging"] = judged((fs.get("engaging"), ""))
    m = film.get("minutes")
    out["duration"] = ((duration_score(m, tuple(film.get("target") or TARGET_MINUTES)),
                        f"{m:.1f} min; the target is {'-'.join(f'{x:g}' for x in film.get('target') or TARGET_MINUTES)}")
                       if m else (None, ""))
    sc, why = judged((fs.get("aesthetics"), ""))
    out["aesthetics"] = cap(sc, why, _shown_major(rv, ("anatomy",)), "broken anatomy")
    sc, why = judged((fs.get("narration"), ""))
    if voice.get("delivery"):
        why = f"{why} {voice['delivery']}".strip()
    out["narration"] = (sc, why)
    out["story"] = judged((ss.get("plot"), "plot"), (ss.get("language"), "language"))
    tech = [f for f in found if f["kind"] == "technical"]
    out["technical"] = ((max(1, 5 - 2 * sum(f["severity"] == "major" for f in tech)
                             - sum(f["severity"] == "minor" for f in tech)),
                         "; ".join(f["what"] for f in tech[:3]) or "sound and picture clean")
                        if film.get("film") else (None, "no rendered film"))
    return {k: {"score": out[k][0], "why": out[k][1][:600]} for k in DIMENSIONS}


def scores_text(dims: dict) -> str:
    """The scores in a few characters, for a version's metadata: "identity=4,correctness=2,..." (judged ones)."""
    return ",".join(f"{k}={v['score']}" for k, v in (dims or {}).items() if v.get("score"))


def summarize(review: dict) -> str:
    beats = [b for b in review["beats"] if b.get("verdict") != "unchecked"]
    bad = [b for b in beats if b["verdict"] == "retake"]
    head = (f"{len(beats) - len(bad)}/{len(beats)} clips ok" + (" (free checks only)" if review.get("freeOnly") else "")
            if beats else "no clips checked")
    film = review.get("film") or {}
    if film.get("minutes"):
        lo, hi = film.get("target") or TARGET_MINUTES
        head += f"; {film['minutes']:.1f} min" + ("" if lo <= film["minutes"] <= hi else f" (target {lo:g}-{hi:g})")
    parts = []
    for b in bad:
        f = next(x for x in b["findings"] if x["severity"] == "major" and x["shown"])
        parts.append(f"b{b['index']} {f['t']:g}s {f['what']}")
    voice = review.get("narration") or {}
    wrong = [r for r in voice.get("readings") or [] if not r["ok"]]
    if wrong:
        by: dict[tuple, list] = {}
        for r in wrong:
            by.setdefault((r["term"], r["heard"], r["expected"]), []).append(r["beat"])
        parts.append("; ".join(f"narration: {t} read {h} (should be {e}) in b{', b'.join(str(x) for x in sorted(set(bs)))}"
                               for (t, h, e), bs in by.items()))
    elif voice.get("readings"):
        parts.append("narration readings ok")
    for f in [x for x in film.get("findings") or [] if x["kind"] != "duration" and x["severity"] == "major"][:2]:
        parts.append(f"{f['what']}" + (f" (b{f['beat']})" if isinstance(f.get("beat"), int) else ""))
    for i in [x for x in ((film.get("judge") or {}).get("issues") or []) + ((review.get("story") or {}).get("issues")
              or []) if x["severity"] == "major"][:2]:
        parts.append((f"b{i['beat']} " if isinstance(i.get("beat"), int) else "") + i["what"])
    text = head + (": " + "; ".join(parts) if parts else "")
    return text if len(text) <= 300 else text[:297] + "..."


def _guard(out: dict, key: str, call, log):
    """Run one judge call into out[key]: a budget or time stop ends the judging (-> its message); a failed call is
    recorded in its place and the review goes on."""
    try:
        out[key] = call()
    except StopRun as e:
        out[key] = {"error": f"not judged: {e}"}
        return str(e)
    except (GeminiError, ValueError, ReviewError, OSError, subprocess.CalledProcessError) as e:
        out[key] = {"error": str(e)[:300]}
        log(f"[review] {key}: {str(e)[:200]}")
    return None


def review(folder: str, ai: Client | None = None, log=print, free_only: bool = False, beats=None) -> dict:
    """Review the film in `folder` and write folder/review.json. -> the review. `ai` is needed unless free_only;
    `beats` (beat numbers) limits it to those beats' clips (no film, story or narration judging). A budget or time stop
    (StopRun) ends the judging; what was checked is kept."""
    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    if not free_only and ai is None:
        raise ReviewError("the judge needs a Gemini client (or review with free_only)")
    out = {"format": 2, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "model": None if free_only else REVIEW_MODEL, "freeOnly": free_only, "beats": [], "narration": None,
           "story": None, "film": None}
    start_usd = ai.ledger.total if ai else 0.0
    stopped = None
    keep = reusable(project, folder) if not free_only else {"beats": {}, "narration": None, "story": None, "film": None}
    reused = []
    for s in project["scenes"]:
        if beats and s.get("index") not in beats:
            continue
        b = {"index": s.get("index"), "title": s.get("title"), "clip": s.get("videoClipUrl")}
        if not s.get("videoClipUrl") or not os.path.isfile(os.path.join(folder, s["videoClipUrl"])):
            out["beats"].append({**b, "verdict": "unchecked", "why": "no clip", "findings": []})
            continue
        free = free_checks(project, s, folder)
        b["free"], b["clipSha"] = free, clip_sha(folder, s)
        old = keep["beats"].get(s.get("index"))
        if not free_only and old:  # the same clip: its judgment stands; what the film shows of it may have changed
            b["judge"] = {**old["judge"], "issues": [{**x, "shown": x["t"] == 0 or x["t"] < free["visibleSec"]}
                                                     for x in old["judge"].get("issues") or []]}
            reused.append(f"b{s.get('index')}")
        elif not free_only and not stopped:
            stopped = _guard(b, "judge", lambda: judge_clip(ai, project, s, folder, free["visibleSec"]), log)
        findings = free_findings(free) + ((b.get("judge") or {}).get("issues") or [])
        b["findings"] = sorted(findings, key=lambda x: (x["t"], x["source"]))
        b["verdict"] = beat_verdict(findings)
        out["beats"].append(b)
        log(f"[review] beat {b['index']}: {b['verdict']}" + "".join(
            f"\n    {x['t']:5.2f}s {x['severity']:5} {x['kind']}: {x['what']}" + ("" if x["shown"] else " (not in the film)")
            for x in b["findings"]))
    if not beats:
        film = film_checks(project, folder)
        path = master_film(project, folder)
        out["film"] = {**film, "findings": film_findings(film), "judge": None, "sha": _sha(path) if path else None}
        out["narrationKey"], out["storyKey"] = narration_key(project, folder), story_key(project)
        for part, slot in (("narration", out), ("story", out), ("film", out["film"])):
            if not free_only and keep[part]:
                slot["judge" if part == "film" else part] = keep[part]
                reused.append(part)
        if not free_only and not stopped and not keep["narration"]:
            terms = terms_of(project) if project.get("language") == "zh" else []
            stopped = _guard(out, "narration", lambda: judge_voice(ai, project, folder, terms), log)
        if not free_only and not stopped and not keep["story"]:
            stopped = _guard(out, "story", lambda: judge_story(ai, project), log)
        if not free_only and not stopped and film["film"] and not keep["film"]:
            stopped = _guard(out["film"], "judge", lambda: judge_film(ai, project, folder, film), log)
        for r in (out["narration"] or {}).get("readings") or []:
            log(f"[review] narration b{r['beat']} {r['term']}: heard {r['heard']}, expected {r['expected']}"
                + ("" if r["ok"] else "  <- wrong"))
        for x in out["film"]["findings"] + ((out["film"].get("judge") or {}).get("issues") or []) \
                + ((out["story"] or {}).get("issues") or []):
            at = f"{x['t']:6.1f}s " if x.get("t") is not None else ""
            log(f"[review] film {at}{x['severity']:5} {x['kind']}: {x['what']}"
                + (f" (b{x['beat']})" if isinstance(x.get("beat"), int) else ""))
        out["dimensions"] = dimensions(out)
        out["scores"] = scores_text(out["dimensions"])
        for k, v in out["dimensions"].items():
            if v["score"] is not None:
                log(f"[review] {k:12} {v['score']}/5  {v['why'][:160]}")
    out["usd"] = round((ai.ledger.total if ai else 0.0) - start_usd, 4)
    if reused:
        out["reused"] = reused
        log(f"[review] kept from the last review (unchanged): {', '.join(reused)}")
    if stopped:
        out["stopped"] = stopped
    out["summary"] = summarize(out)
    tmp = os.path.join(folder, "review.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(folder, "review.json"))
    log(f"[review] {out['summary']}" + (f" (${out['usd']:.2f})" if out["usd"] else ""))
    return out


# --------------------------------------------------------------------------- judging the judge (opt-in experiments)
# Two measurements of how far the clip judge can be trusted (ARCHITECTURE.md, "Automatic review"): the same judge
# asked again about the same clips (`rejudge`: how often its verdict changes when nothing has), and a second judge that
# watches two clips of one beat side by side and says which plays the beat better, without the beat's prompts or
# keyframe (`compare`: a viewer's choice, to set against the clip judge's verdicts and the owner's own choices).
# Neither changes the film or review.json; each writes its own file beside project.json.

def _load_project(folder: str) -> dict:
    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def _write(folder: str, name: str, data: dict):
    tmp = os.path.join(folder, name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(folder, name))


def _has_clip(folder: str, scene: dict | None) -> bool:
    return bool(scene and scene.get("videoClipUrl") and os.path.isfile(os.path.join(folder, scene["videoClipUrl"])))


def _round_of(free: dict, judgment: dict) -> dict:
    """One judgment of a clip, as the review would weigh it: its verdict (with the free checks), its scores, the kinds
    of its major findings in what the film shows."""
    findings = free_findings(free) + (judgment.get("issues") or [])
    return {"verdict": beat_verdict(findings), "direction": judgment.get("direction"), "motion": judgment.get("motion"),
            "majors": sorted({x["kind"] for x in findings if x["severity"] == "major" and x["shown"]}),
            "issues": judgment.get("issues") or [], "summary": judgment.get("summary") or ""}


def rejudge_usd(project: dict, rounds: int) -> float:
    return round(rounds * CLIP_USD * sum(1 for s in project.get("scenes") or [] if s.get("videoClipUrl")), 2)


def stability(beats: list[dict]) -> dict:
    """How steady the clip judge was: the beats whose verdict (retake or ok) or direction score differed between its
    fresh judgments of the same clip, and between the stored judgment (round 0) and the first fresh one."""
    fresh_flips, stored_flips, direction, judged = [], [], [], 0
    retakes: dict[int, int] = {}
    for b in beats:
        ok = [j for j in b["judgments"] if "verdict" in j]
        for j in ok:
            retakes[j["round"]] = retakes.get(j["round"], 0) + (j["verdict"] == "retake")
        fresh = [j for j in ok if j["round"] > 0]
        if len(fresh) >= 2:
            judged += 1
            if len({j["verdict"] for j in fresh}) > 1:
                fresh_flips.append(b["index"])
            if len({j["direction"] for j in fresh}) > 1:
                direction.append(b["index"])
        stored = next((j for j in ok if j["round"] == 0), None)
        if stored and fresh and stored["verdict"] != fresh[0]["verdict"]:
            stored_flips.append(b["index"])
    return {"beats": judged, "freshFlips": fresh_flips, "storedFlips": stored_flips, "directionChanged": direction,
            "retakes": {str(k): v for k, v in sorted(retakes.items())}}


def rejudge(folder: str, ai: Client, log=print, rounds: int = 2) -> dict:
    """Ask the clip judge again, `rounds` times, about every clip in `folder`, never reusing a judgment, and write
    folder/rejudge.json: each beat's judgments (verdict, direction and motion scores, the kinds of its major findings),
    with the folder's stored judgment of the same clip (review.json, what `review` would reuse) as round 0, and how
    steady the verdicts were (`stability`). A budget or time stop ends it; what was judged is kept. -> the result."""
    project = _load_project(folder)
    keep = reusable(project, folder)
    out = {"format": 1, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "model": REVIEW_MODEL,
           "judge": CLIP_JUDGE, "rounds": rounds, "beats": []}
    start, stopped = ai.ledger.total, None
    for s in project["scenes"]:
        if not _has_clip(folder, s):
            continue
        free = free_checks(project, s, folder)
        b = {"index": s.get("index"), "clipSha": clip_sha(folder, s), "visibleSec": free["visibleSec"],
             "judgments": []}
        old = keep["beats"].get(s.get("index"))
        if old:
            j = {**old["judge"], "issues": [{**x, "shown": x["t"] == 0 or x["t"] < free["visibleSec"]}
                                            for x in old["judge"].get("issues") or []]}
            b["judgments"].append({"round": 0, **_round_of(free, j)})
        for r in range(1, rounds + 1):
            if stopped:
                break
            slot: dict = {}
            stopped = _guard(slot, "judge", lambda: judge_clip(ai, project, s, folder, free["visibleSec"]), log)
            j = slot["judge"]
            b["judgments"].append({"round": r, "error": j["error"]} if "error" in j else {"round": r, **_round_of(free, j)})
        out["beats"].append(b)
        log(f"[rejudge] beat {b['index']}: " + ", ".join(
            f"r{j['round']} " + (f"{j['verdict']} d{j['direction']} {'+'.join(j['majors']) or '-'}" if "verdict" in j
                                 else "error") for j in b["judgments"]))
    out["stability"] = stability(out["beats"])
    out["usd"] = round(ai.ledger.total - start, 4)
    if stopped:
        out["stopped"] = stopped
    st = out["stability"]
    log(f"[rejudge] {st['beats']} clips judged {rounds}x: verdict changed on {len(st['freshFlips'])} "
        f"({' '.join(map(str, st['freshFlips'])) or 'none'}), direction score on {len(st['directionChanged'])}; "
        f"stored vs fresh: {len(st['storedFlips'])} changed; retakes by round {st['retakes']} (${out['usd']:.2f})")
    _write(folder, "rejudge.json", out)
    return out


PREFER = {"A, clearly": -2, "A, a little": -1, "the same": 0, "B, a little": 1, "B, clearly": 2}
# the field names sort with the reasons before the choice, so the choice comes last whichever order the model keeps
PAIR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "clipA": {"type": "STRING", "description": "Clip A as a viewer sees it: what it shows of the moment, and its "
                                                  "problems, briefly."},
        "clipB": {"type": "STRING", "description": "The same for clip B."},
        "decisive": {"type": "STRING", "description": "The difference that decides which is better, in one or two "
                                                      "sentences."},
        "keepA": {"type": "BOOLEAN", "description": "A careful film editor would keep clip A in the finished film as "
                                                    "it is."},
        "keepB": {"type": "BOOLEAN", "description": "The same for clip B."},
        "verdict": {"type": "STRING", "enum": list(PREFER), "description": "Which clip plays this beat better."}},
    "required": ["clipA", "clipB", "decisive", "keepA", "keepB", "verdict"]}


def trimmed(src: str, seconds: float, dest: str, crf: int = 20) -> str:
    """What the film shows of a clip, silent: its first `seconds`, without its sound, at most 1280 wide."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-t", f"{max(seconds, 0.5):.2f}", "-an",
                    "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
                    "-pix_fmt", "yuv420p", dest], check=True, capture_output=True)
    return dest


def pair_bytes(project: dict, scene: dict, folder: str, *clips: str) -> int:
    """The media a pair request sends inline (base64 adds a third): the two clips and the tagged characters' sheets."""
    sheets = [os.path.join(folder, c["referenceSheetImage"]) for c in project.get("characters") or []
              if c.get("id") in (scene.get("characterIds") or []) and c.get("referenceSheetImage")]
    return sum(os.path.getsize(p) for p in [*clips, *sheets] if os.path.isfile(p))


def pair_request(project: dict, scene: dict, folder: str, clip_a: str, clip_b: str) -> list[dict]:
    """The pair judge's parts: the beat's characters (sheets and descriptions), its narration with the lines around
    it, the two clips as the film shows them (silent), the question. Not the beat's prompts or keyframe: it judges as a
    viewer, not against what the clip was asked for."""
    scenes = project["scenes"]
    k = next((i for i, x in enumerate(scenes) if x is scene), 0)
    cast = [c for c in project.get("characters") or [] if c.get("id") in (scene.get("characterIds") or [])]
    parts: list[dict] = [{"text": "Two AI-generated animation clips were made for the same beat of a narrated "
                                  "picture-book film in a painted paper-collage cutout style. The story is a myth or "
                                  "fable. The film will show one of them while the narrator reads the beat's line."}]
    for c in cast:
        if c.get("referenceSheetImage") and os.path.isfile(os.path.join(folder, c["referenceSheetImage"])):
            parts += [{"text": f"Character sheet of {c.get('name') or c['id']} (a reference only: it must never appear "
                               "in a clip):"},
                      _inline(os.path.join(folder, c["referenceSheetImage"]), _mime(c["referenceSheetImage"]))]
    lines = "\n".join(f"- {c.get('name') or c['id']}: {c.get('description') or ''}" for c in cast) or "(no characters)"

    def said(x):
        t = x.get("narrationText") or ""
        if project.get("language") == "zh" and x.get("translationText"):
            t += f" (in English: {x['translationText']})"
        return t
    before = said(scenes[k - 1]) if k > 0 else "(the film's first beat)"
    after = said(scenes[k + 1]) if k + 1 < len(scenes) else "(the film's last beat)"
    parts += [{"text": "Clip A:"}, {**_inline(clip_a, "video/mp4"), "videoMetadata": {"fps": JUDGE_FPS}},
              {"text": "Clip B:"}, {**_inline(clip_b, "video/mp4"), "videoMetadata": {"fps": JUDGE_FPS}},
              {"text": f"""Characters, as written:
{lines}

The line before: {before}
This beat's line: {said(scene)}
The line after: {after}

Watch both clips whole, as a viewer at normal speed would see them (they are silent here; each is exactly what the
film shows). Which plays this beat better? Weigh what a viewer would notice: whether it shows what the line says
happens, played at the scale the moment asks (a giant's deed must look mighty, not ordinary); whether the characters
stay on model (face, costume, colours, a prop staying in the same hand) with no second copy, extra head or limb,
character-sheet pose, broken anatomy, writing or sudden cut; and whether the motion is natural and alive. A glaring
error outweighs a livelier performance. Answer "the same" only when neither is clearly better. Say for each clip
whether a careful film editor would keep it in the finished film as it is."""}]
    return parts


def judge_pair(ai: Client, project: dict, scene: dict, folder: str, clip_a: str, clip_b: str) -> dict:
    res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": pair_request(project, scene, folder, clip_a,
                                                                                    clip_b)}], {
        "responseMimeType": "application/json", "responseSchema": PAIR_SCHEMA, "temperature": 0.2},
        purpose=f"compare clips {scene.get('index')}")
    data = json.loads(response_text(res) or "{}")
    if data.get("verdict") not in PREFER:
        raise ReviewError(f"the pair judge answered {str(data.get('verdict'))[:60]!r}")
    return {"verdict": data["verdict"], "keepA": bool(data.get("keepA")), "keepB": bool(data.get("keepB")),
            "decisive": str(data.get("decisive") or "")[:600], "clipA": str(data.get("clipA") or "")[:600],
            "clipB": str(data.get("clipB") or "")[:600]}


def pairs_of(project: dict, folder: str, other: dict, other_folder: str) -> list[tuple[dict, dict]]:
    """The beats (by number) whose clip differs between the two films, as (this film's scene, the other's)."""
    theirs = {s.get("index"): s for s in other.get("scenes") or []}
    out = []
    for s in project.get("scenes") or []:
        o = theirs.get(s.get("index"))
        if _has_clip(folder, s) and _has_clip(other_folder, o) and clip_sha(folder, s) != clip_sha(other_folder, o):
            out.append((s, o))
    return out


def compare_usd(pairs: int) -> float:
    return round(2 * pairs * PAIR_USD, 2)


def compare(folder: str, other_folder: str, ai: Client, log=print, other_name: str = "") -> dict:
    """For each beat whose clip differs between the film in `folder` and the one in `other_folder` (another version,
    matched by beat number), ask the pair judge which plays the beat better, twice, with the clips in both orders
    (A then B, then B then A), each trimmed to what its own film shows, and write folder/pairs.json. A beat's
    `preference` is the mean of the two answers toward this film's clip (-2: the other's clearly, +2: this one's
    clearly); `agree` says whether the two orders chose the same side. A budget or time stop ends it. -> the result."""
    project, other = _load_project(folder), _load_project(other_folder)
    todo = pairs_of(project, folder, other, other_folder)
    out = {"format": 1, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "model": REVIEW_MODEL,
           "other": other_name, "beats": []}
    start, stopped = ai.ledger.total, None
    with tempfile.TemporaryDirectory(prefix="paperwing-pairs-") as tmp:
        for s, o in todo:
            if stopped:
                break
            n = s.get("index")
            mine_sec, theirs_sec = visible_seconds(project, s), visible_seconds(other, o)
            b = {"index": n, "clip": clip_sha(folder, s), "otherClip": clip_sha(other_folder, o),
                 "visibleSec": mine_sec, "otherVisibleSec": theirs_sec,
                 "lineChanged": (s.get("narrationText") or "") != (o.get("narrationText") or ""), "calls": []}
            try:
                for crf in (20, 26, 32):  # Kuafu's largest pair at 20: 11.2 MB of clips (Dec 2026)
                    mine = trimmed(os.path.join(folder, s["videoClipUrl"]), mine_sec,
                                   os.path.join(tmp, f"{n}-this.mp4"), crf)
                    theirs = trimmed(os.path.join(other_folder, o["videoClipUrl"]), theirs_sec,
                                     os.path.join(tmp, f"{n}-other.mp4"), crf)
                    if pair_bytes(project, s, folder, mine, theirs) * 4 / 3 < INLINE_MAX:
                        break
                b["crf"] = crf
            except (OSError, subprocess.CalledProcessError) as e:
                b["error"] = str(e)[:300]
                out["beats"].append(b)
                continue
            for first in ("other", "this"):
                a, bb = (theirs, mine) if first == "other" else (mine, theirs)
                slot: dict = {}
                stopped = _guard(slot, "pair", lambda: judge_pair(ai, project, s, folder, a, bb), log)
                j = slot["pair"]
                if "error" in j:
                    b["calls"].append({"first": first, "error": j["error"]})
                    if stopped:
                        break
                    continue
                raw = PREFER[j["verdict"]]  # toward B
                toward = raw if first == "other" else -raw  # toward this film's clip
                keep_this, keep_other = (j["keepB"], j["keepA"]) if first == "other" else (j["keepA"], j["keepB"])
                b["calls"].append({"first": first, **j, "raw": raw, "toward": toward, "keepThis": keep_this,
                                   "keepOther": keep_other})
            done = [c for c in b["calls"] if "toward" in c]
            if done:
                b["preference"] = round(sum(c["toward"] for c in done) / len(done), 2)
            if len(done) == 2:
                sign = [(c["toward"] > 0) - (c["toward"] < 0) for c in done]
                b["agree"] = sign[0] == sign[1]
            out["beats"].append(b)
            log(f"[pairs] beat {n}: " + (" | ".join(
                f"{c['first']} first: {c.get('verdict', 'error')}" for c in b["calls"]))
                + (f" -> {b['preference']:+.1f} toward this film's clip" if "preference" in b else ""))
    out["summary"] = pair_summary(out["beats"])
    out["usd"] = round(ai.ledger.total - start, 4)
    if stopped:
        out["stopped"] = stopped
    sm = out["summary"]
    log(f"[pairs] {sm['pairs']} beats: this film's clip better on {sm['thisBetter']}, the other's on "
        f"{sm['otherBetter']}, the same on {sm['same']}; the two orders agreed on {sm['agree']} of {sm['bothOrders']}; "
        f"position bias {sm['positionBias']:+.2f} (toward the clip shown second) (${out['usd']:.2f})")
    _write(folder, "pairs.json", out)
    return out


def pair_summary(beats: list[dict]) -> dict:
    prefs = [b["preference"] for b in beats if "preference" in b]
    raws = [c["raw"] for b in beats for c in b.get("calls") or [] if "raw" in c]
    both = [b for b in beats if "agree" in b]
    return {"pairs": len(prefs), "thisBetter": sum(p > 0 for p in prefs), "otherBetter": sum(p < 0 for p in prefs),
            "same": sum(p == 0 for p in prefs), "bothOrders": len(both), "agree": sum(b["agree"] for b in both),
            "positionBias": round(sum(raws) / len(raws), 3) if raws else 0.0}


STRIP_SPAN, STRIP_WIDTH, STRIP_ROW = 1.0, 240, 1920  # every frame of the second around a finding, 8 to a row


def strips(folder: str, out_dir: str, span: float = STRIP_SPAN, width: int = STRIP_WIDTH, log=print) -> list[str]:
    """Close-ups of the major problems the film shows, from folder/review.json, for whoever audits the review: one PNG
    per finding in out_dir (not the project folder, which a push would save): the beat's keyframe, then every frame
    from span/2 before the finding to span/2 after it (a one-frame flash falls between samples taken more sparsely),
    each `width` pixels wide, as many to a row as fit in STRIP_ROW (a wider one shows details, fewer to a row). Free.
    -> the files written."""
    columns = max(2, STRIP_ROW // width)
    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    with open(os.path.join(folder, "review.json"), encoding="utf-8") as f:
        rv = json.load(f)
    scenes = {s.get("index"): s for s in project["scenes"]}
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for b in rv.get("beats") or []:
        s = scenes.get(b.get("index"))
        clip = s and s.get("videoClipUrl") and os.path.join(folder, s["videoClipUrl"])
        if not clip or not os.path.isfile(clip):
            continue
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                          "stream=width,height", "-of", "json", clip],
                                         capture_output=True, text=True, check=True).stdout)["streams"][0]
        fps, _ = _probe(clip)
        h = max(2, round(width * info["height"] / info["width"] / 2) * 2)
        key = s.get("keyframeImage") and os.path.join(folder, s["keyframeImage"])
        key = key if key and os.path.isfile(key) else None
        for x in b.get("findings") or []:
            if x["severity"] != "major" or not x["shown"] or x.get("t") is None:
                continue
            start = max(0.0, round(x["t"] - span / 2, 3))
            rows = -(-(round(span * fps) + (1 if key else 0)) // columns)
            out = os.path.join(out_dir, f"b{b['index']}-{x['t']:.2f}s-{x['kind']}.png")
            size = f"scale={width}:{h},setsar=1"
            grid = f"tile={columns}x{rows}:padding=2:color=white"
            if key:
                cmd = ["-i", key, "-ss", str(start), "-t", str(span), "-i", clip, "-filter_complex",
                       f"[0:v]{size}[k];[1:v]{size}[c];[k][c]concat=n=2:v=1[a];[a]{grid}"]
            else:
                cmd = ["-ss", str(start), "-t", str(span), "-i", clip, "-vf", f"{size},{grid}"]
            subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd, "-frames:v", "1", out], check=True)
            written.append(out)
            log(f"[strips] {out}: " + ("the keyframe, then " if key else "")
                + f"every frame from {start:.2f} to {start + span:.2f} s ({x['source']}: {x['what']})")
    if not written:
        log("[strips] no major problem the film shows")
    return written


def current(review_json: str | dict | None, project_json: str | dict | None, shas: dict | None = None) -> bool:
    """Whether a saved review is still about the film's clips: every beat it checked still has the same clip (by its
    content when `shas`, {clip path: sha256}, are given and the review recorded them; a retake keeps the file name)."""
    try:
        r = json.loads(review_json) if isinstance(review_json, str) else review_json
        p = json.loads(project_json) if isinstance(project_json, str) else project_json
    except ValueError:
        return False
    if not r or not p:
        return False
    clips = {s.get("index"): s.get("videoClipUrl") for s in p.get("scenes") or []}
    return all(clips.get(b.get("index")) == b.get("clip")
               and not (shas and b.get("clipSha") and b.get("clip") in shas and shas[b["clip"]] != b["clipSha"])
               for b in r.get("beats") or [])
