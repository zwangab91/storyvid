"""The studio app's view of a project folder: what each stage holds, what is out of date, and which knobs can change.

A project folder is what the port writes: project.json (Paperwing's StoryProject), media/, spend.json and the exported
films. This module never touches media files. Edits go through `apply_changes` (a whitelist of the fields Paperwing's
own editors change), are written atomically with a .bak copy, and are logged with their time in <project>/studio.json,
so the app can tell which assets were made before an edit to one of their inputs.

Where the folder lives is behind `ProjectFolder`'s few storage methods (read a top-level file, stat a media reference,
list the top level, store an edit). `Folder` is a directory on disk; `github.GitHubFolder` is a folder on the
generated-assets branch, where a file's time is the date of the last commit that changed it. Everything else here
(edits, staleness, the payload) is the same code for both.

Two kinds of "out of date" are reported, and kept apart because they behave differently:

  redo     Paperwing's Auto Produce itself treats the asset as not fresh and makes it again on the next
           "Complete Missing Steps" run (studio.is_scene_voice_fresh / is_scene_video_fresh, which port
           autoPipelineRunner.ts isSceneVoiceFresh / isSceneVideoFresh):
           a voice whose narration text or pronunciation changed or that runs over 13.8 s, a clip whose narration
           text changed since it was rendered.
  outdated An input was edited, or an upstream file was replaced, after the asset was made. Paperwing does not track
           this (an edited visual prompt keeps its old keyframe), so the asset stays until "Clear & regenerate"
           removes the reference; the next run then makes it again.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import time

MAX_SINGLE_SHOT_VOICE_SEC = 13.8
MOODS = ["heroic-warm", "somber-tense", "joyful-finale"]
HERE = os.path.dirname(os.path.abspath(__file__))
PILOT_ASSETS = os.path.join(os.path.dirname(HERE), "pilot_assets")
PILOT_PREFIX = "/src/assets/images/"
TOLERANCE = 1.0  # seconds: files written in the same run as an edit count as made after it

# ----------------------------------------------------------------------------------------------- knobs

ENUMS = {
    "language": ("en", "zh"),
    "voiceName": ("Kore", "Zephyr", "Puck", "Charon", "Fenrir"),
    "imageQuality": ("standard", "high"),
    "videoClipDuration": ("auto", "5s", "8s", "10s", "12s", "15s"),
    "captionMode": ("bilingual", "native", "en", "zh", "off"),
    "backgroundTone": ("daylight-paper", "moonlit-indigo", "warm-dusk"),
    "musicMood": tuple(MOODS),
    "referenceMode": ("auto", "full", "style-only"),
    "motionMode": ("cutout-2d", "ai-video"),
    "paperTexture": ("delicate", "rich-acrylic", "heavy-impasto"),
    "edgeStyle": ("crisp-scissor", "hand-torn-deckle"),
    "backdropStyle": ("archival-cream", "painted-wash", "storybook-mixed"),
}

# field -> kind. Kinds: str, text (long str), bool, enum, num01, int3_15, ids, palette
PROJECT_KNOBS = {
    "title": "str", "nativeTitle": "str", "subtitle": "str", "language": "enum", "sourceText": "text",
    "useSearchGrounding": "bool", "voiceName": "enum", "imageQuality": "enum", "videoClipDuration": "enum",
    "captionMode": "enum", "musicVolume": "num01", "musicPrompt": "text", "pronunciationGuide": "text",
    "castLocked": "bool",
    "styleProfile.paperTexture": "enum", "styleProfile.edgeStyle": "enum", "styleProfile.backdropStyle": "enum",
    "styleProfile.characterBible": "text", "styleProfile.styleNotes": "text", "styleProfile.palette": "palette",
}
SCENE_KNOBS = {
    "title": "str", "narrationText": "text", "translationText": "text", "visualPrompt": "text",
    "motionPrompt": "text", "backgroundTone": "enum", "musicMood": "enum", "characterIds": "ids",
    "referenceMode": "enum", "durationSec": "int3_15", "motionMode": "enum", "pronunciationNotes": "text",
}
CHARACTER_KNOBS = {"name": "str", "role": "str", "description": "text"}
CUE_KNOBS = {"prompt": "text"}

# What each asset is made from (the inputs whose later edit makes it "outdated").
KEYFRAME_SCENE_INPUTS = {"visualPrompt", "title", "backgroundTone", "characterIds", "referenceMode"}
KEYFRAME_PROJECT_INPUTS = {"title", "imageQuality", "styleProfile.paperTexture", "styleProfile.edgeStyle",
                           "styleProfile.backdropStyle", "styleProfile.characterBible", "styleProfile.styleNotes",
                           "styleProfile.palette"}
CLIP_SCENE_INPUTS = {"motionPrompt", "visualPrompt", "durationSec", "translationText", "characterIds"}
CLIP_PROJECT_INPUTS = {"videoClipDuration", "language"}
SHEET_CHARACTER_INPUTS = {"name", "role", "description"}
SHEET_PROJECT_INPUTS = {"title", "imageQuality", "styleProfile.paperTexture", "styleProfile.edgeStyle",
                        "styleProfile.backdropStyle", "styleProfile.characterBible", "styleProfile.styleNotes",
                        "styleProfile.palette"}
VOICE_PROJECT_INPUTS = {"voiceName", "language"}
FILM_PROJECT_INPUTS = {"title", "nativeTitle", "captionMode", "musicVolume", "language"}
FILM_SCENE_INPUTS = {"narrationText", "translationText", "musicMood", "motionMode", "durationSec", "backgroundTone"}
STORYBOARD_PROJECT_INPUTS = {"title", "nativeTitle", "language", "sourceText", "useSearchGrounding", "castLocked"}


class KnobError(ValueError):
    pass


def coerce(kind: str, field: str, value, project: dict | None = None):
    leaf = field.rsplit(".", 1)[-1]
    if kind in ("str", "text"):
        if not isinstance(value, str):
            raise KnobError(f"{field} must be text")
        value = value.replace("\r\n", "\n")
        if kind == "str":
            value = value.strip()
            if len(value) > 300:
                raise KnobError(f"{field} is too long")
        elif len(value) > 60000:
            raise KnobError(f"{field} is too long")
        return value
    if kind == "bool":
        if not isinstance(value, bool):
            raise KnobError(f"{field} must be true or false")
        return value
    if kind == "enum":
        allowed = ENUMS[leaf]
        if value not in allowed:
            raise KnobError(f"{field} must be one of {', '.join(allowed)}")
        return value
    if kind == "num01":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise KnobError(f"{field} must be a number")
        return round(max(0.0, min(1.0, float(value))), 3)
    if kind == "int3_15":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise KnobError(f"{field} must be a number of seconds")
        return int(max(3, min(15, round(value))))
    if kind == "ids":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise KnobError(f"{field} must be a list of character ids")
        known = [c["id"] for c in (project or {}).get("characters") or []]
        bad = [v for v in value if v not in known]
        if bad:
            raise KnobError(f"unknown character ids: {', '.join(bad)}")
        return list(dict.fromkeys(value))
    if kind == "palette":
        if not isinstance(value, list) or len(value) > 8:
            raise KnobError("palette must be a list of up to 8 swatches")
        out = []
        for sw in value:
            if not isinstance(sw, dict):
                raise KnobError("each swatch needs name, hex and usage")
            hexv = str(sw.get("hex", "")).strip().lstrip("#")
            if not re.fullmatch(r"[0-9a-fA-F]{6}", hexv):
                raise KnobError(f"swatch colour {sw.get('hex')!r} is not a hex colour")
            out.append({"name": str(sw.get("name", "")).strip()[:80], "hex": "#" + hexv.upper(),
                        "usage": str(sw.get("usage", "")).strip()[:300]})
        return out
    raise KnobError(f"unknown kind {kind}")


def _get_path(obj: dict, field: str):
    cur = obj
    for part in field.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _set_path(obj: dict, field: str, value):
    parts = field.split(".")
    cur = obj
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


# ----------------------------------------------------------------------------------------------- folders


class ProjectFolder:
    """One project folder: project.json, studio.json (the edit log), spend.json, media/ and the exported films.

    Subclasses say where the files are, through five storage methods; the rest is shared."""

    key: str

    # ---- storage (subclasses)
    def read_text(self, name: str) -> str | None:
        """A file at the folder's top level (project.json, studio.json, spend.json), or None if there is none."""
        raise NotImplementedError

    def stat(self, rel: str | None) -> dict | None:
        """{"bytes", "mtime"} of a media reference if the file is there, else None. mtime may be None (not known)."""
        raise NotImplementedError

    def top_files(self) -> list[dict]:
        """[{"name", "bytes", "mtime"}] for the files at the folder's top level."""
        raise NotImplementedError

    def _store(self, project_text: str, sidecar_text: str | None, edits: list[dict]):
        """Write project.json (keeping the previous one as project.json.bak) and, if given, studio.json."""
        raise NotImplementedError

    # ---- shared
    def load(self) -> dict:
        text = self.read_text("project.json")
        if text is None:
            raise FileNotFoundError(f"{self.key}/project.json")
        return json.loads(text)

    def sidecar(self) -> dict:
        text = self.read_text("studio.json")
        if text:
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    data.setdefault("edits", [])
                    return data
            except ValueError:
                pass
        return {"edits": []}

    def save(self, project: dict, edits: list[dict] | None = None):
        """Write project.json in the port's own format, keeping the previous version as project.json.bak, and log the
        edits in studio.json."""
        project["updatedAt"] = int(time.time() * 1000)
        side = None
        if edits:
            side = self.sidecar()
            side["edits"].extend(edits)
            side["edits"] = side["edits"][-2000:]
        self._store(json.dumps(project, ensure_ascii=False, indent=1),
                    json.dumps(side, ensure_ascii=False, indent=1) if side is not None else None, edits or [])

    def exists(self, rel: str | None) -> bool:
        return self.stat(rel) is not None

    def mtime(self, rel: str | None) -> float | None:
        st = self.stat(rel)
        return st["mtime"] if st else None

    def films(self, project: dict) -> list[dict]:
        out = []
        slug = project.get("slug") or ""
        for f in sorted(self.top_files(), key=lambda f: f["name"]):
            name = f["name"]
            low = name.lower()
            if not (low.endswith(".mp4") or low.endswith(".webm")):
                continue
            out.append({"file": name, "format": low.rsplit(".", 1)[1], "bytes": f["bytes"], "mtime": f["mtime"],
                        "main": name.startswith(slug) if slug else False})
        out.sort(key=lambda f: (not f["main"], f["format"] != "mp4", f["file"]))
        return out

    def spend(self) -> dict:
        empty = {"total_usd": 0.0, "calls": 0, "by_model": [], "by_purpose": []}
        text = self.read_text("spend.json")
        if not text:
            return empty
        try:
            data = json.loads(text)
        except ValueError:
            return empty
        calls = data.get("calls") or []
        by_model: dict[str, list] = {}
        by_purpose: dict[str, list] = {}
        estimate_models = set()
        for c in calls:
            m = c.get("model", "?")
            by_model.setdefault(m, [0, 0.0])
            by_model[m][0] += 1
            by_model[m][1] += float(c.get("usd") or 0)
            if c.get("price_is_estimate"):
                estimate_models.add(m)
            purpose = _purpose_group(str(c.get("purpose", "?")))
            by_purpose.setdefault(purpose, [0, 0.0])
            by_purpose[purpose][0] += 1
            by_purpose[purpose][1] += float(c.get("usd") or 0)
        return {
            "total_usd": round(sum(float(c.get("usd") or 0) for c in calls), 4),
            "calls": len(calls),
            "first": calls[0].get("t") if calls else None,
            "last": calls[-1].get("t") if calls else None,
            "by_model": sorted(({"model": k, "calls": v[0], "usd": round(v[1], 4), "estimate": k in estimate_models}
                                for k, v in by_model.items()), key=lambda r: -r["usd"]),
            "by_purpose": sorted(({"purpose": k, "calls": v[0], "usd": round(v[1], 4)} for k, v in by_purpose.items()),
                                 key=lambda r: -r["usd"]),
        }


