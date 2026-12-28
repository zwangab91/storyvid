"""Open a Paperwing Studio archive as a project: the folder Paperwing's Drive panel writes for a film (its README's
"Departments": project_manifest.json, 01_story/ ... 06_renders/), e.g. a film made in Paperwing on AI Studio.

`load_project` ports loadProjectFromDrive (src/utils/googleDriveArchive.ts @ 32bc637, the Library's "Load from
Drive") over a local copy of the archive: the same fields from the same files, with the same fallbacks, and each
media file copied into the project's media/ folder instead of read into a data URL. A file the archive lists but the
copy lacks is left out of the project, as Paperwing leaves out one missing from Drive; Auto Produce then makes it.

`prepare` is what a manifest's "archive" run does next (paperwing/manifest.py): switch to the audio locale the film
is worked on in (AudioLocaleSwitcher, as Paperwing's own switch would) and leave out the assets the run makes again
("remake"), so a run starts from exactly the archive's story, cast, sheets, voices, keyframes, clips and music.
"""
from __future__ import annotations

import json
import os
import shutil
import time

from .locales import AUDIO_FIELDS, LOCALES, TAKE_CHAPTERS, get_project_audio_locale, sanitize_archive_segment, \
    switch_project_audio_locale
from .studio import media_stem

MOODS = ("heroic-warm", "somber-tense", "joyful-finale")
REMAKE = ("voices", "sheets", "keyframes", "clips", "music")  # what a run can make again instead of taking it


class ArchiveError(Exception):
    pass


def _defined(d: dict) -> dict:
    """A JS object as JSON keeps it: keys whose value is undefined are left out."""
    return {k: v for k, v in d.items() if v is not None}


class _Archive:
    """The archive's files by relative path (indexDriveFolderTree's filesByRelPath) and the project's media folder."""

    def __init__(self, root: str, out_dir: str):
        self.root = os.path.abspath(root)
        self.out = out_dir
        self.files = {}
        for d, _, names in os.walk(self.root):
            for n in names:
                full = os.path.join(d, n)
                self.files[os.path.relpath(full, self.root).replace(os.sep, "/")] = full
        self.copied: dict[str, str] = {}  # media name -> source, so one name is never two files

    def text(self, rel: str | None) -> str | None:
        if not rel or rel not in self.files:
            return None
        with open(self.files[rel], encoding="utf-8") as f:
            return f.read()

    def json(self, rel: str | None):
        raw = self.text(rel)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except ValueError:  # Paperwing ignores an unreadable JSON file
            return None

    def media(self, rel: str | None, fallback_base: str, exts, name: str) -> str | None:
        """readMediaDataUrl: the listed file, else the first of fallback_base + ext present; copied to
        media/<name><ext>. -> the project-relative path, or None."""
        src = self.files.get(rel) if rel else None
        if src is None:
            src = next((self.files[fallback_base + e] for e in exts if fallback_base + e in self.files), None)
        if src is None:
            return None
        ext = os.path.splitext(src)[1].lower()
        stem = media_stem(name)
        dest = f"media/{stem}{ext}"
        if self.copied.get(dest, src) != src:
            raise ArchiveError(f"two archive files would both be {dest}")
        self.copied[dest] = src
        os.makedirs(os.path.join(self.out, "media"), exist_ok=True)
        shutil.copyfile(src, os.path.join(self.out, dest))
        return dest


