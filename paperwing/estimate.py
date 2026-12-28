"""What a run would pay for, at list prices: the estimate a dry run prints, the studio shows before it starts a run
(paperwing/webapp/runs.py) and the Cloud Run service checks a Generate button against (paperwing/service.py).

Kept apart from paperwing/manifest.py, which needs the export (numpy, Skia), so the site's function, which has only
`requests`, can import it.
"""
from __future__ import annotations

import math

from .locales import is_locale_recorded, set_locale_script, switch_project_audio_locale
from .measure import compute_target_video_duration_sec, estimate_speech_seconds
from .moods import MUSIC_MOOD_ORDER, get_active_project_moods, get_mood_cue_track
from .pipeline import PAPERWING, story_beats
from .studio import STAGES, is_placeholder_custom_storyboard, is_scene_video_fresh, is_scene_voice_fresh

# Rough prices for estimates (genai.PRICES has the list prices; Omni and the voice session are estimated from runs).
CLIP_USD_PER_SEC = 12.0 * 5792 / 1e6
IMAGE_USD = 0.045
CUE_USD = 0.04
STORYBOARD_USD = 0.6
VOICE_SESSION_USD = 0.12
VOICE_TAKE_USD = 0.02  # one line recorded alone (Paperwing's Generate Voice): a TTS request, ~$0.003-0.01, with room


# The automatic review (paperwing/review.py), estimated the same way (its ledger records the real price)
REVIEW_CLIP_USD = 0.07  # one clip watched at JUDGE_FPS with its references
REVIEW_VOICE_USD = 0.03  # the narration call
REVIEW_STORY_USD = 0.03  # the story judge: text only
REVIEW_FILM_USD, REVIEW_FILM_USD_PER_MIN = 0.03, 0.04  # the film judge: the whole film at 1 frame a second, with sound
REVIEW_PAIR_USD = 2 * REVIEW_CLIP_USD  # review.compare: two clips of one beat side by side, with the sheets


def review_planned_usd(beats: int) -> float:
    """A review of a film of this many beats that is not made yet (about 10 s a beat, plus the title cards)."""
    return round(beats * REVIEW_CLIP_USD + REVIEW_VOICE_USD + REVIEW_STORY_USD + REVIEW_FILM_USD
                 + REVIEW_FILM_USD_PER_MIN * (beats * 10 + 6) / 60, 2)


def needs_storyboard(project: dict) -> bool:
    """No storyboard yet: no beats, or a new custom story's one placeholder beat (Auto Produce's own test)."""
    return not project.get("scenes") or is_placeholder_custom_storyboard(project)


DUB_CHAPTER_USD = 0.11  # one One-Take chapter: a TTS take (~$0.01 seen) and its alignment pass (~$0.015), with room
                       # for pickups; no image or video calls


CLIP_SEC = 11  # an Omni clip's length when its beat is not known yet: the r3 films' clips ran 9-12 s on average, most
              # of them 10-14 s (each is ceil(voice + 0.9 s)), not the 6-10 s the Director aims at


def new_beats(speech_sec: float) -> int:
    """How many beats the Director makes of a manuscript this long ("5 to 8 ... or more beats if the source manuscript
    is long"): every r3 rebuild came back with 7 or 8, from 48-67 s of speech (the pilots) and 131 s (the Tortoise,
    retold in 58 s). Past that, about one beat per 22 s of manuscript, as the Tortoise was condensed."""
    return 7 if speech_sec <= 7 * CLIP_SEC else max(8, round(speech_sec / (2 * CLIP_SEC)))


def storyboard_usd(beats: int | None = None) -> float:
    """At most what one storyboard costs (the Director's call and its search-grounding research): STORYBOARD_USD for up
    to 20 beats (a 7-beat storyboard has cost $0.15-0.30), more for a longer one, whose answer is longer."""
    return round(STORYBOARD_USD * max(1.0, (beats or 0) / 20), 4)


