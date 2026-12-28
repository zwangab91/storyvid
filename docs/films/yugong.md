# 愚公移山 (films/pw_yugong v3)

State: films/pw_yugong v3, total $136.37 (+$22.34 in the dense-recheck fixes, over the posted v2's $114.03). Chinese
narration, 46 beats (beat 46 ends at 378.29). Fix manifest: paperwing/runs/pw_yugong_long_fix.json (budget_usd 163;
pronunciation "太行 = 太杭; 夸娥 = 夸鹅"; use_voice_take {"7": 1}; a five-entry `recast` from earlier rounds that redrew
no sheet here; cast {"40": ["kuae-son-first", "kuae-son-second"]}). Experiments:
- yugong-long (@25 -> films v2, the posted film).
- yugong-dense-r1: v1 round 1 ($14.84: 21 clips, 13 keyframes); v2 round 2 ($5.80: 9 clips, 4 keyframes); v3 round 3
  ($1.14: 2 clips, 2 keyframes); v4 round 4 ($0.57: 1 clip); v5 put-back of beat 40 from v3; v6 the free render, which
  also set scene 40's stored cast, motion prompt and reference mode back to round 3's (the take on screen); v7 verdict
  pass (Claude). Promoted as films v3. There is no yugong-final experiment.

Film times are the posted film's beat ranges; the times of each fault are from the render that showed it.

A next round: films v3 is yugong-dense-r1's latest version, so either continue it or start a NEW experiment id from
films/pw_yugong. A run on an experiment that already has versions continues from its latest version and ignores
`from`; a render after put-backs on films/ needs its own new id. Since commit 9c0f0fc a fix manifest's
`"cast": {"N": ["id", ...]}` sets beat N's characters (`[]` sends no sheets); like `motion` it remakes nothing unless N
is in the retake list. A changed `visual` redraws its beat even when it is not in the retake list. Standing notes for
this film: don't recast the boy without the owner (it redraws all his beats); use the house opening, never an
artist's name, in any visual.

## History
- Posted film: films v2. Inspectors watched every frame (beats 1-12, 13-24, 25-35, 36-46): 48 findings, 10 blockers
  (6, 8, 14 twice, 15, 16, 24, 37, 40, 42), 13 should-fix, 25 minor (20's wave later raised to should-fix). Round-1
  plan: 28 fixed, 20 accepted.
- Round 1 (cc65d56, v1): 21 retakes, 13 redrawn (2 6 8 13 15 16 20 22 24 38 40 45 46), 8 motion only (5 14 19 27 35
  37 42 44). Passed: 2 5 6 13 15 16 20 24 27 44 45 46. Again: 8 14 19 22 35 37 38 40 42.
- Round 2 (ed2c5ba, v2): retake `8 14 19 22 35 37 38 40 42`, redrawn 8 19 22 40. Passed: 8 14 19 22 35 37 38. Again:
  40 42.
- Round 3 (942b019, v3): 40 and 42 redrawn. 42 passed; 40 walked away for real but stayed big (should-fix).
- Round 4 (fd514d6, v4): 40's clip only, with no sheets: worse. 40@3 put back (v5); manifest back to round 3's
  wording and cast (fddac49); v6 render, v7 pass, promoted. The recheck advised no more retakes of 40 (five takes).

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 2 | 11.91-23.04 | no old man; chimney smoke, a tree and lit windows under the caption (should-fix) | R1 redraw: closer view, the man at the gate a full figure about a quarter of the picture's height; he stays where he stands, the same size, only tips his head back; no smoke, trees or lit windows. (Beat 2 has no cast: the man comes from the text alone) | passed v1. Minors: no topknot, a big nose; legs under the caption |
| 5 | 40.44-52.09 | the grandson's arm passes through his pole 48.13-48.25 (should-fix) | R1: he cheers only with his free hand, the pole on the same shoulder, steadied by one hand | passed v1. Minor: the elder son's hammer floats 46.8-49.3 (in the old take too) |
| 6 | 52.09-64.83 | the mound under the captions 52.6-64.8 (blocker; a "wide shot from a little above" had already failed); the wife's walking stick appears (6->7, minor) | R1 redraw: a low view at the mound's height, the mound centred, near and large, its top just above the halfway line; the wife "nothing in her other hand and no walking stick" | passed v1. Minors: the mound's lower half still under the caption; the props are missing in this one shot (grandson's pole, second son's spade, Yugong's staff) |
| 8 | 70.02-76.12 | a pale seam band down the right edge, in the keyframe, 70.4-76.1 (blocker); two men holding one staff (minor) | R1 redraw: mountain, sky and fence run unbroken to the right edge, "no seam, pale band or faded strip"; Yugong holds his own staff: a narrower seam (~35 px at the right edge) remained. R2 redraw: the mountain ends well inside the picture, the right edge is open amber dusk sky above the fence and a bush, "all painted in one piece" | passed v2. Minors: the mountains change across 7->8; the props are not on the ground as asked (consistent with 7 and 9) |
| 13 | 111.42-116.52 | a European half-timbered house with a patched roof (should-fix) | R1 redraw, one clause: "her small Chinese farmhouse of plain mud walls under an even straw thatch (no exposed timber frame, no diagonal braces, no patched roof, no chimney)" | passed v1. Minor: leftover timber posts, braces and roof patches, as in 12's house (changing it means redrawing 12 and 13 together) |
| 14 | 116.52-124.02 | Yugong teleports 122.117->122.150 (blocker); the spade doubles, vanishes and changes hands 121.2-121.3, 122.45-122.62 (blocker); a rubber arm 121.2-122.1 (should-fix) | R1: no head pat; everyone stays where he stands, Yugong at the back; the second son bent over his one spade, "there is only one spade": a branch faded in at 118.37 and stayed. R2: the same plus "The sky above them stays clear and empty: no tree, branch or leaves grow into the picture and nothing new comes in at its edges" | passed v2 |
| 15 | 124.02-130.20 | treadmill 124.6-130.2 (blocker) | R1 redraw: walking toward a still camera down a winding path, the mountains far behind, full figures a third of the frame high, still walking at the last frame | passed v1 |
| 16 | 130.20-136.42 | treadmill 130.8-136.4 (blocker; earlier film rounds had failed it sideways, toward and away) | R1 redraw on 9's recipe: exactly from the side, all five in profile facing right, mid-step, tall grass, rocks and thorn trees close behind to glide past | passed v1. Minor: upright and smiling, not "heads bowed" |
| 19 | 150.12-155.22 | stones dribble onto the ledge 150.6-155.2 (should-fix); the splash surges over the ledge (minor) | R1: the last stones drop in the first moment, nothing more falls, no water over the rock: same faults, plus the splash vanishing into dry rock at 152.767. R2 redraw (the picture was the cause): all five at the lip facing the sea, baskets upside down held out over the drop, every basket empty, nothing falling, clean bare rock; the splash out on the sea | passed v2. Minors: baskets held a body-width back from the edge; the splash widest beside the cliff foot 150.6-151.3 |
| 20 | 155.22-161.05 | a Hokusai-like clawed wave (minor, raised to should-fix; its prompt named an artist) | R1 redraw: a big rounded wave "like the waves in old Chinese ink paintings, not a tall hollow curl, no claw-like fingers of foam", no people; it rolls in, breaks, the sea settles | passed v1. Minor: spray strips 157.35-158.1 |
| 22 | 167.53-178.93 | a tooth gap under "new front tooth grown in", ~175.5-178.9 (should-fix) | R1 redraw: the boy nearest us, half the picture's height, "a full, even row of upper front teeth and no gap": the gap plainer (his sheet draws it). R2: "smiling widely at his mother with his lips closed, no teeth showing" (the wording that hid the gap in 25 27 28 46) | passed v2: lips not closed, but the upper teeth show as a full even row with no gap. Owner's call left (Still open) |
| 24 | 192.79-202.78 | the stick and hand snap in one frame at 197.867 (blocker); a style shift (its prompt named an artist) | R1 redraw in the house style: 智叟 a third of the frame high by the river bend, walking toward a still camera, stick in one hand at his side, tapping the path | passed v1. Minors: the stick changes hands across 24->25; his cap reaches the top edge |
| 27 | 216.83-223.22 | a swarm of tiny birds round Yugong's head 219.83-221.6 (should-fix) | R1: "The sky stays clear and empty: no birds, insects or anything else fly near the people"; 智叟 still wagging at the last frame | passed v1 |
| 35 | 285.98-297.31 | the Emperor's huge hands hover over the family 286.5-288.6 (should-fix) | R1: hands stay at the near edge of the gap on the clouds, never over the family: the clip opened on the Mountain God's character sheet, hard-cut, pasted swatches to the end, robe turned violet (blocker). R2 (13 s beat, several asks before): one action, "Starting from this exact picture", one view with no cut, he nods twice, smiling, hand resting on the clouds, robes deep indigo | passed v2. Minors: no cloud is parted; his hand is under the caption |
| 37 | 303.75-312.85 | the brothers' inner arms fuse 306.0-306.3, 309.75-310.3 (blocker) | R1: arms straight up, "each keeps his own two arms and two hands ... never touch or cross": fused again 305.70-306.87, and clouds veiled the faces under 哥哥红脸膛. R2 (same keyframe): no arm action, arms at their sides, they lift their chins; clouds drift behind their heads | passed v2. Minors: a near-still shot; the faces tan-red against bronze |
| 38 | 312.85-318.81 | a cross-legged shuffle in place 316.85-318.3 (should-fix) | R1 redraw: far off, walking toward a still camera bent under 太行: marched on the spot for 7 s (blocker), drawn three-quarters of the frame high. R2 (same keyframe): bend and heave, "his bare feet stay planted flat ... he takes no step, his legs ... never cross" | passed v2. Minors: a sidestep hidden off frame; he doesn't "set off" |
| 42 | 337.26-342.05 | the doors vanish and different doors fade in 338.9-339.95 (blocker) | R1: doors swing outward, "only these two doors": they vanished and new ones faded in. R2: pull the doors inward until each stands against the inside wall (wooden pull bars; "no handles" dropped): a push, then the doors jump to the walls 340.02-340.65 (should-fix). R3 redraw: the doors drawn already open flat against the inside walls, they "never move" | passed v3. Leftovers (Still open) |
| 44 | 349.04-355.06 | a branch fades in 351.9-352.5 (should-fix); the grown-ups look away (minor) | R1: "no branch, tree or leaf appears anywhere and the sky above the gate stays clear"; the grown-ups stay in the gateway and watch him go | passed v1. Minor: the grown-ups smile toward us, not at the boy |
| 45 | 355.06-366.39 | a flat pale style and a different gate (should-fix) | R1 redraw: "richly painted in deep warm colours with soft shading like the beats around it", 44's gate described, the mound's whole dome clear of the lowest third | passed v1. Minors: the mound low under the caption; clouds condense; 44 shows a two-leaf gate, 45 a one-leaf gate |
| 46 | 366.39-378.29 | tiny travellers clone 375.17-375.87 (should-fix) | R1 redraw: the travellers removed, "nobody else anywhere on the plain", "only these six people, each of them once" | passed v1. Minor: many leaves, two crossing the elder son's face |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 40 | 324.64-331.53 | round 3's take: the two giants really walk away under a still camera, but on 最后看不见了 (329.57-330.90) they still fill 60% and 51% of the frame's height, and 51%/42% at the cut (should-fix) | five takes. R1: treadmill, a man's head peering over the hill (330.33), both giants sinking into the ground 330.6-331.95 ("each sinks below the horizon" taken literally). R2 redraw from high above, "no taller than a quarter of the picture's height": keyframe still 55-60%, push-in and treadmill 324.64-328.8. R3 redraw "no bigger than the crescent moon" with footprint trails: keyframe 21-23%, but the clip repainted them at sheet size. R4 (cast []): small and on model, but walked on the spot (shrank only to 0.89) under a 5% push-in. The recheck said stop | Manifest matches the take on screen (round 3's wording and cast). Owner's call. The recheck's untested idea: round 3's keyframe, cast [], "walk briskly away ... with every step farther away and smaller" (caution: pushing a walker to shrink has walked figures toward the camera in other films). Do NOT repeat the R4 motion with no sheets, "sinks below the horizon", or size words in the keyframe alone. Minors: the mountains held overhead rather than on the back; 王屋 a small cone against 39's broad mountain; both walk the same way though 38/39 send them northeast and southwest |
| 42 | 337.26-342.05 | iron D-handles and bolts on the doors although the visual says "no metal handles"; the couple beam rather than look astonished | owner's calls | untested: describe the doors' own wooden pull bars instead of naming metal handles (naming them may have drawn them). Minors: the wife smiles at the camera 341.66-342.3; 推开 is said over doors already open |
| 22 | 167.53-178.93 | the boy's upper teeth show as a full, even row (lips not closed, though asked); at about a third of the frame the new tooth reads only as "a smiling boy" | owner's call: a close-up is a new risk because his sheet draws the gap; the alternative is changing the line, which records the chapter again | if the owner wants it: a close-up of his smile with the lips closed (untested), or a line change. Minor: a mouth smudge 168.0-168.5 |
| 12 | 100.49-111.42 | the boy reads as a girl (should-fix) | owner's call: a recast of his sheet ("two small tight knots, forehead bare with no fringe, a boyish snub-nosed face") redraws every beat he is in | the recast, only with the owner's say |
| 3 | 31.13-31.70 | the sigh reads as a laugh (minor) | accepted: brief | none |
| 9 | 81.9-83.1 | the walk never halts on the ledge (minor) | accepted: the dissolve hides the end | none |
| 10 | 87.77-88.77 | a white egg-like stone (minor) | accepted | none |
| 11 | 100.0-100.1 | ropes appear as the grandson lifts the baskets; toy-block stones (minor) | accepted | none |
| 17 | 136.42-143.58 | smiling, not weary (minor) | accepted: one of the few travel shots that works | none |
| 23 | 178.93-192.79 | Yugong turns his head sideways, not up; full baskets (minor) | accepted | none |
| 28 | 223.22-231.32 | the set-down not shown, a basket under the caption (minor) | accepted (28 was put back in an earlier film round) | none |
| 28->29 | 231.32 | 智叟's stick changes hands across the cut (minor) | accepted: only a redraw of 29 fixes it | none |
| 29 | 231.32-238.98 | the clip ignores its over-the-shoulder keyframe; a third basket, baskets switch sides (minor) | accepted | none |
| 29->30 | 238.98 | a reverse angle (minor) | accepted: reads as a reverse shot | none |
| 30 | 238.98-250.46 | a weak sweep along the sons (minor) | accepted | none |
| 31->32 | 263.00 | midday to dusk (minor) | accepted: reads as time passing | none |
| 32-35 | 263.00-297.31 | finer-lined gods (minor) | accepted | none |
| 34/36 | - | the throne jade-green, then gold (minor) | accepted | none |
| 36 | 297.31-303.75 | the bow reads as doubling over (minor) | accepted | none |
| 37 | 303.75-312.85 | the red and dark faces are close in tone (minor) | accepted: needs a recast of both sons | none |
| 39 | 318.81-324.64 | a brief foot shuffle (minor) | accepted: mostly under the caption | none |
| 43 | 342.05-349.04 | low far hills on the horizon (minor) | accepted: the plain's hills, not mountains | none |
| leftovers | see Beats fixed | the minors in that table's outcome column (2 5 6 8 13 16 19 20 24 35 37 38 44 45 46) | all minor | none |

## Lessons for this film
- A big figure from a sheet (the 夸娥 giants in 40) comes out at sheet size in the clip whatever the keyframe draws;
  sending no sheets kept them small but they walked on the spot.
- Travel in this film works toward a still camera (13 15 17 21) or with 9's side-on recipe (16); 38's failed walk was
  replaced by the line's own action, bend and heave with the feet planted.
- 22: "a full, even row of teeth" lost to the sheet's gap; "lips closed, no teeth showing" gave an even row instead.
- 35: a 13 s beat with several asks opened on a character sheet; one action "Starting from this exact picture" with
  "one view, no cut" passed.
- 37: arms that move toward each other fuse; no arm action at all passed.
- 42: doors pushed or pulled during the clip vanish and come back; drawing them already open and still passed.
- 19: when the same request fails twice the picture is the cause: redraw the end state (empty upside-down baskets).
- 8: a seam at the edge went once the edge was given something simple to be (open sky above the fence).
- Visuals that named an artist (20, 24) changed the style; the house opening fixed both.

## Listen
太行 (guide 太杭: tài háng) in beats 1, 6, 38; 王屋 in 1, 6; 智叟 in 24, 26, 31; 夸娥 (guide 夸鹅: kuā é) in 36. The guide
does not settle a reading; check by ear. Beat 7 plays a chosen voice take (use_voice_take 7: 1, set on Dec 13 in an
earlier round; the misread word is not in today's notes).

## RedNote version (Chinese only)
- `experiments/yugong-zh-only` v4 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions and
  its Chinese title only (`paperwing/runs/pw_yugong_zh_only.json`, `"captions": "zh"`), 6:22, $0. Its picture and
  narration are the film's own.
- Re-rendered on 2026-12-28, $0, with Chinese captions that never end on a line of one or two characters (beat 6 had
  left 王屋？” alone on a line).
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
