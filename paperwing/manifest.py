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
      "peak_limit": -2,                               # optional: limit the soundtrack's peaks to this many dBFS
                                                      # when rendering (absent: no limiter, as Paperwing)
      "seam_pause": true,                             # optional: a pause where one One-Take chapter of narration
                                                      # meets the next (true: the narrator's own median pause between
                                                      # beats; or seconds, 0.3-2); saved with the film as its
                                                      # "seamPause"; false takes it off (absent: as the film has it)
      "music_loop": "seamless",                       # optional: loop the mood cues without a seam (each decoded
                                                      # cue's padding trimmed, its tail crossfaded into its head;
                                                      # Paperwing's loop drops out ~50 ms every ~31 s); saved with the
                                                      # film as its "musicLoop"; false takes it off (absent: as the
                                                      # film has it)
      "loudness": -14,                                # optional: bring the rendered film's soundtrack to this many
                                                      # LUFS (-24 to -10), its peaks limited after; saved with the
                                                      # film as its "loudnessTarget"; false takes it off (absent: as
                                                      # the film has it; Paperwing's mix as it comes)
      "title_order": "narration",                     # optional: the title and end cards lead with the title in the
                                                      # narration's language (an English film: its English title, the
                                                      # Chinese one below); saved with the film as its "titleOrder";
                                                      # false takes it off (absent: as the film has it; Paperwing leads
                                                      # with the Chinese title)
      "captions": "zh",                               # optional: the film's captions, Paperwing's Screening Room
                                                      # choice (native: the narration's line; bilingual, Paperwing's
                                                      # default; en; zh; off); saved with the film as its
                                                      # "captionMode" (absent: as the film has it)
      "voice_takes": {"32": 5},                       # optional, a "film" run: record beat 32's line again 5 times
                                                      # (Paperwing's Generate Voice request each), keeping every take;
                                                      # with a new line in "lines", takes of the new line, the first
                                                      # that fits put in (only that line is recorded again)
      "use_voice_take": {"32": 3},                    # optional: put take 3 of beat 32 into the film, inside its
                                                      # One-Take chapter (voicetakes.py; free)
      "touch_up": {"4": {"change": "…", "area": […]}}, # optional, a "film" run: change one part of beat 4's picture and
                                                      # keep every other pixel of it (touchup.py; needs a picture model
                                                      # that takes a mask)
      "edit_clips": {"16": "Remove the white blob."}, # optional, a "film" run: have Omni edit beat 16's clip as it is
                                                      # instead of making it again (clipedits.py; billed like a clip)
      "dub": ["en"],                                  # optional: after the main stages, record each listed audio
                                                      # locale's One-Take narration over the same picture and export
                                                      # it as master_<locale>.webm/.mp4; an entry may also be
                                                      # {"locale": "en", "voice": "Puck"}, and on a "film" manifest
                                                      # give the dub its own script: "lines" {"1": "Long ago, ..."}
                                                      # (in place of the captions it would read) and
                                                      # "pronunciation" (that language's guide); a changed line or
                                                      # guide records the dub again; "captions" (as above) sets that
                                                      # language's film's captions alone, e.g. "zh" for a Chinese
                                                      # dub's film with Chinese text only (free)
      "parallel": 4,                                  # optional: the most paid steps in flight at once (1-8; absent,
                                                      # 0 or 1: one at a time, as Paperwing). PAPERWING_PARALLEL
                                                      # overrides it
      "clips": ["heroic"],                            # optional, for experiments: changes to the clip request
                                                      # (absent: Paperwing's request): heroic, and native (with a
                                                      # clip_model). PAPERWING_CLIPS overrides it
      "takes": 2,                                     # optional: clips made of each beat, the judge picks one (1-4;
                                                      # absent: 1, as Paperwing)
      "image_model": "gemini-nano-banana-3",          # optional: draw the sheets and keyframes with this model
                                                      # of models.toml (absent: Paperwing's, by imageQuality)
      "clip_model": "kling-3.0",                      # optional: make the clips with this model of
                                                      # models.toml (absent: Omni, as Paperwing)
      "beats": "story",                               # optional: how many beats a new storyboard is asked for:
                                                      # "story", as many as the story text needs, or 5-60 (absent:
                                                      # Paperwing's "5 to 8"). PAPERWING_BEATS overrides it
      "paperwing": "b6556b2",                         # optional: send the requests of Paperwing as it was on Nov 30
                                                      # (absent: 32bc637, the version this port follows)
      "locked_cast": [{"id": "hou-yi", "name": "后羿",  # optional: characters whose design the film fixes, sent to the
                       "role": "...", "description": "...",  # Director as Paperwing's locked cast; "sheet_from"
                       "sheet_from": "films/pw_houyi@3"}],   # (optional): use that version's sheet of the same id
                                                      # (absent: the Director designs the cast)
      "house_look": "chinese",                        # optional: draw people in the Paperwing house look, the people
                                                      # text and a folk's from house_look.toml (chinese, european;
                                                      # "people": the people text alone; "off" takes it away); saved
                                                      # with the film (absent: as the film has it)
      "story": "kuafu_zh.txt",                        # optional, with "film": the story text (a file beside the
                                                      # manifest), set at the start of every run as typed into
                                                      # Paperwing's Source Story Manuscript
      "pronunciation": "夸父 (Kuā Fù: ...)",          # optional: Paperwing's Pronunciation Guide for the film's own
                                                      # language, set on the project at the start of every run
      "lines": {"42": ["每当夕阳…", "Whenever…"]},       # optional, with "film": beats' narration and its caption
                                                      # translation, set at the start of every run as typed into
                                                      # Paperwing's storyboard stage
      "motion": {"10": "Kuafu plants his staff…"},     # optional, with "film": beats' motion prompts (what the clip
                                                      # shows), set at the start of every run as typed into
                                                      # Paperwing's storyboard stage; retake those beats to use them
      "visual": {"40": "Five children…"},             # optional, with "film": beats' visual prompts (the keyframe);
                                                      # a changed one is drawn and animated again
      "mood": {"38": "heroic-warm"},                  # optional, with "film": beats' music mood (heroic-warm,
                                                      # somber-tense, joyful-finale), as set in Paperwing's storyboard
                                                      # stage; free: the next render plays that cue under the beat
      "cast": {"37": [], "39": ["hou-yi"]},           # optional, with "film": which characters beats show (their
                                                      # characterIds, the sheets their keyframe and clip are sent),
                                                      # as ticked in Paperwing's storyboard stage; retake to use it
      "recast": {"golden-harp": "An ornate…"},        # optional, on a film already made: characters' new
                                                      # descriptions; a changed one's sheet alone is drawn again
      "review": true                                  # optional: check the film when the run ends (paperwing/review.py;
                                                      # "free": only the checks that cost nothing). PAPERWING_REVIEW
                                                      # overrides it
    }

