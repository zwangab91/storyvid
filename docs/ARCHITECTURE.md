# storyvid: architecture and tech stack

storyvid turns a story (English or Mandarin) into a narrated picture-book video in a hand-painted tissue-paper
collage look. An LLM plans the film as data; local code renders every frame, voices the narration and scores it
(or, optionally, the narration and music come from Gemini TTS and Lyria, generated once per story).
This document covers the stack, how data moves through it, and why it is built this way. Usage is in the
[README](../README.md); the storyboard format is in [STORYBOARD_SPEC.md](STORYBOARD_SPEC.md).

This document describes the pipeline as of the commit it is in. Any commit that changes the stack updates it in
the same commit, so `git log -p docs/ARCHITECTURE.md` shows how the architecture evolved.

---

## 1. Overview

**What it produces:** a 1080p24 H.264 MP4 with AAC audio, an `.srt` subtitle file and a contact sheet. The four pilot
storyboards in `stories/` render to:

| Pilot | Language | Scenes | Story-specific actors | Voice | Length |
|---|---|---|---|---|---|
| The Tortoise and the Hare | en | 12 | 5 | Kokoro `bf_emma` | 1:51 |
| Little Red Riding Hood | en | 15 | 13 | Kokoro `af_heart` | 2:26 |
| 精卫填海 Jingwei Fills the Sea | zh + English subtitles | 12 | 8 | MeloTTS | 1:55 |
| 夸父逐日 Kuafu Chases the Sun | zh + English subtitles | 13 | 8 | MeloTTS | 1:49 |

**Design goals**

- **Continuous, coherent motion:** every frame is rendered from a scene graph. Characters keep the same cut-paper
  pieces across scenes, and nothing is a looped clip or a re-shown still (the hybrid films add one short generated clip
  each, cut in and out of the puppet animation on rendered first and last frames).
- **Editable intermediate:** the storyboard JSON is the single source of truth. A person or a model can edit it and
  re-render without touching code.
- **Local and repeatable:** after the storyboard is written, rendering, speech and music run offline on CPU. The same
  JSON and seeds give the same video.
- **Bilingual:** native-language narration, with sentence-aligned English subtitles for Chinese stories.

---

## 2. Tech stack at a glance

| Layer | Technology | Code |
|---|---|---|
| Language and runtime | Python 3.10+, CLI entry points (`python -m storyvid.pipeline`, `python -m storyvid.storyboard`) | `storyvid/` |
| Planning (story to storyboard) | Claude, through the `claude -p` CLI (Claude subscription) or the Anthropic API (`anthropic` SDK, default `claude-sonnet-5-5`) | `storyboard.py` |
| Storyboard format | JSON scene graph: paints, actors made of parts, rigs, scenes, items, animations, camera | `docs/STORYBOARD_SPEC.md` |
| Paper textures | NumPy noise fields (fBm, anisotropic streaks, warps) shaped by colour recipes; OpenCV resizing and blurs | `paper.py` |
| Shapes and cut edges | Polygon primitives (ellipse, rect, star, blob, cloud, stroke, wave band, Catmull-Rom splines) and edge roughening | `geometry.py` |
| Rasterising and compositing | OpenCV `warpAffine` on premultiplied float32 RGBA sprites with mip chains; Pillow for title and caption text | `render.py` |
| Animation | Easing curves; item and part animations timed as fractions of the scene; rigs; camera zoom, pan and shake | `anim.py`, `render.py` |
| Reusable props | Scenery, sky, plants, water, and a `person` paper-doll template | `library.py` |
| English speech | Kokoro-82M v1.0, 8-bit quantised ONNX, via `kokoro-onnx` (US and UK voices) | `audio.py` |
| Mandarin speech | MeloTTS zh (VITS) via `sherpa-onnx` | `audio.py` |
| Music | Procedural synthesis in NumPy/SciPy: music box or Karplus-Strong plucked zither over a pentatonic motif, pads and a synthetic room reverb | `audio.py` |
| Generated narration (optional) | Gemini 3.8 Flash-Lite TTS over REST, voice Kore with a written storyteller direction, one request per scene; captions timed from the pauses | `soundtrack.py`, `audio.py` |
| Generated music (optional) | Lyria 3 Clip (30 s, 44.1 kHz stereo MP3) through the Gemini Interactions API; looped at a searched loop point with crossfades | `soundtrack.py`, `audio.py` |
| Audio processing | SciPy (`resample_poly`, `fftconvolve`), `soundfile`; side-chain ducking (procedural bed) or per-scene ducking (generated music); stereo mix; ffmpeg `loudnorm` (-16 LUFS, -1.5 dBTP) | `audio.py`, `pipeline.py` |
| Video encoding | ffmpeg: libx264 (`veryfast`, CRF 17, yuv420p) per segment, concat demuxer, AAC 192 kbps, `+faststart` | `pipeline.py` |
| Parallelism | `concurrent.futures.ProcessPoolExecutor`, one worker and one ffmpeg pipe per CPU core | `pipeline.py` |
| Caching | On-disk `.cache/` (textures as float16 `.npy`, TTS per sentence as WAV), in-memory sprite cache per worker | `paper.py`, `audio.py`, `render.py` |
| Model download | `scripts/fetch_models.py`: about 170 MB of voice models from npm-registry packages, checked by size and checksum | `scripts/` |
| Fonts | Fredoka (titles) and Andika (captions), SIL OFL, bundled; system Noto CJK / PingFang / Songti for Chinese | `assets/fonts/` |
| Hybrid prototype | Image-model art (from Paperwing Studio) cut into rigged `"shape": "image"` parts; OpenCV GrabCut and keying | `hybrid/` |
| Asset generation | Gemini image API (`gemini-nano-banana-2.1`) over REST with `requests`, run in GitHub Actions: asset manifests, reference images for consistency, content-keyed cache, per-run image cap, spend log; audio manifests (narration, music) go through the same workflow | `assets.py`, `soundtrack.py`, `.github/workflows/assets.yml` |
| Cut-out keying | OpenCV: board colour from the image border, CIE Lab distance with a soft ramp, hole filling, connected pieces to RGBA crops plus a cuttability report | `cutout.py` |
| Rigging and actor swap | NumPy/OpenCV: joints found as the straight cut across a limb's long axis, limbs placed joint-to-attach-point, figures fitted to the replaced actor's footprint; rigs adopted by part name; a cast file maps a storyboard's actors to generated art | `rig.py`, `hybrid/cast/` |

External requirements: `ffmpeg` on `PATH`. Storyboard generation also needs the `claude` CLI or `ANTHROPIC_API_KEY`;
rendering an existing storyboard does not.

---

## 3. System diagram

Solid boxes are the core, all-code path; the two generation steps on the right are optional (section 7) and run in
GitHub Actions, the only place with access to Google's APIs.

