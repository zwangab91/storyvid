# The Elephant's Child (films/pw_elephants_child v6)

State: films/pw_elephants_child v6, total $125.47 (+$25.55 in the dense-recheck fixes, over the posted v3's $99.92).
English narration, Kipling, 48 beats (beat 48 ends at 395.78). Fix manifest:
paperwing/runs/pw_elephants_child_long_fix.json (budget_usd 141; cast {"25": []}; mood heroic-warm for 10 39 40;
seam_pause, seamless music loop, loudness -14; image_model gemini-nano-banana-3). Experiments:
- elephants_child-long (@24 -> films v2, the long film), elephants_child-en-title (@2 -> films v3, the posted film).
- elephants_child-dense-r1: v1 stopped at once ("prepayment credits depleted", no clips, $0); v2 round 1 ($11.76:
  17 clips, 9 keyframes); v3 round 2 ($6.82: 9 clips, 2 keyframes); v4 round 3 ($3.93: 5 clips, 2 keyframes); v5
  round 4 ($1.97: 2 clips, 1 keyframe); v6 round 5 ($1.07: 1 clip); v7 put-back of beat 28 from v5; v8 verdict pass
  (Claude). Promoted as films v4.
- films v5: beat 22's clip and keyframe put back from films v3 (the posted take, `22@3k`).
- elephants_child-final: v1 the free render of films v5 (it also set scene 28's stored motion prompt back to round 4's
  wording, the take on screen), v2 verdict pass (Claude). Promoted as films v6.

Film times: from the render of the round that found them. Beat starts differ by up to ~0.4 s between the posted film
and the experiment renders (21 starts at 156.75 in the posted film, 157.16 in a later render); the beat ranges below
are the posted film's.

A next round: start a NEW experiment id from films/pw_elephants_child (`-f from=films/pw_elephants_child`).
elephants_child-dense-r1 does NOT hold beat 22's put-back, and a run on an experiment that already has versions
continues from that experiment's latest version and ignores `from`. A render after put-backs on films/ also needs its
own new id. Since commit 9c0f0fc a fix manifest's `"cast": {"N": ["id", ...]}` sets beat N's characters (`[]` sends no
sheets); like `motion` it remakes nothing unless N is in the retake list. A changed `visual` redraws its beat even when
the beat is not in the retake list.

## History
- Posted film: films v3. Inspectors watched every frame: 39 findings, 9 blockers (1 2 4 7 10 19 20 26 28), 11
  should-fix, 19 minor. Round-1 plan: 25 fixed, 14 accepted. Story rule throughout: no trunk on any elephant before
  the stretch (28); the relatives keep their knob noses until 47.
- Round 1 (b4e0d3f, v2): retake `1 2 4 5 7 10 17 19 20 22 24 25 26 28 34 40 41`, redrawn 7 10 19 22 24 26 28 34 41.
  Passed: 1 2 10 17 19 20 26 34. Again: 4 5 7 22 24 25 28 40 41.
- Round 2 (835eec5, v3): retake `4 5 7 22 24 25 28 40 41`, redrawn 22 41. Passed: 4 7 24 40. Again: 5 22 25 28 41.
- Round 3 (99b395e, v4): `5 22 25 28 41`, redrawn 28 41, 25 sent with no sheets. Passed: 25 41. 22 given up (posted
  take to go back); 5 and 28 again.
- Round 4 (37a34fd, v5): 5 redrawn (head already in the crown), 28 motion only. 5 passed; 28 passed inside the beat.
- Round 5 (84e08ce, v6): 28 (calf stays put) to fix the 28->29 cut: worse. 28@5 put back (v7); the manifest went back
  to round 4's wording (3ba52e4). Then 22@3k on films (v5) and the free final render (elephants_child-final).

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 1 | 2.60-9.45 | pose snaps 3/4-right to frontal in one frame 6.667->6.700 (blocker); nose droops below the jaw 2.40-3.30 (minor) | R1: stays in the same 3/4 view facing right, never turns toward us; the nose rule; ends still flapping his ears | passed v2. Minor left: a small foot shuffle 2.6-4.0 |
| 2 | 9.45-18.29 | push-in pop and melon jump 15.917-16.017 (blocker); melon chunks fly 12.50-13.30 (minor) | R1: camera still and never moves closer; one melon slice stays whole and only slides; "no bits fly off it" | passed v2 |
| 4 | 27.09-36.09 | the ostrich's neck snaps 31.333-31.433, then her head goes into her belly (blocker) | R1: neck in one unbroken curve, head under her wing at her side, never between her legs: ostrich fixed, but the calf's nose opened hanging as a trunk, swept out and curled (27.4-28.3, blocker). R2: "Starting from this picture,", the calf only listens, and "never stretches, droops or curls" replaced by the positive nose line (Lessons) | passed v3. Minors: the ostrich's head flips in one frame at 31.57; the calf lifts a foreleg 28.4-29.2 |
| 5 | 36.09-46.75 | the acacia crown drops onto the giraffe 43.50-44.30 (should-fix) | R1: tree and crown "never move, sink or spread down": nose flailed 39.8-41.0 (blocker), giraffe's face see-through 43.93-44.27. R2: his head stretches up among the lowest leaves and nibbles to the last frame; the calf's head still: he lifted early and came down for the line 43.0-46.2 (blocker), leaves poured from his mouth 44.55-47.1. R3 (same keyframe): the same lift-and-return 43.0-47.0. R4: keyframe redrawn (an edit) with the head already "high up inside the acacia's leafy crown", motion "the pose holds to the last frame" | passed v5 (round 4) and kept; the posted take had been the fallback. Should-fix left (Still open) |
| 7 | 57.23-68.35 | the knob grows into a long grey trunk 60.13-67.77 (blocker); the baboon as big as the calf, in the keyframe (should-fix) | R1 redraw: baboon "only as tall as the calf's front leg"; "nothing grows from his face": frame 0 had a long grey trunk to his knees, shrinking to the knob by 58.0 (57.5-57.97, blocker; minor paw swipe 66.7). R2: "Starting from this picture,"; the baboon claps both paws over his ears and rocks to the last frame; the calf only listens, positive nose line | passed v3. Minors: the baboon's one-frame pose pops at 61.70 and 61.80 |
| 10 | 80.22-89.46 | the grandmother has a long curled trunk, in the keyframe (blocker); the calf's nose hangs like a trunk, with a tusk, 82.0-84.4 (should-fix); family order reversed across 9->10 (minor) | R1 redraw: four grown elephants, each named with a knob nose; the grandmother old, wrinkled, torn ear, as big as the mother; the father nearest the calf as in 9; "(no trunk, no tusks)"; head up, nose forward | passed v2. Minors: the grandmother isn't drawn old; tight row; the calf paws the ground 85.7-89.2; the grandmother swells across the 9->10 dissolve 80.5-80.8 |
| 17 | 137.10-140.83 | the far ear becomes a horn-spike 138.50-139.47 (should-fix) | R1: ears keep their round shape, nothing pointed rises from his head; feet planted | passed v2 |
| 19 | 147.59-152.39 | the calf has a slender grey trunk 147.6-150.2, in the keyframe too (blocker) | R1 redraw: his face in profile with the short black knob, "nothing long or grey hangs from his face"; only the snake moves | passed v2 |
| 20 | 152.39-156.75 | walks in place 152.9-156.75 (blocker) | R1: he puts his lifted foot down and stops; all four feet planted, he does not walk | passed v2 |
| 24 | 178.64-188.48 | keyframes 23/24/25 near copies; the nose already on the open jaws at "Come hither", 179.9-188.48 (should-fix) | R1 redraw: wider, higher view, the calf a body-length away across bare mud, jaws closed: a second calf (the sheet's front bust) rose from the reeds 185.87-188.9 (blocker). R2 (same keyframe): "only one Crocodile and one elephant calf: nothing rises from the reeds or the water"; the Crocodile opens and closes his jaws a little as he speaks, to the last frame; the calf only tilts one ear | passed v3 (round-1 keyframe, round-2 clip). Minors: the calf stands just past the snout tip, not a body-length away; 23/24/25 still all put the Crocodile left and the calf right |
| 25 | 188.48-198.16 | the calf grins ~192.4-198.1 (should-fix) | R1: ears fly back, startled gasp, his smile drops: grin fixed, but the Crocodile grew ears (pink floppy, pointed green) 197.38-198.5 (blocker). R2: "a plain crocodile's head ... no ears or horns", "ears fly back" dropped: ears again 194.83-198.5. R3: `"cast": {"25": []}` (no sheets), the "ears or horns" sentence removed | passed v4. Minors: the snap lands on "mouth," 1.7 s before "caught him" (193.04-193.42); cartoon shock squiggles 193.45-198.2; the nose curls in the open mouth for 3 frames. Keep cast 25 [] in every later fix manifest |
| 26 | 198.16-207.17 | the Crocodile doesn't hold the nose and the calf smiles (blocker); see-through ghost tail (minor) | R1 redraw: closer side view, jaws shut tight on the front half of the nose; the calf leans back, cross; jaws never open; tail out of sight in the water | passed v2 |
| 28 | 214.16-227.48 | the nose never stretches: it shrinks 214.9-216.4 and the stretch happens in the 27->28 dissolve (blocker) | R1 redraw: nose stretched only a little; he slides back, it "never gets shorter", ends as long as his front leg: 0.09->0.24 of the frame width, but the Crocodile let go 222.45-225.70 (also a snake tongue flick at 222.6). R2: only the calf moves, jaws clamped on the tip first frame to last: the nose slipped out of the teeth 224.83-226.45, stretch only 1.6x. R3 redraw: the nose's round end deep inside the shut jaws (as 26): grip held, 2.1x, but the black nose swapped to a grey, thinner trunk in one frame at 216.73 (blocker; "longer and thinner" did it). R4 (motion only): "thinner" dropped, "the same blackish colour", sliding slowly back, as long as his front leg: 3.4x (0.09->0.31), timed to each "longer". R5: the calf stays put, nose "about one and a half times his head": grew only 1.19x and shrank on "longer" 223.37-225.0 (blocker), grip slip 226.97-227.67, blue sweat drops | round 4's take kept (`28@5` put back in the experiment); manifest holds round 4's wording again. The overshoot into 29 is left (Still open) |
| 34 | 273.58-280.83 | keyframe paste seam and a ghost palm (should-fix); the plucked tuft replants itself 275.77-276.83 (should-fix); one-frame trunk jump 274.737 (minor) | R1 redraw: "all painted edge to edge as one continuous scene with no panel edge, seam or second faded tree", the house style opening (the old prompt named an artist); he plucks once and holds it at his mouth to the last frame, "no grass grows back" | passed v2. Minor: the held tuft stands upright 276.2-277.1 |
| 40 | 321.72-327.82 | the trunk sweeps across the father's face 323.38-323.62 and 327.0-327.5 (should-fix) | R1: trunk straight up past his own forehead, "never swings forward toward his father": it swept across his face on the way up 323.25-324.10. R2: trunk curls up close against his own chest and face, then straight up, tip turned away to the left, away from his family | passed v3. Minors: the arc brushes the father's cheek 324.03-324.17; 39's sun is missing in 40 |
| 41 | 327.82-333.68 | the trunk tip lands on or in the father's nose three times 328.55-333.45 (should-fix) | R1 redraw: calf at the far left, a wide gap, trunk curled before his own face: gap not drawn, three touches, grey family noses. R2 redraw: the gap written as places in the frame, trunk straight up, coal-black knobs: noses black, but the grandmother grew a trunk 329.2-332.8 (blocker) and four forehead taps. R3 redraw: a wider view from farther back, calf in the left fifth, family past the middle, heads lifted, standing still | passed v4. Its keyframe ignored "wider view" (a near copy of 40's) but the clip is clean |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 28->29 | 227.70-228.03 (the dissolve) | the nose stretches well on "longer, and longer, and longer", but 29 opens with it about a third as long (0.31 -> 0.116 of the frame width), and the calf jumps from the right edge to the middle | round 5's take with the calf kept still fixed the cut, but then the nose didn't stretch; the stretching take was kept | redraw 29's keyframe with the long nose (about $1.50, untested). Risk: 29's snake loops round his legs took several rounds. Do NOT hold the calf still in 28 or size the nose by his head (round 5); do not write "thinner" (colour swap) |
| 5 | 43.1-43.65, then 44.10-46.42 | on "said the Giraffe" his head comes down out of the crown's middle to its edge, so it dips just before "lifted his head into the treetops" and the line plays with his face at the crown's edge (should-fix) | four takes; every one walked the head back to the frame-0 pose; round 4's is the best | redraw the keyframe with the head deep in the middle of the crown (~$0.92, untested); the keyframe edit already ignored "whole head high up inside" once. Do NOT animate the lift. Minors: one-frame head flips at 39.708 and 43.083; a foreleg lift 37.9-38.6 |
| 22 | 163.82-171.63 | the posted take with its keyframe: the Crocodile in profile, one eye winks on "winked" (166.0-167.4) and on "one yellow eye" (168.0-168.85); "then the other" is never shown (his far eye is out of sight) (should-fix) | three takes were worse: R1's redraw came out in profile again, a near copy of 21's keyframe, the eye winking twice under the caption band; R2's head-on close-up had the right eye drawn shut in the keyframe, so both eyes blinked together (164.3-171.6); R3 (same keyframe, a motion holding the drawn wink then swapping): the right eye flickered back and shut at 169.04, nothing on "then the other!" (170.15-171.21). The posted wink tells the line | The manifest still holds round 2's head-on visual and round 3's motion, both failed: rewrite the wording before retaking, and remember that editing visual 22 redraws the keyframe on screen. directing.md has no verified wink fix. Untested: a head-on keyframe with both eyes open, then a motion with one wink at a time |
| 8 | 68.35-73.40 | close-up: the calf's nose is long and ringed, hangs to his chest 69.0-70.1, then swings out level 71.6-71.9; next to 7's knob it reads close to a short trunk | never retaken; owner's call | untested: retake with the positive nose line that fixed 4 and 7 (redraw first if the keyframe itself draws the nose long). The calf's sheet front bust draws the nose hanging below the chin, a likely source of the trunk openings; recasting the calf would redraw every calf beat (owner's call) |
| 9 | 73.40-80.22 (74.0-80.2) | the family calm and the mother smiling at the Crocodile question (minor) | accepted: the next beat's "Hush!" carries it | none |
| 12 | 97.73-108.80 | the Kolokolo Bird never points toward the river (minor) | accepted: the bird sings to him; no contradiction | none |
| 14 | 120.05-120.75 | a pale acacia fades in at the end (minor) | accepted: it lands in the dissolve | none |
| 20->21 | 156.75 | daylight to deep sunset across a continuous moment (minor) | accepted (21 not redrawn) | only with a redraw of 21 |
| 23 | 173.9-175.43 | the near ear folds into a pointed flap and springs open (minor) | accepted: reads as an ear flap | none |
| 30 | 239.83-239.97 | the Rock-Snake's open mouth touches the calf's neck (minor) | accepted: 3 frames in a violent tumble | none |
| 33 | 267.03 | the trunk brushes the snake's snout (minor) | accepted | none |
| 37 | 300.3-307.5 | rinds under the caption scrim (minor) | accepted | none |
| 38 | 308.10-309.70 | a 1.5 s trot in place before he turns away (minor) | accepted: the frisk the line names | none |
| 39 | 317.6-320.1 | the four shuffle in place (minor) | accepted | none |
| 39/40/41/45 | - | the same side-on lineup four times; the grandmother not distinct (minor) | partly accepted; the side view keeps the count of four legible | none |
| 45 | 362.50-362.70 | the trunk brushes the father's tusk (minor) | accepted | none |
| 46 | 365.9-375.9 | a slow amble with a treadmill feel (minor) | accepted: they shrink steadily, backs to us | none |
| 47 | 379.9-383.9 | the calf's trunk rests on his mother's trunk (minor) | accepted: affection; the parents have trunks by then | none |
| sizes | 5, 9, 11-12, 43 | giraffe ~2.2x the calf's height; grandmother as small as the calf (9); Kolokolo a third of the calf; ostrich ~1.4x | accepted in the round-1 plan | none |
| leftovers | see Beats fixed | the minors listed in that table's outcome column (1 4 5 7 10 24 25 34 40) | all minor | none |

## Lessons for this film
- Negative nose wording ("never stretches, droops or curls", in six round-1 motions) brought all three in 4, 5 and 7.
  A positive line passed: "short, blackish, bulgy nose, like a little boot ending in a round knob, stays held up
  before his face as in the first frame, the same small size to the last frame", after "Starting from this picture,".
- A trunk at a clip's opening (4, 7) or in a redraw (10, 19, 41's grandmother): name every elephant's knob nose in the
  visual; the calf's sheet bust (nose hanging below the chin) is the suspected source.
- 25: a sheet feature pasted in twice (ears on the Crocodile) was cured by `"cast": {"25": []}`; naming "no ears or
  horns" did not help.
- A single redrawn keyframe copies the previous beat's keyframe (sent as "an earlier scene frame"): 22 copied 21's
  profile, 41 copied 40's layout and ignored "wider view" twice.
- 22: the image model drew the wink into the head-on keyframe (one eye shut), so the clip could only blink both.
- 28: the stretch's length follows how far the two figures move apart; the grip holds only with the nose's round end
  drawn deep inside the shut jaws; "pull back toward the water" made the Crocodile open his jaws; "thinner" swapped
  the nose to a grey trunk.
- 5: a lift animated from frame 0 was walked back every time; drawing the head already in the crown (the end of the
  action) is what passed.
- 24: a sheet bust rising from the reeds went away with "nothing rises from the reeds or the water" plus an action
  that lasts the whole clip (the Crocodile talking).
- 40: steer a moving trunk's path in words (close to his own face, straight up, tip turned away from the family).

## Listen
'satiable (beats 3, 10, 48), Kolokolo (11, 12, 17, 44), Limpopo (12, 16, 30, 46), Bi-Coloured-Python-Rock-Snake (18,
29). The manifest has no pronunciation guide and no voice takes.

## RedNote version (Chinese only)
- `experiments/elephants-child-zh-dub` v6 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with
  Chinese captions and the Chinese title only (`paperwing/runs/pw_elephants_child_dub_zh.json`), 6:08, +$0.82 over the
  film (spend.json total $126.29). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 25, 0.01 s). Beat 24's line (the
  crocodile's) was shortened and recorded alone: take 1 of 6, spliced into its chapter. Its captions never end on a
  line of one or two characters (beat 42 was re-rendered for it).
- Listen: 好奇 as hào (3, 10, 48), 一模一样 (48), 嘘 and 长 for the owner's ear.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
