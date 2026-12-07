# Paperwing Studio, in Python

A port of [Paperwing Studio](https://github.com/zwangab91/paperwing-studio) (at `32bc637`): the same models, prompts,
request bodies and post-processing, and the same sequence of steps a person runs by pressing the studio's buttons.

| Paperwing (TypeScript)                                   | here                     |
|----------------------------------------------------------|--------------------------|
| `server/geminiPipeline.ts` (storyboard, cast, sheets, keyframes, split, Omni video, TTS, One-Take, Lyria) | `pipeline.py` |
| `@google/genai` calls                                     | `genai.py` (REST, with a spend ledger) |
| `src/utils/musicMoods.ts`, `pronunciationGuide.ts`        | `moods.py`               |
| `src/utils/apiClient.ts` (estimates, measuring audio and video) | `measure.py`       |
| `src/data/pilotStories.ts`, `App.handleCreateCustomStory` | `pilots.json`, `pilot_assets/`, `studio.py` |
| Stage components' handlers (One-Take with auto-split, cast sheets, keyframes, clips, mood cues) | `studio.py` (`stage*`) |
| `src/utils/autoPipelineRunner.ts` (Auto Produce, its own version of each step) | `studio.py` (`run`, `auto_*`) |
| `src/utils/audioLocales.ts`, `AudioLocaleSwitcher` (a narration per language, One-Take dub) | `locales.py`, `studio.py` |
| `src/utils/cinemaEngine.ts` (Export Story Film)           | `cinema.py`, drawn with `canvas.py` (Skia), audio automation in `audio_param.py`, fonts in `fonts.py` |

Media are files under the project folder rather than data URLs; `project.json` keeps Paperwing's `StoryProject` fields.
The export draws frames at exact 1/30 s steps instead of wall-clock time and mixes the Web Audio graph offline; it
writes WebM (VP9 4.5 Mbps + Opus) as Paperwing does, plus an H.264 MP4 (encoded from the frames at CRF 17, where
Paperwing transcodes its WebM at CRF 19: a deliberate deviation).

```sh
python -m paperwing new out/jingwei --pilot pilot-jingwei
GEMINI_API_KEY=... python -m paperwing run out/jingwei --budget 9      # resumable
python -m paperwing export out/jingwei --webm jingwei.webm --mp4 jingwei.mp4
GEMINI_API_KEY=... python -m paperwing dub out/jingwei --locale en      # English narration, same picture
python -m paperwing export out/jingwei --locale en                       # -> master_en.webm
```

Calls are made once, as Paperwing makes them (no retries; running again is the retry). `run --retries N` opts in to
retrying failed calls; that is a deviation, and the workflow never uses it.

Paperwing makes one call at a time. `run --parallel N` (1–8), or a manifest's `"parallel": N` (`PAPERWING_PARALLEL`
overrides it), opts in to running up to N independent paid steps at once. The cast sheets after the first are drawn
together, each beat's clip starts as soon as its keyframe is drawn, and the mood cues are composed alongside. The
requests are the same, only sent sooner, and the budget check counts the calls in flight. It is a deviation, off by
default (ARCHITECTURE.md §8, "Deliberate deviations").

In GitHub Actions, run "Generate assets" with a manifest from `runs/` (`"kind": "paperwing"`). Tests:
`python -m pytest tests/test_paperwing.py` (offline, against a stand-in for the Gemini API in `tests/paperwing_fake.py`).

Parity with Paperwing itself: `python paperwing/parity/compare.py --paperwing <checkout> --project <finished project>`
runs Paperwing's own TypeScript server functions and this port side by side on the same inputs and compares every HTTP
request they send (URL, body, key headers). All 14 request types match exactly.

Auto Produce has Paperwing's two modes: `"smart-complete"` (default; keeps what is done and a pilot's own storyboard)
and `"fresh-rebuild"` (re-runs the Director on the manuscript, even for a pilot, and remakes everything). Give a
manifest `"mode": "fresh-rebuild"`; a resumed run of it continues without remaking what the first run made.
`run` uses Auto Produce's own steps, which differ from the stage buttons' (they split deeper, never draw a sheet on the
side, clip only keyframed beats, and leave nothing marked "generating" when a run stops); see ARCHITECTURE.md §8.

Audio locales, as Paperwing's language switcher: a film keeps its picture and gets a narration per language. `dub`
switches to the other language (the first time, each beat's translation becomes its line), records a One-Take session
of it (TTS and alignment only: no split, no clip or beat length changes), and switches back. A manifest's
`"dub": ["en"]` does the same after the main film and exports `master_en.webm/.mp4`.

The studio web app shows every stage of one or more project folders, with Paperwing's knobs:

```sh
python -m paperwing studio --projects out/                 # http://127.0.0.1:8765
python -m paperwing studio --snapshot site/ --projects out/  # static, read-only copy (works from file://)
```

You can edit story, beat, cast, voice, music and export settings there, and badges mark what the next run will redo.
The export is free. Paid stage runs need `GEMINI_API_KEY` in the server's environment and ask for a spend cap;
without a key, the page shows the "Generate assets" command for each manifest.

Hosted mode serves the same app from the `generated-assets` branch on GitHub, with no local folders, so it can run
on Vercel (`api/studio.py`, `vercel.json`; setup in [docs/VERCEL.md](../docs/VERCEL.md)):

```sh
python -m paperwing studio --github                        # read-only without the two variables below
STUDIO_PASSWORD=… GITHUB_TOKEN=… python -m paperwing studio --github
```

An edit is one commit to `generated-assets`. Run, Export and Dry run start the "Generate assets" workflow for the
folder's manifest (`max_images` 12) after showing its estimate and the budget left, and the drawer follows the
Actions run. Clip frames are the clips themselves, paused in the browser. ARCHITECTURE.md §8 has the details.