def estimate(project: dict, mode: str = "smart-complete", dub: list | tuple = (), stages=None,
             paperwing: str = PAPERWING, beats=None, clip_usd_per_sec: float | None = None,
             image_usd: float | None = None, kept=()) -> dict:
    """What a run of these stages (None: all) would pay for, at list prices: only what Auto Produce will make, i.e.
    what is missing or out of date (everything, in a fresh rebuild), not the film already made. A storyboard the run
    makes (a fresh rebuild, or a story without one) is priced as new_beats() beats of CLIP_SEC; a known beat's clip at
    its own target length (ceil(voice + 0.9 s) once voiced). `beats` (a run's "beats": a number, or "story") is how
    many beats a new storyboard is asked for; it changes nothing for a run that keeps its storyboard.
    `clip_usd_per_sec`: the price of a second of clip when another model makes the clips (models.toml; None: Omni's);
    `image_usd`: the price of a picture when another model draws them (models.toml; None: IMAGE_USD).
    `kept`: ids of characters whose sheet the run copies from another film (a manifest's locked_cast "sheet_from"), not
    drawn."""
    stages = tuple(stages or STAGES)
    lang = project["language"]
    fresh = mode == "fresh-rebuild"
    storyboard = "storyboard" in stages and (fresh or needs_storyboard(project))
    if storyboard:  # every asset is new: the Director's beats are not known yet
        n = (story_beats(project.get("sourceText") or "", lang) if beats == "story" else int(beats)) if beats else \
            new_beats(estimate_speech_seconds(project.get("sourceText") or "", lang))
        secs = [CLIP_SEC] * n
        voices = "voices" in stages
        sheets = max(0, len(project.get("characters") or []) + 3 - len(kept)) if "sheets" in stages else 0
        keyframes = n if "keyframes" in stages else 0
        video = n * CLIP_SEC if "videos" in stages else 0
        cues = len(MUSIC_MOOD_ORDER) if "music" in stages else 0
    else:  # Auto Produce's own targets (studio.run): what is missing or stale, everything in a fresh pass
        scenes = project.get("scenes") or []
        secs = [estimate_speech_seconds(s.get("narrationText") or "", lang) for s in scenes]
        active = [s for s in scenes if (s.get("narrationText") or "").strip()]
        voices = "voices" in stages and bool(active) and (fresh or not all(is_scene_voice_fresh(project, s)
                                                                           for s in active))
        chars = project.get("characters") or []
        sheets = 0
        if "sheets" in stages:
            sheets = sum(1 for c in chars if (fresh or not c.get("referenceSheetImage")) and c.get("id") not in kept) \
                if chars else int(fresh or not project.get("referenceSheetImage"))
        keyframes = 0
        if "keyframes" in stages:
            keyframes = len(scenes) if fresh else sum(1 for s in scenes if not s.get("keyframeImage"))
        video = 0
        if "videos" in stages:  # beats with a keyframe, or that get one in this run
            drawn = [s for s in scenes if s.get("keyframeImage") or "keyframes" in stages]
            video = sum(compute_target_video_duration_sec(s, "auto", lang, paperwing) for s in drawn
                        if fresh or not is_scene_video_fresh(s))
        cues = 0
        if "music" in stages:
            moods = get_active_project_moods(project) if scenes else []
            cues = len(moods) if fresh else sum(1 for m in moods if not get_mood_cue_track(project, m).get("audio"))
    images = sheets + keyframes
    usd = (storyboard_usd(n if beats else None) if storyboard else 0) + (VOICE_SESSION_USD if voices else 0) \
        + images * (IMAGE_USD if image_usd is None else image_usd) \
        + video * (CLIP_USD_PER_SEC if clip_usd_per_sec is None else clip_usd_per_sec) + cues * CUE_USD
    # a dub is one One-Take session per locale (chapters of <= 6 beats / ~55 s, TTS + alignment only), recorded after
    # the clips and only when not every beat of that locale has a take yet
    dub_usd = 0.0
    if "videos" in stages:
        entries = [d if isinstance(d, dict) else {"locale": d} for d in dub]
        todo = [d for d in entries if storyboard or not _dub_recorded(project, d["locale"], d.get("lines"),
                                                                      d.get("pronunciation"), d.get("takes") or ())]
        chapters = max(math.ceil(len(secs) / 6), math.ceil(sum(secs) / 55), 1)
        dub_usd = len(todo) * chapters * DUB_CHAPTER_USD
    return {"beats": len(secs), "storyboard": storyboard, "video_seconds": round(video), "images": images, "cues": cues,
            "dub_usd": round(dub_usd, 2), "usd": round(usd + dub_usd, 2)}


def _dub_recorded(project: dict, locale: str, lines: dict | None = None, guide: str | None = None,
                  alone=()) -> bool:
    """Every beat of this locale already has a take of its line (Studio.dub then records nothing), with the dub's own
    lines and guide if it gives them (set_locale_script); beats in `alone` are recorded alone (the dub's
    "voice_takes")."""
    if not project.get("scenes"):
        return False
    try:
        p = switch_project_audio_locale(project, locale)
        if lines or guide is not None:
            p = set_locale_script(p, lines, guide)
        return is_locale_recorded(p, guide=guide is not None, alone=alone)
    except (KeyError, TypeError):
        return False
