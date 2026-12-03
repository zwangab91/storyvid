"""The studio: Paperwing's five stages as its React components run them, one button press after another.

Each function ports a component handler:
  stage1_storyboard   StageStoryBeats.handleGenerateStoryboard        ("Generate Storyboard")
  stage1_voices       StageStoryBeats.handleOneTakeSession             ("Record One-Take Session", with auto-split)
  stage2_cast_sheets  StageStyleBible.handleBatchGenerateCastSheets   ("Generate missing cast sheets")
  stage3_keyframes    StageKeyframes.handleBatchGenerate(onlyMissing)  ("Generate Missing")
  stage4_videos       StageMotionAudio.handleBatchVideos              ("Render all AI clips")
  stage5_music        StageScreeningRoom.handleBatchComposeMoodCues    ("Compose missing mood cues")
and the film is exported by cinema.export_story_film (Stage 5 "Export Story Film").

The project lives in <out>/project.json with Paperwing's StoryProject fields; images, audio and video are files under
<out>/media/ (Paperwing keeps them as data URLs in IndexedDB). Every update is saved at once, so a run that stops
part-way picks up where it left off, as Paperwing's "Generate Missing" buttons do.
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
import time

from . import pipeline as P
from .genai import Client, GeminiError, StopRun
from .measure import compute_target_video_duration_sec, measure_audio_duration, measure_video_duration
from .moods import get_active_project_moods, get_mood_cue_track, is_scene_pronunciation_outdated, \
    normalize_pronunciation_guide, normalize_scene_music_mood, preview_scene_pronunciation

MAX_SINGLE_SHOT_VOICE_SEC = 13.8
HERE = os.path.dirname(os.path.abspath(__file__))


def now_ms() -> int:
    return int(time.time() * 1000)


# --------------------------------------------------------------------------- projects


def pilot_projects() -> list[dict]:
    with open(os.path.join(HERE, "pilots.json"), encoding="utf-8") as f:
        return json.load(f)["pilots"]


def pilot_project(pilot_id: str) -> dict:
    for p in pilot_projects():
        if p["id"] == pilot_id or p["slug"] == pilot_id:
            return copy.deepcopy(p)
    raise KeyError(f"no pilot {pilot_id!r}; pilots: {[p['id'] for p in pilot_projects()]}")


def custom_project(title: str, native_title: str, language: str, source_text: str) -> dict:
    """App.handleCreateCustomStory."""
    pid = f"custom-{now_ms()}"
    slug = re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", title.lower())) or "custom-story"
    return {
        "id": pid, "slug": slug, "title": title, "nativeTitle": native_title or title,
        "subtitle": "Custom story pipeline", "language": language, "isPilot": False, "coverImage": "",
        "sourceText": source_text, "voiceName": "Kore" if language == "zh" else "Zephyr", "imageQuality": "high",
        "videoClipDuration": "auto",
        "styleProfile": {
            "paperTexture": "rich-acrylic", "edgeStyle": "crisp-scissor", "backdropStyle": "archival-cream",
            "characterBible": "Characters constructed from bold, overlapping hand-painted acrylic tissue-paper cutouts "
                              "with visible brush grain, sponge mottling, and crisp scissor-cut paper silhouettes.",
            "palette": [
                {"name": "Cinnabar Red", "hex": "#D63A2A", "usage": "Hero focal accents"},
                {"name": "Meadow Green", "hex": "#2E8B57", "usage": "Foliage and organic forms"},
                {"name": "Sunburst Ochre", "hex": "#F2B705", "usage": "Warm light and highlights"},
                {"name": "Indigo Wash", "hex": "#1E3A5F", "usage": "Sky, water, and night shadows"},
                {"name": "Warm Sienna", "hex": "#A95C32", "usage": "Earth, wood, and pathways"},
            ],
            "styleNotes": "Use clean archival cream-white paper backgrounds with luminous translucent tissue overlaps and "
                          "zero 3D CGI rendering.",
        },
        "referenceSheetStatus": "idle",
        "musicPrompt": ("Gentle poetic storybook chamber music with soft Chinese guzheng, warm flute, and wooden "
                        "glockenspiel, no vocals, 30 seconds loopable." if language == "zh" else
                        "Gentle acoustic children storybook chamber score with wooden glockenspiel, warm clarinet, and "
                        "soft pizzicato strings, no vocals, 30 seconds loopable."),
        "musicStatus": "idle", "musicVolume": 0.28, "captionMode": "bilingual", "updatedAt": now_ms(),
        "scenes": [{
            "id": f"{pid}-s1", "index": 1, "title": "Opening Scene", "narrationText": source_text[:140],
            "translationText": "",
            "visualPrompt": f'Opening picture-book collage scene introducing "{title}" in hand-painted acrylic '
                            f"tissue-paper cutouts on clean archival cream paper.",
            "motionPrompt": "Gentle 2D paper-cutout stop-motion animation.", "backgroundTone": "daylight-paper",
            "musicMood": "heroic-warm", "durationSec": 6, "keyframeStatus": "idle", "videoStatus": "idle",
            "motionMode": "cutout-2d", "narrationStatus": "idle",
        }],
    }


def _js_int(x):
    """A JS number that is whole prints without a decimal point; keep it an int in project.json."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def _tone(v) -> str:
    return v if v in ("moonlit-indigo", "warm-dusk") else "daylight-paper"


