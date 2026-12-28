"""Audio locales: one picture, a narration per language. Ports src/utils/audioLocales.ts @ 32bc637.

A project keeps the active locale's script and narration on its scenes, as always, and every locale's own copy in
`audioLocales[<locale>]` (Paperwing's LocaleAudioBundle). Switching locale snapshots the outgoing one and restores (or,
the first time, seeds from `translationText`) the incoming one; keyframes, clips, cues and scene lengths are never
touched. The paid step, recording a locale's narration, is `Studio.record_one_take_dub` (AudioLocaleSwitcher's
"Record One-Take dub"). These functions are pure: they return a new project dict and leave the one given unchanged.
"""
from __future__ import annotations

import re
import time

LOCALES = ("en", "zh")
DEFAULT_VOICE = {"en": "Zephyr", "zh": "Kore"}

# LocaleSceneAudio: the per-scene fields a locale owns, then the port's own voice takes (voicetakes.py: a line
# recorded again alone, and the take the film plays), which are a locale's too, so a dub's takes never meet the
# picture's language's
SCENE_FIELDS = ("narrationText", "translationText", "narrationAudio", "narrationDurationSec", "recordedNarrationText",
                "recordedPronunciationGuide", "oneTakeTrackId", "oneTakeStartSec", "oneTakeEndSec", "pauseAfterSec",
                "pronunciationNotes", "voiceTakes", "voiceTake")
# cleared when a locale is entered for the first time
AUDIO_FIELDS = SCENE_FIELDS[2:]
# the project's own record of each One-Take chapter as recorded, kept once a take goes into it (voicetakes.py)
TAKE_CHAPTERS = "voiceTakeChapters"


def _now_ms() -> int:
    return int(time.time() * 1000)


def _defined(d: dict) -> dict:
    """A JS object as JSON keeps it: keys whose value is undefined are left out."""
    return {k: v for k, v in d.items() if v is not None}


def sanitize_archive_segment(raw, fallback: str) -> str:
    cleaned = re.sub(r"[^a-z0-9-_]+", "-", str(raw or "").lower())
    cleaned = re.sub(r"^-+|-+$", "", cleaned)[:64]
    return cleaned or fallback


def get_default_archive_ref(project: dict) -> dict:
    ref = project.get("archiveRef") or {}
    if ref.get("series") and ref.get("project"):
        return _defined({"series": sanitize_archive_segment(ref["series"], "custom"),
                         "project": sanitize_archive_segment(ref["project"], "story"), "autoSave": False,
                         "locked": bool(ref.get("locked")), "lastSyncedAt": ref.get("lastSyncedAt")})
    pid, slug = project.get("id"), project.get("slug")
    if pid == "pilot-kuafu" or slug == "kuafu-chases-the-sun":
        return {"series": "shanhaijing", "project": "kuafu", "autoSave": False}
    if pid == "pilot-jingwei" or slug == "jingwei-fills-the-sea":
        return {"series": "shanhaijing", "project": "jingwei", "autoSave": False}
    if pid == "pilot-caterpillar" or slug == "very-hungry-caterpillar":
        return {"series": "fables", "project": "very-hungry-caterpillar", "autoSave": False}
    if pid == "pilot-red-riding-hood" or slug == "little-red-riding-hood":
        return {"series": "fables", "project": "little-red-riding-hood", "autoSave": False}
    return {"series": "custom", "project": sanitize_archive_segment(slug or pid, "story"), "autoSave": False}


def get_project_audio_locale(project: dict) -> str:
    loc = project.get("activeAudioLocale")
    return loc if loc in LOCALES else project["language"]


def build_locale_bundle_from_active(project: dict) -> dict:
    scenes = {s["id"]: _defined({k: s.get(k) for k in SCENE_FIELDS}) for s in project["scenes"]}
    masters = project.get("masterNarrationTracks")
    chapters = project.get(TAKE_CHAPTERS)
    return _defined({"language": get_project_audio_locale(project), "voiceName": project.get("voiceName"),
                     "pronunciationGuide": project.get("pronunciationGuide"),
                     "masterNarrationTracks": dict(masters) if masters else None,
                     TAKE_CHAPTERS: dict(chapters) if chapters else None,
                     "scenes": scenes, "updatedAt": _now_ms()})


def snapshot_current_audio_locale(project: dict) -> dict:
    locale = get_project_audio_locale(project)
    return {**project, "activeAudioLocale": locale,
            "audioLocales": {**(project.get("audioLocales") or {}), locale: build_locale_bundle_from_active(project)}}


