"""Make a film from a Paperwing manifest (paperwing/runs/*.json): `python -m paperwing make`, which every film run on
Cloud Run uses (paperwing/job.py).

    {
      "kind": "paperwing",
      "pilot": "pilot-jingwei",                       # one of Paperwing's pilots, with its own storyboard
      "custom": {"title": "...", "nativeTitle": "...", "language": "en", "source": "tortoise_and_hare.txt"},
      "archive": "aistudio/kuafu",                    # a Paperwing Studio archive (the folder Paperwing's Drive panel
                                                      # writes, e.g. a film made on AI Studio): the film starts from
                                                      # its story, cast, sheets, voices, keyframes, clips and music
      "locale": "zh",                                 # with "archive": the audio locale to work in (absent: the one
                                                      # the archive was saved in)
      "remake": ["clips"],                            # with "archive": what the run makes again instead of taking it
                                                      # from the archive: voices, sheets, keyframes, clips, music
      "mode": "fresh-rebuild",                        # Auto Produce mode: "smart-complete" (default) keeps a pilot's
                                                      # storyboard; "fresh-rebuild" re-runs the Director on the
                                                      # manuscript and makes everything new (first run only)
      "budget_usd": 12,                               # stop starting paid calls past this spend (required)
      "minutes": 150,                                 # ... or after this long, so the run can save and be resumed
                                                      # (required; PAPERWING_MINUTES overrides it)
      "export": true,                                 # render the film (WebM as Paperwing exports it, plus MP4)
      "dub": ["en"],                                  # optional: after the main stages, record each listed audio
                                                      # locale's One-Take narration over the same picture and export
                                                      # it as master_<locale>.webm/.mp4; an entry may also be
                                                      # {"locale": "en", "voice": "Puck"}
      "parallel": 4,                                  # optional: the most paid steps in flight at once (1-8; absent,
                                                      # 0 or 1: one at a time, as Paperwing). PAPERWING_PARALLEL
                                                      # overrides it
      "clips": ["no-sheets", "settle"],               # optional: changes to the Omni clip request (absent: Paperwing's
                                                      # request). PAPERWING_CLIPS overrides it
      "paperwing": "b6556b2",                         # optional: send the requests of Paperwing as it was on Nov 30
                                                      # (absent: 32bc637, the version this port follows)
      "pronunciation": "夸父 (Kuā Fù: ...)",          # optional: Paperwing's Pronunciation Guide for the film's own
                                                      # language, set on the project at the start of every run
      "review": true                                  # optional: check the film when the run ends (paperwing/review.py;
                                                      # "free": only the checks that cost nothing). PAPERWING_REVIEW
                                                      # overrides it
    }

Give one of "pilot", "custom" ("source" is relative to the manifest) or "archive" (a folder, relative to the
manifest; paperwing/archive.py opens it as Paperwing's "Load from Drive" does, then switches to "locale" and leaves out
what "remake" names; a file the folder lacks is left out too, so Auto Produce makes it). A paid run needs "budget_usd" and "minutes",
both above 0 (a dry run only warns without them). The output folder holds project.json, media/,
spend.json and the film; running the manifest again resumes and pays only for what is missing (a fresh rebuild that
stopped part-way continues as "smart-complete", so nothing already made is paid for twice; a dub whose every beat is
already recorded is not recorded again).

PAPERWING_STAGES (environment; the Cloud Run workflow's `stages` input) limits a run to some of Auto Produce's
stages, e.g. "storyboard voices sheets keyframes music" (everything before the clips) or "videos" (the clips). Unset, a
run is Auto Produce's whole order, exactly as Paperwing runs it; set, the chosen stages still run in that order and
the rest are skipped (a deviation, off unless set: docs/ARCHITECTURE.md, "Deviations"). A story that has no
storyboard yet (a new custom story's one placeholder beat) refuses stages without "storyboard". A fresh rebuild of
stages without "storyboard" is recorded in the project once it starts paying, so a re-run continues as
"smart-complete"; the first run that includes the storyboard still rebuilds it.

"parallel" (or PAPERWING_PARALLEL, environment, which overrides it: a whole number from 1 to 8) runs independent paid
steps at the same time, at most that many at once: the cast sheets after the first one drawn, then the keyframes in
their usual order with each beat's clip started as soon as its keyframe is drawn and the mood cues beside them. The
requests are Paperwing's, only sent sooner; the budget check counts the calls in flight. Absent, 0 or 1, a run is
Paperwing's one step at a time (studio.run's `parallel`; a deviation, off unless set: docs/ARCHITECTURE.md,
"Deviations").

PAPERWING_RETAKE (environment; the Cloud Run workflow's `retake` input; `make --retake`) names beats, e.g. "8" or
"3 8", whose clips the run makes again: it drops each one's clip from the project before the run, so Auto Produce's
"Complete Missing Steps" animates it again from its keyframe, with the same request as the clip it replaces (one paid
clip a beat), and the film is rendered again. For a clip that drifted off-model, as Paperwing's per-beat Regenerate
does. The beats must exist and have a keyframe; a fresh rebuild, which makes every clip again anyway, and stages
without "videos" refuse it. Unset, nothing changes (a deviation, off unless set: docs/ARCHITECTURE.md, "Deviations").

"clips" (or PAPERWING_CLIPS, environment, the Cloud Run workflow's `clips` input, which overrides it when set; `make
--clips`) changes how each beat's Omni clip is asked for, for clips that drift into the character sheets: "no-sheets"
sends Omni only the keyframe, not the tagged characters' reference sheets (their written descriptions still go), and
"settle" asks for the choreography to finish by about two thirds of the clip and the final pose to be held, in place
of Paperwing's "keep moving for the full N seconds". Absent, each clip is Paperwing's request (a deviation, off unless
set: docs/ARCHITECTURE.md, "Deviations"). Only clips made by the run change: give "retake" for clips already made.

"pronunciation" is the text of Paperwing's Pronunciation Guide (the field in its story stage) for the language the film is
made in, in Paperwing's own form: entries separated by commas, semicolons or new lines, "A = B" reading B wherever the
narration has A, and any other entry sent to the voice as a hint ("Pronunciation guidance (follow exact readings and
tones): ..."), so a hint must not itself contain a comma. Each run sets it on the project before Auto Produce starts,
as an owner types it into Paperwing; Auto Produce then records the voiceover again (one One-Take, as Paperwing does
when any beat's reading has changed) and keeps the pictures and clips, whose lines are unchanged. Absent, the project
keeps the guide it has (a pilot's, an archive's, or one set by an earlier run).

"review" (or PAPERWING_REVIEW, environment, the Cloud Run workflow's `review` input, which overrides it: "on", "free",
"only" or "off") reviews the film when the run ends (paperwing/review.py): free checks of every clip (a frame of the
character sheet or a hard cut inside a shot, a clip that does not open on its keyframe, a clip shorter than the film
shows it) and, unless "free", a Gemini judge that watches each clip against its keyframe and sheets and listens to a
Chinese film's names, about $0.07 a clip. It writes review.json (a version keeps it; the site shows its summary); it
changes nothing in the film and sends no request of Paperwing's. "only" reviews the film as it is, without Auto
Produce, export or dubs. Absent, nothing is reviewed (not part of Paperwing; docs/ARCHITECTURE.md, "Automatic review").

"paperwing": "b6556b2" sends the requests of Paperwing as it was on Nov 30 (b6556b2), the code AI Studio's own Kuafu
was made with, in place of 32bc637's: its storyboard (the Director's older instructions and schema, the model's own
beat lengths, long beats split in ~10 s parts), its narration style and one-take chapters (up to ~65 s), "facial
structure" in the keyframe's identity lock, and clips of the voiceover plus 1.0 s (not 0.9 s). Everything else was
the same on Nov 30. For comparing our films with AI Studio's; absent, a run is 32bc637's (docs/ARCHITECTURE.md,
"Deviations").
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time

import math

from .genai import Client, Ledger, StopRun
from .locales import LOCALES, get_project_audio_locale, is_locale_recorded, switch_project_audio_locale
from .measure import compute_target_video_duration_sec, estimate_speech_seconds
from .pipeline import PAPERWING, PAPERWING_VERSIONS
from .moods import MUSIC_MOOD_ORDER, get_active_project_moods, get_mood_cue_track
from .studio import MODES, STAGES, Studio, custom_project, is_placeholder_custom_storyboard, is_scene_video_fresh, \
    is_scene_voice_fresh, now_ms, pilot_project, run as run_studio
from . import archive as A
from . import review as R

# Rough prices for estimates (genai.PRICES has the list prices; Omni and the voice session are estimated from runs).
CLIP_USD_PER_SEC = 12.0 * 5792 / 1e6
IMAGE_USD = 0.045
CUE_USD = 0.04
STORYBOARD_USD = 0.6
VOICE_SESSION_USD = 0.12


class ManifestError(Exception):
    pass


REVIEW_MODES = ("off", "on", "free", "only")


def review_from(m: dict, env=None) -> str:
    """-> "off", "on" (free checks and the judge after the run), "free" (free checks only) or "only" (review the film
    as it is, nothing else): PAPERWING_REVIEW when set, else the manifest's "review" (true, "free", false or absent)."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_REVIEW") or "").strip().lower()
    if raw:
        if raw not in REVIEW_MODES:
            raise ManifestError(f"PAPERWING_REVIEW: {raw!r} is not one of {', '.join(REVIEW_MODES)}")
        return raw
    v = m.get("review")
    if v in (None, False):
        return "off"
    if v is True or v == "on":
        return "on"
    if v == "free":
        return "free"
    raise ManifestError('"review" must be true, "free" or false')


