# storyvid: architecture

storyvid makes narrated picture-book films in a painted-paper style from public-domain stories, for Paperwing
Animation Studios. One pipeline makes them: a Python port of Paperwing Studio (`paperwing/`). Every paid run happens
on a Google Cloud Run job. Every version of every film is kept in a private Google Cloud Storage bucket. The owner
watches, edits and compares films on a private website: Paperwing's own screens, over that bucket. This document
covers how the parts fit together and why they are built this way.

This document describes the system as of the commit it is in. Any commit that changes the architecture updates it in
the same commit, so `git log -p docs/ARCHITECTURE.md` shows how the architecture evolved. (Before 2026-12-08 the
repository also held an earlier procedural pipeline of rigged paper puppets, `storyvid/` and `hybrid/`; it is in the
history from that date back.)

---

## 1. Overview

**What a film is.** A story is told in 5–8 beats (more for a long manuscript). Each beat has:

- a narrated line;
- a keyframe painted from the characters' sheets;
- one Gemini Omni video clip that starts on that keyframe.

Mood music loops under the narration. The film is exported the way Paperwing's Screening Room exports it: 1280×720,
30 fps, WebM (VP9 + Opus), plus an H.264 MP4. A second language can be recorded over the same picture.

**The parts.**

| Part | What it does | Code |
|---|---|---|
| Pipeline | Paperwing's Auto Produce: storyboard, One-Take narration, cast sheets, keyframes, clips, mood cues, export; sends Gemini exactly Paperwing's requests (`paperwing/parity` checks it) | `paperwing/*.py`, manifests in `paperwing/runs/` |
| Runs | One Cloud Run execution per run, started from the site (Auto Produce, the .mp4 render) or from GitHub Actions (a Claude Code session dispatches a manifest); loads the film, makes it within the run's budget and time limit, saves it | `paperwing/job.py`, `paperwing/cloudrun.py`, `paperwing/webapp/runs.py`, `cloudrun/`, `.github/workflows/cloud-run.yml` |
| Fixes | The site's Generate buttons (one keyframe, clip, voice, sheet…): a Cloud Run service that sends Gemini Paperwing's request for that one press, within the film's fix budget | `paperwing/service.py`, `paperwing/fixes.py`, `paperwing/ticket.py` |
| Storage | The bucket: `films/` (official) and `experiments/` (pipeline iterations); every save a version, each paid file uploaded as it lands, checkpoints for runs in progress, the Library's preview copies | `paperwing/gcs.py`, `paperwing/store.py`, `paperwing/previews.py` (docs/STORAGE.md) |
| Site | https://paperwing-studio.vercel.app/, behind a sign-in: Paperwing's React screens (gallery, stages, Screening Room) over the bucket, a versions page per film, edits kept in a draft and saved as versions; its Generate, Auto Produce and render buttons go to Cloud Run | `paperwing/ui/`, `paperwing/webapp/`, `api/studio.py`, `middleware.ts`, `vercel.json` (docs/VERCEL.md) |

**The films** are 精卫填海 Jingwei Fills the Sea and 夸父逐日 Kuafu Chases the Sun (Mandarin), Little Red Riding Hood and
The Tortoise and the Hare (English). The first three are Paperwing's pilots, each made by a fresh rebuild (the `*_r3`
manifests: the Director re-run on the manuscript, then everything else made new); the Tortoise is a custom story.
Stories must be free to use (CLAUDE.md).

---

## 2. Tech stack at a glance

| Layer | Technology | Code |
|---|---|---|
| Pipeline | Python 3.12, standard library plus `requests` and NumPy | `paperwing/` |
| Models | Gemini over REST, as Paperwing's `@google/genai` calls them: `gemini-4-hydrogen` (Director with Google Search grounding, cast list, aligning a take to its beats), `gemini-3.8-flash-tts` (narration), `gemini-3.1-flash-lite` (whether a keyframe uses a character's sheet), `gemini-nano-banana-2.1` (sheets, keyframes; `gemini-3.1-flash-lite-image` at draft quality), `gemini-omni-1.2-flash` (clips), `lyria-3-clip-preview` (mood cues) | `pipeline.py`, `genai.py` |
| Export | Paperwing's Canvas drawing on Skia (`skia-python`: HarfBuzz shaping, the page's web fonts), Web Audio automation mixed offline in NumPy, ffmpeg (libvpx-vp9 + Opus, libx264 + AAC) | `cinema.py`, `canvas.py`, `audio_param.py`, `fonts.py` |
| Parity check | Node runs Paperwing's TypeScript server functions with the real SDK beside the port, on the same inputs and canned replies | `paperwing/parity/` |
| Runs | Google Cloud Run job (4 vCPU, 8 GiB) and service (the Generate buttons; 1 vCPU, 2 GiB, scales to zero) from one image, Artifact Registry, Secret Manager (the Gemini key), Cloud Logging; GitHub Actions builds and deploys; the site and GitHub Actions start runs | `cloudrun/`, `.github/workflows/cloud-run.yml` |
| Storage | Google Cloud Storage JSON API over `requests`; keyless sign-in (GitHub and Vercel OIDC tokens through Workload Identity Federation, the metadata server on Cloud Run); V4 signed links for media | `gcs.py`, `store.py` |
| Site | Vercel: a Python function (the API) and Routing Middleware (the sign-in); Paperwing's React 19 screens built with Vite | `api/studio.py`, `paperwing/webapp/`, `middleware.ts`, `paperwing/ui/` |

---

## 3. System diagram

```text
                       GitHub Actions (cloud-run.yml)           the site (Vercel, behind a sign-in)
                       check inputs ─► deploy if the job        Paperwing's screens ◄─► API (api/studio.py)
                       runs other code ─► start                   │ │ read films, keep a draft, save versions,
                                   │   ┌──── Auto Produce, render ┘ │ promote; signed links; tickets, estimates
                                   │   │  (FILM, BUDGET_USD)        │
                                   │   │      Generate (one scene, with a ticket) ─► Cloud Run service
                                   │   │                            │                paperwing-api ─► Gemini
                                   ▼   ▼                            ▼                (service.py)  ─► bucket
 paperwing/runs/<film>.json ─► Cloud Run job paperwing-run ─► bucket (Google Cloud Storage, private)
 (budget_usd, minutes)         (paperwing/job.py)               films/<id>/v<N>/       every version
                               load ─► make ─► save             experiments/<id>/v<N>/ pipeline iterations
                                 │      │        ▲              renders/               films, previews,
                                 │      ▼        │                                     run checkpoints
                                 │   python -m paperwing make ──┘ each paid file as it lands
                                 │   (Auto Produce ─► Gemini; export ─► WebM + MP4)
                                 └── the film's latest version, or a run's checkpoint
```

---

## 4. The pipeline: Paperwing, ported to Python (`paperwing/`)