class Studio:
    def __init__(self, project: dict, out_dir: str, ai: Client, log=print):
        self.p = project
        self.out = out_dir
        self.ai = ai
        self.log = log
        os.makedirs(os.path.join(out_dir, "media"), exist_ok=True)
        self.save()

    # ----------------------------------------------------------------- persistence

    @classmethod
    def open(cls, out_dir: str, ai: Client, log=print) -> "Studio":
        with open(os.path.join(out_dir, "project.json"), encoding="utf-8") as f:
            return cls(json.load(f), out_dir, ai, log)

    def save(self):
        self.p["updatedAt"] = now_ms()
        tmp = os.path.join(self.out, "project.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.p, f, ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(self.out, "project.json"))

    def media(self, url: str, name: str) -> str:
        """Write a data URL to media/<name>.<ext>; -> the project-relative path."""
        raw, mime = P.data_url_bytes(url)
        ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "audio/wav": ".wav",
               "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "video/mp4": ".mp4"}.get(mime, ".bin")
        rel = f"media/{re.sub(r'[^A-Za-z0-9._-]+', '-', name)}{ext}"
        with open(os.path.join(self.out, rel), "wb") as f:
            f.write(raw)
        return rel

    def path(self, rel: str | None) -> str | None:
        if not rel:
            return None
        if rel.startswith("data:"):
            return rel
        if rel.startswith("/src/"):
            return P.local_asset(rel)
        return os.path.join(self.out, rel)

    def scene(self, sid: str) -> dict | None:
        return next((s for s in self.p["scenes"] if s["id"] == sid), None)

    def update_scene(self, sid: str, patch: dict):
        s = self.scene(sid)
        if s is None:
            return
        for k, v in patch.items():
            if v is None:
                s.pop(k, None)
            else:
                s[k] = v
        self.save()

    def replace_scene(self, sid: str, new_scenes: list[dict]):
        idx = next((i for i, s in enumerate(self.p["scenes"]) if s["id"] == sid), -1)
        if idx == -1:
            return
        lst = self.p["scenes"][:idx] + new_scenes + self.p["scenes"][idx + 1:]
        for i, s in enumerate(lst):
            s["index"] = i + 1
        self.p["scenes"] = lst
        self.save()

    def characters(self) -> list[dict]:
        return self.p.get("characters") or []

    def update_character(self, cid: str, patch: dict):
        for c in self.characters():
            if c["id"] == cid:
                for k, v in patch.items():
                    if v is None:
                        c.pop(k, None)
                    else:
                        c[k] = v
        # StageKeyframes.updateCharacterSheet also mirrors the first ready sheet as the project reference sheet
        first = next((c.get("referenceSheetImage") for c in self.characters() if c.get("referenceSheetImage")), None)
        if first:
            self.p["referenceSheetImage"] = first
            self.p["referenceSheetStatus"] = "ready"
        self.save()

    # ----------------------------------------------------------------- Stage 1

    def stage1_storyboard(self, auto_mode: str | None = None):
        """StageStoryBeats.handleGenerateStoryboard ("Generate Storyboard"), or, with auto_mode, Auto Produce's
        storyboard step (autoPipelineRunner.ts): "smart-complete" keeps sheets and music whose inputs are unchanged,
        "fresh-rebuild" redraws everything. Auto Produce never sends the locked cast; the button does when
        the project's cast is locked."""
        p = self.p
        fresh = auto_mode == "fresh-rebuild"
        lock = auto_mode is None and bool(p.get("castLocked") and p.get("characters"))
        self.log(f"[stage 1] storyboard for {p['title']} ({p['nativeTitle']})"
                 + (f", {auto_mode}" if auto_mode else "") + (", cast locked" if lock else ""))
        result = P.generate_storyboard(
            self.ai, p["title"], p["nativeTitle"], p["language"], p["sourceText"],
            bool(p.get("useSearchGrounding")),  # StageStoryBeats: Boolean(project.useSearchGrounding); run() resolves
            # an unset value to True first, as resolveAutoParameters does
            preserve_locked_cast=lock,
            locked_characters=[{k: c.get(k) for k in ("id", "name", "role", "description")}
                               for c in p.get("characters") or []] if lock else None)
        if not isinstance(result.get("scenes"), list) or not result["scenes"]:
            raise P.GeminiError("Storyboard generation returned no scenes. Please try again.")
        stamp = now_ms()
        scenes = []
        for idx, s in enumerate(result["scenes"]):
            dur = P._js_number(s.get("durationSec"))  # Number(scene.durationSec) || 6
            scene = {
                "id": f"{p['id']}-s-{stamp}-{idx + 1}", "index": idx + 1, "title": s.get("title"),
                "narrationText": s.get("narrationText"), "translationText": s.get("translationText") or "",
                "visualPrompt": s.get("visualPrompt"), "motionPrompt": s.get("motionPrompt"),
                "backgroundTone": _tone(s.get("backgroundTone")), "musicMood": normalize_scene_music_mood(s.get("musicMood")),
                "referenceMode": s.get("referenceMode") if s.get("referenceMode") in ("full", "style-only") else "auto",
                "durationSec": _js_int(max(3, min(15, dur if dur == dur and dur else 6))),
                "keyframeStatus": "idle", "videoStatus": "idle",
                "motionMode": "cutout-2d", "narrationStatus": "idle",
            }
            if isinstance(s.get("characterIds"), list):
                scene["characterIds"] = s["characterIds"]
            scenes.append(scene)

        prev = p
        keep_locked = lock
        prev_bible = prev["styleProfile"].get("characterBible") or ""
        next_bible = prev_bible if keep_locked else (result.get("characterBible") or prev_bible)
        bible_changed = not keep_locked and next_bible.strip() != prev_bible.strip()
        has_trace = bool(result.get("groundingNotes") or result.get("groundingSources")
                         or (result.get("promptBeforeGrounding") and result.get("promptAfterGrounding")))
        existing = {c["id"]: c for c in prev.get("characters") or []}
        if keep_locked:  # every locked character verbatim with its sheet, plus any brand-new cast members
            chars = list(prev.get("characters") or []) + [
                {"id": c["id"], "name": c["name"], "role": c["role"], "description": c["description"],
                 "referenceSheetStatus": "idle"} for c in result.get("characters") or [] if c["id"] not in existing]
        elif isinstance(result.get("characters"), list) and result["characters"]:
            chars = []
            for c in result["characters"]:
                pc = existing.get(c["id"])
                same = bool(pc and pc["description"].strip() == c["description"].strip()) and not fresh
                ch = {"id": c["id"], "name": c["name"], "role": c["role"], "description": c["description"],
                      "referenceSheetStatus": "ready" if same and pc.get("referenceSheetImage") else "idle"}
                if same and pc.get("referenceSheetImage"):
                    ch["referenceSheetImage"] = pc["referenceSheetImage"]
                chars.append(ch)
        else:
            chars = prev.get("characters")
        cues_in = result.get("musicCuePrompts")
        if cues_in:
            old = prev.get("musicCues") or {}

            def cue(key, prompt):
                o = {} if fresh else (old.get(key) or {})
                c = {"prompt": prompt, "status": "ready" if o.get("audio") else "idle"}
                if o.get("audio"):
                    c["audio"] = o["audio"]
                return c
            cues = {
                "heroic-warm": cue("heroic-warm", cues_in.get("heroicWarm") or result.get("musicPrompt") or prev.get("musicPrompt")),
                "somber-tense": cue("somber-tense", cues_in.get("somberTense") or (old.get("somber-tense") or {}).get("prompt") or ""),
                "joyful-finale": cue("joyful-finale", cues_in.get("joyfulFinale") or (old.get("joyful-finale") or {}).get("prompt") or ""),
            }
        else:
            cues = None if fresh else prev.get("musicCues")
        p["characters"] = chars
        p["musicPrompt"] = result.get("musicPrompt") or prev.get("musicPrompt")
        if cues is None:
            p.pop("musicCues", None)
        else:
            p["musicCues"] = cues
        p["groundingSources"] = result.get("groundingSources") or []
        if has_trace:
            p["groundingTrace"] = {"notes": result.get("groundingNotes") or "", "sources": result.get("groundingSources") or [],
                                   "promptBeforeGrounding": result.get("promptBeforeGrounding") or "",
                                   "promptAfterGrounding": result.get("promptAfterGrounding") or "",
                                   "characterBibleBefore": prev["styleProfile"].get("characterBible"),
                                   "characterBibleAfter": next_bible, "generatedAt": now_ms()}
        else:
            p.pop("groundingTrace", None)
        if auto_mode:
            p.pop("masterNarrationTracks", None)
            p.pop("referenceSheetError", None)
            if fresh:
                for k in ("musicAudio", "referenceSheetImage"):
                    p.pop(k, None)
                p["musicStatus"] = "idle"
                p["referenceSheetStatus"] = "idle"
        elif bible_changed:
            for k in ("referenceSheetImage", "referenceSheetError"):
                p.pop(k, None)
            p["referenceSheetStatus"] = "idle"
        if not keep_locked:
            p["styleProfile"] = {**p["styleProfile"], "characterBible": next_bible,
                                 "styleNotes": result.get("styleNotes") or p["styleProfile"].get("styleNotes"),
                                 "palette": result["palette"][:5] if result.get("palette") else p["styleProfile"].get("palette")}
        p["scenes"] = scenes
        p["storyboardRaw"] = {k: v for k, v in result.items() if k != "scenes"}
        self.save()
        self.log(f"[stage 1] {len(scenes)} beats, {len(chars or [])} characters: "
                 f"{', '.join(c['id'] for c in chars or [])}")

    def stage1_extract_cast(self):
        """Auto Produce: an existing storyboard with no cast list gets one, and every scene is tagged."""
        p = self.p
        try:
            res = P.extract_story_cast(self.ai, p["title"], p["styleProfile"].get("characterBible", ""),
                                       [{k: s[k] for k in ("id", "title", "narrationText", "visualPrompt")} for s in p["scenes"]])
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.log(f"[stage 1] cast extraction failed ({e}); continuing with one reference sheet")
            return
        if res["characters"]:
            p["characters"] = [{**c, "referenceSheetStatus": "idle"} for c in res["characters"]]
            for s in p["scenes"]:
                tags = res["sceneTags"].get(s["id"])
                if isinstance(tags, list):
                    s["characterIds"] = tags
                    s["referenceMode"] = "full" if tags else "style-only"
            self.save()

    def _split_beats(self, scene: dict, target_parts=None) -> list[dict]:
        p = self.p
        res = P.split_story_beat(self.ai, story_title=p["title"], language=p["language"],
                                 character_bible=p["styleProfile"].get("characterBible", ""),
                                 characters=[{k: c[k] for k in ("id", "name", "role", "description")}
                                             for c in self.characters()] or None,
                                 target_parts=target_parts, scene={
                                     "title": scene["title"], "narrationText": scene["narrationText"],
                                     "translationText": scene.get("translationText", ""),
                                     "visualPrompt": scene["visualPrompt"], "motionPrompt": scene["motionPrompt"],
                                     "backgroundTone": scene["backgroundTone"], "musicMood": scene.get("musicMood"),
                                     "characterIds": scene.get("characterIds")})
        return res["beats"]

    def _new_scenes_from_beats(self, beats, scene, prefix, default_dur, extra) -> list[dict]:
        """Sub-beats replacing an over-long beat; missing fields fall back to the parent beat's (Auto Produce)."""
        stamp = now_ms()
        out = []
        for i, b in enumerate(beats):
            try:
                dur = int(float(b.get("durationSec") or 0)) or default_dur
            except (TypeError, ValueError):
                dur = default_dur
            tone = b.get("backgroundTone")
            mode = b.get("referenceMode")
            s = {"id": f"{self.p['id']}-{prefix}-{stamp}-{i + 1}", "index": scene["index"] + i, "title": b.get("title"),
                 "narrationText": b.get("narrationText"), "translationText": b.get("translationText") or "",
                 "visualPrompt": b.get("visualPrompt"), "motionPrompt": b.get("motionPrompt"),
                 "backgroundTone": tone if tone in ("moonlit-indigo", "warm-dusk") else scene.get("backgroundTone", "daylight-paper"),
                 "musicMood": normalize_scene_music_mood(b.get("musicMood") or scene.get("musicMood")),
                 "referenceMode": mode if mode in ("full", "style-only") else (scene.get("referenceMode") or "auto"),
                 "durationSec": max(3, min(15, dur)), "motionMode": "cutout-2d", **extra}
            ids = b.get("characterIds") if isinstance(b.get("characterIds"), list) else scene.get("characterIds")
            if ids is not None:
                s["characterIds"] = ids
            out.append(s)
        return out

    def _guide(self, scene) -> str:
        return normalize_pronunciation_guide(self.p.get("pronunciationGuide"), scene.get("pronunciationNotes"))

    def stage1_voice_for_scene(self, scene: dict, depth: int = 0):
        """StageStoryBeats.generateVoiceForScene."""
        if not scene["narrationText"].strip():
            return
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None})
        guide = self._guide(scene)
        try:
            res = P.generate_scene_narration(self.ai, scene["narrationText"], self.p["language"], self.p["voiceName"],
                                             scene.get("musicMood"), guide or None)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "error", "narrationError": str(e)})
            self.log(f"  voice failed for {scene['title']}: {e}")
            return
        duration = measure_audio_duration(res["audioDataUrl"])
        if duration > MAX_SINGLE_SHOT_VOICE_SEC and depth < 2:
            self.stage1_auto_split(scene, duration, depth)
            return
        rel = self.media(res["audioDataUrl"], f"voice-{scene['id']}")
        self.update_scene(scene["id"], {
            "narrationAudio": rel, "narrationDurationSec": duration, "recordedNarrationText": scene["narrationText"],
            "recordedPronunciationGuide": guide, "oneTakeTrackId": None, "oneTakeStartSec": None, "oneTakeEndSec": None,
            "durationSec": max(3, min(15, math.ceil(duration + 0.9))), "narrationStatus": "ready", "narrationError": None})
        self.log(f"  voice {scene['index']:>2} {duration:5.1f}s  {scene['title']}")

    def stage1_auto_split(self, scene: dict, measured: float, depth: int = 0):
        """StageStoryBeats.autoSplitOverLengthVoiceBeat."""
        parts = max(2, min(6, math.ceil(measured / 10)))
        self.log(f"  beat {scene['index']} recorded {measured:.1f}s (>15s limit) — auto-splitting into {parts} beats")
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None})
        try:
            beats = self._split_beats(scene, parts)
            if not beats:
                raise P.GeminiError("Beat split returned no sub-beats. Please try again.")
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "error", "narrationError": str(e)})
            return
        subs = self._new_scenes_from_beats(beats, scene, "split", 6, {
            "keyframeStatus": "idle", "videoStatus": "idle", "narrationStatus": "generating"})
        self.replace_scene(scene["id"], subs)
        for sub in subs:
            self.stage1_voice_for_scene(sub, depth + 1)

    def stage1_voices(self):
        """StageStoryBeats.handleOneTakeSession."""
        p = self.p
        active = [s for s in p["scenes"] if s["narrationText"].strip()]
        if not active:
            return
        self.log(f"[stage 1] One-Take narration session ({p['voiceName']}), {len(active)} beats")
        for s in p["scenes"]:
            if s["narrationText"].strip():
                s["narrationStatus"] = "generating"
                s.pop("narrationError", None)
        self.save()
        res = P.generate_one_take_story_narration(self.ai, [
            {"id": s["id"], "title": s["title"], "narrationText": s["narrationText"], "musicMood": s.get("musicMood"),
             "pronunciationNotes": s.get("pronunciationNotes")} for s in active],
            p["language"], p["voiceName"], (p.get("pronunciationGuide") or "").strip() or None)
        if not isinstance(res.get("segments"), list) or not res["segments"]:
            raise GeminiError("One-Take narration session returned no voiceover segments. Please try again.")
        measured = {}
        for seg in res["segments"]:
            has_master = bool(seg.get("masterTrackId")) and isinstance(seg.get("masterStartSec"), (int, float)) \
                and isinstance(seg.get("masterEndSec"), (int, float)) and seg["masterEndSec"] > seg["masterStartSec"]
            dur = (P.js_round((seg["masterEndSec"] - seg["masterStartSec"]) * 100) / 100 if has_master
                   else (measure_audio_duration(seg["audioDataUrl"]) or seg["durationSec"]))
            measured[seg["sceneId"]] = {**seg, "durationSec": dur, "hasMaster": has_master}
        masters = {}
        for t in res.get("masterTracks") or []:
            masters[t["id"]] = self.media(t["audioDataUrl"], f"master-{t['id']}")
        if masters:
            p["masterNarrationTracks"] = masters
        else:
            p.pop("masterNarrationTracks", None)
        over = []
        for s in p["scenes"]:
            item = measured.get(s["id"])
            if not item:
                if s.get("narrationStatus") == "generating":
                    s["narrationStatus"] = "ready" if s.get("narrationAudio") else "idle"
                continue
            s.update({"narrationAudio": self.media(item["audioDataUrl"], f"voice-{s['id']}"),
                      "narrationDurationSec": item["durationSec"], "recordedNarrationText": s["narrationText"],
                      "recordedPronunciationGuide": self._guide(s),
                      "durationSec": max(3, min(15, math.ceil(item["durationSec"] + 0.9))),
                      "narrationStatus": "ready"})
            s.pop("narrationError", None)
            for k, v in (("oneTakeTrackId", item.get("masterTrackId") if item["hasMaster"] else None),
                         ("oneTakeStartSec", item.get("masterStartSec") if item["hasMaster"] else None),
                         ("oneTakeEndSec", item.get("masterEndSec") if item["hasMaster"] else None),
                         ("pauseAfterSec", item.get("pauseAfterSec"))):
                if v is None:
                    s.pop(k, None)
                else:
                    s[k] = v
            if item["durationSec"] > MAX_SINGLE_SHOT_VOICE_SEC:
                over.append((dict(s), item["durationSec"]))
        self.save()
        n_one = sum(1 for v in measured.values() if v["hasMaster"])
        self.log(f"[stage 1] {res['chaptersCount']} chapter(s); {n_one}/{len(measured)} beats sliced from the one take; "
                 f"{len(over)} over {MAX_SINGLE_SHOT_VOICE_SEC}s")
        for s, d in over:
            self.stage1_auto_split(s, d, 0)

    # ----------------------------------------------------------------- Stage 2

    def _sheet(self, char: dict, anchor: str | None) -> str | None:
        self.update_character(char["id"], {"referenceSheetStatus": "generating", "referenceSheetError": None})
        try:
            res = P.generate_style_sheet(self.ai, self.p["title"], self.p["styleProfile"], self.p["imageQuality"],
                                         {k: char[k] for k in ("id", "name", "role", "description")}, self.path(anchor))
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_character(char["id"], {"referenceSheetStatus": "error", "referenceSheetError": str(e)})
            self.log(f"  sheet failed for {char['name']}: {e}")
            return None
        rel = self.media(res["imageDataUrl"], f"sheet-{char['id']}")
        self.update_character(char["id"], {"referenceSheetImage": rel, "referenceSheetStatus": "ready",
                                           "referenceSheetError": None})
        self.log(f"  sheet {char['id']}{' (anchored)' if anchor else ''}")
        return rel

    def stage2_cast_sheets(self, only_missing: bool = True):
        """StageStyleBible.handleBatchGenerateCastSheets, or the master sheet when the story has no cast list."""
        chars = self.characters()
        if not chars:
            if not only_missing or not self.p.get("referenceSheetImage"):
                self.log("[stage 2] master reference sheet")
                res = P.generate_style_sheet(self.ai, self.p["title"], self.p["styleProfile"], self.p["imageQuality"])
                self.p["referenceSheetImage"] = self.media(res["imageDataUrl"], "sheet-master")
                self.p["referenceSheetStatus"] = "ready"
                self.save()
            return
        targets = [c for c in chars if not c.get("referenceSheetImage")] if only_missing else chars
        self.log(f"[stage 2] cast sheets: {len(targets)} to draw of {len(chars)}")
        anchor = (next((c.get("referenceSheetImage") for c in chars if c.get("referenceSheetImage")), None)
                  if only_missing else None)
        for c in targets:
            got = self._sheet(c, anchor if anchor and anchor != c.get("referenceSheetImage") else None)
            if got and not anchor:
                anchor = got

    # ----------------------------------------------------------------- Stage 3

    def _ensure_cast_sheets(self, needed: list[str]) -> dict:
        """StageKeyframes.ensureCastSheets."""
        sheets = {c["id"]: c["referenceSheetImage"] for c in self.characters() if c.get("referenceSheetImage")}
        anchor = next(iter(sheets.values()), None)
        for cid in dict.fromkeys(needed):
            if cid in sheets:
                continue
            ch = next((c for c in self.characters() if c["id"] == cid), None)
            if not ch:
                continue
            got = self._sheet(ch, anchor)
            if got:
                sheets[cid] = got
                anchor = anchor or got
        return sheets

    def _prev_shared_cast_keyframe(self, sid: str, tagged: list[str]) -> str | None:
        if not tagged:
            return None
        idx = next(i for i, s in enumerate(self.p["scenes"]) if s["id"] == sid)
        for i in range(idx - 1, -1, -1):
            cand = self.p["scenes"][i]
            if not cand.get("keyframeImage"):
                continue
            if any(x in tagged for x in cand.get("characterIds") or []):
                return cand["keyframeImage"]
        return None

    def _prev_legacy_keyframe(self, sid: str, mode: str) -> str | None:
        idx = next(i for i, s in enumerate(self.p["scenes"]) if s["id"] == sid)
        if idx <= 0:
            return None
        if mode == "style-only":
            prev = self.p["scenes"][idx - 1]
            if prev.get("keyframeImage") and (prev.get("referenceMode") == "style-only"
                                              or prev.get("lastResolvedReferenceMode") == "style-only"):
                return prev["keyframeImage"]
            return None
        for i in range(idx - 1, -1, -1):
            s = self.p["scenes"][i]
            if s.get("keyframeImage") and s.get("referenceMode") != "style-only" \
                    and s.get("lastResolvedReferenceMode") != "style-only":
                return s["keyframeImage"]
        return None

    def keyframe(self, scene: dict, sheets: dict | None = None, prev_override: str | None = None,
                 legacy_ref: str | None = None) -> str | None:
        """StageKeyframes.generateSingleKeyframe (and StageMotionAudio.ensureSceneKeyframe's request)."""
        p = self.p
        self.update_scene(scene["id"], {"keyframeStatus": "generating", "keyframeError": None})
        try:
            if self.characters():
                tagged = scene.get("characterIds") or []
                if sheets is None and tagged:
                    sheets = self._ensure_cast_sheets(tagged)
                refs = []
                for cid in tagged:
                    c = next((c for c in self.characters() if c["id"] == cid), None)
                    if c:
                        refs.append({"id": c["id"], "name": c["name"], "description": c["description"],
                                     "image": self.path((sheets or {}).get(c["id"]) or c.get("referenceSheetImage"))})
                prev = prev_override if prev_override is not None else self._prev_shared_cast_keyframe(scene["id"], tagged)
                res = P.generate_scene_keyframe(self.ai, p["title"], scene["title"], scene["visualPrompt"],
                                                scene["backgroundTone"], p["styleProfile"], p["imageQuality"],
                                                use_cast_mode=True, character_references=refs,
                                                previous_keyframe_image=self.path(prev),
                                                reference_mode="full" if tagged else "style-only")
            else:
                mode = scene.get("referenceMode") if scene.get("referenceMode") in ("full", "style-only") else "auto"
                ref = legacy_ref or self._legacy_reference()
                prev = prev_override if prev_override is not None else self._prev_legacy_keyframe(scene["id"], mode)
                res = P.generate_scene_keyframe(self.ai, p["title"], scene["title"], scene["visualPrompt"],
                                                scene["backgroundTone"], p["styleProfile"], p["imageQuality"],
                                                reference_sheet_image=None if mode == "style-only" else self.path(ref),
                                                previous_keyframe_image=self.path(prev), reference_mode=mode)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"keyframeStatus": "error", "keyframeError": str(e)})
            self.log(f"  keyframe failed for {scene['title']}: {e}")
            return None
        rel = self.media(res["imageDataUrl"], f"keyframe-{scene['id']}")
        self.update_scene(scene["id"], {"keyframeImage": rel, "lastResolvedReferenceMode": res["resolvedReferenceMode"],
                                        "keyframeStatus": "ready", "keyframeError": None})
        self.log(f"  keyframe {scene['index']:>2} [{', '.join(scene.get('characterIds') or []) or 'scenery'}]"
                 f"{' + previous frame' if prev else ''}  {scene['title']}")
        return rel

    def _legacy_reference(self) -> str | None:
        p = self.p
        cover_ok = bool(p.get("isPilot") and not p.get("groundingTrace") and p.get("coverImage"))
        return p.get("referenceSheetImage") or (p.get("coverImage") if cover_ok else None)

    def stage3_keyframes(self, only_missing: bool = True):
        """StageKeyframes.handleBatchGenerate."""
        scenes = list(self.p["scenes"])
        targets = [s for s in scenes if not s.get("keyframeImage")] if only_missing else scenes
        self.log(f"[stage 3] keyframes: {len(targets)} to draw of {len(scenes)}")
        if not targets:
            return
        if self.characters():
            needed = [cid for s in targets for cid in (s.get("characterIds") or [])]
            sheets = self._ensure_cast_sheets(needed)
            for s in scenes:
                if only_missing and s.get("keyframeImage"):
                    continue
                self.keyframe(self.scene(s["id"]), sheets)
            return
        ref = self._legacy_reference()
        if not ref:
            res = P.generate_style_sheet(self.ai, self.p["title"], self.p["styleProfile"], self.p["imageQuality"])
            ref = self.p["referenceSheetImage"] = self.media(res["imageDataUrl"], "sheet-master")
            self.p["referenceSheetStatus"] = "ready"
            self.save()
        last_full = last_style = None
        for s in scenes:
            mode = s.get("referenceMode") if s.get("referenceMode") in ("full", "style-only") else "auto"
            if only_missing and s.get("keyframeImage"):
                if mode == "style-only" or s.get("lastResolvedReferenceMode") == "style-only":
                    last_style = s["keyframeImage"]
                else:
                    last_full, last_style = s["keyframeImage"], None
                continue
            got = self.keyframe(s, prev_override=(last_style if mode == "style-only" else last_full) or "",
                                legacy_ref=ref)
            if got:
                if self.scene(s["id"]).get("lastResolvedReferenceMode") == "style-only":
                    last_style = got
                else:
                    last_full, last_style = got, None

    # ----------------------------------------------------------------- Stage 4

    def _ensure_keyframe(self, scene: dict, prev_override: str | None = None) -> str | None:
        """StageMotionAudio.ensureSceneKeyframe."""
        if scene.get("keyframeImage"):
            return scene["keyframeImage"]
        tagged = scene.get("characterIds") or []
        prev = prev_override
        if not prev:
            if self.characters():
                prev = self._prev_shared_cast_keyframe(scene["id"], tagged)
            else:
                prev = self._prev_legacy_keyframe(scene["id"], scene.get("referenceMode") or "auto")
        sheets = {c["id"]: c.get("referenceSheetImage") for c in self.characters()}
        return self.keyframe(scene, sheets=sheets, prev_override=prev or "")

    def _character_refs(self, scene: dict) -> list[dict]:
        refs = []
        for cid in scene.get("characterIds") or []:
            c = next((c for c in self.characters() if c["id"] == cid), None)
            if c:
                refs.append({"id": c["id"], "name": c["name"], "description": c["description"],
                             "image": self.path(c.get("referenceSheetImage"))})
        return refs

    def render_single_shot_video(self, scene: dict, keyframe: str, measured_voice: float | None):
        """StageMotionAudio.renderSingleShotVideo."""
        p = self.p
        target = compute_target_video_duration_sec({"durationSec": scene.get("durationSec"),
                                                    "narrationDurationSec": measured_voice,
                                                    "narrationText": scene["narrationText"]},
                                                   p.get("videoClipDuration") or "auto", p["language"])
        refs = self._character_refs(scene)
        self.update_scene(scene["id"], {"videoStatus": "generating", "videoError": None})
        self.log(f"  video {scene['index']:>2} {target:>2}s  {scene['title']}")
        try:
            res = P.generate_scene_video(self.ai, self.path(keyframe), scene["motionPrompt"], target, p["styleProfile"],
                                         visual_prompt=scene["visualPrompt"], narration_text=scene["narrationText"],
                                         translation_text=scene.get("translationText"), language=p["language"],
                                         character_references=refs or None)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"videoStatus": "error", "videoError": str(e)})
            self.log(f"    failed: {e}")
            return
        actual = measure_video_duration(res["videoDataUrl"]) or res["durationSec"] or target
        rel = self.media(res["videoDataUrl"], f"video-{scene['id']}")
        self.update_scene(scene["id"], {"videoClipUrl": rel, "videoDurationSec": actual,
                                        "videoRenderedNarrationText": scene["narrationText"],
                                        "videoInteractionId": res.get("interactionId"), "motionMode": "ai-video",
                                        "videoStatus": "ready", "videoError": None})

    def stage4_voice_for_scene(self, scene: dict, also_render_video: bool = False) -> dict:
        """StageMotionAudio.generateVoiceForScene."""
        if not scene["narrationText"].strip():
            return {"split": False, "duration": None}
        guide = self._guide(scene)
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None})
        try:
            res = P.generate_scene_narration(self.ai, scene["narrationText"], self.p["language"], self.p["voiceName"],
                                             scene.get("musicMood"), guide or None)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "error", "narrationError": str(e)})
            return {"split": False, "duration": None}
        duration = measure_audio_duration(res["audioDataUrl"])
        if duration > MAX_SINGLE_SHOT_VOICE_SEC:
            self.stage4_auto_split(scene, duration, also_render_video or bool(scene.get("videoClipUrl")))
            return {"split": True, "duration": duration}
        self.update_scene(scene["id"], {"narrationAudio": self.media(res["audioDataUrl"], f"voice-{scene['id']}"),
                                        "narrationDurationSec": duration, "recordedNarrationText": scene["narrationText"],
                                        "recordedPronunciationGuide": guide, "oneTakeTrackId": None,
                                        "oneTakeStartSec": None, "oneTakeEndSec": None, "narrationStatus": "ready",
                                        "narrationError": None})
        return {"split": False, "duration": duration}

    def stage4_auto_split(self, scene: dict, measured: float, also_render_video: bool, depth: int = 0):
        """StageMotionAudio.autoSplitAndProduceSubBeats."""
        parts = max(2, min(6, math.ceil(measured / 10)))
        self.log(f"  beat {scene['index']} voiceover {measured:.1f}s (>15s) — auto-splitting into {parts} beats")
        try:
            beats = self._split_beats(scene, parts)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"videoError": str(e)})
            return
        subs = self._new_scenes_from_beats(beats, scene, "auto", 8, {
            "keyframeStatus": "generating", "videoStatus": "generating" if also_render_video else "idle",
            "narrationStatus": "generating"})
        self.replace_scene(scene["id"], subs)
        last_kf = None
        for sub in subs:
            guide = self._guide(sub)
            voice_sec = None
            try:
                res = P.generate_scene_narration(self.ai, sub["narrationText"], self.p["language"], self.p["voiceName"],
                                                 sub.get("musicMood"), guide or None)
                voice_sec = measure_audio_duration(res["audioDataUrl"])
                self.update_scene(sub["id"], {"narrationAudio": self.media(res["audioDataUrl"], f"voice-{sub['id']}"),
                                              "narrationDurationSec": voice_sec, "recordedNarrationText": sub["narrationText"],
                                              "recordedPronunciationGuide": guide, "narrationStatus": "ready"})
                if voice_sec > MAX_SINGLE_SHOT_VOICE_SEC and depth < 1:
                    self.stage4_auto_split(self.scene(sub["id"]), voice_sec, also_render_video, depth + 1)
                    continue
            except Exception as e:
                if isinstance(e, StopRun):
                    raise
                self.update_scene(sub["id"], {"narrationStatus": "error", "narrationError": str(e)})
            kf = self._ensure_keyframe(self.scene(sub["id"]), last_kf)
            if kf and sub.get("referenceMode") != "style-only":
                last_kf = kf
            if also_render_video and kf:
                self.render_single_shot_video(self.scene(sub["id"]), kf, voice_sec)
            elif also_render_video:
                self.update_scene(sub["id"], {"videoStatus": "error",
                                              "videoError": "Keyframe illustration failed before video render."})

    def render_video_for_scene(self, scene: dict):
        """StageMotionAudio.renderVideoForScene."""
        measured = scene.get("narrationDurationSec")
        needs_voice = ((self.p.get("videoClipDuration") or "auto") == "auto" and scene["narrationText"].strip()
                       and (not scene.get("narrationAudio") or not scene.get("narrationDurationSec")
                            or (scene.get("recordedNarrationText") is not None
                                and scene["recordedNarrationText"] != scene["narrationText"])))
        if needs_voice:
            r = self.stage4_voice_for_scene(scene, True)
            if r["split"]:
                return
            if r["duration"] is not None:
                measured = r["duration"]
        elif measured and measured > MAX_SINGLE_SHOT_VOICE_SEC:
            self.stage4_auto_split(scene, measured, True)
            return
        kf = self._ensure_keyframe(self.scene(scene["id"]))
        if not kf:
            return
        self.render_single_shot_video(self.scene(scene["id"]), kf, measured)

    def stage4_videos(self, only_stale: bool = True):
        """StageMotionAudio.handleBatchVideos; Auto Produce re-renders clips whose narration changed since (or all of
        them in a fresh rebuild)."""
        targets = [dict(s) for s in self.p["scenes"] if not only_stale or not is_scene_video_fresh(s)]
        est = sum(compute_target_video_duration_sec(s, self.p.get("videoClipDuration") or "auto", self.p["language"])
                  for s in targets)
        self.log(f"[stage 4] AI clips: {len(targets)} to render, about {est}s of video (~${est * 0.0695:.2f})")
        for s in targets:
            if self.scene(s["id"]) is None:
                continue
            self.render_video_for_scene(s)

    # ----------------------------------------------------------------- Stage 5

    def stage5_music(self, only_missing: bool = True):
        """StageScreeningRoom.handleBatchComposeMoodCues."""
        moods = get_active_project_moods(self.p)
        targets = [m for m in moods if not get_mood_cue_track(self.p, m).get("audio")] if only_missing else moods
        self.log(f"[stage 5] mood cues: {', '.join(targets) or 'none missing'}")
        for mood in targets:
            track = get_mood_cue_track(self.p, mood)
            if not track["prompt"].strip():
                continue
            try:
                res = P.generate_acoustic_music(self.ai, track["prompt"], mood)
            except Exception as e:
                if isinstance(e, StopRun):
                    raise
                self._cue(mood, {"status": "error", "error": str(e)})
                self.log(f"  cue {mood} failed: {e}")
                if isinstance(e, GeminiError) and "budget" in str(e):
                    raise
                continue
            self._cue(mood, {"audio": self.media(res["audioDataUrl"], f"music-{mood}"), "status": "ready", "error": None})
            self.log(f"  cue {mood}")

    def _cue(self, mood: str, patch: dict):
        """StageScreeningRoom.updateMoodCue."""
        cues = self.p.setdefault("musicCues", {})
        track = get_mood_cue_track(self.p, mood)
        nxt = {**(cues.get(mood) or {"prompt": track["prompt"], "status": "idle"}), **patch}
        nxt = {k: v for k, v in nxt.items() if v is not None}
        cues[mood] = nxt
        if mood == "heroic-warm" and patch.get("audio"):
            self.p["musicAudio"] = patch["audio"]
            self.p["musicStatus"] = "ready"
            self.p.pop("musicError", None)
        self.save()