def has_locale_audio_recorded(project: dict, locale: str) -> bool:
    if get_project_audio_locale(project) == locale:
        return any(s.get("narrationAudio") for s in project["scenes"]) or bool(project.get("masterNarrationTracks"))
    bundle = (project.get("audioLocales") or {}).get(locale)
    if not bundle:
        return False
    if bundle.get("masterNarrationTracks"):
        return True
    return any((s or {}).get("narrationAudio") for s in (bundle.get("scenes") or {}).values())


def count_locale_recorded_beats(project: dict, locale: str) -> int:
    if get_project_audio_locale(project) == locale:
        return sum(1 for s in project["scenes"] if s.get("narrationAudio"))
    bundle = (project.get("audioLocales") or {}).get(locale)
    if not bundle:
        return 0
    saved = bundle.get("scenes") or {}
    return sum(1 for s in project["scenes"] if (saved.get(s["id"]) or {}).get("narrationAudio"))


def switch_project_audio_locale(project: dict, target: str, default_voice_for_new_locale: str | None = None) -> dict:
    """Picture-locked switch: snapshot the outgoing locale, then restore the target's script and audio (or, the first
    time, swap narrationText and translationText and clear the audio)."""
    if get_project_audio_locale(project) == target:
        return snapshot_current_audio_locale(project)
    snap = snapshot_current_audio_locale(project)
    existing = (snap.get("audioLocales") or {}).get(target)
    fallback_voice = default_voice_for_new_locale or ("Zephyr" if target == "en" else "Kore")
    scenes = []
    for scene in snap["scenes"]:
        saved = ((existing or {}).get("scenes") or {}).get(scene["id"])
        s = dict(scene)
        if saved:
            for k in SCENE_FIELDS:
                v = saved.get(k)
                if k == "translationText" and v is None:
                    v = scene["narrationText"]
                if v is None:
                    s.pop(k, None)
                else:
                    s[k] = v
            s["narrationStatus"] = "ready" if saved.get("narrationAudio") else "idle"
        else:  # first time in this locale: the translation becomes the line to record, the old line its caption
            s["narrationText"] = (scene.get("translationText") or "").strip() or scene["narrationText"]
            s["translationText"] = scene["narrationText"]
            for k in AUDIO_FIELDS:
                s.pop(k, None)
            s["narrationStatus"] = "idle"
        s.pop("narrationError", None)
        scenes.append(s)
    nxt = {**snap, "language": target, "activeAudioLocale": target,
           "voiceName": (existing or {}).get("voiceName") or fallback_voice,
           "pronunciationGuide": (existing or {}).get("pronunciationGuide")
           if (existing or {}).get("pronunciationGuide") is not None else "",
           "scenes": scenes, "updatedAt": _now_ms()}
    for key in ("masterNarrationTracks", TAKE_CHAPTERS):
        held = (existing or {}).get(key)
        if held:
            nxt[key] = dict(held)
        else:
            nxt.pop(key, None)
    return snapshot_current_audio_locale(nxt)


def is_locale_recorded(project: dict, guide: bool = False, alone=()) -> bool:
    """Port-only: every beat of the active locale with a line has a take of that line (what a manifest's "dub" checks
    before paying for one); with `guide`, a take recorded under the locale's current pronunciation guide too (a dub
    that gives its own guide, set_locale_script). Beats numbered in `alone` are left out: the dub records their
    lines alone (its "voice_takes", voicetakes.apply_dub)."""
    from .moods import normalize_pronunciation_guide
    active = [s for s in project["scenes"] if (s.get("narrationText") or "").strip() and s.get("index") not in alone]
    return bool(active) and all(
        s.get("narrationAudio") and s.get("recordedNarrationText") == s["narrationText"]
        and (not guide or s.get("recordedPronunciationGuide") == normalize_pronunciation_guide(
            project.get("pronunciationGuide"), s.get("pronunciationNotes")))
        for s in active)


def set_locale_script(project: dict, lines: dict | None = None, guide: str | None = None) -> dict:
    """Port-only (a manifest's "dub" entry with its own script): the active locale's lines ({beat number: line}) in
    place of those the switch brought up (the first time, the other language's captions), and its pronunciation guide
    (None: as it is). A beat keeps its old take until the dub is recorded again: is_locale_recorded then says the
    locale is not recorded. The captions (translationText) and the picture are untouched."""
    lines = lines or {}
    scenes = [{**s, "narrationText": lines[s.get("index")]} if s.get("index") in lines else s
              for s in project["scenes"]]
    nxt = {**project, "scenes": scenes}
    if guide is not None:
        nxt["pronunciationGuide"] = guide
    return snapshot_current_audio_locale(nxt)
