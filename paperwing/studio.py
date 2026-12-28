"""The studio: Paperwing's five stages, as its stage buttons run them and as Auto Produce runs them.

The stage buttons (each method ports a component handler):
  stage1_storyboard   StageStoryBeats.handleGenerateStoryboard        ("Generate Storyboard")
  stage1_voices       StageStoryBeats.handleOneTakeSession             ("Record One-Take Session", with auto-split)
  stage2_cast_sheets  StageStyleBible.handleBatchGenerateCastSheets   ("Generate missing cast sheets")
  stage3_keyframes    StageKeyframes.handleBatchGenerate(onlyMissing)  ("Generate Missing")
  stage4_videos       StageMotionAudio.handleBatchVideos              ("Render all AI clips")
  stage5_music        StageScreeningRoom.handleBatchComposeMoodCues    ("Compose missing mood cues")
  switch_audio_locale, record_one_take_dub   AudioLocaleSwitcher ("English" / "中文", "Record One-Take dub")
Auto Produce (`run`, src/utils/autoPipelineRunner.ts) has its own versions of steps 2-6 (auto_narration,
auto_cast_sheets, auto_keyframes, auto_clips, auto_music): they differ from the buttons in what they retry, split,
draw on the side and tolerate, so they are kept apart. The film is exported by cinema.export_story_film
(Stage 5 "Export Story Film").

The project lives in <out>/project.json with Paperwing's StoryProject fields; images, audio and video are files under
<out>/media/ (Paperwing keeps them as data URLs in IndexedDB). Every update is saved at once, so a run that stops
part-way picks up where it left off, as Paperwing's "Generate Missing" buttons do.

`run(..., parallel=N)` (off by default; a deviation from Paperwing's orchestration, never from its requests) runs
independent paid steps at the same time: the sheets after the first, each beat's clip as soon as its keyframe is drawn,
and the mood cues alongside the keyframes. Every project change, media write, save and log line holds `Studio.lock`.
"""
from __future__ import annotations

import contextlib
import copy
import json
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import house_look as H
from . import pipeline as P
from .genai import Client, GeminiError, StopRun
from .locales import get_project_audio_locale, is_locale_recorded, sanitize_archive_segment, set_locale_script, \
    snapshot_current_audio_locale, switch_project_audio_locale
from .measure import compute_target_video_duration_sec, measure_audio_duration, measure_video_duration, shot_padding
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
        "subtitle": "Custom story pipeline", "language": language, "activeAudioLocale": language,
        "archiveRef": {"series": "custom", "project": sanitize_archive_segment(slug, "custom-story"), "autoSave": False},
        "castLocked": False, "isPilot": False, "coverImage": "",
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
            "musicMood": "heroic-warm", "referenceMode": "auto", "durationSec": 6, "keyframeStatus": "idle",
            "videoStatus": "idle",
            "motionMode": "cutout-2d", "narrationStatus": "idle",
        }],
    }