def stages_from_env(env=None) -> tuple[str, ...] | None:
    """PAPERWING_STAGES as Auto Produce stages in Paperwing's order, or None (all of them, unchanged)."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_STAGES") or "").replace(",", " ").split()
    if not raw:
        return None
    bad = [x for x in raw if x not in STAGES]
    if bad:
        raise ManifestError(f"PAPERWING_STAGES: unknown stage {', '.join(bad)} (stages: {', '.join(STAGES)})")
    return tuple(s for s in STAGES if s in raw)


def retake_from_env(env=None) -> tuple[int, ...] | None:
    """PAPERWING_RETAKE as beat numbers (as the studio and the run's log number them, from 1), or None."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_RETAKE") or "").replace(",", " ").split()
    if not raw:
        return None
    bad = [x for x in raw if not (x.isascii() and x.isdigit() and 1 <= int(x) <= 999)]
    if bad:
        raise ManifestError(f"PAPERWING_RETAKE: not a beat number: {', '.join(bad)} (e.g. \"8\" or \"3 8\")")
    return tuple(sorted({int(x) for x in raw}))


# what a retake drops from a beat, so Auto Produce's clip step (studio.wants_clip) animates it again
RETAKE_DROPS = {"videoClipUrl": None, "videoDurationSec": None, "videoRenderedNarrationText": None,
                "videoInteractionId": None, "videoError": None, "videoStatus": "idle"}


def retake_scenes(project: dict, beats, mode: str, stages=None) -> list[dict]:
    """The scenes of the beats a run retakes (PAPERWING_RETAKE), checked; raises ManifestError."""
    if mode == "fresh-rebuild":
        raise ManifestError("PAPERWING_RETAKE is for a film that has been made: this run is a fresh rebuild, which "
                            "makes every clip again anyway")
    if stages and "videos" not in stages:
        raise ManifestError(f"PAPERWING_RETAKE needs the videos stage (this run's stages: {' '.join(stages)})")
    scenes = {s.get("index"): s for s in project.get("scenes") or []}
    unknown = [str(b) for b in beats if b not in scenes]
    if unknown:
        raise ManifestError(f"PAPERWING_RETAKE: {project.get('title')} has no beat {', '.join(unknown)} "
                            f"(its beats: {', '.join(str(i) for i in sorted(k for k in scenes if k is not None))})")
    bare = [str(b) for b in beats if not scenes[b].get("keyframeImage")]
    if bare:
        raise ManifestError(f"PAPERWING_RETAKE: beat {', '.join(bare)} has no keyframe to animate")
    return [scenes[b] for b in beats]


MAX_PARALLEL = 8  # paid steps in flight at once, at most: a clip pool this wide keeps up with one keyframe at a time


def parallel_from(m: dict, env=None, given=None) -> int:
    """-> the most paid steps a run has in flight at once: `given` (the command line's --parallel), else
    PAPERWING_PARALLEL, else the manifest's "parallel", else 1 (one at a time, as Paperwing). The command line and the
    environment take a whole number from 1 to 8; the manifest also 0, which, like 1, is one at a time."""
    def whole(v, lo: int, where: str) -> int:
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= MAX_PARALLEL:
            raise ManifestError(f"{where} must be a whole number from {lo} to {MAX_PARALLEL}: the most paid steps in "
                                f"flight at once (got {v!r})")
        return max(1, v)
    if given is not None:
        return whole(given, 1, "--parallel")
    raw = ((env if env is not None else os.environ).get("PAPERWING_PARALLEL") or "").strip()
    if raw:
        return whole(int(raw) if re.fullmatch(r"[0-9]+", raw) else raw, 1, "PAPERWING_PARALLEL")
    if m.get("parallel") is None:
        return 1
    return whole(m["parallel"], 0, 'the manifest\'s "parallel"')  # JSON: a number, not a string of one


CLIP_WORDS = ("no-sheets", "settle")  # the clip request's opt-in changes (clips_from); none: Paperwing's request


def clip_words(raw, where: str) -> tuple[str, ...]:
    """'no-sheets settle' (or a JSON list of the words) -> the words, sorted; refuses any other word."""
    if raw is None:
        return ()
    if isinstance(raw, str):
        words = [w for w in re.split(r"[\s,]+", raw) if w]
    elif isinstance(raw, list) and all(isinstance(w, str) for w in raw):
        words = [w.strip() for w in raw if w.strip()]
    else:
        raise ManifestError(f"{where} must be a list of clip options ({', '.join(CLIP_WORDS)}), got {raw!r}")
    bad = [w for w in words if w not in CLIP_WORDS]
    if bad:
        raise ManifestError(f"{where}: not a clip option: {', '.join(bad)} (options: {', '.join(CLIP_WORDS)})")
    return tuple(sorted(set(words)))


def clips_from(m: dict, env=None, given: str | None = None) -> dict:
    """-> how each beat's Omni clip is asked for: {"sheets": bool, "settle": bool}. `given` (the command line's --clips,
    "" for none) overrides PAPERWING_CLIPS (environment, the Cloud Run workflow's `clips` input), which overrides the
    manifest's "clips" when set; all are words from CLIP_WORDS, e.g. "no-sheets settle". None: {"sheets": True,
    "settle": False}, Paperwing's request (studio.Studio.clips)."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_CLIPS") or "").strip()
    if given is not None:
        words = clip_words(given, "--clips")
    elif raw:
        words = clip_words(raw, "PAPERWING_CLIPS")
    else:
        words = clip_words(m.get("clips"), 'the manifest\'s "clips"')
    return {"sheets": "no-sheets" not in words, "settle": "settle" in words}


def paperwing_from(m: dict) -> str:
    """-> the Paperwing whose requests a run sends: the manifest's "paperwing", or PAPERWING (32bc637) without one."""
    version = m.get("paperwing", PAPERWING)
    if version not in PAPERWING_VERSIONS:
        raise ManifestError(f'"paperwing" must be one of {list(PAPERWING_VERSIONS)}, not {version!r}')
    return version


def clips_text(clips: dict) -> str:
    """The clip options a run uses, in CLIP_WORDS' words ("" for Paperwing's request)."""
    return " ".join(w for w, on in (("no-sheets", not clips["sheets"]), ("settle", clips["settle"])) if on)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("kind") != "paperwing":
        raise ManifestError("not a paperwing manifest")
    if sum(bool(m.get(k)) for k in ("pilot", "custom", "archive")) != 1:
        raise ManifestError('give exactly one of "pilot", "custom" or "archive"')
    if m.get("mode", "smart-complete") not in MODES:
        raise ManifestError(f'"mode" must be one of {list(MODES)}')
    parallel_from(m, env={})  # the manifest's own "parallel", checked even when the environment overrides it
    clips_from(m, env={})  # the manifest's own "clips", likewise
    paperwing_from(m)
    review_from(m, env={})  # the manifest's own "review"
    if "pronunciation" in m and not isinstance(m["pronunciation"], str):
        raise ManifestError('"pronunciation" must be text: Paperwing\'s Pronunciation Guide')
    m["_dir"] = os.path.dirname(os.path.abspath(path))
    if m.get("archive"):
        m["_archive"] = os.path.normpath(os.path.join(m["_dir"], m["archive"]))
        if not os.path.isfile(os.path.join(m["_archive"], "project_manifest.json")):
            raise ManifestError(f'"archive": {m["archive"]} is not a Paperwing Studio archive (no project_manifest.json)')
        remake = m.get("remake") or []
        if not isinstance(remake, list) or any(k not in A.REMAKE for k in remake):
            raise ManifestError(f'"remake" must be a list of {", ".join(A.REMAKE)}')
        if m.get("locale") is not None and m["locale"] not in LOCALES:
            raise ManifestError(f'"locale" must be one of {list(LOCALES)}')
    elif m.get("remake") or m.get("locale"):
        raise ManifestError('"remake" and "locale" go with "archive"')
    m["_dub"] = dubs(m)
    return m


def caps(m: dict, env=None) -> tuple[float, float]:
    """-> (budget_usd, minutes) for a paid run: the manifest's spend cap and time limit (PAPERWING_MINUTES overrides
    the time limit). Both must be numbers above 0; without them a run would start paid calls with no cap."""
    def positive(field: str, v, where: str = "the manifest"):
        if v is None:
            raise ManifestError(f'{where} has no "{field}": a paid run needs a spend cap ("budget_usd") and a time '
                                f'limit ("minutes"), both above 0')
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < float("inf"):
            raise ManifestError(f'"{field}" must be a number above 0 (got {v!r} in {where})')
        return float(v)
    budget = positive("budget_usd", m.get("budget_usd"))
    minutes = positive("minutes", m.get("minutes"))
    override = ((env if env is not None else os.environ).get("PAPERWING_MINUTES") or "").strip()
    if override:
        try:
            value = float(override)
        except ValueError:
            value = override
        minutes = positive("minutes", value, "PAPERWING_MINUTES")
    return budget, minutes


def base_locale(m: dict) -> str:
    """The language the film's picture is made in: the pilot's, the custom story's, or the archive's ("locale", else
    the one it was saved in)."""
    if m.get("archive"):
        return m.get("locale") or A.archive_locale(m["_archive"])
    return pilot_project(m["pilot"])["language"] if m.get("pilot") else m["custom"].get("language", "en")


def dubs(m: dict) -> list[dict]:
    """The manifest's "dub" entries as [{"locale", "voice"}]."""
    raw = m.get("dub") or []
    if not isinstance(raw, list):
        raise ManifestError('"dub" must be a list of locales, e.g. ["en"]')
    out, base = [], base_locale(m)
    for d in raw:
        d = {"locale": d} if isinstance(d, str) else dict(d) if isinstance(d, dict) else {}
        loc = d.get("locale")
        if loc not in LOCALES:
            raise ManifestError(f'"dub" locales must be among {list(LOCALES)}')
        if loc == base:
            raise ManifestError(f'"dub": {loc} is the language the film is made in')
        if any(o["locale"] == loc for o in out):
            raise ManifestError(f'"dub": {loc} is listed twice')
        out.append({"locale": loc, "voice": d.get("voice")})
    return out


def new_project(m: dict, out_dir: str | None = None) -> dict:
    """The project a manifest's first run starts from. An archive's media is copied into out_dir/media (required)."""
    if m.get("archive"):
        if not out_dir:
            raise ManifestError('a manifest with "archive" needs an output folder for the archive\'s media')
        try:
            project = A.prepare(A.load_project(m["_archive"], out_dir), base_locale(m), m.get("remake") or ())
            A.prune_media(project, out_dir)
            return project
        except A.ArchiveError as e:
            raise ManifestError(str(e)) from None
    if m.get("pilot"):
        return pilot_project(m["pilot"])
    c = m["custom"]
    with open(os.path.join(m["_dir"], c["source"]), encoding="utf-8") as f:
        text = f.read().strip()
    return custom_project(c["title"], c.get("nativeTitle") or c["title"], c.get("language", "en"), text)


def _patch(s: dict, patch: dict):
    """Studio.update_scene's patch on a scene dict: None removes the key."""
    for k, v in patch.items():
        if v is None:
            s.pop(k, None)
        else:
            s[k] = v


def run_mode(m: dict, project: dict, stages=None) -> str:
    """The manifest's Auto Produce mode for a run of these stages (None: all): a fresh rebuild happens once per output
    folder. The project records it (`autoProduce`) when the rebuilt storyboard lands, or, for a run whose stages leave
    out the storyboard, as soon as that run starts paying; later runs continue as "smart-complete". A fresh pass that
    left out the storyboard does not count for a run that includes it: that run still has the Director rebuild it."""
    mode = m.get("mode", "smart-complete")
    done = project.get("autoProduce") or {}
    if mode == "fresh-rebuild" and done.get("mode") == "fresh-rebuild":
        if "storyboardAt" in done or "storyboard" not in (stages or STAGES):
            return "smart-complete"
    return mode


def needs_storyboard(project: dict) -> bool:
    """No storyboard yet: no beats, or a new custom story's one placeholder beat (Auto Produce's own test)."""
    return not project.get("scenes") or is_placeholder_custom_storyboard(project)


def _record_fresh_pass(studio: Studio, ledger: Ledger, stages) -> None:
    """A fresh rebuild of stages without the storyboard: record it in the project with the run's first paid call, so a
    re-run of the manifest continues as "smart-complete" instead of paying for every asset of those stages again."""
    def mark(_rec):  # from whichever thread made the call (studio.run's `parallel`): under the studio's lock
        with studio.lock:
            if (studio.p.get("autoProduce") or {}).get("mode") != "fresh-rebuild":
                studio.p["autoProduce"] = {"mode": "fresh-rebuild", "stages": list(stages), "startedAt": now_ms()}
                studio.save()
    ledger.on_record = mark


DUB_CHAPTER_USD = 0.11  # one One-Take chapter: a TTS take (~$0.01 seen) and its alignment pass (~$0.015), with room
                       # for pickups; no image or video calls


CLIP_SEC = 11  # an Omni clip's length when its beat is not known yet: the r3 films' clips ran 9-12 s on average, most
              # of them 10-14 s (each is ceil(voice + 0.9 s)), not the 6-10 s the Director aims at


def new_beats(speech_sec: float) -> int:
    """How many beats the Director makes of a manuscript this long ("5 to 8 ... or more beats if the source manuscript
    is long"): every r3 rebuild came back with 7 or 8, from 48-67 s of speech (the pilots) and 131 s (the Tortoise,
    retold in 58 s). Past that, about one beat per 22 s of manuscript, as the Tortoise was condensed."""
    return 7 if speech_sec <= 7 * CLIP_SEC else max(8, round(speech_sec / (2 * CLIP_SEC)))


def estimate(project: dict, mode: str = "smart-complete", dub: list | tuple = (), stages=None,
             paperwing: str = PAPERWING) -> dict:
    """What a run of these stages (None: all) would pay for, at list prices: only what Auto Produce will make, i.e.
    what is missing or out of date (everything, in a fresh rebuild), not the film already made. A storyboard the run
    makes (a fresh rebuild, or a story without one) is priced as new_beats() beats of CLIP_SEC; a known beat's clip at
    its own target length (ceil(voice + 0.9 s) once voiced)."""
    stages = tuple(stages or STAGES)
    lang = project["language"]
    fresh = mode == "fresh-rebuild"
    storyboard = "storyboard" in stages and (fresh or needs_storyboard(project))
    if storyboard:  # every asset is new: the Director's beats are not known yet
        n = new_beats(estimate_speech_seconds(project.get("sourceText") or "", lang))
        secs = [CLIP_SEC] * n
        voices = "voices" in stages
        sheets = len(project.get("characters") or []) + 3 if "sheets" in stages else 0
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
            sheets = (len(chars) if fresh else sum(1 for c in chars if not c.get("referenceSheetImage"))) if chars \
                else int(fresh or not project.get("referenceSheetImage"))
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
    usd = (STORYBOARD_USD if storyboard else 0) + (VOICE_SESSION_USD if voices else 0) + images * IMAGE_USD \
        + video * CLIP_USD_PER_SEC + cues * CUE_USD
    # a dub is one One-Take session per locale (chapters of <= 6 beats / ~55 s, TTS + alignment only), recorded after
    # the clips and only when not every beat of that locale has a take yet
    dub_usd = 0.0
    if "videos" in stages:
        locales = [d.get("locale") if isinstance(d, dict) else d for d in dub]
        todo = [loc for loc in locales if storyboard or not _dub_recorded(project, loc)]
        chapters = max(math.ceil(len(secs) / 6), math.ceil(sum(secs) / 55), 1)
        dub_usd = len(todo) * chapters * DUB_CHAPTER_USD
    return {"beats": len(secs), "storyboard": storyboard, "video_seconds": round(video), "images": images, "cues": cues,
            "dub_usd": round(dub_usd, 2), "usd": round(usd + dub_usd, 2)}


def _dub_recorded(project: dict, locale: str) -> bool:
    """Every beat of this locale already has a take of its line (Studio.dub then records nothing)."""
    if not project.get("scenes"):
        return False
    try:
        return is_locale_recorded(switch_project_audio_locale(project, locale))
    except (KeyError, TypeError):
        return False


def run(manifest_path: str, out_dir: str, dry_run: bool = False, api_key: str | None = None, log=print,
        parallel: int | None = None, retake=None, clips: str | None = None) -> dict:
    """Run a manifest. `parallel` (the command line's --parallel) overrides PAPERWING_PARALLEL and the manifest's
    "parallel" (parallel_from); `retake` (beat numbers, the command line's --retake) overrides PAPERWING_RETAKE;
    `clips` (the command line's --clips) overrides PAPERWING_CLIPS and the manifest's "clips" (clips_from)."""
    m = load(manifest_path)
    width = parallel_from(m, given=parallel)
    clips = clips_from(m, given=clips)
    version = paperwing_from(m)
    checking = review_from(m)
    os.makedirs(out_dir, exist_ok=True)
    pj = os.path.join(out_dir, "project.json")
    fresh = not os.path.isfile(pj)
    if checking == "only":
        return _review_only(m, out_dir, fresh, dry_run, api_key, log, retake)
    if fresh and dry_run and m.get("archive"):  # a dry run writes nothing: open the archive in a scratch folder
        with tempfile.TemporaryDirectory(prefix="paperwing-archive-") as tmp:
            project = new_project(m, tmp)
    else:
        project = new_project(m, out_dir) if fresh else json.load(open(pj, encoding="utf-8"))
    base = base_locale(m)
    if "pronunciation" in m and get_project_audio_locale(project) == base:  # in memory: the estimate counts the re-voice
        project["pronunciationGuide"] = m["pronunciation"]
    stages = stages_from_env()
    if stages and "storyboard" not in stages and needs_storyboard(project):
        raise ManifestError(f"{project['title']} has no storyboard yet, so the stages {' '.join(stages)} have nothing "
                            f"to work on: run the storyboard stage first (the studio's Make pictures)")
    mode = run_mode(m, project, stages)
    retake = tuple(sorted(set(retake))) if retake else retake_from_env()
    if retake:
        if fresh:
            raise ManifestError(f"PAPERWING_RETAKE: {out_dir} has no film yet, so there is no clip to make again")
        for s in retake_scenes(project, retake, mode, stages):  # in memory here: the estimate counts the retakes
            _patch(s, RETAKE_DROPS)
    est = estimate(project, mode, m["_dub"], stages, version)
    review_usd = 0.0
    if checking == "on":  # every beat will have a clip to watch when the run ends
        review_usd = R.planned_usd(est["beats"])
        est["usd"] = round(est["usd"] + review_usd, 2)
    try:
        budget, minutes = caps(m)
        capped = None
    except ManifestError as e:
        budget, minutes, capped = None, None, e
    source = (f"archive {m['archive']} ({get_project_audio_locale(project)}"
              + (f", remaking {' '.join(m['remake'])}" if m.get("remake") else "") + ")") if m.get("archive") else \
        "pilot " + project["id"] if project.get("isPilot") else "custom story"
    log(f"[paperwing] {project['title']} ({project['nativeTitle']}), {source}, {mode}: "
        + (f"a new storyboard of about {est['beats']} beats" if est["storyboard"] else f"{est['beats']} beats")
        + f"; to make: about {est['video_seconds']} s of Omni video, {est['images']} images, {est['cues']} mood cues"
        + (f", {'/'.join(d['locale'] for d in m['_dub'])} dub (~${est['dub_usd']:.2f})" if m["_dub"] else "")
        + f"; estimated ${est['usd']:.2f}" + (f", budget ${budget:.2f}" if budget else "")
        + (f"; stages: {' '.join(stages)} only" if stages else "")
        + (f"; retaking the clip of beat {', '.join(str(b) for b in retake)}" if retake else "")
        + (f"; clips: {clips_text(clips)}" if clips_text(clips) else "")
        + (f"; Paperwing {version} (Nov 30) requests" if version != PAPERWING else "")
        + (f"; then a review (~${review_usd:.2f})" if checking == "on" else
           "; then the free checks" if checking == "free" else "")
        + (f"; up to {width} paid steps at once" if width > 1 else ""))
    if dry_run:
        if capped:
            log(f"[paperwing] warning: {capped}; a paid run of this manifest is refused")
        return {"estimated_usd": est["usd"], "spent_usd": 0.0}
    if capped:
        raise capped
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
    before = ledger.total
    ai = Client(api_key=api_key, ledger=ledger, log=log)  # no retries, as Paperwing: a re-run is the retry
    studio = Studio(project, out_dir, ai, log) if fresh else Studio.open(out_dir, ai, log)
    studio.clips = clips  # unset: Paperwing's clip request
    studio.paperwing = version  # unset: 32bc637's requests
    for s in retake_scenes(studio.p, retake, mode, stages) if retake else []:
        studio.update_scene(s["id"], RETAKE_DROPS)  # saved: a run that stops before the new clip still lacks one
    if mode == "fresh-rebuild" and stages and "storyboard" not in stages:
        _record_fresh_pass(studio, ledger, stages)
    if get_project_audio_locale(studio.p) != base:  # a run that stopped mid-dub: the picture's own locale first
        log(f"[paperwing] switching audio back to {base}")
        studio.switch_audio_locale(base)
    if "pronunciation" in m and studio.p.get("pronunciationGuide") != m["pronunciation"]:
        log(f"[paperwing] pronunciation guide: {m['pronunciation'] or '(none)'}")
        studio.p["pronunciationGuide"] = m["pronunciation"]  # as typed into Paperwing's field: saved with the project
        studio.save()
    stopped = None
    wide = {"parallel": width} if width > 1 else {}  # unset: studio.run exactly as it always ran
    try:
        if stages:
            run_studio(studio, stages=stages, mode=mode, **wide)
        else:
            run_studio(studio, mode=mode, **wide)
    except StopRun as e:
        stopped = str(e)
        log(f"[paperwing] stopped: {e}. Run the manifest again to continue.")
    p = studio.p
    done = all(s.get("videoClipUrl") for s in p["scenes"])
    log(f"[paperwing] {len(p['scenes'])} beats, {sum(1 for s in p['scenes'] if s.get('videoClipUrl'))} clips; "
        f"spent ${ledger.total - before:.2f} this run, ${ledger.total:.2f} in all")
    slug = p["slug"]
    failed = []  # (film, error) for every export that failed
    if m.get("export", True) and done:  # free, so also after a budget or time stop once every beat has its clip
        _export(studio, None, f"{slug}.webm", f"{slug}.mp4", log, failed)
    dubbed = []
    for d in m["_dub"] if not stopped and (not stages or "videos" in stages) else []:
        try:  # AudioLocaleSwitcher: the dub's One-Take only (TTS + alignment); the picture stays as it is
            studio.dub(d["locale"], voice=d["voice"])
        except StopRun as e:
            stopped = str(e)
            log(f"[paperwing] stopped during the {d['locale']} dub: {e}. Run the manifest again to continue.")
            break
        dubbed.append(d["locale"])
        if m.get("export", True) and done:
            _export(studio, d["locale"], f"master_{d['locale']}.webm", f"master_{d['locale']}.mp4", log, failed)
    if dubbed:
        log(f"[paperwing] dub {', '.join(dubbed)}: spent ${ledger.total - before:.2f} this run in all")
    if checking in ("on", "free") and done and not stopped:
        try:
            R.review(out_dir, ai, log, free_only=checking == "free")
        except StopRun as e:
            log(f"[paperwing] the review stopped: {e}")
        except Exception as e:  # a review never fails the run: the film is made and saved either way
            log(f"[paperwing] the review failed: {e}")
    if failed:
        report_failed_exports(failed, out_dir, log)
    return {"estimated_usd": est["usd"], "spent_usd": round(ledger.total - before, 4), "stopped": stopped,
            "dubbed": dubbed, "export_failed": [f"{name}: {err}" for name, err in failed]}


def _review_only(m: dict, out_dir: str, fresh: bool, dry_run: bool, api_key: str | None, log, retake) -> dict:
    """PAPERWING_REVIEW=only: review the film in out_dir as it is (paperwing/review.py), within the manifest's budget
    and minutes. Nothing else runs."""
    if fresh:
        raise ManifestError(f"PAPERWING_REVIEW=only: {out_dir} has no film to review")
    if retake or retake_from_env() or stages_from_env():
        raise ManifestError("PAPERWING_REVIEW=only reviews the film as it is: give no stages or retakes with it")
    with open(os.path.join(out_dir, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    usd = R.estimate_usd(project, folder=out_dir)
    clips = sum(1 for s in project["scenes"] if s.get("videoClipUrl"))
    title = project.get("title") or "the film"
    if project.get("nativeTitle"):
        title += f" ({project['nativeTitle']})"
    log(f"[paperwing] {title}: review only, {clips} of {len(project['scenes'])} beats have a clip; "
        f"estimated ${usd:.2f}")
    if dry_run:
        return {"estimated_usd": usd, "spent_usd": 0.0}
    if clips == len(project["scenes"]) and project.get("slug") and not R.master_film(project, out_dir):
        # the film is not here (an experiment's render expires after 30 days): render it again, free, as a run would
        from . import cinema
        log("[paperwing] no rendered film to review: rendering it from the clips")
        try:
            cinema.export_story_film(out_dir, os.path.join(out_dir, f"{project['slug']}.webm"),
                                     os.path.join(out_dir, f"{project['slug']}.mp4"), log)
        except Exception as e:  # the review goes on without the film's checks and judge
            log(f"[paperwing] export failed: {e}")
    budget, minutes = caps(m)
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
    before = ledger.total
    r = R.review(out_dir, Client(api_key=api_key, ledger=ledger, log=log), log)
    return {"estimated_usd": usd, "spent_usd": round(ledger.total - before, 4), "stopped": r.get("stopped"),
            "dubbed": [], "export_failed": []}


def _export(studio: Studio, locale: str | None, webm: str, mp4: str, log, failed: list | None = None):
    """Export Story Film for one audio locale (StageScreeningRoom names a locale's film master_<locale>), leaving the
    project in the locale it was in. A failure is logged and added to `failed`, not raised, so the run carries on and
    saves everything; manifest.run reports it at the end (report_failed_exports) and the run command then fails."""
    from . import cinema
    base = get_project_audio_locale(studio.p)
    try:
        if locale and locale != base:
            studio.switch_audio_locale(locale)
            if not is_locale_recorded(studio.p):
                log(f"[paperwing] {locale}: not every beat is recorded; no master_{locale} film")
                return
        cinema.export_story_film(studio.out, os.path.join(studio.out, webm), os.path.join(studio.out, mp4), log)
    except Exception as e:
        log(f"[paperwing] export failed: {e}")
        if failed is not None:
            failed.append((webm, str(e) or type(e).__name__))
    finally:
        if get_project_audio_locale(studio.p) != base:
            studio.switch_audio_locale(base)


def report_failed_exports(failed: list[tuple[str, str]], out_dir: str, log):
    """Say at the end of the run's log which films were not rendered, and how to render them."""
    for name, err in failed:
        log(f"[paperwing] error: {name} was not rendered: {err}".replace("\n", " "))
    log(f"[paperwing] the paid work is saved; render it again with python -m paperwing export {out_dir}")