STAGES = ("storyboard", "voices", "sheets", "keyframes", "videos", "music")
MODES = ("smart-complete", "fresh-rebuild")  # Auto Produce: "Complete Missing Steps" / "Fresh rebuild"


def is_placeholder_custom_storyboard(p: dict) -> bool:
    sc = p["scenes"]
    return (not p.get("isPilot") and len(sc) == 1 and sc[0].get("title") == "Opening Scene"
            and not sc[0].get("narrationAudio") and not sc[0].get("keyframeImage"))


def is_scene_voice_fresh(p: dict, s: dict) -> bool:
    """autoPipelineRunner.isSceneVoiceFresh."""
    if not s.get("narrationAudio"):
        return False
    if not s.get("narrationDurationSec") or s["narrationDurationSec"] > MAX_SINGLE_SHOT_VOICE_SEC:
        return False
    if s.get("recordedNarrationText") is not None and s["recordedNarrationText"] != s["narrationText"]:
        return False
    guide = normalize_pronunciation_guide(p.get("pronunciationGuide"), s.get("pronunciationNotes"))
    return not is_scene_pronunciation_outdated(s["narrationText"], True, s.get("recordedPronunciationGuide"), guide)


def is_scene_video_fresh(s: dict) -> bool:
    """autoPipelineRunner.isSceneVideoFresh."""
    if not s.get("videoClipUrl"):
        return False
    return s.get("videoRenderedNarrationText") is None or s["videoRenderedNarrationText"] == s["narrationText"]


