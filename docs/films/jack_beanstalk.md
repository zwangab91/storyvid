# Jack and the Beanstalk (films/pw_jack_beanstalk v6)

State: films/pw_jack_beanstalk v6, total $151.77 (+$39.38 in the dense-recheck fixes, over the posted v3's $112.39).
English narration, 48 beats. Fix manifest: paperwing/runs/pw_jack_beanstalk_long_fix.json (budget_usd 171, parallel 4,
`"cast": {"47": []}`, a `recast` of golden-harp with no human face and a carved bird's head on top, mood 38
heroic-warm and 23/35/41 somber-tense). Experiments:
- jack_beanstalk-long (v21 promoted as films v2) and jack_beanstalk-en-title (v2 promoted as films v3, the posted film).
- jack_beanstalk-dense-r1: the dense-inspection fixes. v1 made nothing (prepayment credits depleted; $0). v2 round 1
  ($11.95: 18 clips, 10 keyframes, then rate limited). v3 round 1's refill ($8.85: 12 clips, 11 keyframes, full
  render). v4 round 2 ($11.81: 17 clips, 11 keyframes). v5 round 3 ($4.07: 6 clips, 4 keyframes). v6 round 4 ($2.69:
  4 clips, 1 keyframe). v7 verdict pass (Claude), promoted as films v4.
- films v5: the posted clips of beats 4, 7 and 18 put back from films v3 (clips only).
- jack_beanstalk-final: v1 a free render of films v5 (a NEW experiment id: a run on an experiment that already has
  versions continues from its own latest version and ignores `from`), v2 verdict pass (Claude), promoted as films v6.
Film times are film seconds as each check measured them (the narration was not re-recorded in these rounds).

**The manifest does not match the film for beats 4, 7 and 18.** Their `motion` entries are the failed round-2/3
wordings; the film holds the posted takes. A plain re-run remakes nothing, but a `retake` of 4, 7 or 18 would send the
failed wording: rewrite those entries before retaking.

## History
- Posted v3. The dense inspection (four inspectors, beats 1-12, 13-24, 25-36, 37-48) found 51 findings: 18 blocker,
  14 should-fix, 19 minor. Claude also set a size ledger: the giant's wife three times Jack's height, the giant about
  twice hers.
- Round 1 (dense-r1 v2+v3): 30 beats retaken (4 5 7 10 12 13 18 20 21 22 23 24 25 28 29 31 32 33 34 36 37 39 40 41
  42 43 44 46 47 48), 21 redrawn (5 12 20 21 22 23 24 25 28 32 33 34 36 37 39 40 41 42 43 44 47). Passed 11 (5 10 13
  29 31 32 34 37 39 40 48); accepted 22 and 24; 17 came back.
- Round 2 (v4): 4 7 12 18 20 21 23 25 28 33 36 41 42 43 44 46 47, redrawn 20 21 23 33 36 41 42 43 44 46 47. Passed 9
  (12 20 23 25 33 36 41 42 46); 4 and 7 to keep the posted take; 18 21 28 43 44 47 again.
- Round 3 (v5): 18 21 28 43 44 47, redrawn 21 28 43 44. Passed 43 and 44 (44 with a should-fix: he never climbs);
  18 to keep the posted take; 21 28 47 again.
