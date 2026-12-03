"""Port of Paperwing's src/utils/musicMoods.ts and src/utils/pronunciationGuide.ts."""
from __future__ import annotations

import re

from .pipeline import js_round

MUSIC_MOOD_ORDER = ["heroic-warm", "somber-tense", "joyful-finale"]


def normalize_scene_music_mood(value) -> str:
    return value if value in ("somber-tense", "joyful-finale", "heroic-warm") else "heroic-warm"


def get_scene_music_mood(scene: dict) -> str:
    return normalize_scene_music_mood(scene.get("musicMood"))


def derive_default_mood_prompt(base: str, mood: str, language: str) -> str:
    clean = (base or "").strip()
    ensemble = ("gentle Chinese guzheng, warm bamboo flute, soft chamber strings, and light wooden percussion"
                if language == "zh" else
                "warm wooden glockenspiel, soft clarinet, gentle harp, and delicate pizzicato strings")
    core = clean or f"Acoustic children storybook chamber score with {ensemble}"
    if mood == "somber-tense":
        return (f"Poignant, hushed minor-key acoustic storybook chamber variation rooted in the same instrumental palette "
                f"({core}): slow reflective legato phrasing, sustained low strings or resonant solo flute/guzheng, tender "
                f"dramatic tension and emotional restraint, zero bouncy percussion, no vocals, 30 seconds loopable.")
    if mood == "joyful-finale":
        return (f"Radiant, heartwarming acoustic storybook finale rooted in the same instrumental palette ({core}): "
                f"blooming major-key resolution, shimmering delicate glockenspiel and woodwinds, peaceful uplifting wonder, "
                f"soft dynamics under narration, no vocals, 30 seconds loopable.")
    return (f"{core} Warm, curious, gently rhythmic storybook pulse for opening and journey scenes, soft dynamics under "
            f"narration, no vocals, 30 seconds loopable.")


def get_active_project_moods(project: dict) -> list[str]:
    used = {get_scene_music_mood(s) for s in project["scenes"]}
    ordered = [m for m in MUSIC_MOOD_ORDER if m in used]
    return ordered or ["heroic-warm"]


def get_mood_cue_track(project: dict, mood: str) -> dict:
    cues = project.get("musicCues") or {}
    existing = cues.get(mood)
    if existing:
        return {**existing, "prompt": existing.get("prompt") or derive_default_mood_prompt(
            project.get("musicPrompt", ""), mood, project["language"])}
    any_audio = any(c and c.get("audio") for c in cues.values())
    if mood == "heroic-warm" and not any_audio and project.get("musicAudio"):
        return {"prompt": project.get("musicPrompt") or derive_default_mood_prompt("", mood, project["language"]),
                "audio": project["musicAudio"], "status": project.get("musicStatus") or "ready",
                "error": project.get("musicError")}
    return {"prompt": derive_default_mood_prompt(project.get("musicPrompt", ""), mood, project["language"]),
            "status": "idle"}


def resolve_audio_for_mood(project: dict, mood: str) -> dict | None:
    cues = project.get("musicCues") or {}
    exact = (cues.get(mood) or {}).get("audio")
    if exact:
        return {"key": mood, "url": exact}
    if project.get("musicAudio"):
        return {"key": "legacy-default", "url": project["musicAudio"]}
    for m in MUSIC_MOOD_ORDER:
        c = (cues.get(m) or {}).get("audio")
        if c:
            return {"key": m, "url": c}
    return None


def compute_music_transition_profile(from_mood, to_mood) -> dict:
    a = normalize_scene_music_mood(from_mood)
    b = normalize_scene_music_mood(to_mood)
    if not from_mood or a == b:
        return {"kind": "hold", "fadeOutSec": 0.45, "dipHoldSec": 0, "fadeInSec": 0.45, "preLeadSec": 0}
    if a == "somber-tense" or b == "somber-tense":
        return {"kind": "v-fade", "fadeOutSec": 1.45, "dipHoldSec": 0.35, "fadeInSec": 1.85, "preLeadSec": 1.0}
    return {"kind": "crossfade", "fadeOutSec": 2.2, "dipHoldSec": 0, "fadeInSec": 2.2, "preLeadSec": 0.75}


def compute_natural_scene_pause_sec(scene: dict, next_scene: dict | None) -> float:
    p = scene.get("pauseAfterSec")
    if isinstance(p, (int, float)):
        return max(0.35, min(1.65, js_round(p * 100) / 100))
    if not next_scene:
        return 0.95
    a, b = get_scene_music_mood(scene), get_scene_music_mood(next_scene)
    if a != b and (a == "somber-tense" or b == "somber-tense"):
        return 1.15
    if a != b and b == "joyful-finale":
        return 1.1
    ca = scene.get("characterIds") or []
    cb = next_scene.get("characterIds") or []
    changed = bool(ca) and bool(cb) and not any(i in cb for i in ca)
    if scene.get("backgroundTone") != next_scene.get("backgroundTone") or changed:
        return 0.9
    return 0.55


# --------------------------------------------------------------------------- pronunciation guide


def normalize_pronunciation_guide(project_guide: str | None, scene_notes: str | None) -> str:
    return "\n".join(s.strip() for s in [project_guide or "", scene_notes or ""] if s.strip())


def parse_pronunciation_guide(guide: str | None) -> dict:
    overrides, hints = [], []
    if not guide or not guide.strip():
        return {"overrides": overrides, "phoneticHints": hints}
    for entry in (s.strip() for s in re.split(r"[,，;；\n]+", guide)):
        if not entry:
            continue
        m = re.match(r"^(.+?)\s*(?:=|＝|->|→|⇒)\s*(.+)$", entry)
        if m:
            a, b = m.group(1).strip(), m.group(2).strip()
            if a and b:
                overrides.append({"from": a, "to": b})
            continue
        hints.append(entry)
    return {"overrides": overrides, "phoneticHints": hints}


def preview_scene_pronunciation(text: str, guide: str | None) -> dict:
    g = parse_pronunciation_guide(guide)
    spoken, matched = text, []
    for ov in g["overrides"]:
        if ov["from"] in spoken:
            spoken = ov["to"].join(spoken.split(ov["from"]))
            matched.append(ov)

    def hint_hit(h):
        m = re.match(r"^([^\s(（:：]+)", h)
        term = m.group(1).strip() if m else ""
        return (term in text) if term else True
    hints = [h for h in g["phoneticHints"] if hint_hit(h)]
    return {"spokenText": spoken, "matchedOverrides": matched, "matchedHints": hints,
            "isAffected": bool(matched or hints)}


def is_scene_pronunciation_outdated(narration_text: str, has_audio: bool, recorded_guide: str | None,
                                    current_guide: str) -> bool:
    """pronunciationGuide.ts isScenePronunciationOutdated."""
    if not has_audio:
        return False
    recorded, current = (recorded_guide or "").strip(), current_guide.strip()
    if recorded == current:
        return False
    cur, prev = preview_scene_pronunciation(narration_text, current), preview_scene_pronunciation(narration_text, recorded)
    if not cur["isAffected"] and not prev["isAffected"]:
        return False
    if cur["spokenText"] != prev["spokenText"]:
        return True
    return "|".join(cur["matchedHints"]) != "|".join(prev["matchedHints"])