def run(studio: Studio, stages=STAGES, mode: str = "smart-complete"):
    """Paperwing's Auto Produce, src/utils/autoPipelineRunner.ts @ 32bc637.

    mode "smart-complete" ("Complete Missing Steps") keeps every finished asset whose inputs are unchanged;
    "fresh-rebuild" ("Fresh rebuild") re-runs the Director on the manuscript, even for a pilot, and redraws, re-voices,
    re-animates and re-scores everything."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    fresh = mode == "fresh-rebuild"
    p = studio.p
    if p.get("useSearchGrounding") is None:  # resolveAutoParameters: grounding on unless the project says otherwise
        p["useSearchGrounding"] = True
        studio.save()
    if "storyboard" in stages:
        if fresh or not p["scenes"] or is_placeholder_custom_storyboard(p):
            if not (p.get("sourceText") or "").strip():
                raise P.GeminiError("Source Story Manuscript is empty. Paste a story first.")
            studio.stage1_storyboard(auto_mode=mode)
            p = studio.p
            if fresh:  # a resumed run (manifest re-run) continues with "Complete Missing Steps"
                p["autoProduce"] = {"mode": mode, "storyboardAt": now_ms()}
                studio.save()
        elif not p.get("characters"):
            studio.stage1_extract_cast()
    if "voices" in stages:
        active = [s for s in p["scenes"] if (s.get("narrationText") or "").strip()]
        if active and (fresh or not all(is_scene_voice_fresh(p, s) for s in active)):
            studio.stage1_voices()
    if "sheets" in stages:
        studio.stage2_cast_sheets(only_missing=not fresh)
    if "keyframes" in stages:
        studio.stage3_keyframes(only_missing=not fresh)
    if "videos" in stages:
        studio.stage4_videos(only_stale=not fresh)
    if "music" in stages:
        studio.stage5_music(only_missing=not fresh)
    studio.log(f"[done] spent ${studio.ai.ledger.total:.2f}")
