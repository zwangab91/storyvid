# Code motion: findings (2026-12-09)

Follow-up to `BRIEF.md`: can code make the motion of a beat as well as Omni does, with Nano Banana still painting
the pictures? This round cost nothing ($0, no paid calls; everything ran in a Claude session on CPU).

## In short

- **The new approach animates Paperwing's own keyframe.** Hybrid assembled shots from stickers. Here, a beat's
  composed keyframe is split automatically into layers by free local models: the character, a clean background plate,
  depth bands, and the character's joints and face. A short JSON recipe per beat then moves those layers. No new art
  is needed, and a clip opens on its keyframe by construction.
- **12 of the 19 beats of 夸父 (films/pw_kuafu_r3 v11) were remade this way.** Side-by-side videos with Omni's clip of
  the same beat are listed in "Results".
  - The other 7 are actions that need poses nobody painted: running, leaping, turning, picking. Code didn't try them.
- **Where code holds up:** scenery and quiet beats.
  - Code: mist, a sun rising behind mountains, night falling with frost, light rays, heat shimmer, blossoms opening
    on a branch, a river drying into a cracked bed; breathing, blinking, a lifted arm, a bowed head.
  - It never drifts: the staff stays in Kuafu's hand and stays whole, every clip opens on the keyframe, and nothing
    repaints itself. Those are exactly the failures the automatic review found in v11's Omni clips: 12 of the 19 were
    marked "retake".
- **Where it doesn't:**
  - Code motion is smaller than Omni's. Omni has Kuafu lunge, kneel or fall flat. Code can only lean, sag and tilt
    the pose that was painted.
  - A pose change (standing to kneeling, kneeling to lying down) needs a second painted pose. That is direction 2.
- **How much it moves (section 5).** The owner found the first code clips nearly still next to Omni's, and the
  measurement agrees: they moved about a sixth as much.
  - The v2 recipes (`recipes/kuafu_v11_vivid/`) move about three quarters as much as Omni overall. They do it with
    camera moves on Omni's scale, gestures timed like animation, and more moving scenery.
  - The rest of the gap is the character. Omni's Kuafu steps, stands up, staggers and falls, in fast bursts, and one
    painting can't do that.
- **Pose swapping (direction 2) works** if the swap goes through the rig.
  - Tried on the free `kuafu_poses/` pair: scoop, then sip.
  - Pose A's puppet bends most of the way toward pose B's joint angles, and the picture swaps to pose B's puppet at
    that same in-between pose.
  - The plain way, a cross-dissolve, gives a double exposure.
  - The remaining artifacts come from cutting overlapped arms automatically. Art painted for animation (direction 1)
    removes them.
- **Proposal:** route each beat (below). Code for scenery and quiet beats (10 of 19 here), Omni for big actions, and
  later painted pose pairs to take over the actions. The paid next step and the owner's questions are in the last section.

## 1. Baseline: v11's Omni clips

The film's own automatic review (`review.json` of films/pw_kuafu_r3 v11) marks 7 of the 19 clips "ok" and 12 "retake".

The major findings:

| Failure | Beats |
|---|---|
| The staff teleports between hands, vanishes, bends, or clips through the face | 7, 8, 9, 10, 11, 12, 14 |
| The clip doesn't open on its keyframe (likeness 0.47–0.73) | 3, 13, 14 |
| Extra limbs or feet | 13 |
| The scenery repaints itself (trees sprout) | 1 |
| A crossfade resets the composition | 18 |
| Blossoms shrink back into buds | 18 |
| A sheet frame is pasted in | 10 |

