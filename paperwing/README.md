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
| `src/utils/googleDriveArchive.ts` (`loadProjectFromDrive`, "Load from Drive") | `archive.py` (a manifest's `"archive"`) |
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
default (ARCHITECTURE.md section 4, "Deliberate deviations").

A film is made from a manifest in `runs/` (the story, `budget_usd`, `minutes`): `python -m paperwing make <manifest>
--out <dir> --dry-run` prints the plan and the estimate anywhere; paid runs happen on the Cloud Run job, started by
`.github/workflows/cloud-run.yml` ([docs/CLOUD_RUN.md](../docs/CLOUD_RUN.md)), which saves each film to the bucket
([docs/STORAGE.md](../docs/STORAGE.md)). Tests: `python -m pytest tests/test_paperwing.py` (offline, against a
stand-in for the Gemini API in `tests/paperwing_fake.py`).

Parity with Paperwing itself: `python paperwing/parity/compare.py --paperwing <checkout> --project <finished project>`
runs Paperwing's own TypeScript server functions and this port side by side on the same inputs and compares every HTTP
request they send (URL, body, key headers). All 15 request cases match exactly, also with `--version b6556b2` (the
Nov 30 requests). `parity/archive_check.py --paperwing <checkout> <manifest>` does the same for a whole run that
starts from a Paperwing archive.

A manifest can start from a Paperwing Studio archive, the folder Paperwing's Drive sync writes, instead of a pilot or
a custom story: `"archive": "aistudio/kuafu"` (AI Studio's own 夸父, committed under `runs/`), `"locale": "zh"` and
`"remake": ["keyframes", "clips"]` (what to make again; the rest is reused byte for byte). See
`runs/pw_kuafu_aistudio*.json` and ARCHITECTURE.md section 4.

`"pronunciation": "<text>"` sets Paperwing's Pronunciation Guide for the film's language (e.g. a hint that 夸父 is
Kuā Fù); a re-run then records the narration again, as Paperwing's "Complete Missing Steps" does after the guide
changes, and keeps the pictures and clips.

`review.py` is an automatic review of a finished film, not part of Paperwing. It scores the owner's evaluation
dimensions 1-5 (identity, correctness, coherence, style, engaging, duration, aesthetics, music, narration, story, plus
technical) from free checks (the character sheet flashing into a clip, cuts, a clip that does not open on
its keyframe, the film's length, loudness, silences, frozen pictures) and, unless `--free`, Gemini judges of each clip,
the narration's readings, the story and the whole film. It writes `review.json`;
`python -m paperwing review <dir> [--free] [--beats "3 5"] [--budget 1]`, a manifest's `"review": true` (or `"free"`),
or the workflow's `review` input (`only` reviews a saved film as it is).
`python -m paperwing review <dir> --strips <out>` writes every frame around each major problem the review
found, so its findings can be checked by eye (free). ARCHITECTURE.md section 4.

Auto Produce has Paperwing's two modes: `"smart-complete"` (default; keeps what is done and a pilot's own storyboard)
and `"fresh-rebuild"` (re-runs the Director on the manuscript, even for a pilot, and remakes everything). Give a
manifest `"mode": "fresh-rebuild"`; a resumed run of it continues without remaking what the first run made (but a
`"film"` manifest, like the site's Rebuild From Scratch, rebuilds from scratch on every run).
`run` uses Auto Produce's own steps, which differ from the stage buttons' (they split deeper, never draw a sheet on the
side, clip only keyframed beats, and leave nothing marked "generating" when a run stops); see ARCHITECTURE.md section 4.

Audio locales, as Paperwing's language switcher: a film keeps its picture and gets a narration per language. `dub`
switches to the other language (the first time, each beat's translation becomes its line), records a One-Take session
of it (TTS and alignment only: no split, no clip or beat length changes), and switches back. A manifest's
`"dub": ["en"]` does the same after the main film and exports `master_en.webm/.mp4`.

The site, Paperwing's own React screens over the films in the bucket, is `ui/` (the screens, copied from upstream
unchanged plus `ui/overrides/`) and `webapp/` (their API, served on Vercel by `api/studio.py`;
`python -m paperwing studio` serves it locally). See ARCHITECTURE.md section 4 and
[docs/VERCEL.md](../docs/VERCEL.md).
