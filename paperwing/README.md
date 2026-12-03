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
| Stage components' handlers (One-Take with auto-split, cast sheets, keyframes, clips, mood cues) | `studio.py` |
| `src/utils/cinemaEngine.ts` (Export Story Film)           | `cinema.py`, drawn with `canvas.py` (Skia), audio automation in `audio_param.py`, fonts in `fonts.py` |

Media are files under the project folder rather than data URLs; `project.json` keeps Paperwing's `StoryProject` fields.
The export draws frames at exact 1/30 s steps instead of wall-clock time and mixes the Web Audio graph offline; it
writes WebM (VP9 4.5 Mbps + Opus) as Paperwing does, plus an H.264 MP4.

```sh
python -m paperwing new out/jingwei --pilot pilot-jingwei
GEMINI_API_KEY=... python -m paperwing run out/jingwei --budget 9      # resumable
python -m paperwing export out/jingwei --webm jingwei.webm --mp4 jingwei.mp4
```

In GitHub Actions, run "Generate assets" with a manifest from `runs/` (`"kind": "paperwing"`). Tests:
`python -m pytest tests/test_paperwing.py` (offline, against a stand-in for the Gemini API in `tests/paperwing_fake.py`).

Parity with Paperwing itself: `python paperwing/parity/compare.py --paperwing <checkout> --project <finished project>`
runs Paperwing's own TypeScript server functions and this port side by side on the same inputs and compares every HTTP
request they send (URL, body, key headers). All 14 request types match exactly.

Auto Produce has Paperwing's two modes: `"smart-complete"` (default; keeps what is done and a pilot's own storyboard)
and `"fresh-rebuild"` (re-runs the Director on the manuscript, even for a pilot, and remakes everything). Give a
manifest `"mode": "fresh-rebuild"`; a resumed run of it continues without remaking what the first run made.

The studio web app shows every stage of one or more project folders, with Paperwing's knobs:

```sh
python -m paperwing studio --projects out/                 # http://127.0.0.1:8765
python -m paperwing studio --snapshot site/ --projects out/  # static, read-only copy (works from file://)
```

You can edit story, beat, cast, voice, music and export settings there, and badges mark what the next run will redo.
The export is free. Paid stage runs need `GEMINI_API_KEY` in the server's environment and ask for a spend cap;
without a key, the page shows the "Generate assets" command for each manifest.