def _js_int(x):
    """A JS number that is whole prints without a decimal point; keep it an int in project.json."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def _tone(v) -> str:
    return v if v in ("moonlit-indigo", "warm-dusk") else "daylight-paper"


def media_stem(name: str) -> str:
    """The file name (without extension) Studio.media writes `name` to."""
    return re.sub(r'[^A-Za-z0-9._-]+', '-', name)


class Studio:
    def __init__(self, project: dict, out_dir: str, ai: Client, log=print):
        self.p = project
        self.out = out_dir
        self.ai = ai
        # the run's other picture or clip model, clip options or takes (a choices.Choices, from the manifest; all
        # deviations): None, Paperwing's models and requests
        self.choices = None
        # which Paperwing's requests to send (manifest's "paperwing"): 32bc637, or b6556b2, the Nov 30 code AI Studio's
        # Kuafu was made with (its storyboard, narration style and chapters, keyframe wording and clip length)
        self.paperwing = P.PAPERWING
        # how many beats a storyboard this run makes is asked for (manifest's "beats", a deviation): None, Paperwing's
        # "5 to 8"; a number from P.BEATS_RANGE; or "story", the whole manuscript (P.story_beats)
        self.beats = None
        # characters whose design the run fixes (manifest's "locked_cast", a deviation): None, Paperwing's cast. Else a
        # list of {"id", "name", "role" (None: not given), "description", "sheet_from" (None, or the saved version
        # whose sheet of this character the film uses, as the manifest names it), "from" (that version, resolved:
        # "films/pw_houyi@3"; None until fetched), "file" (the fetched sheet, a path; None until fetched)}
        self.locked_cast = None
        # the house look for people the run gives the film (manifest's "house_look", a deviation): None, the film's own
        # (none, or what an earlier run saved); a name of house_look.NAMES, or house_look.OFF to take it away.
        # put_house_look sets it at the start of the run and again after a storyboard the run makes
        self.house_look = None
        # one lock for every change to the project, media write, save and log line, so steps running at the same time
        # (run's `parallel`) never save a half-changed project or interleave a line; re-entrant, as updates save
        self.lock = threading.RLock()

        def locked_log(*args, **kwargs):
            with self.lock:
                log(*args, **kwargs)
        self.log = locked_log
        os.makedirs(os.path.join(out_dir, "media"), exist_ok=True)
        self.save()

    # ----------------------------------------------------------------- persistence

    @classmethod
    def open(cls, out_dir: str, ai: Client, log=print) -> "Studio":
        with open(os.path.join(out_dir, "project.json"), encoding="utf-8") as f:
            return cls(json.load(f), out_dir, ai, log)

    def save(self):
        with self.lock:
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
        rel = f"media/{media_stem(name)}{ext}"
        with self.lock, open(os.path.join(self.out, rel), "wb") as f:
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

    def data_url(self, rel: str | None) -> str | None:
        """The image as a data URL, as Paperwing holds it: a batch that reads a sheet or keyframe it captured before
        the batch began keeps those bytes even if the file is redrawn meanwhile."""
        data = P.resolve_image_to_inline_data(self.path(rel))
        return f"data:{data['mimeType']};base64,{data['data']}" if data else None

    def audio_name(self, base: str) -> str:
        """Media name for narration. Once a project has audio locales, every new take carries its locale
        (voice-<scene>-en), so recording one locale never overwrites another's files."""
        if self.p.get("audioLocales"):
            return f"{base}-{get_project_audio_locale(self.p)}"
        return base

    def scene(self, sid: str) -> dict | None:
        return next((s for s in self.p["scenes"] if s["id"] == sid), None)

    def update_scene(self, sid: str, patch: dict):
        with self.lock:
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
        with self.lock:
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

    def update_character(self, cid: str, patch: dict, mirror: bool = True):
        with self.lock:
            for c in self.characters():
                if c["id"] == cid:
                    for k, v in patch.items():
                        if v is None:
                            c.pop(k, None)
                        else:
                            c[k] = v
            # the stage buttons (StageStyleBible.updateCharacter, StageKeyframes.updateCharacterSheet) mirror the first
            # ready sheet as the project reference sheet on every update; Auto Produce only when a sheet lands
            first = next((c.get("referenceSheetImage") for c in self.characters() if c.get("referenceSheetImage")),
                         None)
            if first and mirror:
                self.p["referenceSheetImage"] = first
                self.p["referenceSheetStatus"] = "ready"
            self.save()

    # ----------------------------------------------------------------- Stage 1

    def stage1_storyboard(self, auto_mode: str | None = None):
        """StageStoryBeats.handleGenerateStoryboard ("Generate Storyboard"), or, with auto_mode, Auto Produce's
        storyboard step (autoPipelineRunner.ts): "smart-complete" keeps sheets and music whose inputs are unchanged,
        "fresh-rebuild" redraws everything. Auto Produce never sends the locked cast; the button does when
        the project's cast is locked.

        With `locked_cast` (a manifest's, a deviation) the request carries those characters as Paperwing's locked cast,
        in either mode; the project is then built as without a lock (the Director's bible, notes, palette and the rest
        of the cast), each locked character given exactly its name, role and description (`_pin_cast`), and one whose
        sheet comes from another film given that sheet (`put_locked_sheets`)."""
        p = self.p
        fresh = auto_mode == "fresh-rebuild"
        lock = auto_mode is None and bool(p.get("castLocked") and p.get("characters")) and self.paperwing != P.NOV30
        pinned = list(self.locked_cast or []) if self.paperwing != P.NOV30 else []  # b6556b2 had no locked cast
        beats = P.story_beats(p["sourceText"], p["language"]) if self.beats == "story" else self.beats
        self.log(f"[stage 1] storyboard for {p['title']} ({p['nativeTitle']})"
                 + (f", {auto_mode}" if auto_mode else "") + (", cast locked" if lock else "")
                 + (f", locked cast {', '.join(c['id'] for c in pinned)}" if pinned else "")
                 + (f", about {beats} beats" + (" (the whole manuscript)" if self.beats == "story" else "")
                    if beats else ""))
        result = P.generate_storyboard(
            self.ai, p["title"], p["nativeTitle"], p["language"], p["sourceText"],
            bool(p.get("useSearchGrounding")),  # StageStoryBeats: Boolean(project.useSearchGrounding); run() resolves
            # an unset value to True first, as resolveAutoParameters does
            preserve_locked_cast=lock or bool(pinned),
            locked_characters=[{"id": c["id"], "name": c["name"], "role": c.get("role") or "",
                                "description": c["description"]} for c in pinned] if pinned else
            [{k: c.get(k) for k in ("id", "name", "role", "description")}
             for c in p.get("characters") or []] if lock else None, paperwing=self.paperwing,
            **({"beats": beats} if beats else {}))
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
        keep_locked = lock and not pinned  # a manifest's locked cast is built as a new film's cast, not kept verbatim
        cast_in = self._pin_cast(result.get("characters"), pinned, scenes) if pinned else result.get("characters")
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
        elif isinstance(cast_in, list) and cast_in:
            chars = []
            for c in cast_in:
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
        if pinned:  # the locked characters' sheets from other films, in place of whatever the rebuild kept
            self.put_locked_sheets(replace=True)
        self.put_house_look()  # the run's house look over the Director's new styleProfile (unset: the film's own)
        self.save()
        self.log(f"[stage 1] {len(scenes)} beats, {len(chars or [])} characters: "
                 f"{', '.join(c['id'] for c in chars or [])}")

    def put_house_look(self) -> bool:
        """Give the film the run's house look for people (`house_look`, a manifest's, a deviation), in its
        styleProfile, where every picture request's style block reads it (pipeline.house_look_line); OFF takes it
        away. Unset, the film keeps what it has. -> whether the project changed (the caller saves it)."""
        if self.house_look is None:
            return False
        with self.lock:
            style = dict(self.p.get("styleProfile") or {})
            if not H.put(style, self.house_look):
                return False
            self.p["styleProfile"] = style
        return True

    def _pin_cast(self, cast, pinned: list[dict], scenes: list[dict]) -> list[dict]:
        """The Director's characters with each locked one exactly as the manifest gives it (name, description, and role
        when given), for a storyboard sent with `locked_cast`: one the Director gave another id under the same name
        takes the locked id (in the beats' characterIds too), and one it left out is added at the end. The
        storyboard's raw answer (`storyboardRaw`) keeps what the Director returned."""
        cast = [dict(c) for c in cast if isinstance(c, dict)] if isinstance(cast, list) else []
        locked_ids = {e["id"] for e in pinned}
        notes = []
        for e in pinned:
            c = next((c for c in cast if c.get("id") == e["id"]), None)
            how = "as the Director gave it"
            if c is None:
                c = next((c for c in cast if c.get("id") not in locked_ids
                          and str(c.get("name") or "").strip() == e["name"].strip()), None)
                if c is not None:  # the same character under another id: its beats are tagged with that id
                    old, c["id"] = c.get("id"), e["id"]
                    for s in scenes:
                        if isinstance(s.get("characterIds"), list):
                            s["characterIds"] = [e["id"] if x == old else x for x in s["characterIds"]]
                    how = f"the Director's {old!r} renamed"
                else:
                    c = {"id": e["id"], "name": e["name"], "role": e.get("role") or "", "description": e["description"]}
                    cast.append(c)
                    how = "added: the Director left it out"
            elif (c.get("name"), c.get("description")) != (e["name"], e["description"]) or \
                    (e.get("role") is not None and c.get("role") != e["role"]):
                how = "its name, role and description put back"
            c["name"], c["description"] = e["name"], e["description"]
            if e.get("role") is not None:
                c["role"] = e["role"]
            c.setdefault("role", "")
            tagged = sum(1 for s in scenes if e["id"] in (s.get("characterIds") or []))
            notes.append(f"{e['id']} ({how}; in {tagged} beat{'' if tagged == 1 else 's'})")
        self.log(f"[stage 1] locked cast: {', '.join(notes)}")
        return cast

    def put_locked_sheets(self, replace: bool = False) -> list[str]:
        """Give each locked character whose sheet comes from another film (a manifest's `locked_cast` with
        "sheet_from") that sheet: the fetched file copied into this film's media, ready, and `referenceSheetFrom`
        naming the version it came from. With `replace` (a new storyboard), whatever sheet it had; else only one that
        has none (the sheets remade, a run that stopped). The first ready sheet becomes the project's reference sheet,
        as when Auto Produce's sheet lands. -> the ids given one."""
        got = []
        with self.lock:
            for e in self.locked_cast or []:
                if not e.get("sheet_from"):
                    continue
                c = next((c for c in self.characters() if c.get("id") == e["id"]), None)
                if c is None or (c.get("referenceSheetImage") and not replace):
                    continue
                if not (e.get("file") and e.get("from")):
                    raise ValueError(f"locked cast: the sheet of {e['id']} from {e['sheet_from']} has not been fetched")
                area, _, rest = e["from"].partition("/")
                film, _, version = rest.partition("@")
                stem = media_stem(f"sheet-{e['id']}-{area}-{film}-v{version}")
                rel = f"media/{stem}{os.path.splitext(e['file'])[1] or '.png'}"
                dst = os.path.join(self.out, rel)
                with open(e["file"], "rb") as f:
                    data = f.read()
                there = None
                if os.path.isfile(dst):
                    with open(dst, "rb") as f:
                        there = f.read()
                if there != data:
                    with open(dst, "wb") as f:
                        f.write(data)
                c.pop("referenceSheetError", None)
                c.update({"referenceSheetImage": rel, "referenceSheetStatus": "ready", "referenceSheetFrom": e["from"]})
                got.append(e["id"])
                self.log(f"  sheet {e['id']} copied from {e['from']}")
            if got:
                self.p["referenceSheetImage"] = next(c["referenceSheetImage"] for c in self.characters()
                                                     if c.get("referenceSheetImage"))
                self.p["referenceSheetStatus"] = "ready"
                self.save()
        return got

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

    def _sub_scenes(self, beats: list[dict], scene: dict, rule: str, also_render_video: bool = False) -> list[dict]:
        """The sub-beats that replace an over-long beat. Paperwing builds them three slightly different ways:
          "auto"        Auto Produce (autoPipelineRunner.ts:862-885): missing tone and reference mode fall back to the
                        parent beat's, the mood is `b.musicMood ?? parent's`, length `Number(b.durationSec) || 6`;
          "story-beats" StageStoryBeats.autoSplitOverLengthVoiceBeat (376-401) and
          "motion"      StageMotionAudio.autoSplitAndProduceSubBeats (326-353): tone falls back to daylight-paper,
                        reference mode to auto, the mood is `b.musicMood || parent's`, length `|| 8`."""
        stamp = now_ms()
        auto = rule == "auto"
        out = []
        for i, b in enumerate(beats):
            dur = P._js_number(b.get("durationSec"))
            dur = dur if dur == dur and dur else (6 if auto else 8)  # Number(...) || default
            tone = b.get("backgroundTone")
            if tone not in ("moonlit-indigo", "warm-dusk"):
                tone = scene.get("backgroundTone") if auto else "daylight-paper"
            mode = b.get("referenceMode")
            if mode not in ("full", "style-only"):
                mode = (scene.get("referenceMode") or "auto") if auto else "auto"
            mood = (b.get("musicMood") if b.get("musicMood") is not None else scene.get("musicMood")) if auto \
                else (b.get("musicMood") or scene.get("musicMood"))
            ids = b.get("characterIds") if isinstance(b.get("characterIds"), list) else scene.get("characterIds")
            s = {"id": f"{self.p['id']}-{'auto' if rule == 'motion' else 'split'}-{stamp}-{i + 1}",
                 "index": 0 if auto else scene["index"] + i, "title": b.get("title"),
                 "narrationText": b.get("narrationText"), "translationText": b.get("translationText") or "",
                 "visualPrompt": b.get("visualPrompt"), "motionPrompt": b.get("motionPrompt"),
                 "backgroundTone": tone, "musicMood": normalize_scene_music_mood(mood), "characterIds": ids,
                 "referenceMode": mode, "durationSec": _js_int(max(3, min(15, dur))),
                 "keyframeStatus": "generating" if rule == "motion" else "idle",
                 "videoStatus": "generating" if rule == "motion" and also_render_video else "idle",
                 "motionMode": "cutout-2d", "narrationStatus": "generating"}
            out.append({k: v for k, v in s.items() if v is not None})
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
                                             scene.get("musicMood"), guide or None, self.paperwing)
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
        rel = self.media(res["audioDataUrl"], self.audio_name(f"voice-{scene['id']}"))
        self.update_scene(scene["id"], {
            "narrationAudio": rel, "narrationDurationSec": duration, "recordedNarrationText": scene["narrationText"],
            "recordedPronunciationGuide": guide, "oneTakeTrackId": None, "oneTakeStartSec": None, "oneTakeEndSec": None,
            "durationSec": max(3, min(15, math.ceil(duration + shot_padding(self.paperwing)))), "narrationStatus": "ready", "narrationError": None})
        self.log(f"  voice {scene['index']:>2} {duration:5.1f}s  {scene['title']}")

    def stage1_auto_split(self, scene: dict, measured: float, depth: int = 0):
        """StageStoryBeats.autoSplitOverLengthVoiceBeat: a failed or empty split marks the beat as an error."""
        parts = max(2, min(6, math.ceil(measured / 10)))
        self.log(f"  beat {scene['index']} recorded {measured:.1f}s (>15s limit) — auto-splitting into {parts} beats")
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None})
        try:
            beats = self._split_beats(scene, parts)
            if not isinstance(beats, list) or not beats:
                raise P.GeminiError("Beat split returned no sub-beats. Please try again.")
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "error", "narrationError": str(e)})
            return
        subs = self._sub_scenes(beats, scene, "story-beats")
        self.replace_scene(scene["id"], subs)
        for sub in subs:
            self.stage1_voice_for_scene(sub, depth + 1)

    def _one_take(self, active: list[dict]) -> list[tuple[dict, float]]:
        """The One-Take session and its write-back, as StageStoryBeats.handleOneTakeSession (536-683) and Auto
        Produce's narration step (autoPipelineRunner.ts:706-815) both do it; -> the beats still over 13.8 s."""
        p = self.p
        self.log(f"[stage 1] One-Take narration session ({p['voiceName']}), {len(active)} beats")
        for s in p["scenes"]:
            if s["narrationText"].strip():
                s["narrationStatus"] = "generating"
                s.pop("narrationError", None)
        self.save()
        res = P.generate_one_take_story_narration(self.ai, [
            {"id": s["id"], "title": s["title"], "narrationText": s["narrationText"], "musicMood": s.get("musicMood"),
             "pronunciationNotes": s.get("pronunciationNotes")} for s in active],
            p["language"], p["voiceName"], (p.get("pronunciationGuide") or "").strip() or None,
            paperwing=self.paperwing)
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
            if t.get("id") and t.get("audioDataUrl"):
                masters[t["id"]] = self.media(t["audioDataUrl"], self.audio_name(f"master-{t['id']}"))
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
            s.update({"narrationAudio": self.media(item["audioDataUrl"], self.audio_name(f"voice-{s['id']}")),
                      "narrationDurationSec": item["durationSec"], "recordedNarrationText": s["narrationText"],
                      "recordedPronunciationGuide": self._guide(s),
                      "durationSec": max(3, min(15, math.ceil(item["durationSec"] + shot_padding(self.paperwing)))),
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
        return over

    def stage1_voices(self):
        """StageStoryBeats.handleOneTakeSession ("Record One-Take Session"). A failed session puts the beats back as
        they were (and is raised here, where Paperwing shows it); a failed split marks only that beat."""
        active = [s for s in self.p["scenes"] if s["narrationText"].strip()]
        if not active:
            return
        try:
            over = self._one_take(active)
        except BaseException:
            for s in self.p["scenes"]:
                if s.get("narrationStatus") == "generating":
                    s["narrationStatus"] = "ready" if s.get("narrationAudio") else "idle"
            self.save()
            raise
        for s, d in over:
            self.stage1_auto_split(s, d, 0)

    # ----------------------------------------------------------------- Auto Produce (autoPipelineRunner.ts)

    def auto_narration(self, fresh: bool):
        """Step 2: One-Take voiceover, then every beat over 13.8 s split and re-voiced (autoPipelineRunner.ts:686-969).
        Nothing here is caught: a failed session, split or sub-beat voice ends the run, as it ends Paperwing's."""
        p = self.p
        active = [s for s in p["scenes"] if (s.get("narrationText") or "").strip()]
        if not active:
            self.log("[stage 1] no narration text found")
            return
        if not fresh and all(is_scene_voice_fresh(p, s) for s in active):
            self.log(f"[stage 1] all {len(active)} voiceovers already locked")
            return
        for s, d in self._one_take(active):
            self._auto_split_over_length_beat(s, d, 0)

    def _auto_split_over_length_beat(self, scene: dict, measured: float, depth: int = 0):
        """splitOverLengthBeat (autoPipelineRunner.ts:817-948)."""
        p = self.p
        parts = max(2, min(6, math.ceil(measured / 10)))
        self.log(f"  beat \"{scene['title']}\" measured {measured:.1f}s — auto-splitting into {parts} shots")
        beats = self._split_beats(scene, parts)
        if not isinstance(beats, list) or not beats:
            return  # the long beat stays as recorded
        subs = self._sub_scenes(beats, scene, "auto")
        self.replace_scene(scene["id"], subs)
        for sub in subs:
            guide = self._guide(sub)
            res = P.generate_scene_narration(self.ai, sub["narrationText"], p["language"], p["voiceName"],
                                             sub.get("musicMood"), guide or None, self.paperwing)
            d = measure_audio_duration(res["audioDataUrl"])
            self.update_scene(sub["id"], {
                "narrationAudio": self.media(res["audioDataUrl"], self.audio_name(f"voice-{sub['id']}")),
                "narrationDurationSec": d, "recordedNarrationText": sub["narrationText"],
                "recordedPronunciationGuide": guide, "oneTakeTrackId": None, "oneTakeStartSec": None,
                "oneTakeEndSec": None, "durationSec": max(3, min(15, math.ceil(d + 1.0))), "narrationStatus": "ready",
                "narrationError": None})
            self.log(f"  voice {sub['title']}: {d:.1f}s")
            if d > MAX_SINGLE_SHOT_VOICE_SEC and depth < 2:
                updated = self.scene(sub["id"])
                if updated:
                    self._auto_split_over_length_beat(dict(updated), d, depth + 1)

    def auto_cast_sheets(self, fresh: bool, parallel: int = 1):
        """Step 3 (autoPipelineRunner.ts:976-1152): the missing sheets (all of them in a fresh rebuild), each anchored
        on the first ready sheet's paper craft (in a fresh rebuild, the first sheet drawn now); with no cast, the one
        project sheet. A failed sheet is marked and the run goes on.

        With `parallel` > 1 (run's option), the sheets are drawn one at a time only until one is drawn (it is the
        anchor the one-at-a-time loop would pick, and it never changes after); the rest, which all send that same
        anchor, are drawn at once, `parallel` at most, and all of them finish before this returns."""
        p = self.p
        chars = copy.deepcopy(self.characters())
        if chars:
            targets = chars if fresh else [c for c in chars if not c.get("referenceSheetImage")]
            # a locked character's sheet from another film (a manifest's locked_cast "sheet_from", a deviation) is never
            # drawn, also in a fresh rebuild, where it is the anchor, as the first sheet drawn would be
            kept = {e["id"] for e in self.locked_cast or [] if e.get("sheet_from")} & \
                {c["id"] for c in chars if c.get("referenceSheetImage")}
            if kept:
                targets = [c for c in targets if c["id"] not in kept]
            self.log(f"[stage 2] cast sheets: {len(targets)} to draw of {len(chars)}"
                     + (f" ({', '.join(sorted(kept))} from another film)" if kept else ""))
            anchor = None if fresh else next((c["referenceSheetImage"] for c in chars if c.get("referenceSheetImage")),
                                             None)
            if kept and fresh:
                anchor = next(c["referenceSheetImage"] for c in chars if c["id"] in kept)
            if parallel > 1 and len(targets) > 1 and _own_files([f"sheet-{c['id']}" for c in targets], [anchor]):
                rest = list(targets)
                while rest and not anchor:  # one at a time until a sheet is drawn: it anchors the rest
                    anchor = self._sheet(rest.pop(0), None, mirror=False)
                steps = _Steps(self, parallel)
                for c in rest:
                    steps.submit(self._sheet, c, anchor, mirror=False)
                steps.close()
                return
            for c in targets:
                got = self._sheet(c, anchor, mirror=False)
                if got and not anchor:
                    anchor = got
            return
        if not fresh and p.get("referenceSheetImage"):
            return
        self._legacy_sheet()

    def keyframe_targets(self, fresh: bool) -> list[dict]:
        """The beats Auto Produce's keyframe step draws: every beat without a keyframe (all in a fresh rebuild)."""
        p = self.p
        return list(p["scenes"]) if fresh else [s for s in p["scenes"] if not s.get("keyframeImage")]

    def auto_keyframes(self, fresh: bool, drawn=None, should_stop=None):
        """Step 4 (autoPipelineRunner.ts:1159-1337): every beat without a keyframe (all in a fresh rebuild), from the
        cast as it stands, without drawing any sheet: a character whose sheet failed is described in words only.
        For run's `parallel`: `drawn(scene_id)` is called once each beat's keyframe step is over (drawn or failed),
        and `should_stop()` true stops the loop before the next keyframe."""
        p = self.p
        targets = self.keyframe_targets(fresh)
        self.log(f"[stage 3] keyframes: {len(targets)} to draw of {len(p['scenes'])}")
        if not targets:
            return
        chars = copy.deepcopy(self.characters())
        cover_ok = bool(p.get("isPilot") and not p.get("groundingTrace") and p.get("coverImage"))
        legacy_ref = p.get("referenceSheetImage") or (p.get("coverImage") if cover_ok else None)
        for t in targets:
            if should_stop is not None and should_stop():
                break
            scene = self.scene(t["id"]) or t
            prev = self._previous_keyframe(p["scenes"], scene, bool(chars))
            tagged = scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else []
            self._draw_keyframe(scene, cast=bool(chars), refs=self._refs(tagged, chars), prev=prev,
                                legacy_ref=legacy_ref, cover=True)
            if drawn is not None:
                drawn(scene["id"])

    def auto_clips(self, fresh: bool):
        """Step 5 (autoPipelineRunner.ts:1344-1481): one clip request per beat that has a keyframe and no current clip
        (all of them in a fresh rebuild), in 'auto' length. It never voices, splits or draws."""
        p = self.p
        animatable = [s for s in p["scenes"] if s.get("keyframeImage")]
        targets = animatable if fresh else [s for s in animatable if not is_scene_video_fresh(s)]
        est = sum(compute_target_video_duration_sec(s, "auto", p["language"], self.paperwing) for s in targets)
        self.log(f"[stage 4] AI clips: {len(targets)} to render, about {est}s of video (~${est * 0.0695:.2f})"
                 + ("" if animatable else "; no keyframes available to animate"))
        chars = copy.deepcopy(self.characters())
        for t in targets:
            scene = self.scene(t["id"]) or t
            if not scene.get("keyframeImage"):
                continue
            self.render_single_shot_video(scene, scene["keyframeImage"], scene.get("narrationDurationSec"),
                                          duration_mode="auto", characters=chars)

    def auto_music(self, fresh: bool, should_stop=None):
        """Step 6 (autoPipelineRunner.ts:1488-1588): a cue per active mood without one (all in a fresh rebuild). A
        new cue becomes the project's musicAudio when it is heroic-warm or there is none yet. For run's `parallel`,
        `should_stop()` true stops the loop before the next cue."""
        p = self.p
        with self.lock:
            moods = get_active_project_moods(p)
            targets = moods if fresh else [m for m in moods if not get_mood_cue_track(p, m).get("audio")]
        self.log(f"[stage 5] mood cues: {', '.join(targets) or 'none missing'}")
        for mood in targets:
            if should_stop is not None and should_stop():
                break
            with self.lock:
                track = get_mood_cue_track(p, mood)
                if mood == "heroic-warm":
                    p["musicStatus"] = "generating"
                cues = p.setdefault("musicCues", {})
                cues[mood] = _defined({**get_mood_cue_track(p, mood), "status": "generating", "error": None})
                self.save()
            try:
                res = P.generate_acoustic_music(self.ai, track["prompt"], mood)
            except Exception as e:
                if isinstance(e, StopRun):
                    raise
                with self.lock:
                    cues[mood] = _defined({**get_mood_cue_track(p, mood), "status": "error", "error": str(e)})
                    self.save()
                self.log(f"  cue {mood} failed: {e}")
                continue
            audio = self.media(res["audioDataUrl"], f"music-{mood}")
            with self.lock:
                prompt = get_mood_cue_track(p, mood)["prompt"]
                if mood == "heroic-warm" or not p.get("musicAudio"):
                    p["musicAudio"] = audio
                    p["musicStatus"] = "ready"
                p.pop("musicError", None)
                cues[mood] = {"prompt": prompt, "audio": audio, "status": "ready"}
                self.save()
            self.log(f"  cue {mood}")

    def auto_overlapped(self, fresh: bool, stages, parallel: int):
        """Steps 4-6 with run's `parallel` > 1 (a deviation from Paperwing's orchestration; the requests are the same).
        The keyframes are drawn here, one at a time in their usual order, since each sends the latest earlier keyframe
        sharing a character. Each beat's clip, which sends only its own keyframe, its characters' sheets and its own
        text, goes to `parallel` worker threads as soon as that beat's keyframe step is over (a beat that already had
        its keyframe, at once); the beats animated are exactly step 5's (`wants_clip`), so one whose keyframe failed
        gets none. The mood cues, which depend only on the beats' moods, go to the same workers when the keyframes
        start, one after another as step 6 makes them (the first one composed can become musicAudio). At most
        `parallel` paid steps are in flight, the keyframe being drawn counted as one. A failed clip or cue is marked
        and the rest go on; a StopRun or any other error starts nothing new, waits for the steps in flight and is
        raised here, after them."""
        p = self.p
        keyframes, videos, music = "keyframes" in stages, "videos" in stages, "music" in stages
        drawing = [s["id"] for s in self.keyframe_targets(fresh)] if keyframes else []
        if not videos and not (keyframes and music):  # nothing runs beside anything else
            if keyframes:
                self.auto_keyframes(fresh)
            if music:
                self.auto_music(fresh)
            return
        if not (_own_files([f"keyframe-{sid}" for sid in drawing],
                           [s.get("keyframeImage") for s in p["scenes"] if s["id"] not in drawing])
                and _own_files([f"video-{s['id']}" for s in p["scenes"]])):
            self.log("[parallel] some beats' media share a file name: keyframes, clips and cues one at a time")
            if keyframes:
                self.auto_keyframes(fresh)
            if videos:
                self.auto_clips(fresh)
            if music:
                self.auto_music(fresh)
            return
        steps = _Steps(self, parallel)
        chars = copy.deepcopy(self.characters())  # as auto_clips takes them: no step here changes the cast
        asked = []

        def clip(sid):  # auto_clips' loop body, for one beat
            scene = self.scene(sid)
            if not scene or not scene.get("keyframeImage"):
                return
            self.render_single_shot_video(scene, scene["keyframeImage"], scene.get("narrationDurationSec"),
                                          duration_mode="auto", characters=chars)

        def ask(sid):
            scene = self.scene(sid)
            if scene is not None and wants_clip(scene, fresh):
                asked.append(compute_target_video_duration_sec(scene, "auto", p["language"], self.paperwing))
                steps.submit(clip, sid)

        try:
            with steps.holding(keyframes):  # the keyframe chain takes one of the `parallel` places throughout
                if videos:
                    ready = [s for s in p["scenes"] if s["id"] not in drawing and wants_clip(s, fresh)]
                    est = sum(compute_target_video_duration_sec(s, "auto", p["language"], self.paperwing) for s in ready)
                    if drawing:  # how many of those get a clip is known only as each keyframe lands
                        self.log(f"[stage 4] AI clips: {len(ready)} to render now (about {est}s of video), then each "
                                 f"beat drawn below as soon as its keyframe is; up to {parallel} paid steps at once")
                    else:
                        self.log(f"[stage 4] AI clips: {len(ready)} to render, about {est}s of video "
                                 f"(~${est * 0.0695:.2f}), up to {parallel} at once"
                                 + ("" if any(s.get("keyframeImage") for s in p["scenes"])
                                    else "; no keyframes available to animate"))
                    for s in ready:
                        ask(s["id"])
                if music:
                    steps.submit(self.auto_music, fresh, should_stop=steps.stopped.is_set)
                if keyframes:
                    self.auto_keyframes(fresh, drawn=ask if videos else None, should_stop=steps.stopped.is_set)
        except BaseException as e:
            steps.fail(e)
        try:
            steps.close()
        finally:
            if videos and drawing:
                est = sum(asked)
                self.log(f"[stage 4] AI clips: {len(asked)} asked for, about {est}s of video (~${est * 0.0695:.2f})"
                         + ("" if any(s.get("keyframeImage") for s in p["scenes"])
                            else "; no keyframes available to animate"))

    def cleanup_generating_flags(self):
        """cleanupGeneratingFlags (autoPipelineRunner.ts:370-422), when a run stops or fails part-way."""
        p = self.p

        def settle(status, has):
            return ("ready" if has else "idle") if status == "generating" else status
        with self.lock:
            if p.get("referenceSheetStatus") == "generating":
                p["referenceSheetStatus"] = settle("generating", p.get("referenceSheetImage"))
            if p.get("musicStatus") == "generating":
                p["musicStatus"] = settle("generating", p.get("musicAudio"))
            for track in (p.get("musicCues") or {}).values():
                if track and track.get("status") == "generating":
                    track["status"] = settle("generating", track.get("audio"))
            for c in self.characters():
                if c.get("referenceSheetStatus") == "generating":
                    c["referenceSheetStatus"] = settle("generating", c.get("referenceSheetImage"))
            for s in p["scenes"]:
                for status, asset in (("narrationStatus", "narrationAudio"), ("keyframeStatus", "keyframeImage"),
                                      ("videoStatus", "videoClipUrl")):
                    if s.get(status) == "generating":
                        s[status] = settle("generating", s.get(asset))
            self.save()

    # ----------------------------------------------------------------- Stage 2

    def _painter(self):
        """The client the picture requests go to: Gemini, or the run's picture model's (choices.Choices.painter)."""
        return self.choices.painter(self.ai) if self.choices else self.ai

    def _drawn_with(self) -> dict:
        """The run's picture model as keyword arguments (choices.Choices.drawn_with); none: Paperwing's choice."""
        return self.choices.drawn_with() if self.choices else {}

    def _sheet(self, char: dict, anchor: str | None, mirror: bool = True) -> str | None:
        """requestStyleSheet for one character, with its status updates."""
        self.update_character(char["id"], {"referenceSheetStatus": "generating", "referenceSheetError": None}, mirror)
        try:
            res = P.generate_style_sheet(self._painter(), self.p["title"], self.p["styleProfile"],
                                         self.p["imageQuality"],
                                         {k: char[k] for k in ("id", "name", "role", "description")}, self.path(anchor),
                                         **self._drawn_with())
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_character(char["id"], {"referenceSheetStatus": "error", "referenceSheetError": str(e)}, mirror)
            self.log(f"  sheet failed for {char['name']}: {e}")
            return None
        rel = self.media(res["imageDataUrl"], f"sheet-{char['id']}")
        self.update_character(char["id"], {"referenceSheetImage": rel, "referenceSheetStatus": "ready",
                                           "referenceSheetError": None})
        self.log(f"  sheet {char['id']}{' (anchored)' if anchor else ''}")
        return rel

    def _legacy_sheet(self) -> str | None:
        """The one project reference sheet for a story with no cast list (StageStyleBible
        .handleGenerateLegacyReferenceSheet, StageKeyframes' batch, Auto Produce step 3). A failure is marked, not
        raised: keyframes go on without a reference."""
        p = self.p
        self.log("[stage 2] master reference sheet")
        p["referenceSheetStatus"] = "generating"
        p.pop("referenceSheetError", None)
        self.save()
        try:
            res = P.generate_style_sheet(self._painter(), p["title"], p["styleProfile"], p["imageQuality"],
                                         **self._drawn_with())
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            p["referenceSheetStatus"] = "error"
            p["referenceSheetError"] = str(e)
            self.save()
            self.log(f"  reference sheet failed: {e}")
            return None
        p["referenceSheetImage"] = self.media(res["imageDataUrl"], "sheet-master")
        p["referenceSheetStatus"] = "ready"
        p.pop("referenceSheetError", None)
        self.save()
        return p["referenceSheetImage"]

    def stage2_cast_sheets(self, only_missing: bool = True):
        """StageStyleBible.handleBatchGenerateCastSheets ("Generate missing" / "Regenerate all"), or the master sheet
        when the story has no cast list. Each sheet is anchored on the first sheet that existed when the batch began
        (or, for that sheet's own character, on another character's), else on the first one drawn now."""
        stale = copy.deepcopy(self.characters())
        if not stale:
            if not only_missing or not self.p.get("referenceSheetImage"):
                self._legacy_sheet()
            return
        targets = [c for c in stale if not c.get("referenceSheetImage")] if only_missing else stale
        self.log(f"[stage 2] cast sheets: {len(targets)} to draw of {len(stale)}")
        # Paperwing holds the sheets it started with in memory; "Regenerate all" redraws files they live in
        held = {} if only_missing else {c["referenceSheetImage"]: self.data_url(c["referenceSheetImage"])
                                         for c in stale if c.get("referenceSheetImage")}
        craft = next((c["referenceSheetImage"] for c in stale if c.get("referenceSheetImage")), None)
        for c in targets:
            anchor = craft if craft and craft != c.get("referenceSheetImage") else None
            if anchor is None:  # handleGenerateCharacterSheet: styleAnchorOverride ?? another character's sheet
                anchor = next((o["referenceSheetImage"] for o in stale
                               if o["id"] != c["id"] and o.get("referenceSheetImage")), None)
            got = self._sheet(c, held.get(anchor) or anchor)
            if got and not craft:
                craft = got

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

    @staticmethod
    def _previous_keyframe(scenes: list[dict], scene: dict, has_cast: bool) -> str | None:
        """The earlier keyframe Paperwing sends with a beat's keyframe request, looked up in `scenes`: with a cast,
        the latest one sharing a tagged character; without, for a style-only beat the beat just before if it is
        style-only too, else the latest non-style-only one (autoPipelineRunner.ts:1211-1249,
        StageKeyframes.findPreviousSharedCastKeyframe / findPreviousLegacyMatchingKeyframe,
        StageMotionAudio.ensureSceneKeyframe 96-133). A beat missing from `scenes` gets none."""
        idx = next((i for i, s in enumerate(scenes) if s["id"] == scene["id"]), -1)
        if idx <= 0:
            return None
        if has_cast:
            tagged = set(scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else [])
            if not tagged:
                return None
            for i in range(idx - 1, -1, -1):
                cand = scenes[i]
                ids = cand.get("characterIds") if isinstance(cand.get("characterIds"), list) else []
                if cand.get("keyframeImage") and any(x in tagged for x in ids):
                    return cand["keyframeImage"]
            return None
        if scene.get("referenceMode") == "style-only":
            prev = scenes[idx - 1]
            if prev.get("keyframeImage") and (prev.get("referenceMode") == "style-only"
                                              or prev.get("lastResolvedReferenceMode") == "style-only"):
                return prev["keyframeImage"]
            return None
        for i in range(idx - 1, -1, -1):
            s = scenes[i]
            if s.get("keyframeImage") and s.get("referenceMode") != "style-only" \
                    and s.get("lastResolvedReferenceMode") != "style-only":
                return s["keyframeImage"]
        return None

    def _refs(self, tagged: list[str], characters: list[dict], sheets: dict | None = None) -> list[dict]:
        refs = []
        for cid in tagged:
            c = next((c for c in characters if c["id"] == cid), None)
            if c:
                refs.append({"id": c["id"], "name": c["name"], "description": c["description"],
                             "image": self.path((sheets or {}).get(c["id"]) or c.get("referenceSheetImage"))})
        return refs

    def _draw_keyframe(self, scene: dict, cast: bool, refs: list[dict] | None = None, prev: str | None = None,
                       legacy_ref: str | None = None, cover: bool = False) -> str | None:
        """requestSceneKeyframe and its write-back (shared by StageKeyframes.generateSingleKeyframe,
        StageMotionAudio.ensureSceneKeyframe and Auto Produce, which also makes the first keyframe the cover)."""
        p = self.p
        self.update_scene(scene["id"], {"keyframeStatus": "generating", "keyframeError": None})
        try:
            if cast:
                tagged = scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else []
                res = P.generate_scene_keyframe(self._painter(), p["title"], scene["title"], scene["visualPrompt"],
                                                scene["backgroundTone"], p["styleProfile"], p["imageQuality"],
                                                use_cast_mode=True, character_references=refs or [],
                                                previous_keyframe_image=self.path(prev),
                                                reference_mode="full" if tagged else "style-only",
                                                paperwing=self.paperwing, **self._drawn_with())
            else:
                mode = scene.get("referenceMode") if scene.get("referenceMode") in ("full", "style-only") else "auto"
                res = P.generate_scene_keyframe(self._painter(), p["title"], scene["title"], scene["visualPrompt"],
                                                scene["backgroundTone"], p["styleProfile"], p["imageQuality"],
                                                reference_sheet_image=None if mode == "style-only" else self.path(legacy_ref),
                                                previous_keyframe_image=self.path(prev), reference_mode=mode,
                                                paperwing=self.paperwing, **self._drawn_with())
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"keyframeStatus": "error", "keyframeError": str(e)})
            self.log(f"  keyframe failed for {scene['title']}: {e}")
            return None
        rel = self.media(res["imageDataUrl"], f"keyframe-{scene['id']}")
        with self.lock:
            if cover and not p.get("coverImage"):
                p["coverImage"] = rel
        self.update_scene(scene["id"], {"keyframeImage": rel, "lastResolvedReferenceMode": res["resolvedReferenceMode"],
                                        "keyframeStatus": "ready", "keyframeError": None})
        self.log(f"  keyframe {scene.get('index', 0):>2} [{', '.join(scene.get('characterIds') or []) or 'scenery'}]"
                 f"{' + previous frame' if prev else ''}  {scene['title']}")
        return rel

    def keyframe(self, scene: dict, sheets: dict | None = None, prev_override: str | None = None,
                 legacy_ref: str | None = None, lookup: list[dict] | None = None) -> str | None:
        """StageKeyframes.generateSingleKeyframe ("Generate" on one beat): draws the tagged characters' missing
        sheets first. prev_override None means "look it up" (in `lookup`, the scenes as the batch saw them; default
        the current ones)."""
        if self.characters():
            tagged = scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else []
            if sheets is None and tagged:
                sheets = self._ensure_cast_sheets(tagged)
            prev = prev_override if prev_override is not None else \
                self._previous_keyframe(lookup or self.p["scenes"], scene, True)
            return self._draw_keyframe(scene, True, self._refs(tagged, self.characters(), sheets), prev or None)
        prev = prev_override if prev_override is not None else \
            self._previous_keyframe(lookup or self.p["scenes"], scene, False)
        return self._draw_keyframe(scene, False, prev=prev or None,
                                   legacy_ref=legacy_ref if legacy_ref is not None else self._legacy_reference())

    def _legacy_reference(self) -> str | None:
        p = self.p
        cover_ok = bool(p.get("isPilot") and not p.get("groundingTrace") and p.get("coverImage"))
        return p.get("referenceSheetImage") or (p.get("coverImage") if cover_ok else None)

    def stage3_keyframes(self, only_missing: bool = True):
        """StageKeyframes.handleBatchGenerate ("Generate Missing" / "Regenerate all")."""
        scenes = [dict(s) for s in self.p["scenes"]]  # the batch's view of the project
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
                self.keyframe(self.scene(s["id"]) or s, sheets)
            return
        ref = self._legacy_reference()
        if not ref:
            ref = self._legacy_sheet()
        last_full = last_style = None
        for s in scenes:
            mode = s.get("referenceMode") if s.get("referenceMode") in ("full", "style-only") else "auto"
            if only_missing and s.get("keyframeImage"):
                if mode == "style-only" or s.get("lastResolvedReferenceMode") == "style-only":
                    last_style = s["keyframeImage"]
                else:
                    last_full, last_style = s["keyframeImage"], None
                continue
            running = last_style if mode == "style-only" else last_full
            # no running keyframe: generateSingleKeyframe looks one up in the project as the batch began
            prev = running if running is not None else self._previous_keyframe(scenes, s, False)
            got = self.keyframe(s, prev_override=prev or "", legacy_ref=ref)
            if got:
                if self.scene(s["id"]).get("lastResolvedReferenceMode") == "style-only":
                    last_style = got
                else:
                    last_full, last_style = got, None

    # ----------------------------------------------------------------- Stage 4

    def _ensure_keyframe(self, scene: dict, prev_override: str | None = None,
                         lookup: list[dict] | None = None) -> str | None:
        """StageMotionAudio.ensureSceneKeyframe: draws nothing but the keyframe (no sheets). Without an override it
        looks the previous keyframe up in `lookup`, the project as the button press saw it, where a sub-beat made
        since is not found."""
        if scene.get("keyframeImage"):
            return scene["keyframeImage"]
        chars = self.characters()
        prev = prev_override or self._previous_keyframe(lookup if lookup is not None else self.p["scenes"], scene,
                                                        bool(chars))
        tagged = scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else []
        return self._draw_keyframe(scene, bool(chars), refs=self._refs(tagged, chars), prev=prev,
                                   legacy_ref=self._legacy_reference())

    def render_single_shot_video(self, scene: dict, keyframe: str, measured_voice: float | None,
                                 duration_mode: str | None = None, characters: list[dict] | None = None):
        """StageMotionAudio.renderSingleShotVideo (the project's clip-length mode) and Auto Produce's clip request
        (duration_mode="auto")."""
        p = self.p
        mode = duration_mode or p.get("videoClipDuration") or "auto"
        target = compute_target_video_duration_sec({"durationSec": scene.get("durationSec"),
                                                    "narrationDurationSec": measured_voice,
                                                    "narrationText": scene["narrationText"]}, mode, p["language"],
                                                   self.paperwing)
        tagged = scene.get("characterIds") if isinstance(scene.get("characterIds"), list) else []
        refs = self._refs(tagged, characters if characters is not None else self.characters())
        self.update_scene(scene["id"], {"videoStatus": "generating", "videoError": None})
        self.log(f"  video {scene.get('index', 0):>2} {target:>2}s  {scene['title']}")
        if self.choices and not self.choices.paperwing_clips:  # the run's clip model, options or takes (choices.py)
            return self.choices.render_clip(self, scene, keyframe, target, refs)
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
                                        "videoStatus": "ready", "videoError": None,
                                        "videoTakes": None})  # an earlier run's takes (choices.py) no longer apply

    def stage4_voice_for_scene(self, scene: dict, also_render_video: bool = False,
                               lookup: list[dict] | None = None) -> dict:
        """StageMotionAudio.generateVoiceForScene."""
        if not scene["narrationText"].strip():
            return {"split": False, "duration": None}
        guide = self._guide(scene)
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None})
        try:
            res = P.generate_scene_narration(self.ai, scene["narrationText"], self.p["language"], self.p["voiceName"],
                                             scene.get("musicMood"), guide or None, self.paperwing)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "error", "narrationError": str(e)})
            return {"split": False, "duration": None}
        duration = measure_audio_duration(res["audioDataUrl"])
        if duration > MAX_SINGLE_SHOT_VOICE_SEC:
            taken = {**scene, "narrationAudio": res["audioDataUrl"], "narrationDurationSec": duration,
                     "recordedNarrationText": scene["narrationText"], "recordedPronunciationGuide": guide}
            self.stage4_auto_split(taken, duration, also_render_video or bool(scene.get("videoClipUrl")), lookup=lookup)
            return {"split": True, "duration": duration}
        self.update_scene(scene["id"], {
            "narrationAudio": self.media(res["audioDataUrl"], self.audio_name(f"voice-{scene['id']}")),
            "narrationDurationSec": duration, "recordedNarrationText": scene["narrationText"],
            "recordedPronunciationGuide": guide, "oneTakeTrackId": None, "oneTakeStartSec": None, "oneTakeEndSec": None,
            "narrationStatus": "ready", "narrationError": None})
        return {"split": False, "duration": duration}

    def stage4_auto_split(self, scene: dict, measured: float, also_render_video: bool, depth: int = 0,
                          lookup: list[dict] | None = None):
        """StageMotionAudio.autoSplitAndProduceSubBeats: split, then voice, draw and (when animating) clip each
        sub-beat; one more split level at most."""
        parts = max(2, min(6, math.ceil(measured / 10)))
        self.log(f"  beat {scene['index']} voiceover {measured:.1f}s (>15s) — auto-splitting into {parts} beats")
        self.update_scene(scene["id"], {"narrationStatus": "generating", "narrationError": None, "videoError": None,
                                        **({"videoStatus": "generating"} if also_render_video else {})})
        try:
            beats = self._split_beats(scene, parts)
        except Exception as e:
            if isinstance(e, StopRun):
                raise
            self.update_scene(scene["id"], {"narrationStatus": "ready" if scene.get("narrationAudio") else "error",
                                            "videoStatus": "ready" if scene.get("videoClipUrl") else "idle",
                                            "videoError": str(e)})
            return
        subs = self._sub_scenes(beats, scene, "motion", also_render_video)
        self.replace_scene(scene["id"], subs)
        last_kf = None
        for sub in subs:
            guide = self._guide(sub)
            voice_sec = None
            try:
                res = P.generate_scene_narration(self.ai, sub["narrationText"], self.p["language"], self.p["voiceName"],
                                                 sub.get("musicMood"), guide or None, self.paperwing)
                voice_sec = measure_audio_duration(res["audioDataUrl"])
                self.update_scene(sub["id"], {
                    "narrationAudio": self.media(res["audioDataUrl"], self.audio_name(f"voice-{sub['id']}")),
                    "narrationDurationSec": voice_sec, "recordedNarrationText": sub["narrationText"],
                    "recordedPronunciationGuide": guide, "oneTakeTrackId": None, "oneTakeStartSec": None,
                    "oneTakeEndSec": None, "narrationStatus": "ready", "narrationError": None})
                if voice_sec > MAX_SINGLE_SHOT_VOICE_SEC and depth < 1:
                    self.stage4_auto_split({**sub, "narrationAudio": res["audioDataUrl"], "narrationStatus": "ready",
                                            "narrationDurationSec": voice_sec,
                                            "recordedNarrationText": sub["narrationText"],
                                            "recordedPronunciationGuide": guide},
                                           voice_sec, also_render_video, depth + 1, lookup)
                    continue
            except Exception as e:
                if isinstance(e, StopRun):
                    raise
                self.update_scene(sub["id"], {"narrationStatus": "error", "narrationError": str(e)})
            kf = self._ensure_keyframe(sub, last_kf, lookup)
            if kf and sub.get("referenceMode") != "style-only":
                last_kf = kf
            if also_render_video and kf:
                self.render_single_shot_video(sub, kf, voice_sec)
            elif also_render_video:
                self.update_scene(sub["id"], {"videoStatus": "error",
                                              "videoError": "Keyframe illustration failed before video render."})

    def render_video_for_scene(self, scene: dict, lookup: list[dict] | None = None):
        """StageMotionAudio.renderVideoForScene ("Render clip" on one beat): in 'auto' length mode it records a
        missing or stale voice first, splits an over-long beat, and draws a missing keyframe."""
        if lookup is None:
            lookup = [dict(s) for s in self.p["scenes"]]
        measured = scene.get("narrationDurationSec")
        needs_voice = ((self.p.get("videoClipDuration") or "auto") == "auto" and scene["narrationText"].strip()
                       and (not scene.get("narrationAudio") or not scene.get("narrationDurationSec")
                            or (scene.get("recordedNarrationText") is not None
                                and scene["recordedNarrationText"] != scene["narrationText"])))
        if needs_voice:
            r = self.stage4_voice_for_scene(scene, True, lookup)
            if r["split"]:
                return
            if r["duration"] is not None:
                measured = r["duration"]
        elif measured and measured > MAX_SINGLE_SHOT_VOICE_SEC:
            self.stage4_auto_split(scene, measured, True, lookup=lookup)
            return
        kf = self._ensure_keyframe(scene, None, lookup)
        if not kf:
            return
        self.render_single_shot_video(scene, kf, measured)

    def stage4_videos(self):
        """StageMotionAudio.handleBatchVideos ("Render all AI clips"): every beat without a clip."""
        lookup = [dict(s) for s in self.p["scenes"]]
        targets = [s for s in lookup if not s.get("videoClipUrl")]
        est = sum(compute_target_video_duration_sec(s, self.p.get("videoClipDuration") or "auto", self.p["language"],
                                                    self.paperwing)
                  for s in targets)
        self.log(f"[stage 4] AI clips: {len(targets)} to render, about {est}s of video (~${est * 0.0695:.2f})")
        for s in targets:
            self.render_video_for_scene(s, lookup)

    # ----------------------------------------------------------------- Stage 5

    def stage5_music(self, only_missing: bool = True):
        """StageScreeningRoom.handleBatchComposeMoodCues ("Compose missing mood cues" / "Recompose all")."""
        moods = get_active_project_moods(self.p)
        targets = [m for m in moods if not get_mood_cue_track(self.p, m).get("audio")] if only_missing else moods
        self.log(f"[stage 5] mood cues: {', '.join(targets) or 'none missing'}")
        for mood in targets:
            track = get_mood_cue_track(self.p, mood)
            if not track["prompt"].strip():
                continue
            self._cue(mood, {"status": "generating", "error": None})
            try:
                res = P.generate_acoustic_music(self.ai, track["prompt"], mood)
            except Exception as e:
                if isinstance(e, StopRun):
                    self._cue(mood, {"status": "ready" if track.get("audio") else "idle"})
                    raise
                self._cue(mood, {"status": "error", "error": str(e)})
                self.log(f"  cue {mood} failed: {e}")
                continue
            self._cue(mood, {"audio": self.media(res["audioDataUrl"], f"music-{mood}"), "status": "ready", "error": None})
            self.log(f"  cue {mood}")

    def _cue(self, mood: str, patch: dict):
        """StageScreeningRoom.updateMoodCue: the cue as getMoodCueTrack sees it (a derived prompt when none is stored),
        patched; a heroic-warm cue also becomes the project's musicAudio."""
        with self.lock:
            cues = self.p.setdefault("musicCues", {})
            cues[mood] = _defined({**get_mood_cue_track(self.p, mood), **patch})
            if mood == "heroic-warm" and patch.get("audio"):
                self.p["musicAudio"] = patch["audio"]
                self.p["musicStatus"] = "ready"
                self.p.pop("musicError", None)
            self.save()

    # ----------------------------------------------------------------- audio locales (AudioLocaleSwitcher)

    def switch_audio_locale(self, locale: str, default_voice: str | None = None):
        """AudioLocaleSwitcher.handleSelectLocale: snapshot this locale's script and narration, bring up the other's.
        The picture (sheets, keyframes, clips, scene lengths) is untouched."""
        if locale not in ("en", "zh"):
            raise ValueError("locale must be 'en' or 'zh'")
        self.p = switch_project_audio_locale(self.p, locale, default_voice)
        self.save()

    def set_voice(self, voice: str):
        """The switcher's voice menu: the active locale's narrator."""
        self.p = snapshot_current_audio_locale({**self.p, "voiceName": voice})
        self.save()

    def record_one_take_dub(self):
        """AudioLocaleSwitcher.handleRecordOneTakeDub ("Record One-Take dub"): one One-Take session of every beat in
        the active locale. It keeps the picture locked: no beat is split and no scene length changes, so the clips
        stay as they are (a beat's narration may run longer or shorter than its clip)."""
        p = self.p
        if not p["scenes"]:
            return
        loc = get_project_audio_locale(p)
        self.log(f"[dub] One-Take {'English' if loc == 'en' else 'Mandarin Chinese'} dub ({p.get('voiceName')}), "
                 f"{len(p['scenes'])} beats")
        res = P.generate_one_take_story_narration(self.ai, [
            {"id": s["id"], "title": s["title"], "narrationText": s.get("narrationText") or "",
             "musicMood": s.get("musicMood"), "pronunciationNotes": s.get("pronunciationNotes")} for s in p["scenes"]],
            loc, p.get("voiceName") or "Kore", (p.get("pronunciationGuide") or "").strip() or None,
            paperwing=self.paperwing)
        segs = res.get("segments") or []
        by_id = {seg["sceneId"]: seg for seg in segs}
        durs = {}
        for seg in segs:
            if seg.get("durationSec") and seg["durationSec"] > 0:
                durs[seg["sceneId"]] = seg["durationSec"]
            elif seg.get("audioDataUrl"):
                durs[seg["sceneId"]] = measure_audio_duration(seg["audioDataUrl"])
        masters = {t["id"]: self.media(t["audioDataUrl"], self.audio_name(f"master-{t['id']}"))
                   for t in res.get("masterTracks") or [] if t.get("audioDataUrl")}
        p["activeAudioLocale"] = loc
        p["language"] = loc
        if masters:
            p["masterNarrationTracks"] = masters
        else:
            p.pop("masterNarrationTracks", None)
        for s in p["scenes"]:
            seg = by_id.get(s["id"])
            if not seg:
                continue
            dur = durs.get(s["id"], seg.get("durationSec"))
            patch = {"narrationAudio": self.media(seg["audioDataUrl"], self.audio_name(f"voice-{s['id']}")),
                     "narrationDurationSec": dur, "recordedNarrationText": s["narrationText"],
                     "recordedPronunciationGuide": self._guide(s), "oneTakeTrackId": seg.get("masterTrackId"),
                     "oneTakeStartSec": seg.get("masterStartSec"), "oneTakeEndSec": seg.get("masterEndSec"),
                     "pauseAfterSec": seg.get("pauseAfterSec"), "narrationStatus": "ready", "narrationError": None}
            for k, v in patch.items():
                if v is None:
                    s.pop(k, None)
                else:
                    s[k] = v
        self.p = snapshot_current_audio_locale(p)
        self.save()
        self.log(f"[dub] {loc} locked ({len(segs)}/{len(p['scenes'])} beats); visuals untouched")

    def dub(self, locale: str, voice: str | None = None, force: bool = False, restore: bool = True,
            lines: dict | None = None, pronunciation: str | None = None, takes: dict | None = None,
            picks: dict | None = None, hold=None) -> bool:
        """Port-only convenience: switch to `locale`, record its One-Take dub unless every beat already has a take of
        its line (or `force`), and (with `restore`) switch back, so the project stays in the locale its picture was
        made in and Auto Produce finds nothing to redo. `lines` ({beat number: line}) and `pronunciation` (the
        locale's guide) give the dub its own script in place of the other language's captions (set_locale_script):
        a line or guide that differs from the recorded take's records the dub again. `takes` and `picks` ({beat:
        count}, {beat: take}: the dub's "voice_takes" and "use_voice_take") then record those beats' lines alone in
        this locale and put takes into its chapters (voicetakes.apply_dub; `hold(project, scene)`, the seconds a
        beat's narration outlasts its clip, chooses among them); a beat recorded alone never records the whole dub
        again. -> True if a dub was recorded."""
        base = get_project_audio_locale(self.p)
        self.switch_audio_locale(locale)
        try:
            if voice and voice != self.p.get("voiceName"):
                self.set_voice(voice)
            if lines or pronunciation is not None:
                self.p = set_locale_script(self.p, lines, pronunciation)
                self.save()
            recorded = False
            if force or not is_locale_recorded(self.p, guide=pronunciation is not None, alone=set(takes or ())):
                self.record_one_take_dub()
                recorded = True
                with self.lock:  # new chapters: a take chosen for the old ones no longer applies
                    for s in self.p["scenes"]:
                        s.pop("voiceTake", None)
                    self.p.pop("voiceTakeChapters", None)
                    self.p = snapshot_current_audio_locale(self.p)
                    self.save()
            elif not takes and not picks:
                self.log(f"[dub] {locale}: every beat already recorded")
            if takes or picks:
                from . import voicetakes as V
                V.apply_dub(self, takes or {}, picks or {}, hold, self.log)
                with self.lock:
                    self.p = snapshot_current_audio_locale(self.p)
                    self.save()
            return recorded
        finally:
            if restore and base != locale:
                self.switch_audio_locale(base)


