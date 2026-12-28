# The Ugly Duckling / 丑小鸭 (films/pw_ugly_duckling v4)

State: films/pw_ugly_duckling v4, total $132.51 (+$23.29 in the dense-recheck fixes, over the posted v3's $109.22).
English narration, 48 beats, end card to 371.12. Fix manifest: paperwing/runs/pw_ugly_duckling_long_fix.json
(budget_usd 148, parallel 4, `"cast": {"27": []}`, mood 29 somber-tense, and two recasts: `duckling-siblings` with
the three marks, and `three-white-swans` with beat 43's words for three different swans). Experiments:
- ugly_duckling-long (v28 promoted as films v2) and ugly_duckling-en-title (v2 promoted as films v3, the posted film).
- ugly_duckling-dense-r1: the dense-inspection fixes. v1 spent nothing (its store note is cut off; the cause is not
  recorded in the sources). v2 round 1 ($11.22: 18 clips, 12 keyframes, the siblings' sheet; then rate limited, 7
  scenes failed). v3 no changes. v4 round 1's refill ($2.74: 4 clips, 3 keyframes; 46 and 48 rate limited). v5 no
  changes. v6 round 2 ($8.83: 13 clips, 7 keyframes, the swans' sheet, full render). v7 round 3 ($0.50: 1 clip,
  render). v8 verdict pass (Claude), promoted as films v4.
No put-backs: every beat in the film is its latest take, and the manifest's motion/visual is what made it.
Film times are film seconds; the narration was not re-recorded, and the checks confirm the beat timings are the same in
the posted film and every round's render.

## History
- Posted v3. The dense inspection (four inspectors, beats 1-12, 13-24, 25-36, 37-48) found 41 findings: 8 blocker,
  12 should-fix, 21 minor. Claude's rule for the hero: one grey duckling (a gangly cygnet as he grows) until the 44>45
  dissolve, never white before it, never a round fluffy chick after 33.
- Round 1 (v2+v4): 25 beats retaken (5 6 7 8 9 10 11 12 13 14 15 21 24 27 28 29 31 33 35 37 38 39 46 47 48), 15
  redrawn (5 6 7 8 9 10 11 13 24 27 38 39 46 47 48), the siblings' sheet recast (Claude's decision). Passed 12 (5 6 8
  11 12 15 21 24 28 29 33 35); 10 came back (7 9 10 13 14 27 31 37 38 47); 39 46 48 got new keyframes but no clips.
- Round 2 (v6): those 13, redrawn 7 13 14 31 37 38 47, and the three-white-swans sheet recast (the merges in 47 came
  from that sheet, which drew three identical overlapping swans). Passed 12 (38 accepted with two should-fixes); 27
  came back with a new blocker.
- Round 3 (v7): 27 alone, with no character sheets and one action. Passed. Verdict, promotion.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 5-11, 13 | 29.0-89.05 | the three siblings lose beat 5's marks (tuft, brown spot, tiny); two clones in 9 and 10; the sheet drew pale-buff mottled clones (should-fix) | R1 recast duckling-siblings with the marks; every keyframe that draws them redrawn with "three small fluffy bright-yellow ducklings ... well apart, never overlapping one another, each clearly different: one with a tall tuft of down sticking straight up on its head, one side-on with a single round brown spot on its back in plain view, and one tiny one barely half the size of the other two"; motions "each keeping its own mark and size". 10's cast has no siblings, so its keyframe drew them from the words alone: the marks held | marks hold in 5 6 8 11 from v5, in 7 9 10 13 from v6 |
| 5 | 29.04-36.5 | redrawn for the marks only | R1 | passed v5 (minors: the clip ignores the redrawn keyframe, mother on the right, so she is mirrored across the 5>6 dissolve 36.2-36.5; the tiny one ~70% size; faint brown dabs on the tufted one) |
| 6 | 37.05-37.45 | shell flakes pop onto his face (minor) | R1 redraw "clean of any shell" | passed v5 |
| 7 | 49.47-53.14; 47.13-47.23 | a duckling merges into its sibling and is gone 3.5 s right after the line names three (blocker); a hopper passes through the spotted one and the spot swaps (should-fix) | R1 redraw, three on the bank hopping in one at a time: one splits into four 46.43-47.3 (blocker), the hopper merges into the spotted one 47.40-51.23 (blocker), all climb out 52.1-53.14, the grey splashes in twice. R2 redraw with the three ALREADY afloat and only the grey to jump: "jumps once from the bank into the water with one splash ... there are only ever three; nobody climbs out or stands on the water" | passed v6 (minors: he steps off the bank 46.10-46.47; the splash hides the spotted one 46.63-47.53; the mother's head smears 52.20-52.30) |
| 9 | 60.33-64.52 (v5) | clone siblings; the mother's body snaps 61.10-61.13; he grins while laughed at (minors) | R1 redraw with "the mother duck stays side-on and only turns her head toward him": she turned to face us laughing and flipped 60.33-60.56 (should-fix), then split into two fused mothers 63.03-64.52 (blocker). R2 same keyframe: "The mother duck stands still, side-on, facing the old duck with her bill closed the whole time; she never turns round; there is only one mother duck" | passed v6 (minor: the old duck flaps her wing behind the mother 61.3-64.5; only she laughs) |
| 10 | 65.1-68.0 (v5) | two clone siblings | R1 redraw: marks hold, but the mother's wing tip passes through him 67.67-68.0 (should-fix) and hangs like a curtain 65.1-65.45 (minor). R2 same keyframe: "her wings stay folded at her sides the whole time and never move in front of him" | passed v6 |
| 12 | 77.2-79.87 | the turkey's beak shows fangs, his eye goes milky (blocker); the duckling's head melts into his body (should-fix) | R1 retake: "a plain bird's beak with no teeth; his eyes stay bright and open ... the duckling cowers low but keeps his head up and his neck in plain view" | passed v5 (minor: he squeezes his eye shut 78.22-78.62, 79.27-79.73) |
| 13 | 80.9-89.05 | siblings' marks | R1 redraw: the siblings stand on a raised stone, as tall as him (should-fix). R2 redraw: him nearest us, the three "on the same flat dusty ground he stands on ... each only half his height", seen from a little above | passed v6 (minors: he hunches into a frontal, sheet-like face 84.5-89.05; a drop from his bill 85.75-86.0) |
| 14 | 91.03-91.10 | the mother's head flips left to right in two frames; the clip opens with her facing him against the keyframe (blocker) | R1 retake "her head stays turned away from him toward the barn wall": the same flip at 90.750-90.783. R2 redraw her facing him, head bowed (the pose Omni went to both times), "never turns her head away or looks the other way" | passed v6 (minors: his face turns to us 92.3-95.08; she stands by the trough, not the barn wall) |
| 15 | 96.25-97.30 | frog hops on the spot past the fence (should-fix); shrinks in place (minor) | R1 retake: "walks away from us ... his feet stay on the ground; he never hops, jumps or flaps" | passed v5 (minor: still partly shrinks in place 96.5-100.2, ends mid-frame) |
| 21 | 134.533-134.567 | the dog's head snaps in one frame (minor, upgraded to a retake by Claude's rule on head snaps) | R1 retake: "the dog's head keeps the same shape, ears and colours the whole time" | passed v5 (minors: the dog winks 136.13-136.23, ~138.1, ~139.1; sniff curls 137.6-139.3) |
| 24 | 154.42-159.30 | opens with him already inside and goose-sized; the crack never seen (should-fix) | R1 redraw the pose before the action: only his head and breast in through the crack, "his head no higher than the old woman's knee"; "he stays the same small size as in the first frame" | passed v5 (minors: opens with only his head round the door, hidden by the dissolve; a long thin neck and big-eyed cartoon face; never fully inside) |
| 27 | 175.40-180.58 | he doubles in size across the 26>27 dissolve (should-fix); bill open at "hush" (minor) | R1 redraw at 26's size: the clip pushed in and pasted the cat's sheet, a giant frontal cat where the old woman sat, a cat-headed grandmother in the dissolve at 175.45 (blocker). R2 same keyframe, camera and room locked: a second, bodiless duckling head (his sheet bust) floats above him the whole beat 175.5-180.58 (blocker). R3 `"cast": {"27": []}` and one action: only the hen and cat scold, "the window above the duckling stays empty ... each with one head, each the same size and in the same place as in the first frame" | passed v7 (minors open, below) |
| 28 | 186.93-187.07 | a second identical hen fades in as the camera drifts (blocker) | R1 retake: "there is only ever one hen ... the camera does not move" | passed v5 (minors: the door swings wider by itself and the view outside is repainted 184.5-184.75, swings half shut 187.7-188.2; he doesn't walk to the threshold) |
| 29 | 193.3-196.5 | the dive: legs splay, his head comes up through his rump (should-fix) | R1 retake: a simple dip, "never dives right under" | passed v5 (minor: a foot shows 192.3-193.6) |
| 31 | 209.27-216.20 | swans melt into each other where they cross (should-fix) | R1 retake "they never cross, overlap or pass in front of one another": still see-through stacks 209.40-209.67, 215.0-215.37, and ~10 swans fly in place (should-fix). R2 redraw: seven swans well apart in a loose diagonal, "the camera tilts slowly up after them" | passed v6 (minors: close pairs overlap opaquely about every second; they keep their size) |
| 33 | 230.68-233.5 | his head turns 180 degrees in one frame and he shrinks to a round chick (blocker) | R1 retake: "his head turns slowly and never snaps round; he stays the same gangly young bird" (the old "flinches and pulls his head back" removed) | passed v5 |
| 35 | 244.50-244.53; 246.80-247.43 | a one-frame flip from facing left to right (blocker); he stands upright front-on like a person (should-fix) | R1 retake: "keeps facing left the whole time, never turns round, never faces the camera and never rises upright" | passed v5 (minors: paddles mid-pool, not along the rim; the keyframe draws him more duck-like) |
| 37 | 258.37-262.45 | he stands up and floats into the farmer's arms (should-fix); an ice cube hangs in mid-air (minor) | R1 retake, four actions (stamp, break, scoop, hold): limp longer, then stands at 262.13 and floats with legs dangling. R2 redraw the lift already done, in the farmer's arms among broken slabs; one action ("draws the youngster closer to his chest"), "his legs never show, he never stands" | passed v6 (minors: the shattering not shown; the clogs under the caption; he looks at the sky; a few % camera drift) |
| 38 | 264.0-269.9 | the milk pan under the caption; a one-frame snap landing; he never ends in the pan (should-fix) | R1 redraw, the pan clear of the bottom third: lands in it, but turns front-on in a frame 265.13-265.17, stands and hovers upright with wings like arms 265.17-266.23, steps out like a penguin 267.07-269.94 (should-fixes). R2 redraw side-on facing left, crouched, "one low flapping hop forward into the milk pan and sits down in it" | accepted v6 with two should-fixes (open, below) |
| 39 | 269.94-278.51 | drawn as a round fluffy chick (should-fix) | R1 redraw: side view on long dark legs among reeds as tall as he is (clip not made, rate limited). R2 clip | passed v6 (minor: no visible shivering) |
| 46 | 337.15-347.68 | the trio is one swan cloned three times (blocker); his head rests on his back, not hidden (minor) | R1 redraw with 43's words, a closer framing (clip not made). R2 clip with the recast swans' sheet | passed v6 (minors open, below) |
| 47 | 351.57-354.07 | a raised wing pops in; the swans fuse into one mass with extra necks (blocker) | R1 redraw: the small swan merges into him 351.13-351.17 and is gone, three swans to the end (blocker); a two-necked mass from 352.3. R2 recast three-white-swans + redraw with open water between him and the trio far right, "never moving closer to him or to each other" | passed v6 (minors open, below) |
| 48 | 358.67-367.62 | the trio cloned (blocker) | R1 redraw, a reverse angle from the far bank (clip not made). R2 clip with the recast sheet | passed v6 (minor: the clip ends 0.58 s early; the held frame falls inside the fade, not visible) |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 46-48 | 337.15-367.62 | the cygnet: the small "old" swan is drawn like a fluffy cygnet (big round eye, downy short neck), so it reads as young; 43 (not remade) calls it "old and slow" | owner's call, listed open. It comes from the round-2 sheet, which fixed the clones and merges | untested: recast three-white-swans again with adult proportions (e.g. drop "much smaller" and "ruffled": "an old adult swan, a little smaller, with a long stooped neck, a small eye and dull, worn greyish-white feathers"), keeping "drawn well apart and never overlapping"; a recast redraws only the sheet, so 46 47 48 need a `visual` and a retake, and 43 must be checked beside them. Fallback: the current takes |
| 47 | 347.68-358.67 | the keyframe has a flatter, paler cut-paper look (cream sky, outlined figures) between the painterly 46 and 48; both dissolves show the change | owner's call, listed open | untested: redraw 47 with style words matching 46 and 48, keeping round 2's layout (the trio far right, open water between) and its motion; retake. Fallback: the current take |
| 47 | 349.2-358.67 | the skyward call shows no eye and a wide gape 356.3-358.67; the children smile with closed mouths though the line says they cried (minors) | accepted | fold into a 47 redraw if one is made |
| 27 | 175.1-181.2 | owner's call, listed open; the sources do not say which point. The v7 check's minors: the cat lays a paw on the hen 176.55-177.35 and its eyes read startled; orange autumn leaves drift outside the window 175.85-179.4 (Omni's take on "showing only the leaves outside"; 28's doorway is green summer); smoke wisps from the fire; he looks bigger in 28's closer shot | the first clean take after two blockers; made with no sheets | untested: keep `"cast": {"27": []}` (a fix manifest can set a beat's cast; it remakes nothing unless the beat is retaken) and replace "showing only the leaves outside" with plain "the window stays empty". Do NOT send sheets again: they were pasted in twice (the cat, then his bust). Fallback (worse): the posted take, with the size jump |
| 38 | 263.6-269.94 | a panicked scramble on the spot with a one-frame jolt away from the pan at 264.0-264.03 and his face turned 3/4 to us; he never sits in the pan, he stands beside it for the last ~3.3 s (two should-fixes); the pan partly under the caption; milk drops falling from nowhere 267.9-268.9 (minors) | accepted in round 2: it shows "flapped into the milk pan", and 39's "out he fled" follows from him standing | optional (in the round-2 check, not recommended): draw him mid-plunge, breast already landing in the pan, and ask only that he settles in it. Don't ask again for "one hop ... and sits down" |
| 46 | 341.5-347.68 | bowed side by side, the big and the slender swan look like a near-identical pair; the trio touch (keyframe); the orange bill reflections float like little fish (minors) | accepted | - |
| 13, 14 | 84.5-95.08 | his face turns frontal, close to his sheet's bust (minors) | accepted | if retaken (from the round-2 check): "he bows his head a little, his neck still showing ... his face turned toward them, not toward us"; untested: `"cast": {"13": []}` if the bust is pasted in |
| 33>34 | 234.75-234.88 | he faces right in 33 and left in 34 in nearly the same framing, a brief flip in the dissolve (minor, already posted) | accepted | if 34 is ever redrawn, face him right |
| 4 | to 29.04 | keeps its posted keyframe and clip, drawn with the old siblings' sheet (newborn heads in shells, marks not visible) | judged fine; the 4>5 cut is clean | - |
| 16 | 106.0-107.14 | a tan patch on his head (minor) | accepted | - |
| 17>18 | 112.93-113.13 | near-identical keyframes, a soft double head in the dissolve (minor) | accepted | - |
| 18 | 114.07-120.2 | the gun smoke turns into a blue ribbon (minor) | accepted | optional: "soft puffs of pale blue smoke drift slowly and thin out" |
| 19 | 120.78-127.86 | Canada geese in a Danish tale (minor) | accepted | if redrawn: "grey-brown greylag geese with orange bills" |
| 21 | 132.9-139.66 | the hunting dog is friendly and grinning (minor) | accepted: gentle for children, fits 22's "even a dog will not bite me" | - |
| 23 | 151.9-154.42 | the cottage is tidy, not crooked (minor) | accepted | if redrawn: "a crooked, sagging little cottage" |
| 26 | 166.0-175.08 | the questions and answers are not acted; the cat as tall as him (minor) | accepted | - |
| 32 | 222.52-224.72 | two small swans go see-through for 2-4 frames (minor) | accepted | - |
| 36 | 249.52-256.80 | the ice is already broken before the farmer arrives (minor) | accepted; 37 now opens among broken slabs | if redrawn: "frozen fast in one smooth, unbroken sheet of white ice" |
| 40 | 281.33-285.95 | larks pop out and in (minor) | accepted | - |
| 43 | 305.4-317.49 | the swans float almost still for 12.7 s; nobody glides out (minor) | accepted (what its motion asked for) | - |
| 45 | 326.9-337.15 | his white reflection's head is under the caption (minor) | accepted | if redrawn: the reflection's head "well clear of the lowest third" |
| fixed beats' minors | - | the minors in the outcome column of the table above | accepted | - |

## Lessons for this film
- A group sheet that draws clones makes clones in every beat it goes to: the siblings' (mottled buff) and the swans'
  (three identical overlapping swans). Recasting each sheet with the marks, and redrawing every beat that shows them,
  fixed both. The swans' recast drew the old swan as a cygnet.
- `"cast": {"27": []}` stopped the sheet being pasted in (two takes in a row from one keyframe, a different sheet each
  time); with no sheets the static beat stayed on model from its keyframe alone.
- Draw the pose Omni goes to anyway: 14 (the mother facing him), 37 (already in the farmer's arms), 7 (the three already
  afloat, only the grey jumps), 24 (only his head and breast in through the crack).
- "Only turns her head toward him" made the mother turn round and split (9). "Stands still, side-on ... never turns
  round; there is only one mother duck" held.
- A wing curved round him passes through him once it moves (10): keep it still ("wings stay folded at her sides").
- A raised stone in the keyframe lifted the siblings level with him (13): put everyone on the same ground, from a little
  above.
- Ten swans crossing merge (31); seven well apart, the camera tilting up after them, held. In 47, open water between
  him and the trio stopped the merge.
- Taking "flinches and pulls his head back" out of 33's motion removed the 180-degree snap.
- Omni does not sit a bird down in a pan (38): it scrambles, plunges and stands beside it.
- Different framings for 46, 47 and 48 kept neighbours redrawn together from copying each other.

## Listen
No names or words were flagged to check by ear (English narration, not re-recorded in these rounds).

## RedNote version (Chinese only)
- `experiments/ugly-duckling-zh-dub` v5 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with Chinese
  captions and the Chinese title only (`paperwing/runs/pw_ugly_duckling_dub_zh.json`), 5:48, +$0.78 over the film
  (spend.json total $133.29). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 18, 0.45 s). Beat 26's line (the
  hen's and the cat's questions) was shortened and recorded alone: take 1 of 5, spliced into its chapter.
- Listen: 云雀 (40) consistent with yún què by pitch; 牛蒡 (2) and 哗啦 (21) for the owner's ear.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