- Round 4 (v6): 21 (clip only), 28 (redraw), 44 (new motion), 47 (new motion). All four passed.
- Promotion, the put-backs of 4, 7, 18 on films (v5), the jack_beanstalk-final render, promoted as v6.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 5 | 33.0-37.7 | Jack and Milky-white walk in place on the lane for 4.5 s (blocker) | R1 redraw + a side-on tracking shot | passed v3 (minors: feet slide 32.4-34.95; background drifts back 34.97-35.23) |
| 10 | 70.38-71.30 | the jewel beans turn into dull olive beans as the widow throws them (blocker) | R1 retake | passed v3 (minor: a bean green to purple 71.27-71.30) |
| 12 | 83.33-91.42 | the sprouting beans are plain golden, not the jewel beans of 7-10 (should-fix); shoots fade in half see-through (minor) | R1 redraw: four of five stems faded out 87.02-87.28. R2: "one stalk from the green bean, the other shoots stay small" | passed v4 |
| 13 | 96.37-96.57; 94.3-100.7 | the wall turns into a casement during the push-in; 13 plays 14's discovery early (both should-fix) | R1 retake: he stays sitting on his cot, the window shut, no push-in | passed v3 (the stalk rooted in the attic floor is open, below) |
| 20 | 145.06- | wife only ~2x Jack (20-24, should-fix); the pail changes hands across 20-22 (minor) | R1 redraw for 3x: still ~2.3x, pail on the wrong side, and 21 a near copy of it. R2 redraw: pail on the right of the picture | passed v4 (still ~2.3x: open, below) |
| 21 | 158.03-158.47 | a braid pops out of the wife's kerchief in one frame (should-fix); a beanstalk on the giant's wall beside the door (should-fix) | R1 redraw: a near copy of 20. R2: the pail hops at 20>21 (152.73-152.83) and 21>22 (159.45-159.60), Jack turns. R3 redraw: a fire in the doorway 157.78-158.90 (blocker), a second pail 159.12, she beckons ("glances toward the doorway" caused it). R4 clip only on R3's keyframe: "she does not point or beckon ... never changes hands; there is only ever one pail. The doorway behind her stays dark and empty" | passed v6 (minor: a leafy branch fades into the sky 153.85-154.95) |
| 22 | 162.6-166.1 (its minors) | size ledger; beanstalks beside the door (should-fix, with 21) | R1 redraw | accepted v3 (minors: a twig fades in 162.6-163.0; a pouch in Jack's hand from the keyframe; Jack smiles at the warning 164.1-166.1; wife ~1.8x) |
| 23 | 169.57-171.95 (its minors) | size ledger (should-fix, 20-24) | R1 redraw: a near copy into 24, the table vanishes. R2 redraw: a close view across the tabletop | passed v4 (minors: a match dissolve 171.70-171.95; comic thump marks and a camera jolt 169.57-169.93) |
| 24 | 172.68-172.85; 174.95-175.12 | Jack flips 180 degrees in the oven mouth in 3 frames (blocker); the wife snaps upright facing us in 4 frames (should-fix) | R1 redraw: Jack from behind on hands and knees at the oven mouth (the pose before crawling in); "his back to us the whole time; he does not turn round"; she keeps leaning toward the oven | accepted v3, the first take without the flip (minor: both oven doors swing shut 174.38-174.78) |
| 25 | 187.20-187.85 (v3) | giant only ~1.7x his wife (size ledger) | R1 redraw: a clone wife 187.20-187.85. R2: "she is the only woman in the kitchen" | passed v4 (her head at his chest, ~1.7x, accepted; snort puffs) |
| 28 | 205.0-212.9 | Jack grows by two thirds during the shot; the gold bag swaps (blocker) | R1 redraw: bag swaps 211.73-212.07, steps in place 4.3 s. R2: three swaps (207.22-207.68, 210.88-211.08). R3 redraw, bag on his back, walking away: a doorway forms in a blank wall 211.62-211.95, the oven burns all beat. R4 redraw: the door half open straight ahead, 27's shut iron oven, "No fire, flames or smoke anywhere" | passed v6 (minors: slow tiptoe 209.3-213.0; the hoist not shown; giant ~2x Jack; 27's shut door is half open in 28) |
| 29 | 214.55-216.6; 217.6-219.7 | the dropped gold bag flies off like a balloon (blocker); Jack dives at the stalk (should-fix) | R1 retake | passed v3 (quibble: he sinks rather than visibly climbing) |
| 31 | 231.4-232.8 | the stalk thins to sprigs and Jack stands on them in open sky (should-fix) | R1 retake | passed v3 |
| 32 | 236.3 (its minor) | wife ~2x Jack (size ledger) | R1 redraw: 3x, Jack beside her feet on the same floor | passed v3, 3x holds (minors: Jack looks at us; a heart-leaf vine outside the door from 236.3, against the bare doorstep of 20-22) |
| 33 | 246.30-246.34; 246.963-246.997 | the wife flips back view to front view in one frame (blocker) | R1 redraw: two hard cuts 245.37 and 246.68, a second woman, her skirt turns into Jack's legs, plates float. R2 redraw with ONE action, Jack kneeling at the oven mouth, "One continuous shot with no cut ... Only these two people" | passed v4 (should-fix accepted: wife ~1.5-2x; minor: breeches and shoes still show at the cut 249.13) |
| 34 | 258.46 | giant ~1.5x his wife (size ledger) | R1 redraw: her head at his shoulder while he sits | passed v3 (minor: the giant swaps sides at 34>35) |
| 36 | 269.05-275.63 | the hen melts into Jack's jacket and pops back; a fire lights itself in the oven 271.02; a door appears in a solid wall onto night 273.38 (three blockers); Jack too big beside the giant (should-fix) | R1 redraw: frame 0 has Jack facing us with the whole hen, ~2 giant heads tall. R2 redraw: "From the very first frame Jack has his back to us" | passed v4 (the size and the fireplace are open, below) |
| 37 | 277.10-277.27; 276.25-282.79 | the hen jumps from inside his jacket onto his back (blocker); the giant's boots walk in place 6.5 s (blocker) | R1 redraw: two boots planted side by side, toes to us, "they never walk"; the hen hidden in his jacket with only her head at his collar | passed v3 (minor: a hand raised like a wave 278.9-279.3) |
| 39 | 296.0-299.22 | Jack climbs back out of the pot and waves (blocker) | R1 redraw: wife 3x at the same distance, the lid slid half aside so he closes it from inside | passed v3 |
| 40 | 300.68-301.00 | Jack lifts the lid and shows his face (minor); giant ~1.35x wife | R1 redraw for scale: the lid stays down | passed v3 (minor: wife 0.63 of the giant) |
| 41 | 311.6-319.3 (v3) | the wife's hand by the strings (minor); size ledger | R1 redraw: she strums the harp, giant her size. R2 redraw: her hands at her sides | passed v4 (minors: a fire in the firebox from frame 0, unlit in 42; sparkles) |
| 42 | 323.27-325.9 (v3) | Jack reaches toward the giant's face and steps in place (minor); size ledger | R1 redraw: the harp doubles and jumps 323.27-323.40, treadmill 323.5-325.9. R2 redraw: the camera tracks left with him | passed v4 (giant's head size is open, below; minor: steps off the table like a bench 321.27-321.70) |
| 43 | 329.233-329.267; 331.27-332.07 | the harp jumps sides in one frame (blocker); a white bag appears in his hand (should-fix) | R1 redraw: harp jump 329.30, runs into the kitchen, a fire, a near copy of 42. R2 redraw: two Jacks 325.89-328.03, cuts inside the clip, a club, a second giant 332.567. R3 redraw with ONE action: Jack planted in the doorway, the giant roars seated, "One continuous shot with no cut ... only one Jack and one giant" | passed v5 (minors: a fire flare 326.33-326.60 and smoke; a one-frame slam 329.56-329.60; the keyframe copies 42's camera) |
| 44 | 333.25-338.79 | Jack stands on a leaf waving at the camera instead of climbing (blocker) | R1 redraw: the harp floats, a wave 338.23-338.77. R2 redraw: the harp swaps to the sheet's harp 334.433-334.467 (blocker). R3 redraw, harp strapped on his back: he clings in place (should-fix). R4 motion only: "the camera moves slowly down the beanstalk together with Jack, keeping him the same size ... stalk ... slide smoothly up past him" | passed v6 (minors: a pause 334.46-336.46; hand to head 337.6-338.6; legs fold; the keyframe is a side view) |
| 46 | 352.863-352.897 | a one-frame jump mid-chop (blocker) | R1 retake: chops into the harp 346.15-346.65, a second trunk 348.233. R2 redraw: the harp far off by his mother, Jack facing the trunk | passed v4 (minors: the harp moves across the 45>46 dissolve; the harp about the mother's height) |
| 47 | 355.9-357.0 | the giant, drawn large, lands on the near meadow and vanishes; the stalk fades (blocker) | R1 redraw: the giant grows and sinks into the grass 355.85-356.15. R2: grows, a leg pops 355.31. R3 `"cast": {"47": []}`: tiny, but the dust bursts in front of the hill 355.93. R4 motion: "a small puff of brown dust, small with distance ... from behind the crest", "green leaves" dropped | passed v6 (minors: paper swirls 353.3-355.7; a floaty start; a boots-up plunge 356.8-357.2; a tall dust column 357.43-359.7) |
| 48 | 365.53-370.43 | the harp's carved bird head sprouts wings and flaps 5 s (should-fix) | R1 golden-harp recast and retake | passed v3, the carving stays still (minor: harp 1.3x Jack) |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 4 | 28.82-29.55 | a white cloth bundle appears in Jack's hand and vanishes (blocker, the posted take) | both new takes worse: R1 walked in place 28.6-30.6 then hid behind the door leaf 31.1-32.2; R2 walked toward the back wall and a second Jack popped onto the lane 31.80-31.833. Posted take put back (films v5) | rewrite the wording before retaking (the manifest holds R2's). Don't repeat the two walk-away wordings. If ever retried: redraw him on the threshold; the popped-in second Jack suggests trying `"cast": {"4": []}` (untested) |
| 7 | 52.20-55.68 | a sixth bean for 0.4 s (should-fix); a crook cane fades in under the old man's hand (should-fix); a magic streak into Jack's nose 53.05-53.45 (minor) | both new takes worse: R1 a second handful refills the old man's palm 53.30-54.67 (blocker), the cane at 54.75; R2 the refill again 51.80-55.68 (ten beans), seven mid-pour 49.70-49.95. Posted take put back | rewrite the wording before retaking. Untested redraw: no hand-over; the old man's free hand on his walking stick; the beans already in Jack's hands (the fix verified on 牛郎织女 23). A free hand grows the prop the other hand holds |
| 18 | 129.77-137.47 | Jack climbs in place for 9 s; shoes in the air 134.00-134.47; a shoe on a cloud from ~135.5 (blocker, the posted take) | every take worse: R1 a second smaller Jack from 137.33, a ghost stalk 133.9-134.9, treadmill after 3.5 s; R2 and R3 a crossfade inside the shot with two stacked Jacks (133.17-133.63, 133.12-133.70); "one continuous shot, no cut or dissolve" did not help. Posted take put back | rewrite the wording before retaking. Do NOT repeat the rising camera (it crossfaded twice at the same second). Untested: `"cast": {"18": []}` against the second Jack, with 44's working wording (the camera moves with him, the stalk slides past) |
| 13 | 94.3-100.7 | the beanstalk is rooted in the attic floor and climbs out of the casement (in the keyframe since the posted film) | owner's call, listed open; the clip passed | optional redraw (in round 1's check): the window shut, leaves pressing against it from outside, bare boards inside |
| 20-24 | 145-179 | the wife about twice Jack's height, not three times: 20 2.3x, 22 1.8x, 23 ~2x seated, 24 ~2x (21 cannot be read); 32 ~3x and 39 2.7-3x hold | owner's call, listed open. The image model ignores size multipliers and body-part anchors ("his head no higher than her knee"); blind redraws failed | needs another method, e.g. framings that crop her (only her legs and apron beside him), not more size words |
| 33 | 245.4-249.13 | the wife ~1.5-2x Jack at the oven (should-fix) | accepted in R2: the one-action take was the first clean one | same as 20-24; a redraw risks the cuts and doubles R1 had |
| 36 | 266.96-275.63 | Jack grows 1.3x in place 267.96-268.86; the door only 1.6x Jack (5x asked); the table at his chin; the hen shown in his arms 266.96-268.06 (minor) | owner's call, listed open; the blockers are fixed | untested: draw only the hen's comb peeping from his jacket; add "Jack never grows: he stays the same small size as in the first frame and only gets smaller as he walks away" |
| 36 | whole beat | the oven is now a grey-stone fireplace with logs on andirons, not the oven of 33-35 | owner's call ("the fireplace"), listed open | a redraw naming "the big arched oven's black iron double doors", as the other kitchen redraws do (and keeping 36's working motion) |
| 42 | 321.27-325.9 | the giant's head only about 0.51 of Jack's height (the ledger asked nearly as tall as Jack; 28's round-1 take had 0.76) | owner's call, listed open | same size problem as 20-24 |
| 25, 26, 40 | - | giant ~1.7x his wife (25), 1.8x (26); wife 0.63 of the giant (40) | accepted | - |
| 26, 27, 35 | - | each keeps its own oven, unlike the redrawn kitchen beats (minor) | accepted (not redrawn) | - |
| other minors | - | 6 Jack's hand at the udder (whole beat); 14 a casement swings open by itself and the other turns edge-on in one frame 102.0-103.1; 15 the stalk's tip in view 114.9-116.2; 17 the cottage a speck under the caption 123.0-124.5; 34>35 the plate gone at the cut; 38 no egg laid on screen; 45 the mother's axe head flips 341.38-341.48 and 343.77-343.87; 45/46 Jack grins while shouting and chopping; 11>12 two moons in the dissolve 83.60-83.80 (not rechecked after 12's redraw) | accepted | - |
| fixed beats' minors | - | the minors listed in the outcome column of the table above | accepted | - |

## Lessons for this film
- One action per beat fixed the beats that cut and doubled: 33 (Jack kneeling at the oven mouth) and 43 (Jack planted
  in the doorway, the giant roaring seated), each with "one continuous shot with no cut ... only these two people".
- Climbing: 44 passed only with "the camera moves slowly down the beanstalk together with Jack, keeping him the same
  size ... the stalk slides smoothly up past him". A rising camera in 18 made a crossfade with two stacked Jacks, twice.
- A far-off figure falling (47): `"cast": {"47": []}` made the giant tiny; the dust had to be "small with distance ...
  from behind the crest", and "green leaves" in the motion made a burst in front of the hill.
- Props: the harp changed to the sheet's harp in 44 until it was strapped on his back; it moved across cuts until 46
  put it far off by the mother. The golden-harp recast (no face, a carved bird's head) stopped the flapping wings in 48.
- Fires appear in a kitchen when the prompt does not forbid them (21, 28, 41, 43): "No fire, flames or smoke anywhere"
  and "the doorway behind her stays dark and empty" held. "Glances toward the doorway" made her beckon and a fire start.
- Size: Omni grows a figure when the motion does not lock his size (28, 36). The image model ignored the size ledger
  in most redraws; only 32 and 39 reached 3x.
- A free hand grows the prop its other hand holds (7: a second handful of beans).
- `directing.md` already holds this film's 44, 43, 47, 48, 28, 21 and 33 lessons.

## Listen
No names or words were flagged to check by ear in these rounds (the narration was not re-recorded).

## RedNote version (Chinese only)
- `experiments/jack-beanstalk-zh-dub` v5 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with Chinese
  captions and the Chinese title only (`paperwing/runs/pw_jack_beanstalk_dub_zh.json`), 5:58, +$0.80 over the film
  (spend.json total $152.57). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 11, 0.33 s). Beat 33's line was
  shortened and recorded alone: take 2 of 6, spliced into its chapter.
- Listen: the giant's chant 菲、斐、佛、芬 (26, 34, 40), 磨 (26) and 抡 (46) for the owner's ear; pitch tells little in a
  chant.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