def pilot_asset(rel: str) -> str | None:
    """The bundled file for a reference to Paperwing's pilot art (/src/assets/images/...), if there is one."""
    p = os.path.join(PILOT_ASSETS, os.path.basename(rel.split("?")[0]))
    return p if os.path.isfile(p) else None


class Folder(ProjectFolder):
    """One project folder on disk."""

    def __init__(self, path: str, key: str | None = None):
        self.path = os.path.abspath(path)
        self.key = key or os.path.basename(self.path.rstrip(os.sep))

    @property
    def project_path(self) -> str:
        return os.path.join(self.path, "project.json")

    @property
    def sidecar_path(self) -> str:
        return os.path.join(self.path, "studio.json")

    def read_text(self, name: str) -> str | None:
        p = os.path.join(self.path, name)
        if not os.path.isfile(p):
            return None
        try:
            with open(p, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    def load(self) -> dict:
        with open(self.project_path, encoding="utf-8") as f:
            return json.load(f)

    def _store(self, project_text: str, sidecar_text: str | None, edits: list[dict]):
        """Atomic writes; the previous project.json becomes project.json.bak."""
        if os.path.isfile(self.project_path):
            shutil.copy2(self.project_path, self.project_path + ".bak")
        tmp = self.project_path + ".studio.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(project_text)
        os.replace(tmp, self.project_path)
        if sidecar_text is not None:
            tmp = self.sidecar_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(sidecar_text)
            os.replace(tmp, self.sidecar_path)

    def file(self, rel: str | None) -> str | None:
        """Absolute path of a media reference, or None if it is not a file we can serve."""
        if not rel or not isinstance(rel, str) or rel.startswith("data:"):
            return None
        if rel.startswith(PILOT_PREFIX):
            return pilot_asset(rel)
        p = os.path.abspath(os.path.join(self.path, rel))
        if not p.startswith(self.path + os.sep) or not os.path.isfile(p):
            return None
        return p

    def stat(self, rel: str | None) -> dict | None:
        p = self.file(rel)
        if not p:
            return None
        st = os.stat(p)
        return {"bytes": st.st_size, "mtime": st.st_mtime}

    def top_files(self) -> list[dict]:
        out = []
        for name in os.listdir(self.path):
            full = os.path.join(self.path, name)
            if os.path.isfile(full):
                st = os.stat(full)
                out.append({"name": name, "bytes": st.st_size, "mtime": st.st_mtime})
        return out


def _purpose_group(purpose: str) -> str:
    """'video (12s)' -> 'video', 'keyframe: <beat title>' -> 'keyframe', 'one-take chapter 2' -> 'one-take chapter'."""
    head, sep, _ = purpose.partition(":")
    if sep and head.strip() in ("keyframe", "style sheet", "music", "sheet", "voice", "narration"):
        purpose = head
    purpose = re.sub(r"\s*\([^)]*\)\s*$", "", purpose)
    purpose = re.sub(r"\s+\d+$", "", purpose.strip())
    return purpose.strip() or "?"


def media_refs(p: dict) -> list[str]:
    """Every media reference in a project (sheets, cover, voices, masters, keyframes, clips, cues)."""
    refs = [p.get("referenceSheetImage"), p.get("coverImage"), p.get("musicAudio")]
    refs += list((p.get("masterNarrationTracks") or {}).values())
    for c in p.get("characters") or []:
        refs.append(c.get("referenceSheetImage"))
    for s in p.get("scenes") or []:
        refs += [s.get("narrationAudio"), s.get("keyframeImage"), s.get("videoClipUrl")]
    for cue in (p.get("musicCues") or {}).values():
        refs.append((cue or {}).get("audio"))
    out = []
    for r in refs:
        if isinstance(r, str) and r and not r.startswith("data:") and r not in out:
            out.append(r)
    return out


def with_media_urls(p: dict, url_for) -> dict:
    """A copy of the project with every media reference (media_refs) replaced by url_for(ref); None if missing."""
    refs = set(media_refs(p))

    def walk(v):
        if isinstance(v, str):
            return url_for(v) if v in refs else v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(p)


def run_number(key: str) -> int:
    """A folder's run: pw_kuafu_r3 is run 3; a folder without an _rN suffix is run 1."""
    m = re.search(r"_r(\d+)$", key)
    return int(m.group(1)) if m else 1


def newest_runs(items: list[dict]) -> list[dict]:
    """One project summary per story (same title and native title): the highest _rN, then the latest updatedAt."""
    best: dict[tuple, dict] = {}
    order: list[tuple] = []
    for it in items:
        if it.get("error"):
            continue
        story = (it.get("title") or it["key"], it.get("nativeTitle") or "")
        rank = (run_number(it["key"]), it.get("updatedAt") or 0, it["key"])
        if story not in best:
            order.append(story)
        if story not in best or rank > best[story][0]:
            best[story] = (rank, it)
    return [best[s][1] for s in order]


def discover(dirs: list[str]) -> dict[str, Folder]:
    """Project folders: each given dir that holds project.json, else every subfolder that does."""
    found: dict[str, Folder] = {}
    for d in dirs:
        d = os.path.abspath(os.path.expanduser(d))
        cands = [d] if os.path.isfile(os.path.join(d, "project.json")) else (
            [os.path.join(d, n) for n in sorted(os.listdir(d))] if os.path.isdir(d) else [])
        for c in cands:
            if not os.path.isfile(os.path.join(c, "project.json")):
                continue
            key = re.sub(r"[^A-Za-z0-9_.-]+", "-", os.path.basename(c.rstrip(os.sep))) or "project"
            base, n = key, 2
            while key in found:
                key, n = f"{base}-{n}", n + 1
            found[key] = Folder(c, key)
    return found


# ----------------------------------------------------------------------------------------------- edits


def apply_changes(project: dict, changes: list[dict]) -> list[dict]:
    """Apply whitelisted knob changes in place; -> edit records (only for values that changed)."""
    if not isinstance(changes, list) or not changes:
        raise KnobError("no changes given")
    now = time.time()
    records = []
    for ch in changes:
        if not isinstance(ch, dict):
            raise KnobError("each change is an object")
        target, field, value = ch.get("target"), ch.get("field"), ch.get("value")
        if target == "project":
            kind = PROJECT_KNOBS.get(field)
            if not kind:
                raise KnobError(f"{field} is not an editable project field")
            new = coerce(kind, field, value, project)
            old = _get_path(project, field)
            if old != new:
                _set_path(project, field, new)
                records.append({"t": now, "target": "project", "field": field, "old": old, "new": new})
        elif target == "scene":
            scene = next((s for s in project.get("scenes") or [] if s.get("id") == ch.get("id")), None)
            if not scene:
                raise KnobError(f"no beat {ch.get('id')!r}")
            kind = SCENE_KNOBS.get(field)
            if not kind:
                raise KnobError(f"{field} is not an editable beat field")
            new = coerce(kind, field, value, project)
            old = scene.get(field)
            if old != new:
                scene[field] = new
                records.append({"t": now, "target": "scene", "id": scene["id"], "field": field, "old": old, "new": new})
        elif target == "character":
            char = next((c for c in project.get("characters") or [] if c.get("id") == ch.get("id")), None)
            if not char:
                raise KnobError(f"no character {ch.get('id')!r}")
            kind = CHARACTER_KNOBS.get(field)
            if not kind:
                raise KnobError(f"{field} is not an editable character field")
            new = coerce(kind, field, value, project)
            old = char.get(field)
            if old != new:
                char[field] = new
                records.append({"t": now, "target": "character", "id": char["id"], "field": field, "old": old,
                                "new": new})
        elif target == "cue":
            mood = ch.get("id")
            if mood not in MOODS:
                raise KnobError(f"no mood cue {mood!r}")
            kind = CUE_KNOBS.get(field)
            if not kind:
                raise KnobError(f"{field} is not an editable cue field")
            new = coerce(kind, field, value, project)
            cues = project.setdefault("musicCues", {}) or {}
            project["musicCues"] = cues
            cue = cues.setdefault(mood, {"status": "idle"})
            old = cue.get(field)
            if old != new:
                cue[field] = new
                records.append({"t": now, "target": "cue", "id": mood, "field": field, "old": old, "new": new})
        else:
            raise KnobError(f"unknown target {target!r}")
    return records


CLEARABLE = {
    "voice": ("scene", ["narrationAudio", "narrationDurationSec", "recordedNarrationText", "recordedPronunciationGuide",
                        "oneTakeTrackId", "oneTakeStartSec", "oneTakeEndSec", "pauseAfterSec", "narrationError"],
              {"narrationStatus": "idle"}),
    "keyframe": ("scene", ["keyframeImage", "keyframeError", "lastResolvedReferenceMode"], {"keyframeStatus": "idle"}),
    "clip": ("scene", ["videoClipUrl", "videoDurationSec", "videoRenderedNarrationText", "videoInteractionId",
                       "videoError"], {"videoStatus": "idle", "motionMode": "cutout-2d"}),
    "sheet": ("character", ["referenceSheetImage", "referenceSheetError"], {"referenceSheetStatus": "idle"}),
    "legacySheet": ("project", ["referenceSheetImage", "referenceSheetError"], {"referenceSheetStatus": "idle"}),
    "cue": ("cue", ["audio", "error"], {"status": "idle"}),
}


def clear_asset(project: dict, asset: str, target_id: str | None) -> dict:
    """Drop the reference to one asset so the next run makes it again. The media file itself stays on disk."""
    if asset not in CLEARABLE:
        raise KnobError(f"cannot clear {asset!r}")
    kind, fields, resets = CLEARABLE[asset]
    if kind == "scene":
        obj = next((s for s in project.get("scenes") or [] if s.get("id") == target_id), None)
    elif kind == "character":
        obj = next((c for c in project.get("characters") or [] if c.get("id") == target_id), None)
    elif kind == "cue":
        if target_id not in MOODS:
            raise KnobError(f"no mood cue {target_id!r}")
        cues = project.get("musicCues") or {}
        obj = cues.get(target_id)
        if obj is None and target_id == "heroic-warm" and project.get("musicAudio"):
            obj = cues.setdefault("heroic-warm", {"prompt": project.get("musicPrompt") or ""})
            project["musicCues"] = cues
    else:
        obj = project
    if obj is None:
        raise KnobError(f"nothing to clear for {asset} {target_id!r}")
    had = {f: obj.get(f) for f in fields if obj.get(f) is not None}
    for f in fields:
        obj.pop(f, None)
    obj.update(resets)
    if asset == "cue" and target_id == "heroic-warm" and project.get("musicAudio") and \
            project.get("musicAudio") == had.get("audio"):
        had["musicAudio"] = project.pop("musicAudio")
        project["musicStatus"] = "idle"
    return {"t": time.time(), "target": kind, "id": target_id, "field": f"clear:{asset}", "old": had, "new": None}


# ----------------------------------------------------------------------------------------------- derived view


def estimate_speech_seconds(text: str, language: str) -> int:
    try:
        from ..measure import estimate_speech_seconds as est
        return est(text, language)
    except Exception:  # keep the viewer working without the pipeline's dependencies
        t = (text or "").strip()
        if not t:
            return 5
        if language == "zh":
            return max(3, math.ceil(len(re.sub(r"\s+", "", t)) / 3.1 + 0.6))
        return max(3, math.ceil(len([w for w in re.split(r"\s+", t) if w]) / 2.15 + 0.6))


def target_clip_seconds(scene: dict, mode: str, language: str) -> int:
    try:
        from ..measure import compute_target_video_duration_sec
        return compute_target_video_duration_sec(scene, mode or "auto", language)
    except Exception:
        if mode and mode != "auto":
            digits = re.sub(r"[^0-9]", "", mode)
            if digits:
                return max(3, min(15, int(digits)))
        nd = scene.get("narrationDurationSec")
        if nd and nd > 0:
            return max(3, min(15, math.ceil(nd + 0.9)))
        return max(3, min(15, max(scene.get("durationSec") or 6, estimate_speech_seconds(scene.get("narrationText") or "", language))))


def _js_round(x: float) -> int:
    return math.floor(x + 0.5)


def effective_scene_duration(scene: dict, is_final: bool, masters: dict | None) -> float:
    try:
        from ..cinema import get_effective_scene_duration
        return float(get_effective_scene_duration(scene, is_final, masters))
    except Exception:
        tail = 0.45 if is_final else 0
        tid = scene.get("oneTakeTrackId")
        a, b = scene.get("oneTakeStartSec"), scene.get("oneTakeEndSec")
        if tid and (masters or {}).get(tid) and isinstance(a, (int, float)) and isinstance(b, (int, float)) and b > a + 0.1:
            return max(2.0, _js_round((b - a + tail) * 100) / 100)
        nd = scene.get("narrationDurationSec")
        if nd and nd > 0:
            return max(2.5, _js_round((nd + 0.15 + tail) * 100) / 100)
        if scene.get("motionMode") == "ai-video" and scene.get("videoClipUrl") and scene.get("videoDurationSec"):
            lead = 0.45 if is_final else 0.65
            return max(3, _js_round(max(3, scene["videoDurationSec"] - lead) * 100) / 100)
        return max(4, scene.get("durationSec") or 6)


def _voice_fresh(project: dict, scene: dict) -> bool | None:
    """studio.is_scene_voice_fresh (autoPipelineRunner.isSceneVoiceFresh), or None if the port is not importable."""
    try:
        from ..studio import is_scene_voice_fresh
    except Exception:
        return None
    try:
        return bool(is_scene_voice_fresh(project, scene))
    except Exception:
        return None


def _video_fresh(scene: dict) -> bool | None:
    """studio.is_scene_video_fresh (autoPipelineRunner.isSceneVideoFresh), or None if the port is not importable."""
    try:
        from ..studio import is_scene_video_fresh
    except Exception:
        return None
    try:
        return bool(is_scene_video_fresh(scene))
    except Exception:
        return None


def _pronunciation_outdated(scene: dict, project: dict) -> bool:
    """pronunciationGuide.ts isScenePronunciationOutdated, for a voice that has audio."""
    try:
        from ..moods import normalize_pronunciation_guide, preview_scene_pronunciation
    except Exception:
        return False
    current = normalize_pronunciation_guide(project.get("pronunciationGuide"), scene.get("pronunciationNotes")).strip()
    recorded = (scene.get("recordedPronunciationGuide") or "").strip()
    if recorded == current:
        return False
    a = preview_scene_pronunciation(scene.get("narrationText") or "", current)
    b = preview_scene_pronunciation(scene.get("narrationText") or "", recorded)
    if not a["isAffected"] and not b["isAffected"]:
        return False
    return a["spokenText"] != b["spokenText"] or "|".join(a["matchedHints"]) != "|".join(b["matchedHints"])


def _mood(scene: dict) -> str:
    m = scene.get("musicMood")
    return m if m in MOODS else "heroic-warm"


def _cue_track(project: dict, mood: str) -> dict:
    cues = project.get("musicCues") or {}
    c = cues.get(mood)
    if c:
        return c
    if mood == "heroic-warm" and not any((v or {}).get("audio") for v in cues.values()) and project.get("musicAudio"):
        return {"prompt": project.get("musicPrompt") or "", "audio": project["musicAudio"],
                "status": project.get("musicStatus") or "ready"}
    return {"prompt": "", "status": "idle"}


class _EditIndex:
    def __init__(self, edits: list[dict]):
        self.edits = [e for e in edits if isinstance(e, dict) and isinstance(e.get("t"), (int, float))]

    def latest(self, target: str, ids: set | None, fields: set, after: float | None) -> list[dict]:
        """Edits to these fields made after `after` (seconds), newest first."""
        if after is None:
            return []
        out = []
        for e in reversed(self.edits):
            if e.get("target") != target or e.get("field") not in fields:
                continue
            if ids is not None and e.get("id") not in ids:
                continue
            if e["t"] > after + TOLERANCE:
                out.append(e)
        return out


def _reason_edits(edits: list[dict], what: str) -> list[str]:
    seen, out = set(), []
    for e in edits:
        key = (e.get("target"), e.get("id"), e.get("field"))
        if key in seen:
            continue
        seen.add(key)
        label = e["field"].replace("styleProfile.", "style ")
        who = f" ({e['id']})" if e.get("target") == "character" else ""
        out.append(f"{label}{who} edited after this {what} was made")
    return out


def derive(folder: ProjectFolder, project: dict) -> dict:
    """Per-stage status for the app: counts, freshness, reasons, durations, and media file facts."""
    lang = project.get("language") or "en"
    scenes = project.get("scenes") or []
    chars = project.get("characters") or []
    masters = project.get("masterNarrationTracks") or {}
    edits = _EditIndex(folder.sidecar().get("edits", []))
    char_by_id = {c.get("id"): c for c in chars}

    sheet_info = {}
    for c in chars:
        rel = c.get("referenceSheetImage")
        mt = folder.mtime(rel)
        reasons = []
        if rel:
            reasons += _reason_edits(edits.latest("character", {c["id"]}, SHEET_CHARACTER_INPUTS, mt), "sheet")
            reasons += _reason_edits(edits.latest("project", None, SHEET_PROJECT_INPUTS, mt), "sheet")
        sheet_info[c["id"]] = {
            "state": "missing" if not rel else ("outdated" if reasons else "fresh"),
            "reasons": reasons, "mtime": mt, "exists": folder.exists(rel) if rel else False,
            "error": c.get("referenceSheetError"),
        }

    out_scenes = []
    prev_kf_state = None
    for i, s in enumerate(scenes):
        sid = s.get("id")
        is_final = i == len(scenes) - 1
        # ---- voice (Paperwing's isSceneVoiceFresh, plus edits to the voice settings)
        v_rel = s.get("narrationAudio")
        v_mt = folder.mtime(v_rel)
        v_redo, v_out = [], []
        if v_rel:
            nd = s.get("narrationDurationSec")
            if not nd:
                v_redo.append("no measured duration")
            elif nd > MAX_SINGLE_SHOT_VOICE_SEC:
                v_redo.append(f"runs {nd:.1f} s, over the 13.8 s single-shot limit (the beat gets split)")
            if s.get("recordedNarrationText") is not None and s.get("recordedNarrationText") != s.get("narrationText"):
                v_redo.append("narration text changed since it was recorded")
            if _pronunciation_outdated(s, project):
                v_redo.append("pronunciation guide changed for words in this beat")
            fresh = _voice_fresh(project, s)
            if fresh is False and not v_redo:
                v_redo.append("Paperwing's voice freshness check fails")
            elif fresh is True:
                v_redo = []
            v_out += _reason_edits(edits.latest("project", None, VOICE_PROJECT_INPUTS, v_mt), "voice")
        voice = {"state": "missing" if not v_rel else ("redo" if v_redo else "outdated" if v_out else "fresh"),
                 "reasons": v_redo + v_out, "error": s.get("narrationError"),
                 "measured": s.get("narrationDurationSec"),
                 "estimate": estimate_speech_seconds(s.get("narrationText") or "", lang),
                 "span": [s.get("oneTakeStartSec"), s.get("oneTakeEndSec")] if s.get("oneTakeTrackId") else None}

        # ---- keyframe
        k_rel = s.get("keyframeImage")
        k_mt = folder.mtime(k_rel)
        k_out = []
        tagged = [c for c in (s.get("characterIds") or []) if c in char_by_id]
        if k_rel:
            k_out += _reason_edits(edits.latest("scene", {sid}, KEYFRAME_SCENE_INPUTS, k_mt), "keyframe")
            k_out += _reason_edits(edits.latest("project", None, KEYFRAME_PROJECT_INPUTS, k_mt), "keyframe")
            k_out += _reason_edits(edits.latest("character", set(tagged), SHEET_CHARACTER_INPUTS, k_mt), "keyframe")
            pilot_art = k_rel.startswith(PILOT_PREFIX)  # Paperwing's bundled art: not drawn from this run's sheets
            for cid in tagged:
                smt = sheet_info.get(cid, {}).get("mtime")
                if not pilot_art and smt and k_mt and smt > k_mt + TOLERANCE:
                    k_out.append(f"{cid}'s sheet was replaced after this keyframe was made")
                if sheet_info.get(cid, {}).get("state") == "outdated":
                    k_out.append(f"{cid}'s sheet is out of date")
                elif sheet_info.get(cid, {}).get("state") == "missing":
                    k_out.append(f"{cid} has no sheet yet")
        keyframe = {"state": "missing" if not k_rel else ("outdated" if k_out else "fresh"), "reasons": k_out,
                    "error": s.get("keyframeError"), "pilotArt": bool(k_rel and k_rel.startswith(PILOT_PREFIX)),
                    "tagged": tagged, "resolvedMode": s.get("lastResolvedReferenceMode")}

        # ---- clip (Paperwing's isSceneVideoFresh, plus edits and a replaced keyframe)
        c_rel = s.get("videoClipUrl")
        c_mt = folder.mtime(c_rel)
        c_redo, c_out = [], []
        target = target_clip_seconds(s, project.get("videoClipDuration") or "auto", lang)
        if c_rel:
            vr = s.get("videoRenderedNarrationText")
            if vr is not None and vr != s.get("narrationText"):
                c_redo.append("narration text changed since this clip was rendered")
            fresh = _video_fresh(s)
            if fresh is False and not c_redo:
                c_redo.append("Paperwing's clip freshness check fails")
            elif fresh is True:
                c_redo = []
            c_out += _reason_edits(edits.latest("scene", {sid}, CLIP_SCENE_INPUTS, c_mt), "clip")
            c_out += _reason_edits(edits.latest("project", None, CLIP_PROJECT_INPUTS, c_mt), "clip")
            if k_mt and c_mt and k_mt > c_mt + TOLERANCE:
                c_out.append("the keyframe was replaced after this clip was rendered")
            if keyframe["state"] == "outdated":
                c_out.append("its keyframe is out of date")
            if keyframe["state"] == "missing":
                c_out.append("its keyframe was cleared")
            if v_mt and c_mt and v_mt > c_mt + TOLERANCE:
                c_out.append("the voice was re-recorded after this clip was rendered")
        vd = s.get("videoDurationSec")
        clip = {"state": "missing" if not c_rel else ("redo" if c_redo else "outdated" if c_out else "fresh"),
                "reasons": c_redo + c_out, "error": s.get("videoError"), "duration": vd, "target": target,
                "lengthOff": bool(c_rel and vd and abs(vd - target) >= 1)}
        out_scenes.append({"id": sid, "index": s.get("index", i + 1), "voice": voice, "keyframe": keyframe,
                           "clip": clip, "mood": _mood(s), "effective": effective_scene_duration(s, is_final, masters)})
        prev_kf_state = keyframe["state"]
    del prev_kf_state

    cues = {}
    used_moods = [m for m in MOODS if any(_mood(s) == m for s in scenes)] or ["heroic-warm"]
    for m in MOODS:
        tr = _cue_track(project, m)
        rel = tr.get("audio")
        mt = folder.mtime(rel)
        reasons = _reason_edits(edits.latest("cue", {m}, {"prompt"}, mt), "cue") if rel else []
        if rel and m == "heroic-warm":
            reasons += _reason_edits(edits.latest("project", None, {"musicPrompt"}, mt), "cue")
        cues[m] = {"state": "missing" if not rel else ("outdated" if reasons else "fresh"), "reasons": reasons,
                   "audio": rel, "prompt": tr.get("prompt") or "", "used": m in used_moods,
                   "beats": [s.get("index") for s in scenes if _mood(s) == m], "error": tr.get("error")}

    films = folder.films(project)
    film_state = {"state": "missing", "reasons": []}
    main = next((f for f in films if f["main"]), films[0] if films else None)
    if main:
        fm = main["mtime"]
        reasons = []
        newer = []
        for s in scenes:
            for k, label in (("narrationAudio", "voice"), ("keyframeImage", "keyframe"), ("videoClipUrl", "clip")):
                mt = folder.mtime(s.get(k))
                if mt and fm and mt > fm + TOLERANCE:
                    newer.append(f"beat {s.get('index')} {label}")
        for m in MOODS:
            mt = folder.mtime(_cue_track(project, m).get("audio"))
            if mt and fm and mt > fm + TOLERANCE:
                newer.append(f"{m} cue")
        if newer:
            reasons.append("made after the film: " + ", ".join(newer[:6]) + (" …" if len(newer) > 6 else ""))
        reasons += _reason_edits(edits.latest("project", None, FILM_PROJECT_INPUTS, fm), "film")
        reasons += _reason_edits(edits.latest("scene", None, FILM_SCENE_INPUTS, fm), "film")
        cleared = edits.latest("scene", None, {"clear:voice", "clear:keyframe", "clear:clip"}, fm) + \
            edits.latest("cue", None, {"clear:cue"}, fm)
        idx = {s.get("id"): s.get("index") for s in scenes}
        for e in cleared:
            what = e["field"].split(":", 1)[1]
            reasons.append(f"the {e['id']} cue was cleared after the film was made" if what == "cue" else
                           f"beat {idx.get(e['id'], e['id'])}'s {what} was cleared after the film was made")
        film_state = {"state": "outdated" if reasons else "fresh", "reasons": reasons, "file": main["file"]}

    storyboard_reasons = _reason_edits(edits.latest("project", None, STORYBOARD_PROJECT_INPUTS,
                                                    _storyboard_time(project)), "storyboard")
    total = len(scenes)
    stages = {
        "story": {"done": total, "total": total, "complete": total > 0,
                  "outdated": len(storyboard_reasons), "reasons": storyboard_reasons},
        "cast": {"done": sum(1 for c in chars if c.get("referenceSheetImage")), "total": len(chars),
                 "complete": (all(c.get("referenceSheetImage") for c in chars) if chars
                              else bool(project.get("referenceSheetImage"))),
                 "outdated": sum(1 for v in sheet_info.values() if v["state"] == "outdated"),
                 "errors": sum(1 for c in chars if c.get("referenceSheetError"))},
        "voice": _stage_counts(out_scenes, "voice", total),
        "keyframes": _stage_counts(out_scenes, "keyframe", total),
        "clips": _stage_counts(out_scenes, "clip", total),
        "music": {"done": sum(1 for m in used_moods if cues[m]["audio"]), "total": len(used_moods),
                  "complete": all(cues[m]["audio"] for m in used_moods),
                  "outdated": sum(1 for m in used_moods if cues[m]["state"] == "outdated"),
                  "errors": sum(1 for m in used_moods if cues[m].get("error"))},
        "screening": {"done": 1 if main else 0, "total": 1, "complete": film_state["state"] == "fresh",
                      "outdated": 1 if film_state["state"] == "outdated" else 0},
    }
    runtime = 2.6 + sum(x["effective"] for x in out_scenes) + 3.5 if scenes else 0
    return {"scenes": out_scenes, "sheets": sheet_info, "cues": cues, "usedMoods": used_moods, "film": film_state,
            "films": films, "stages": stages, "runtime": round(runtime, 2), "spend": folder.spend(),
            "legacySheet": {"exists": folder.exists(project.get("referenceSheetImage"))},
            "edits": len(edits.edits)}


def _storyboard_time(project: dict) -> float | None:
    """Beat ids carry the storyboard's timestamp (<project>-s-<ms>-<n>); pilots' own beats count as made at load."""
    for s in project.get("scenes") or []:
        m = re.search(r"-s-(\d{12,})-\d+$", str(s.get("id", "")))
        if m:
            return int(m.group(1)) / 1000.0
    return 0.0


def _stage_counts(out_scenes: list[dict], key: str, total: int) -> dict:
    done = sum(1 for s in out_scenes if s[key]["state"] != "missing")
    return {"done": done, "total": total, "complete": total > 0 and all(s[key]["state"] == "fresh" for s in out_scenes),
            "redo": sum(1 for s in out_scenes if s[key]["state"] == "redo"),
            "outdated": sum(1 for s in out_scenes if s[key]["state"] == "outdated"),
            "errors": sum(1 for s in out_scenes if s[key].get("error"))}


def summary(folder: ProjectFolder) -> dict:
    p = folder.load()
    scenes = p.get("scenes") or []
    cover = p.get("coverImage") or next((s.get("keyframeImage") for s in scenes if s.get("keyframeImage")), None)
    return {"key": folder.key, "id": p.get("id"), "title": p.get("title"), "nativeTitle": p.get("nativeTitle"),
            "language": p.get("language"), "isPilot": bool(p.get("isPilot")), "beats": len(scenes),
            "clips": sum(1 for s in scenes if s.get("videoClipUrl")), "cover": cover,
            "palette": [sw.get("hex") for sw in (p.get("styleProfile") or {}).get("palette") or []][:5],
            "updatedAt": p.get("updatedAt")}