```text
 story text
     │
 ┌───▼──────────── Stage 1: plan (Claude) ──────────────────────────────┐
 │ prompt = spec + example storyboard + story ──► Claude ──► storyboard  │
 │      ▲                                                     │          │
 │      └── errors / contact sheet ◄── validate: build, render,◄┘        │
 │                                     count characters, critique         │
 └───────────────────────────────┬──────────────────────────────────────┘
                                 │ storyboard.json
                                 │                      ┌── GitHub Actions: "Generate assets" ───────┐
 ┌───────────────────────────────▼───────────────────┐  │ asset manifest ─► Nano Banana 2.1 images    │
 │ Optional: swap in generated art (rig.py)          │◄─┤   (characters, parts sheets, props, strips,  │
 │ cut pieces off the board, find joints, rig,       │  │    backdrops) ─► cut-out report             │
 │ fit to the storyboard's actors, swap backgrounds  │  │                                             │
 └───────────────────────────────┬───────────────────┘  │ audio manifest ─► Gemini TTS (Kore), one    │
                                 │ (hybrid) storyboard  │   clip per scene + Lyria 3 Clip music       │
 ┌───────────────────────────────▼───────────────────┐  │ outputs ─► generated-assets branch          │
 │ Stage 2: timeline + audio (local)                 │◄─┤                                             │
 │ narration: generated clips, or Kokoro / MeloTTS   │  └─────────────────────────────────────────────┘
 │ ─► scene durations; captions on sentence and      │
 │ comma pauses; music: generated loop or procedural │
 │ bed, ducked under the voice ─► stereo mix         │
 └───────────────────────────────┬───────────────────┘
                                 │ timed scenes
 ┌───────────────────────────────▼───────────────────┐
 │ Stage 3: render (local, CPU, N processes)         │
 │ paints ─► textures; parts or image pieces ─►      │
 │ shadowed sprites; per frame: camera ─► items ─►   │
 │ rigs ─► blit onto paper ─► captions; worker k     │
 │ streams its frames into its own x264 segment      │
 └───────────────────────────────┬───────────────────┘
                                 │ segments + mix
 ┌───────────────────────────────▼───────────────────┐
 │ Stage 4: assemble (ffmpeg)                        │
 │ concat ─► mux audio + loudnorm ─► .mp4, .srt      │
 └───────────────────────────────────────────────────┘
```

---

## 4. Pipeline stages in detail

### Stage 1: storyboard (`storyboard.py`)

- The prompt contains the full storyboard spec, one complete pilot storyboard as an example, and the story. Claude
  returns a scene list (10-14 scenes by default) with narration (plus `subtitle_en` for Chinese), story-specific
  paints, actors built from cut-paper parts, rigs, animations and camera moves.
- **Validation renders the draft.** Every scene is built and rendered at 384×216 at three moments. Exceptions (an
  unknown paint, a missing rig or part, bad geometry), narration/subtitle sentence-count mismatches and more copies
  of a character on screen than the story has go back to
  Claude for up to 3 repair rounds.
- **Never more of a character than the story has.** Every story actor declares who it depicts (`"character"`: an id
  shared by pose variants, or `false` for scenery and props) and how many the story has (`"count"`: 1 by default, a
  number such as the three pigs, or `"many"` for a herd or flock). An undeclared actor is a validation error, so
  identity and number are decided when the storyboard is written rather than guessed. Each item that depicts a
  character is then rendered on its own at 48 moments, on black and on white; the difference is its coverage, with
  camera, paths and hidden parts included. A copy counts while its own animation state has it at least 60% opaque and
  it shows on at least 20 pixels of the 384×216 frame; any moment with more copies than the count is a problem (for an
  individual, two). A dissolve passes (the two never both reach 60%), copies that take turns pass, and an item marked
  `"duplicate"` (a reflection) is left out. Cases are in `tests/test_duplicate_characters.py`. Left as is, because
  they fail safe (a repair round, never a doubled character): a copy completely hidden behind scenery still counts.
  A double shorter than one sample (about 2% of a scene) can slip through.
- **Optional visual critique** (`--critique N`; the `make` command defaults to 1): the contact sheet image is shown to
  Claude, which returns a revised storyboard. A revision is kept only if it still validates.
- Backends: `claude-cli` (the `claude` CLI in print mode) is picked when installed; otherwise the Anthropic API.

### Stage 2: timeline and audio (`audio.py`, `pipeline.py`)

- Narration is split into sentences and each sentence is synthesised separately at 44.1 kHz, cached by a hash of
  text, language, voice and speed. Sentence boundaries give exact caption timing.
- **The narration drives timing.** Scene duration = 0.75 s lead-in + narration + optional hold + 0.95 s tail, with a
  minimum of 3.2 s (4.5 s for the title card, 4.0 s for the end card). Consecutive scenes overlap by a 0.6 s
  cross-dissolve.
- Captions: each sentence is cut into chunks (at most 64 characters in English, 24 in Chinese) whose screen time is
  proportional to their length. For Chinese stories the matching English sentence stays on screen under every
  chunk of its sentence. Consecutive captions hard-cut; a run of captions fades in and out.
- Music: a procedural bed (music box for Western tales, plucked zither for Chinese ones) whose level is set by
  `music.db` (default -21), ducked by a further 7 dB while the voice is speaking (fast attack, slow release). The final mix is loudness-normalised by
  ffmpeg to -16 LUFS integrated, -1.5 dBTP.
- **Generated soundtrack (optional).** When the storyboard names a `soundtrack` folder (made by `soundtrack.py`, see
  section 7), each scene is voiced by its Gemini clip instead: one clip reads the whole scene, so the model plans the
  phrasing across sentences. Sentence spans for the captions come from the pauses: each boundary expected from the
  sentences' share of characters is snapped, in order, to a nearby pause, preferring long ones (a dynamic programme);
  caption chunks within a long sentence are placed on its comma pauses the same way.
  Generated music is a 30-second clip that usually fades out at its end, so it is left at the point before the fade
  whose last two seconds sound most like its first two (spectral similarity and level), and looped with equal-power
  crossfades. It is mixed in stereo at Paperwing Studio's balance: the voice at full level, the music at 0.28 of its
  own level, times 0.45 through every narrated scene (whole scenes, so it does not pump in the pauses), scaled by the
  gain that levelling applied to the voice.

### Stage 3: collage renderer (`paper.py`, `geometry.py`, `render.py`, `anim.py`)

- **Design space:** 1920×1080 units, y down. Output resolution scales from it (`--height 720` for drafts).
- **Paints to textures:** each paint is a recipe of a few colours and a brush technique (streaks, swirl, dabs,
  cells, speckle, stripes, dots, sponge, flat). Textures are float RGB squares (1024², or 2048² for large sprites),
  deterministic per recipe and seed, and cached in memory and on disk.
- **Parts to sprites:** a part's shape becomes a polygon, its edge is roughened by cut style (`clean`, `cut`,
  `torn`), the texture is mapped inside it, and a soft shadow is baked in (strength 0.2, offset (4, 5), blur 3.5).
  The result is a premultiplied RGBA sprite rasterised at a scale quantised to steps of 2^(1/4), with a mip chain
  for strong zoom-outs. `"shape": "image"` parts load an RGBA image instead of painting a texture.
- **Frames:** for each frame the renderer computes the camera matrix (eased zoom and centre, optional shake), then
  for each item its transform from its animations. Animation times are fractions of the scene, so a storyboard
  stays valid at any narration length. Each part gets a local transform about its pivot from the item's rigs and
  part animations and is chained through its parent parts. Sprites are composited onto the paper background with
  one `warpAffine` per part.
- **Transitions and text:** cross-dissolves use a smoothstep blend of the two scenes' frames; captions and titles
  are Pillow-rendered sprites composited the same way.

### Stage 4: assembly (`pipeline.py`)

- The frame range is split into one contiguous block per worker (CPU count by default). Each worker builds its own
  renderer and streams raw RGB frames into its own ffmpeg/x264 process, so no frames touch disk.
