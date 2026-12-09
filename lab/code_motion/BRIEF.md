# Brief: making the films' motion with code instead of Omni

For Claude Code. Written 2026-12-09 from the owner's chat with Claude, where the first experiments were run (2026-12-06).
Read the repo's `CLAUDE.md` first: its rules (spending, parity, docs, commits, branches, experiments) all apply here.

**Results so far (2026-12-09): `FINDINGS.md`.** It covers the code that animates a keyframe (`cm/`), recipes for 12 beats of
夸父, the pose-swap test (`pose_swap.py`), the evaluation loop (`evaluate.py`), the routing proposal and the next paid step.

## 1. The ask

The owner, 2026-12-09: *"Now I want to continue the exploration of using code to exactly reproduce the video quality
of models (e.g., omni)."*

Today every beat of a film gets one Gemini Omni clip (`gemini-omni-1.2-flash`), started from that beat's Nano Banana
keyframe (`gemini-nano-banana-2.1`). The question is how much of that clip quality code can deliver on its own,
for which beats, at what cost, and how to plug it into the pipeline.

What the first experiments already settled (section 4):

- **Code can't replace the image model.** Code renders and animates well, but makes a poor illustrator. Drawn
  entirely in code, Kuafu came out blocky, and the owner rejected it.
- **The open question is motion.** How close can code get to Omni by moving Nano Banana's art?

"Exactly" isn't a fixed target. Nano Banana and Omni are random (the same request gives a different clip every time),
so the practical bar is the owner's judgement. Put the code-made clip next to the Omni clip of the same beat, and ask
whether it's as good.

## 2. Why it matters

- **Cost.** Measured on the first four films of the port (`pw_*/spend.json` on the `generated-assets` branch):
  - Total $24.59.
  - Omni $22.30 (91%).
  - Nano Banana $1.56 (6%).
  - Everything else $0.73.

  `paperwing/estimate.py` prices Omni at about $0.0695 per second of clip, about $0.76 for an 11 s clip, and an image
  at $0.045. At the owner's target film length of 5–10 minutes (`review.py` `TARGET_MINUTES`), Omni alone is roughly
  $21–42 a film. That's an estimate: the clip seconds come to about the film's length.
- **Identity drift happens inside Omni clips.** CLAUDE.md, Gotchas, describes it: the sheet pasted into the clip, a
  second head, a character going off-model late in a clip. The keyframes and sheets themselves were on-model. Code
  motion moves the approved keyframe's own pixels, so it can't drift.

## 3. Where things are (main at `0e9f645`)

- **The pipeline.** `paperwing/` is the only pipeline: a Python port of Paperwing Studio. See ARCHITECTURE.md
  section 4.
  - `studio.py` stores a beat's clip as `media/video-<scene id>.mp4`. It sets `videoClipUrl`, `videoDurationSec` and
    `motionMode: "ai-video"` on the scene.
  - The export (`cinema.py`) plays any scene that has those fields.
  - `motionMode: "cutout-2d"` is Paperwing's own fallback: the keyframe with a slow drift.

  A code-made clip written to the same place with the same fields plays in the film with no export change.
- **Runs and films.** Paid runs go only through the Cloud Run workflow (`cloud-run.yml`). Films live in the private
  bucket; read one with `python -m paperwing.store --studio https://paperwing-studio.vercel.app pull films/pw_<name>
  <dir>`. The sandbox can't reach Gemini, but everything code-only here is free and runs locally.
- **Evaluation already built.**
  - `python -m paperwing review <dir> --free` runs frame checks: jumps, wrong openings, holds.
  - The paid clip judge (`review=only`, about $0.07 a clip) scores identity, extra characters, the sheet in the
    picture, props, anatomy, cuts, motion and the opening.
  - `--strips` makes frame strips around findings.

  Use them on code-made clips exactly as on Omni clips.
- **The test frame.** 夸父, Paperwing pilot beat 2 (Kuafu running at the sun):
  - Keyframe: `paperwing/pilot_assets/pilot_kuafu_collage_1795424786895.jpg`. This is Paperwing's own shipped art,
    not ours; note that it has two staffs.
  - Omni clip from the first port run: `git show origin/generated-assets:pw_kuafu/media/video-kf-s2.mp4 > omni.mp4`.
    It runs 12 s at 1280×720, 24 fps.

## 4. What was tried on 2026-12-06 (this folder)

Three versions of the same beat; `reference/abc_compare_frame.jpg` shows them side by side.

| | how | cost per beat | result |
|---|---|---|---|
| A | Omni clip, as the pipeline makes it | ≈$0.76–0.85 | Real running limbs, hair and cloth. It reinterprets the keyframe (adds sky washes) and moves the keyframe's second staff around. |
| B | Same keyframe, motion in code (`make_mask.py`, `cutout_anim.py`) | ≈$0.045 (the keyframe) | Keeps the painted look exactly and can't drift. Limbs don't move: it's a running bounce, not a run. |
| C | Code only, no model calls (`kuafu.html`, `render.py`) | $0 | Sun, mountains and paper texture are fine. **Owner, 2026-12-06: "Kuafu looks way more uglier with code".** |