Give one of "pilot", "custom" ("source" is relative to the manifest), "film" (true: work on the film the run pulls
into the output folder, as the site's runs and the long films do) or "archive" (a folder, relative to the
manifest; paperwing/archive.py opens it as Paperwing's "Load from Drive" does, then switches to "locale" and leaves out
what "remake" names; a file the folder lacks is left out too, so Auto Produce makes it). A paid run needs "budget_usd" and "minutes",
both above 0 (a dry run only warns without them). The output folder holds project.json, media/,
spend.json and the film; running the manifest again resumes and pays only for what is missing (a fresh rebuild that
stopped part-way continues as "smart-complete", so nothing already made is paid for twice; a dub whose every beat is
already recorded is not recorded again). Not a "film" manifest with "mode": "fresh-rebuild": like the site's Rebuild
From Scratch, each run of it rebuilds from scratch (run_mode); carry on from its stop with a smart-complete one.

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
--clips`: "heroic", "native") changes how each beat's clip is asked for, and "takes" (1-4) makes
that many clips of each beat and keeps the best one the judge finds; paperwing/choices.py says what each does. Absent,
each clip is Paperwing's request (deviations, off unless set: docs/ARCHITECTURE.md, "Deviations"). Only clips made by
the run change: give "retake" for clips already made.

PAPERWING_REMAKE (environment; the Cloud Run workflow's `remake` input) names kinds of asset the run makes again for
the film in its folder, from "voices sheets keyframes clips music" (archive.REMAKE): it takes them out of the project
before the run (archive.drop_assets, as an archive manifest's "remake" does), so Auto Produce makes them again, e.g.
"sheets keyframes" with stages "sheets keyframes" to redraw a film's pictures and keep its clips. Like
PAPERWING_RETAKE it applies to the run it is given to: a re-run without it continues, paying for nothing twice. A
folder with no film yet, a fresh rebuild, and stages without the stage that makes a named kind refuse it. Unset,
nothing changes (a deviation, off unless set: docs/ARCHITECTURE.md, "Deviations").

"image_model" draws the run's sheets and keyframes with another picture model, and "clip_model" makes its clips with
another video model: each a model listed in paperwing/models.toml (with its settings and price), given Paperwing's own
inputs (paperwing/choices.py). One through fal.ai needs FAL_KEY in the environment. Only what the run makes changes:
give PAPERWING_REMAKE or PAPERWING_RETAKE for what is already made. Absent, a run is Paperwing's (deviations:
docs/ARCHITECTURE.md, "Deviations").

"beats" (or PAPERWING_BEATS, environment, the Cloud Run workflow's `beats` input and the studio's Film length, which
overrides it when set; `make --beats`) is how many beats the Director is asked for when the run makes a storyboard (a
fresh rebuild, or a story without one): a whole number from 5 to 60, or "story", a beat for about every 8 s of the
manuscript read aloud (pipeline.story_beats), so the film tells the whole manuscript. The Director's beat-count
sentence, Paperwing's "5 to 8 cohesive visual beats (or more beats if the source manuscript is long)", which condenses
any manuscript into a film of about a minute, is replaced by "about N beats ... Tell the WHOLE story in order"
(pipeline.beats_rule); every other instruction, and every later step, is Paperwing's. Each beat is still one shot of
6-11 s, so N beats make a film of about N x 9 s. A run that keeps its storyboard ignores it. Absent, the Director gets
Paperwing's sentence (a deviation, off unless set: docs/ARCHITECTURE.md, "Deviations").

"pronunciation" is the text of Paperwing's Pronunciation Guide (the field in its story stage) for the language the film is
made in, in Paperwing's own form: entries separated by commas, semicolons or new lines, "A = B" reading B wherever the
narration has A, and any other entry sent to the voice as a hint ("Pronunciation guidance (follow exact readings and
tones): ..."), so a hint must not itself contain a comma. Each run sets it on the project before Auto Produce starts,
as an owner types it into Paperwing; Auto Produce then records the voiceover again (one One-Take, as Paperwing does
when any beat's reading has changed) and keeps the pictures and clips, whose lines are unchanged. Absent, the project
keeps the guide it has (a pilot's, an archive's, or one set by an earlier run).

"story" (with "film") is a text file beside the manifest: each run sets it as the project's story text (Paperwing's
Source Story Manuscript, "sourceText"), as an owner pastes it into Paperwing, before Auto Produce starts, so an
experiment can rebuild a film from a new text without changing the film (`store story` saves a text as the film's own
next version instead). Only a storyboard the run makes reads it (a fresh rebuild, with "beats": "story" as long as the
text needs); a run that keeps its storyboard keeps its beats.

"lines" (with "film") gives beats a new narration line and its caption translation, {"<beat>": [narration,
translation]}: each run sets them on those beats before Auto Produce starts, as an owner types them into Paperwing's
storyboard stage (a beat's narration and translation fields), so Paperwing's own rules then record the voiceover again
(one One-Take: a beat's line changed) and make those beats' clips again (a clip is made for its line: the scene's
videoRenderedNarrationText); everything else is kept. For a line the Director condensed too far, or a film that should
run a little longer (a film is as long as its narration). A fresh rebuild, which writes new lines, refuses it.

"motion" (with "film") gives beats a new motion prompt, {"<beat>": text}, the storyboard's direction for the beat's
clip, set the same way at the start of each run. Paperwing makes a clip again only when its line changes, so a beat
whose motion changed keeps its clip until it is retaken (PAPERWING_RETAKE) or its line changes: run it with those
beats in the retake. For a direction the clip model keeps failing (an action it cannot draw, a prop it is not shown).

"visual" (with "film") gives beats a new visual prompt, {"<beat>": text}, the storyboard's description of the beat's
keyframe, as an owner edits it and presses that keyframe's Generate: a beat whose visual prompt changed loses its
keyframe and its clip, and Auto Produce draws and animates it again (once: on the next run the prompt is the film's).
For a picture that has to change (a group drawn as copies of one character sheet).

"cast" (with "film") gives beats a new list of the characters they show, {"<beat>": [character ids]}, as an owner
ticks them in Paperwing's storyboard stage: a beat's characterIds pick the sheets sent with its keyframe and its clip
(an empty list: none, and the keyframe style-only, the storyboard's rule). Set at the start of each run; like "motion"
it changes no picture or clip by itself, so retake those beats (or give them a "visual") to use it. For a character
whose sheet Omni keeps pasting into a beat that should not show it whole (后羿's 金乌, the crow in each sun, hatched
out of the struck suns in five takes of beats 37 and 39).

"recast" (on a film already made: a "film" manifest, or a pilot or custom one run again on its folder) gives
characters a new description, {"<character id>": text}, as an owner types it into Paperwing's style bible stage
and presses that character's sheet Generate: a character whose description changed loses its sheet (archive.drop_sheet,
what PAPERWING_REMAKE "sheets" does to every character), and Auto Produce's sheet step draws it again from the new
description, anchored on the film's first sheet as any missing sheet is (once: on the next run the description is
the film's, and nothing is drawn). Only that sheet: the keyframes and clips of the character's beats are kept, drawn
with the old sheet, so give the beats that show it a "visual" to draw them again with the new one (the run's log
names them). For a character whose design has to change without redrawing the cast (PAPERWING_REMAKE "sheets" would
put every keyframe off-model). Refused before any call for a character the film does not have, one whose sheet
"locked_cast" copies from another film ("sheet_from"; a locked character without one needs the same description in
both), a fresh rebuild or a run that makes a storyboard (which designs a new cast: "locked_cast" fixes a description
there), an archive manifest, "paperwing": "b6556b2", and stages without "sheets". Absent, the cast is the film's (a
deviation: docs/ARCHITECTURE.md, "Deviations").

"review" (or PAPERWING_REVIEW, environment, the Cloud Run workflow's `review` input, which overrides it: "on", "free",
"only" or "off") reviews the film when the run ends (paperwing/review.py): free checks of every clip (a frame of the
character sheet or a hard cut inside a shot, a clip that does not open on its keyframe, a clip shorter than the film
shows it) and, unless "free", a Gemini judge that watches each clip against its keyframe and sheets and listens to a
Chinese film's names, about $0.07 a clip. It writes review.json (a version keeps it; the site shows its summary); it
changes nothing in the film and sends no request of Paperwing's. "only" reviews the film as it is, without Auto
Produce, export or dubs. Absent, nothing is reviewed (not part of Paperwing; docs/ARCHITECTURE.md, "Automatic review").
Two more modes measure the clip judge itself, on the film as it is (environment only, like "only"): "again" asks it
again about every clip, "rejudge_rounds" times (1-4, default 2), and writes rejudge.json (how often its verdict changed
with nothing changed); "pairs" sets each beat's clip beside the same beat's clip in the saved version "compare_with"
names (e.g. "experiments/kuafu-long@1"), asks a second judge which plays the beat better, in both orders, and writes
pairs.json. Each version keeps its file.

"paperwing": "b6556b2" sends the requests of Paperwing as it was on Nov 30 (b6556b2), the code AI Studio's own Kuafu
was made with, in place of 32bc637's: its storyboard (the Director's older instructions and schema, the model's own
beat lengths, long beats split in ~10 s parts), its narration style and one-take chapters (up to ~65 s), "facial
structure" in the keyframe's identity lock, and clips of the voiceover plus 1.0 s (not 0.9 s). Everything else was
the same on Nov 30. For comparing our films with AI Studio's; absent, a run is 32bc637's (docs/ARCHITECTURE.md,
"Deviations").

"locked_cast" fixes characters' designs, for a character two films share (后羿 in 后羿射日 and 嫦娥奔月) or one the owner
wants drawn a certain way: a list of {"id", "name", "description"[, "role"][, "sheet_from"]}. A storyboard the run makes
(either Auto Produce mode) sends them as Paperwing's locked cast (the "LOCKED RECURRING CHARACTER CAST" section and
directive the Generate Storyboard button sends for a locked project), so the Director keeps their ids, names and
descriptions and repeats the appearance in every visual prompt; the film is then built as a new storyboard is (the
Director's bible, notes, palette and the rest of the cast), each locked character exactly as given (added if the
Director left it out: Studio._pin_cast). "sheet_from" (films/<id>[@N] or experiments/<id>[@N], latest without @N)
gives the character that version's sheet of the same id, copied into this film's media (Studio.put_locked_sheets):
it is never drawn, also not in a fresh rebuild, and the film's other sheets anchor on it as Paperwing anchors on a
first sheet. The Cloud Run job fetches each such version's record and that one sheet before the run
(fetch_locked_sheets, into the folder PAPERWING_LOCKED_SHEETS names); a dry run without them says what would be
copied, and a paid run that needs one without it is refused. A run that keeps its storyboard puts a fetched sheet in
only where the character has none (the sheets remade); a character it does not have, or has with another description
or sheet, is reported and left as it is. Absent, the Director designs the cast, as Paperwing's Auto Produce
(docs/ARCHITECTURE.md, "Deviations"). Not with "paperwing": "b6556b2", which had no locked cast.

"house_look" draws the film's people in the Paperwing house look (the owner's brand decision of 2026-12-13): one way of
drawing every human figure across the films, with the folk's race, costume and colours true to the story's setting. It
names an entry of paperwing/house_look.toml: a folk ("chinese", "european"), whose text follows the people text, or
"people" for the people text alone; "off" takes a film's house look away; any other name is refused, with the names
the file has. The text is saved with the film, in its styleProfile ("houseLook", and "houseLookName" the name), at the
start of the run and again after a storyboard the run makes (the Director writes a new styleProfile), so later runs and
the site's Generate buttons keep it; it goes into the style block of every picture request (the character sheets and
the keyframes; pipeline.house_look_line). It changes only pictures drawn from then on: give PAPERWING_REMAKE "sheets
keyframes" (or "visual") to draw a film's pictures again with it. Absent, the film keeps what it has (none: Paperwing's
style block). The estimate does not change (a deviation, off unless set: docs/ARCHITECTURE.md, "Deviations").
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time

from .estimate import CLIP_SEC, CLIP_USD_PER_SEC, CUE_USD, DUB_CHAPTER_USD, IMAGE_USD, REVIEW_CLIP_USD, \
    STORYBOARD_USD, VOICE_SESSION_USD, VOICE_TAKE_USD, _dub_recorded, estimate, needs_storyboard, new_beats  # noqa: F401 (named here too)
from .genai import Client, Ledger, StopRun
from .locales import LOCALES, get_project_audio_locale, is_locale_recorded, set_locale_script, \
    switch_project_audio_locale
from .pipeline import PAPERWING, PAPERWING_VERSIONS
from . import pipeline as P
from .moods import normalize_pronunciation_guide
from .studio import MODES, STAGES, Studio, custom_project, is_scene_voice_fresh, now_ms, pilot_project, \
    run as run_studio
from . import archive as A
from . import house_look as H
from .choices import CLIP_WORDS, MAX_TAKES, Choices, ManifestError, clip_model_from, clip_words, \
    clips_from, clips_text, image_model_from, takes_from  # noqa: F401 (the manifest's model settings: choices.py)
from . import review as R
from .cinema import CAPTION_MODES, SEAM_PAUSE_RANGE, resolve_seam_pause
from . import clipedits as E
from . import touchup as T
from . import voicetakes as V


REVIEW_MODES = ("off", "on", "free", "only", "again", "pairs")
JUDGE_TESTS = ("again", "pairs")  # measurements of the clip judge (review.rejudge, review.compare): the film unchanged
REJUDGE_ROUNDS = (1, 4)


def review_from(m: dict, env=None) -> str:
    """-> "off", "on" (free checks and the judge after the run), "free" (free checks only), "only" (review the film
    as it is, nothing else), "again" (ask the clip judge again about every clip, the manifest's "rejudge_rounds"
    times: review.rejudge) or "pairs" (judge each beat's clip side by side with the same beat's clip in the version
    the manifest's "compare_with" names: review.compare): PAPERWING_REVIEW when set, else the manifest's "review"
    (true, "free", false or absent)."""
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


def lines_from(m: dict) -> dict[int, tuple[str, str]]:
    """The manifest's "lines": {"42": [narration, translation]} -> {42: (narration, translation)}; refuses anything
    else."""
    if not m.get("film"):
        raise ManifestError('"lines" goes with "film": it edits the beats of a film that has been made')
    raw = m["lines"]
    if not isinstance(raw, dict) or not raw:
        raise ManifestError('"lines" must map beat numbers to [narration, translation], e.g. {"42": ["...", "..."]}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) >= 1):
            raise ManifestError(f'"lines": {k!r} is not a beat number')
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x.strip() for x in v)):
            raise ManifestError(f'"lines": beat {k} needs [narration, translation], two texts')
        out[int(k)] = (v[0].strip(), v[1].strip())
    return out


def prompts_from(m: dict, key: str) -> dict[int, str]:
    """The manifest's "motion" or "visual": {"10": "Kuafu plants…"} -> {10: "Kuafu plants…"}; refuses anything
    else."""
    what = {"motion": "a motion prompt", "visual": "a visual prompt"}[key]
    if not m.get("film"):
        raise ManifestError(f'"{key}" goes with "film": it edits the beats of a film that has been made')
    raw = m[key]
    if not isinstance(raw, dict) or not raw:
        raise ManifestError(f'"{key}" must map beat numbers to {what}, e.g. {{"10": "Kuafu plants…"}}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) >= 1):
            raise ManifestError(f'"{key}": {k!r} is not a beat number')
        if not (isinstance(v, str) and v.strip()):
            raise ManifestError(f'"{key}": beat {k} needs {what}, a text')
        out[int(k)] = v.strip()
    return out


MUSIC_MOODS = ("heroic-warm", "somber-tense", "joyful-finale")  # Paperwing's three mood cues (moods.py)


def moods_from(m: dict) -> dict[int, str]:
    """The manifest's "mood": {"38": "heroic-warm"} -> {38: "heroic-warm"}; refuses anything else."""
    if not m.get("film"):
        raise ManifestError('"mood" goes with "film": it edits the beats of a film that has been made')
    raw = m["mood"]
    if not isinstance(raw, dict) or not raw:
        raise ManifestError('"mood" must map beat numbers to a music mood, e.g. {"38": "heroic-warm"}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) >= 1):
            raise ManifestError(f'"mood": {k!r} is not a beat number')
        if v not in MUSIC_MOODS:
            raise ManifestError(f'"mood": beat {k} needs one of {", ".join(MUSIC_MOODS)}')
        out[int(k)] = v
    return out


def cast_from(m: dict) -> dict[int, list[str]]:
    """The manifest's "cast": {"37": [], "39": ["hou-yi"]} -> {37: [], 39: ["hou-yi"]}; refuses anything else (the
    ids are checked against the film's characters when the run sets them, set_cast)."""
    if not m.get("film"):
        raise ManifestError('"cast" goes with "film": it edits the beats of a film that has been made')
    raw = m["cast"]
    if not isinstance(raw, dict) or not raw:
        raise ManifestError('"cast" must map beat numbers to lists of character ids, e.g. {"37": [], "39": ["hou-yi"]}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) >= 1):
            raise ManifestError(f'"cast": {k!r} is not a beat number')
        if not (isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)):
            raise ManifestError(f'"cast": beat {k} needs a list of character ids (an empty list for none)')
        out[int(k)] = list(dict.fromkeys(x.strip() for x in v))
    return out


def set_cast(project: dict, cast: dict, mode: str) -> list[dict]:
    """Give the beats in `cast` their characterIds, in place, as an owner ticks a scene's characters in Paperwing's
    storyboard stage, with the storyboard's referenceMode rule ("full" with characters, "style-only" without) -> the
    scenes that changed. Nothing is made again by itself: a retake of the beat sends its clip the new sheets, a new
    "visual" its keyframe."""
    scenes = _beats(project, cast, "cast", mode)
    ids = {c.get("id") for c in project.get("characters") or [] if isinstance(c, dict)}
    unknown = sorted({x for v in cast.values() for x in v if x not in ids})
    if unknown:
        raise ManifestError(f'"cast": {project.get("title")} has no character {", ".join(unknown)} '
                            f'(its characters: {", ".join(sorted(i for i in ids if i))})')
    changed = []
    for b in sorted(cast):
        s, want = scenes[b], cast[b]
        mode_want = "full" if want else "style-only"
        if s.get("characterIds") != want or s.get("referenceMode") != mode_want:
            s["characterIds"], s["referenceMode"] = list(want), mode_want
            changed.append(s)
    return changed


def set_moods(project: dict, moods: dict, mode: str) -> list[dict]:
    """Give the beats in `moods` their music mood, in place (Paperwing's storyboard stage: a scene's mood picks which
    of the film's mood cues plays under it) -> the scenes that changed. Free: the cues exist, nothing is made again;
    the next render plays the new cue."""
    scenes = _beats(project, moods, "mood", mode)
    changed = [scenes[b] for b in sorted(moods) if scenes[b].get("musicMood") != moods[b]]
    for s in changed:
        s["musicMood"] = moods[s["index"]]
    return changed


def _beats(project: dict, edits: dict, key: str, mode: str) -> dict:
    if mode == "fresh-rebuild":
        raise ManifestError(f'"{key}" edits the film\'s beats: a fresh rebuild writes new ones')
    scenes = {s.get("index"): s for s in project.get("scenes") or []}
    unknown = sorted(b for b in edits if b not in scenes)
    if unknown:
        raise ManifestError(f'"{key}": {project.get("title")} has no beat {", ".join(map(str, unknown))}')
    return scenes


def set_lines(project: dict, lines: dict, mode: str) -> list[dict]:
    """Give the beats in `lines` their narration and translation, in place (as typed into Paperwing's storyboard
    stage) -> the scenes whose narration changed (their voices and clips are made again; a new translation alone
    changes only the caption); raises ManifestError for a beat the film does not have or a fresh rebuild."""
    scenes = _beats(project, lines, "lines", mode)
    changed = []
    for b, (narration, translation) in sorted(lines.items()):
        s = scenes[b]
        if s.get("narrationText") != narration:
            changed.append(s)
        s["narrationText"], s["translationText"] = narration, translation
    return changed


def set_motion(project: dict, motion: dict, mode: str) -> list[dict]:
    """Give the beats in `motion` their motion prompt, in place (as typed into Paperwing's storyboard stage) -> the
    scenes that changed; raises ManifestError for a beat the film does not have or a fresh rebuild."""
    scenes = _beats(project, motion, "motion", mode)
    changed = [scenes[b] for b in sorted(motion) if scenes[b].get("motionPrompt") != motion[b]]
    for s in changed:
        s["motionPrompt"] = motion[s["index"]]
    return changed


def set_visual(project: dict, visual: dict, mode: str) -> list[dict]:
    """Give the beats in `visual` their visual prompt, in place, as an owner edits it in Paperwing's storyboard stage
    and presses the keyframe's Generate: a beat whose prompt changed loses its keyframe, and the clip that opens on it,
    so Auto Produce draws and animates it again -> those scenes; raises ManifestError as set_lines does."""
    scenes = _beats(project, visual, "visual", mode)
    changed = [scenes[b] for b in sorted(visual) if scenes[b].get("visualPrompt") != visual[b]]
    for s in changed:
        if project.get("coverImage") and project.get("coverImage") == s.get("keyframeImage"):
            project.pop("coverImage")  # as with PAPERWING_REMAKE keyframes: the next keyframe drawn is the cover
        s["visualPrompt"] = visual[s["index"]]
        _patch(s, {"keyframeImage": None, "keyframeStatus": "idle", "keyframeError": None, **RETAKE_DROPS})
    return changed


def recast_from(m: dict) -> dict[str, str]:
    """The manifest's "recast": {"golden-harp": "An ornate standing harp…"} -> {character id: new description};
    refuses anything else."""
    raw = m["recast"]
    if not isinstance(raw, dict) or not raw:
        raise ManifestError('"recast" must map character ids to new descriptions, e.g. {"golden-harp": "An ornate '
                            'standing harp…"}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(v, str) and v.strip()):
            raise ManifestError(f'"recast": {k!r} needs a new description, a text')
        out[k] = v.strip()
    return out


def check_recast(project: dict, recast: dict, mode: str, stages=None):
    """A run's "recast", checked against the film in its folder and the run's mode and stages; raises ManifestError."""
    if mode == "fresh-rebuild":
        raise ManifestError('"recast" redraws a character of a film that has been made: this run is a fresh rebuild, '
                            'whose storyboard designs a new cast (give the description in "locked_cast" instead)')
    if needs_storyboard(project):
        raise ManifestError(f'"recast": {project.get("title")} has no storyboard yet, so this run makes one with a new '
                            'cast (give the description in "locked_cast" instead)')
    if stages and "sheets" not in stages:
        raise ManifestError(f'"recast" needs the sheets stage (this run\'s stages: {" ".join(stages)})')
    cast = [c.get("id") for c in project.get("characters") or [] if isinstance(c, dict)]
    unknown = [k for k in recast if k not in cast]
    if unknown:
        raise ManifestError(f'"recast": {project.get("title")} has no character {", ".join(map(repr, unknown))} '
                            f'(its cast: {", ".join(map(str, cast)) or "none"})')


def set_recast(project: dict, recast: dict) -> list[dict]:
    """Give the characters in `recast` their new description, in place, as an owner types it into Paperwing's style
    bible stage and presses that character's sheet Generate: a character whose description changed loses its sheet
    (archive.drop_sheet), so Auto Produce's sheet step draws it again from the new one -> those characters. One that
    already has the description keeps its sheet, so the same manifest run again draws nothing."""
    chars = [c for c in project.get("characters") or [] if isinstance(c, dict)]
    changed = []
    for c in chars:
        want = recast.get(c.get("id"))
        if want is None or (c.get("description") or "").strip() == want:
            continue
        old = c.get("referenceSheetImage")
        c["description"] = want
        A.drop_sheet(c)
        if old and project.get("referenceSheetImage") == old:  # the project's copy of the first ready sheet
            first = next((o["referenceSheetImage"] for o in chars if o.get("referenceSheetImage")), None)
            if first:
                project["referenceSheetImage"] = first
            else:
                project.pop("referenceSheetImage", None)
                project["referenceSheetStatus"] = "idle"
        changed.append(c)
    return changed


def _beat_list(beats: list) -> str:
    return ("beat " if len(beats) == 1 else "beats ") + ", ".join(map(str, beats))


def recast_lines(project: dict, recast: dict, changed: list[dict], stages=None) -> list[str]:
    """The log's line for each character in a run's "recast", from the project as the run will start (in memory)."""
    out = []
    for cid in recast:
        c = next(c for c in project["characters"] if c.get("id") == cid)
        who = f"[paperwing] recast {cid} ({c.get('name')}): "
        if not any(c is x for x in changed):
            out.append(who + "the film already has this description, " + (
                "and its sheet" if c.get("referenceSheetImage") else "and its sheet, missing, is drawn"))
            continue
        tagged = [s for s in project.get("scenes") or [] if cid in (s.get("characterIds") or [])]
        new = [s.get("index") for s in tagged if not s.get("keyframeImage")]
        kept = [s.get("index") for s in tagged if s.get("keyframeImage")]
        gets = "gets a new keyframe" if len(new) == 1 else "get new keyframes"
        keeps = "keeps its keyframe and clip" if len(kept) == 1 else "keep their keyframes and clips"
        out.append(who + "a new description, so its sheet is drawn again"
                   + (f"; {_beat_list(new)} {gets} with it" if new and "keyframes" in (stages or STAGES) else "")
                   + (f'; {_beat_list(kept)} {keeps}, drawn with the old sheet (a "visual" draws a beat again)'
                      if kept else ""))
    return out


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


def check_touch_up(project: dict, m: dict, touch: dict, model: str | None, mode: str, stages, remake, edits) -> float:
    """A run's "touch_up", checked against the film in its folder -> what it will cost. In `project` (in memory) the
    clips that opened on the old pictures are dropped, as the run drops them, for the estimate."""
    if mode == "fresh-rebuild" or "keyframes" in (remake or []) or "sheets" in (remake or []):
        raise ManifestError('"touch_up" changes the pictures the film has: this run draws them again')
    both = sorted(set(touch) & (set(m.get("_visual") or {}) | set(edits or {})))
    if both:
        raise ManifestError(f'"touch_up": beat {", ".join(map(str, both))} also has a "visual" or an "edit_clips" in '
                            "this run: do one at a time")
    try:
        T.check(project, touch, model)
    except T.TouchUpError as e:
        raise ManifestError(str(e)) from None
    usd = T.usd(project, touch, model)
    changed = [s for s in project["scenes"] if s.get("index") in touch and T.changes(s, touch[s["index"]])]
    needs = {"keyframes"} | ({"videos"} if any(s.get("videoClipUrl") for s in changed) else set())
    if stages and not needs <= set(stages):
        raise ManifestError(f'"touch_up" needs the stage {" and ".join(sorted(needs))} (this run\'s stages: '
                            f'{" ".join(stages)})')
    for s in changed:
        _patch(s, RETAKE_DROPS)
    return usd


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


REMAKE_STAGE = {"voices": "voices", "sheets": "sheets", "keyframes": "keyframes", "clips": "videos", "music": "music"}


def remake_from_env(env=None) -> tuple[str, ...] | None:
    """PAPERWING_REMAKE as kinds of asset (archive.REMAKE) in that order, or None (nothing made again)."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_REMAKE") or "").replace(",", " ").split()
    if not raw:
        return None
    bad = [x for x in raw if x not in A.REMAKE]
    if bad:
        raise ManifestError(f"PAPERWING_REMAKE: not something a run makes again: {', '.join(bad)} "
                            f"(choose from {', '.join(A.REMAKE)})")
    return tuple(k for k in A.REMAKE if k in raw)


def check_remake(remake, mode: str, stages=None):
    """A run's PAPERWING_REMAKE, checked against its mode and stages; raises ManifestError."""
    if mode == "fresh-rebuild":
        raise ManifestError("PAPERWING_REMAKE is for a film that has been made: this run is a fresh rebuild, which "
                            "makes everything again anyway")
    missing = [k for k in remake if stages and REMAKE_STAGE[k] not in stages]
    if missing:
        raise ManifestError(f"PAPERWING_REMAKE: {' '.join(missing)} need the stage "
                            f"{' '.join(REMAKE_STAGE[k] for k in missing)} (this run's stages: {' '.join(stages)})")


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


def beats_word(raw, where: str):
    """'35', 35 or 'story' -> 35 or "story"; None or '' -> None (Paperwing's "5 to 8"); refuses anything else."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, str):
        raw = raw.strip()
        if raw == "story":
            return raw
        if re.fullmatch(r"[0-9]+", raw):
            raw = int(raw)
    lo, hi = P.BEATS_RANGE
    if isinstance(raw, bool) or not isinstance(raw, int) or not lo <= raw <= hi:
        raise ManifestError(f'{where} must be a whole number of beats from {lo} to {hi}, or "story" (the whole '
                            f"manuscript), not {raw!r}")
    return raw


def beats_from(m: dict, env=None, given=None):
    """-> how many beats a storyboard the run makes is asked for: None (Paperwing's "5 to 8"), a number, or "story".
    `given` (the command line's --beats) overrides PAPERWING_BEATS (environment: the Cloud Run workflow's `beats`
    input, the studio's Film length), which overrides the manifest's "beats" when set."""
    if given is not None:
        return beats_word(given, "--beats")
    raw = ((env if env is not None else os.environ).get("PAPERWING_BEATS") or "").strip()
    if raw:
        return beats_word(raw, "PAPERWING_BEATS")
    return beats_word(m.get("beats"), 'the manifest\'s "beats"')


def beats_text(beats) -> str:
    """A run's "beats" in words ("" for Paperwing's "5 to 8")."""
    return "" if not beats else "the whole manuscript" if beats == "story" else f"{beats} beats"


def paperwing_from(m: dict) -> str:
    """-> the Paperwing whose requests a run sends: the manifest's "paperwing", or PAPERWING (32bc637) without one."""
    version = m.get("paperwing", PAPERWING)
    if version not in PAPERWING_VERSIONS:
        raise ManifestError(f'"paperwing" must be one of {list(PAPERWING_VERSIONS)}, not {version!r}')
    return version


LOCKED_KEYS = ("id", "name", "role", "description", "sheet_from")
# a saved version, as the workflow's `from` input names one (cloudrun.FROM without "new")
SHEET_FROM = re.compile(r"^(?:films|experiments)/[A-Za-z0-9][A-Za-z0-9_.-]{0,100}(?:@[0-9]{1,6})?$")
LOCKED_SHEETS = "cast.json"  # in the folder PAPERWING_LOCKED_SHEETS names: what fetch_locked_sheets fetched


def locked_cast_from(m: dict) -> list[dict]:
    """The manifest's "locked_cast" as [{"id", "name", "role" (None: not given), "description", "sheet_from" (None: the
    sheet is drawn)}]; refuses anything else."""
    raw = m.get("locked_cast")
    if not isinstance(raw, list) or not raw:
        raise ManifestError('"locked_cast" must be a list of characters, e.g. [{"id": "hou-yi", "name": "后羿", '
                            '"role": "...", "description": "...", "sheet_from": "films/pw_houyi@3"}]')
    out = []
    for i, e in enumerate(raw, 1):
        if not isinstance(e, dict):
            raise ManifestError(f'"locked_cast": entry {i} must be an object with "id", "name" and "description"')
        unknown = sorted(set(e) - set(LOCKED_KEYS))
        if unknown:
            raise ManifestError(f'"locked_cast" entry {i}: unknown {", ".join(unknown)} (an entry may give '
                                f'{", ".join(LOCKED_KEYS)})')
        for k in ("id", "name", "description"):
            if not (isinstance(e.get(k), str) and e[k].strip()):
                raise ManifestError(f'"locked_cast" entry {i}: "{k}" must be a text')
        if e["id"] != P.kebab(e["id"]) or len(e["id"]) > 64:  # Paperwing keeps every character id kebab-case
            raise ManifestError(f'"locked_cast": {e["id"]!r} is not a character id: short kebab-case, lower-case letters '
                                'and digits joined by -, e.g. "hou-yi"')
        if any(o["id"] == e["id"] for o in out):
            raise ManifestError(f'"locked_cast": {e["id"]!r} is listed twice')
        if e.get("role") is not None and not isinstance(e["role"], str):
            raise ManifestError(f'"locked_cast" {e["id"]}: "role" must be a text')
        frm = e.get("sheet_from")
        if frm is not None and not (isinstance(frm, str) and SHEET_FROM.match(frm) and ".." not in frm):
            raise ManifestError(f'"locked_cast" {e["id"]}: "sheet_from" must name a saved version, films/<id>[@N] or '
                                f'experiments/<id>[@N] (got {frm!r})')
        out.append({"id": e["id"], "name": e["name"].strip(), "role": e["role"].strip() if e.get("role") else e.get("role"),
                    "description": e["description"].strip(), "sheet_from": frm})
    return out


def house_look_from(m: dict) -> str:
    """The manifest's "house_look": a name of house_look.toml (house_look.NAMES: "people", or a folk such as "chinese")
    or "off", which takes a film's house look away; raises ManifestError for any other value, naming those the file
    has."""
    v = m["house_look"]
    if v == H.OFF or v in H.NAMES:
        return v
    raise ManifestError(f'"house_look" must name an entry of house_look.toml ({", ".join(H.NAMES)}) or be "{H.OFF}", '
                        f"not {v!r}")


def house_look_words(project: dict, had: str | None, look: str | None) -> str:
    """The plan line's words for the house look the run's pictures are drawn with (`had`: the one the film had,
    house_look.described; `look`: the manifest's)."""
    now = H.described(project.get("styleProfile"))
    if now is not None:
        return "; people drawn in the house look" + (f" ({now})" if now else "")
    return "; the house look taken off" if look == H.OFF and had is not None else ""


def fetch_locked_sheets(locked: list[dict], st, folder: str, media: bool = True, log=print) -> dict:
    """For each locked character with "sheet_from": read that version's record (the latest without @N) from the store
    `st` (store.Store), find its character of the same id and that one sheet, and download the sheet into `folder`
    (media=False, a dry run: the record only). Writes folder/cast.json, which `staged_sheets` reads in the run, and
    returns it. Raises ManifestError for a version that is not saved, or has no such character or sheet. The Cloud Run
    job calls it before the run (paperwing/job.py)."""
    from .store import StoreError, parse_ref, ref_text
    sheets = []
    for e in locked:
        if not e.get("sheet_from"):
            continue
        try:
            area, film, version = parse_ref(e["sheet_from"])
            rec = st.record(area, film, version)
        except StoreError as err:
            raise ManifestError(f'"locked_cast" {e["id"]}: cannot read {e["sheet_from"]} ({err.message})') from None
        if rec is None:
            raise ManifestError(f'"locked_cast" {e["id"]}: {e["sheet_from"]} is not saved in the bucket')
        at = ref_text(area, film, rec["version"])
        try:
            project = json.loads((rec.get("records") or {}).get("project.json") or "")
        except ValueError:
            raise ManifestError(f'"locked_cast" {e["id"]}: {at} has no project.json') from None
        cast = [c for c in project.get("characters") or [] if isinstance(c, dict)]
        c = next((c for c in cast if c.get("id") == e["id"]), None)
        if c is None:
            raise ManifestError(f'"locked_cast": {at} has no character {e["id"]!r} (its cast: '
                                f'{", ".join(str(x.get("id")) for x in cast) or "none"})')
        rel = c.get("referenceSheetImage")
        entry = (rec.get("files") or {}).get(rel) if isinstance(rel, str) else None
        if not entry:
            raise ManifestError(f'"locked_cast": {at} has no sheet of {e["id"]} ({c.get("name")}) to copy')
        sub = os.path.join(area, film, f"v{rec['version']}")
        if media:
            try:
                st.write_folder({"files": {rel: entry}}, os.path.join(folder, sub), what=f"{e['id']}'s sheet of {at}")
            except StoreError as err:
                raise ManifestError(f'"locked_cast" {e["id"]}: cannot fetch {at}\'s {rel} ({err.message})') from None
        sheets.append({"id": e["id"], "sheet_from": e["sheet_from"], "from": at, "sheet": rel,
                       "bytes": entry.get("bytes"), "file": f"{sub}/{rel}" if media else None,
                       "name": c.get("name"), "description": c.get("description")})
        log(f"[paperwing] locked cast: {e['id']}'s sheet is {at}'s {rel} ({(entry.get('bytes') or 0) / 1e6:.1f} MB)"
            + ("" if media else ", not downloaded in a dry run"))
        if (c.get("description") or "").strip() != e["description"]:
            log(f"[paperwing] warning: locked cast {e['id']}: the manifest's description is not {at}'s, which its "
                "sheet was drawn from")
    os.makedirs(folder, exist_ok=True)
    staged = {"sheets": sheets}
    with open(os.path.join(folder, LOCKED_SHEETS), "w", encoding="utf-8") as f:
        json.dump(staged, f, ensure_ascii=False, indent=1)
    return staged


def staged_sheets(locked: list[dict], folder: str | None) -> dict[str, dict]:
    """What fetch_locked_sheets fetched into `folder` (PAPERWING_LOCKED_SHEETS) for these entries: {id: {"from",
    "sheet", "bytes", "file" (an absolute path, or None in a dry run)}}; {} without a folder."""
    if not folder:
        return {}
    try:
        with open(os.path.join(folder, LOCKED_SHEETS), encoding="utf-8") as f:
            listed = json.load(f).get("sheets") or []
    except (OSError, ValueError, AttributeError) as e:
        raise ManifestError(f"PAPERWING_LOCKED_SHEETS: no fetched sheets in {folder} ({e})") from None
    out = {}
    for e in locked:
        got = next((s for s in listed if s.get("id") == e["id"] and s.get("sheet_from") == e.get("sheet_from")), None)
        if e.get("sheet_from") and got:
            path = os.path.join(folder, got["file"]) if got.get("file") else None
            if path and not os.path.isfile(path):
                raise ManifestError(f"PAPERWING_LOCKED_SHEETS: {e['id']}'s sheet is missing from {folder}")
            out[e["id"]] = {**got, "file": path}
    return out


def locked_plan(locked: list[dict], staged: dict, project: dict, storyboard: bool) -> tuple[list[str], list[dict], str]:
    """What a run does with the locked cast: -> (ids whose sheet it copies in, the Studio's locked_cast entries, the
    log line's words). `storyboard`: the run makes a storyboard (every locked character is then built anew)."""
    chars = {c.get("id"): c for c in project.get("characters") or [] if isinstance(c, dict)}
    copy_in, words = [], []
    for e in locked:
        c = chars.get(e["id"])
        got = staged.get(e["id"]) or {}
        notes = []
        if not storyboard and c is None:
            words.append(f"{e['id']} (not in the film's cast: locked_cast changes the cast when a run makes the "
                         "storyboard)")
            continue
        if not storyboard and (c.get("name"), c.get("description")) != (e["name"], e["description"]):
            notes.append("the film has another name or description for it: locked_cast changes the cast when a run "
                         "makes the storyboard")
        if e.get("sheet_from"):
            if storyboard or not c.get("referenceSheetImage"):
                copy_in.append(e["id"])
                notes.append(f"sheet copied from {got.get('from') or e['sheet_from']}"
                             + (f": {got['sheet']}, {(got.get('bytes') or 0) / 1e6:.1f} MB" if got else
                                ", which the Cloud Run job fetches from the bucket before the run"))
            elif c.get("referenceSheetFrom") and c["referenceSheetFrom"] == got.get("from", c["referenceSheetFrom"]):
                notes.append(f"keeps its sheet from {c['referenceSheetFrom']}")
            else:  # a sheet of its own, or one from another version: left as it is, keyframes and clips with it
                notes.append(f"keeps the sheet it has, not {got.get('from') or e['sheet_from']}'s: remake its sheets "
                             "to put that one in")
        words.append(e["id"] + (f" ({'; '.join(notes)})" if notes else ""))
    entries = [{**e, "from": (staged.get(e["id"]) or {}).get("from"), "file": (staged.get(e["id"]) or {}).get("file")}
               for e in locked]
    return copy_in, entries, "; locked cast: " + ", ".join(words)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("kind") != "paperwing":
        raise ManifestError("not a paperwing manifest")
    if sum(bool(m.get(k)) for k in ("pilot", "custom", "archive", "film")) != 1:
        raise ManifestError('give exactly one of "pilot", "custom", "archive" or "film"')
    if "film" in m and m["film"] is not True:
        raise ManifestError('"film" must be true: the run works on the film already in its output folder')
    if not isinstance(m.get("export_only", False), bool):
        raise ManifestError('"export_only" must be true or false')
    peak = m.get("peak_limit")
    if peak is not None and (isinstance(peak, bool) or not isinstance(peak, (int, float)) or not -6 <= peak <= -0.5):
        raise ManifestError('"peak_limit" must be a number of dBFS from -6 to -0.5 (e.g. -2)')
    if "seam_pause" in m:
        seam_pause_from(m)
    if "house_look" in m:
        m["_house_look"] = house_look_from(m)
    if "music_loop" in m:
        music_loop_from(m)
    if "loudness" in m:
        loudness_from(m)
    if "title_order" in m:
        title_order_from(m)
    if "captions" in m:
        captions_from(m["captions"], '"captions"')
    try:
        m["_voice_takes"], m["_use_voice_take"] = V.parse(m)
    except V.VoiceTakeError as e:
        raise ManifestError(str(e)) from None
    try:
        m["_edit_clips"] = E.parse(m)
    except E.ClipEditError as e:
        raise ManifestError(str(e)) from None
    try:
        m["_touch_up"] = T.parse(m)
    except T.TouchUpError as e:
        raise ManifestError(str(e)) from None
    if m["_touch_up"] and not m.get("film"):
        raise ManifestError('"touch_up" is for a "film" manifest: the film must have the pictures it changes')
    if m["_edit_clips"] and not m.get("film"):
        raise ManifestError('"edit_clips" is for a "film" manifest: the film must have the clips it edits')
    if (m["_voice_takes"] or m["_use_voice_take"]) and not m.get("film"):
        raise ManifestError('"voice_takes" and "use_voice_take" are for a "film" manifest: the film must have its lines')
    if m.get("mode", "smart-complete") not in MODES:
        raise ManifestError(f'"mode" must be one of {list(MODES)}')
    parallel_from(m, env={})  # the manifest's own "parallel", checked even when the environment overrides it
    Choices.from_manifest(m, env={})  # its models, "clips" and "takes" (choices.py), likewise
    beats_from(m, env={})  # and its "beats"
    paperwing_from(m)
    if "locked_cast" in m:
        m["_locked_cast"] = locked_cast_from(m)
        if paperwing_from(m) != PAPERWING:
            raise ManifestError(f'"locked_cast" needs Paperwing {PAPERWING}\'s requests: {paperwing_from(m)} had no '
                                'locked cast')
    if "recast" in m:
        m["_recast"] = recast_from(m)
        if m.get("archive"):
            raise ManifestError('"recast" redraws a character of a film that has been made, not of an archive (its '
                                '"remake": ["sheets"] redraws every sheet)')
        if paperwing_from(m) != PAPERWING:
            raise ManifestError(f'"recast" needs Paperwing {PAPERWING}\'s requests: "paperwing": "{paperwing_from(m)}" '
                                "sends AI Studio's Nov 30 requests, to compare films made from the same inputs")
        for e in m.get("_locked_cast") or []:
            if e["id"] in m["_recast"] and e.get("sheet_from"):
                raise ManifestError(f'"recast": {e["id"]}\'s sheet is copied from {e["sheet_from"]} ("locked_cast" '
                                    '"sheet_from"), never drawn')
            if e["id"] in m["_recast"] and e["description"] != m["_recast"][e["id"]]:
                raise ManifestError(f'"recast": "locked_cast" gives {e["id"]} another description: give it the same one '
                                    'in both, so a storyboard made later keeps the new design')
    review_from(m, env={})  # the manifest's own "review"
    rounds = m.get("rejudge_rounds", 2)
    if isinstance(rounds, bool) or not isinstance(rounds, int) or not REJUDGE_ROUNDS[0] <= rounds <= REJUDGE_ROUNDS[1]:
        raise ManifestError(f'"rejudge_rounds" must be a whole number from {REJUDGE_ROUNDS[0]} to {REJUDGE_ROUNDS[1]}')
    if "compare_with" in m:
        from .store import StoreError, parse_ref
        try:
            if not isinstance(m["compare_with"], str):
                raise StoreError(400, "not text")
            parse_ref(m["compare_with"])
        except StoreError:
            raise ManifestError('"compare_with" must name a saved version, e.g. "experiments/kuafu-long@1"') from None
    if "pronunciation" in m and not isinstance(m["pronunciation"], str):
        raise ManifestError('"pronunciation" must be text: Paperwing\'s Pronunciation Guide')
    m["_dir"] = os.path.dirname(os.path.abspath(path))
    if "story" in m:
        if not m.get("film"):
            raise ManifestError('"story" goes with "film" (a custom story names its text in "custom": {"source"})')
        if not isinstance(m["story"], str) or not m["story"]:
            raise ManifestError('"story" must name a text file beside the manifest')
        try:
            with open(os.path.join(m["_dir"], m["story"]), encoding="utf-8") as f:
                m["_story"] = f.read().strip()
        except OSError as e:
            raise ManifestError(f'"story": cannot read {m["story"]} ({e.strerror})') from None
        if not m["_story"]:
            raise ManifestError(f'"story": {m["story"]} is empty')
    if "lines" in m:
        m["_lines"] = lines_from(m)
    for key in ("motion", "visual"):
        if key in m:
            m["_" + key] = prompts_from(m, key)
    if "mood" in m:
        m["_mood"] = moods_from(m)
    if "cast" in m:
        m["_cast"] = cast_from(m)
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


def base_locale(m: dict, project: dict | None = None) -> str:
    """The language the film's picture is made in: the pilot's, the custom story's, the archive's ("locale", else
    the one it was saved in), or for a "film" manifest the project's own."""
    if m.get("film"):
        return (project or {}).get("language") or "en"
    if m.get("archive"):
        return m.get("locale") or A.archive_locale(m["_archive"])
    return pilot_project(m["pilot"])["language"] if m.get("pilot") else m["custom"].get("language", "en")


DUB_KEYS = ("locale", "voice", "lines", "pronunciation", "captions", "voice_takes", "use_voice_take")


def dubs(m: dict, project: dict | None = None) -> list[dict]:
    """The manifest's "dub" entries as [{"locale", "voice"[, "lines": {beat: line}][, "pronunciation"]}]. A "film"
    manifest's language and beats are the film's: they are checked once its project is read (`project`)."""
    raw = m.get("dub") or []
    if not isinstance(raw, list):
        raise ManifestError('"dub" must be a list of locales, e.g. ["en"]')
    out = []
    base = base_locale(m, project) if project is not None or not m.get("film") else None
    for d in raw:
        d = {"locale": d} if isinstance(d, str) else dict(d) if isinstance(d, dict) else {}
        loc = d.get("locale")
        if loc not in LOCALES:
            raise ManifestError(f'"dub" locales must be among {list(LOCALES)}')
        if loc == base:
            raise ManifestError(f'"dub": {loc} is the language the film is made in')
        if any(o["locale"] == loc for o in out):
            raise ManifestError(f'"dub": {loc} is listed twice')
        unknown = sorted(set(d) - set(DUB_KEYS))
        if unknown:
            raise ManifestError(f'"dub" {loc}: unknown {", ".join(unknown)} (an entry may give {", ".join(DUB_KEYS)})')
        entry = {"locale": loc, "voice": d.get("voice")}
        if "lines" in d:
            entry["lines"] = dub_lines(m, loc, d["lines"], project)
        if "pronunciation" in d:
            if not isinstance(d["pronunciation"], str):
                raise ManifestError(f'"dub" {loc}: "pronunciation" must be a text (that language\'s guide)')
            entry["pronunciation"] = d["pronunciation"].strip()
        if "captions" in d:
            entry["captions"] = captions_from(d["captions"], f'"dub" {loc}: "captions"')
        if "voice_takes" in d or "use_voice_take" in d:  # that language's lines recorded alone (voicetakes.apply_dub)
            try:
                takes, picks = V.parse(d)
            except V.VoiceTakeError as e:
                raise ManifestError(f'"dub" {loc}: {e}') from None
            entry.update({"takes": takes, "picks": picks})
        out.append(entry)
    return out


def dub_lines(m: dict, loc: str, raw, project: dict | None = None) -> dict[int, str]:
    """A dub entry's "lines": {"1": "Long ago, ..."} -> {1: "Long ago, ..."}, the lines that language records in place
    of the captions; only for a "film" manifest, whose beats exist, and only beats the film has."""
    if not m.get("film"):
        raise ManifestError(f'"dub" {loc}: "lines" go with "film": they are the lines of a film\'s beats')
    if not isinstance(raw, dict) or not raw:
        raise ManifestError(f'"dub" {loc}: "lines" must map beat numbers to lines, e.g. {{"1": "Long ago, ..."}}')
    out = {}
    for k, v in raw.items():
        if not (isinstance(k, str) and k.isascii() and k.isdigit() and int(k) >= 1):
            raise ManifestError(f'"dub" {loc}: {k!r} is not a beat number')
        if not (isinstance(v, str) and v.strip()):
            raise ManifestError(f'"dub" {loc}: beat {k} needs a line')
        out[int(k)] = v.strip()
    if project is not None:
        have = {s.get("index") for s in project.get("scenes") or []}
        missing = sorted(set(out) - have)
        if missing:
            raise ManifestError(f'"dub" {loc}: {project.get("title")} has no beat {", ".join(map(str, missing))}')
    return out


def new_project(m: dict, out_dir: str | None = None) -> dict:
    """The project a manifest's first run starts from. An archive's media is copied into out_dir/media (required)."""
    if m.get("film"):
        raise ManifestError('a "film" manifest works on the film in its output folder, and there is none: the Cloud '
                            'Run job writes the film from the bucket there first (paperwing/job.py)')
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
    left out the storyboard does not count for a run that includes it: that run still has the Director rebuild it.
    A "film" manifest (a run the studio started: one press of Auto Produce, run once, as the job never retries) does
    what was pressed: "Rebuild From Scratch" rebuilds a film that an earlier fresh rebuild made."""
    mode = m.get("mode", "smart-complete")
    if m.get("film"):
        return mode
    done = project.get("autoProduce") or {}
    if mode == "fresh-rebuild" and done.get("mode") == "fresh-rebuild":
        if "storyboardAt" in done or "storyboard" not in (stages or STAGES):
            return "smart-complete"
    return mode


def _record_fresh_pass(studio: Studio, ledger: Ledger, stages) -> None:
    """A fresh rebuild of stages without the storyboard: record it in the project with the run's first paid call, so a
    re-run of the manifest continues as "smart-complete" instead of paying for every asset of those stages again."""
    def mark(_rec):  # from whichever thread made the call (studio.run's `parallel`): under the studio's lock
        with studio.lock:
            if (studio.p.get("autoProduce") or {}).get("mode") != "fresh-rebuild":
                studio.p["autoProduce"] = {"mode": "fresh-rebuild", "stages": list(stages), "startedAt": now_ms()}
                studio.save()
    ledger.on_record = mark


def run(manifest_path: str, out_dir: str, dry_run: bool = False, api_key: str | None = None, log=print,
        parallel: int | None = None, retake=None, clips: str | None = None, beats=None) -> dict:
    """Run a manifest. `parallel` (the command line's --parallel) overrides PAPERWING_PARALLEL and the manifest's
    "parallel" (parallel_from); `retake` (beat numbers, the command line's --retake) overrides PAPERWING_RETAKE;
    `clips` (the command line's --clips) overrides PAPERWING_CLIPS and the manifest's "clips" (clips_from); `beats`
    (the command line's --beats) overrides PAPERWING_BEATS and the manifest's "beats" (beats_from)."""
    m = load(manifest_path)
    width = parallel_from(m, given=parallel)
    choices = Choices.from_manifest(m, given=clips)  # other models, clip options, takes: none is Paperwing's run
    beats = beats_from(m, given=beats)
    version = paperwing_from(m)
    checking = review_from(m)
    os.makedirs(out_dir, exist_ok=True)
    pj = os.path.join(out_dir, "project.json")
    fresh = not os.path.isfile(pj)
    if checking == "only":
        return _review_only(m, out_dir, fresh, dry_run, api_key, log, retake or remake_from_env())
    if checking in JUDGE_TESTS:
        return _judge_test(checking, m, out_dir, fresh, dry_run, api_key, log, retake or remake_from_env())
    if m.get("export_only"):
        return _export_only(m, out_dir, fresh, dry_run, log, retake or remake_from_env())
    if fresh and dry_run and m.get("archive"):  # a dry run writes nothing: open the archive in a scratch folder
        with tempfile.TemporaryDirectory(prefix="paperwing-archive-") as tmp:
            project = new_project(m, tmp)
    else:
        project = new_project(m, out_dir) if fresh else json.load(open(pj, encoding="utf-8"))
    base = base_locale(m, project)
    if m.get("film") and m["_dub"]:
        m["_dub"] = dubs(m, project)  # the film's own language and beats
    for d in m["_dub"]:
        if d.get("takes") or d.get("picks"):  # before anything is paid: the beats and takes named exist
            try:
                V.check(set_locale_script(switch_project_audio_locale(project, d["locale"]), d.get("lines"),
                                          d.get("pronunciation")), d["takes"], d["picks"], lambda p, s: True)
            except V.VoiceTakeError as e:
                raise ManifestError(f'"dub" {d["locale"]}: {e}') from None
    if "pronunciation" in m and get_project_audio_locale(project) == base:  # in memory: the estimate counts the re-voice
        project["pronunciationGuide"] = m["pronunciation"]
    if "_story" in m:  # in memory: a storyboard the estimate plans reads it
        project["sourceText"] = m["_story"]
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
    # in memory here, after the retakes as in the run: the estimate counts what the storyboard edits make again
    new_lines = set_lines(project, m["_lines"], mode) if "_lines" in m else []  # scenes whose narration changed
    if "_motion" in m:
        set_motion(project, m["_motion"], mode)
    if "_mood" in m:
        set_moods(project, m["_mood"], mode)
    if "_cast" in m:
        set_cast(project, m["_cast"], mode)
    if "_visual" in m:
        if stages and not {"keyframes", "videos"} <= set(stages):
            raise ManifestError(f'"visual" needs the stages keyframes and videos (this run\'s stages: {" ".join(stages)})')
        set_visual(project, m["_visual"], mode)
    recast = None  # the characters whose description "recast" changes
    if "_recast" in m:
        if fresh:
            raise ManifestError(f'"recast": {out_dir} has no film yet, so there is no character to draw again')
        check_recast(project, m["_recast"], mode, stages)
        recast = set_recast(project, m["_recast"])  # in memory here: the estimate counts the sheets drawn again
    remake = remake_from_env()
    if remake:
        if fresh:
            raise ManifestError(f"PAPERWING_REMAKE: {out_dir} has no film yet, so there is nothing to make again")
        check_remake(remake, mode, stages)
        A.drop_assets(project, remake)  # in memory here: the estimate counts what is made again
    recast_said = recast_lines(project, m["_recast"], recast, stages) if recast is not None else []
    vtakes, vpicks = m.get("_voice_takes") or {}, m.get("_use_voice_take") or {}
    if vtakes or vpicks:
        # a new caption alone (the narration as it was) leaves the recording, and so the takes, as they are; a new
        # narration with "voice_takes" records takes of the new line and puts the first that fits in, but a take
        # chosen by number in the same run would be one of the old line's
        both = sorted(set(vpicks) & {s["index"] for s in new_lines})
        if both:
            raise ManifestError(f"beat {', '.join(map(str, both))}: a new line (\"lines\") cannot go with "
                                "\"use_voice_take\" in one run, whose takes read the old line: give the new line "
                                "\"voice_takes\" (the first that fits goes in), then choose one in a later run")
        try:
            V.check(project, vtakes, vpicks, is_scene_voice_fresh)
        except V.VoiceTakeError as e:
            raise ManifestError(str(e)) from None
        for b in set(vtakes) | set(vpicks):  # in memory: those beats' lines will be up to date, as the run leaves them
            sc = project["scenes"][b - 1]
            sc["recordedNarrationText"] = sc["narrationText"]
            sc["recordedPronunciationGuide"] = normalize_pronunciation_guide(project.get("pronunciationGuide"),
                                                                             sc.get("pronunciationNotes"))
    edits = m.get("_edit_clips") or {}
    if edits:
        if stages and "videos" not in stages:
            raise ManifestError(f'"edit_clips" needs the stage videos (this run\'s stages: {" ".join(stages)})')
        again = sorted(set(edits) & (set(retake or []) | set(m.get("_lines") or {}) | set(m.get("_visual") or {})))
        if again:
            raise ManifestError(f'"edit_clips": this run makes the clip of beat {", ".join(map(str, again))} again '
                                "(a retake, a new line or a new picture): edit the new clip in a later run")
        try:
            E.check(project, edits)
        except E.ClipEditError as e:
            raise ManifestError(str(e)) from None
    touch, touch_usd = m.get("_touch_up") or {}, 0.0
    if touch:
        touch_usd = check_touch_up(project, m, touch, choices.fal_picture, mode, stages, remake, edits)
    look = m.get("_house_look")  # None: the film keeps the house look it has (none: Paperwing's style block)
    had_look = H.described(project.get("styleProfile"))
    if look is not None:  # in memory here: the plan line says what the pictures are drawn with
        project["styleProfile"] = dict(project.get("styleProfile") or {})
        H.put(project["styleProfile"], look)
    locked = m.get("_locked_cast") or []
    staged = staged_sheets(locked, os.environ.get("PAPERWING_LOCKED_SHEETS")) if locked else {}
    est = estimate(project, mode, m["_dub"], stages, version, beats=beats, **choices.prices(),
                   kept={e["id"] for e in locked if e.get("sheet_from")})
    copy_in, locked_entries, locked_words = locked_plan(locked, staged, project, est["storyboard"]) if locked else \
        ([], None, "")
    choices.add_takes(est, project)
    if vtakes:
        est["usd"] = round(est["usd"] + V.usd(vtakes, VOICE_TAKE_USD), 2)
    edits_usd = E.usd(project, edits) if edits else 0.0
    est["usd"] = round(est["usd"] + edits_usd + touch_usd, 2)
    dub_takes = {d["locale"]: d["takes"] for d in m["_dub"] if d.get("takes")}
    for t in dub_takes.values():
        est["usd"] = round(est["usd"] + V.usd(t, VOICE_TAKE_USD), 2)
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
        "the film as saved" if m.get("film") else "pilot " + project["id"] if project.get("isPilot") else \
        "custom story"
    log(f"[paperwing] {project['title']} ({project['nativeTitle']}), {source}, {mode}: "
        + (f"a new storyboard of about {est['beats']} beats" if est["storyboard"] else f"{est['beats']} beats")
        + f"; to make: about {est['video_seconds']} s of {choices.video_word()} video, {est['images']} images, {est['cues']} mood cues"
        + (f", {'/'.join(d['locale'] + (' with its own lines' if d.get('lines') else '') for d in m['_dub'])} dub "
           f"(~${est['dub_usd']:.2f})" if m["_dub"] else "")
        + f"; estimated ${est['usd']:.2f}" + (f", budget ${budget:.2f}" if budget else "")
        + (f"; stages: {' '.join(stages)} only" if stages else "")
        + (f"; retaking the clip of beat {', '.join(str(b) for b in retake)}" if retake else "")
        + (f"; making the film's {' and '.join(remake)} again" if remake else "")
        + (f"; editing the clip of beat {', '.join(map(str, sorted(edits)))} (~${edits_usd:.2f})" if edits else "")
        + (f"; touching up the picture of beat {', '.join(map(str, sorted(touch)))} (~${touch_usd:.2f})" if touch else "")
        + (f"; {', '.join(f'{n} voice takes of beat {b}' for b, n in sorted(vtakes.items()))} "
           f"(~${V.usd(vtakes, VOICE_TAKE_USD):.2f})" if vtakes else "")
        + (f"; putting in {', '.join(f'take {k} of beat {b}' for b, k in sorted(vpicks.items()))}" if vpicks else "")
        + "".join(f"; {loc} dub: {', '.join(f'{n} voice takes of beat {b}' for b, n in sorted(t.items()))} "
                  f"(~${V.usd(t, VOICE_TAKE_USD):.2f})" for loc, t in dub_takes.items())
        + "".join(f"; {d['locale']} dub: putting in {', '.join(f'take {k} of beat {b}' for b, k in sorted(d['picks'].items()))}"
                  for d in m["_dub"] if d.get("picks"))
        + choices.describe(est)
        + ((f"; the Director asked for {beats_text(beats)}" if est["storyboard"] else
            f"; beats: {beats_text(beats)} is for a new storyboard, and this run keeps the film's") if beats else "")
        + locked_words
        + house_look_words(project, had_look, look)
        + (f"; Paperwing {version} (Nov 30) requests" if version != PAPERWING else "")
        + (f"; then a review (~${review_usd:.2f})" if checking == "on" else
           "; then the free checks" if checking == "free" else "")
        + (f"; up to {width} paid steps at once" if width > 1 else ""))
    for line in recast_said:
        log(line)
    if dry_run:
        if capped:
            log(f"[paperwing] warning: {capped}; a paid run of this manifest is refused")
        return {"estimated_usd": est["usd"], "spent_usd": 0.0}
    if capped:
        raise capped
    unfetched = [i for i in copy_in if not (staged.get(i) or {}).get("file")]
    if unfetched:
        raise ManifestError(f'"locked_cast": the sheet of {", ".join(unfetched)} from another film has not been fetched: '
                            "the Cloud Run job fetches it from the bucket before the run (paperwing/job.py, into the "
                            "folder PAPERWING_LOCKED_SHEETS names)")
    choices = choices.for_run(log)  # None: Paperwing's run; a fal.ai model without FAL_KEY stops here
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
    before = ledger.total
    ai = Client(api_key=api_key, ledger=ledger, log=log)  # no retries, as Paperwing: a re-run is the retry
    studio = Studio(project, out_dir, ai, log) if fresh else Studio.open(out_dir, ai, log)
    studio.choices = choices  # unset: Paperwing's models and requests
    studio.beats = beats  # unset: Paperwing's "5 to 8" beats
    studio.paperwing = version  # unset: 32bc637's requests
    if locked:
        studio.locked_cast = locked_entries  # unset: the Director designs the cast, as Paperwing's Auto Produce
    if look is not None:  # unset: the film's own house look; given, it is put back after a storyboard the run makes
        studio.house_look = look
        if studio.put_house_look():  # an existing film (a new one has it already, from the project above)
            with studio.lock:
                studio.save()
            log("[paperwing] the house look taken off" if look == H.OFF else
                f"[paperwing] people drawn in the house look ({look}), saved with the film")
    for s in retake_scenes(studio.p, retake, mode, stages) if retake else []:
        studio.update_scene(s["id"], RETAKE_DROPS)  # saved: a run that stops before the new clip still lacks one
    if remake:  # saved: a run that stops part-way still lacks what it had not made again
        with studio.lock:
            A.drop_assets(studio.p, remake)
            studio.save()
        log(f"[paperwing] making the film's {' and '.join(remake)} again")
    if copy_in and not est["storyboard"]:  # a storyboard the run makes puts them in itself
        studio.put_locked_sheets()
    if mode == "fresh-rebuild" and stages and "storyboard" not in stages:
        _record_fresh_pass(studio, ledger, stages)
    if get_project_audio_locale(studio.p) != base:  # a run that stopped mid-dub: the picture's own locale first
        log(f"[paperwing] switching audio back to {base}")
        studio.switch_audio_locale(base)
    if "pronunciation" in m and studio.p.get("pronunciationGuide") != m["pronunciation"]:
        log(f"[paperwing] pronunciation guide: {m['pronunciation'] or '(none)'}")
        studio.p["pronunciationGuide"] = m["pronunciation"]  # as typed into Paperwing's field: saved with the project
        studio.save()
    if "_story" in m and (studio.p.get("sourceText") or "").strip() != m["_story"]:
        log(f"[paperwing] story text from {m['story']} ({len(m['_story'])} characters)")
        studio.p["sourceText"] = m["_story"]  # as pasted into Paperwing's Source Story Manuscript
        studio.save()
    early = {b: m["_lines"][b] for b in vtakes if b in (m.get("_lines") or {})}
    if early:  # a new line with voice takes: the line first, so that the takes read it
        with studio.lock:
            now = set_lines(studio.p, early, mode)
            studio.save()
        if now:
            log(f"[paperwing] new line for beat {', '.join(str(s['index']) for s in now)}: recorded alone "
                "(\"voice_takes\"), the first take that fits goes into its chapter; the clip is made again")
    if vtakes or vpicks:  # before Auto Produce, which would otherwise record every line again for a stale one
        try:
            V.apply(studio, vtakes, vpicks, is_scene_voice_fresh, log)
        except V.VoiceTakeError as e:
            raise ManifestError(str(e)) from None
    if "seam_pause" in m or "music_loop" in m or "loudness" in m or "title_order" in m or "captions" in m:
        with studio.lock:
            if apply_render_options(studio.p, m, log):
                studio.save()
    if "_lines" in m or "_motion" in m or "_visual" in m or "_recast" in m or "_mood" in m or "_cast" in m:
        with studio.lock:  # as typed into Paperwing's storyboard stage (and its style bible stage: "recast")
            was = json.dumps(studio.p, sort_keys=True)
            changed = set_lines(studio.p, m["_lines"], mode) if "_lines" in m else []
            moved = set_motion(studio.p, m["_motion"], mode) if "_motion" in m else []
            mooded = set_moods(studio.p, m["_mood"], mode) if "_mood" in m else []
            if mooded:
                log(f"[paperwing] new music mood for beat {', '.join(str(s['index']) for s in mooded)}: free, the "
                    "next render plays it")
            cast = set_cast(studio.p, m["_cast"], mode) if "_cast" in m else []
            if cast:
                log(f"[paperwing] new cast for beat {', '.join(str(s['index']) for s in cast)}: retake them (or give "
                    "them a new picture) to send their clips the new sheets")
            drawn = set_visual(studio.p, m["_visual"], mode) if "_visual" in m else []
            if "_recast" in m:  # logged above (recast_lines)
                set_recast(studio.p, m["_recast"])
            if json.dumps(studio.p, sort_keys=True) != was:
                studio.save()
        if drawn:
            log(f"[paperwing] new picture for beat {', '.join(str(s['index']) for s in drawn)}: their keyframes and "
                "clips are made again")
        if changed:
            log(f"[paperwing] new lines for beat {', '.join(str(s['index']) for s in changed)}: their voices and "
                "clips are made again")
        if moved:
            kept = [str(s["index"]) for s in moved if s.get("videoClipUrl") and s not in changed]
            log(f"[paperwing] new motion for beat {', '.join(str(s['index']) for s in moved)}"
                + (f" (beat {', '.join(kept)} keep their clips: retake them to use it)" if kept else ""))
    stopped = None
    wide = {"parallel": width} if width > 1 else {}  # unset: studio.run exactly as it always ran
    try:
        if touch:  # likewise
            T.apply(studio, touch, choices.fal_picture, RETAKE_DROPS, log)
        if edits:  # before Auto Produce, which then makes only what the film still lacks
            E.apply(studio, edits, log)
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
        _export(studio, None, f"{slug}.webm", f"{slug}.mp4", log, failed, m.get("peak_limit"))
    dubbed = []
    for d in m["_dub"] if not stopped and (not stages or "videos" in stages) else []:
        try:  # AudioLocaleSwitcher: the dub's One-Take only (TTS + alignment); the picture stays as it is
            studio.dub(d["locale"], voice=d["voice"], lines=d.get("lines"), pronunciation=d.get("pronunciation"),
                       takes=d.get("takes"), picks=d.get("picks"), hold=dub_hold)
        except StopRun as e:
            stopped = str(e)
            log(f"[paperwing] stopped during the {d['locale']} dub: {e}. Run the manifest again to continue.")
            break
        except V.VoiceTakeError as e:  # the dub as recorded is kept, and rendered
            log(f"[paperwing] {d['locale']} dub: voice takes: {e}")
        dubbed.append(d["locale"])
        held = dub_holds(studio.p, d["locale"])
        if held:
            log(f"[paperwing] {d['locale']} dub: the narration outlasts the clip of beat "
                + ", ".join(f"{b} ({sec:g} s)" for b, sec in held) + "; the film holds its last frame there")
        if m.get("export", True) and done:
            _export(studio, d["locale"], f"master_{d['locale']}.webm", f"master_{d['locale']}.mp4", log, failed,
                    m.get("peak_limit"), d.get("captions"))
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


def dub_hold(project: dict, scene: dict) -> float:
    """Seconds the beat's narration, in the project's active locale, outlasts its clip (0 with no clip)."""
    clip = scene.get("videoDurationSec")
    if not (scene.get("videoClipUrl") and clip):
        return 0.0
    return round(R.visible_seconds(project, scene) - float(clip), 2)


def dub_holds(project: dict, locale: str) -> list[tuple[int, float]]:
    """[(beat, seconds)] for each beat whose clip the dub's narration outlasts by more than half a second: the film
    shows its last frame that long (the review's "hold", review.visible_seconds, in that language's timing)."""
    p = switch_project_audio_locale(project, locale)  # a copy: the project stays as it is
    return [(s.get("index"), h) for s in p["scenes"] for h in [dub_hold(p, s)] if h > V.HOLD_SEC]


def _export_only(m: dict, out_dir: str, fresh: bool, dry_run: bool, log, retake) -> dict:
    """"export_only": render the film in out_dir as it is (Export Story Film, WebM and MP4), with no paid call. Every
    beat needs its clip; nothing else runs."""
    if fresh:
        raise ManifestError(f'"export_only": {out_dir} has no film to render')
    if retake or retake_from_env() or stages_from_env():
        raise ManifestError('"export_only" renders the film as it is: give no stages or retakes with it')
    with open(os.path.join(out_dir, "project.json"), encoding="utf-8") as f:
        p = json.load(f)
    missing = [str(s.get("index")) for s in p.get("scenes") or [] if not s.get("videoClipUrl")]
    log(f"[paperwing] {p['title']} ({p['nativeTitle']}): render the film as it is, {len(p.get('scenes') or [])} beats;"
        " estimated $0.00")
    if missing or not p.get("scenes"):
        raise ManifestError(f"{p['title']} has no clip for beat {', '.join(missing) or '1'} yet: make the clips first "
                            "(Auto Produce), then render the film")
    if dry_run:
        return {"estimated_usd": 0.0, "spent_usd": 0.0}
    studio = Studio.open(out_dir, Client(api_key="", ledger=Ledger(None, 0.0)), log)
    if apply_render_options(studio.p, m, log):
        studio.save()
    failed = []
    _export(studio, None, f"{p['slug']}.webm", f"{p['slug']}.mp4", log, failed, m.get("peak_limit"))
    if failed:
        report_failed_exports(failed, out_dir, log)
    return {"estimated_usd": 0.0, "spent_usd": 0.0, "stopped": None, "dubbed": [],
            "export_failed": [f"{name}: {err}" for name, err in failed]}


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
                                     os.path.join(out_dir, f"{project['slug']}.mp4"), log, **_limit(m.get("peak_limit")))
        except Exception as e:  # the review goes on without the film's checks and judge
            log(f"[paperwing] export failed: {e}")
    budget, minutes = caps(m)
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
    before = ledger.total
    r = R.review(out_dir, Client(api_key=api_key, ledger=ledger, log=log), log)
    return {"estimated_usd": usd, "spent_usd": round(ledger.total - before, 4), "stopped": r.get("stopped"),
            "dubbed": [], "export_failed": []}


def _judge_test(mode: str, m: dict, out_dir: str, fresh: bool, dry_run: bool, api_key: str | None, log, retake,
                pull=None) -> dict:
    """PAPERWING_REVIEW=again or pairs: measure the clip judge on the film in out_dir as it is, within the manifest's
    budget and minutes; nothing else runs and the film is unchanged. "again": review.rejudge, writing rejudge.json.
    "pairs": review.compare against the version the manifest's "compare_with" names, writing pairs.json; `pull`
    (ref, folder, project, out_dir, log) writes that version's project.json and the clips that differ into folder
    (default: from the bucket, `pull_compared`)."""
    if fresh:
        raise ManifestError(f"PAPERWING_REVIEW={mode}: {out_dir} has no film to judge")
    if retake or retake_from_env() or stages_from_env():
        raise ManifestError(f"PAPERWING_REVIEW={mode} judges the film as it is: give no stages or retakes with it")
    if mode == "pairs" and not m.get("compare_with"):
        raise ManifestError('PAPERWING_REVIEW=pairs needs the manifest\'s "compare_with": the version whose clips to '
                            'set beside this film\'s (e.g. "experiments/kuafu-long@1")')
    with open(os.path.join(out_dir, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    title = project.get("title") or "the film"
    rounds = m.get("rejudge_rounds", 2)
    with tempfile.TemporaryDirectory(prefix="paperwing-compare-") as other:
        if mode == "again":
            usd = R.rejudge_usd(project, rounds)
            log(f"[paperwing] {title}: the clip judge again, {rounds}x on each clip; estimated ${usd:.2f}")
        else:
            other_project = (pull or pull_compared)(m["compare_with"], other, project, out_dir, log)
            if any(R._has_clip(out_dir, s) for s in project["scenes"]):
                n, bound = len(R.pairs_of(project, out_dir, other_project, other)), ""
            else:  # a dry run pulls no clips, so which ones differ is not known here: every beat both have a clip for
                theirs = {s.get("index") for s in other_project["scenes"] if s.get("videoClipUrl")}
                n = sum(1 for s in project["scenes"] if s.get("videoClipUrl") and s.get("index") in theirs)
                bound = "at most "
            usd = R.compare_usd(n)
            log(f"[paperwing] {title}: {bound}{n} beats whose clip differs from {m['compare_with']}'s, each judged "
                f"side by side in both orders; estimated {bound}${usd:.2f}")
        if dry_run:
            return {"estimated_usd": usd, "spent_usd": 0.0}
        budget, minutes = caps(m)
        ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
        before = ledger.total
        ai = Client(api_key=api_key, ledger=ledger, log=log)
        r = R.rejudge(out_dir, ai, log, rounds) if mode == "again" else \
            R.compare(out_dir, other, ai, log, other_name=m["compare_with"])
    return {"estimated_usd": usd, "spent_usd": round(ledger.total - before, 4), "stopped": r.get("stopped"),
            "dubbed": [], "export_failed": []}


def pull_compared(ref: str, folder: str, project: dict, out_dir: str, log) -> dict:
    """Write the saved version `ref` names into `folder` for review.compare: its project.json, and the clips of the
    beats whose clip differs from this film's (the others are not needed). -> its project."""
    from .store import open_store, parse_ref, sha256_file
    st = open_store(log=log)
    area, film, version = parse_ref(ref)
    rec = st.record(area, film, version)
    if rec is None:
        raise ManifestError(f'"compare_with": {ref} does not exist')
    other = json.loads((rec.get("records") or {}).get("project.json") or "{}")
    if not other.get("scenes"):
        raise ManifestError(f'"compare_with": {ref} has no storyboard')
    with open(os.path.join(folder, "project.json"), "w", encoding="utf-8") as f:
        json.dump(other, f, ensure_ascii=False)
    mine = {s.get("index"): s for s in project.get("scenes") or []}
    files, got = rec.get("files") or {}, 0
    for s in other["scenes"]:
        rel, here = s.get("videoClipUrl"), mine.get(s.get("index"))
        e = files.get(rel) if rel else None
        if not e or not R._has_clip(out_dir, here) or R.clip_sha(out_dir, here) == e["sha256"]:
            continue
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        st.b.download(e["object"], path)
        if sha256_file(path) != e["sha256"]:
            raise ManifestError(f"{e['object']} does not match its version record")
        got += 1
    log(f"[paperwing] {ref}: {got} clips that differ from this film's")
    return other


def seam_pause_from(m: dict):
    """The manifest's "seam_pause" as the film keeps it ("seamPause"): True (the narrator's own median pause between
    beats, cinema.resolve_seam_pause), a number of seconds, or None for false (Paperwing's timing)."""
    v = m["seam_pause"]
    if v is False:
        return None
    if v is True or v == "natural":
        return True
    lo, hi = SEAM_PAUSE_RANGE
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise ManifestError(f'"seam_pause" must be true, false or a number of seconds from {lo:g} to {hi:g} (e.g. 1.2)')
    return float(v)


def apply_seam_pause(project: dict, m: dict, log) -> bool:
    """Set the film's "seamPause" from the manifest's "seam_pause" (a deviation: Paperwing's export joins One-Take
    chapters with about 0.1 s between the voices) -> whether it changed. Absent from the manifest: the film keeps
    what it has."""
    if "seam_pause" not in m:
        return False
    want = seam_pause_from(m)
    if project.get("seamPause") == want or (want is None and "seamPause" not in project):
        return False
    if want is None:
        project.pop("seamPause", None)
        log("[paperwing] seam pause off: the One-Take chapters meet as Paperwing joins them")
    else:
        project["seamPause"] = want
        log(f"[paperwing] seam pause: {resolve_seam_pause(project):g} s where one chapter of narration meets the next"
            + (" (the narrator's median pause between beats)" if want is True else ""))
    return True


def music_loop_from(m: dict):
    """The manifest's "music_loop" as the film keeps it ("musicLoop"): "seamless", or None for false (Paperwing's
    loop)."""
    v = m["music_loop"]
    if v is False:
        return None
    if v == "seamless":
        return v
    raise ManifestError('"music_loop" must be "seamless" or false')


def apply_music_loop(project: dict, m: dict, log) -> bool:
    """Set the film's "musicLoop" from the manifest's "music_loop" (a deviation: Paperwing loops each mood cue as
    decoded, its encoder padding and all, so the music drops out for ~50 ms and restarts at every loop) -> whether it
    changed. Absent from the manifest: the film keeps what it has."""
    if "music_loop" not in m:
        return False
    want = music_loop_from(m)
    if project.get("musicLoop") == want or (want is None and "musicLoop" not in project):
        return False
    if want is None:
        project.pop("musicLoop", None)
        log("[paperwing] music loop: Paperwing's, each mood cue looped as decoded")
    else:
        project["musicLoop"] = want
        log("[paperwing] music loop: seamless, each mood cue's padding trimmed and its tail crossfaded into its head")
    return True


def loudness_from(m: dict):
    """The manifest's "loudness" as the film keeps it ("loudnessTarget"): LUFS from -24 to -10, or None for false
    (the mix as it comes, Paperwing's)."""
    v = m["loudness"]
    if v is False:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not -24 <= v <= -10:
        raise ManifestError('"loudness" must be a number of LUFS from -24 to -10 (e.g. -14), or false')
    return v


def apply_loudness(project: dict, m: dict, log) -> bool:
    """Set the film's "loudnessTarget" from the manifest's "loudness" (a deviation: Paperwing exports the mix at
    whatever loudness its gains give, about -13 LUFS for a Chinese film and -17.4 for an English one; YouTube turns a
    loud film down to about -14 but never a quiet one up) -> whether it changed. Absent from the manifest: the film
    keeps what it has."""
    if "loudness" not in m:
        return False
    want = loudness_from(m)
    if project.get("loudnessTarget") == want or (want is None and "loudnessTarget" not in project):
        return False
    if want is None:
        project.pop("loudnessTarget", None)
        log("[paperwing] loudness: the mix as it comes, as Paperwing's")
    else:
        project["loudnessTarget"] = want
        log(f"[paperwing] loudness: the rendered film brought to {want:g} LUFS, its peaks limited after")
    return True


def title_order_from(m: dict):
    """The manifest's "title_order" as the film keeps it ("titleOrder"): "narration", or None for false (Paperwing's
    order, the Chinese title first)."""
    v = m["title_order"]
    if v is False:
        return None
    if v == "narration":
        return v
    raise ManifestError('"title_order" must be "narration" or false')


def apply_title_order(project: dict, m: dict, log) -> bool:
    """Set the film's "titleOrder" from the manifest's "title_order" (a deviation: Paperwing's title and end cards
    lead with the Chinese title whatever the narration's language) -> whether it changed. Absent from the manifest:
    the film keeps what it has."""
    if "title_order" not in m:
        return False
    want = title_order_from(m)
    if project.get("titleOrder") == want or (want is None and "titleOrder" not in project):
        return False
    if want is None:
        project.pop("titleOrder", None)
        log("[paperwing] title order: Paperwing's, the Chinese title first")
    else:
        project["titleOrder"] = want
        log("[paperwing] title order: the title and end cards lead with the title in the narration's language")
    return True


def captions_from(v, what: str) -> str:
    """A manifest's caption choice, one of Paperwing's (StageScreeningRoom's Captions: native, bilingual, en, zh,
    off)."""
    if v not in CAPTION_MODES:
        raise ManifestError(f"{what} must be one of {', '.join(CAPTION_MODES)}")
    return v


def apply_captions(project: dict, m: dict, log) -> bool:
    """Set the film's "captionMode" from the manifest's "captions", as an owner picks Captions in Paperwing's Screening
    Room (not a deviation: Paperwing's own setting) -> whether it changed. Absent: the film keeps what it has."""
    if "captions" not in m:
        return False
    want = captions_from(m["captions"], '"captions"')
    if project.get("captionMode") == want:
        return False
    project["captionMode"] = want
    log(f"[paperwing] captions: {want}, as the Screening Room's Captions choice (free, the next render shows them)")
    return True


def apply_render_options(project: dict, m: dict, log) -> bool:
    """The manifest's render options saved with the film (seam pause, music loop, loudness, title order, captions)
    -> whether any changed."""
    return (apply_seam_pause(project, m, log) | apply_music_loop(project, m, log) | apply_loudness(project, m, log)
            | apply_title_order(project, m, log) | apply_captions(project, m, log))


def _limit(peak_limit) -> dict:
    """export_story_film's peak_limit, passed only when a manifest asks for one (the deviation "peak_limit")."""
    return {} if peak_limit is None else {"peak_limit": float(peak_limit)}


def _export(studio: Studio, locale: str | None, webm: str, mp4: str, log, failed: list | None = None,
            peak_limit: float | None = None, captions: str | None = None):
    """Export Story Film for one audio locale (StageScreeningRoom names a locale's film master_<locale>), leaving the
    project in the locale it was in. `captions` (a dub's "captions") is this film's Captions choice, as an owner sets
    it in the Screening Room before exporting that language's film; the project keeps its own. A failure is logged and added to `failed`, not raised, so the run carries on and
    saves everything; manifest.run reports it at the end (report_failed_exports) and the run command then fails."""
    from . import cinema
    base = get_project_audio_locale(studio.p)
    try:
        if locale and locale != base:
            studio.switch_audio_locale(locale)
            if not is_locale_recorded(studio.p):
                log(f"[paperwing] {locale}: not every beat is recorded; no master_{locale} film")
                return
        cinema.export_story_film(studio.out, os.path.join(studio.out, webm), os.path.join(studio.out, mp4), log,
                                 **_limit(peak_limit), **({"caption_mode": captions} if captions else {}))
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
