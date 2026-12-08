"""An automatic review of a film's clips and narration: opt-in, and not part of Paperwing (ARCHITECTURE.md,
"Automatic review"). It reads the finished project folder and writes review.json beside project.json; it changes
nothing in the film.

Free checks (ffmpeg and numpy, no calls), for every beat with a clip:
  - jumps: a frame that differs from the one before far more than the clip's usual motion does: a hard cut inside the
    shot, or a frame of something else flashing in. A frame that looks more like one of the beat's character sheets
    than like the frame before it is the sheet itself (Omni sometimes emits it).
  - opening: how much the clip's first frame looks like its keyframe, as grey pictures (so a colour shift does not
    count): Omni is asked to open on the keyframe, and sometimes opens on something else (a portrait bust).
  - hold: a clip shorter than the time the film shows it, so the film holds its last frame.
Each finding carries the clip time, and whether the film shows that moment at all (the export cuts a clip at the end of
its narration, plus the dissolve into the next beat).

The judge (unless free_only): one Gemini call per clip (REVIEW_MODEL) with the clip as video, its keyframe, the tagged
characters' sheets and descriptions, and the beat's prompts. It reports identity drift, extra or duplicated characters,
the sheet pasted into the picture, props that change hands or vanish, anatomy errors, cuts, unnatural motion, and
whether the clip opens on its keyframe. For a Chinese film, one more call listens to the narration of the beats that
say a cast name or a pronunciation-guide term and reports how each was read. A beat needs a retake when a major finding
falls in the part of the clip the film shows.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import time

from .cinema import CROSSFADE_DURATION_SEC, END_CARD_CROSSFADE_SEC, get_effective_scene_duration
from .genai import Client, GeminiError, StopRun, response_text

REVIEW_MODEL = "gemini-4-hydrogen"
CLIP_USD = 0.07  # one clip watched at JUDGE_FPS with its references (estimate; the ledger records the real price)
VOICE_USD = 0.03  # the narration call
JUDGE_FPS = 4
THUMB = (64, 36)  # grey frames for the jump check
COLOUR = (160, 90)  # colour frames for the sheet and keyframe comparisons
JUMP_ABS, JUMP_REL = 12.0, 8.0  # a jump: mean grey change over 12 levels and 8x the clip's median frame change
FLASH_MAX_SEC = 0.5  # a jump that comes back to the picture before it within this long is a flash, not a cut
OPENING_MIN = 0.8  # correlation of the first frame's grey picture with the keyframe's below which it did not open on it
# (measured: 0.92-1.00 for clips that open on their keyframe, colour shifts included; 0.51 for one that opens on a bust)
KINDS = ("identity", "extra-character", "sheet", "prop", "anatomy", "cut", "keyframe", "motion", "other")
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
    last = scene is scenes[-1] or scene.get("id") == scenes[-1].get("id")
    dur = get_effective_scene_duration(scene, last, project.get("masterNarrationTracks"))
    return round(dur + (END_CARD_CROSSFADE_SEC if last else CROSSFADE_DURATION_SEC), 2)


def free_checks(project: dict, scene: dict, folder: str) -> dict:
    """The checks that cost nothing: jumps, the opening frame and the hold (module docstring)."""
    import numpy as np
    clip = os.path.join(folder, scene["videoClipUrl"])
    fps, length = _probe(clip)
    grey = _frames(clip, THUMB, True)
    colour = _frames(clip, COLOUR, False)
    n = min(len(grey), len(colour))
    visible = visible_seconds(project, scene)
    out = {"clipSec": round(length, 2), "visibleSec": visible, "jumps": [], "opening": None, "holdSec": 0.0}
    if n >= 2:
        d = np.abs(np.diff(grey[:n], axis=0)).mean(axis=(1, 2))
        median = float(np.median(d))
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
    if free.get("holdSec", 0) > 0.5:
        out.append({"t": free["clipSec"], "kind": "other", "severity": "minor", "shown": True, "source": "free",
                    "what": f"the clip ends {free['holdSec']} s before the film moves on; its last frame is held"})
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
        "summary": {"type": "STRING"}},
    "required": ["opensOnKeyframe", "issues", "props", "motion", "summary"]}

VOICE_SCHEMA = {
    "type": "OBJECT",
    "properties": {"readings": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "beat": {"type": "INTEGER"},
        "term": {"type": "STRING"},
        "heard": {"type": "STRING", "description": "Pinyin with tone marks, as actually spoken."},
        "expected": {"type": "STRING", "description": "The standard reading in this story, pinyin with tone marks."},
        "ok": {"type": "BOOLEAN"},
        "note": {"type": "STRING"}}, "required": ["beat", "term", "heard", "expected", "ok"]}}},
    "required": ["readings"]}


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
    parts: list[dict] = [{"text": "You review one AI-generated animation clip for a children's picture-book film, against "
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
8. motion: sliding feet, rubbery or weightless movement, actions that contradict the scene motion.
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
    motion = data.get("motion")
    return {"issues": issues, "props": str(data.get("props") or "")[:600],
            "motion": motion if isinstance(motion, int) and 1 <= motion <= 5 else None,
            "summary": str(data.get("summary") or "")[:600]}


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
    beats = [s for s in project["scenes"] if s.get("narrationAudio") and any(t in (s.get("narrationText") or "")
                                                                            for t in terms)]
    if not beats:
        return {"readings": [], "terms": terms}
    parts: list[dict] = [{"text": "You check the Mandarin narration of a children's picture-book film for readings and "
                                  f"tones. Words to check: {'、'.join(terms)}."}]
    for s in beats:
        parts += [{"text": f"Beat {s.get('index')}, written line: {s['narrationText']}"},
                  _inline(os.path.join(folder, s["narrationAudio"]), _mime(s["narrationAudio"]))]
    guide = (project.get("pronunciationGuide") or "").strip()
    parts.append({"text": "For every place a listed word is spoken, give the pinyin with tone marks as you actually hear it "
                          "(not as it should be), and the standard reading of that word in this story. Third tones "
                          "before another third tone are heard as second tones: count that as correct. Also list any "
                          "other character you hear read with a wrong reading or tone, with ok false."
                          + (f" The film's pronunciation guide says: {guide}" if guide else "")})
    res = ai.generate_content(REVIEW_MODEL, [{"role": "user", "parts": parts}], {
        "responseMimeType": "application/json", "responseSchema": VOICE_SCHEMA, "temperature": 0.0},
        purpose="review narration")
    data = json.loads(response_text(res) or "{}")
    readings = [{"beat": r.get("beat"), "term": str(r.get("term") or ""), "heard": str(r.get("heard") or ""),
                 "expected": str(r.get("expected") or ""), "ok": bool(r.get("ok")), "note": str(r.get("note") or "")}
                for r in data.get("readings") or []]
    return {"readings": readings, "terms": terms}


# --------------------------------------------------------------------------- the review

def estimate_usd(project: dict, free_only: bool = False) -> float:
    if free_only:
        return 0.0
    clips = sum(1 for s in project.get("scenes") or [] if s.get("videoClipUrl"))
    voice = VOICE_USD if project.get("language") == "zh" and terms_of(project) else 0.0
    return round(clips * CLIP_USD + voice, 2)


def beat_verdict(findings: list[dict]) -> str:
    return "retake" if any(f["severity"] == "major" and f["shown"] for f in findings) else "ok"


def summarize(review: dict) -> str:
    beats = [b for b in review["beats"] if b.get("verdict") != "unchecked"]
    bad = [b for b in beats if b["verdict"] == "retake"]
    head = (f"{len(beats) - len(bad)}/{len(beats)} clips ok" + (" (free checks only)" if review.get("freeOnly") else "")
            if beats else "no clips checked")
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
    text = head + (": " + "; ".join(parts) if parts else "")
    return text if len(text) <= 300 else text[:297] + "..."


def review(folder: str, ai: Client | None = None, log=print, free_only: bool = False, beats=None) -> dict:
    """Review the film in `folder` and write folder/review.json. -> the review. `ai` is needed unless free_only;
    `beats` (beat numbers) limits it to those beats. A budget or time stop (StopRun) ends the judge's part; what was
    checked is kept."""
    with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    if not free_only and ai is None:
        raise ReviewError("the judge needs a Gemini client (or review with free_only)")
    out = {"format": 1, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "model": None if free_only else REVIEW_MODEL, "freeOnly": free_only, "beats": [], "narration": None}
    start_usd = ai.ledger.total if ai else 0.0
    stopped = None
    for s in project["scenes"]:
        if beats and s.get("index") not in beats:
            continue
        b = {"index": s.get("index"), "title": s.get("title"), "clip": s.get("videoClipUrl")}
        if not s.get("videoClipUrl") or not os.path.isfile(os.path.join(folder, s["videoClipUrl"])):
            out["beats"].append({**b, "verdict": "unchecked", "why": "no clip", "findings": []})
            continue
        free = free_checks(project, s, folder)
        findings = free_findings(free)
        b["free"] = free
        if not free_only and not stopped:
            try:
                b["judge"] = judge_clip(ai, project, s, folder, free["visibleSec"])
                findings += b["judge"]["issues"]
            except StopRun as e:
                stopped = str(e)
                b["judge"] = {"error": f"not judged: {e}"}
            except (GeminiError, ValueError) as e:
                b["judge"] = {"error": str(e)[:300]}
        b["findings"] = sorted(findings, key=lambda x: (x["t"], x["source"]))
        b["verdict"] = beat_verdict(findings)
        out["beats"].append(b)
        log(f"[review] beat {b['index']}: {b['verdict']}" + "".join(
            f"\n    {x['t']:5.2f}s {x['severity']:5} {x['kind']}: {x['what']}" + ("" if x["shown"] else " (not in the film)")
            for x in b["findings"]))
    terms = terms_of(project) if project.get("language") == "zh" else []
    if terms and not free_only and not stopped:
        try:
            out["narration"] = judge_voice(ai, project, folder, terms)
            for r in out["narration"]["readings"]:
                log(f"[review] narration b{r['beat']} {r['term']}: heard {r['heard']}, expected {r['expected']}"
                    + ("" if r["ok"] else "  <- wrong"))
        except StopRun as e:
            stopped = str(e)
        except (GeminiError, ValueError) as e:
            out["narration"] = {"error": str(e)[:300]}
    out["usd"] = round((ai.ledger.total if ai else 0.0) - start_usd, 4)
    if stopped:
        out["stopped"] = stopped
    out["summary"] = summarize(out)
    tmp = os.path.join(folder, "review.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(folder, "review.json"))
    log(f"[review] {out['summary']}" + (f" (${out['usd']:.2f})" if out["usd"] else ""))
    return out


def current(review_json: str | dict | None, project_json: str | dict | None) -> bool:
    """Whether a saved review is still about the film's clips: every beat it checked still has the same clip."""
    try:
        r = json.loads(review_json) if isinstance(review_json, str) else review_json
        p = json.loads(project_json) if isinstance(project_json, str) else project_json
    except ValueError:
        return False
    if not r or not p:
        return False
    clips = {s.get("index"): s.get("videoClipUrl") for s in p.get("scenes") or []}
    return all(clips.get(b.get("index")) == b.get("clip") for b in r.get("beats") or [])
