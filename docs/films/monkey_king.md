# 美猴王出世 / The Monkey King Is Born (films/pw_monkey_king v6)

State: films/pw_monkey_king v6 (2026-12-18), total $170.72 (+$36.08 in the dense-recheck fixes, over the posted v3's
$134.64). Mandarin narration with bilingual captions, the golden Stone Monkey recast, 48 beats (beat 48 ends at 395.47;
the end card runs to 399.0). Fix manifest: paperwing/runs/pw_monkey_king_golden.json (budget_usd 194). Do NOT use
pw_monkey_king_long_fix.json: it is the older ash-grey film's. The manifest's `motion`/`visual` maps hold the wording of
every beat's film take except three that were put back: 26 (holds round 4's inside-the-cave visual and motion, plus
`"cast": {"26": ["stone-monkey"]}`), 32 (holds round 4's refused redraw, plus `"cast": {"32": []}`) and 43 (holds round
1's motion, the take that grew a tailed Gibbon). The film's 26 and 32 are round 1's takes, keyframe and clip; its 43 is
the posted film's. Character ids: `stone-monkey`, `mountain-monkeys` (the troop), `long-armed-gibbon`.
Experiments and versions:
- monkey_king-long (@31 -> films v2, the ash-grey long film), monkey_king-golden (@4 -> films v3, the posted film).
- monkey_king-dense-r1: v3 round 1 ($17.71: 26 clips, 10 keyframes; 20 and 32 refused by the safety filter), v4 re-run
  ($1.28: 20 and 32 made, render); v5 round 2 ($10.01: 14 clips, 10 keyframes; 31 and 32 refused), v6 re-run ($0.78:
  31 made, 32 refused), v7 put back 32@4k, v8 render; v9 round 3 ($4.72: 7 clips, 2 keyframes, render); v10 round 4
  ($1.54: 2 clips, 3 keyframes; 32 refused), v11 re-run (32 refused again), v12 put back 32@4k, v13 render, v14 put
  back 26@4k, v15 render, v16 verdict pass (Claude). Promoted as films v4.
- films v5: beat 43 put back from films v3 (task=take `43@3`). monkey_king-final: v1 a render of films v5 (free), v2
  verdict pass (Claude) -> films v6.

Film times below are the same in the posted film and every version since (no line changed). Beat 21's clip plays about
0.3 s later than beat start + clip time.

A next round: start a NEW experiment id from films/pw_monkey_king (`-f from=films/pw_monkey_king`). A run on
monkey_king-dense-r1 or monkey_king-final continues from that experiment's own latest version and ignores `from`;
dense-r1@16 still has round 1's failed 43. A render after further put-backs on films/ needs its own new id too. Since
commit 9c0f0fc `"cast": {"N": [...]}` sets beat N's characters (`[]` sends no sheets); like `motion` it remakes nothing
unless N is in the retake list. `"voice_takes": {"6": 3}` makes three spare takes of beat 6 on every run (~$0.06, kept
aside); drop it if they are not wanted.

## History
- Posted film: films v3. Four inspectors watched every frame (beats 1-12, 13-24, 25-36, 37-48): 51 findings, 19
  blockers (3 8 11 17 20 21x3 23 26x2 29 30 32x2 33 38 46 47), 14 should-fix, 18 minor.
- Round 1 (v3+v4): retake `3 6 8 9 11 13 16 17 20 21 22 23 25 26 29 30 31 32 33 34 35 36 38 42 43 45 46 47`, redrawn
  6 9 25 26 30 31 34 35 36 45. Passed 3 6 8 16 17 20 22 23 25 42 47; accepted 35 and 46; 43 to be put back.
- Round 2 (v5-v8): retake `5 9 11 13 21 24 26 29 30 31 32 33 34 36 38 45`, redrawn 5 9 21 24 26 30 31 34 36 38.
  Passed 9 11 13 24 29 30 31 36 38 45; 32 refused twice, round 1's take put back.
- Round 3 (v9): retake `5 11 21 26 32 33 34`, redrawn 26 34, `"cast": {"32": []}`. Passed 5 11 21 (kept) 33.
- Round 4 (v10-v15): redraw 26 32 34. 34 passed; 32 refused twice; 26 failed, round 1's take put back.
- The rule kept throughout: he is the only golden monkey, and never bigger than the grown monkeys beside him.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 3 | 15.65-22.64 (19.17-20.72) | Moon forms from shards and mirror-flips (blocker) | R1: "one whole silver crescent moon rises slowly from behind the hills on the right... keeps its shape and facing the whole time; only ever one sun and one moon". | Passed R1. Minors left: day sky blue, not gold; two crescents top right in the 3->4 dissolve (23.0-23.25). |
| 5 | 30.74-38.84 | At 5->6 the stone turns from tall ochre halves in a V to b6's broad grey ones (should-fix; found in the R1 check) | R2 redraw: a broad, rounded, holed grey stone like b6/b7: colour fixed, but the halves still part as tall spires and the egg rolled into the caption band under 滚出一个圆石蛋 (should-fix). R3 motion only: halves "part only a little and stay standing upright side by side"; the one egg "comes to rest on the grass at the foot of the gap... in plain view to the last frame". | Passed v9. Left: see Still open (5->6 shape). Minors: the egg rests at the top of the caption shade; it rolls ~3 s before 滚出. |
| 6 | 38.84-49.46 | Stone and sky don't match 7's (should-fix) | R1 redraw: a full landscape, broad grey holed halves like 7's, a small cracked egg; "exactly as tiny as in the first frame and never grows". | Passed R1. Minor: the shell is there at the end of 6, gone in 7. |
| 8 | 60.20-67.57 | The newborn grows to a juvenile and shrinks back at the cut (blocker) | R1: "The character sheet shows him grown up; here he is a newborn... exactly as small as in the first frame... never grows". | Passed R1. |
| 9 | 67.57-76.61 | Bows only to the stone, not to the four directions (should-fix) | R1 redraw copied 8's framing; the clip zoomed in 2x to sheet size and faced the stones: worse than posted (blocker). R2 redraw: a wide view from the summit edge, the stone behind the camera, him small in profile facing the mountains; motion with the newborn sentence and "shuffles round on his knees, his whole body turning together, and bows to the next side". | Size fixed (passed v8). The four directions are still not shown: Still open. |
| 11 | 84.71-93.15 | One-frame face snap (89.37, blocker); ignores keyframe; beams whip; tear-like streaks | R1: all four fixed, but the fruit jumped from the stone to his paw in one frame (89.38, blocker). R2: "The fruit stays in plain view on the stone until his paw closes on it; there is only one fruit": fixed, but the beams faded before he ate (should-fix). R3: the beams "keep shining bright", "and only then do the beams slowly grow dimmer". | Passed v9 (drink, eat, dim, in the line's order). Minors: 2-frame paw smear (88.73); four beams overlap in the 10->11 dissolve. |
| 13 | 101.70-108.31 | A dragonfly melts into the swinging monkey's face (106.45-106.75, should-fix) | R1: fixed, but two dragonflies fused over his brow (105.85-105.95, should-fix) and one lay on his crown. R2: "Five dragonflies... in the open sunlit air on the right... none comes near a monkey's head or lands on a monkey". | Passed v8. Minors: one hovers just over his crown (106.1-106.9); he is the big chestnut's size (keyframe). |
| 16 | 122.48-130.18 | A white cloudy blob swells on a monkey's chest twice (should-fix) | R1: "No mist, breath or white cloud appears on any monkey and every coat keeps its colour". | Passed R1. Minor: wind ribbons cross the troop (123.4-124.4, 128.1-129.0). |
| 17 | 130.18-137.05 | He slides forward and swells; two golden monkeys at the dissolve (blocker) | R1: he stays second from the right, "never moves forward or grows, and he is the only golden monkey". | Passed R1. |
| 20 | 153.86-160.51 | A fifth monkey clones and merges (blocker) | R1 (refused once, made on the re-run): "only the four brown monkeys of the first frame the whole time; each stays on its own rock". | Passed R1. Minor: splash drops cover the grandfather's face (156.6-157.4, 159.6-160.4). |
| 21 | 160.51-168.92 | Treadmill, a leap onto a friend's back and back; a monkey pops in (164.58), a little one vanishes (165.13) (blockers) | R1 motion: treadmill gone, but a little one swelled into a big back-view monkey and a newcomer leapt the stream (blockers). R2 redraw: five monkeys in profile, two pulls, him on the top ledge: a third little one faded in at 165.9 for 3 s once both pulls ended (blocker). R3 motion: pull one after the other, "once a little one is up, the rushing water below its boulder stays empty". | Kept v9, the best of three takes. A ghost is left after the line: Still open. |
| 22 | 168.92-176.17 | He grows from 0.20 to 0.30 of the frame (should-fix) | R1: "exactly as big as in the first frame, no taller than the brown monkeys beside him, and never grows". | Passed R1. Minors: tail tip against a cheek; a baby fades in on a back in the 22->23 dissolve (accepted). |
| 23 | 176.17-182.19 | Opens on a giant King (should-fix); a tan monkey pops up and hangs mid-air (178.08-178.95, blocker) | R1: "Starting from the first frame's poses... none appears, leaps out or leaves; nobody walks". | Passed R1. He points at the falls, not the sea (fine). |
| 24 | 182.19-190.40 | Once 23 was fixed, 24's King was 1.3-1.4x the troop, a jump at the cut (should-fix) | R2 redraw: crouching at the troop's end, head below the standing monkeys'; a "lanky grey-brown youngster" (a cream-faced one had come out golden); "no bigger than the grown monkeys". | Passed v8. Minors: they call again under 谁也不敢动; plain backdrop; two Kings half-seen in the 24->25 dissolve. |
| 25 | 190.40-196.50 | A golden cream-faced juvenile in the troop (should-fix) | R1 redraw: each troop member named by a dark colour. | Passed R1. |
| 29 | 219.02-228.27 | Teleport and size pop (225.79, blocker) | R1: pop gone, but a one-frame snap from three-quarter to facing us (222.33, blocker). R2, keyframe kept: "walks straight toward us... facing us the whole time... his body never turns". | Passed v8. Minors: tail swaps sides as he stops (224.72-224.95); the hall is never shown wide. |
| 30 | 228.27-237.30 | Stove vanishes and returns, a bench appears, pose jumps (blocker); no water curtain (should-fix) | R1 redraw with the curtain, "every stove... stays": objects held, but he jumped from sitting to standing in one frame (235.17, the action ran out; blocker) and turned in one frame (229.28). R2 redraw already turned to the bed: "leans over the stone bed and pats its straw mat... never turns round". | Passed v8. Minor: little movement. |
| 31 | 237.30-247.13 | A golden-ochre monkey in the troop (should-fix) | R1 redraw: the "lanky chestnut youngster" came out orange-ochre. R2 redraw: youngster and the "none golden, yellow, ochre or cream" clause dropped; four deep-brown monkeys named (refused once, made on the re-run). | Passed v8. Minor: his tail passes behind him on the opening hop. |
| 33 | 255.43-263.28 | The baby fades out of the mother's arms twice (blocker); the left half frozen (should-fix) | R1: baby held, but the tan bench monkey split in two (263.05-263.55) and snapped back (259.70) (blocker). R2: "the two on the stone bed bounce" made the mother dance and the baby melted three times (256.47, 260.93, 263.20; blocker). R3: names each mover; the mother "stays sitting... both arms wrapped round her one small baby... never stands, lifts her arms or lets go". | Passed v9. Minors: a floor monkey's limbs tangle (259.18-259.48); two figures frozen mid-stride; King ~1.3x the nearer monkeys (keyframe). |
| 34 | 263.28-272.28 | 34-36 one framing, the falls outside instead of a curtain (should-fix) | R1 redraw: framing and veil fixed, King 1.7x the monkeys (blocker). R2 "no taller than that monkey": the anchor was drawn small, King 2x, and the picture copied 33 (blocker). R3 elders on the top step, "all three heads at the same height": King = elders, but a second golden monkey below the dais, a headstone throne, a small crowd (should-fix). R4 redraw: fur described positively, "every monkey on the floor is far darker than the Stone Monkey", the nearest "as big as the two elders", "one rough-hewn slab of faceted grey rock". | Passed v13. Gestures and back row: Still open. |
| 35 | 272.28-280.69 | Near-still for 8.4 s, nobody bows (should-fix) | R1 redraw from low behind kneeling rows, all bow together. | Accepted R1: they bow, then rise to hail him. King ~1.3-1.6x the back row (accepted). |
| 36 | 280.69-288.78 | Same framing as 34-35 (should-fix) | R1 redraw: framing fixed, the throne changed design (should-fix). R2 redraw: "the same tall pale grey throne... high, plain, rounded back and broad blocky stone arms". | Passed v8. Minor: throne looks 1.5x bigger across the 35->36 dissolve. |
| 38 | 298.04-306.95 | One-frame flash: the tree goes bare and the light jumps (304.15, blocker) | R1: "the tree keeps its pink half and its golden half and the warm light stays the same": flash gone, but a ghost became an extra monkey (299.92) and melted away (303.40-304.47) (blockers). R2 redraw "no bigger than the grown monkeys sitting beside him"; motion "stay sitting peacefully exactly where the first frame puts them". | Passed v8. King ~1.35x at his depth: Still open. Minor: a ninth monkey walks in (298.9-300.0). |
| 42 | 332.80-342.51 | The Gibbon's hand sweeps over a mother's face (340.45-340.55, should-fix) | R1: "keeps his long arm stretched out, pointing at the far sea, to the last frame... touches no one". | Passed R1. |
| 45 | 358.31-367.06 | King 1.8x the monkeys (added for the size rule) | R1 redraw: size fixed, but the pole jumped and the scene rewound (363.22, blocker). R2, same keyframe: "holding the bamboo pole upright, its end in the sand... never lifts it". | Passed v8. |
| 46 | 367.06-374.88 | The raft is poled in place for 5.9 s (blocker) | R1: "From the very first frame the raft glides slowly and steadily straight away". | Accepted R1: still for ~3.5 s, then recedes (should-fix left). |
| 47 | 374.88-384.07 | The raft drifts back toward the cliff and grows (blocker) | R1: "drifts slowly straight away from us into the glittering path under the low sun, growing smaller... never turns toward the cliff". | Passed R1. Minors: a diagonal course; two rafts in the 46->47 and 47->48 dissolves. |
| 26 | 196.50-204.48 | Level glide, lands in the pool, body breaks up, the tail alone stands in the splash (blocker); a golden juvenile left on the rock (blocker) | R1 redraw, troop in dark colours: juvenile gone; 1.4 s hang, dive into the pool, tail alone ~0.3 s. R2 redraw from behind, alone: tail alone 1.3 s. R3 side view on a ledge, "no pool", "never hangs in the air": water drawn at the curtain's foot anyway, tail alone 0.6 s. R4 from inside the cave, only his sheet: the clip opened on the character sheet (196.73-197.43), then a flat digital-cartoon place beside the falls, a one-frame flip (199.90) (blockers). | Not fixed: round 1's take put back (26@4k). Still open. |
| 32 | 247.13-255.43 | Ghost swaps, merges, the timid pair teleports back outside (blockers) | R1: refused, made on the re-run (v4): all end inside; a 0.1 s swap and two tangles. R2 motion with an empty landing place: refused twice. R3 no sheets (`"cast": {"32": []}`): passed the filter and stayed on model, but the tan monkey vanished, the shot reset to its keyframe, a fifth monkey appeared (blockers). R4 redraw: refused twice. | Not fixed: round 1's take put back (32@4k). Still open. |
| 43 | 342.51-349.61 | The tear fades without a wipe; the paw snaps up (minor) | R1: the wipe came, but a ghost arm and tail faded in and the Gibbon turned into a tailed macaque (344.43-349.20, blockers): the troop sheet pasted in. | Not fixed: the posted take put back on films (43@3). Still open. |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 9 | 68.0-75.9 | He bows three times, all to the right, never turning to the other three directions the line names (朝着东南西北四个方向). Then he turns to us arms flung wide with a big grin (74.6-75.6), joy more than reverence. | Owner's call (reported). The posted film had the same fault; a turn was asked for in R2 and not played. | No tested picture fix; the recheck advised against another take. Any retake keeps "The character sheet shows him grown up; here he is a newborn" (without it he grew 2x). Do NOT redraw with the stone in view (he bows to it), and do NOT repeat R2's "shuffles round on his knees, his whole body turning together". The other way is a line change (it re-records the narration). |
| 21 | 168.52-169.45 | After the line ends, a third little monkey fades up out of the stream at the left boulder, takes a paw and starts climbing; the dissolve into 22 carries it out (should-fix, borderline blocker). | Owner's call (reported); best of three takes. | One motion-only retake (~$0.64), keeping it only if clearly better: "For the first half of the shot the big cocoa-brown monkey on the left slowly pulls its little one up... Only in the second half does the big chestnut monkey on the right pull its own little one up... reaches the top of its boulder only at the very end of the shot... The rushing water at the foot of both boulders stays empty to the last frame, and no monkey comes out of it." (untested). Cause: idle time. Do NOT go back to both pulls together (R2: 3 s pop-in). |
| 26 | 199.9-202.8 | Round 1's take: he springs, hangs in the air ~1.4 s (200.0-201.4), dives head first into the pool, breaks up (201.87-202.13), only his tail shows (~0.3 s, 202.13-202.43), then a big splash covers it. The troop watches, as in 25. | Owner's call (reported). Four new takes from four keyframes were worse. | The recheck does not recommend another paid attempt. The manifest now holds R4's inside view and `"cast": {"26": ["stone-monkey"]}`, while the film has R1's keyframe: check the dry run before any retake. If tried, it needs R4's inside-view keyframe (with no water at the curtain's foot) checked before the clip. Do NOT: any outside view (every one drew water below the curtain and he dove into it); "does not land in the pool, does not break apart" (Omni did both). |
| 32 | 251.03-253.20 | Round 1's take: on landing the reddish monkey's tail sweeps the pale-cream one's face (251.03-251.37); a second pale-cream monkey fades in while the first turns brown (252.87-252.97, 0.1 s); heads tangle (253.03-253.20). Ends with all four inside, as the line says. The picture runs ~2 s ahead of the line. | Owner's call (reported). Nine refusals in all (four before this round, then v3, v5, v6, v10, v11); only two requests got through: R1's re-run (this take) and R3's no-sheet take (worse). Refusals are not billed. | Leave it unless the owner asks. If asked: one run of the manifest as it is (R4's redraw, no sheets); if refused, keep the film's take; never loop. Do NOT reuse R3's motion on this keyframe ("land on the empty dry floor on the right": there is none, and the reddish one landed on the tan). |
| 34 | 263.28-272.28 | He points a finger to within a finger's width of an elder's nose (268.20-268.78), holds up a V sign (268.86-270.28) and gives a thumbs-up (271.78-272.15): modern gestures. The back row is ~1.45x smaller than him and the elders. | Owner's call (reported). The back row matches 33 and 35; the gestures are new in this take. | For the gestures, a motion-only retake from the v13 keyframe: "lifts one open paw, palm up... his fingers stay together; he never points, never holds up fingers and makes no thumbs-up". Keep the films v6 take if not better. Do NOT spend a retake on the back row. |
| 43 | 343.8-344.65 | The posted take: the tear on his cheek fades while both paws are down, then his paw shoots up to his chin in ~3 frames; the Gibbon's arm stays on his shoulders. (The round-1 recheck described this take as "he wipes his cheek"; the first inspector saw no wipe.) | Owner's call (reported); R1's take broke the Gibbon. | If the wipe is wanted: R1's motion (in the manifest; it made the wipe) with `"cast": {"43": ["stone-monkey", "long-armed-gibbon"]}`, so the troop sheet (no troop is in this shot) is not sent (untested). Keep the films take otherwise. |
| 48 | 384.6-395.5 | The monkey sitting between the stone halves, seen from behind, has light ochre fur: at a glance a second golden monkey on the peak while the King sails away. | Owner's call (reported); a minor never retaken (in the keyframe). | Redraw + retake (~$0.92): describe the troop's fur positively ("dark chocolate-brown, chestnut and smoky grey-brown, every one far darker than the Stone Monkey; the one between the stones dark chocolate-brown"), as 34 R4 did. Do NOT add "none golden, yellow, ochre or tan": that list drew a golden and an ochre monkey (31 R1, 34 R3). Optional, untested: `"cast": {"48": ["mountain-monkeys"]}` (he is only a speck on the raft). |
| 38 | 298.04-306.95 | He is ~1.35x the monkeys at his depth. | Should-fix, a careful look only; accepted. | Only if asked: the head-level cue that worked in 34 ("sits on the grass between two big, full-grown dark-brown monkeys, his head level with theirs and a little smaller"), with no rock under him. |
| 35, 33 | 255.43-280.69 | The King is ~1.3-1.6x the troop around him. | Accepted (R1); 34 now matches. | None unless the owner asks; then all three together. |
| 46 | 367.6-370.6 | He poles for ~3.5 s while the raft stays put, then it sails away. | Should-fix, accepted R1. | If wanted: redraw seen from behind, the raft already out on the water. |
| 5->6 | 39.0-39.35 | The tall narrow stone halves dissolve into 6's squat broad halves. | Should-fix, accepted: only a redraw of 6 (which passed) would fix it. | None. |
| 2-7 | 8.92-60.20 | Stone continuity: 4's narrow mossy stone dissolves into 5's broad bare grey one (30.9-31.35); the moon breaks up in 4 (26.05-27.35). | Minor; 4 not retaken. | If 4 is redrawn: the same broad rounded holed grey stone as 5. |
| 31->32 | 247.13 | 32's four monkeys are not 31's four (a pale-cream one appears, the baby is gone). | Minor; 32's prompts can't change (filter). | None. |
| 18, 19, 27, 37, 39, 41 | various | 18: no flinch at the thunder. 19: body jumps three-quarter to front, tail pop (148.83-149.03). 27: no iron bridge in view. 37: opens off its keyframe under the dissolve. 39: a monkey and a peach pop in at the right edge (307.6-307.95, 312.88). 41: no sorrow on the troop's faces. | Minor, never retaken. | None. |
| passing takes | see Beats fixed | The minors left in the takes that passed. | Minor. | None. |

## Every-frame watch (2026-12-29, films v6; nothing remade)
Eight Claude inspectors read all 11,969 frames of the render, about six beats each, without this ledger. They would
remake 13 of the 48 beats; every one was then looked at again on the render. The film is posted and was the best
received of the batch: the list is for the next films, and for this one only if the owner asks.

| beat | film time | what a viewer sees | known before? |
|---|---|---|---|
| 2 | 9.62-10.40 | Bare branches poke in at both edges and sprout into two big pine boughs in under a second. | New |
| 6 | 38.93-39.60 | The egg is already open with the monkey awake inside when the picture arrives: egg becomes monkey is never shown. | New (R1's redraw asked for a cracked egg) |
| 10 | 76.9-84.7 | The golden light comes out of his forehead, above his open eyes, and is already there when the shot opens. The line: 眼里射出两道金光. | New (11's beams start at his brow too) |
| 17 | 131.8-137.0 | The rain falls for ~0.6 s, then every drop hangs still for 5 s. The line: 大雨哗啦啦地落下来. 18's rain hangs still too. | New |
| 18 | 137.05-144.36 | Thunder, and no little monkey burrows into anyone's arms; the babies sleep on. | Listed as a minor |
| 27 | 204.48-212.08 | The falls crash into a wide pool inside the cave. The line: 里面竟然没有水. | New |
| 35 | 273.8-280.6 | The crowning is a nod: backs stay upright, and the rest is nearly still. | Accepted in R1 |
| 37 | 289.4-290.7 | Low in the frame, the middle brown monkey changes into another, lighter one. Quick and easy to miss. | Partly (opens off its keyframe) |
| 21, 26, 32, 43, 46 | see Still open | The little monkey from the stream; the dive into the pool; the pale monkeys' swap; the tears that dry unwiped; the raft that barely leaves. | Still open above |

Should-fix, not worth a remake alone: the stone is a different rock in nearly every beat of 2-7; 3's "by day" sun on a
night sky; 7's legs hidden by the caption on 胳膊腿儿一个不少; 13's dragonfly splits in two (105.70-106.10); 15-18 hold one camera and
sleeping smiles for 29 s; 39 a monkey rises from the rock (307.62-308.05); 47 he faces the cliff and the peaches are gone.

For the next films: a big moment needs its **before** in the keyframe (the egg closed, the eyes shut, no beams yet), or
the clip opens with it already done. Rain, leaves or wind painted into a keyframe stay hanging there: 16, 17 and 18 all
have them (untested: a keyframe with a wet, dark sky and no drops, the rain asked for in the motion prompt).

## Clip edits test (2026-12-29; nothing promoted)
Eight finished clips with one clear fault each, one edit each through Omni's `edit` task (`"edit_clips"`,
ARCHITECTURE.md, Deviations): `experiments/monkey_king-edit-posted` v1 (the posted cut's clips, from v3) and
`experiments/monkey_king-edit-final` v1 (the current cut's, from v6). $5.98 for 76 s of clips. Every edited clip was
laid beside its original in stills.

| beat | asked for | result | remakes the same fault took before |
|---|---|---|---|
| 16 (v3) | remove the white puffs and swirls | **Fixed, the rest kept** | 1 |
| 21 (v6) | remove the third little monkey near the end | **Fixed, the rest kept** | 3, never fixed |
| 10 (v6) | the beams from his eyes, not his forehead | Fixed, but from 7.2 s the beams swing off the sky onto the stone, and his eyes are white discs | not tried |
| 48 (v6) | the small golden-looking monkey dark brown | Fixed, but the pale elder in front turned dark brown too | not tried |
| 13 (v3) | no dragonfly in front of a monkey | Not fixed: one still crosses the swinging monkey's face (4.75-4.92) | 2 |
| 17 (v6) | the rain keeps falling | Not fixed: thicker drops, hanging just as still | not tried |
| 29 (v3) | a steady walk, no jump | Not fixed: the jump at 6.8 s went, a bigger one came at 8.04 s | 2 |
| 38 (v3) | the tree full and the light steady | Not fixed: bare branches (6.12-6.38) and the light change still there | 2 |

What it says: an edit takes something out of a clip, or recolours it; it does not change how things move or when. It
costs a tenth more than a new clip ($0.079 a second against $0.071 over this film's 225 clips). 21's edited clip is there if the owner ever wants beat 21 mended.

## Lessons for this film
- The sheet shows him grown: in newborn beats say "The character sheet shows him grown up; here he is a newborn" (8,
  11, 9 R2). Without it, 9 R1 zoomed to sheet size.
- Size against a neighbour: "no bigger than that monkey" was met by drawing the neighbour small (34 R2). A positional
  cue ("all three heads at the same height") plus neighbours pinned full-grown held him (34 R3); then pin the nearest
  crowd to them too, or the crowd shrinks (34 R4).
- A colour exclusion list invites the colour: "none golden, yellow, ochre or tan" drew a golden and an ochre monkey
  (31 R1, 34 R3). Positive dark fur and "far darker than the Stone Monkey" worked (31 R2, 34 R4).
- Idle time makes pop-ins and rewinds: once the action is spent Omni replays the keyframe with a new figure (21 three
  times, 30 R1, 45 R1, 32 R3). Stagger the actions to fill the clip and end on a held pose.
- A turn gives a one-frame flip (29 R1, 30 R1): draw him already turned, "facing us the whole time... never turns".
- The leap into the waterfall: with water anywhere below the curtain, Omni dives under it and the body breaks up (four
  takes); the image model drew that water through "no pool" three times. The inside view opened on the sheet (26 R4).
- "Bounce" on a bed made the mother dance and drop her baby (33 R2); name each mover and keep her seated, baby gripped.
- A prop stays in plain view until the paw closes on it (11 R2); order the actions as the line does (11 R3).
- The troop sheet pasted in turned the Gibbon into a tailed macaque (43 R1): leave out sheets of anyone not in the
  shot (`cast`).
- A light cycle inside one shot became a hard cut (38): "the warm light stays the same to the last frame".
- Travel: the raft away from us and shrinking in the sun's path held (47); "from the very first frame" only shortened
  the poling in place (46).
- 32's safety refusals are intermittent and come back with any new wording; a no-sheet request got through once.

## Listen
- 石猴 is spoken in beats 7 (49.46-60.20), 8 (60.20-67.57), 12 (93.15-101.70), 19 (144.36-153.86), 25
  (190.40-196.50), 31 (237.30-247.13), 34 (263.28-272.28) and 36 (280.69-288.78). Beats 31 and 36 play voice take 1,
  chosen on 2026-12-15 because it reads 石猴 with two rising tones (other takes read 猴 flat, heard as 时候). The others
  are not recorded as checked by ear; these rounds recorded no narration.
- Chosen earlier by pitch: beat 4 take 1 (辟 pì), 12 take 6 (和 hé), 22 take 7 (源头). 42's 通背猿猴 has a
  pronunciation-guide entry (通背 = 通贝).

## RedNote version (Chinese only)
- `experiments/monkey-king-zh-only` v2 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions
  and its Chinese title only (`paperwing/runs/pw_monkey_king_zh_only.json`, `"captions": "zh"`), 6:39, $0. Its picture
  and narration are the film's own.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