**C: code only** (`kuafu.html`; see `reference/code_vs_model.jpg`, and `reference/c_run_cycle.jpg` for the run cycle).

How it's built:
- JavaScript drawing on a canvas, rendered in headless Chrome through Playwright.
- Painted tissue-paper textures: thousands of dry-brush bristle strokes per material, with paper grain.
- Shape edges get small random wobbles, like hand-cut paper; pieces cast soft shadows.
- The sun's rays are bundles of brush strips with feathered ends.
- Mountains scroll at different speeds for depth.
- Kuafu is jointed shapes posed by joint angles, with a run cycle, waving hair and dust puffs.

What the owner saw:
- The figure is straight-edged blocks, with no real anatomy.
- The face is a rectangle with a dot for an eye; the hands are mittens.
- The stride is stiff, like a puppet.

The gap is in what's drawn, not in the texture or rendering. Someone has to decide every shape, and an LLM
writing coordinates is a poor illustrator. Don't pursue code-only characters further unless the owner asks.

Things learned while building C:
- **Speed.** About 4–5 s per 1376×768 frame in headless Chrome's software renderer (about 200 patterned pieces). Shadow
  blur and pattern fills are the cost. Reading pixels back (`getImageData`) forces all queued drawing to finish, which
  is why per-frame grain looked slow: precompute it.
- **Flicker.** The random edge wobble must be seeded per piece by a fixed id. A running seed counter shifts whenever
  the number of scrolling pieces changes, so every later edge flickers.
- **Language.** For anything that runs in the pipeline, prefer Python and skia-python. The export already uses it
  (`canvas.py`, `cinema.py`), and the Cloud Run image has no Chrome.

**B: keyframe + code motion** (see `reference/b_layers.jpg` and `reference/b_frames.jpg`).