def _defined(d: dict) -> dict:
    return {k: v for k, v in d.items() if v is not None}


def _own_files(names, in_use=()) -> bool:
    """Studio.media writes each of `names` to a file of its own, and none of them to one of `in_use` (project paths):
    steps that run at the same time then never write a file another step reads or writes."""
    stems = [media_stem(n) for n in names]
    used = {os.path.splitext(os.path.basename(x))[0] for x in in_use if x}
    return len(set(stems)) == len(stems) and not used.intersection(stems)


class _Steps:
    """Paid steps handed to worker threads (run's `parallel`): at most `size` run at once, counting the calling thread
    while it holds a place (`holding`). Once any step raises (StopRun or anything else), no step that has not started
    starts; `close` waits for every step that did, then raises the first error, as the one-at-a-time loop would have
    ended on it. Each step releases its thread's budget reservation when it ends (genai.Ledger.check)."""

    def __init__(self, studio: Studio, size: int):
        self.studio = studio
        self.places = threading.BoundedSemaphore(size)
        self.stopped = threading.Event()
        self.errors: list[BaseException] = []
        self.skipped = 0
        self._guard = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=size, thread_name_prefix="paperwing-step")

    def holding(self, hold: bool = True):
        return self.places if hold else contextlib.nullcontext()

    def fail(self, e: BaseException):
        with self._guard:
            self.errors.append(e)
        self.stopped.set()

    def submit(self, fn, *args, **kwargs):
        def step():
            with self.places:
                if self.stopped.is_set():
                    with self._guard:
                        self.skipped += 1
                    return
                try:
                    fn(*args, **kwargs)
                except BaseException as e:  # noqa: B902 - every error ends the run, after the steps in flight
                    self.fail(e)
                finally:
                    release = getattr(getattr(self.studio.ai, "ledger", None), "release", None)
                    if release is not None:
                        release()
        self._pool.submit(step)

    def close(self):
        self._pool.shutdown(wait=True)
        if self.skipped:
            self.studio.log(f"  [parallel] {self.skipped} step(s) not started: the run is stopping")
        if self.errors:
            for e in self.errors[1:]:
                self.studio.log(f"  [parallel] also raised while stopping: {type(e).__name__}: {e}")
            raise self.errors[0]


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