def load_project(archive_dir: str, out_dir: str) -> dict:
    """loadProjectFromDrive over a local copy of the archive; media is copied into out_dir/media. -> the project."""
    a = _Archive(archive_dir, out_dir)
    manifest = a.json("project_manifest.json")
    if not isinstance(manifest, dict):
        raise ArchiveError(f"project_manifest.json was not found inside {archive_dir}")
    meta = manifest.get("project") or {}
    deps = manifest.get("departments") or {}
    story, lookdev, audio = deps.get("story") or {}, deps.get("lookdev") or {}, deps.get("audio") or {}
    series = sanitize_archive_segment((manifest.get("archiveRef") or {}).get("series"), "custom")
    proj = sanitize_archive_segment((manifest.get("archiveRef") or {}).get("project"),
                                    os.path.basename(os.path.normpath(archive_dir)))

    source_text = (a.text(story.get("manuscriptPath") or "01_story/manuscript.txt") or "").strip()
    guide = (a.text(story.get("pronunciationGuidePath") or "01_story/pronunciation_guide.txt") or "").strip()

    grounding_sources = grounding_trace = None
    g = a.json("01_story/grounding_trace.json")
    if isinstance(g, dict):
        grounding_sources = g.get("sources")
        grounding_trace = g.get("trace") or None

    style = {"paperTexture": "rich-acrylic", "edgeStyle": "hand-torn-deckle", "backdropStyle": "storybook-mixed",
             "characterBible": "", "palette": [], "styleNotes": ""}
    s = a.json(lookdev.get("styleBiblePath") or "02_lookdev/style_bible.json")
    if s is not None:
        style = s

    cover = a.media(lookdev.get("coverPath"), "02_lookdev/cover", (".jpg", ".png", ".webp"), "cover") or ""
    master_sheet = a.media(lookdev.get("masterReferenceSheetPath"), "02_lookdev/master_reference_sheet",
                           (".png", ".jpg", ".webp"), "reference-sheet")

    characters = []
    for c in lookdev.get("characters") or []:
        folder = c.get("folder") or f"02_lookdev/characters/{sanitize_archive_segment(c.get('id'), 'character')}"
        data = a.json(f"{folder}/character.json")
        data = data if isinstance(data, dict) else {}
        cid = str(data.get("id") or c.get("id"))
        sheet = a.media(c.get("referenceSheetPath") or data.get("referenceSheetPath"), f"{folder}/reference_sheet",
                        (".png", ".jpg", ".webp"), f"sheet-{cid}")
        characters.append(_defined({
            "id": cid, "name": str(data.get("name") or c.get("name")),
            "role": str(data.get("role") or c.get("role") or "Story character"),
            "description": str(data.get("description") or ""),
            "referenceSheetImage": sheet, "referenceSheetStatus": "ready" if sheet else "idle"}))

    active = meta.get("activeAudioLocale") if meta.get("activeAudioLocale") in LOCALES else \
        "zh" if meta.get("language") == "zh" else "en"
    locales_meta = audio.get("locales") or {}
    locale_keys = [k for k in locales_meta if k in LOCALES]
    if active not in locale_keys:
        locale_keys.append(active)
    updated = meta.get("updatedAt") or int(time.time() * 1000)
    bundles = {}
    for loc in locale_keys:
        lm = locales_meta.get(loc) or {}
        masters = {}
        for track, rel in (lm.get("masterTrackPaths") or {}).items():
            got = a.media(rel, os.path.splitext(rel)[0], (".wav", ".mp3"), f"master-{track}-{loc}")
            if got:
                masters[track] = got
        loc_guide = guide if loc == active else ""
        script = a.json(lm.get("scriptPath") or f"01_story/scripts/{loc}.json")
        if isinstance(script, dict) and isinstance(script.get("pronunciationGuide"), str):
            loc_guide = script["pronunciationGuide"]
        bundles[loc] = _defined({
            "language": loc, "voiceName": lm.get("voiceName") or meta.get("voiceName") or
            ("Zephyr" if loc == "en" else "Kore"), "pronunciationGuide": loc_guide,
            "masterNarrationTracks": masters or None, "scenes": {}, "updatedAt": updated})

    scenes = []
    listed = deps.get("scenes") if isinstance(deps.get("scenes"), list) else []
    for i, sm in enumerate(listed):
        folder = sm.get("folder")
        sd = a.json(f"{folder}/scene.json")
        sd = sd if isinstance(sd, dict) else {}
        sid = str(sd.get("id") or sm.get("id") or f"scene-{i + 1}")
        keyframe = a.media(sm.get("keyframePath") or sd.get("keyframePath"), f"{folder}/keyframe",
                           (".png", ".jpg", ".webp"), f"keyframe-{sid}")
        clip = a.media(sm.get("videoClipPath") or sd.get("videoClipPath"), f"{folder}/clip", (".mp4", ".webm"),
                       f"video-{sid}")
        voices = {}
        for loc in locale_keys:
            rel = (sm.get("voiceoverPaths") or {}).get(loc) or (sd.get("voiceoverPaths") or {}).get(loc)
            vo = a.media(rel, f"{folder}/vo_{loc}", (".wav", ".mp3"), f"voice-{sid}-{loc}")
            if vo:
                voices[loc] = vo
            ls = (sd.get("locales") or {}).get(loc) or {}
            on = loc == active

            def pick(key, own, other=None):
                if key in ls and ls[key] is not None:  # `??`: a stored null falls through like undefined
                    return ls[key]
                return own if on else other
            bundles[loc]["scenes"][sid] = _defined({
                "narrationText": pick("narrationText", sd.get("narrationText") or "", sd.get("translationText") or ""),
                "translationText": pick("translationText", sd.get("translationText") or "",
                                        sd.get("narrationText") or ""),
                "narrationAudio": vo,
                "narrationDurationSec": pick("narrationDurationSec", sd.get("narrationDurationSec")),
                **{k: ls.get(k) for k in ("recordedNarrationText", "recordedPronunciationGuide", "oneTakeTrackId",
                                          "oneTakeStartSec", "oneTakeEndSec", "pauseAfterSec", "pronunciationNotes")}})
        here = bundles[active]["scenes"][sid]

        def cur(key):
            return here[key] if here.get(key) is not None else sd.get(key)
        scenes.append(_defined({
            "id": sid, "index": i + 1, "title": str(sd.get("title") or sm.get("title") or f"Scene {i + 1}"),
            "narrationText": here["narrationText"] if here.get("narrationText") is not None
            else str(sd.get("narrationText") or ""),
            "translationText": here["translationText"] if here.get("translationText") is not None
            else str(sd.get("translationText") or ""),
            "visualPrompt": str(sd.get("visualPrompt") or ""), "motionPrompt": str(sd.get("motionPrompt") or ""),
            "backgroundTone": sd.get("backgroundTone") if sd.get("backgroundTone") in ("moonlit-indigo", "warm-dusk")
            else "daylight-paper",
            "musicMood": sd.get("musicMood") if sd.get("musicMood") in ("somber-tense", "joyful-finale")
            else "heroic-warm",
            "characterIds": sd["characterIds"] if isinstance(sd.get("characterIds"), list) else None,
            "referenceMode": sd.get("referenceMode") or "auto",
            "lastResolvedReferenceMode": sd.get("lastResolvedReferenceMode"),
            "durationSec": float(sd.get("durationSec") or sm.get("durationSec") or 6),
            "keyframeImage": keyframe, "keyframeStatus": "ready" if keyframe else "idle",
            "videoClipUrl": clip,
            "videoDurationSec": sd["videoDurationSec"] if sd.get("videoDurationSec") is not None
            else sm.get("videoDurationSec"),
            "videoRenderedNarrationText": sd.get("videoRenderedNarrationText"),
            "videoInteractionId": sd.get("videoInteractionId"),
            "videoStatus": "ready" if clip else "idle",
            "motionMode": "cutout-2d" if sd.get("motionMode") == "cutout-2d" else "ai-video" if clip else "cutout-2d",
            "narrationAudio": voices.get(active),
            **{k: cur(k) for k in ("narrationDurationSec", "recordedNarrationText", "recordedPronunciationGuide",
                                   "oneTakeTrackId", "oneTakeStartSec", "oneTakeEndSec", "pauseAfterSec",
                                   "pronunciationNotes")},
            "narrationStatus": "ready" if voices.get(active) else "idle"}))
        if scenes[-1]["durationSec"] == int(scenes[-1]["durationSec"]):
            scenes[-1]["durationSec"] = int(scenes[-1]["durationSec"])  # Number(...) of a whole number, as JSON has it

    music_prompt = meta.get("musicPrompt") or ""
    volume = meta["musicVolume"] if isinstance(meta.get("musicVolume"), (int, float)) else 0.25
    raw_cues = {}
    cj = a.json("04_audio/music/cues.json")
    if isinstance(cj, dict):
        music_prompt = cj.get("musicPrompt") or music_prompt
        if isinstance(cj.get("musicVolume"), (int, float)):
            volume = cj["musicVolume"]
        raw_cues = cj.get("cues") or raw_cues
    cues = {}
    for mood in MOODS:
        rc = raw_cues.get(mood) or {}
        url = a.media((audio.get("musicCuePaths") or {}).get(mood) or rc.get("path"), f"04_audio/music/{mood}",
                      (".mp3", ".wav", ".ogg"), f"music-{mood}")
        if rc.get("prompt") or url:
            cues[mood] = _defined({"prompt": rc.get("prompt") or music_prompt, "audio": url,
                                   "status": "ready" if url else "idle"})
    music = a.media(audio.get("musicMasterPath"), "04_audio/music/master", (".mp3", ".wav", ".ogg"), "music-master") \
        or (cues.get("heroic-warm") or {}).get("audio")

    bundle = bundles[active]
    ref = manifest.get("archiveRef") or {}
    return _defined({
        "id": meta.get("id") or f"drive-{series}-{proj}", "slug": meta.get("slug") or proj,
        "title": meta.get("title") or proj, "nativeTitle": meta.get("nativeTitle") or meta.get("title") or proj,
        "subtitle": meta.get("subtitle") or f"{series} / {proj}",
        "language": active, "activeAudioLocale": active, "audioLocales": bundles,
        "archiveRef": _defined({"series": series, "project": proj, "autoSave": False, "locked": bool(ref.get("locked")),
                                "lastSyncedAt": ref.get("lastSyncedAt") or int(time.time() * 1000)}),
        "castLocked": bool(meta.get("castLocked")), "castSourceArchive": meta.get("castSourceArchive"),
        "isPilot": bool(meta.get("isPilot")), "coverImage": cover, "sourceText": source_text,
        "useSearchGrounding": bool(meta.get("useSearchGrounding")), "groundingSources": grounding_sources,
        "groundingTrace": grounding_trace,
        "voiceName": bundle.get("voiceName") or meta.get("voiceName") or "Kore",
        "pronunciationGuide": bundle["pronunciationGuide"] if bundle.get("pronunciationGuide") is not None else guide,
        "masterNarrationTracks": bundle.get("masterNarrationTracks"),
        "imageQuality": "standard" if meta.get("imageQuality") == "standard" else "high",
        "videoClipDuration": meta.get("videoClipDuration") or "auto", "styleProfile": style,
        "characters": characters or None, "referenceSheetImage": master_sheet,
        "referenceSheetStatus": "ready" if master_sheet else "idle",
        "musicPrompt": music_prompt, "musicAudio": music, "musicStatus": "ready" if music else "idle",
        "musicCues": cues or None, "musicVolume": volume, "captionMode": meta.get("captionMode") or "bilingual",
        "scenes": scenes, "updatedAt": updated})