- If a worker dies (for example out of memory), the remaining segments are re-rendered one at a time.
- Segments are joined with the concat demuxer (no re-encode), then the audio is muxed and loudness-normalised.
  Outputs: `<name>.mp4`, `<name>.srt`, `<name>.contact.jpg`.

---

## 5. Data model

- **Storyboard JSON** (see the [spec](STORYBOARD_SPEC.md)): `title`, `language`, `voice`, `speed`, `music`, `paints`,
  `actors`, `scenes`, optional `title_scene` / `end_scene` art, and `title_card` / `end_card` switches.
- **Actor:** a named list of parts, each with an optional `id`, `pivot` and `parent`, plus named `rigs` (lists of
  part animations such as a walk cycle or a wing flap). Story-specific actors live in the storyboard; reusable props
  live in `library.py`.
- **Scene (runtime):** the storyboard scene plus derived fields: `_start`, `_dur` and `_nar_start` (timeline),
  `_spans` (sentence timings), `_captions`, and `_items` (expanded items).
- **Sprite:** premultiplied float32 RGBA, its origin offset, its raster scale and lazily built mips. Sprites are
  keyed by (actor, part, raster scale, seed).

---

## 6. Key design decisions and trade-offs

### Decision 1: the LLM writes a scene graph; code paints the pixels
- **Chosen:** Claude outputs a storyboard of cut-paper parts, rigs and animation; a deterministic renderer draws
  every frame.
- **Why:** continuity comes by construction. The same sprites represent a character in every scene, motion is
  continuous at 24 fps, and the result is editable JSON at near-zero cost per frame.
- **Trade-off:** the look is limited to what the procedural paints and shapes can express. It is flatter and simpler
  than image-model art. The hybrid direction (Section 7) addresses this.

### Decision 2: narration-driven timing with relative animation times
- **Chosen:** scene length comes from the synthesised voice; animation and camera times are fractions of a scene.
- **Why:** changing voice, speed or wording never breaks choreography, and captions line up with speech exactly.

### Decision 3: validate by rendering, not just by schema
- **Chosen:** each storyboard draft is built and rendered at low resolution, and errors are returned to the model;
  optionally the model also critiques a contact sheet.
- **Why:** most LLM mistakes (a rig referencing a missing part, an unknown paint, broken geometry) only surface when
  the scene is built. Feeding real errors back fixes them in a round or two.

### Decision 4: local, offline rendering and speech on CPU
- **Chosen:** ONNX TTS models, procedural music and a NumPy/OpenCV renderer, with no GPU and no API calls after the
  storyboard.
- **Why:** runs on a laptop, costs nothing per render, and is reproducible. Sprite caching keeps a 1080p frame at
  roughly 0.05-0.1 s on one core, and frames are rendered in parallel across cores.
- **Trade-off:** voice quality and music are good but not studio-grade, and the Mandarin voice supports only a small
  set of pause punctuation (others are mapped to commas).

### Decision 5: parallel segments piped straight into x264
- **Chosen:** contiguous frame blocks per process, each piping raw frames into its own encoder, then a lossless
  concat.
- **Why:** no intermediate image files, near-linear speed-up with cores, and memory bounded by evicting sprites of
  scenes that have finished (about two scenes resident per worker).

### Relation to Paperwing Studio
Paperwing Studio (a sibling project) generates one painted keyframe per beat with an image model and plays it with
a 2D cutout drift or a short AI video clip. Its frames are richer, but holding one still per scene makes motion feel
repetitive. storyvid's frames are simpler, but its motion is continuous. The hybrid direction combines the two.
Since 2026-11-30 the films are made with a Python port of Paperwing itself (section 8).

---

## 7. Hybrid direction: generate the pieces, not the frames

An image model paints each character and location once, as separate pieces; storyvid cuts them into rigged paper
parts and animates every frame on the narration timeline.

```text
 story ─► [storyboard + asset list: Claude] ─► [asset generation: image model, once per character / layer]   (built)
                                                        │
                                                        ▼
                     [cut + rig: keying, joints, attach points from the planner, joint check]             (built)
                                                        │
                                                        ▼
                     storyboard with "shape": "image" parts ─► Stages 2-4 unchanged                         (ready)
```

| Piece | Status |
|---|---|
| Image parts in the renderer (pivots, parents, rigs, clip/cut masks, baked shadow, camera, caching) | Ready |
| Cutting a finished illustration into parts (`hybrid/extract_layers.py`, `make_layers.py`) | Prototype, hand-tuned to one image |
| Asset-generation stage (`storyvid/assets.py`, the "Generate assets" workflow) | Built; used for the 19 images of 精卫 |
| Generated narration and music (`storyvid/soundtrack.py`, same workflow) | Built; used for 精卫 (13 narration clips and one music clip, about $0.07) |
| Cutting pieces off a plain board (`storyvid/cutout.py`) | Built; tested on synthetic sheets made from real generated pieces |
| Rigging and actor swap (`storyvid/rig.py`, cast files) | Built; joints automatic, attach points from the cast file |
| Storyboard step that writes the asset list and cast file | Not built: for 精卫 both were written by the planner by hand |
| Actions on the narration's words (`on`/`until`, `pose_of` stand-ins, `nudge`) | Built; used in every character scene of the four stories |
| Keyed walk/run/bound/plod/flap cycles paced by travel (`storyvid/gait.py`) | Built; side-view people with knees and elbows, four animals, one bird |
| Generated video clips over part of a scene (`storyvid/videoclip.py`, cast `clips`) | Built; one Omni clip per film, from rendered first and last frames |