Omni's strengths are real, though:
- big, believable body motion (beats 6, 15, 16);
- dramatic effects (beat 10's rays);
- whole new poses and angles (beat 13's frontal drink, beat 16 lying down).

## 2. Why the hybrid films looked worse

Seen side by side (`hybrid_kuafu`, 175 s, against v11), the problem was the pictures, more than the motion:

- **Every shot is the same flat stage:**
  - horizontal torn-paper sky strips, a green ground strip, and a small side-on figure in the middle third;
  - a few repeated stickers: grey triangle mountains, a white cloud, a spiky sun, lollipop peach trees.
  - Nothing is composed for the beat:
    - no foreground or background, light direction, close-up or low angle;
    - "taller than the mountains" is drawn as a figure as tall as three small triangles.
- **The pieces don't share a world.** Each sticker was painted alone on board, so textures and lighting don't match.
  The night scene shows this worst: the figure is just dimmed until it looks like a ghost.
- **The motion is a profile walk cycle sliding on a flat strip.** It is readable, but it is a puppet show, not a
  picture book.

So hybrid's lesson is "don't assemble", not "code can't animate". Everything here starts from Paperwing's composed
keyframe instead.

## 3. The approach (`cm/`)

### Scene

`cm/scene.py` splits one keyframe, cached per keyframe:
1. **The character.** A segmentation alpha, the largest salient components (or a box per character).
2. **Joints, hands and face.** COCO-WholeBody keypoints: joints, hands, and 68 face landmarks.
3. **A clean plate.** LaMa paints the character out.
4. **Depth.** A nearness map of the plate.

### Clip

`cm/clip.py` renders a recipe into the Omni clip's exact format: 1280×720, 24 fps, H.264, the beat's length.

- **Parallax bands.** The plate is cut into 2–3 bands by depth, snapped to SLIC superpixels so that a band never
  half-covers a paper piece. Whatever a nearer band uncovers is painted by LaMa, and the fill is cached.
- **Camera.** Zoom, pan and rotation, with per-band parallax and an optional shake. With `contain`, the pan is limited
  so that the painting's edge never shows, which big pushes need.
- **Sprites.** Pieces cut out by colour, box or polygon rules and moved: drift, bob, rise, spin, pulse.
  - The hole they leave is filled by LaMa.
  - A round piece (the sun) can be completed by mirroring it.
  - A clip region keeps a sprite behind nearer scenery.
  - Sky pieces are found automatically. Only pieces floating in the sky count, not the rim of a ridge.
  - A piece lifted onto the far band takes the nearness of its surroundings for the bands. Otherwise a nearer band
    would keep the piece's outline and cover it as it moves.
- **Pixel effects.** Shimmer (heat), flow (water), sway (grass and trees), swell (fruit), glow, and grade: brightness,
  saturation and tint, with a sweep across the picture.
- **Paper effects.**
  - Light rays as tissue strips.
  - Blossoms opening on bud components.
  - Particles: dust, petals, leaves, stars, sparks.
  - Drain: water dries from its banks inward. The water's own strokes are recoloured to sand and mud and cracked,
    and a band of wet mud follows the waterline.
- **Character (`cm/rig.py`).**
  - Bones come from the keypoints. Parts are found by a watershed over the painting's own edges, and a held staff
    floods from its hand.
  - Layers are the body, head and arms. Under a moving part, the body is filled by LaMa.
  - Linear-blend skinning, so an elbow bends smoothly.
  - Idle life: breathing, a weight shift, small head motion, and hair in the wind.
  - Blinks: eyelids cut from the skin around each eye, from the face landmarks. Also a squint, and eyes that close
    and stay closed.
  - **Props:** a held staff becomes a rigid piece of its own. Its line is refined on the picture. It turns about its
    tip on the ground so that it always passes through the hand, and the hand slides along it. It can't bend,
    teleport or lose its bottom half, which are Omni's most common failures in this film.

### Rule

A clip opens on its keyframe: every effect ramps in from t = 0.

### Local models

Code includes free local models here, which is one of the owner's questions (BRIEF.md section 8).
All run on CPU with onnxruntime, about 620 MB of weights, and all are under permissive licences:

| Model | Licence | Size | Stands in for |
|---|---|---|---|
| rembg isnet-general-use (DIS) | Apache-2.0 | 179 MB | a cut-out on plain board |
| LaMa big-lama | Apache-2.0 | 208 MB | a clean plate |
| Depth Anything V2 Small | Apache-2.0 | 99 MB | (the larger ones are non-commercial) |
| DWPose-l | Apache-2.0 | 134 MB | joint positions |

Each one replaces something the pipeline could instead ask Nano Banana or Gemini for, so none is a hard dependency.

### Speed

About 0.5 s per frame on 4 CPU cores, so about 2 minutes per 10-second clip. The first render of a keyframe adds
about 30 s of model time.

## 4. Results per beat (films/pw_kuafu_r3 v11)

Each pair video shows Omni (as in the film) on the left and code on the right, with the beat's narration. The table
describes the first recipes (v1, `recipes/kuafu_v11/`). Section 5 measures how little they move and what v2 changes.

| Beat | Code does | Omni's review | Judgement (mine; the owner's is the one that counts) |
|---|---|---|---|
| 1 Wilderness | mist drifts in pieces, trees sway, light warms, slow push-in | retake: trees sprout | code at least as good: no repainting |
| 2 Giant Kuafu | clouds drift; Kuafu raises his left arm, head tilts | ok | close; Omni raises the arm higher |
| 3 Snakes and staff | blinks, the snake hand lifts and taps, nod, hair | retake: wrong opening, staff | code better: opens right, staff intact |
| 4 Rising sun | the sun rises from behind the mountains, rays spin, light comes up | ok | close; Omni's sun climbs higher |
| 5 Darkness and cold | night sweeps in from the right, stars come out, frost sparks | ok | close; Omni grows frost plants |
| 6 Bold resolve | stars twinkle, the western glow grows; Kuafu leans forward, grips, lifts his chin | ok (lunges, grins) | code calmer and truer to the prompt; less motion |
| 10 Reaching Yugu | tissue rays flare from the sun, a warm light sweeps over Kuafu, he squints | retake: staff teleports, sheet frame | code safer; Omni's flare is more dramatic |
| 11 Scorched | heat shimmer, a pulsing sun, heavy breathing, he sags | retake: staff teleports | code safer; Omni slumps more |
| 13 Drinking the Wei dry | the river drains to a cracked bed, the head dips, the splash goes | retake: wrong opening (0.47), extra leg | code clearly better here |
| 15 Faltering | a limping sag onto the staff, head bows, grass sways, dust | ok | Omni better: he actually walks and sinks |
| 16 Collapse | sways, tips sideways about the knees, eyes close, light dims | ok (lies down) | Omni better: code can't lie him down |
| 18 Blossoms and peaches | blossoms open on the buds, peaches swell, petals, branches sway | retake: buds shrink, crossfade | code steadier; Omni's blossoms are bigger |

Not attempted, left to Omni or to pose pairs:
- 7 setting off, a run;
- 8 striding over mountains;
- 9 leaping rivers;
- 12 drinking the Yellow River (crouched);
- 14 turning north;
- 17 the staff becoming a forest;
- 19 a boy picking a peach (a second character).

### Known artifacts

- A LaMa plate is only as good as the cut. Where the segmentation misses part of the figure (beat 13's arm), a ghost
  stays in the plate. It is hidden while the character is drawn over it.
- Moving a held staff reveals plate that LaMa invented. Over a sky with distinct pieces (beat 3's cloud and sun),
  that shows as a smudge, so beat 3 keeps the staff hand still.
- Parts cut automatically from overlapped limbs leave small holes when the limbs separate (pose swap, pose B).
- Masks thresholded on the JPEG keyframe pick up its 8×8 blocks. Beat 1's mist pieces were blocky in v1; v2 closes
  and fills them.
- A big push magnifies the painting: 1.6× on the keyframe is about 1.5× on screen. The paper texture softens a
  little but holds.
- Recipes are hand-written: about 15–30 lines per beat, with masks by colour and box rules. Writing them for a whole
  film is real work. A Gemini call could draft them from the beat's motion prompt, but that wasn't tried.

## 5. How much it moves (v1 against v2)

The owner watched the code clips and said they barely move compared with Omni's. `motion.py` measures it. It computes
optical flow between frames at 480 pixels wide, then splits the motion into camera (pan, zoom and roll fitted to the
flow) and local (the rest).

| Beat | Omni: px/frame, pixels moving | Code v1 | Code v2 | v2 camera / local (Omni's) |
|---|---|---|---|---|
| 1 Wilderness | 0.27, 6.9 % | 0.05, 0.0 % | 0.18, 4.5 % | 0.19 / 0.05 (0.26 / 0.08) |
| 2 Giant Kuafu | 0.43, 16.8 % | 0.06, 0.7 % | 0.34, 15.2 % | 0.21 / 0.20 (0.26 / 0.28) |
| 3 Snakes and staff | 0.16, 7.7 % | 0.06, 0.8 % | 0.16, 3.5 % | 0.10 / 0.12 (0.02 / 0.16) |
| 4 Rising sun | 0.37, 18.4 % | 0.13, 7.4 % | 0.34, 20.7 % | 0.23 / 0.19 (0.01 / 0.37) |
| 5 Darkness and cold | 0.15, 4.0 % | 0.10, 0.0 % | 0.21, 3.8 % | 0.20 / 0.10 (0.03 / 0.14) |
| 6 Bold resolve | 0.32, 10.7 % | 0.05, 0.0 % | 0.47, 29.5 % | 0.41 / 0.13 (0.02 / 0.32) |
| 10 Reaching Yugu | 0.39, 18.1 % | 0.05, 0.2 % | 0.22, 12.2 % | 0.19 / 0.08 (0.26 / 0.24) |
| 11 Scorched | 0.28, 7.3 % | 0.07, 0.0 % | 0.25, 15.1 % | 0.21 / 0.09 (0.13 / 0.21) |
| 13 Drinking the Wei dry | 0.67, 36.3 % | 0.05, 0.7 % | 0.47, 39.2 % | 0.37 / 0.16 (0.35 / 0.45) |
| 15 Faltering | 0.72, 57.9 % | 0.04, 0.0 % | 0.19, 5.5 % | 0.16 / 0.09 (0.66 / 0.36) |
| 16 Collapse | 0.43, 19.2 % | 0.04, 0.0 % | 0.17, 1.3 % | 0.15 / 0.07 (0.23 / 0.31) |
| 18 Blossoms and peaches | 0.31, 12.6 % | 0.05, 0.0 % | 0.32, 17.2 % | 0.28 / 0.12 (0.29 / 0.07) |
| **Average** | **0.38** | **0.06** | **0.28** | **0.21 / 0.12 (0.19 / 0.25)** |

v1 moved about a sixth as much as Omni, which reads as a still picture. Its moves were slow eases over several
seconds, a few degrees of an arm or a head, and a 5 % zoom.

**Omni's motion has three sources** (frames and heat maps of beats 2, 6, 13 and 18):
- **Big camera moves.** Beat 6 pushes from the full figure to waist-up in about three seconds. Beat 18 dollies through
  the branches and back. Beat 15 tracks Kuafu as he staggers. A flat dark sky gives the flow nothing to hold on to,
  so beat 6's push counts as local motion in the table.
- **The character acting again, in fast bursts.** He steps forward (6), lifts his head from the river and stands (13),
  walks and sinks (15), and lies down (16). The fastest 1 % of Omni's moving pixels go 6–12 px per frame; code v2's go
  2–3.
- **Story events.** The river drains (13) and the sun's rays burst (10).

**What v2 changes** (`recipes/kuafu_v11_vivid/`, all 12 beats):
- **Camera on Omni's scale.**
  - Pushes of 1.25–1.6× toward the subject, with full parallax.
  - A push in and a pull back that reveals: in on the gulping face, then out to the dry riverbed (13).
  - A push that frames waist-up like Omni's (6), and a dolly through the branches (18).
  - The camera follows the stagger (15) and tilts down with the collapse (16).
- **Gestures timed like animation.** Quick moves of 0.3–0.6 s, then holds, instead of eases over several seconds.
  Amplitudes are larger where the rig holds:
  - the arm raised overhead (2);
  - a fist with the snake arm (6);
  - a gulping rhythm and a head lifted at the end (13);
  - a stagger of the whole body about the feet (15);
  - a lurch forward as he collapses (16).
- **More scenery motion.** Clouds are cut as drifting sprites (2), mist travels further (1), and wind and sway are
  stronger.
- **Fixes found on the way.** The first two also change v1's renders, for the better:
  - beat 2's "sky piece" was a strip of far ridge, and its drift left a white line (in v1 too);
  - lifted clouds were covered by a nearer band's blocky outline;
  - the mist masks had JPEG blocks.
  - A first bold try also moved beat 6's staff arm far and broke the staff at the grip. v2 keeps the staff hand
    nearly still and gestures with the other arm.

**What remains is the character.**
- v2 averages 0.28 px per frame against Omni's 0.38, but most of it is camera. Its local motion is about half of
  Omni's (0.12 against 0.25), and its fastest motion about a quarter.
- Beats 10, 15 and 16 stay furthest behind (0.17–0.22 against 0.39–0.72). There, Omni's Kuafu walks, staggers forward
  and falls.
- One painting can lean, sag and gesture, but it can't take steps or lie down. That needs painted pose pairs
  (section 6) or Omni.
- The camera is now the main source of motion, which is a matter of taste. Every v2 beat moves the camera, while
  Omni holds it still in beats 3, 4 and 5.

The free review passes every v2 clip. In the mixed film (v2 code for beats 1–6, 10, 11, 13 and 18), 18 of the 19
clips pass; the one failure is Omni's beat 14.

## 6. Pose swapping (`pose_swap.py`)

Pose A is `kuafu_scoop` and pose B is `kuafu_sip`, from the hybrid era's Kuafu (an older design than v11's).

- Both are cut out and given joints by the same models.
- B is aligned to A on the lower body, which both poses share.
- Then:
  1. The bone angles of both are measured.
  2. A's puppet turns 80% of the way toward B's angles. The torso straightens by about 43° and the arms rise to the
     face, locked together because the hands are cupped.
  3. The picture swaps to B's puppet, posed at the same in-between, with a two-frame dissolve.
  4. B's puppet finishes the last 20%, so the clip ends on the painted sip pose.

It reads as one move.

- A small pop remains at the swap: the two paintings don't share proportions exactly (torso length, knee
  placement). It reads like a stop-motion replacement, which suits the style, but it is visible.
- The naive cross-dissolve, also rendered, is a double exposure for two seconds.

What it needs:
- poses painted with limbs clear of the body;
- the same character design as the keyframes (these test poses are an older design);
- a few poses per action. A run is about 3 poses; a kneel-and-drink, collapse or turn is about 2.

## 7. Routing proposal (a mixed film)

| Kind of beat | Make it with | Why |
|---|---|---|
| Scenery, weather, light, effects: 1, 4, 5, 18 | code | no drift, exact timing, free; equal or better here |
| A character standing, gazing, breathing, small gestures: 2, 3, 6, 10, 11 | code | the staff and the face stay on model, which is where Omni fails most |
| Transformations of the scene: 13 (river drains) | code | the effect is simple to write and Omni opened it wrong |
| Big actions and pose changes: 7, 8, 9, 12, 14, 15, 16, 19 | Omni now; pose pairs later | code can't make new poses from one picture |
| Transformations that grow new things: 17 (the staff becomes a forest) | Omni | not tried in code |

For this film, that would put 10 beats on code and 9 on Omni. Beats 15 and 16 were made in code too, but Omni's are
better. Omni's clips cost about $0.73 each (the six-clip Kuafu remake was $4.38), so the mixed film saves about $7.30
of a full film's clip cost. It also removes 6 of the 12 retakes (beats 1, 3, 10, 11, 13 and 18).

Making this a pipeline option means an opt-in `clips: "code"` mode, off by default so that the 15 parity cases stay
IDENTICAL. It would be documented as a deviation in ARCHITECTURE.md, with onnxruntime, scikit-image and the model
weights added to `cloudrun/Dockerfile`. That isn't built yet; it waits for the owner's call.

## 8. Next paid step (not started; needs the owner)

**Pose pairs for the action beats (directions 1 and 2).**

- For beats 7, 8, 9, 12, 14, 15 and 16:
  - paint 2–3 poses each with Nano Banana;
  - reference: Kuafu's character sheet from v11;
  - limbs clear of the body;
  - background: the beat's own clean plate, or plain board.
- That makes about 18 images at about $0.045 each, about **$0.81**, with a budget of **$1.50** for retries.
- There's no manifest type for "poses only" yet. It would be a small stage in the Cloud Run job, dry-run first as
  usual, and it touches no Paperwing request, so parity is unaffected.

**Questions for the owner (BRIEF.md section 8):**

1. Are free local models allowed as "code" (segmentation, inpainting, depth, pose; all Apache-2.0, run on CPU)?
   This round used them.
2. May experiments pay for Nano Banana pose images, about $0.045 each? Is a $1.50 budget for the pose pairs above
   right?
3. Is a mixed film (code for 10 beats, Omni for 9) acceptable, and is 夸父 the right benchmark?

## Reproduce

```bash
pip install -r lab/code_motion/requirements.txt
python -c "import sys; sys.path.insert(0, 'lab/code_motion'); from cm.models import fetch_models; fetch_models()"
python -m paperwing.store --studio https://paperwing-studio.vercel.app pull films/pw_kuafu_r3 /tmp/kuafu_v11
cd lab/code_motion
python -m cm.clip recipes/kuafu_v11/b13.json /tmp/b13.mp4 --root /tmp/kuafu_v11           # one beat (~2 min)
python -m cm.clip recipes/kuafu_v11/b13.json /tmp/b13.jpg --root /tmp/kuafu_v11 --still 0,4,8.9 --masks
python evaluate.py pair /tmp/kuafu_v11 13 /tmp/b13.mp4 /tmp/pair_b13.mp4                 # Omni | code
python -m cm.clip recipes/kuafu_v11_vivid/b13.json /tmp/v2/b13.mp4 --root /tmp/kuafu_v11  # v2: more motion
python evaluate.py reel /tmp/kuafu_v11 /tmp/reel.mp4 --clip 13=/tmp/b13.mp4 --label "Code v1" \
  --also 13=/tmp/v2/b13.mp4 --also-label "Code v2"                                          # Omni | v1 | v2
python motion.py /tmp/b13.mp4 /tmp/v2/b13.mp4                                              # how much each moves
python motion.py --heat /tmp/heat.jpg /tmp/b13.mp4 v1 /tmp/v2/b13.mp4 v2                  # where it moves
python evaluate.py stage /tmp/kuafu_v11 /tmp/mixed --clip 13=/tmp/b13.mp4                 # a project copy
python evaluate.py review /tmp/mixed && python evaluate.py export /tmp/mixed /tmp/mixed.mp4
python pose_swap.py A.png B.png /tmp/swap.mp4 --plate bg.png --lock-arms --share 0.8 --compare /tmp/naive.mp4
```