# what leaving out each kind of asset takes off a beat (or the project), so Auto Produce makes it again
_SCENE_DROPS = {
    "keyframes": {"keyframeImage": None, "keyframeStatus": "idle", "keyframeError": None},
    "clips": {"videoClipUrl": None, "videoDurationSec": None, "videoRenderedNarrationText": None,
              "videoInteractionId": None, "videoStatus": "idle", "videoError": None},
    "voices": {"narrationAudio": None, "narrationDurationSec": None, "recordedNarrationText": None,
               "recordedPronunciationGuide": None, "oneTakeTrackId": None, "oneTakeStartSec": None,
               "oneTakeEndSec": None, "pauseAfterSec": None, "narrationStatus": "idle", "narrationError": None},
}


def archive_locale(archive_dir: str) -> str:
    """The audio locale an archive was saved in (its project's activeAudioLocale, as load_project opens it)."""
    try:
        with open(os.path.join(archive_dir, "project_manifest.json"), encoding="utf-8") as f:
            meta = (json.load(f) or {}).get("project") or {}
    except (OSError, ValueError) as e:
        raise ArchiveError(f"{archive_dir} has no readable project_manifest.json ({e})") from None
    loc = meta.get("activeAudioLocale")
    return loc if loc in LOCALES else "zh" if meta.get("language") == "zh" else "en"


