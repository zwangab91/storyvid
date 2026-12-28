# The Town Mouse and the Country Mouse (films/pw_town_country_mouse v4)

State: films/pw_town_country_mouse v4, total $122.84 (+$22.95 in the dense-recheck fixes, over the posted v3's $99.89).
English narration, Aesop, 50 beats (beat 50 ends at 388.63). Fix manifest:
paperwing/runs/pw_town_country_mouse_long_fix.json (budget_usd 150; cast {"44": []}; seam_pause, seamless music
loop, loudness -14; image_model gemini-nano-banana-3; no pronunciation guide, voice takes or house look). Experiments:
- town_country_mouse-long (@23 -> films v2, the long film), town_country_mouse-en-title (@2 -> films v3, the posted
  film).
- town_country_mouse-dense-r1: v1 stopped at once ("prepayment credits depleted", $0); v2 "no changes"; v3 round 1
  ($13.74: 22 clips, 10 keyframes); v4 round 2 ($4.94: 8 clips, 3 keyframes); v5 round 3 ($2.45: 4 clips, 2
  keyframes; beat 27's clip refused by the safety filter, no render); v6 the refill of 27 ($0.64: 1 clip); v7 round 4
  ($1.19: 2 clips, 1 keyframe); v8 put-back of beat 44 from v6; v9 the free render; v10 verdict pass (Claude).
  Promoted as films v4. No put-backs on films/.

Film times: the rechecks found every beat at the same times in the posted film and every experiment render.

A next round: films v4 is town_country_mouse-dense-r1's latest version, so either continue it or start a NEW
experiment id from films/pw_town_country_mouse. A run on an experiment that already has versions continues from its
latest version and ignores `from`; a render after put-backs on films/ needs its own new id. Since commit 9c0f0fc a fix
manifest's `"cast": {"N": ["id", ...]}` sets beat N's characters (`[]` sends no sheets); like `motion` it remakes
nothing unless N is in the retake list. A changed `visual` redraws its beat even when it is not in the retake list.
Beat 44's manifest wording is NOT the take on screen (Still open).

## History
- Posted film: films v3. Inspectors watched every frame (beats 1-13, 14-26, 27-38, 39-50): 51 findings, 11 blockers
  (3, 5, 18, 20, 25->26, 27, 31, 37, 42, 44, the cat shrinking in 40-42), 15 should-fix, 25 minor. Round-1 plan:
  18 findings accepted, 7 minors folded into retakes. The film's priority: food and props never appear or vanish.
- Round 1 (f306514, v3): retake `3 5 7 11 15 18 20 23 26 27 31 32 34 35 37 38 40 41 42 44 47 48`, redrawn 20 23 26 31
  34 38 40 41 42 48. Passed: 3 7 11 15 20 26 31 32 34 35 38 41 42 48. Again: 5 18 23 27 37 40 44 47.
- Round 2 (a3d0634, v4): retake `5 18 23 27 37 40 44 47`, redrawn 37 40 44. Passed: 18 40 47. Again: 5 23 27 37 44.
- Round 3 (a603aec, v5 + v6): retake `5 23 27 37 44`, redrawn 5 27, 44 sent with no sheets. v5's 27 was refused by
  the safety filter; one re-run (v6) filled it. Passed: 5 23 37. Again: 27 (blocker), 44 (should-fixes).
- Round 4 (b808fc2, v7): 27 redrawn as the aftermath (passed); 44 motion only (worse). 44@6 put back (v8), render
  (v9), pass (v10), promoted. Owner's calls reported: 27 shows only the aftermath, 37's raisins, 44's scale.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 3 | 14.80-21.27 | the wheat ear turns into a ghost across her muzzle and re-forms in her other paw 16.10-16.23 (blocker) | R1: "The wheat ear stays in the same paw the whole time and never crosses her face; there is only one wheat ear" | passed v3 |
| 5 | 26.85-34.13 | peas multiply, fly to the basket and dissolve 31.68-32.12 (blocker) | R1: she drops one hazelnut into her basket, the peas stay where they lie: the nut melted into the grain 30.70-31.05 and a copy popped back on the ground ~29.25. R2: she picks up the nut and never lets go, "the spot where it lay stays bare": a second hazelnut dropped out of the air 31.75-32.00 (blocker). R3 redraw: the nut already held up in both paws, one more nut, three peas and a wheat ear on the soil; she turns and sniffs it | passed v6. Minors: pale clouds fade into the sky 30.95-32.4 and three tiny birds from 32.5; she sits up rather than kneels and smiles at us |
| 7 | 40.75-48.72 | the cricket swells 42.10-42.30 and shrinks 47.60-47.73 (should-fix) | R1: it stays the same small size on its stalk | passed v3. Minor: the clip does not open on its keyframe (another composition, the cricket bigger), consistent all beat |
| 11 | 73.29-79.39 | the Town Mouse eats a pea early, 78.20-79.37 (should-fix) | R1: the Country Mouse nibbles a husk; he stays seated, paws in his lap, and only looks | passed v3. Minor: ~5 waistcoat buttons, from the keyframe |
| 15 | 107.81-115.49 | he turns to face backwards while travelling right 111.03-111.97 (should-fix) | R1: the camera tracks sideways with them; "both keep their bodies and faces turned to the right the whole time" | passed v3. Minor: his torso sways near-frontal 109.9-110.2 |
| 18 | 128.94-135.12 | the apron morphs into a band 133.37-133.50 (blocker) | R1: "her apron ... stays the same shape": it collapsed into a strap during a long creep 134.30-134.57 and re-formed with another patch; the slip under the door landed after the beat ("still slipping" ending). R2: "a few quick steps ... gone before the middle of the shot", the apron square, ends on the empty step while the light flickers | passed v4. Minors: opens with his hind half still under the door 128.94-129.64; she barely flattens |
| 20 | 143.24-150.50 | a treadmill climb 143.75-150.50 (blocker) | R1 redraw: from the floor looking up the cloth, both seen from behind, climbing away from a still camera | passed v3. Minors: she climbs at half his pace; they do not grow smaller |
| 23 | 168.44-177.39 | his cake crumb merges with the cheese 169.70-170.20 (should-fix) | R1 redraw: a frosted sponge cube "with no holes", the cheese at the far edge; motion with "no spoon appears": a thin stick faded into her paws 176.70-177.39. R2: "spoon" removed, paws clasped and empty, cake on the plate's "near side": the cake jumped off the cheese in one frame 170.617->170.650 (blocker). R3: "on the left half of the silver plate, nearest his cousin"; cheese and honey "stay uncovered on the right half" | passed v6. Minors: he slides the cake over 170.53-170.70 (the cheese hidden ~0.4 s); he pats the cheese |
| 26 | 192.14-198.86 | the mice shrink at the 25->26 dissolve 192.40-192.80 (blocker); he spins onto all fours and pops up 194.43-196.55 (should-fix) | R1 redraw: a new angle with no shared size reference: a low view along the cloth, the Butler from the chest down with candle and keys, no pot or cheese; both stay frozen | passed v3 |
| 27 | 198.86-206.06 | he hangs spread-eagled in mid-air ~1.9 s 200.50-202.40 (blocker) | R1 tumble "head over heels ... nobody hangs or floats": both hung and somersaulted 201.5-203.5, she grinned, the camera tilted and zoomed on landing. R2 slide head first, land within two seconds: they grew ~3x and popped into standing sheet poses at 201.24, camera tilt, smiles. R3 redraw, mice drawn halfway down the cloth: clung in place 2.2 s, rose, tented the cloth, floated, dropped in one frame at 202.180->202.213, then sat up (safety filter refused this clip once). R4 redraw: the aftermath only, both sprawled flat on the floorboards in fright; motion holds the pose | passed v7. Should-fixes left (Still open) |
| 31 | 228.59-234.49 | a one-frame facing flip 229.900->229.933 and a 9% lurch (blocker) | R1 redraw: he already stands on the tabletop edge facing left, beckoning; she climbs the cloth toward him | passed v3. Minor: a slow ~4% tilt 232.6-234.4 |
| 32 | 234.49-242.51 | the faces pop to button eyes 238.083->238.117; serene smiles at the end 241.9-242.4 (should-fix) | R1: they jump and crouch, eyes wide, to the last frame; nobody smiles; no cup, no dog, nothing in the air | passed v3. Minors: his eye becomes a button eye in one frame 238.900->238.933; his faint calm smile at the end |
| 34 | 252.53-260.44 | the honey pot and cheese fade out over the dissolve 252.60-253.00 (should-fix) | R1 redraw: the same pot and wedge still on the left; she reaches for one wrinkled dark-purple raisin | passed v3. Minor: the raisin is paw-sized, not "the size of her head" |
| 35 | 260.44-269.93 | her face pops to button eyes 263.183->263.217 (should-fix) | R1: the cat stays crouched in the far doorway, only its eyes narrow and tail tip twitches; she stays frozen | passed v3. Minor: mildly worried rather than wide-eyed |
| 37 | 277.62-283.41 | the knocked dish rights itself and refills 280.10-280.43 (blocker); the cat strolls in and steps in place (should-fix) | R1: "the dish stays on its side, empty ... the cat ... does not walk": the dish snapped back full at 280.100->280.133 again; the cat's front paws stepped in place. R2 redraw of the aftermath, raisins scattered and "no dish, bowl or plate anywhere": a raisin flew back up the cloth 281.50-281.83 (should-fix). R3: "every raisin that drops goes all the way down and stays on the floor ... nothing new appears on the table" | passed v6. Leftovers (Still open) |
| 38 | 283.41-288.51 | a grey fur-ball (his rump) plugs the hole (should-fix); she smiles (minor) | R1 redraw: a flat solid-black hole "just big enough for one mouse", only his pink tail tip outside | passed v3. Minors: a quick step back 286.583-286.72; the tail tip slides back in 287.0-287.47 |
| 40 | 295.56-302.26 | the cat shrinks to ~1.3x her height (40-42 blocker); a leap pop 297.37-297.50 (should-fix) | R1 redraw with "five times her height": drawn ~1.5x, cat ~1.4x, she climbed in place at the top edge. R2 redraw (Jack 37's fix): only the back of the cat's huge head from low behind, her body smaller than one of its ears, room above her to climb | passed v4. Minors: a slip 296.33-296.58; her tail tip overlaps the cat's head 296.6-298.1; a shooting star 298.4-299.2 |
| 41 | 302.26-309.88 | the cat ~1.6x her height (40-42 blocker); the window flips side (minor); shooting stars (minor) | R1 redraw: she clings just below the pelmet, the cat far below, the window on the right; "nothing moves in the sky" | passed v3. Minor: the cat still only ~2x her height (5x asked); a further size fix redraws 40-42 together |
| 42 | 309.88-316.63 | the cat turns 180 degrees through a smeared face 313.67-313.80 (blocker); she slides down and doubles in size 314.9-316.6 (should-fix) | R1 redraw: the cat already faces the way it leaves and pads off right, never turning; she stays clinging at the same small size | passed v3 (size ~2x) |
| 47 | 351.93-359.97 | a pea pops into her paw and vanishes 355.72-356.77 (should-fix); a one-frame pose pop (minor) | R1: paws empty, the peas stay put, plus "looks around her home": she jumped in front of the bed in one frame 353.333->353.367 and the bed grew by half. R2: she pats the bed again and again, "takes no step", the bed keeps its size | passed v4. Minors: her apron patches differ from the keyframe (under the dissolve); her tail curls 358.75-359.9; the two mice's heads blend in the 47->48 dissolve 360.30-360.40 |
| 48 | 359.97-367.39 | the Town Mouse is giant beside the cake (should-fix); night while 46-50 are morning (minor) | R1 redraw: the tiered cake rises far above him, five times his height; grey dawn light in the window | passed v3. Quibble: the crumb he nibbles never gets smaller |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 27 | 198.86-206.06 | only the aftermath of the fall (the narration tells it); a grey shadow of two grasping hands slides down and sweeps the cloth 202.6-204.8 (reads as the Butler searching; should-fix); the mice sit up 201.6-202.9 and crouch heads-up 204.6-206.06 though "stay sprawled flat" was asked (should-fix); they grow ~1.15x in the first 1.5 s | owner's call; the best of five takes | untested, one retake from the same keyframe (~$0.64): drop "glancing up at the table edge far above" (the only thing pointing at the cloth), have them look at each other, and say "The white tablecloth behind them hangs plain, white and still the whole time"; if worse, put back `27@7k`. Do NOT animate the fall again (four takes broke four ways). Minors: each mouse ~0.2 of the frame, not the tenth asked; two bread crumbs on the "bare" boards |
| 44 | 327.55-333.65 | round 3's take (v6): she faces us and comes down the frame, then flips round in one frame 328.41->328.45 (~0.3 s visible after the dissolve), runs in place 328.45-329.70, then runs away shrinking; she is about one door tall (0.8 of a door in the keyframe, 1.0 at 328.6, ~1.5 at 333.4) (should-fixes; scale is the owner's call); without a sheet her fur and apron are darker and plush-like (minor) | four takes: R1 "the camera follows close behind" painted her giant from frame 0 and smeared the street; R2 (high still view) painted her ~4.5x the keyframe, 2-2.4 doors; R3 (no sheets) kept her small; R4 (back view locked, size words dropped, small back details listed) swapped in a giant in one frame 328.017->328.050 | The manifest holds round 4's FAILED motion, not v6's: rewrite the wording before retaking (round 3's said "exactly as small as in the first frame and no bigger than one cobblestone ... growing smaller and smaller; she never grows bigger and never turns round"). Keep cast 44 []. Next, untested and the owner's call: redraw as a tracking shot, camera low on the pavement, doors many times her height, "The camera tracks sideways along with the tiny Country Mouse as she runs along the foot of the doorsteps toward the left ... She keeps facing left, the way she runs, the whole time", keeping a size phrase. Do NOT retake this composition again |
| 37 | 277.62-283.41 | the raisins look like coffee beans (drawn so in the keyframe; every take) | owner's call; "small, soft, wrinkled dark-purple raisins" in the visual did not change the look | no tested fix; a redraw risks the dish-free aftermath that passed. Minors: frame 0 has no raisins and two heaps grow under the cat's chin and burst out 277.79-278.60 (under the dissolve); a raisin splits in two 280.70-281.12; the cat crouches with one forepaw forward; the mouse ~a third of the cat's height (a fifth asked) |
| 23-25, 32-34 | - | the honey pot and cheese wedge are only about half the mice's height | owner's call (round-1 plan) | making them tower means redrawing 24 25 32 33 (~$2.20) |
| 2-8, 15 | - | "golden stubble" drawn as tall standing wheat (minor) | accepted: the keyframes draw it so | in any future redraw: "short cut stalks of stubble, no standing wheat and no full ears" |
| 4 | 22.60-23.20 | ghost wheat stalks drift over the cut rows, lower left (minor) | accepted | none |
| 8 | 50.40-51.60 | leafy sprigs appear round the doorway during the push-in (minor) | accepted | none |
| 12 | 82.20-82.40 | the pea heap rebuilds itself into a pyramid (minor) | accepted | none |
| 13 | 89.6-98.4 | leaves drift through the air inside the burrow (minor) | accepted | none |
| 14 | 98.9-107.8 | she looks at his face, not his shiny buttons (minor) | accepted | none |
| 19/21 | 135.12-159.61 | the leftover cake differs between the wide shot and the push-in (minor) | accepted | none |
| 22 | 162.30->162.33 | her head snaps to full front in one frame (minor) | accepted | none |
| 23 | 168.44-177.39 | he never "dashes from dish to dish" (minor; every take) | accepted | none |
| 27-28 | 198.86-212.16 | the Butler's candlelight is gone though he is still in the room (minor) | accepted | none |
| 28 | 206.1-209.6 | they advance slowly; his tail runs into her open mouth (minor) | accepted | if ever retaken: "her mouth stays closed" |
| 29 | 212.16-220.12 | the mousehole is two mice wide (minor) | accepted | none |
| 43 | 322.167->322.200 | her head and torso flip in one frame as she turns away (minor) | accepted | none |
| 46 | 347.0-351.9 | she drifts behind the grass without stepping and giggles at us (minor) | accepted | if retaken: "she stays standing in the same place in front of her doorway" |
| 47 vs 49 | - | the burrow's layout differs (minor) | accepted | none |
| leftovers | see Beats fixed | the minors in that table's outcome column (5 7 11 15 18 20 23 31 32 34 35 38 40 41 47 48) | all minor | none |

## Lessons for this film
- Naming a prop that must not appear brings it in: "no spoon appears" (23) put a stick in her paws; "the spot where it
  lay stays bare" (5) brought a second nut to fill it. Draw the held state (5: the nut already in her paws).
- A fall lasting under a second in a 7-9 s clip fails: Omni fills the rest by hanging, growing or floating. Draw the
  end of the action (the mice already on the floor) and hold it (27).
- A tiny figure is drawn at her sheet's size: "the camera follows close behind" made her a giant (44); no sheets kept
  her small; without a sheet keep a size phrase and don't list details too small to see (round 4 swapped in a near,
  big mouse to show them).
- A huge figure beside a small one shrinks to sheet size; show only part of it (the back of the cat's head from low
  behind, 40).
- An object in the keyframe comes back once the action is spent (37's dish twice): redraw the aftermath without it.
  Say where a falling thing ends ("every raisin that drops ... stays on the floor") or it plays backwards.
- Say where things go: "near side" of the plate was read as his side (23); "the left half, nearest his cousin" worked.
- A long creep collapsed the apron (18); "looks around her home" moved her and grew the bed (47): give one short
  action, end on something still moving.
- A shrink at a cut (25->26) went away with a new angle that shares no size reference.
- The safety filter refused one clip of the fall (27, round 3); one re-run filled it.

## Listen
No names or words were flagged in this film's narration; it has no pronunciation guide and no voice takes.

## RedNote version (Chinese only)
- `experiments/town-country-mouse-zh-dub` v4 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with
  Chinese captions and the Chinese title only (`paperwing/runs/pw_town_country_mouse_dub_zh.json`), 6:12, +$0.78 over
  the film (spend.json total $123.62). The picture is the film's own; each scene lasts its slice of the dub's
  One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 4, 0.43 s).
- Listen: 吱 (beats 8, 36; guide 吱一声 = 知一声) for the owner's ear; 只不过 as zhǐ (30) and 瞟 as piǎo (24) by pitch.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