def wants_clip(s: dict, fresh: bool) -> bool:
    """Auto Produce's clip step (Studio.auto_clips) animates this beat: it has a keyframe and, unless the run is a
    fresh rebuild, no current clip."""
    return bool(s.get("keyframeImage")) and (fresh or not is_scene_video_fresh(s))


def resolve_auto_parameters(p: dict) -> dict:
    """resolveAutoParameters (autoPipelineRunner.ts:89-103): Auto Produce always draws at 'high' quality and cuts
    clips to the voice ('auto'); grounding is on unless the project says otherwise (`!== undefined`: a stored
    null stays off)."""
    return {"voiceName": p.get("voiceName") or ("Kore" if p.get("language") == "zh" else "Zephyr"),
            "imageQuality": "high", "videoClipDuration": "auto",
            "useSearchGrounding": p["useSearchGrounding"] if "useSearchGrounding" in p else True}


def run(studio: Studio, stages=STAGES, mode: str = "smart-complete", parallel: int = 1):
    """Paperwing's Auto Produce, src/utils/autoPipelineRunner.ts @ 32bc637.

    mode "smart-complete" ("Complete Missing Steps") keeps every finished asset whose inputs are unchanged;
    "fresh-rebuild" ("Fresh rebuild") re-runs the Director on the manuscript, even for a pilot, and redraws, re-voices,
    re-animates and re-scores everything. Each step is Auto Produce's own (Studio.auto_*), not the stage buttons'.
    A failed sheet, keyframe, clip or cue is marked and the run goes on; any other failure (storyboard, One-Take,
    a split or a split beat's voice) ends the run, raised here. Either way, and on a budget or time stop, nothing is
    left marked "generating".

    parallel (default 1, and 0 alike: one paid step at a time, as Paperwing) > 1 is the most paid steps in flight at
    once: the sheets after the first one drawn (Studio.auto_cast_sheets), then the keyframes in order with each beat's
    clip and the mood cues beside them (Studio.auto_overlapped). The same requests are sent, only sooner; storyboard
    and narration stay one at a time. A deviation from Paperwing's orchestration, off unless asked for."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if isinstance(parallel, bool) or not isinstance(parallel, int) or parallel < 0:
        raise ValueError(f"parallel must be a whole number of paid steps at once (got {parallel!r})")
    fresh = mode == "fresh-rebuild"
    studio.p.update(resolve_auto_parameters(studio.p))
    studio.save()
    try:
        p = studio.p
        if "storyboard" in stages:
            if fresh or not p["scenes"] or is_placeholder_custom_storyboard(p):
                if not (p.get("sourceText") or "").strip():
                    raise P.GeminiError("Source Story Manuscript is empty. Paste a story first.")
                studio.stage1_storyboard(auto_mode=mode)
                if fresh:  # a resumed run (manifest re-run) continues with "Complete Missing Steps"
                    studio.p["autoProduce"] = {"mode": mode, "storyboardAt": now_ms(),
                                               **({"beats": studio.beats} if studio.beats else {})}
                    studio.save()
            elif not p.get("characters"):
                studio.stage1_extract_cast()
        if "voices" in stages:
            studio.auto_narration(fresh)
        if parallel > 1:  # the opt-in deviation: independent paid steps at the same time
            if "sheets" in stages:
                studio.auto_cast_sheets(fresh, parallel)
            studio.auto_overlapped(fresh, stages, parallel)
        else:  # Paperwing's order, one step at a time
            if "sheets" in stages:
                studio.auto_cast_sheets(fresh)
            if "keyframes" in stages:
                studio.auto_keyframes(fresh)
            if "videos" in stages:
                studio.auto_clips(fresh)
            if "music" in stages:
                studio.auto_music(fresh)
    except BaseException:
        studio.cleanup_generating_flags()
        raise
    studio.log(f"[done] spent ${studio.ai.ledger.total:.2f}")