def prune_media(project: dict, out_dir: str) -> list[str]:
    """Delete the copied media files the prepared project no longer refers to (what "remake" left out), so a run's
    folder holds none of the archive's files it does not use. -> the names deleted."""
    used = set()

    def walk(v):
        if isinstance(v, str) and v.startswith("media/"):
            used.add(v[len("media/"):])
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(project)
    folder = os.path.join(out_dir, "media")
    gone = sorted(n for n in (os.listdir(folder) if os.path.isdir(folder) else []) if n not in used)
    for n in gone:
        os.remove(os.path.join(folder, n))
    return gone


def prepare(project: dict, locale: str | None = None, remake=()) -> dict:
    """-> the project as a run starts from it: in `locale` (AudioLocaleSwitcher's switch, picture untouched; None:
    as saved) and without the assets of each kind in `remake` (REMAKE), which Auto Produce then makes again."""
    bad = [k for k in remake if k not in REMAKE]
    if bad:
        raise ArchiveError(f'"remake": unknown {", ".join(map(str, bad))} (choose from {", ".join(REMAKE)})')
    if locale and locale not in LOCALES:
        raise ArchiveError(f'"locale" must be one of {list(LOCALES)}, not {locale!r}')
    if locale and locale != get_project_audio_locale(project):
        project = switch_project_audio_locale(project, locale)
    project = json.loads(json.dumps(project))
    drop_assets(project, remake)
    return project