First full film: 精卫填海 (115 s, 14 scenes) rendered from `stories/jingwei.json` unchanged, with all 19 actors and
the three backdrops swapped for generated art: 19 images for about $1.14 in total. With the generated soundtrack
(Gemini narration in Paperwing's voice and a Lyria score, about $0.07) the same storyboard runs 3:07, since the
storyteller reads at about 2.4 characters a second against MeloTTS's 4.2.

**Asset stage.** A manifest lists assets (a character, its parts sheet, a pose, a scenery strip), each a prompt plus
optional reference images, usually an earlier asset so the character keeps its look. An asset is identified by a hash
of model, size, aspect, prompt, variant and references; re-running skips assets that already exist, so only new or
edited ones are paid for, and editing an asset regenerates the assets that reference it. A run refuses to start above
a set number of new images, `--dry-run` prints the plan and estimated cost, and `assets.json` logs the tokens and
approximate cost of every call. A reference can be an image from another manifest's run (`@run/file.png`), and an
asset can carry its own style text (backdrops are full-bleed rather than on a board).

**Why GitHub Actions.** The sandbox this pipeline is developed in can reach only package registries and GitHub, not
image APIs. The "Generate assets" workflow (manual trigger, dry run by default) runs on GitHub's runners with the
repository secret `GEMINI_API_KEY`, cuts every image with `cutout.py`, and commits the results to the
`generated-assets` branch so `main` stays small. Standard runners are free for public repositories.

**Rigging and the actor swap.** A storyboard names actors (`jingwei`, `sea`, `sun`, ...) and refers to their parts
and rigs by name. `rig.py` builds a generated-art actor with the same interface, so the storyboard itself does not
change: figures are assembled from a parts sheet (each limb's joint is found automatically as the straight cut that
runs across its long axis at one end; the limb is placed so that joint sits on an attach point of the root piece),
props come from one piece or a keyed region of a props sheet, and strips (sea, ground) are hung at the replaced
actor's layer heights. Each is scaled to the replaced actor's footprint and origin. Its rigs are copied by part name,
entries for parts it lacks are dropped and listed, and the cast file can alias names or replace rig values (painted
wings flap ±20° rather than the procedural ±38°). Scene backgrounds can be swapped for generated backdrops.
`rig.preview` renders each actor at four moments of its rig as the joint check. The cast file holds what the planner
decides by looking at the cut overlays: which piece is which part, attach points, pivots for pieces without a straight
cut, draw order and tuned rig values.

**Soundtrack.** `python -m storyvid.soundtrack plan <storyboard>` writes an audio manifest: one narration request per
voiced scene (title included) with the model, voice and direction Paperwing Studio uses (Gemini 3.8 Flash-Lite TTS,
Kore, "Warm, gentle, expressive ... storyteller with unhurried pacing and poetic wonder"), and one Lyria 3 Clip request
from the storyboard's `music.prompt` plus an instrumental-only suffix. Claude writes that prompt with the storyboard,
choosing instruments for the story's culture and mood as Paperwing's planner does, and validation rejects a storyboard
without one. Lyria 3 Clip has no length setting: every clip is about 30 s whatever the prompt says. The "Generate assets" workflow runs it like an
image manifest (cached by request, capped, cost-logged; narration is billed at about 25 audio tokens a second, $6 per
million through 2026 and $12 from January 2027; Lyria 3 Clip is $0.04 a clip). A cast file's `soundtrack` names the run
folder, and `rig.py` copies it next to the hybrid storyboard. Gemini's WAVs carry a C2PA provenance record in their own
RIFF chunk; copies that count it as audio (AI Studio's log viewer makes such copies) play it as a burst of noise, so
`audio.read_tts_wav` cuts it when present.

**Cut-out.** Pieces are painted on plain cream board. The board colour and noise are measured on the image border;
pixels far enough from it in Lab are paper; enclosed holes are filled because paper is opaque. Each connected piece
becomes an RGBA crop, and the report flags anything that would make cutting a guess: a non-plain board, a piece cut
off by the image edge, or board-coloured paint just inside an outline.

Details and the proof of concept: [hybrid/README.md](../hybrid/README.md).

---

## 8. Paperwing pipeline, ported to Python (`paperwing/`)

Since 2026-11-30 the films are made with a Python port of Paperwing Studio
([zwangab91/paperwing-studio](https://github.com/zwangab91/paperwing-studio), port pinned at `32bc637`). It sends
Gemini exactly the requests Paperwing's own server sends: `paperwing/parity/compare.py` runs Paperwing's TypeScript
server functions (with the real `@google/genai` SDK) and the port side by side on the same inputs and canned replies,
and all 14 request types match byte for byte (URL, JSON body, key headers), as do the beat timings the storyboard
returns.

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
| `manifest.py` | `"kind": "paperwing"` manifests for the "Generate assets" workflow (`paperwing/runs/`) |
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
includes the storyboard, which still has the Director rebuild it once. Story Beats' "Keep cast locked" (`castLocked`) sends the existing cast to the Director, which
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
- Port conveniences, not Paperwing behaviour: the CLI and manifest leave the project in the language its picture was
  made in (they switch back after a dub or export, and a manifest run that stopped mid-dub switches back before the
  main stages), so Auto Produce never sees the dub's lines as changed narration and re-renders clips.

**Deliberate deviations.** Everything above that changes a request or the order of steps matches Paperwing by default.
The differences are:

- The MP4. Paperwing records WebM in the browser and transcodes it on the server (`server.ts:400-470`: libx264
  `veryfast` CRF 19, High@4.0, CFR 30 fps, AAC 192k at 48 kHz). The port encodes the same rendered frames straight
  to H.264 (`slow`, CRF 17, AAC 192k), alongside the WebM; it is a little larger and sharper. The WebM matches
  Paperwing's.
- `--retries` (off by default), and the locale switching back after a CLI or manifest dub, as above.
- `PAPERWING_STAGES` (the workflow's `stages` input; unset by default): a manifest run of only some of Auto Produce's
  stages, for the studio's Make pictures / Make clips. The stages run in Paperwing's order; the music, which Auto
  Produce makes after the clips, is made with the pictures when the studio asks for them. A run with it unset is
  Paperwing's. A story with no storyboard yet (a new custom story's one placeholder beat, `manifest.needs_storyboard`)
  refuses stages without `storyboard` before any call: voicing or drawing the placeholder would make it stop looking
  like one, and the Director would never run.
- `"parallel": N` (a manifest key, 1–8; `PAPERWING_PARALLEL` overrides it, and `--parallel N` on
  `python -m paperwing run` and `python -m storyvid.assets` overrides both; absent, 0 or 1 by default, which is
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
  - The workflow has no input for it; set it in the manifest.

**What Paperwing's own film shows.** Paperwing's Dec 2 夸父 (the Drive archive `shanhaijing/kuafu`) has six beats from a
fresh rebuild: the canonical Kuafu the grounding pass finds (topknot, two snake ear ornaments, a snake on each wrist,
a hemp tunic, a staff) appears in five of them, every visual prompt repeats those anchors, and the clips are 10–11 s.
The port's Nov 30 and Dec 3 runs kept the pilot's five-beat storyboard (Kuafu in three beats, clips of 12–13 s, a
different, ungrounded design). That storyboard, not the image or video requests, is most of the difference in
identity and look between the two films.

**The studio web app (`paperwing/webapp/`).** `python -m paperwing studio --projects <folders>` serves Paperwing's
stage-by-stage view of any project folders on `http://127.0.0.1:8765`. It has the same rail as Paperwing: Story &
Beats, Voiceover, Collage Style, Scene Keyframes, AI Animation, Music Cues and Screening & Mix, plus a Drift check view
and Auto Produce. Each view shows what the stage made (grounding trace, takes with beat boundaries, sheets, keyframes
with the sheets sent, each clip with frames at 0/35/65/97 %, cues, the film with its timeline and spend) next to the
knobs Paperwing exposes, and those knobs can be edited. The rail's story menu lists each story once. When a story
has several folders (`pw_kuafu`, `pw_kuafu_r2`, `pw_kuafu_r3`), a Run menu below it picks the folder, newest
`_rN` first (no suffix counts as r1). A story opens at its newest run.

- `model.py` holds the edit whitelist. Edits are written atomically to `project.json`, with a `.bak` copy, and logged
  in `<project>/studio.json`.
- Each asset gets a badge:
  - **Redo** when Paperwing's own `is_scene_voice_fresh` / `is_scene_video_fresh` fail, so the next run remakes it.
  - **Out of date** when an input was edited after the asset was made. Paperwing keeps such assets until they are
    cleared, and so does the port.
- `jobs.py` runs the free export in the background. With `GEMINI_API_KEY` in the server's environment it also runs
  paid stages through `studio.run(stages, mode)`, behind a spend cap and time limit that the page asks for. Without a
  key, the page shows the "Generate assets" manifests and commands instead.
- `server.py` uses only the standard library. It serves media with Range support, serves files only from inside a
  project folder, and refuses any write that is not same-origin JSON on a loopback Host, so other sites cannot edit or
  spend. It has no authentication, so keep it on 127.0.0.1.
- `--snapshot OUT` (`snapshot.py`) writes a static, read-only copy of the app with the projects' media. It works from
  `file://` and as a web page; films over `--fit-mb` are re-encoded.
- The app changes no request or orchestration: it calls the same stage handlers. Tests are in `tests/test_webapp.py`.

**Hosted mode (Vercel; `hosted.py`, `github.py`, `api/studio.py`, `vercel.json`; setup in `docs/VERCEL.md`).** The same
page and the same payloads, built by the same `model.py` code. Folder storage is an interface: `model.ProjectFolder`
has a local `Folder` (a directory) and a `github.GitHubFolder` (a folder on `generated-assets` at one commit).

- **Reads.**
  - The function lists folders from the branch's recursive git tree (one API call, cached by the tree's sha).
  - It reads `project.json`, `studio.json` and `spend.json` from raw.githubusercontent.com at that commit, cached by
    blob sha, so they cost no API calls.
  - A file's "mtime" is the date of the last commit that changed it, from the folder's commit history. If that history
    cannot be read, times are unknown: the time-based badges are left off and the page says so. Paperwing's own
    freshness rules and the edit log still apply.
  - Media URLs name the commit:
    - images and audio come from raw.githubusercontent.com (correct types, CORS, ranges);
    - videos up to 20 MB come from cdn.jsdelivr.net, because raw serves video as `application/octet-stream`, which
      Safari may refuse;
    - larger films come through the function's `/api/media` range proxy, in pieces under Vercel's 4.5 MB response
      limit;
    - Paperwing's bundled pilot art comes from the code branch.
- **Frames.** There is no ffmpeg in the function. The page shows each clip at 0/35/65/97 % as a paused `<video>`,
  loaded when it scrolls into view. The lightbox shows the clip at that point, with controls.
- **Edits.** A PATCH or clear is one commit through the Git data API: a tree with `project.json`, `project.json.bak`
  (the version it replaces) and `studio.json`, committed on the commit it was read from. The branch then moves without
  force. If the branch moved meanwhile, the edit is read again, applied again and committed once more; a second clash
  is a 409. Edits to a folder wait while a non-dry run of its manifest is queued or running, because the workflow's
  save step (`rsync --delete`) replaces the folder. Those runs are asked for by status (`GitHub.active_runs`:
  in progress, queued, waiting, pending, requested; conditional requests), not picked from the newest page of runs,
  so a 3-hour film run is found however many dry runs and experiments started after it.
- **Runs.**
  - "Run", "Export" and "Dry run" dispatch `assets.yml`. The inputs are the manifest that writes the folder,
    `max_images=12`, and `dry_run` false or true. Each is dispatched only after a dialog shows:
    - the folder's missing-asset estimate (`jobs.estimate_run`);
    - the figure `manifest.estimate` prints;
    - the manifest's budget minus `spend.json`.
  - A job is the Actions run. The app finds it from the dispatch reply, or else from its title: the workflow's
    `run-name` is `Generate assets: <manifest>[ (dry run)]`. The app polls the runs API and shows the run's steps,
    then the `[paperwing]` lines of its log, with a link to the run.
  - The manifest, not the page, decides the run's mode and stages. Like every Auto Produce run, it resets image quality
    to High and clip length to Auto.
- **Access.**
  - `STUDIO_PASSWORD` unlocks edits and runs; without it the app is read-only. `STUDIO_VIEW_PASSWORD` (optional) is
    a second sign-in that only views. Once either is set, every page (`middleware.ts`) and every API call needs a
    sign-in, or for a GET the read token; with neither set (a local preview) everything is open. The API checks this
    itself (`HostedApp.can_read`), for `POST /api/ui/load` and `/api/ui/plan` too, which answer whole films.
  - A POST or PATCH body is always read, even when the answer comes first (a refusal, a 404), so a kept-alive
    connection never parses it as the next request.
  - A sign-in sets an HMAC-signed cookie (role and expiry). It is HttpOnly, Secure and SameSite=Strict, lasts 14 days,
    and its key includes the passwords and `STUDIO_SESSION_SECRET`.
  - Passwords are compared in constant time. After 5 failed sign-ins a client waits 15 minutes; an instance also stops
    taking sign-ins after 30 failures in 15 minutes.
  - Writes must be JSON with an `Origin` naming the host, as in the local server.
  - `GITHUB_TOKEN` is a fine-grained token for this repository only, with Contents and Actions read/write.
    If GitHub refuses it (expired or revoked), the client stops sending it and reads without it, so the app stays
    viewable and turns edits and runs off. GitHub's token-expiration header reaches the page, which warns from 14
    days before the token expires.
- **Packaging.**
  - `api/requirements.txt` holds only `requests`. It is the nearest dependency file to the function, so the root
    `requirements.txt` (numpy, skia, opencv, the TTS engines) never reaches the bundle.
  - The function's import path needs none of them: `measure.py` imports numpy inside the one function that decodes
    audio, and `model.py` falls back to its own copies of cinema's duration rules when skia is missing.
  - Vercel builds and serves the pages itself (`scripts/build_site.sh`, run by `vercel.json`), behind the sign-in
    gate (`middleware.ts`, below): Paperwing's screens (below) at `/paperwing/`, which `/`, the retired studio's
    `/studio/` and `/classic/` open (temporary redirects). This app's earlier page, `paperwing/webapp/static`, is no
    longer on the site (the owner's choice, Dec 2026): it is the local web app (`python -m paperwing studio
    --projects`). Its API (`/api/state`, `/api/projects/*`) stays, for `python -m paperwing.store --studio`.
    `/api/*` goes to the function. `paperwing/ui/**` (with its `node_modules`) is left out of the function's bundle.
- **Trying it locally.** `python -m paperwing studio --github` serves the hosted app locally, laid out as on Vercel
  (Paperwing's screens at `/paperwing/`, which `/` and `/classic/` open, once `paperwing/ui` is built, else the
  classic page at `/`), with the headers from `vercel.json`.
- **Tests.** `tests/test_webapp_hosted.py` runs offline against a fake GitHub (a `requests` session stand-in). It
  covers the folder list and reads, the media URL rules, staleness from commit history, edit commits and the conflict
  retry, the edit lock, dispatch and run status, sign-in and the rate limit, view-only mode, the media proxy, the
  projects for Paperwing's screens and their read-only refusals, and the page layout. It also checks that the function
  imports with the heavy packages blocked, and the `vercel.json` layout.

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
    run makes them after its save (`python -m paperwing.store previews <ref>`, a warning if it fails); the workflow's
    `make-previews` task makes them for films already in the bucket. `hosted.py` (`preview_of`) adds them to each MP4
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
    with the version; MP4 first, with its size); `index.css` gains `@source` lines for `overrides/` and `plugin.ts`
    so Tailwind generates the classes they bring.
- **The stories** (`webapp/paperwing_ui.py`, `GET /api/ui/projects`): Paperwing's four pilots in its order, each as
  its film's latest version when there is one (matched by project id) or as Paperwing ships it, then the other films,
  newest first; a film with unsaved changes comes as its draft. Media references become signed links (pilot art:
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
    "generating" or "error" status and message (generation is off on the hosted site until Milestone 2, so every
    Generate fails; the buttons stay) and a film rendered in the browser (`exportedRenders`) are shown but saved as
    the version had them, so they make no draft.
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
    experiment when they started from one (a `/goal` session's explorations side by side); each with its verdict, note,
    versions and spend, Open read-only and **Promote** (`POST /api/projects/exp~<id>/promote`). Once the film already
    has what the experiment holds (`promoted`: a version it was promoted as, with only verdicts or notes recorded on
    the experiment since; `Store.already_promoted`), the row says Promoted instead, and `Store.promote` refuses a
    second copy (409, also from the classic page and `store promote`): going back to it is that version's Continue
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
    film answers 409 until it is unlocked. The store asks the lock itself (`Store.guard`, set by the hosted app to
    `cloud_library.lock_guard`), so Sync, Save Version, Restore, Promote, a take put back, the older API's edit
    (`PATCH`), clear, restore and verdict, and the retakes cleared before a studio run are all refused; if the lock
    cannot be read the save is refused too (503, nothing saved) and Browse shows the film as locked. Pipeline runs save
    with their own store and still save versions; **Load** (`POST /api/ui/load`): the story opens as that film.
  - **Sign-in** (`overrides/googleAuth.ts`): signed in with the studio password, the panel and Library show as
    connected; with the view password, Paperwing's sign-in button ("Sign in to the studio") signs out and goes back to
    the password page.
- Paperwing's paid calls (`POST /api/pipeline/*`), archive and export calls still answer 403 here; running them from
  the site under each film's budget is the next step (Paperwing's server API on Vercel through the Python port).
- `npm run dev` in `paperwing/ui` serves the screens with Vite, proxying `/api` to `PAPERWING_API` (default
  `http://127.0.0.1:8765`). Tests: `tests/test_cloud_library.py` (Browse, History and Restore, Lock, Sync's plan, a
  version, a copy into a new folder, Load) and `tests/test_paperwing_ui.py` (the library order, the draft and Save Version,
  Discard, Continue from, a stale draft, two windows, refusals, versions, branches and promotions, a pilot's first
  change) over the fake bucket.

**The sign-in gate (`middleware.ts`).** Vercel Routing Middleware in front of every page and file except `/api/`
(which checks the same itself): a request passes with the studio's session cookie (`pw_studio`, for the view or the
edit password, checked exactly as `hosted.Auth` signs it) or, for a GET, the read token Claude Code sessions send;
otherwise a page request gets a sign-in form (401) that posts to `/api/login` and reloads, anything else a plain 401.
With neither password set (a local preview) it lets everything through. Plain TypeScript with no imports;
`tests/test_middleware.py` runs it under Node against cookies made by the Python code.

**Outputs in object storage (`docs/STORAGE.md`).** The `generated-assets` branch does not scale and is public.
Paperwing outputs now go to a private Google Cloud Storage bucket (`films/` kept forever, `experiments/` for pipeline
iterations, every save a version), saved automatically as each file is paid for. `paperwing/store.json` names the
bucket (`gen-lang-client-0687362599-paperwing` in the "Paperwing Animation Production" project, us-east1; written from
`scripts/setup_storage.sh`'s output on 2026-12-06), and the Vercel project sets `STUDIO_STORE=gcs` (docs/VERCEL.md).
Hybrid manifests still save to `generated-assets`, which keeps the films made before the switch.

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
  newest, keeping the latest ledger. Tests: `tests/test_store.py` with `tests/gcs_fake.py`.
- The workflow (`assets.yml`), for paperwing manifests once `store.json` exists: loads the film's latest version
  (a film still only on `generated-assets` is first saved from it: `scripts/branch_film.sh` checks out that one folder
  with its history, and `store import` saves and verifies it byte for byte), or carries on from the checkpoint of a
  run that died before saving (`store resume`), runs `store watch` beside the pipeline so each paid file is uploaded
  once it stops changing, and ends with `store push` (renders included), also when the run fails or is cancelled:
  one version per run. Inputs: `area: experiments` (with `experiment`, `from`, `note`) saves a pipeline iteration
  under `experiments/<id>` starting from the film's latest version, reusing its files (`from: new` starts it from
  scratch, unlinked; `from: new:films/<id>[@N]` starts it from scratch as a branch of that version: its first save
  records the version as its parent without carrying any of its files, `store.link_only`, so the film's versions page
  shows it); `task: import-films` /
  `verify-films` copy and check films from the branch. Experiment runs are titled `... (experiment <id>)` and do not
  lock the film. Hybrid manifests keep using the branch.
- The hosted studio with `STUDIO_STORE=gcs` (`webapp/bucket.py`): `BucketFolder` is a `ProjectFolder` over a film's
  latest version; media are signed links (signed in parallel, cached); an edit is the next version, retried once if
  someone saved first; the gallery of Paperwing's screens shows official films only; `history`, `restore`, `promote`
  and `mark` endpoints. The function's identity is the Vercel OIDC token of each request; edits need only the
  password, runs still need `GITHUB_TOKEN`. Before it saves a version (Save Version, Sync, an edit, a restore, a
  promotion) the app asks whether a run of the film is queued or going, since the run's own save would go on top
  (`run_before_save`): it asks GitHub when it has a `GITHUB_TOKEN` GitHub has not refused (and answers 503 if GitHub
  does not answer); without one it asks the bucket, where a run's open checkpoint on the latest version written within
  the workflow's 3-hour limit holds the save (a run in its first minutes, before any paid file, is not seen that way). The classic page (no longer on the site) gained a **Versions & History** tool: every version of
  the film (who saved it, what changed, its cost), Restore on any earlier one, and for an experiment its verdict
  (pass / unsure / fail), a note and "Promote to <film>". Experiments are listed after the films in the story list.
  `GET /api/projects/<key>/record` answers a version with a signed link per file; `STUDIO_READ_TOKEN`, sent as a
  bearer token on a GET, reads without signing in. `store.StudioReader` (`python -m paperwing.store --studio <url>`)
  uses them to pull and verify films on a machine with no Google Cloud identity, such as a Claude Code session.
  Tests: `tests/test_webapp_bucket.py`.

**The studio (`paperwing/ui/studio`; retired on 2026-12-06: `/studio/` opens Paperwing's screens, and the site no
longer builds it; `npm run build:studio` / `dev:studio` still do; owner's guide: docs/STUDIO.md).** One app for the whole
film, built on Paperwing's components and the API below: a **Library** of films (cover, the six-step track, what
waits for the owner, spend against budget, Golden Master, experiments under their film), and a page per film with
the track (Story, Make pictures, Watch with stills, Make clips, Approve takes, Publish), a **Run…** dialog and four
tabs.

- **Scenes** is the studio's own screen: a scene board with each scene's status (approved, waiting, retake, out of
  date, not made yet, failed) and a scene panel with the words and narration, the clip's takes (tabs, side by side,
  use an earlier take), the classic page's frame strip (the keyframe, then the clip at 0 / 35 / 65 / 97 %, seeked in
  the browser), approve / retake with notes pinned to points of the clip, the keyframe's takes, the cast sheets and
  the scene's editable words and prompts.
- **Screening** and **Story & cast** are Paperwing's own components (`StageScreeningRoom`, `StageStoryBeats`,
  `StageStyleBible`) over the film's project with media as signed links (`studio/paperwing.ts`). Their
  `onUpdateProject` edits are diffed against the server's knobs (`payload.knobs`: the project, scene, character and
  cue fields the studio may edit) and saved a moment after the last keystroke as one PATCH, i.e. one version; other
  changes (new scenes, a new cast) are not saved and the page says so.
- **Versions**: the film's history with Restore and Publish, the Golden Master with its downloads, and the
  experiments with their verdict, note and Promote.
- **Run…** plans the three run kinds in parallel and shows each estimate, the marked retakes, spend, budget and what
  is left before one Start (`POST .../run {"kind", "studio": true}`); the page then follows the run.
- Built by `paperwing/ui/vite.studio.config.ts` (root `studio/`, base `/studio/`, output `dist/studio`) with the same
  plugin as Paperwing's screens, plus one swap: `overrides/apiClient.studio.ts` re-exports upstream's API client with
  its paid calls rejecting with a message that points to Run, so Paperwing's paid buttons never spend from the
  browser. Routes are in the URL hash (`#/film/<key>/<tab>/<scene>`). `npm run dev:studio` serves it with Vite,
  proxying `/api` to `PAPERWING_API`.

**Reviews, takes and the Golden Master (`webapp/review.py`; for the studio at `/studio/`).** The studio puts a
studio's reviews around Paperwing's pipeline without changing it. All of it is for films in the bucket, and it only
ever adds objects.

- A **take** is one rendered keyframe or clip of a scene, named by its content (the first 12 hex digits of its
  sha256), so a re-render under the same file name is a new take. `review.Takes` finds a film's takes in its versions
  (each version's file map and project.json), cached per latest version. `GET /api/projects/<key>/takes` lists them
  per scene with signed links and what each was made from (the motion or visual prompt at the time).
  `POST .../take {scene, kind, take[, approve]}` puts an earlier take back in the film as a new version: the scene's
  fields as they were with it, and its object in the file map (as `<stem>.take-<id8><ext>` when the scene's file name
  now holds another take), logged as a `take:clip` / `take:keyframe` edit.
- A **review** is the studio's verdict on one take: `approved` or `retake`, a note, and notes pinned to points of the
  clip (0–1). `POST .../review` adds `<area>/<film>/reviews/<time>-<random>.json`, with the review in its object
  metadata as well, so one listing reads them all (a review too long for 8 KiB of metadata is read from its body). The
  newest review of a take counts. Reviews are not part of a version, so a run in progress cannot overwrite them and
  approving makes no versions. The film payload carries `review` (each scene's current takes, every review, counts of
  scenes waiting / marked for a retake / approved / missing, and the pending retakes). Once a film has clips, a scene
  without one is "missing" rather than waiting: the next run makes it.
- A **retake** is a mark. The studio's Run (`POST .../run {"studio": true}`) first clears the marked keyframes and
  clips as a new version (`clear_asset`, edits flagged `retake`), so the pipeline makes them again; a keyframe retake
  takes its clip with it. `POST .../plan` estimates on a copy with the marks applied. The classic page's Run and
  Export leave the marks alone.
- The **Golden Master** is the version people get (Paperwing's word for its Drive lock). `POST .../publish
  {version, note}` (official films only) copies that version's rendered MP4 and WebM into
  `films/<film>/masters/NNNNNN/` and writes `films/<film>/masters/NNNNNN.json`, both create-only, so a later render
  cannot change what was published. It is refused if the version has no render or a later render replaced it (render
  objects hold the latest render only); the copies name the generation the version recorded. A publish that stopped
  after its copies leaves `masters/NNNNNN/` without a record: the next publish uses a copy there only if it holds the
  same bytes (md5 and size), otherwise it skips the number. The record carries a publish id, so a write whose reply
  was lost is not published again under the next number. `GET .../masters` lists them; the payload's `master` is the newest, with links.
- `GET /api/library`: every film and experiment with its stages, spend, budget (from its manifest), review counts,
  Golden Master and any run in progress.
- **Run kinds.** The studio's runs are Make pictures (Paperwing's storyboard, voices, cast sheets and keyframes, plus
  the music, so the review before the clips has it), Make clips (the clips; the film is rendered when every scene has
  one) and All the way (Auto Produce as it is). `POST .../plan|run {"kind": "pictures"|"clips"|"all"}` sends the
  stages as the workflow's `stages` input; `manifest.run` reads it as `PAPERWING_STAGES` and runs only those of
  `studio.run`'s stages, in Paperwing's order. Unset (the default, and "all"), a run is exactly Paperwing's.
- Tests: `tests/test_webapp_bucket.py` (takes, reviews, retakes, Golden Master, library, run kinds),
  `tests/test_paperwing_locales.py` (a pictures-then-clips manifest run), `tests/test_paperwing.py`.

**Running it.** Paid stages run in GitHub Actions or on Cloud Run (the sandbox cannot reach Gemini): the
"Generate assets" workflow with a manifest from `paperwing/runs/`, or the Cloud Run job below with the same manifest. Each manifest has a budget and a time limit (`budget_usd`, `minutes`): a paid
run of a manifest without either, or with one that is not a number above 0, is refused before any call
(`manifest.caps`; a dry run only warns). A stopped run saves what it has and the next run of the same manifest
continues. An optional `"parallel": N` (1–8, `PAPERWING_PARALLEL` overrides it) runs up to N independent paid steps at
once, sending the same requests (the deviation above); a bad value is refused before any call. The dry run's estimate
(`manifest.estimate`, also the hosted studio's "dry run" figure) prices only what the run would make, by Auto Produce's own tests: what is missing or out of date (everything in a fresh rebuild), each
existing beat's clip at its own target length (`ceil(voice + 0.9 s)` once voiced), for the run's stages; a finished
film estimates $0. A storyboard the run makes is priced as 7 beats (8 or more for a manuscript over ~77 s of speech)
of 11 s clips: the r3 rebuilds came back with 7–8 beats whose clips ran 10–14 s, not the 6–10 s the Director aims at
(estimates for a new folder: $6.7–6.8 for the r3 pilots, actual $4.57–6.77). Different manifests run in parallel (one concurrency group per manifest); the push to `generated-assets`
retries on races and leaves out any file over 95 MB. The workflow also renders the film whenever every beat has a clip,
even when the run stopped on its budget or time limit (the export is free), and then records and exports any `"dub"`
languages the manifest lists. An export that fails does not stop the run or lose anything: the run finishes and saves,
then reports it (an `::error::` annotation per film, a section in the step summary) and `python -m storyvid.assets`
exits 1, so the Generate step fails; the save steps run anyway (`always()`).

**Cloud Run (`docs/CLOUD_RUN.md`).** Paperwing runs move from the workflow to a Cloud Run job, `paperwing-run`, in
the bucket's project. `paperwing/job.py` is the workflow's bucket path as one program (load: checkpoint, else latest
version, else an experiment's start; run `storyvid.assets` with `store.watch` beside it; save one version, then the
preview copy), with two differences: it never reads `generated-assets` (a film with no version in the bucket is
refused unless the run says `NEW=true`), and it refuses to start while another execution is making the same film.
`paperwing/cloudrun.py` checks a run's inputs (the workflow's own checks), starts executions with them as
environment overrides through the Cloud Run Admin API, lists them in the studio's run shape (`id` `cr-<execution>`,
status, target film), and reads their logs from Cloud Logging; its CLI is `python -m paperwing.cloudrun`. The image
(`cloudrun/Dockerfile`, fonts baked in, entrypoint fixed) is built, checked and deployed by
`.github/workflows/cloud-run.yml` (every push to `main` that changes the pipeline; a branch through `assets.yml
task=deploy-cloud-run`), which also copies `GEMINI_API_KEY` into Secret Manager. `assets.yml task=cloud-run` starts
a run from GitHub (how a Claude session starts one). `scripts/setup_cloud_run.sh` is the owner's one-time setup:
service accounts `paperwing-run` (the job: bucket roles, the key) and `paperwing-deploy` (GitHub Actions only), and
for `paperwing-store` (the studio) the right to start this job with overrides and to read Cloud Run and its logs.
The hosted studio sends runs to Cloud Run when its films are in the bucket and `store.json` has a `"cloudRun"`
section (`STUDIO_RUNNER` overrides: `cloud-run` or `github`); before the owner's setup, a refused Cloud Run check
falls back to the bucket's checkpoint, so saving in the studio is never blocked by it. Tests:
`tests/test_cloudrun.py`.

**Measured (2026-11-30, four films).** 精卫 $4.92 (5 beats), 夸父 $4.60 (5), Little Red Riding Hood $5.29 (5; one clip
paid twice), The Tortoise and the Hare $10.55 (12, custom story). Costs are the ledger's estimates from token usage at
list prices; the Omni, hydrogen and flash-lite prices in `genai.PRICES` are estimates (no public price seen), and
their records in `spend.json` say so (`price_is_estimate`). The ledger rewrites `spend.json` whole (a temporary file
moved over the old one), so a run killed mid-write never leaves a torn ledger.

**Known limits.** Omni clips can drift off-model in the second half of long multi-character clips (a tortoise grows a
hare's head; a second grandmother appears) and do not always start on the keyframe. Paperwing has no check or retry
after a clip, so the port has none either; a deviation from Paperwing has to be opt-in. Two pilots carry their own
data problems: 精卫 beat 5 ships Paperwing's cover art as its keyframe (a different bird design from the generated
sheet), and 夸父 beat 4 is tagged scenery-only although the narration has Kuafu lie down.

---

## 9. Repository layout

```text
storyvid/
├── storyvid/
│   ├── storyboard.py   # story text -> storyboard JSON with Claude; validate, repair, critique
│   ├── pipeline.py     # CLI (render, make); scenes, timeline, captions, frame maker, parallel encode, mux
│   ├── render.py       # sprites, rasterising (drawn and image parts), actors and rigs, camera, compositing
│   ├── paper.py        # procedural painted-paper textures, paint presets, texture cache
│   ├── geometry.py     # shape primitives -> polygons, splines, cut-edge roughening
│   ├── anim.py         # easing and animation evaluation (scene-fraction timing)
│   ├── library.py      # built-in props and the person template
│   ├── audio.py        # Kokoro / MeloTTS narration, generated clips, music synthesis and loops, ducking and mixing
│   ├── soundtrack.py   # audio manifests: Gemini TTS narration per scene and Lyria music, generated in Actions
│   ├── assets.py       # asset manifests -> generated images (Gemini), cache, cost cap and log
│   ├── cutout.py       # cut pieces off a plain board -> RGBA crops and a cuttability report
│   └── rig.py          # joints, figure assembly, prop/strip actors, rig adoption, storyboard swap, joint check
├── paperwing/          # Python port of Paperwing Studio (section 8); runs/ holds its manifests, parity/ the check,
│                       # webapp/ the studio web app (local, snapshot and hosted)
│                       # ui/ Paperwing's own React screens for the hosted site (upstream/ copied unchanged)
├── api/studio.py       # the hosted studio's Vercel function (api/requirements.txt: requests only)
├── vercel.json         # Vercel project config for the hosted studio (docs/VERCEL.md)
├── middleware.ts       # the hosted site's sign-in gate (Vercel Routing Middleware) in front of every page
├── stories/            # four pilot storyboards
├── docs/               # this document, the storyboard spec, VERCEL.md (hosted studio setup),
│                       # STORAGE.md (agreed long-term storage design, being built), CLOUD_RUN.md (film runs)
├── cloudrun/           # Dockerfile (+ its .dockerignore) of the Cloud Run job's image (paperwing/job.py)
├── hybrid/             # generated-art prototype; asset manifests (hybrid/assets/) and cast files (hybrid/cast/)
├── tests/              # pytest; test_paperwing*.py / test_webapp.py run the port and the app offline (paperwing_fake.py)
│                       # test_webapp_hosted.py runs the hosted app against a fake GitHub
├── .github/workflows/  # assets.yml: the "Generate assets" workflow; cloud-run.yml: build and deploy the Cloud Run job
├── scripts/            # fetch_models.py; build_site.sh (the Vercel build); sync_paperwing_ui.sh (copy upstream screens);
│                       # setup_storage.sh (one-time Google Cloud setup of the bucket); branch_film.sh;
│                       # setup_cloud_run.sh (one-time setup of the Cloud Run job)
├── assets/fonts/       # Fredoka, Andika (SIL OFL)
└── requirements.txt
```

Runtime directories (git-ignored): `models/` (voice models), `.cache/` (textures, TTS), `out/` (renders),
`generated/` (local asset runs). Assets generated in CI live on the `generated-assets` branch.

---

## 10. Configuration

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` | Use the Anthropic API backend for storyboards |
| `GEMINI_API_KEY` | Image API key for asset generation: a repository secret for the workflow, or an environment variable for local runs |
| `STORYVID_MODELS` | Voice model directory (default `models/`) |
| `STORYVID_CACHE` | Texture and TTS cache directory (default `.cache/`) |
| `STORYVID_FONT_ZH`, `STORYVID_FONT_ZH_TITLE` | Override the Chinese caption and title fonts |
| `PAPERWING_FONTS` | Folder of the web fonts the Paperwing export draws with (default `~/.cache/paperwing/fonts`; missing files download from github.com/google/fonts) |
| `PAPERWING_MINUTES` | Time limit for a Paperwing manifest run, overriding the manifest's `minutes` (above 0) |
| `PAPERWING_PARALLEL` | Most paid steps in flight at once in a Paperwing manifest run (a whole number from 1 to 8), overriding the manifest's `"parallel"`; unset and no key: one at a time, as Paperwing |
| `MANIFEST`, `AREA`, `EXPERIMENT`, `FROM`, `NOTE`, `PAPERWING_STAGES`, `MAX_IMAGES`, `DRY_RUN`, `NEW` | A Cloud Run run's inputs (`paperwing/job.py`; `cloudrun.check_inputs`) |
| `PAPERWING_COMMIT` | The commit a Cloud Run image was built from (set by its build; versions record it) |
| `STUDIO_RUNNER` | Hosted studio, optional: where runs go, `cloud-run` or `github` (default: Cloud Run when the films are in the bucket and `store.json` has `"cloudRun"`) |
| `STUDIO_PASSWORD` | Hosted studio: the sign-in for edits and runs (unset: read-only) |
| `STUDIO_VIEW_PASSWORD` | Hosted studio, optional: a sign-in that only views (with any password set, nothing is readable without a sign-in) |
| `GITHUB_TOKEN` | Hosted studio: fine-grained token for `zwangab91/storyvid` only, Contents and Actions read/write |
| `STUDIO_SESSION_SECRET` | Hosted studio, optional: extra key for the session cookie |
| `STUDIO_REPO`, `STUDIO_ASSETS_BRANCH`, `STUDIO_WORKFLOW_REF`, `STUDIO_FOLDERS` | Hosted studio, optional: repository (default: the Vercel project's), outputs branch (`generated-assets`), branch runs are dispatched on (default: the deployed branch, else `main`), folder patterns to list (matched against a film's id; an experiment is listed when its id, without `exp~`, or the film it was made from matches) |

Style dials in code: `PRESETS` (paints) in `paper.py`, `EDGE_AMP` (cut roughness) and `SHADOW` in `render.py`,
`XFADE`, `LEAD` and `TAIL` (timing) in `pipeline.py`.