Since 2026-11-30 the films are made with a Python port of Paperwing Studio
([zwangab91/paperwing-studio](https://github.com/zwangab91/paperwing-studio), port pinned at `32bc637`). It sends
Gemini exactly the requests Paperwing's own server sends: `paperwing/parity/compare.py` runs Paperwing's TypeScript
server functions (with the real `@google/genai` SDK) and the port side by side on the same inputs and canned replies,
and all 15 request cases match byte for byte (URL, JSON body, key headers), as do the beat timings the storyboard
returns. The port can also send the requests of Paperwing as it was on Nov 30 (`b6556b2`, the code AI Studio's own
Kuafu was made with): a manifest's `"paperwing": "b6556b2"`, in the deviations below; `compare.py --version b6556b2`
checks that against a `b6556b2` checkout, case by case (its 15 cases, with a Chinese storyboard in place of the locked
cast, which `b6556b2` did not have). `paperwing/parity/archive_check.py` checks a whole run that starts from a
Paperwing archive (a manifest's `"archive"`, below): it runs the manifest over canned replies and compares every
keyframe and clip request with what Paperwing's Auto Produce asks its server for on the same project (its argument
building transcribed from `autoPipelineRunner.ts`, each clip's length from its `computeTargetVideoDurationSec`, each
request sent by its real server functions). For AI Studio's Kuafu at `b6556b2` all 12 match (6 keyframes, 6 clips).

```text
 pilot storyboard ──or── manuscript ─► [Director: gemini-4-hydrogen, with Google Search grounding]
        │                                   5–8 beats of 6–10 s (more for a long manuscript), each beat
        │                                   ceil(estimate + 0.8 s); any beat over 13.8 s split by the model
        ▼
 [One-Take narration: gemini-3.8-flash-tts reads chapters of ≤ 6 beats / ~55 s in a bedtime read-aloud cadence;
  silence valleys + a Gemini alignment pass slice each take into beats; beats still over 13.8 s are split again
  and re-voiced]
        ▼
 [cast sheets: gemini-nano-banana-2.1, one per character, each anchored on the first sheet's paper craft]
        ▼
 [keyframes: one full-frame illustration per beat from the tagged characters' sheets + the latest earlier
  keyframe that shares a character]
        ▼
 [clips: gemini-omni-1.2-flash, one per beat, keyframe as frame 0 + up to 4 sheets, length ceil(voice + 0.9 s), 3–15 s]
        ▼
 [mood cues: lyria-3-clip-preview, one loop per mood the story uses]
        ▼
 [export: Paperwing's Screening Room, drawn on Skia at exact 1/30 s steps, Web Audio graph mixed offline]
        ─► WebM (VP9 4.5 Mbps + Opus, as Paperwing exports) + H.264 MP4
        ▼ (optional, manifest "dub")
 [audio locale dub: the other language's One-Take over the same picture (TTS + alignment only)]
        ─► master_<locale>.webm / .mp4
```

| Module | Ports |
|---|---|
| `pipeline.py` | `server/geminiPipeline.ts`: prompts, schemas, request bodies, One-Take DSP (WAV parsing, silence valleys, slicing with fades) |
| `genai.py` | the `@google/genai` calls over REST (one attempt per call, as the SDK makes without `retryOptions`), plus a spend ledger with a budget and a time limit (`StopRun`); both safe to share between threads (`parallel`, below) |
| `studio.py` | the stage buttons' handlers (`Stage*.tsx`), Auto Produce's own steps (`src/utils/autoPipelineRunner.ts`, both modes) and the audio-locale switcher's dub (`AudioLocaleSwitcher.tsx`); `project.json` + `media/` files, saved after every step so a run resumes where it stopped |
| `locales.py` | `src/utils/audioLocales.ts`: one picture, a script and narration per language (`audioLocales`, `activeAudioLocale`), archive refs |
| `moods.py`, `measure.py` | `src/utils/musicMoods.ts`, `pronunciationGuide.ts`, the estimates and media measuring in `apiClient.ts` |
| `cinema.py`, `canvas.py`, `audio_param.py`, `fonts.py` | `src/utils/cinemaEngine.ts`: a CanvasRenderingContext2D stand-in on Skia (HarfBuzz shaping, per-character font fallback, the web fonts the page loads with Chrome's weight matching and optical sizing), and Web Audio `AudioParam` automation rendered incrementally |
| `manifest.py` | `"kind": "paperwing"` manifests (`paperwing/runs/`), made by `python -m paperwing make` on Cloud Run |
| `models.toml`, `models.py`, `choices.py`, `fal.py` | not ported: the models and ways of asking a manifest may choose in place of Paperwing's (the deviations `image_model`, `clip_model`, `clips`, `takes`, below); the catalogue with settings and prices, its reader, a run's choices, the fal.ai client |
| `house_look.toml`, `house_look.py` | not ported: the Paperwing house look for people (the deviation `house_look`, below); its texts, and their reader |
| `art_style.toml`, `art_style.py` | not ported: other art styles than painted paper for a run's pictures and clips (the deviation `art_style`, below, for trials); the styles' words, and the client that puts them into Paperwing's requests |
| `archive.py` | `src/utils/googleDriveArchive.ts` `loadProjectFromDrive` ("Load from Drive"): a Paperwing Studio archive folder (`project_manifest.json`, `01_story/` … `06_renders/`) as a project, for a manifest's `"archive"` |
| `gcs.py`, `store.py` | not ported (Paperwing saves to Drive by hand): the bucket and its film versions, below |
| `pilots.json`, `pilot_assets/` | `src/data/pilotStories.ts` and the pilot art Paperwing ships |

**Auto Produce modes.** `studio.run(..., mode=)` and a manifest's `"mode"` take Paperwing's two Auto Produce modes.
`"smart-complete"` ("Complete Missing Steps", the default) keeps every finished asset whose inputs are unchanged, so a
pilot keeps the storyboard it ships with. `"fresh-rebuild"` re-runs the Director on the manuscript even for a pilot,
with search grounding, and redraws, re-voices, re-animates and re-scores everything. Paperwing's newest 夸父 (Dec 2,
2026, on YouTube) was made this way, and so are the `*_r3` manifests. A fresh rebuild happens once per output folder:
the project records it (`autoProduce`), and a resumed run of the same manifest continues as "smart-complete", so
nothing is paid for twice (`manifest.run_mode`). A run of all stages records it when the rebuilt storyboard lands, as
before. A run of stages that leave out the storyboard (`PAPERWING_STAGES`, below) records it with its first paid call
(`autoProduce.stages`, `startedAt`), so its re-runs continue too; such a pass does not count for a later run that
includes the storyboard, which still has the Director rebuild it once. A run the site starts (a `"film"` manifest,
one press of Auto Produce) is not a re-run: its "Rebuild From Scratch" rebuilds even a film an earlier fresh rebuild
made (every r3 film was), and "Complete Missing Steps" is how to carry on from a run that stopped. Story Beats' "Keep cast locked" (`castLocked`) sends the existing cast to the Director, which
keeps it verbatim with its sheets; Auto Produce never sends it, as in Paperwing.

**Auto Produce and the stage buttons are different code paths.** Paperwing's Auto Produce (`autoPipelineRunner.ts`)
does not call the stage components' handlers; it has its own copy of each step, and the two differ. `studio.run` runs
Auto Produce's steps (`Studio.auto_narration`, `auto_cast_sheets`, `auto_keyframes`, `auto_clips`, `auto_music`); the
`stage*` methods are the buttons, used by the web app's per-stage actions. What Auto Produce does that the buttons
do not:

- It first writes its fixed parameters into the project (`resolveAutoParameters`, lines 89-103): images at `high`
  quality, clip length `auto` (from the voice), the language's default narrator if none is set, and search grounding
  on unless the project stores a value (a stored `null` stays off). A paid run therefore overrides those knobs.
- Narration: the One-Take session, then every beat still over 13.8 s is split by the model and its parts re-voiced,
  up to three levels deep (`depth < 2`), each part's clip locked to `ceil(voice + 1.0)`. A failed split or part voice
  ends the run (no try in Paperwing); a split that returns no beats keeps the beat. The buttons split one level fewer
  in Stage 4, mark a failed split as an error on the beat, and fill missing beat fields differently.
- Sheets: a failed sheet (and, without a cast, a failed master sheet) is marked and the run goes on; the keyframe
  step never draws a missing sheet, it sends the beat's characters as words only. The Keyframes button draws missing
  sheets first.
- Keyframes: the previous frame sent with a beat is the latest earlier keyframe sharing a character (cast mode), or,
  for a style-only beat, only the immediately preceding beat's frame. The first keyframe drawn becomes the project's
  `coverImage` if it has none.
- Clips: only beats with a keyframe are animated, each from its own keyframe with the length mode `auto`; a beat whose
  keyframe failed is skipped, and no keyframe or voice is made on the side. Auto Produce also re-renders a clip whose
  narration changed since it was rendered; the "Render all AI clips" button renders only beats without a clip, and
  draws a missing keyframe first.
- Cues: each cue is marked `generating` while composed; the project's `musicAudio` is set from `heroic-warm`, or from
  the first cue composed when it has none.
- However the run ends (an error, the budget or time limit), every `generating` flag is reset to `ready` if its asset
  exists, else `idle` (`cleanupGeneratingFlags`), so a resumed run and the web app see the true state.

Calls are not retried: `@google/genai` 3.7.0 makes one attempt when `retryOptions` is not given, and Paperwing does not
give it. A re-run of the manifest is the retry. `Client(retries=N)` (CLI `--retries N`) opts in to retrying after a
network error, 429 or 5xx (a deviation); the workflow and manifests never set it.

**When a call is recorded as paid.** The ledger (`genai.Ledger`, `<out>/spend.json`) records a paid call the moment
Gemini accepts it (an HTTP 200), at an estimated price (`genai.UPCOMING`, or an Omni clip's seconds at the video list
price) and flagged `unconfirmed`; once the answer has been read, the record is priced from its usage and the flag is
dropped. A poll, stream or parse that fails after Gemini took the job therefore still counts against the budget and in
the film's cost; an HTTP error is not billed and not recorded. An Omni record also keeps the interaction's id
(`interaction`) and, when the clip came back as a link rather than inline, its URI (`video_uri`). A clip whose one
download failed is paid for but not in the project, and a re-run renders it again: re-fetching it instead would skip a
request Paperwing sends, so it would have to be an opt-in deviation, and it is not built.

**Audio locales (a second language over the same picture).** Paperwing keeps the active language's script and
narration on the beats and every language's own copy in `audioLocales[<locale>]`. Switching (`locales.py`,
`Studio.switch_audio_locale`) saves the outgoing language and brings up the other. The first time, each beat's
translation becomes its line and its old line the caption, and the audio is cleared. Keyframes, clips, cues and beat
lengths are never touched. "Record One-Take dub" (`Studio.record_one_take_dub`) records one One-Take session of every
beat in the active language: TTS and alignment only, no split, no clip re-render, no change to `durationSec`, so a
dubbed line can run longer or shorter than its clip. Once a project has `audioLocales`, its narration files carry the
locale (`voice-<beat>-zh.wav`), so the two languages' takes do not overwrite each other. Export renders the active
language: its narration, its kicker, and its line first in bilingual captions. Paperwing names a language's film
`master_<locale>`.

- CLI: `python -m paperwing dub OUT --locale en [--voice Puck]` switches, records the dub unless every beat already
  has a take of its line (`--force` records again), and switches back (`--stay` keeps it active).
  `python -m paperwing export OUT --locale en` exports that language's film as `master_en.webm`.
- Manifest: `"dub": ["en"]` (or `[{"locale": "en", "voice": "Puck"}]`) records each listed language after the main
  stages and the main film, and exports `master_<locale>.webm/.mp4`. Its dry-run estimate adds about $0.11 per
  One-Take chapter (≤ 6 beats / ~55 s) per language. A re-run does not record a dub again.
  On a `"film"` manifest (a finished film from the bucket; its language and beats are the film's, checked once the run
  reads it) an entry may give the dub its own script: `"lines": {"1": "Long ago, ..."}` are recorded in place of the
  captions it would otherwise read (Paperwing's own way: switch the language, type the lines in its storyboard, record
  the One-Take dub), and `"pronunciation"` is that language's guide (`locales.set_locale_script`). The captions under
  the dub stay the film's own lines, and the picture is untouched. A line or guide that differs from the recorded
  take's records the whole dub again (`is_locale_recorded(..., guide=True)`). Because each scene lasts its slice of
  the take, a dubbed line written for its beat keeps the scene near its clip; the run names any beat whose dub outlasts
  its clip by more than half a second (`manifest.dub_holds`, the review's hold measure), where the film holds the
  clip's last frame. `paperwing/runs/pw_kuafu_dub_en.json` is Kuafu's English narration, written for the ear.
  An entry's `"captions"` is that language's film's Captions choice alone (Paperwing's Screening Room setting, one of
  `native`, `bilingual`, `en`, `zh`, `off`), as an owner sets it before exporting that film and sets it back: a Chinese
  dub with `"captions": "zh"` gives `master_zh` Chinese text only (its line alone under the picture, the Chinese title
  alone on the title and end cards, the kicker 纸 翼 拼 贴 绘 本, 完 at the end), while the film's own film and its
  saved `captionMode` stay as they are (`cinema.export_story_film(caption_mode=...)`; free, no request changes).
- A manifest's `"captions"` (the same choices) sets the film's own `captionMode`, as an owner picks Captions in the
  Screening Room, and is saved with the film (absent: as the film has it); `export --captions` sets it for one render.
  Not a deviation: Paperwing's own setting, which its films leave at `bilingual`.
- Port conveniences, not Paperwing behaviour: the CLI and manifest leave the project in the language its picture was
  made in (they switch back after a dub or export, and a manifest run that stopped mid-dub switches back before the
  main stages), so Auto Produce never sees the dub's lines as changed narration and re-renders clips.

**Pronunciation guide.** Paperwing's story stage has a Pronunciation Guide field (`project.pronunciationGuide`, one per
audio locale): entries split on commas, semicolons and new lines; `A = B` makes the voice read B wherever the line has
A (the captions keep A), and any other entry is a hint added to the voice's style as "Pronunciation guidance (follow
exact readings and tones): ...". Each take records the guide it was read with (`recordedPronunciationGuide`); when the
guide changes a beat's reading, Auto Produce's "Complete Missing Steps" records the One-Take again and keeps the
keyframes and clips, whose lines are unchanged (`is_scene_voice_fresh`, `is_scene_video_fresh`). A manifest's
`"pronunciation"` (text) sets the field for the film's own language at the start of every run, as an owner types it
into Paperwing; absent, the project keeps its own (Paperwing's pilots and AI Studio's 夸父 have none). Gemini's TTS
reads 夸父 as either kuā fù (right) or the literary kuā fǔ, a draw: AI Studio's take happened to say fù and
`kuafu-aistudio-prompts`' said fǔ, both without a guide, so `pw_kuafu_r3.json` and
`pw_kuafu_aistudio_prompts_guide.json` carry the hint `夸父 (Kuā Fù — 父 is fourth tone fù as in 父亲 / not fǔ)`.
Likewise a `"film"` manifest's `"story"` (a text file beside it) sets the project's story text, Paperwing's Source Story
Manuscript, at the start of every run, as an owner pastes it in: an experiment can rebuild a film from a new text
(`pw_kuafu_long.json`: `kuafu_long_zh.txt`, about 5 minutes) without changing the film, where `store story` saves a
text as the film's own next version. Its `"lines"` (`{"12": ["narration", "English caption"], ...}`) set beats'
narration and caption translation at the start of every run, as an owner types them into Paperwing's storyboard stage
(`set_lines`; refused with a fresh rebuild, which writes new lines): Paperwing's own freshness rules then record the
One-Take again and make only those beats' clips again (for example, to give back text the Director condensed when a
film's narration, recorded again, comes out shorter than it must last); a new translation alone changes only the
caption. Its `"motion"` (`{"10": "Kuafu plants his staff…"}`) sets beats' motion prompts, the storyboard's direction
for each clip, the same way (`set_motion`). Paperwing makes a clip again only for a new line, so such a beat keeps its
clip until it is retaken (`retake`), and its retake sends the new motion in Paperwing's own request: for a direction
the clip model keeps failing (`pw_kuafu_long_fix.json`: walking beats drawn as a treadmill, a prompt asking for fans
nobody holds). Its `"visual"` (`{"40": "Five children…"}`) sets beats' visual prompts, the description each keyframe is
drawn from, as an owner edits one and presses that keyframe's Generate (`set_visual`): a beat whose visual prompt
changed loses its keyframe and the clip that opens on it, and Auto Produce draws and animates it again, once (for a
group Paperwing's keyframes draw as copies of one character sheet: Kuafu's elders and children). Its `"mood"`
(`{"38": "heroic-warm"}`, one of `heroic-warm`, `somber-tense`, `joyful-finale`) sets beats' music mood, which of
the film's Lyria cues plays under them, as an owner picks it in the storyboard stage (`set_moods`): free when the film
already has that cue, and the next render plays it (Jack's beat 38: its somber-tense cue faded to about -62 dB under
the line, so the music seemed to stop; heroic-warm carries on from beat 37's). Its `"cast"` (`{"37": [],
"39": ["hou-yi"]}`) sets which characters beats show, their `characterIds`, as an owner ticks them in the storyboard
stage (`set_cast`, with the storyboard's rule: `referenceMode` "full" with characters, "style-only" without): those
pick the sheets sent with the beat's keyframe and clip. Like `"motion"` it makes nothing again by itself; the beat's
retake sends Paperwing's own clip request with the new cast's sheets (后羿's beats 37 and 39: five takes hatched the
金乌 sheet's crow out of the struck suns, the crow the keyframe already draws flat inside each sun). Its `"recast"`
(`{"golden-harp": "An ornate standing harp…"}`) gives a character a new description and draws only that sheet again
(a deviation: "Deliberate deviations" below).

**Automatic review** (`paperwing/review.py`; not part of Paperwing, opt-in, and it changes no Paperwing request). It
reads a finished project folder and writes `review.json` beside `project.json`; the film itself is not touched. It
scores the owner's evaluation dimensions (Dec 2026) and two of ours, 1-5 each (`dimensions`, `DIMENSIONS`):

| Dimension | Evidence |
|---|---|
| identity | film judge (every character the same in every beat, against the sheets); capped at 3 (one beat) or 2 (more) by clips whose judge or frame checks find drift, an extra copy or the sheet in the picture |
| correctness | the lowest of: pronunciation (narration judge), faithfulness to the source and the tale (story judge), picture matching the words (film judge); capped by garbled text in the picture, and by clips that do not follow their beat's direction (clip judge: a major `direction` problem, or a direction score of 1 or 2) |
| coherence | film judge (continuity of props, setting and positions between beats, no action cut mid-motion, an ending); capped by a picture standing still ≥ 3 s (frame checks) |
| style | film judge, against the intended look: a hand-painted tissue-paper collage picture book in the manner of Eric Carle, and the project's `styleProfile` |
| engaging | film judge (hook in the first 15 s, pacing, variety, arc, payoff) |
| duration | the rendered film's length against `TARGET_MINUTES` (5-10): 5 inside, falling in proportion outside |
| aesthetics | film judge (composition, colour, light); capped by broken anatomy in a clip |
| music | film judge (fits each mood, changes smoothly, sits under the narration) |
| narration | film judge (pace, warmth, clarity, emotion, sync) with the narration judge's note on the delivery |
| story | the lower of the story judge's plot and language scores |
| technical | frame and sound checks of the rendered film: loudness, true peak, silences, black pictures |

- Free checks (ffmpeg and numpy, no calls). Per beat with a clip: *jumps*, frames whose grey difference from the
  frame before is over 12 levels and 8× the clip's median change, told apart as the character sheet itself (the frame
  looks more like a tagged character's sheet than like the frame before it), a flash (the picture comes back within
  0.5 s; the way back is part of the same finding) or a hard cut; the *opening*, the correlation of the first frame's
  grey picture with the keyframe's (0.92–1.00 measured on clips that open on their keyframe, colour shifts included;
  0.51 on one that opens on a bust; under 0.8 is a finding); the *still* stretch, the longest run of the part the
  film shows whose movement (grey change a second, smoothed over 0.5 s) stays under 5 levels: from 1 s a minor
  "motion" finding, a place to look and never a retake by itself, since some beats are meant to be still (standing
  steady, a held look, settling at the end) and whether this one should move there is the clip judge's question
  (on Kuafu's clips, Omni's stillest half second moved 5.5; Kling's frozen beat 2 stood still 2.7 s; of 92 clips of
  our films and the bake-offs, only two of Kling's have such a stretch); and the *hold*, a clip shorter than the film shows it.
  For the whole rendered film (`<slug>.mp4`, `film_checks`): its length; integrated loudness and true peak (EBU R128;
  outside -18 to -11 LUFS or a peak over -1 dBFS is a finding: YouTube plays films at -14); and silences ≥ 1.5 s,
  pictures standing still ≥ 1.5 s and black pictures inside the story (the title and end cards are still by design),
  each placed in its beat (`timeline`, `beat_at`: the title card, then each beat's export length).
- The judges (`REVIEW_MODEL`, the storyboard's model), each one call: per clip, the clip as video
  (`videoMetadata.fps` 4) with its keyframe, the tagged characters' sheets (marked as references that must never
  appear) and descriptions, and the beat's prompts and narration, for identity drift, extra or duplicated characters, the sheet in
  the picture, props that change hands without a handover (which of the character's own hands holds each prop, told
  apart by asymmetric accessories), anatomy, cuts, motion that bodies cannot make, the direction not followed, garbled
  text, and the opening, with a direction score (`direction`, 1-5: how faithfully the clip performs the beat's scene
  motion, Start, Middle and End in order, at the scale the beat's narration gives the moment, and still where it asks
  for stillness; a giant drinking a river dry played like a person sipping water does not follow it). It replaced an
  acting score (Dec 10 2026), which marked down beats meant to be still; `CLIP_JUDGE` numbers the questions, and a
  saved judgment asked other ones is asked again;
  the narration, every beat's take, for the readings of the cast's Chinese names, the pronunciation guide's terms and
  every other name, place, classical or rare word and polyphonic character it finds (柘木 zhè mù, say, which no guide
  lists), pinyin with tones as heard and as it should be (third-tone sandhi counts as right), with a pronunciation
  score and a note on the delivery; the story (text only: source, cast, narration and translation) for plot,
  faithfulness and language; and the whole film (`film_proxy`: 1 frame a second with its sound, about
  1.5 MB a minute, sent inline under 20 MB) with the sheets, the intended look and each beat's place and words,
  scored on `FILM_SCORES` with timed issues.
- Every clip finding carries its clip time and whether the film shows that moment (`visible_seconds`: the beat's
  length in the export plus the dissolve into the next beat, during which the clip keeps playing). A beat needs a
  retake when a major finding falls in what the film shows; `summary` is one line for the versions page ("5/6 clips
  ok; 1.0 min (target 5-10): b3 1.8s the staff jumps to the other hand; narration: 夸父 read kuā fǔ (should be kuā fù)
  in b1, b2"), and `scores` the dimensions compactly ("identity=4,correctness=2,...").
- Where it runs: a manifest's `"review"` (`true`: free checks and the judges after the run; `"free"`: the free checks
  only) or `PAPERWING_REVIEW` (the workflow's `review` input: `on`, `free`, `only`, `off`, and the two measurements
  of the judge below, `again` and `pairs`) when a run's film is done
  and nothing stopped it; `only` reviews the film as it is (the experiment's or film's latest version, its rendered film
  pulled too, and rendered again from the clips, free, when the bucket's copy has expired) and runs nothing else,
  within the manifest's budget and minutes. Estimate (`estimate_usd`, `planned_usd`): ~$0.07 a clip, ~$0.03
  for the narration, ~$0.03 for the story, ~$0.03 + $0.04 a minute for the film (a 1-minute, 6-beat film: ~$0.55).
  Locally: `python -m paperwing review <dir> [--free] [--beats "3 5"] [--budget 1]` (exits 1 when a beat needs a
  retake; `--beats` checks only those clips). A budget or time stop ends the judging and keeps what was checked.
- Checking a review's findings (`strips`, free): `python -m paperwing review <dir> --strips <out> [--span 0.5]
  [--width 640]` reviews nothing. For each major problem in `review.json` that the film shows, it writes one PNG to
  `<out>`: the beat's keyframe, then every frame from span/2 before the finding to span/2 after it. It takes every
  frame because a one-frame flash can fall between sparser samples. It fits as many frames to a row as 1920 px allows.
  `<out>` is kept outside the project folder, because a push saves that whole folder. Before a retake is asked for, a
  Claude session uses the strips to check the judges' major findings by eye. On `kuafu-aistudio-prompts@8` (Dec 8,
  2026), 6 of the clip judge's 8 majors were real and noticeable: in b3 the staff jumping hands at 1.7 s and the
  topknot turning to loose locks at 4.2 s; the dissolve in b4; in b5 the snake earring sliding to his mouth at 1.25 s,
  the staff jumping hands at 2.0 s and drifting across his chest at 5.0 s. One was real but minor: a yellow ribbon
  appearing behind his head in b1. One was no defect: in b2 he keeps running with the staff upright, against the
  directions. So 3 beats needed a retake, not the 5 the judge's verdicts asked for.
- Measuring the clip judge itself (opt-in experiments; the film and `review.json` are unchanged, and each writes its
  own text record of the version, `store.RECORDS`). `PAPERWING_REVIEW=again` (`rejudge`) asks the clip judge again,
  the manifest's `"rejudge_rounds"` times (1-4, default 2), about every clip, never reusing a judgment, and writes
  `rejudge.json`: each beat's judgments (verdict, direction and motion scores, the kinds of its major findings), with
  the stored judgment of the same clip as round 0, and `stability`: the beats whose verdict or direction score changed
  between fresh judgments of the same clip, and between the stored one and the first fresh one (~$0.07 a clip a
  round). `PAPERWING_REVIEW=pairs` (`compare`) sets each beat's clip beside the same beat's clip in the saved version
  the manifest's `"compare_with"` names (`pull_compared` fetches only its project and the clips that differ), and asks
  a second judge (`judge_pair`, `PAIR_SCHEMA`) which plays the beat better, twice, the clips in both orders: a
  viewer's question, so it gets the tagged characters' sheets and descriptions, the beat's line with the lines before
  and after (and a Chinese film's English caption), and the two clips each cut to what its own film shows, silent,
  but not the beat's prompts or keyframe (which differ between versions, and the clip judge grades against them).
  It writes `pairs.json`: per beat both answers (from "A, clearly" to "B, clearly"), whether a careful editor would keep
  each clip, the reason, `preference` (-2 to +2 toward this film's clip), `agree` (both orders chose the same side), and
  a `summary` with the position bias (the mean answer toward the clip shown second). ~$0.14 a call estimated (Kuafu's
  34 pairs measured $0.04 a call), two calls a beat (a dry run pulls no clips, so its estimate counts every beat both
  versions have a clip for).
  Both run like `only` (the film as it is, nothing else, within the manifest's budget and minutes;
  `paperwing/runs/pw_kuafu_judge.json`), and locally as `python -m paperwing review <dir> --again 2` or
  `--compare <other project dir>`.
- A review again pays only for what changed (`reusable`): it keeps, from the folder's last review by the same
  `REVIEW_MODEL`, a beat's clip judgment while the clip has the same content (`clipSha`; a retake keeps the clip's file
  name), the narration's while every take, line and checked word does (`narrationKey`), the story's while its text
  does (`storyKey`), and the film's while the rendered film does (`film.sha`). A judge whose call failed (saved as
  `{"error": ...}`, e.g. a 429 spending-cap refusal) is asked again, never kept as its answer. `reused` lists what was kept, and
  `estimate_usd(project, folder=...)` leaves it out. The two reviews made before these keys (Dec 8, 2026) are matched
  by clip file name. Whether a saved review is still about a version's clips (`current`, `store.check_of`) is decided
  by the same content hashes against the version's files.
- Storage and the site: `review.json` is a text record of the version (`store.RECORDS`), so a version's "what" says
  "automatic check", and the version's metadata carries `check` (the summary) and `scores` while every clip it judged
  is still the film's (`store.check_of`, `store.scores_of`; a retake makes them stale). The versions page shows them as
  "Automatic check: ..." with a chip per dimension (green 4-5, grey 3, red 1-2), apart from the verdict. The film
  judge's own eight 1-5 scores (identity, coherence, style, engaging, aesthetics, music, narration, match: the
  long-film bar is 4 or more on all eight) travel as `judge` ("identity=4,coherence=3,...", `store.judge_of`, stale
  as `check` is); the site reads it from the version's record when an older version's metadata lacks it
  (`paperwing_ui._fill_judge`, cached per version), shows it as "film judge N/40" with a cell per dimension, and
  draws each experiment's rounds as a strip, "Film judge by round", oldest first (a round is a version with its own
  automatic check). Verdicts
  record who gave them (`verdictBy`): the workflow's `mark` task writes "<account> via GitHub Actions", or "Claude,
  dispatched by <account> via GitHub Actions" with `marked_by=claude`, which a Claude session uses for every verdict
  it records; the page shows "Passed · Claude".
- Audience: the judges review for a broad audience (adults as much as families), the owner's target (Dec 2026);
  nothing scores child-suitability.
- Calibration against the owner (2026-12-11, `docs/calibration/kuafu-judges-2026-12/`: the owner's blind calls on
  76 Kuafu clips, the judges' records, `analyze.py`). Asked which of two takes of a beat plays it better, the pair
  judge agreed with the owner on 22 of 30 pairs (19 of 23 where its two orders agreed); the clip judge's verdicts
  decided 18 and got 14. The clip judge's retake verdict is miscalibrated: it would remake 17-24 of the final 42
  clips, about 20 % of them ones the owner would (the owner: 7), because it grades compliance with the motion prompt
  (stillness, which hand) while the owner remakes for glitches, cloned people, figures of speech drawn literally and
  shots out of style; asked twice afresh, its verdict changed on 4 of 42. Nothing changed by default; the report's
  recommendations (the pair judge for choosing takes, a rewritten clip-judge prompt measured on held-out labels)
  wait for the owner. Not yet measured: "engaging" against real audience retention.
  Free checks were tried on AI Studio's six 夸父 clips,
  `kuafu-nov30`'s eight and `kuafu-aistudio-prompts`' six: they find the sheet frame at 9.96 s of the last (past what
  the film shows), `kuafu-nov30` beat 3 opening on a bust (0.53), and the cuts, with no finding on the other clips;
  `kuafu-aistudio-prompts`' film measures -14.1 LUFS with a -0.5 dBFS peak, and every film so far runs 1.0-1.2 min.
  Over the 126 distinct clips of 20 real films made so far, the free checks flag 18 (14%; 16 not opening on the
  keyframe, 2 the sheet in the picture), with no rise later in a film (first third 6/46, middle 6/44, last third
  6/36): each clip is made from its own keyframe, so a drifted clip does not carry into the next. Longer films need
  proportionally more retakes; what does carry forward is a keyframe's props and setting (each keyframe is drawn
  with the latest earlier keyframe that shares a character).

**Deliberate deviations.** Everything above that changes a request or the order of steps matches Paperwing by default.
The differences are below. The ones that choose other models or another way of asking for clips (`image_model`,
`clip_model`, `clips`, `takes`) live apart from the port, so the ported code stays as close to Paperwing's as it can:
`models.toml` lists every model a manifest may name in place of Paperwing's, with its settings and list prices
(`models.py` reads and checks it), and `choices.py` holds a run's choices (`Choices`: the estimate's prices, the log
line, the fal.ai client, the picture router, and the clip step with its takes). `studio.py` only asks the run's
`Choices` at three points: which client draws a picture, what the spend record calls it, and whether to make a clip
its own way. A run that chooses nothing has no `Choices` and is Paperwing's. Paperwing's own models are not in
`models.toml`: they stay in `pipeline.py`, written as Paperwing writes them, so the parity check keeps comparing
the requests and an upstream change ports line by line.

- The MP4. Paperwing records WebM in the browser and transcodes it on the server (`server.ts:400-470`: libx264
  `veryfast` CRF 19, High@4.0, CFR 30 fps, AAC 192k at 48 kHz). The port encodes the same rendered frames straight
  to H.264 (`slow`, CRF 17, AAC 192k), alongside the WebM; it is a little larger and sharper. The WebM matches
  Paperwing's.
- `"peak_limit"` (a manifest's, or `export --peak-limit DB`; off by default): a look-ahead peak limiter on the mixed
  soundtrack before it is encoded (`cinema.limit_peaks`). Paperwing's Web Audio graph has none, so a music swell under
  a line read loudly reaches about -0.5 dBFS, and after AAC or Opus a true peak near -0.7, over the -1 the review asks
  for. With `"peak_limit": -2` no sample passes -2 dBFS: on Kuafu's 5-minute film it took at most 1.45 dB off about
  9 s of short peaks in all, left the loudness at -15.8 LUFS, and brought the true peak to -1.4 (MP4) and -1.2 (WebM).
  The encoders overshoot more on a louder film: 美猴王's (-12.4 LUFS) limited to -2 came out of AAC with samples at
  -1.2 and a true peak of -0.8. So the export then checks the soundtrack as it will encode it (`cinema.fit_true_peak`:
  only the sound, Opus 128k and AAC 192k, measured with ffmpeg's EBU R128 meter as the review measures it, about 20 s
  for a 6-minute film) and, while the true peak is over -1 dBTP, lowers the ceiling by the excess and 0.1 dB more and
  limits again (美猴王's: -2.5). The log names the ceiling it used. A film already under -1 is limited at the manifest's
  ceiling, as before.
- `"seam_pause"` (a manifest's, saved with the film as its `"seamPause"`; or `export --seam-pause natural|SEC|off`
  for one render; off by default): a pause where one One-Take chapter of narration meets the next. Paperwing records
  the narration in chapters of up to six beats (~55 s) and gives each scene exactly its slice of the take
  (`getEffectiveSceneDuration`): inside a chapter the cut falls in the middle of the narrator's own pause, so the two
  voices are 0.8-2.2 s apart (Kuafu's 5-minute film: median 1.13 s), but a chapter's slices are trimmed to 0.14 s after
  its last word and 0.08 s before its first, so across a seam the next beat's voice starts about 0.1 s after the last
  one stops (Kuafu: 0.03-0.11 s, at all eight seams, one every five beats, the new voice starting with the dissolve).
  Paperwing measures the narrator's pauses (`pauseAfterSec`) and has a function to use them
  (`computeNaturalScenePauseSec`, `moods.compute_natural_scene_pause_sec`), but nothing calls it. With a seam pause,
  `cinema.scene_timings` adds the pause at each seam (`true`: the median of the film's own `pauseAfterSec`, held to
  0.6-1.5 s; Kuafu 1.18 s): up to half of it lengthens the scene before, as far as that beat's clip reaches (it also
  plays under the next dissolve), the rest is silence at the start of the scene after, its voice starting that much
  later; if that beat's clip is short too, it starts that much later as well (never later than its voice), holding its
  first frame, the keyframe, under the dissolve. Only seams change; no clip, voice or keyframe is made again, so it is
  free. Kuafu's eight seams went to 1.21-1.29 s, the film 9.4 s longer. A pickup (a line recorded on its own, such as a one-beat last chapter) counts too: the cut into or out of it is as tight (its own 0.15 s preroll; houyi-long v1's last line came 0.29 s after the one before), so it gets the same pause. `review.timeline` and `visible_seconds` use
  the same timings, so the review's beat times match the render. The site's Screening Room plays the project in the
  browser with Paperwing's own engine, so its live preview keeps Paperwing's timing; the rendered films (the Library's
  player, the downloads) have the pauses.
- `"loudness"` (a manifest's, LUFS from -24 to -10, saved with the film as its `"loudnessTarget"`; `false` takes it
  off; or `export --loudness LUFS|off` for one render; off by default): the rendered film's soundtrack brought to a
  loudness. Paperwing exports the mix at whatever level its gains give: about -13 LUFS for a Chinese film and -17.4
  for an English one (Dec 2026's 14 films). YouTube turns a film louder than about -14 down but never a quiet one up,
  so the English films played 3-4 dB quieter than the Chinese ones and than the platform. With `"loudness": -14` the
  export measures the mix's integrated loudness (`cinema.measure_loudness`: ffmpeg's EBU R128 meter, as the review
  measures it), scales it by the difference (`Film.match_loudness`), then limits its peaks as `"peak_limit"` does
  (the manifest's ceiling, or -2 dBFS when it has none, lowered until the encoded film is under -1 dBTP), and logs the
  loudness it ended at. Only the level changes: the balance of voice and music, the timing and every file stay as
  they are, so it is free. The site's Screening Room preview plays Paperwing's own mix.
- Caption lines (always on): Paperwing's `wrapCanvasText` breaks a caption without spaces (Chinese) between any two
  characters, so a line could start with a closing mark (愚公 v22: a caption line "、王屋？”" in beat 6, a lone "。" on
  the second line of beat 31). `cinema.keep_punctuation_attached`, after the same width-based wrap, keeps a closing
  mark at the end of the line before and moves an opening mark down with the word it opens, as Chinese typesetting
  does; the line may run one mark wider than the wrap's width. English captions break at spaces and are not touched.
  The same wrap fills each line, so a Chinese caption could end on a line of one or two characters (后羿 beat 50 "个。",
  渔夫's Mandarin dub beat 26 "了。”"). When the last line would hold fewer than three Han characters,
  `cinema.balance_last_line` splits the last two lines again: after a sentence's end if one falls near the middle
  (the shorter line still a third of the text), else after a comma or colon, else where the two are most even, both
  within the wrap's width and with the same punctuation rules. Of the 15 Chinese and Mandarin-dubbed RedNote films it
  changed five captions in four of them; 夸父's had none.
- `"music_loop": "seamless"` (a manifest's, saved with the film as its `"musicLoop"`; `false` takes it off; or
  `export --music-loop seamless|off` for one render; off by default): mood cues that loop without a seam. Paperwing
  plays each cue as a looping buffer on the film's clock (`cinemaEngine.ts`: an `AudioBufferSourceNode` with
  `loop = true`; `Film.audio`: `buf[i % len(buf)]`), exactly as decoded. Lyria's cue mp3s carry the encoder's
  padding: each decoded cue opens with about 50 ms of digital silence, and the warm and somber cues end at full level
  (about -14 dB), so every ~30.8 s the music cuts to silence for 50 ms and restarts its phrase with a click. In a
  quiet passage the whole film drops out (Fisherman's Wife r14: the full mix at -75 dB at 123.1 s and -64 dB at
  153.9 s, the music alone at digital silence at all twelve loop points). Seamless (`cinema.trim_cue_silence`,
  `cinema.seamless_loop`): each decoded cue loses the near-silence at its ends (every channel below -60 dBFS, at most
  250 ms an end), then plays once from its start and loops a body whose first 1.5 s (at most a quarter of the cue)
  is its head fading in over its tail fading out, equal power (sin/cos), so the signal is continuous wherever the loop
  comes round. Gains, mood changes and voices are untouched; only the music's samples change, and its loop points
  move (a period of the trimmed cue less the crossfade, ~29.2 s). It changes no request and makes nothing again, so
  it is free. On Fisherman's Wife r14 the music's 10 ms level stays within its own range through every crossfade
  (no dip more than 12 dB below the surrounding second but the mood changes' own v-fades, which both versions have),
  and the full mix's quietest moment at the old loop points is -36.8 dB at 123.1 s and -40.7 dB at 153.9 s. As with
  the seam pause, the site's Screening Room preview plays Paperwing's own loop; the rendered films have the seamless
  one.
- `"title_order": "narration"` (a manifest's, saved with the film as its `"titleOrder"`; `false` takes it off; or
  `export --title-order narration|off` for one render; off by default): the title and end cards lead with the title
  in the narration's language. Paperwing's cards (`cinema._titles`, as its `cinemaEngine.ts`) put the Chinese title
  (`"nativeTitle"`) large and the English one small below it whenever the captions are bilingual, whatever the
  narration's language, so an English film opens on 杰克与魔豆 with "Jack and the Beanstalk" under it. With
  `"narration"` an English film's cards show its English title large and the Chinese one below; a Chinese film's
  cards are as Paperwing's. Only the two cards' text changes, so it is a free re-render. The site's Screening Room
  preview draws Paperwing's own order.
- `"edit_clips"` (a `"film"` manifest's; off by default; `clipedits.py`): have Omni edit a beat's clip instead of making
  it again. `"edit_clips": {"16": "Remove the white blob on the monkey's chest."}` sends the beat's MP4 as it is and
  that text, with "Keep everything else the same." added, to `gemini-omni-1.2-flash`'s `edit` task; no keyframe,
  character sheet or motion prompt goes with it. The edited clip becomes the beat's, and the scene's `videoEdits` keeps
  each edit's text, the clip it was made from and both lengths; the same manifest run again does not pay twice, and a
  failed edit leaves the clip as it was. Google bills the whole edited clip at the price of a new one, plus the clip
  sent in. Paperwing has no edit: it only makes a clip anew. A beat the run retakes, or gives a new line or picture,
  cannot be edited in the same run. Tested on eight clips (`docs/films/monkey_king.md`): good at removing something,
  no use for motion or timing, and a tenth dearer per second than a new clip.
- `"touch_up"` (a `"film"` manifest's; off by default; `touchup.py`): change one part of a beat's picture and keep every
  other pixel of it. `"touch_up": {"4": {"change": "…", "area": [polygon, …], "keep": [polygon, …], "takes": 3}}` sends the
  beat's keyframe, a mask of the area and the text to the edit endpoint of the run's picture model, which must be one with
  a `mask` setting in `models.toml` (GPT 2.6 Image through fal.ai). Such a model repaints the whole frame all the same, so
  the run takes only the area from its answer and lays it on the old picture with a soft edge inside the area. Whatever
  the area covers is painted anew, so it is drawn tight round what changes (points in the picture's pixels); but round a
  thing to be taken away it is drawn about 10 px wider, or the soft edge keeps that thing's outline. Every take
  is kept in the scene's `pictureEdits`; the first becomes the keyframe, `"use": 2` puts in another free, and the same
  manifest again pays for nothing. A clip that opened on the old picture is dropped, as for `"visual"`. Paperwing has no
  such step: its Generate draws the keyframe anew, everything in it included. For a picture the owner likes with one thing
  wrong in it (悟空战哪吒: four arms where the book has six).
- `"voice_takes"` and `"use_voice_take"` (a `"film"` manifest's; off by default; `voicetakes.py`): record one beat's
  line again, several times, and put the chosen take into the film. Paperwing's fix for one misread line is the
  beat's Generate Voice (a pickup: `generate_scene_narration`, one TTS request); a change to the Pronunciation Guide
  instead makes Auto Produce record the whole One-Take narration again, every beat, which in a long film re-rolls
  every name and every beat's length (and the clips were cut to them). The voice is a draw: Kuafu v12 read 夸父
  right in eight beats and as kuā fú in beat 32 with the same guide, and the Gemini narration judge passed all of
  its misread tones, so the takes are chosen by ear or by pitch (the `paperwing-voice-fix` skill and its scripts).
  `"voice_takes": {"32": 6}` makes six takes, each Paperwing's Generate Voice request with the film's guide, kept in
  the scene's `"voiceTakes"` (`media/voice-<id>-take<k>`); `"use_voice_take": {"32": 3}` puts take 3 in (free). A
  beat that plays a slice of a One-Take chapter keeps its place in the chapter: the take's speech, trimmed as
  Paperwing's slicer trims (0.08 s before it starts, 0.14 s after it ends; speech is 30 ms or more of 10 ms frames
  over the slicer's threshold, so a breath before a line, which crosses it with a few samples, stays), replaces the
  line's speech in a new copy of the chapter's master track, matched to the line's loudness (gain 0.5-2, 10 ms fades);
  the narrator's breath and pauses on both sides stay as recorded, the beat's slice ends that much later or earlier,
  and the later beats of the chapter move by the same amount (the dissolves follow; a beat whose clip is shorter than
  its new slice holds its last frame). The copy is always made from the chapter as recorded, with every chosen take of
  its beats, so choosing again or in another order gives the same film: the project keeps the recording's master and
  spans (`"voiceTakeChapters"`) from the first take put in, and a chapter without that record is found in Paperwing's
  own files, which a take never overwrites (`master-<chapter>` and each beat's slice `voice-<beat>`, checked against
  each other). A take that would make its beat longer than the 13.8 s Paperwing allows one shot is refused (Paperwing
  would count the line stale and Auto Produce record everything again). A beat without a slice takes the take as its
  narration, as Paperwing's button leaves it. The run checks first that no other beat's line is out of date, and a
  listed beat whose line the manifest's new guide changed gets its first new take that fits until one is chosen. On
  Kuafu's film, putting a beat's own slice back changed nothing but the 10 ms fades (largest sample difference
  94/32768). A new narration (`"lines"`) can go with the same beat's `"voice_takes"`: the run sets the line before
  the takes, so they read it, and the first that fits goes into the chapter (only that line is recorded; Paperwing's
  rule makes the beat's clip again, as for any new line), where Auto Produce would record the whole narration again
  (美猴王 beat 6, whose 灰灰的 became 金灿灿的 when the 石猴 was recast golden). It cannot go with `"use_voice_take"` in
  the same run: each take keeps the text it read (`"text"`), and a take of an earlier line is refused. A new caption
  alone, with the narration as it was, can go with either.
  A `"dub"` entry takes the same two keys for that language's lines (`voicetakes.apply_dub`, run by `Studio.dub` in
  the dub's locale): `{"locale": "zh", "voice": "Kore", "lines": {...}, "voice_takes": {"26": 4}}`. Each take is
  Paperwing's Generate Voice request in that language and voice, with the dub's guide, and goes into the dub's own
  One-Take chapter; the takes, the chosen take and the chapters' recordings are that language's, saved in its
  `audioLocales` bundle with its narration (`locales.SCENE_FIELDS` ends with `voiceTakes` and `voiceTake`, and the
  bundle keeps its `voiceTakeChapters`), so the film's own narration, its takes and its picture never change. Why: a
  dub's lines are fitted to clips that already exist, and every whole recording is a new draw of every line's pace
  (Kore read the Mandarin dubs' quoted dialogue at up to 0.45 s a character against her 0.35 average), so trimming
  lines and recording the whole dub again moved the overruns around instead of ending them (Duckling's third recording
  still outran one clip by 0.9 s). A beat with `"voice_takes"` is left out of the dub's recorded check
  (`is_locale_recorded(alone=...)`), so its new line never records the whole dub again; a beat given takes and no
  choice whose line is out of date, or whose narration outlasts its clip by more than half a second
  (`manifest.dub_hold`), gets the first new take with which it no longer does, else the one that outlasts it least;
  one that fits keeps its line until `"use_voice_take"` chooses (free). The dry run adds the takes' price; a
  recording of the whole dub (forced, or another beat's line changed) drops any chosen take, since its chapters are
  new. Choose by ear or pitch as for the film's own lines: the run chooses by length only.
- `--retries` (off by default), and the locale switching back after a CLI or manifest dub, as above.
- `PAPERWING_STAGES` (the workflow's `stages` input; unset by default): a manifest run of only some of Auto Produce's
  stages: the pictures first (`storyboard voices sheets keyframes music`), say, and the clips (`videos`) once they
  have been looked at. The stages run in Paperwing's order; the music, which Auto Produce makes after the clips, is
  made with the pictures when a run asks for both. A run with it unset is
  Paperwing's. A story with no storyboard yet (a new custom story's one placeholder beat, `manifest.needs_storyboard`)
  refuses stages without `storyboard` before any call: voicing or drawing the placeholder would make it stop looking
  like one, and the Director would never run.
- `PAPERWING_RETAKE` (the workflow's `retake` input, `--retake` on `python -m paperwing make`; unset by default): beats
  whose clips the run makes again, for a clip that drifted off-model (Omni does, late in long multi-character clips).
  `manifest.run` drops those beats' clips from the project (`RETAKE_DROPS`) before Auto Produce runs, so its
  "Complete Missing Steps" clip step animates them again from their keyframes with the request the old clips were made
  with, as Paperwing's per-beat clip Regenerate would; nothing else is made, and the film is rendered again. The old
  clip stays in the version it was saved in. Refused before any call for beats that do not exist or have no keyframe,
  for a fresh rebuild (which makes every clip again anyway) and for stages without `videos`; a dry run prices the
  retakes. A run with it unset is Paperwing's.
- `"clips"` (a manifest key, a list of `heroic` and `native`; `PAPERWING_CLIPS`, the workflow's `clips` input, overrides
  it when set, and `--clips` on `python -m paperwing make` overrides both; unset by default; for experiments only,
  neither adopted: CLAUDE.md, Next): changes to the clip request (`choices.Choices.render_clip`,
  `pipeline.generate_scene_video`). `heroic` adds `pipeline.HEROIC_RULE` after the articulation paragraph: play the
  choreography big, as a myth (a clear wind-up, full-body commitment and a weighty follow-through; mighty characters
  move with the power of their legend and the world answers; never small, timid or frozen). Paperwing's Director writes
  each beat's motion as everyday actions ("He lowers his head and drinks deeply"), and every model played Kuafu's
  drinking the Wei river as a man sipping water (the owner's verdict on the Dec 9 clip bake-off). With a `clip_model` it
  goes into that model's text too (the compact form says it shortly). `native` (only with a `clip_model`; refused
  without one) sends the model `fal.native_clip_prompt` in place of Paperwing's Omni text: the same inputs written the
  way fal's and Runware's Seedance 2.5 guides (Dec 2026) prompt such models: the first frame as the opening frame of one
  continuous shot in the paper-collage style, the camera as one plain clause (static and locked-off unless the motion
  moves it), each tagged character and description, the story line (a Chinese film's English translation), the
  choreography as a timeline in seconds (Paperwing's Start / Middle / End at about 0-25 %, 25-75 % and 75-100 % of the
  clip), the heroic line with `heroic`, a continuity line (the same face, build, clothing and props, each on the same
  side), and the "No cuts, no zoom, ..." constraints last; the clip's spend record says `native`. Two more, `no-sheets`
  (the keyframe without the character sheets) and `settle` (finish the action early and hold the last pose), were added
  on Dec 8 against clips that drift into the character sheets and removed on Dec 11 without a paid run ever using them;
  they are in the git history.
  Clip length, keyframes and everything else are Paperwing's. Only clips the run makes change, so give `retake` to
  try them on clips already made. A run with it unset is Paperwing's, and the parity check still compares that
  request.
- `"takes"` (a manifest key, a whole number from 1 to 4; unset: 1): how many clips a run makes of each beat it
  animates (`choices.Choices`, `takes`). With more than one, each take is saved as `media/video-<beat>-take<k>.mp4` and checked as
  the automatic review checks a clip (`review.free_checks` and the clip judge, `review.judge_clip`, whose call the
  ledger records as `review clip <n>`), and the best becomes the beat's clip: first the fewest major problems a viewer
  cannot unsee (`choices.TAKE_SEVERE`: the sheet in the picture, an extra copy of a character, a character off-model,
  broken anatomy; on Kuafu's first takes a tie on the number of majors let movement pick beat 3's take that opened on
  the sheet), then an ok verdict, the fewest major problems in what the film shows and the judge's direction score
  (the take that follows the beat's direction best, not the one that moves most: a beat may ask for stillness; a take
  the judge could not watch ranks last). The scene keeps every take in `videoTakes` (clip, verdict, majors,
  direction, summary, the shown findings, which was chosen), which a later one-clip run of that beat clears. A take that fails is
  logged and the next is asked (each take is planned, not a retry); a budget or time stop keeps the best of the takes
  already made. The estimate counts every take and its judging. Professional AI films are cut from several
  generations per shot (about one in four kept); this lets a run pick between a few. A run with it unset is
  Paperwing's.
- `PAPERWING_REMAKE` (the workflow's `remake` input, `--remake` on `python -m paperwing.cloudrun start`; unset by
  default): kinds of asset the run makes again for the whole film, from `voices sheets keyframes clips music`
  (`archive.REMAKE`). `manifest.run` takes them out of the project before Auto Produce runs (`archive.drop_assets`,
  what an archive manifest's `"remake"` does to the archive), so "Complete Missing Steps" makes them again with
  Paperwing's requests; with `stages` `sheets keyframes` it redraws a film's sheets and keyframes and keeps its clips
  (the clips then no longer open on the new keyframes: such a version is for comparing pictures, not a film to
  promote). It applies to the run it is given to, like `retake`: a re-run without it continues and pays for nothing
  twice. Refused before any call for a folder with no film, a fresh rebuild (which makes everything again anyway) and
  stages without the stage that makes a named kind; a dry run prices what is made again. A run with it unset is
  Paperwing's.
- `"image_model"` (a manifest key, a name under `[pictures]` in `models.toml`: `gemini-nano-banana-3` or
  `fal:<name>`; unset by default): the model the run's sheets and keyframes are drawn with (`pipeline._image_model`,
  `choices.Choices`), in place of Paperwing's choice by the project's
  `imageQuality` (`gemini-nano-banana-2.1` for "high"). The request is Paperwing's, sent to that model
  (`imageConfig` `16:9`, `1K`, as for 2.1; Nano Banana 3, GA on Dec 8 2026, is priced as 2.1; its prices are in `models.toml`, and `Choices.for_run` gives
  them to the spend ledger). For a new film, or with
  `PAPERWING_REMAKE` for a film already made. A run with it unset is Paperwing's, and the parity check still compares
  that request. It may also be `fal:<name>`, a model reached through fal.ai (`models.toml` `[pictures."fal:<name>"]`, from fal's schemas
  and model pages on Dec 9 2026: `gpt-image-2.6` (OpenAI's GPT Image 2.6 Sunburst, quality high; `gpt-image-2.6-2k` is the same model drawn at 2048×1152), `mai-image-2.7`
  (Microsoft), `flux-3.1` (Black Forest Labs, prompt expansion off), `seedream-5.5` (ByteDance), `kling-image-4`
  (drawn at 2K, its smallest)). The picture functions then get `fal.ImageRouter` in place of the Gemini client
  (`Choices.painter`): the request pipeline builds is Paperwing's, and only the picture itself goes to fal, its text as
  the prompt and its attached pictures, in order, as `image_urls` (so "Attached Image 1" is still the first), at 16:9
  near 1K (1344×768 where a model takes a size); a request without pictures (a master sheet) goes to the model's
  text-to-image endpoint. Every other call (the reference-mode decision) still goes to Gemini. When a fal picture
  fails, `pipeline._api`'s second try on `v1` is not sent to fal again. A PNG that comes back with
  see-through parts (GPT Image leaves a sheet's ground out now and then) is laid on white (`fal.on_white`, by ffmpeg),
  so that no later reader takes them for black. Spend: each picture is recorded as
  `fal:<name>` when fal accepts it, at the model's list price plus its price per reference picture (GPT Image and MAI
  are priced by tokens, so theirs is an estimate), and kept if fal then reports a failure. It needs `FAL_KEY`, as
  `"clip_model"` does.
- `"clip_model"` (a manifest key, a name under `[clips]` in `models.toml`: `seedance-2.5`, `seedance-2.5-flash`,
  `kling-3.0`, `kling-4.5-preview`, `kling-4.5-preview-draft`, `wan-3.0`, `minimax-h3`; unset by default): the run's clips are made by that video model through
  fal.ai (`paperwing/fal.py`, `choices.Choices.render_clip`) instead of Omni, from the same inputs where the model takes them: the keyframe as the first
  frame, Paperwing's clip text (`pipeline.clip_prompt`, the words the Omni request carries), the same length
  (Omni's, within the model's range), and, for Kling 3.0, whose `elements` take reference images beside the first
  frame, the tagged characters' sheets (the text names them `@Element1`, ... where Omni's says Image 2, ...). The others
  take only the first frame, so their text is Paperwing's without sheets. A model that takes a
  shorter text (Kling 3.0: at most 2,500 characters, which its schema does not say; fal answers more with a 422, and
  Paperwing's text for a beat with a described character runs to about 3,500) gets it in a compact form
  (`fal.compact_clip_prompt`): the same parts in the same order, the beat's own words whole (choreography, character
  descriptions, story line) and the fixed rules said shortly; the clip's spend record says so. No sound is asked for
  where a model lets it be turned off (the film's sound is the narration and music). Each model keeps its own defaults
  otherwise (Wan's and MiniMax's prompt rewriting included). Images go to fal's storage first (else as data: URIs),
  the request goes to fal's queue (`queue.fal.run`), and the clip is downloaded at once. Spend: each clip is recorded
  as `fal:<model>` at the model's list price for the seconds asked (`models.toml`; fal's model pages, Dec 9 2026: Seedance 2.5
  $0.473/s at 720p, its Flash $0.3024/s, Kling 3.0 Pro $0.112/s without sound, Wan 3.0 $0.10/s at 720p, MiniMax H3
  $0.06/s at 768p; Dec 30: Kling 4.5 Preview $0.246/s at 1080p, $0.066/s as a 480p draft) when fal accepts the request, and kept if fal then reports a failure (fal does not say a failed
  request is free). The key is `FAL_KEY`: the repository secret, which the deploy copies into the Secret Manager
  secret `fal-api-key` (made by `setup_cloud_run.sh`) and gives the job; a paid run with a `clip_model` and no key
  stops before any call. Only clips the run makes change: give `retake` for clips already made. A run with it unset
  is Paperwing's. Films are made without it. On 2026-12-09, after the clip comparisons on Kuafu (CLAUDE.md, Next),
  the owner kept Omni with Paperwing's own request, so `clip_model`, `native`, `heroic` and `takes` are for
  experiments.
- `"beats"` (a manifest key, a whole number from 5 to 60 or `"story"`; `PAPERWING_BEATS`, the workflow's `beats`
  input and the site's Film length, overrides it when set, and `--beats` on `python -m paperwing make` overrides both;
  unset by default): how many beats the Director is asked for when a run makes a storyboard (a fresh rebuild, or a
  story without one); the site's Generate Storyboard (Stage 01) sends it as the storyboard step's `beats` (below). Paperwing's Director instruction asks for "5 to 8 cohesive visual beats (or more beats if the
  source manuscript is long)" of one 6–11 s shot each; in practice it condenses any manuscript, however long, into
  7–8 beats of about 25 characters or 20 words of narration, a film of about a minute (the Dec 9 rebuilds of Kuafu
  and Jingwei from 2.3–2.6 min retellings came back with 7 beats, using about a third of the text). `"story"` asks
  for as many beats as the story text needs: one for about every 8 s of it read aloud (`pipeline.story_beats`,
  `STORY_BEAT_SEC`; the speech estimate is Paperwing's own, so Kuafu's 470-character retelling gets 19, Jingwei's 17,
  Red's 24), so a longer text makes a longer film. `pipeline.beats_rule` replaces that one sentence (the Director
  instruction's second line, in both the `32bc637` and the `b6556b2` form) with "about N cohesive visual beats (no
  fewer than N−10 % and no more than N+10 %) ... Tell the WHOLE story in order and never condense it into a summary:
  every event, place and image of the source story gets a beat of its own", plus, for a story short for that many
  beats, to linger on its moments without inventing events. The shot rule, the narration pacing (18–34 characters or
  12–22 words a beat), every other instruction, the schema and every later step are Paperwing's; long films need no
  other change (One-Take records in chapters of six beats, the mood cues loop, the run's 150-minute limit and the
  job's 3-hour timeout cover about 60 beats). The estimate prices the beats asked for, and `autoProduce.beats` in
  `project.json` records them. A run that keeps its storyboard ignores it. A run with it unset is Paperwing's, and
  the parity check still compares that request.
- `"locked_cast"` (a manifest key, a list of `{"id", "name", "description"[, "role"][, "sheet_from"]}`; unset by
  default; not with `"paperwing": "b6556b2"`, which had no locked cast): characters whose design the film fixes,
  for a character two films share (后羿 in 后羿射日 and 嫦娥奔月: the same description and the very same sheet) or one
  the owner wants drawn a certain way (女娲 with a serpent's tail). Paperwing already has a locked cast: its Generate
  Storyboard button, on a project whose cast is locked, sends the cast to the Director as "LOCKED RECURRING CHARACTER
  CAST" lines and a "CRITICAL LOCKED CAST CONTINUITY" directive (keep each id, name and description verbatim, repeat
  the appearance in every visual prompt where the character appears, tag its id), and then keeps the old cast, bible
  and style verbatim; Auto Produce never sends it. With the key, a storyboard the run makes (either Auto Produce
  mode) sends exactly that section and directive with the manifest's entries (`Studio.stage1_storyboard`; a missing
  role is sent as `""`); the project is then built as a new storyboard is (the Director's character bible, style
  notes, palette, music and the rest of its cast), and `Studio._pin_cast` makes each locked character exactly the
  manifest's (name, description, and role when given): one the Director returned under another id with the same name
  takes the locked id in the beats' `characterIds` too, and one it left out is added at the end of the cast.
  `storyboardRaw` keeps the Director's own answer. Ids must be kebab-case, as Paperwing keeps every character id.
  `"sheet_from"` (`films/<id>[@N]` or `experiments/<id>[@N]`, the forms the workflow's `from` takes; the latest
  version without `@N`) gives the character that version's sheet of the same id instead of drawing one. The Cloud
  Run job reads that version's record (its `project.json`) and downloads only that sheet, before the run, into a
  folder beside the film's that the version does not keep (`job.fetch_cast`, `manifest.fetch_locked_sheets`, named
  to the make command as `PAPERWING_LOCKED_SHEETS`); a version that is not saved, or has no character of that id or
  no sheet of it, refuses the run before it starts, and a description that differs from the one the sheet was drawn
  from is logged. `Studio.put_locked_sheets` copies the sheet into the film's media
  (`media/sheet-<id>-<area>-<film>-v<N>` with the sheet's own extension), ready, with `referenceSheetFrom` naming the version, so the review, the
  keyframes and the clips use it as any sheet. Auto Produce's sheet step never draws it, also in a fresh rebuild, and
  the film's other sheets anchor on it as Paperwing anchors on the first sheet (a fresh rebuild anchors on the first
  sheet it draws; with a copied sheet, on that one), which keeps the two films' paper craft alike. A run that keeps
  its storyboard (a smart-complete re-run, a `"film"` fix manifest that repeats the key) changes nothing that is in
  place: it copies the sheet in only where the character has none (`PAPERWING_REMAKE` `sheets`, which also drops
  `referenceSheetFrom`), and reports a locked character the film lacks or has with another description or sheet
  (remake its sheets to take the named one). A dry run prices the copied sheets at $0 and says what it would copy,
  from the record the job fetched or, with no bucket at hand, from the manifest; a paid run that needs a sheet that
  was not fetched is refused before any call. The site's runs (Auto Produce, Rebuild From Scratch) have no
  manifest, so they send no locked cast: a site rebuild designs the cast anew, as Paperwing's does. A run with it
  unset is Paperwing's, and the parity check still compares the locked-cast request (`storyboard-locked`).
- `"recast"` (a manifest key, `{"<character id>": "<new description>"}`; unset by default): one character's design
  changed in a film already made, without redrawing the cast (`PAPERWING_REMAKE` `sheets` would redraw every sheet and
  put every keyframe off-model): Jack and the Beanstalk's golden harp, whose description ("a serene sculpted golden
  face motif crowning its curved pillar") drew the studio version's lady harp. In Paperwing an owner types the new
  description (the "Cut-Paper Construction Spec") into the style bible stage and presses that character's sheet
  Generate. With the key, `manifest.run` sets the description at the start of the run (`set_recast`) and, where it
  differs from the film's, takes that character's sheet out (`archive.drop_sheet`, what `drop_assets` `sheets` does to
  every character: `referenceSheetImage` and `referenceSheetFrom` gone, status idle; the project's copy of the first
  sheet moves to the next one if it was this one), so Auto Produce's sheet step draws it again with Paperwing's
  request from the new description, anchored on the film's first sheet as any missing sheet is, before the run's
  keyframes and clips. It acts once: on the next run the description is the film's, so the same fix manifest draws
  nothing again (a run that stopped before the sheet draws it then). Only the sheet: the keyframes and clips of the
  beats that show the character are kept, drawn with the old sheet, so give those beats a `"visual"` to draw and
  animate them again with the new one (the run's log names them, one line per recast character); every keyframe drawn
  later sends the new description and sheet. The estimate counts the sheet. Refused before any call for a character
  the film does not have (the error lists its cast), one whose sheet `"locked_cast"` copies from another film
  (`"sheet_from"`: never drawn), a locked character given another description there (give both the same, so a later
  storyboard keeps the design), a folder with no film yet, a fresh rebuild or any run that makes a storyboard (it
  designs a new cast: fix a description there with `"locked_cast"`), an archive manifest (its `"remake"`), `"paperwing":
  "b6556b2"` (for comparing with AI Studio's own films) and stages without `sheets`. A run with it unset is
  Paperwing's; the sheet request itself is Paperwing's (the parity check's `sheet` case).
- `"house_look"` (a manifest key, a name in `house_look.toml`: `chinese`, `european` or `people`, or `off`; unset by
  default): draw the film's people in the Paperwing house look. On 2026-12-13 the owner chose one way of drawing
  people across Paperwing's films, for brand consistency: picture-book people, with round, simple faces and warm
  cheeks, but adults with real proportions and bearing (not baby-faced); the race, costume and colours true to the
  story's setting, shared by stories of the same tradition; every person in a group different, never cloned. It is
  for new films, and for any film whose manifest asks for it; films in production change only if theirs does.
  - The text. `house_look.toml` holds a `people` text (how every human figure is drawn, gods and immortals in human
    form included) and one text per folk (`[folk.chinese]`, `[folk.european]`: dress, hair and colours of the
    story's ordinary people). A folk name sends `people` and then the folk's text; `people` sends that text alone (a
    story with no particular folk, such as animals with the odd human). `house_look.py` reads and checks the file;
    a new folk is a new table there. `manifest.load` refuses any other name, listing those the file has.
  - Where it goes. Into the style block, `pipeline.compile_carle_style_block`, as one more line before the strict
    constraints (`pipeline.house_look_line`), in both of its modes. Every picture request takes its style from that
    block: the dedicated character sheets, the master sheet, and the keyframes in cast mode and in Paperwing's other
    modes. The project's `characterBible` and `styleNotes` reach neither a dedicated sheet nor a cast-mode keyframe,
    which is what the films use, so the house look could not go there. Omni's clip request has no style block: a
    clip gets the house look only through its pictures (the keyframe as frame 0, and the tagged characters' sheets).
    Without a house look the line is empty and the block is Paperwing's, byte for byte (the parity check).
  - Where it is kept. In the film's `styleProfile`: `houseLook` (the text) and `houseLookName` (the name). So later
    runs, the site's Rebuild From Scratch and Auto Produce (Cloud Run runs without the key) and the site's Generate
    buttons (`service.py`, which get the styleProfile from the screens) all draw with it. The site's screens keep
    styleProfile keys they do not know: they spread the old styleProfile when they change it, send it whole with each
    Generate, and save the whole project to the film's draft, which the site's API keeps whole
    (`test_paperwing_ui.py`). They do not show it. The automatic review's film judge reads every text in the
    styleProfile as the intended look, so it sees the house look too.
  - When it is applied. `manifest.run` sets it (`Studio.put_house_look`) when the run starts, and
    `Studio.stage1_storyboard` sets it again over the Director's new styleProfile when the run makes a storyboard (a
    fresh rebuild, or a new story). Without the key a run keeps the film's own (the storyboard step merges into the
    old styleProfile); `off` takes it away. Only pictures drawn from then on change: on a film already made, give
    `remake` `sheets keyframes` (or a beat's `"visual"`) to draw them again with it. The dry run's plan line says
    "people drawn in the house look (chinese)"; the estimate does not change.
  - A run with it unset, on a film that has none, is Paperwing's, and the parity check still compares those requests.
- `"art_style"` (a manifest key, a name in `art_style.toml`; unset by default; for trials, `docs/stories/style-trial.md`):
  ask for the pictures and clips in another art style than the painted-paper collage.
  - How. `pipeline.py` builds Paperwing's requests as ever. `choices.py` hands them to `art_style.Styled`, a client that
    changes their text on the way out: each phrase of Paperwing's that says painted paper becomes the style's own words,
    and the ART STYLE block becomes the style's block (medium, line, strict constraints). The palette stays. The house
    look stays too, unless the style's tradition has its own way with people (`people`, e.g. a shadow puppet's profile),
    which then takes its line's place. A style may also say how its tradition builds water, hills, sky and distance
    (`stage`). Order, models and settings do not change.
  - A picture request opens with the medium, and "picture book" and "storybook scene" go out of it: with them, the first
    round of the trial drew every tradition as one Western picture book with a filter over it.
  - Old originals. A style's `refs` name pictures in `style_refs/`, sent after Paperwing's own images with a line that
    says they are models of manner, never of content. Only public-domain works from a museum's open collection
    (`docs/stories/style-trial.md` lists them); never a frame of anyone's film.
  - The guard. A request that still speaks of paper craft afterwards (a new phrase upstream, a character description or
    a scene written for paper) raises `StyleError` before it is sent. So the text of a film in another style must be
    free of paper words; the Director writes them today, so a film made this way needs its storyboard step taught first.
  - Not kept with the film: a later run, or the site's Generate buttons, without the key draws painted paper. Before a
    real film uses a style it must be saved with the film, as the house look is.
  - With a `clip_model` the clip's text is put into the style as well; not with the clip option `native`, nor with a
    model that takes only a short text (Kling 3.0). Unset, no client stands between the requests and Gemini.
- `"review"` (a manifest key; `PAPERWING_REVIEW`, the workflow's `review` input, overrides it; off by default): the
  automatic review above, after the run's last Paperwing step. It adds calls (`REVIEW_MODEL`) but changes none of
  Paperwing's requests or their order; `only` runs nothing of Paperwing's.
- `"paperwing": "b6556b2"` (a manifest key; absent by default, which is `32bc637`): the requests of Paperwing on
  Nov 30, the code AI Studio's own Kuafu (Nov 30) was made with, so our films and AI Studio's can be compared on the
  same requests. Between `b6556b2` and `32bc637` (Dec 2) Paperwing changed only these request-making steps, and with
  this key the port sends their `b6556b2` form (`pipeline.NOV30`, `Studio.paperwing`):
  the Director (`pipeline._generate_storyboard_b6556b2`: "as many beats as needed" of 6–11 s narration, cuts at
  reveals, a "for example" in the start-state lock, the fact sheet applied to narration and palette too, the
  `referenceMode` rule, descriptions on the schema's fields; the model's own `durationSec` kept, a beat over 13.8 s
  split into parts of about 10 s, and no locked cast); the narration style (`NOV30_STORYTELLER_*`: "natural unhurried
  pacing" for "a gently unhurried bedtime read-aloud cadence", and a one-take that reads "the entire story" without
  "artificial long pauses"); one-take chapters of up to ~65 s with 1.0 s between beats (not ~55 s and 0.8 s); "facial
  structure" for "facial features" in the keyframe's identity lock; and each clip `ceil(voice + 1.0 s)` long
  (`measure.shot_padding`), not `+ 0.9 s`. The character sheets, clips, music, cast extraction, splitting and every
  other request were the same on both dates. The Kuafu pilot's own bible and notes also changed, but a fresh rebuild
  replaces them before they are sent. Use it with `"mode": "fresh-rebuild"` (`runs/pw_kuafu_nov30.json`); AI Studio
  may also have run edits that were never pushed, and every draw differs, so a comparison is of kind, not of frames.
- `"archive"` (a manifest key, in place of `"pilot"` or `"custom"`: a folder relative to the manifest), with
  `"locale"` and `"remake"`: start a run from a Paperwing Studio archive, the folder Paperwing's Drive sync writes,
  so a run can reuse another studio's exact story, storyboard, cast, sheets, narration, keyframes and cues
  (`runs/aistudio/kuafu` is AI Studio's own 夸父, the Drive archive `shanhaijing/kuafu`, synced Dec 2, without its
  clips and master films). `archive.load_project` opens it field by field as Paperwing's "Load from Drive" does
  (`loadProjectFromDrive`, `googleDriveArchive.ts` @ `32bc637`), copying the media files byte for byte; a file the
  folder lacks is left out, as one missing from Drive is, so Auto Produce makes it. `"locale"` switches to that audio
  locale first (`switch_project_audio_locale`, as the locale switcher does; absent: the one the archive was saved in),
  and `"remake"` (any of `voices sheets keyframes clips music`) leaves those assets out so the run makes them again:
  Paperwing has no such switch (in Paperwing one would clear them by hand), so this is the deviation; with neither
  key, the run is "Load from Drive" followed by Auto Produce. Remaking voices also clears the takes the active
  locale's saved bundle points at; remaking keyframes also drops the cover (a keyframe), so Auto Produce takes the
  first new keyframe, as it does when there is none; and `archive.prune_media` deletes every copied file the
  prepared project no longer uses, so a run's folder holds none of the archive's media it was told to remake. The archive is committed with the manifest, so the
  Cloud Run image carries it (without its clips and films, which a run of it makes). Manifests:
  `pw_kuafu_aistudio.json` (AI Studio's keyframes and sheet, only the six clips made, Nov 30 requests: $4.38) and
  `pw_kuafu_aistudio_keyframes.json` (its storyboard and sheet, keyframes and clips made again; run it with
  `stages=keyframes` to draw only the six keyframes, about $0.27), and `pw_kuafu_aistudio_prompts.json` (AI
  Studio's text only: its storyboard, cast and style bible and music prompts; narration, sheet, keyframes, clips and
  cues all made again, $5.28), and `pw_kuafu_aistudio_prompts_guide.json` (the same with a pronunciation guide for
  夸父: run from `experiments/kuafu-aistudio-prompts`, it records the narration again and keeps the pictures, about
  $0.12). `archive_check.py` checks the first two's requests.
- `"parallel": N` (a manifest key, 1–8; `PAPERWING_PARALLEL` overrides it, and `--parallel N` on
  `python -m paperwing run` and `python -m paperwing make` overrides both; absent, 0 or 1 by default, which is
  Paperwing's one call at a time). Paperwing starts each Gemini call when the one before has returned, so a 7–8 beat
  film waits 8–11 minutes on Google. With N > 1, `studio.run(..., parallel=N)` keeps up to N paid steps in flight at
  once. The requests do not change, only when they start: the same functions build the same bodies.
  `tests/test_paperwing_parallel.py` compares them body by body with a one-at-a-time run (fresh rebuild,
  smart-complete, part-made films), along with the project each run leaves. With the option off the code path is the
  old one, with no threads.
  - What overlaps. Cast sheets are drawn one at a time until one is drawn: that is the anchor the one-at-a-time loop
    would pick, and every later sheet sends it, so the rest are drawn at once (`Studio.auto_cast_sheets`). Each beat's
    Omni clip starts as soon as its own keyframe step is over. A clip sends only its own keyframe, its tagged
    characters' sheets, its text and a length from its voice; nothing from another beat's clip. A beat that already
    had its keyframe starts at the beginning (`Studio.auto_overlapped`). The mood cues depend only on the beats'
    moods, so they are composed while the keyframes are drawn.
  - What stays one at a time, and why. The storyboard and narration: each step needs the one before, and a split
    re-voices. Every sheet is finished before the first keyframe, because keyframes send them. The keyframes are drawn
    in order on the main thread, because each sends the latest earlier keyframe that shares a character. The cues are
    composed one after another, because the first one composed can become `musicAudio`.
  - The clips asked for are exactly the ones Auto Produce's clip step asks for (`studio.wants_clip`). In a fresh
    rebuild, that is every beat with a keyframe: a beat whose redraw failed keeps its old keyframe and is animated
    from it, as Paperwing's step does. Otherwise, it is every beat with a keyframe and no current clip. A beat with no
    keyframe gets no clip.
  - N counts the keyframe being drawn: the keyframe chain holds one place while it runs, and the worker threads
    share the rest.
  - Budget and stops. The ledger is locked. Its check counts the calls other threads have checked but not yet
    recorded: each call's estimate is reserved from its check until the call is recorded when Gemini accepts it, or
    fails. So N calls that start together cannot overshoot `budget_usd` between them. With one call at a time nothing
    is reserved, and the checks and their numbers are as before. On a `StopRun` (budget or time) or any other error,
    in any thread, nothing new starts. The calls in flight finish and are recorded and saved, every `generating` flag
    is reset, and the first error is raised from `run`, as the one-at-a-time run raises it. A failed sheet, clip or
    cue is marked and the run goes on, as before.
  - What differs from one at a time. The order of the calls, and so of the records in `spend.json` and of the log
    lines; the `[stage 4]` line names the clips ready at once, and a closing line gives the total. Under a budget or
    time stop, which assets were made: clips start while keyframes are still being drawn, so a stop can leave the
    last beats without keyframes, where the one-at-a-time run would draw every keyframe and stop among the clips. A
    re-run of the manifest fills in what is missing either way.
  - Threads. Every project change, media write, save and log line holds `Studio.lock`. A `genai.Client` that makes
    its own HTTP session makes one per thread (`requests.Session` is not documented as thread-safe); the bytes sent
    are the same. If two beats' media files would share a name, that phase runs one at a time.
  - The workflow has no input for it; set it in the manifest. Auto Produce from the site sends 3 unless its dialog
    turns it off (`PAPERWING_PARALLEL`).

**What Paperwing's own film shows.** Paperwing's Dec 2 夸父 (the Drive archive `shanhaijing/kuafu`) has six beats from a
fresh rebuild: the canonical Kuafu the grounding pass finds (topknot, two snake ear ornaments, a snake on each wrist,
a hemp tunic, a staff) appears in five of them, every visual prompt repeats those anchors, and the clips are 10–11 s.
The port's Nov 30 and Dec 3 runs kept the pilot's five-beat storyboard (Kuafu in three beats, clips of 12–13 s, a
different, ungrounded design). That storyboard, not the image or video requests, is most of the difference in
identity and look between the two films.

**The site's API (`paperwing/webapp/`; the Vercel function `api/studio.py`; setup in `docs/VERCEL.md`).** One JSON
API, the one Paperwing's screens (below) call, over the films in the bucket. It needs only the standard library and
`requests`, so the function's bundle holds none of the media pipeline's packages.

- `hosted.py`: the routes, the sign-in (`Auth`, `HostedApp.can_read` / `can_edit`), which films are listed
  (`STUDIO_FOLDERS`), the check for a run before any save (`run_before_save`, below), promotion, and the read-only
  routes for Claude Code sessions. `python -m paperwing studio [--port N]` serves the same API and the built pages
  (`paperwing/ui/dist`) on 127.0.0.1, laid out as on Vercel, with the headers from `vercel.json`.
- `bucket.py`: `BucketFolder`, one version (or the draft) of a film as a project folder: its `project.json` and
  `studio.json` (the edit log), its rendered films, and media as signed links (signed in parallel, cached). Saving
  writes the film's next version (`exact`) with the edit log.
- `model.py`: what the screens need from a project: its media references (to signed links and back), the summary the
  story list shows (scenes, art, clips, voices, spend), Paperwing's bundled pilot art.
- `paperwing_ui.py`: the stories, the versions page, drafts and versions; `cloud_library.py`: Paperwing's Drive panel
  and Library over the bucket; `takes.py`: each scene's earlier keyframes and clips, found in the film's versions,
  for the Library's History (all below).
- **Access.**
  - `STUDIO_PASSWORD` unlocks changes; without it the site is read-only. `STUDIO_VIEW_PASSWORD` (optional) is a
    second sign-in that only views. Once either is set, every page (`middleware.ts`) and every API call needs a
    sign-in, or for a GET the read token; with neither set (a local preview) everything is open. The API checks this
    itself (`HostedApp.can_read`), for `POST /api/ui/load` and `/api/ui/plan` too, which answer whole films.
  - A sign-in sets an HMAC-signed cookie (role and expiry). It is HttpOnly, Secure and SameSite=Strict, lasts 14 days,
    and its key includes the passwords and `STUDIO_SESSION_SECRET`.
  - Passwords are compared in constant time. After 5 failed sign-ins a client waits 15 minutes; an instance also stops
    taking sign-ins after 30 failures in 15 minutes.
  - Writes must be JSON with an `Origin` naming the host. A POST body is always read, even when the answer comes
    first (a refusal, a 404), so a kept-alive connection never parses it as the next request.
  - Paperwing's own generate, archive and export calls (`/api/pipeline/*`, `/api/archive/*`, `/api/export/*`) answer
    403 here: the pages send Generate to the Gemini service on Cloud Run, and Auto Produce and the .mp4 render start
    the Cloud Run job (**Making films from the site**, below). Only the studio password can start either; the view
    password can follow a run, never spend.
- **For Claude Code sessions.** `GET /api/films?area=`, `/api/projects/<key>/history` and
  `/api/projects/<key>/record[?version=N]` (a version with a signed link per file) answer with the read token
  (`STUDIO_READ_TOKEN`, sent as a bearer token on a GET; it never changes anything). `store.StudioReader`
  (`python -m paperwing.store --studio <url>`) pulls and verifies films through them on a machine with no Google
  Cloud identity.
- **Packaging.** `api/requirements.txt` holds only `requests`. It is the nearest dependency file to the function, so
  the root `requirements.txt` (NumPy, skia-python) never reaches the bundle, and nothing the function imports needs
  them. Vercel builds and serves the pages itself (`scripts/build_site.sh`, run by `vercel.json`), behind the sign-in
  gate (`middleware.ts`, below): Paperwing's screens at `/paperwing/`, which `/` opens (a temporary redirect).
  `/api/*` goes to the function. `vercel.json` leaves `paperwing/ui/**` (with its `node_modules`), the manifests, the
  parity check, tests and docs out of the function's bundle.
- **Tests.** `tests/test_site.py` (the sign-in and its rate limit, view-only and read-token access, the listing and
  signed media, refused generate calls, promotion, folder patterns, store errors, pulling a film through the site, a
  save waiting for a run, the local server's pages, and the function importing with the heavy packages blocked) and
  `tests/test_runs.py` (runs, tickets and the fix budget from the site) over the fake bucket
  (`tests/site_fixtures.py`, `tests/gcs_fake.py`).

**Paperwing's own screens: the site (`paperwing/ui`; hosted at `/paperwing/`, which `/` opens).** Paperwing Studio's
React app itself (Pilot Stories gallery, Auto Produce, the five stage screens, Style Guide, Screening), as the owner
likes it, over the films in the bucket. Paperwing's own Google Drive panel, Drive Library and Sync dialog work over
the bucket instead of Drive (**Sync** makes the film's next version), every change is kept in the film's draft in
Google Cloud between Syncs, and a **versions page** sits between the gallery and the pipeline. The site is private
(the sign-in gate below), so Paperwing's pilots, the caterpillar included, and its prompts appear as Paperwing has
them.

- `scripts/sync_paperwing_ui.sh <paperwing-studio checkout> [commit]` copies upstream's `index.html`, `tsconfig.json`
  and `src/` into `paperwing/ui/upstream/` unchanged and records the commit in `paperwing/ui/UPSTREAM` (now
  `32bc637`, the same pin as the port). It leaves out the server and `public/`.
- `paperwing/ui/vite.config.ts` builds it, with the Vite plugin in `paperwing/ui/plugin.ts`. Everything that differs
  from upstream is there or in `overrides/`, so a re-sync needs no hand edits. Each patch must match exactly as often
  as stated, so an upstream change that moves the text stops the build.
  - Swapped modules: `pilotStories.ts` (the stories come from `GET /api/ui/projects`; a sign-in form first when the
    API asks; a message instead of the app if they cannot be loaded), `projectStorage.ts` (changes kept in the film's
    draft in Google Cloud, below; no IndexedDB projects), `googleDriveArchive.ts` → `cloudArchive.ts` (Paperwing's
    Drive calls, answered by the bucket through the site's API, below) and `googleAuth.ts` (the studio's own sign-in
    stands for Google's).
  - Previews (`paperwing/previews.py`): the export's film is 720p at about 4.6 Mbit/s with a keyframe every 8 s,
    too heavy to stream on hover and slow to seek. Each rendered MP4 gets a 360p copy (about 0.5 Mbit/s, a keyframe
    every second, mono sound; Kuafu: 4.5 MB for the 39 MB film) and a storyboard sheet (a 160x90 frame every second,
    ten to a row, about 230 KB), under `renders/previews/<the film's sha256, first 16>/` with a day-long
    `Cache-Control`. They are named by the film's content, so they belong to no version and are never replaced; so
    each is made from the render as its version recorded it (read at that generation, its sha256 checked), and a
    render a later one replaced is reported as not made rather than filed under the older content's name. Every
    run makes them after its save (a warning if it fails); `python -m paperwing.store previews <ref>` makes them for
    a film from any machine that can write to the bucket. `hosted.py` (`preview_of`) adds them to each MP4
    in `storyvidStorage.films` (`preview: {url, storyboard: {url, w, h, cols, step, count}}`) from one listing of the
    prefix, kept a minute. A card with a storyboard loads no video until the pointer comes (the sheet gives the
    length), then fetches the copy while it waits the 0.4 s.
  - Patched screens: the gallery is one list (`PilotGallery`: every story, no "Custom Stories" section and so no
    Delete; a card's Open Pipeline opens the story's versions page, the hero's Open Active Pipeline the pipeline). A
    card's cover is the story's first keyframe (`storyCover`; Paperwing's cover only when there is none), so it shows
    the characters the film has: a pilot's own cover is Paperwing's bundled art, drawn before a fresh rebuild
    redesigned its characters (the owner's choice; the project's `coverImage` is unchanged). The pipeline's rail has no
    story selector (the owner's choice): it names the story on screen, and stories are chosen in the Library. A
    card's cover plays the story's rendered film as a YouTube thumbnail does, in place of Paperwing's Preview button
    (`overrides/FilmThumb.tsx`, the owner's choice): resting the mouse on it for 0.4 s plays the film from the start,
    muted (a sound button turns it on for every card), with the time left and YouTube's scrub bar (the frame and time
    under the pointer; a click or drag moves the preview); a click elsewhere, Enter or a tap opens a player over the
    page with sound, from where the preview was, with Open Pipeline. As on YouTube the card plays a small copy of the
    film and the scrub bar shows frames from a storyboard sheet (`paperwing/previews.py`, below), and the player
    plays the film itself (the version's MP4, WebM if the browser cannot play it, through the same signed links as
    its download). A film whose copy is not made yet plays on the card as it is, with a time-only scrub bar. A story
    without a rendered film opens its Screening Room, as Preview did. The card's `<video>` is keyed on its links, so
    another film (or a fresh link) on the same card plays, not the one it first loaded;
    `App.tsx` renders the versions page and the banner, follows `#versions=<film key>` addresses
    (`overrides/nav.ts`) and wires the Drive panel to the film's draft (below); a tab of the top bar on a versions page
    opens that page's story. Paperwing's Drive panel
    (`PipelineRail`), Drive Library (`ArchiveBrowserModal`, one step wider), confirm dialog (`DriveConfirmModal`, plus
    a version name field) and sign-in button keep their layout, with "Google Cloud" for "Google Drive" and words that
    say what the bucket does; the Screening Room's "Stage Film for Drive" is "Render Film" (in the browser, for
    download only; `.webm` by default and `.mp4` off, with why: Paperwing's `.mp4` hands the recording to its own
    server to convert, `/api/export/mp4/*`, which this site does not have), and under its header `overrides/PipelineFilm.tsx` offers the film the pipeline rendered (kept
    with the version; MP4 first, with its size; for a dubbed film, the one in the language the switcher is on, a
    dub's being `master_<locale>`, with the other language's films linked by name); `index.css` gains `@source` lines for `overrides/` and `plugin.ts`
    so Tailwind generates the classes they bring.
- **The stories** (`webapp/paperwing_ui.py`, `GET /api/ui/projects`): Paperwing's four pilots in its order, each as
  its film's latest version when there is one (matched by project id) or as Paperwing ships it, then the other films,
  newest first; a film with unsaved changes comes as its draft. Media references become signed links, the voices
  and One-Take masters of every language in `audioLocales` included (a dub's are only there until the switcher plays
  them) (pilot art:
  `raw.githubusercontent.com` at the deployed commit). Each carries `storyvidStorage`: the film key, the version (for
  a draft, the one it started from: `base`), latest, `draft`, `draftGen` (the draft object's generation, which the
  next write must name), `stale`, `canSave` (signed in for editing, the draft or the latest version, a film not an
  experiment), `canEdit`, `readOnly`, what saved it (`syncedBy`: who saved the version the panel's time is of) and
  the rendered film's download.
- **Signed links last 6 to 12 hours** (`paperwing/gcs.py`): a tab shown again (or focused, or still open) three hours
  after the stories were fetched fetches them again (`useFreshStories` in `overrides/pilotStories.ts`). A story with
  nothing waiting to be saved is taken whole; any other (a change on its way or not kept, or a version or experiment
  on screen) keeps what is on screen and only gets the new links (`relink`, by object path), so no change is lost.
- **Drafts and versions.** A version is something meant to be kept: **Sync** (the rail) or **Save Version** (the
  versions page), a pipeline run's end, a restore, a promotion. In between, every change Paperwing hands to `saveProjectToDb` (`overrides/projectStorage.ts`)
  is sent a moment (1.5 s) after the last one, one at a time, to `POST /api/ui/save`, which keeps it in the film's
  **draft**: one object per film, `renders/drafts/films/<id>.json` (`Store.draft_object`), shaped like a version record
  plus `state` (open, saved, discarded), `base` (the version it started from), `what` (what differs from that version:
  "scene 3: words", "story", "cast"; measured against `base` even after a run saved a newer version), the browser session and, after Continue from, `restoredFrom`. Each write names
  the generation it replaces (`ifGenerationMatch`), so a second window that read an older draft gets 409 and the
  panel says to reload. The draft lives under `renders/` because that is the only prefix the bucket's service account
  may replace; replaced drafts stay recoverable for 30 days (soft delete). The server undoes the links (signed link →
  the film's file, raw pilot link → Paperwing's `/src/assets/images/` reference) wherever they are in the project,
  not only in the media fields: a language's own copy in `audioLocales` holds the active language's voices a second
  time, and Paperwing's language switcher copies the live links. A signed link still left (one to another bucket or
  film) is refused, never saved, since it stops working within hours. Media made in the browser (`data:` URLs) are
  refused for now; a change that returns the film to its version closes the draft.
  - What is kept is what the person changed, never a screen's passing state (`forSaving`): a Generate's
    "generating" or "error" status and message and a film rendered in the browser (`exportedRenders`) are shown but
    saved as the version had them, so they make no draft. What a Generate made is a change like any other: the
    service saved it as one of the film's files and answered a signed link to it, which the draft keeps as that file.
  - A change the studio did not keep (an error other than 409) is not dropped: the banner says "Your last change was
    not saved" with **Try again**, the panel's status line says "Not saved: …" in red and counts it as Unsynced edits,
    the next change carries it, Browse → Load and the versions page wait for it (`settle`), and leaving the page warns.
  - `POST /api/ui/commit` (Save Version, and Sync into the film's own folder; with an optional name, `label`) saves
    the draft as the next version (`exact`), keeping the latest spend ledger, edit log and renders, and closes the
    draft. It is refused while the film is locked as Golden Master, waits while a run of the film is queued or running, and if a version was saved after the draft started (`stale`), it answers 409 and
    the screens ask before saving it on top (`force`; the record's `what` says "on version N: …").
  - `POST /api/ui/discard` closes the draft (its object keeps the content until the next change replaces it).
  - `POST /api/ui/continue` (Continue from version N) starts a draft holding version N on top of the latest; it asks
    before replacing unsaved changes (`replace`).
  - A pilot with no film yet (the caterpillar as Paperwing ships it) becomes film `pw_<slug>` on its first change
    (`film_id_for`: `pw_very_hungry_caterpillar`): version 1 is the pilot as Paperwing ships it, the change its draft.
    Before that its panel already names that film (the template's `archiveRef`, never synced), and when the save
    answers `created` the screens take on the film's storage (`onStorageChange`), so Sync is that film's version 2.
- **The versions page** (`overrides/VersionsPage.tsx`; `GET /api/ui/versions?key=`, `GET /api/ui/project?key=&version=`):
  the story's cover, which plays the film as the Library's cards do (`FilmThumb`; there is no Preview button, the
  owner's choice), and **Continue Editing** (the draft) or **Open Latest Version**, then the story as a tree, newest
  first (`layout()`):
  - **the film's line**: every version on one rail (number, its name or who saved it, when, what changed, scenes and
    clips, spend so far, the run's log). The film has one current state, its latest version; versions are full
    snapshots, so a version never has two parents.
  - **the draft**, if any, on top as an "Unsaved changes" row (what changed, the version it is on, Discard, Save
    Version, Continue Editing), joined with a dashed line to the version it started from (past newer ones when stale).
  - **experiments** branch off the version they started from (`from`, their version 1's parent), and off another
    experiment when they started from one (a `/goal` session's explorations side by side); each with its verdict (and
    who gave it: "Passed · Claude" for one a Claude session recorded), note, the automatic check's summary, versions
    and spend, Open read-only and **Promote** (`POST /api/projects/exp~<id>/promote`). An experiment is one row
    (its newest version); "Show its N versions" unfolds each of its versions as a row of its own down the
    experiment's line, newest first (`history`; its note, verdict, check, clips, spend and Open read-only of that
    version), and an experiment started from one of them then branches off that row. A verdict shows on the version
    it was given on: the store keeps it on the experiment's later versions, so their rows say "not judged yet"
    (`verdictOn`, `PaperwingUI.verdict_on`) and the experiment's badge names that version ("Passed · Claude · on
    v22") once a newer run came after it. Once the film already
    has what the experiment holds (`promoted`: a version it was promoted as, with only verdicts or notes recorded on
    the experiment since; `Store.already_promoted`), the row says Promoted instead, and `Store.promote` refuses a
    second copy (409, also from `store promote`): going back to it is that version's Continue
    from, or a restore. The question before a promotion says which film versions were
    saved after the experiment's starting point and are not in it: promotion replaces the film with what the
    experiment made; nothing is merged.
  - **chips** for what the lines do not show: "promoted from experiment X" on a film version an experiment became (its
    `parent` is `experiments/X@N`) and "promoted as version N" on the experiment (`promotedAs`); "from version N" on a
    version whose content started from an older one (`restoredFrom`: Continue from or a restore; `basedOn`: saved over
    a newer version). A chip scrolls to the row it names and lights it up.
  `versions()` in `paperwing_ui.py` lists the experiments whose chain of first parents ends at this film (one listing
  and each experiment's version 1, in parallel). A saved version opens read-only (the latest too while there is a
  draft), under a banner (`VersionBanner`) with **Continue from version N** and Open latest; the banner also offers
  Save mine anyway / Discard mine for a stale draft, Reload after a 409, Try again after a change was not kept, and
  Sign in to edit to a visitor with the view password. On a read-only view a change is not made (`blockReadOnlyEdit`
  in `App.tsx`'s `updateProjectById`; the inputs stay as they were) and a note at the foot of the window says why for
  a few seconds; switching the Screening Room's audio track still works (a way of looking, never saved).
  A version or an experiment opened from here is a visit: it is on screen under the story's id, but the Library and
  the versions page keep showing the film (its draft or latest version), and going back to either (or All stories)
  puts the film back on screen with its save state (`isVisit`, `restoreHome`).
- **Paperwing's Drive panel and Library, over Google Cloud** (`overrides/cloudArchive.ts` in the browser,
  `webapp/cloud_library.py` on the server). Paperwing's controls, one for one:
  - **The panel** (the rail, as Paperwing lays it out): "Google Cloud", **Unsynced edits** when the film has a draft
    (or a change on its way to it) or the destination is another folder, and Sign out (of the studio). The
    destination box, `Cloud Storage / Paperwing / films / <film>`, opens Paperwing's folder editor: the Series Folder
    is always `films` (experiments are on the versions page), the Story Folder is the film. Sync and the folder editor
    are off while a read-only view is on screen (Sync would save the draft or the latest version, not what is shown),
    with why ("Continue from this version to change it"). The status line is Paperwing's, saying which version it
    means: "Version N · <when the version on screen was saved>" (with the date when not today; its tooltip says who
    saved it), and after a Sync in this window "Synced N files as version N" with **Open**, the folder just synced in Google Cloud Console's Storage browser (`bucket.console_url`:
    bucket and project from `paperwing/store.json`; it opens for a Google account with access to the project). As in
    Paperwing, Open is not there before a Sync; any film's folder is a click away in Browse (Open in Google Cloud). Paperwing's "Reset pilot template" is **Discard unsynced edits**
    (drops the draft, or a destination folder other than the film's, and shows the latest version).
  - **Sync**: `POST /api/ui/plan` compares the draft (or the version on screen) with the destination folder's latest
    version, file by file by SHA-256, and Paperwing's confirm dialog lists what it would write, with notes (a stale
    draft; what happens to the film it came from) and an optional version name (the one addition: Paperwing's Drive
    sync has no names). `POST /api/ui/sync` then writes it. Into the film's own folder: the draft becomes its next
    version (`commit`). Into a new Story Folder name: a copy (`Store.copy_into`: the files under the new folder, its
    rendered film too) saved as version 1 of a new film whose parent is `films/<film>@N`; the film it came from stays
    as it was, its draft closed. Into another film of the same story: that film's next version, keeping its spend
    ledger and renders (the copy's renders are not copied at all, so the rendered film that film's versions record is
    never overwritten). A folder holding another story is refused (409), as is a name the site does not list
    (`STUDIO_FOLDERS`, 400, saying the name it would need). Paperwing keeps which archive a story is in its browser;
    here it is `renders/current/films.json` (story id → film, with the time), so the Library shows the story as the
    film it was synced or loaded as, until a newer version of another film of that story is saved.
  - **Browse**, the Google Cloud Library (`GET /api/ui/archives?story=<project id>`): the films of the story on screen,
    that is its film and any copy a Sync saved in a new folder (Paperwing's lists every project in Drive; here other
    stories are in the gallery, and experiments on the versions page), each with its path, title, scenes, art, clips, cast, languages and when it was saved; **Open in Google Cloud** (its
    Console folder); **History** (`GET /api/ui/takes`): Drive's `_history/` takes are each scene's keyframes and clips
    from earlier versions that the film no longer uses, newest first, with View (a signed link) and **Restore**
    (`POST /api/ui/restore`: a new version with that take back in its scene); **Lock as Golden Master**
    (`POST /api/ui/lock`, kept in `renders/locks/films/<film>.json`): every version the studio would save into the
    film answers 409 until it is unlocked. The store asks the lock itself (`Store.guard`, set by the site to
    `cloud_library.lock_guard`), so Sync, Save Version, Restore, Promote and a take put back are all refused; if the lock
    cannot be read the save is refused too (503, nothing saved) and Browse shows the film as locked. The CLI's
    promote, copy, restore, story and take ask it too (`store.respecting_lock`); pipeline runs save with their own store and still
    save versions; **Load** (`POST /api/ui/load`): the story opens as that film. Restore by beat, for a Claude session
    or the workflow (`python -m paperwing.store take <film> 9@1 13@2`, `task=take`): `takes.put_back` puts back the
    clip each named beat had in the named version, through the same `use_take`, as one new version ("clips put back:
    beat 9 from v1, ..."); it renders nothing, so the film's next run renders the film with those clips. A pick with
    a `k` (`13@2k`) also puts back the keyframe that clip opened on in that version, so the free review compares the
    clip with the picture it was made from (a clip alone put back after a beat was redrawn shows as a wrong opening)
    and a later retake starts from it; the beat's visual prompt stays, so no run draws it again.
  - **Sign-in** (`overrides/googleAuth.ts`): signed in with the studio password, the panel and Library show as
    connected; with the view password, Paperwing's sign-in button ("Sign in to the studio") signs out and goes back to
    the password page.
- Paperwing's paid calls never reach the site's API: Generate goes to the Gemini service, and Auto Produce and the
  .mp4 render are runs of the Cloud Run job (next).
- `npm run dev` in `paperwing/ui` serves the screens with Vite, proxying `/api` to `PAPERWING_API` (default
  `http://127.0.0.1:8765`). Tests: `tests/test_cloud_library.py` (Browse, History and Restore, Lock, Sync's plan, a
  version, a copy into a new folder, Load) and `tests/test_paperwing_ui.py` (the library order, the draft and Save Version,
  Discard, Continue from, a stale draft, two windows, refusals, versions, branches and promotions, a pilot's first
  change) over the fake bucket.

**Making films from the site (Milestone 2, on Google Cloud; the owner chose Cloud Run over Vercel Pro on 2026-12-07).**
Vercel only serves the pages and the API; everything that pays Gemini runs on Cloud Run, and only the studio password
starts it (the API's `_editor` check; the view password follows runs but cannot start, stop, fix or change a budget,
and the pages refuse before asking). A film locked as Golden Master starts nothing.

- **Auto Produce** (`overrides/cloudAutoProduce.ts` replaces upstream's `runAutoEndToEndPipeline`, plugin.ts
  OVERRIDES; `webapp/runs.py`). Paperwing runs Auto Produce in the browser, one call at a time through its server; here
  it is a run of the film on the Cloud Run job, the same pipeline as `python -m paperwing make`.
  1. The story is saved as a film first if it is not one yet (`projectStorage.ensureFilm`: a new story's draft makes
     `films/<id>`).
  2. `POST /api/ui/run/estimate {key, mode}` prices what the run would make (`paperwing/estimate.py`, the dry run's
     estimate, kept apart from `manifest.py` so the function needs no NumPy or Skia), from the film's draft if it has
     one: the estimate, the automatic review (on by default: `review.review_planned_usd`), their total, what the film's
     versions have spent, and a suggested budget (a third more than the total, at least $1 more, rounded up to 50
     cents, at most `cloudrun.MAX_RUN_USD`, $100).
  3. The dialog (`overrides/RunDialog.tsx`) shows them and asks for the budget, the review and whether to overlap
     calls. Nothing starts before **Start run (up to $X)**.
  4. `POST /api/ui/run/start {key, kind: "produce", mode, budget, review, parallel}` saves the film's draft as its
     next version ("before Auto Produce": a run works on the film as saved) and starts the job with `FILM`,
     `AREA=films`, `BUDGET_USD`, `MODE`, `PAPERWING_REVIEW` (`on` or empty) and `PAPERWING_PARALLEL` (`3` unless turned
     off). The job (`job.py`) loads the film, writes a manifest for it (`film_manifest`: the film's spend so far plus
     this budget as `budget_usd`, 150 minutes, the mode, export on) beside the folder, and runs it as any manifest run;
     the run saves the film's next version at its end. A second run of a film while one is going answers 409 with
     that run (the page follows it instead).
  5. The page follows it (`GET /api/ui/run?key=`, every 5 s, backing off to a minute on errors): the film's newest
     execution, its log's last lines (Cloud Logging, read at most every 10 s per execution), and while it goes the
     run's checkpoint in the bucket, which `store.watch` writes as paid files land. Auto Produce's own step list is
     drawn from that checkpoint (`buildIdleStepsForProject`: a step is done when the checkpoint has it), the first
     step not done says what is being made, what has been spent of the budget and the last log line, and the
     Auto Produce stage shows the run's card (`overrides/CloudRuns.tsx`: status, clock, spend, budget, review, the
     Cloud Console link, the last six log lines). The spend shown is this run's (`progress.spentUsd`: the checkpoint's
     `spend.json` less the version it started from, so it is measured against this run's budget); the film's total
     is `progress.filmSpentUsd` (`webapp/runs.py`, `_progress`). The checkpoint's film comes with signed links to its
     files (`PaperwingUI.links` over a `BucketFolder` of the checkpoint), and every screen shows it while the run
     goes, as Paperwing's own Auto Produce fills the rail, the storyboard, the cast, keyframes and clips as it works
     (`cloudAutoProduce.ts` `showProgress`, through the replacer `App.tsx` registers with `setProjectReplacer`): a
     read-only visit (`storyvidStorage.running`; `projectStorage.ts` `isVisit`), whose banner says Auto Produce is
     making the film, and whose changes and Generate presses are refused with that reason. A Rebuild From Scratch
     shows the film as it was until its new storyboard lands (the run records it: `project.json`'s
     `autoProduce.storyboardAt`). At the end the version the run saved is opened in place of the screen's copy (after
     a run that saved none, the film as it is). Leaving the page leaves the run going, and the film as it is goes back
     on screen; opening the film again follows it again (`attachCloudRun`, patched into App.tsx). Paperwing's Stop asks first, then `POST /api/ui/run/cancel` stops the execution: what it made is in
     the bucket (its checkpoint, which the next run carries on from without paying again), and no version is made.
- **The .mp4 render** (the Screening Room's Render Film with `.mp4` chosen; `renderOnCloudRun`). Paperwing transcodes
  its browser recording on its server; here the job renders the film from its clips, voice and music (`EXPORT_ONLY`:
  no paid call, a few cents of Cloud Run time) and saves it with a new version, which the page then opens. Every beat
  needs its clip (400 otherwise). `.webm` still records in the browser, as Paperwing does, for download.
- **Generate buttons: the Gemini service** (`paperwing/service.py`, the Cloud Run service `paperwing-api`, the job's
  image with `python -m paperwing.service`; 1 vCPU, 2 GiB, at most 2 instances of 8 requests, none while nobody
  presses a button, requests up to an hour for a clip). Paperwing's screens call `/api/pipeline/<step>` for every
  Generate button (a storyboard, a beat split, a cast list, a character sheet, a keyframe, a clip, a voice, a One-Take
  session, a mood cue); the pages' `postJson` sends those to the service instead (`overrides/cloudService.ts`
  `pipelineFetch`, patched into upstream's `apiClient.ts`). Each request is read exactly as Paperwing's `server.ts`
  reads it (the same defaults, checks and messages) and calls the port's function for it, which sends Gemini what
  Paperwing sends (the parity check covers those functions). One press is one request: no judge, no retries. What
  differs from Paperwing: each picture, clip or sound is saved in the bucket as one of the film's files
  (`<area>/<film>/media/studio-<kind>-<hash>.<ext>`, never overwritten) and answered as a signed link to it, not a
  data URL; pictures a request names come as signed links to the film's files (read with the service's own account)
  or as Paperwing's pilot art. When the page saves the change, the draft keeps the file (`paperwing_ui.refs_back`).
  - **Tickets** (`paperwing/ticket.py`, `POST /api/ui/ticket {key}`). The browser calls the service directly, so
    Cloud Run's own sign-in check is off for it (`setup_cloud_run.sh`): a CORS preflight carries no credentials. The
    check is a ticket: a JWT (RS256) for one film and 20 minutes that the storage account signs with its Google-held
    key (IAM signBlob, as the media links are signed), which the service checks against the account's published
    public keys, the audience and the expiry. No secret is stored anywhere. Only the studio password gets one; none is
    given while a run of the film is going (the run's version would go on top of what a fix made). The pages ask for
    a new one 2 minutes before it runs out, and once more after a 401.
  - **The fix budget** (`paperwing/fixes.py`, `renders/fixes/<area>/<film>.json`; `POST /api/ui/fix-budget`). What
    a film's Generate buttons may spend, $5 until the owner changes it (at most $50) in the bar over the pipeline
    (`FixBudgetBar`: spent, left, **Change**). Each press is entered at its estimate before its first call (refused
    if that would pass the cap) and settled at its real price when it ends, worked or not; one that never ends stays
    counted at its estimate, so the cap is never passed. Whole runs have their own budget per run and are recorded in
    the film's `spend.json`, not here.
  - The service's origins are the site and the local servers (`PAPERWING_ORIGINS` adds more). Locally:
    `PAPERWING_GCS_TOKEN`, `GEMINI_API_KEY`, `python -m paperwing.service --port 8080`, and `PAPERWING_SERVICE_URL`
    for the site to point the pages at it. Tests: `tests/test_service.py` (each step against the fake Gemini, tickets,
    the budget, refusals, CORS).
- **Deviations on the site.** Auto Produce from the site overlaps independent calls three at a time (`parallel`
  above; the dialog can turn it off), and runs the automatic review at its end unless the dialog turns it off. When
  the run makes a new storyboard (Rebuild From Scratch, or a story without one), the dialog's Film length asks the
  Director for as many beats as the story text needs (`"beats": "story"` above; the owner's choice, Dec 9: "the
  number of beats should be determined by the story text"), with Paperwing's 5 to 8 as the other choice; the estimate
  (`/api/ui/run/estimate`'s `lengths`) prices each, and the choice reaches the job as `PAPERWING_BEATS`. All of these
  show in the estimate before the run starts. Stage 01's Generate Storyboard has the same Film length beside it
  (`overrides/StoryboardLength.tsx`, patched into `StageStoryBeats.tsx` by `plugin.ts`; "From the story text: about N
  beats" unless Paperwing's 5 to 8 is picked, N counted as `pipeline.story_beats` counts it): the request carries
  `beats` (`"story"`, `"paperwing"` or 5–60), which the service turns into the Director's beat count
  (`service.story_beats_asked`); absent or `"paperwing"`, the service sends Paperwing's own request. A storyboard of
  more than 20 beats is held against the fix budget at more than one of 7 (`estimate.storyboard_usd`: $0.60 up to 20
  beats, then in proportion; a 7-beat storyboard has cost $0.15–0.30).

**The sign-in gate (`middleware.ts`).** Vercel Routing Middleware in front of every page and file except `/api/`
(which checks the same itself): a request passes with the studio's session cookie (`pw_studio`, for the view or the
edit password, checked exactly as `hosted.Auth` signs it) or, for a GET, the read token Claude Code sessions send;
otherwise a page request gets a sign-in form (401) that posts to `/api/login` and reloads, anything else a plain 401.
With neither password set (a local preview) it lets everything through. Plain TypeScript with no imports;
`tests/test_middleware.py` runs it under Node against cookies made by the Python code.

**Outputs in object storage (`docs/STORAGE.md`).** Films live in a private Google Cloud Storage bucket (`films/`
kept forever, `experiments/` for pipeline iterations, every save a version), saved automatically as each file is paid
for. `paperwing/store.json` names the bucket (`gen-lang-client-0687362599-paperwing` in the "Paperwing Animation
Production" project, us-east1; written from `scripts/setup_storage.sh`'s output on 2026-12-06). The
`generated-assets` branch, where runs were saved before then, was deleted on 2026-12-11 (the owner's decision).

- `paperwing/gcs.py`: the bucket through Cloud Storage's JSON API with `requests` only (so the Vercel function can use
  it), keyless credentials (a GitHub Actions or Vercel OIDC token, exchanged through Google's STS for a one-hour token
  of the `paperwing-store` service account; on Cloud Run the job's own account's token from the metadata server;
  `PAPERWING_GCS_TOKEN` locally) and V4 signed media links signed by that
  account through IAM `signBlob` (checked against `google-cloud-storage`'s signer). `paperwing/store.json` names the
  bucket; `scripts/setup_storage.sh` creates it. Storage calls (never paid ones) are retried after a timeout, 429 or
  5xx; on Vercel each call times out after 15 s and is tried twice, so one stalled call cannot use up the function's
  60 s (60 s and three tries elsewhere).
- `paperwing/store.py`: a film is `<area>/<id>/versions/NNNNNN.json` records (the folder's `project.json`,
  `spend.json` and `studio.json` as text, a map of every media file to its content-named object, the latest renders)
  plus `media/<stem>.<hash8><ext>` objects that are never overwritten. A version is created only if its number is free
  (`ifGenerationMatch=0`), so concurrent saves cannot overwrite each other. Each version and working copy carries a
  save id in its object metadata: when an upload's reply is lost and its retry is refused because the first try
  landed, the save finds its own id there and counts as saved (not as "saved by someone else", and a run's push does
  not write the same version twice). A version's `what` is written in words (`describe`): a run's says what it made
  by what each new file is in `project.json` ("3 clips, 1 music cue, 1 new file"), what it rendered and spent, and
  every failure the pipeline recorded in `project.json` that the version it started from did not have ("scene 3 clip
  failed: refused by the safety filter"; `failures`, `plain_error`); a change to the project alone, and the studio's
  notes, name fields as people say them (`field_name`: "motion prompt", "clip cleared", else the camelCase split).
  A run stopped by its budget or time limit says so only in its log. `pull` writes a version into a project
  folder and `push` saves one; `watch` runs beside a run: it uploads each paid file once it stops changing and keeps
  the run's **checkpoint** (`renders/checkpoints/<area>/<id>.json`, replaced as the run goes), so a run is one
  version, saved by its final `push`, which reuses the checkpoint's uploads and closes it; `resume` writes an
  unfinished checkpoint (a run that died before its final push) into the next run's folder. A checkpoint that a later
  version overtook (the studio saved one after the run died) is carried onto it (`carry_checkpoint`): its paid files
  and ledger calls, and its project changes merged three ways against the version it started from (`merge3`: field by
  field, scenes and cast by id; where both changed the same thing the saved version wins), so nothing is paid for
  twice whatever version it started on; `transfer` promotes an
  experiment or copies a film (files copied inside the bucket; each render copied at the generation its version
  recorded, and beside the film's own render, `<stem>.<hash8><ext>`, when the film has one, so a promotion that is
  not saved in the end changes nothing); `restore` re-saves an old version as the
  newest, keeping the latest ledger; `set_story` (`store story`, the workflow's `task=story`) re-saves the latest
  version with a new story text (`project.json` `sourceText`, what a Rebuild From Scratch sends to the Director) and
  nothing else changed, refused while the film has an open draft, which would be saved over it. `archive`
  (`store archive <dir> <name>`, the workflow's `task=archive`) keeps files the public repository may not hold (a
  calibration's clips) as `archive/<name>/<path>`, each written once with its sha256 in its metadata; a file already
  there with the same bytes is left alone and one with other bytes is refused, so an archive is a record that never
  changes; `unarchive` reads one back, checking every sha256. The workflow's `task=archive -f folder=docs/<...>` runs
  that folder's `archive.sh` on a fresh Ubuntu 24.04 runner (which must rebuild the files and check them) and keeps
  its output as `archive/<folder without docs/>/`; the site shows nothing under `archive/`. Tests:
  `tests/test_store.py` with `tests/gcs_fake.py`.
- A run (`paperwing/job.py` on Cloud Run, below) carries on from the checkpoint of a run of the same target that died
  before saving (`store resume`), else loads the film's latest version (or an experiment's start), runs `Store.watch`
  beside the pipeline so each paid file is uploaded once it stops changing, and ends with `store push` (renders
  included), also when the run fails or is cancelled: one version per run. Inputs: `area: experiments` (with
  `experiment`, `from`, `note`) saves a pipeline iteration under `experiments/<id>` starting from the film's latest
  version, reusing its files (`from: new` starts it from scratch, unlinked; `from: new:films/<id>[@N]` starts it from
  scratch as a branch of that version: its first save records the version as its parent without carrying any of its
  files, `store.link_only`, so the film's versions page shows it). Experiment runs are titled
  `... (experiment <id>)` and do not lock the film.
- The site (above) reads and saves films through `webapp/bucket.py`. Before it saves a version (Save Version, Sync, a
  restore, a promotion, a take put back) it asks whether a run of the film is going, since the run's own save would
  go on top (`run_before_save`): first Cloud Run, for an execution that saves to that film (a refusal because Cloud
  Run is not set up counts as none; any other failure holds the save, 503); then the bucket, where a run's open
  checkpoint written within the job's 3-hour limit holds the save (a run in its first minutes, before any paid file,
  is not seen that way), unless the execution that wrote it is listed as ended: a run stopped from the studio leaves
  its checkpoint open for the next run to carry on from, and the film is free again. Tests: `tests/test_site.py`,
  `tests/test_paperwing_ui.py`, `tests/test_runs.py`.

**Running it.** Paid stages run only on Cloud Run (the sandbox cannot reach Gemini): the Cloud Run
workflow (`.github/workflows/cloud-run.yml`) starts the Cloud Run job below with a manifest from `paperwing/runs/`; on any machine,
`python -m paperwing make <manifest> --out <dir> --dry-run` prints the plan and the estimate. Each manifest has a budget and a time limit (`budget_usd`, `minutes`): a paid
run of a manifest without either, or with one that is not a number above 0, is refused before any call
(`manifest.caps`; a dry run only warns). A stopped run saves what it has and the next run of the same manifest
continues. An optional `"parallel": N` (1–8, `PAPERWING_PARALLEL` overrides it) runs up to N independent paid steps at
once, sending the same requests (the deviation above); a bad value is refused before any call. `PAPERWING_RETAKE`
(the workflow's `retake`) makes some beats' clips again, one paid clip each, `"clips"` (`PAPERWING_CLIPS`, the
workflow's `clips`) changes how the run's clips are asked for, and `"beats"` (`PAPERWING_BEATS`, the workflow's
`beats`) how many beats a new storyboard is asked for (the deviations above). The dry run's estimate
(`manifest.estimate`) prices only what the run would make, by Auto Produce's own tests: what is missing or out of date (everything in a fresh rebuild), each
existing beat's clip at its own target length (`ceil(voice + 0.9 s)` once voiced), for the run's stages; a finished
film estimates $0. A storyboard the run makes is priced as 7 beats (8 or more for a manuscript over ~77 s of speech;
with `"beats"`, the beats asked for) of 11 s clips: the r3 rebuilds came back with 7–8 beats whose clips ran 10–14 s, not the 6–10 s the Director aims at
(estimates for a new folder: $6.7–6.8 for the r3 pilots, actual $4.57–6.77). Different films run at the same time (the
job refuses a second run of the same film while one is going). A run also renders the film whenever every beat has a
clip, even when it stopped on its budget or time limit (the export is free), and then records and exports any `"dub"`
languages the manifest lists. An export that fails does not stop the run or lose anything: the run finishes and saves,
then `python -m paperwing make` exits 1 and the execution is marked failed.

**Cloud Run (`docs/CLOUD_RUN.md`).** Every paid run is an execution of the Cloud Run job `paperwing-run`, in the
bucket's project. `paperwing/job.py` is one program: load (checkpoint, else latest version, else an experiment's
start, and the sheets a manifest's `"locked_cast"` copies from other films: the deviation above); run
`python -m paperwing make` with `store.watch` beside it; save one version, then the preview copy. A run
the site starts names the film (`FILM`) instead of a manifest, and the job writes the manifest for it (above). A film
with no version in the bucket is refused unless the run says `NEW=true` (`from=new` in the workflow), and a run
is refused while another execution is making the same film.
`paperwing/cloudrun.py` checks a run's inputs (the workflow's own checks), starts executions with them as
environment overrides through the Cloud Run Admin API, lists them in the site's run shape (`id` `cr-<execution>`,
status, target film), and reads their logs from Cloud Logging; its CLI is `python -m paperwing.cloudrun`. The image
(`cloudrun/Dockerfile`, fonts baked in, entrypoint fixed) is built, checked and deployed by
`.github/workflows/cloud-run.yml` (every push to `main` that changes the pipeline, and `task=deploy`), which also
copies `GEMINI_API_KEY` into Secret Manager and labels the job with the commit it runs. The same workflow starts a run
from GitHub (how a Claude session starts one): it checks the inputs (`cloudrun dispatch --check`), compares the
job's commit with the run's ref over the files the image is built from (`cloudrun needs-deploy`: `paperwing/` and
`cloudrun/`, without the site, the screens and the parity check) and deploys first when they differ, then starts the
execution and ends. Its `promote` and `mark` tasks run `python -m paperwing.store promote|mark` as the storage
account, so a Claude Code session can promote an experiment (when the owner says so) or record its verdict without
Google credentials (with `marked_by=claude`, so the verdict says it is Claude's, not the owner's). `scripts/setup_cloud_run.sh` is the owner's one-time setup: service accounts `paperwing-run` (the
job: bucket roles, the key) and `paperwing-deploy` (GitHub Actions only), and for `paperwing-store` (the storage
account GitHub Actions and the site act as) the right to start this job with overrides and to read Cloud Run and its
logs; and the Gemini service `paperwing-api` (it runs as `paperwing-run`, which may sign links as itself, with Cloud
Run's sign-in check off: the ticket is the check). The deploy updates the service to the job's image too (it skips it,
with a notice, until the setup has made it). The site starts runs of the job for Auto Produce and the .mp4 render
(above), and lists executions to follow them and to hold a save while a run of the film is going. Tests:
`tests/test_cloudrun.py`.

**Measured (2026-11-30, four films).** 精卫 $4.92 (5 beats), 夸父 $4.60 (5), Little Red Riding Hood $5.29 (5; one clip
paid twice), The Tortoise and the Hare $10.55 (12, custom story). Costs are the ledger's estimates from token usage at
list prices; the Omni, hydrogen and flash-lite prices in `genai.PRICES` are estimates (no public price seen), and
their records in `spend.json` say so (`price_is_estimate`). The ledger rewrites `spend.json` whole (a temporary file
moved over the old one), so a run killed mid-write never leaves a torn ledger.

**Known limits.** Omni clips can drift off-model in the second half of long clips (a tortoise grows a second, head-on
head; a second hare appears; a kneeling giant stands up into his sheet's pose) and do not always start on the keyframe.
The likeliest cause is Paperwing's own request: the reference sheets it sends and its keep-moving instruction (the
`"clips"` deviation above, which tests both). Paperwing has no check or retry after a clip, so the port has none
either; a deviation from Paperwing has to be opt-in. Two pilots carry their own
data problems: 精卫 beat 5 ships Paperwing's cover art as its keyframe (a different bird design from the generated
sheet), and 夸父 beat 4 is tagged scenery-only although the narration has Kuafu lie down.

---

## 5. Repository layout

```text
storyvid/
├── paperwing/          # the pipeline: Python port of Paperwing Studio (section 4)
│   ├── runs/           # film manifests (pw_<film>_r3.json: three pilots' fresh rebuilds, one custom story)
│   │   ├── styles/          # the style trial's scenes, one set for every art style (pw_style_*.json run them)
│   │   └── aistudio/kuafu/  # AI Studio's 夸父 as a Paperwing Studio archive (a manifest's "archive")
│   ├── review.py       # the automatic review: the owner's evaluation dimensions, scored (opt-in; section 4)
│   ├── job.py          # one film run on Cloud Run; cloudrun.py starts, lists and follows runs
│   ├── service.py      # the Generate buttons' Gemini service on Cloud Run; ticket.py, fixes.py (its tickets, budget)
│   ├── estimate.py     # what a run would pay for (the dry run, the site's Auto Produce dialog, the service)
│   ├── models.toml     # models a manifest may choose instead of Paperwing's, their settings and prices (models.py)
│   ├── choices.py      # a run's model and clip choices (image_model, clip_model, clips, takes); fal.py: fal.ai
│   ├── art_style.toml  # other art styles to try ("art_style"; art_style.py puts their words into the requests)
│   ├── style_refs/     # old public-domain prints and paintings some of those styles are shown (their "refs")
│   ├── house_look.toml # the house look for people a manifest names ("house_look"; house_look.py reads it)
│   ├── gcs.py, store.py, previews.py   # the bucket, film versions, the Library's preview copies
│   ├── parity/         # the parity check against Paperwing's TypeScript server
│   ├── webapp/         # the site's API (hosted.py, served by api/studio.py; runs.py: runs, tickets) and its preview
│   └── ui/             # Paperwing's own React screens for the site (upstream/ copied unchanged, overrides/)
├── api/studio.py       # the site's Vercel function (api/requirements.txt: requests only)
├── vercel.json         # Vercel project config (docs/VERCEL.md)
├── middleware.ts       # the site's sign-in gate (Vercel Routing Middleware) in front of every page
├── cloudrun/           # Dockerfile (+ its .dockerignore) of the image the Cloud Run job and service run
├── .github/workflows/  # cloud-run.yml: start a film run on Cloud Run; build and deploy the job and the service
├── scripts/            # build_site.sh (the Vercel build); sync_paperwing_ui.sh (copy upstream screens);
│                       # setup_storage.sh, setup_cloud_run.sh (the owner's one-time Google Cloud setup)
├── docs/               # this document; STORAGE.md (the bucket), CLOUD_RUN.md (runs), VERCEL.md (the site)
├── tests/              # pytest, all offline: a fake Gemini (paperwing_fake.py), a fake bucket (gcs_fake.py)
└── requirements.txt
```

`generated/` (git-ignored) is where `python -m paperwing make` puts a film when no `--out` is given. The
`generated-assets` branch that held outputs made before the bucket (2026-12-06) was deleted on 2026-12-11.

---

## 6. Configuration

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | The Gemini key: the repository secret, which the deploy copies into Secret Manager for the Cloud Run job and service |
| `FAL_KEY` | Optional: the fal.ai key a manifest's `"clip_model"`, or an `"image_model"` of `fal:<name>`, asks with (`paperwing/fal.py`; the models are in `paperwing/models.toml`): the repository secret, which the deploy copies into Secret Manager (`fal-api-key`) for the Cloud Run job |
| `PAPERWING_REMAKE` | What a Paperwing manifest run makes again for the whole film (`voices sheets keyframes clips music`); unset: nothing |
| `PAPERWING_FONTS` | Folder of the web fonts the Paperwing export draws with (default `~/.cache/paperwing/fonts`; missing files download from github.com/google/fonts) |
| `PAPERWING_MINUTES` | Time limit for a Paperwing manifest run, overriding the manifest's `minutes` (above 0) |
| `PAPERWING_PARALLEL` | Most paid steps in flight at once in a Paperwing manifest run (a whole number from 1 to 8), overriding the manifest's `"parallel"`; unset and no key: one at a time, as Paperwing |
| `PAPERWING_CLIPS` | How a Paperwing manifest run asks for its clips, for experiments: `heroic`, `native` (with a `"clip_model"`) or both, overriding the manifest's `"clips"`; unset and no key: Paperwing's request |
| `PAPERWING_BEATS` | How many beats a Paperwing manifest run's new storyboard is asked for: `story` (as many as the story text needs) or 5–60, overriding the manifest's `"beats"`; unset and no key: Paperwing's 5 to 8 |
| `MANIFEST`, `AREA`, `EXPERIMENT`, `FROM`, `NOTE`, `PAPERWING_STAGES`, `PAPERWING_RETAKE`, `PAPERWING_CLIPS`, `PAPERWING_REVIEW`, `PAPERWING_BEATS`, `DRY_RUN`, `NEW` | A Cloud Run run's inputs (`paperwing/job.py`; `cloudrun.check_inputs`) |
| `FILM`, `BUDGET_USD`, `MINUTES`, `MODE`, `PAPERWING_PARALLEL`, `EXPORT_ONLY` | The inputs of a run the site starts (Auto Produce, the .mp4 render): the film instead of a manifest |
| `PAPERWING_SERVICE_URL` | The site, optional: the Gemini service's address (default: Cloud Run's address for `cloudRun.service` in `paperwing/store.json`) |
| `PAPERWING_ORIGINS` | The Gemini service, optional: more page origins it answers (comma-separated), besides the site and local servers |
| `PAPERWING_COMMIT` | The commit a Cloud Run image was built from (set by its build; versions record it) |
| `STUDIO_PASSWORD` | The site: the sign-in for changes (unset: read-only) |
| `STUDIO_VIEW_PASSWORD` | The site, optional: a sign-in that only views (with any password set, nothing is readable without a sign-in) |
| `STUDIO_SESSION_SECRET` | The site, optional: extra key for the session cookie |
| `STUDIO_READ_TOKEN` | The site, optional: a token Claude Code sessions send (`Authorization: Bearer`) to read films without a password; it never changes anything |
| `STUDIO_REPO`, `STUDIO_FOLDERS` | The site, optional: the repository Paperwing's pilot art is read from (default: the Vercel project's), and the films to list (fnmatch patterns matched against a film's id; an experiment is listed when its id, or the film it was made from, matches) |
| `PAPERWING_GCS_TOKEN` | Local use: a Google access token (`gcloud auth print-access-token`) for the bucket, where no keyless credentials exist |