def drop_assets(project: dict, remake=()) -> dict:
    """Take the assets of each kind in `remake` (REMAKE) out of `project`, in place, so Auto Produce makes them again:
    an archive's (prepare) or a film's (a run's PAPERWING_REMAKE, manifest.remake_from_env). -> the project."""
    for kind in remake:
        for s in project["scenes"]:
            for k, v in _SCENE_DROPS.get(kind, {}).items():
                if v is None:
                    s.pop(k, None)
                else:
                    s[k] = v
        if kind == "voices":  # the active locale's One-Take chapters go with its takes, also in its saved bundle
            project.pop("masterNarrationTracks", None)
            bundle = (project.get("audioLocales") or {}).get(get_project_audio_locale(project))
            if bundle:
                bundle.pop("masterNarrationTracks", None)
                bundle.pop(TAKE_CHAPTERS, None)
                for saved in (bundle.get("scenes") or {}).values():
                    for k in AUDIO_FIELDS:
                        saved.pop(k, None)
        elif kind == "keyframes":  # the cover is a keyframe: Auto Produce takes the first new one, as with none
            project.pop("coverImage", None)
        elif kind == "sheets":
            for c in project.get("characters") or []:
                drop_sheet(c)
            project.pop("referenceSheetImage", None)
            project["referenceSheetStatus"] = "idle"
        elif kind == "music":
            for cue in (project.get("musicCues") or {}).values():
                cue.pop("audio", None)
                cue["status"] = "idle"
            project.pop("musicAudio", None)
            project["musicStatus"] = "idle"
    return project


def drop_sheet(character: dict) -> dict:
    """Take one character's sheet out, in place, so Auto Produce's sheet step draws it again: what drop_assets
    "sheets" does to every character, and a manifest's "recast" (paperwing/manifest.py) to one. -> the character."""
    character.pop("referenceSheetImage", None)
    character.pop("referenceSheetFrom", None)  # a locked_cast sheet's origin (studio.put_locked_sheets) goes with it
    character["referenceSheetStatus"] = "idle"
    return character