How it's built:
1. A segmentation model (rembg's `isnet-general-use`) cuts out Kuafu. It left the legs, kilt and staff half
   transparent, so the mask is cut off at 0.1, its interior holes are filled and only the largest piece is kept.
2. OpenCV's inpainting fills where he was, making a clean background plate.
3. Colour rules split the rest into paper, sun and mountains. Getting there needed fixes:
   - The soft edges of the rays were first classified as mountains, until the mountain rule required olive hues or
     dark values.
   - Small light brushstrokes inside the mountains needed a 9×9 closing to fill.
4. Code moves the layers: a camera push-in, the sun spinning and pulsing, the mountains sliding at a different speed,
   and the figure bouncing (12 px) and leaning in time with a stride.

Its limits:
- Everything is hand-tuned to this one image: the thresholds, the x < 790 cut-off and the sun's centre.
- Inpainting smears inside large holes, so the figure can only move a few pixels before the smear shows. It travels
  8 px.
- Limbs, face and hair don't move.

Total cost was $0. The segmentation model is 179 MB, downloaded from GitHub releases on first use.

## 5. Earlier attempts: read these before starting anything new

- **`storyvid/` and `hybrid/`**, removed 2026-12-08 and still in git (`git show be649bb^:hybrid/README.md`, or check
  out `be649bb^`).
  - storyvid drew everything procedurally in Python.
  - hybrid had the image model paint characters on plain board, plus parts sheets, poses and scenery strips. It cut
    them into rigged paper parts and animated them on the narration timeline (`storyvid/cutout.py`, `rig.py`,
    `gait.py`, `anim.py`).
  - Four full hybrid films were made for about $2.61 in all.
  - The owner found their quality subpar and asked for the Paperwing port instead.

  Find out why before repeating that approach. Pulling those films and putting them next to Paperwing's is the
  cheapest way.
- **On `generated-assets`:**
  - `kuafu_poses/` and `motion_art/`: Nano Banana repaints of the same character in new poses ("the very same giant
    ... in a new pose"), with cut-out reports.
  - `film_clips/` and `kuafu_drink_clip/`: Omni clips inserted into hybrid films.
  - The art of the four hybrid films: `*_film/`.

  They're useful as free test material for pose swapping (direction 2 below).

## 6. What Omni does that code can't (the gap to close)

- **New poses.** Limbs mid-stride, a knee bending and the muscles reshaping, none of it painted beforehand. Code can
  only move, rotate and warp existing pixels.
- **New angles.** A head turning toward the camera, a body turning around: sides that were never drawn.
- **Small signs of life.** Blinks, expressions, a hand tightening, hair and sash flowing.
- **Pose changes within a shot.** Standing to kneeling (夸父 drinks the river), lying down.
- **Transformations and effects.** The staff blooming into a peach grove, water draining, petals.
- **Real camera moves** that reveal what was hidden behind things.
- **No setup.** One image and a sentence. Code needs layers, parts and joints first, and the 12-06 test showed how
  fragile automatic layer cutting is.

Where code wins:
- It can't drift.
- Timing lands exactly on the narration.
- It's nearly free and re-renders identically every time.
- It's easy to edit.

The look itself helps code. The films are cut paper, so movement that reads as jointed paper puppets is in style,
where it wouldn't be in realistic animation.

## 7. Directions (proposed; not yet confirmed with the owner)

Ranked by expected value. Each one keeps Nano Banana as the illustrator.

1. **Ask for art made to be animated.** Paint the background plate without characters, plus each character cut out
   on plain board in the keyframe's pose. Nothing needs segmenting or inpainting, so B's fragility goes away.
   About $0.045 per extra image. This is close to hybrid's idea, but anchored on Paperwing's keyframe and sheets.
2. **Pose swapping, like stop-motion.** For each action, paint 2–4 poses with the character sheet as reference: stride
   A and stride B, kneel, drink. Code cuts, aligns and swaps them in time with the motion, with short in-betweens.
   Stop-motion cut-paper animation works exactly like this, so the swaps read as style. Test it first on
   `kuafu_poses/`.
3. **Jointed parts with bending.** Cut limbs, hair and sash into parts (from a parts sheet, or a segmentation model)
   and deform them with a mesh (as-rigid-as-possible, or Live2D-style warps), so elbows and knees bend instead of
   pivoting. storyvid's `rig.py` and `gait.py` are the starting point.
4. **Small signs of life by code.** Noise-driven mesh warps for hair and cloth; blinks by swapping the eye piece;
   breathing; procedural particles (dust, petals, water) in the same paper textures (`kuafu.html` has the
   texture-making code).
5. **Camera.** Depth from layer order for parallax, and pushes and pans timed to the narration.
6. **Route each beat.** Classify beats into "code can do this" (standing, gazing, travelling, scenery) and "needs
   Omni" (pose changes, transformations, turning to the camera). A mixed film keeps Omni only where it earns its cost.
7. **Optional, only if the owner allows local models** (see question 1 below): frame interpolation (FILM, RIFE)
   between painted poses, depth estimation for parallax, and a segmentation model (SAM 2) for parts.

## 8. Questions for the owner before building or spending

1. Does "code" include free, local open-source models (segmentation, pose or depth estimation, frame interpolation),
   or only hand-written code? B already used one segmentation model.
2. May experiments pay for Nano Banana images (poses, parts, clean plates; about $0.045 each) through Cloud Run
   manifests, and with what budget per experiment?
3. Which beats or film should be the benchmark? Is a mixed film (Omni for some beats, code for the rest) an
   acceptable outcome, or must code replace Omni on every beat?

## 9. Suggested first steps

1. Regenerate the comparison locally (section 10) and pull the current 夸父 film from the bucket. Its keyframes and
   Omni clips are the baseline for every beat, not just pilot beat 2.
2. Pull one hybrid film and its Paperwing counterpart, and write down concretely what made hybrid look worse.
3. Build an evaluation loop that works offline:
   - Make a code-made clip for a beat in the Omni clip's format (1280×720, 24 fps, the beat's duration).
   - Drop it into a copy of the project (`videoClipUrl`, `videoDurationSec`, `motionMode: "ai-video"`).
   - Run `review --free` and `--strips`, and export the film.
   - Make side-by-side videos for the owner.
4. Try direction 2 on `kuafu_poses/` with no new spending. Only then propose a manifest for new poses (dry run and
   estimate first).
5. If the owner wants it in films: add an opt-in clip mode (for example `clips: "code"`) that renders clips in the
   Cloud Run job instead of calling Omni.
   - Off by default, so all 15 parity cases stay IDENTICAL.
   - Documented as a deviation in ARCHITECTURE.md.
   - Any new dependencies go into `cloudrun/Dockerfile` (opencv isn't in `requirements.txt` today).

## 10. Running the lab code

```bash
pip install -r lab/code_motion/requirements.txt && playwright install chromium   # plus ffmpeg on PATH
KF=paperwing/pilot_assets/pilot_kuafu_collage_1795424786895.jpg
python lab/code_motion/make_mask.py $KF /tmp/mask.png                 # B: cut the figure out (rembg)
python lab/code_motion/cutout_anim.py $KF /tmp/mask.png /tmp/b.mp4    # B: 6 s clip + /tmp/b_layers.jpg
python lab/code_motion/render.py still /tmp/c.png 0                   # C: one frame (~4 s)
python lab/code_motion/render.py anim /tmp/c.mp4 4                    # C: 4 s at 24 fps (or `frames` in parallel)
git show origin/generated-assets:pw_kuafu/media/video-kf-s2.mp4 > /tmp/omni.mp4   # A
lab/code_motion/compare.sh /tmp/omni.mp4 /tmp/b.mp4 /tmp/c.mp4 $KF <a .ttf font> /tmp/compare.mp4
```

The scripts and commands above ran as written from the repo on 2026-12-09, with `CHROME_PATH=/usr/bin/google-chrome`
set (C's animation renders about 3.5 s a frame). The install line wasn't tried in a fresh environment.

Files:
- `BRIEF.md`: this file.
- `kuafu.html`: C's drawing and animation code.
- `render.py`: runs it in headless Chrome.
- `make_mask.py`: B's figure cut-out.
- `cutout_anim.py`: B's layer split and motion.
- `compare.sh`: the 2×2 comparison video.
- `reference/`: the images named above.

Nothing here is part of the pipeline, and no test covers it.
