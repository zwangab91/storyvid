# 后羿射日 / Houyi Shoots the Suns (films/pw_houyi v7)

State: films/pw_houyi v7 (2026-12-17 21:39), total $140.96 (+$25.90 in the dense-recheck fixes, over the posted v4's
$115.06). Chinese narration, 50 beats, beat 50 ends at 402.42 (end card to 405.92). Fix manifest:
paperwing/runs/pw_houyi_long_fix.json (budget_usd 158, which is the film's total, not this run's: set it to the
film's total plus the next run's estimate). Keep in every later fix manifest: `locked_cast` 后羿 (嫦娥奔月 shares his
sheet: never redraw or recast 后羿), `recast` 金乌 (a no-op now), `"cast": {"37": [], "39": ["hou-yi"]}`, the mood map,
`use_voice_take` {"2": 2, "15": 6}, peak_limit -2, loudness -14, seam_pause, seamless music loop.
Experiments:
- houyi-long: the long film (v11, v29, v32 promoted as films v2, v3, v4; v4 is the posted film).
- houyi-dense-r1: the dense-inspection fixes. v1 round 1 ($12.48: 19 clips, 4 keyframes). v2 round 2 ($4.96: 8 clips,
  3 keyframes; beat 41's clip "too many requests (rate limited)"). v3 "no changes"; round 2 was rechecked on a local
  render of v3. v4 beat 41 rate limited again (the Gemini spend cap of Dec 16). v5 round 3, run on Dec 17 ($1.76:
  3 clips, 1 keyframe; beats 34 and 41 "refused by the safety filter"). v6 round 3b ($1.31: 34 and 41 redrawn as
  three-quarter back views). v7 round 4 ($1.77, the new `cast` key), v8 round 5 ($1.21), v9 round 6 ($1.20), v10
  round 7 ($1.21). v11 verdict pass (Claude), promoted as films v5.
- films v6: beat 8's posted clip put back from films v4 with its keyframe (free). houyi-final v1 rendered it, v2
  verdict pass, promoted as films v7.
Film times below are the film's own seconds; the narration was never re-recorded, so they hold in every version.

**The manifest does not match the film for beat 8.** Its motion 8 is dense round 1's ("the sun keeps exactly the same
size and shape ... no ghost outline"), whose take was much worse; the film holds the posted take, made from the
wording before the dense rounds. A put-back changes only the clip, not the saved prompts, so `retake 8` would send
round 1's failed wording. Every other beat's manifest wording is the one that made its passing take (checked against
the commit of each round).

## History
- Posted v4; the dense inspection (four inspectors, every 1/8 s) found 40 findings: 12 blocker, 10 should-fix, 18 minor.
- Round 1 (v1): 19 beats retaken (6 8 9 10 14 16 17 22 24 27 32 34 35 36 37 39 41 43 45), 4 redrawn (24 32 36 41).
  Passed 9 14 16 17 22 24 32 43 45; beat 8 got worse (posted take put back later); the other 9 came back.
- Round 2 (v2, rechecked on v3): 6 10 27 34 35 36 37 39 41, redrawn 6 36 41 (41's clip never came: rate limit,
  then safety filter). Passed 6 10 35 36.
- Round 3 (v5) and 3b (v6): 27 37 39, then 34 and 41 as back views. 27 accepted, 41 passed; 34 37 39 still wrong.
- Round 4 (v7): 34 37 39 with the `cast` key (no 金乌 sheet for 37 and 39). 37 passed.
- Rounds 5, 6, 7 (v8, v9, v10): 34 and 39 only. Both passed in round 7. Verdict, promotion, 8@4k put back, render.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 9 | 67.08–74.35 | 金乌 turns to three-quarter view and stands on two legs 69.30–72.32, just after "three-legged" (blocker) | R1: keeps facing us, never turns sideways, "a left, a middle and a right leg in plain view to the end" | passed v1 |
| 14 | 105.67–113.13 | two suns merge and split into three (11 suns) 108.8, then one sinks into the tree 110.2–111.8 as the line says they refuse to stay (blocker) | R1: the ten keep their places in the ring; "no two suns touch or overlap, no sun splits in two, and no sun moves down into or behind the tree"; exactly ten | passed v1 (crow-shape minor left) |
| 16 | 122.50–131.54 | a whole second dead tree pops in 129.88–129.95, branches grow (blocker) | R1: "the trees stay exactly as drawn: no tree appears, grows or changes shape"; only shimmer, dust, falling leaves; camera still | passed v1 |
| 17 | 131.54–139.20 | a farmer whips round to face us and back in four frames 136.18–137.93 (should-fix) | R1: "Everyone keeps their back to us the whole time and nobody turns around"; ten suns | passed v1 |
| 22 | 169.87–180.65 | the bow slides across 后羿's body gripped by no hand and changes hands 178.78–179.25 (blocker) | R1: he lifts the one bow upright in both hands and keeps that grip to the last frame; "never moves across his body" | passed v1 |
| 24 | 187.01–194.13 | the keyframe drew 11 suns (should-fix) | R1 redraw: "exactly ten ... in one even row, five left of his head and five right, no other sun" | passed v1 |
| 32 | 242.44–251.71 | the fallen 金乌's "tail" in the splash looks like brown boards 243.0–244.4 (should-fix) | R1 redraw: no bird, tail or wing in the splash, only a few bright golden feathers; nine suns | passed v1 |
| 43 | 322.16–333.66 | the golden feather stands up on its quill 330.70–332.30 (should-fix) | R1: "lies flat beside the shoot and never moves" | passed v1 (bow minor left) |
| 45 | 344.30–351.40 | Hokusai-style breakers and instant grass in the riverbed 347.9–351.4 (blocker) | R1: calm water rises with rain rings; "no waves, no surf and no foam; no plants grow; a dark rainy midnight" | passed v1 |
| 6 | 42.63–50.73 | the nine lower suns fade to ghosts 44.40–46.40 (blocker); the climbing sun erases a hollow in the crown (should-fix) | R1 dropped "their glow softens": "whole and bright, and never fade": suns fixed, hollow stayed (it came from a pale clearing drawn in the keyframe). R2 redraw: the sun "laid over thick green leaves and crossing branches that fill the whole crown", no clearing; motion "the crown stays full where the sun has been" | passed v3 |
| 10 | 74.35–81.57 | the front farmer's hoe sweeps across the little girl's face 78.00–81.27 (blocker); the middle pair "fence" (should-fix) | R1 hoes "no higher than the knee": hoe fixed, but a woman's basket melted away 80.517–80.583 (blocker) and the pair still fenced. R2: the middle pair "pull their hoes slowly back through the soil ... the blades never leaving the ground"; "Each woman's basket stays hooked on her arm, in plain view, to the last frame" | passed v3 |
| 35 | 265.52–272.73 | a woman's fan turns into a cloth 272.17–272.47 (blocker) | R1 "nothing new appears": a round fan grew in the grey-capped man's empty hand 268.55–268.95 (should-fix). R2 names every prop and every empty hand: "The two white cloths stay white cloths and the two folding fans stay folding fans, each in the same hand; every other hand stays empty" | passed v3 |
| 36 | 272.73–279.81 | nobody comes out of the cave: everyone already outside, mid-stride, walking in place 7 s (blocker) | R1 redraw just outside the cave, smaller: real walk for 2 s, then treadmill 275.2–279.8 (blocker), smiling at the camera. R2 redraw with the five inside the cave mouth, "still in its shadow at the threshold ... about to step out" and a tiny archer on the far peak; motion "early in the shot they stop ... from then on nobody's feet move", faces up to the peak "not toward us" | passed v3 |
| 27 | 208.81–215.85 | the climb stutters (pose snaps 211.30, 213.03) and he grows while climbing away (should-fix) | R1 camera rising behind him: smooth, but the stairway cross-faded into a different summit 213.65–213.78 (should-fix). R2 "one continuous shot ... the top step still in view at the last frame": the bow vanished in one frame 213.633→213.667 (blocker). R3 (made in v5): still climbing at the last frame, "the camera rises slowly behind him without coming any closer ... small full figure", bow and quiver "in plain view ... it never leaves his back" | round 3's take accepted (its flaw at the opening is still open) |
| 41 | 308.58–315.53 | the hand drops 2 s before 他的手忽然停住了 (should-fix); one arrow in the quiver, four in 42–43 (should-fix) | R1 redraw with four arrows: arrows right, but the hand left the quiver and froze in front of his chest 310.9–315.5 (should-fix). R2 redraw of the held pose seen from the front: its clip was rate limited twice, then refused by the guardrail (a frontal close-up). R3b redraw as a three-quarter back view, fingertips resting on the feathers; motion "his hand does not draw an arrow, does not leave the feathers"; only his head and the breeze move | passed v6 |
| 37 | 279.81–287.46 | a big black raven hatches from the burst sun and crashes into the sea in smoke 281.47–282.60 (blocker) | R1 crow "tumbles down with them, wings closed": two black ravens, the second burning, feet up (blockers). R2 fifth sun "bursts into glowing sparks and small golden feathers", sixth's one golden crow "drops straight down like a stone": the sixth hatched a big crow with the arrow stuck in its tail, then the arrow vanished at 284.467 (blocker). R3 the whole sixth sun sinks: right, but a black crow popped out and flapped on it 283.13–285.80 (blocker), the fifth take to hatch. R4 `"cast": {"37": []}` (no 金乌 sheet sent) and a motion naming no crow: "one flat golden disc with nothing leaving it ... No bird, crow or wing appears anywhere" | passed v7 |
| 34 | 258.00–265.52 | four arrows loosed and a fifth at full draw, three popping onto the string (blocker; the line says three) | R1 "exactly three arrows leave the bow": a release with no arrow flying and two arrows merging 260.83–261.33 (blocker); streaks falling toward him from 264.75 (should-fix). R2: four arrows again, an arrow flew back out of the sky onto the bow 259.13–259.27 (blockers). R3 redraw at the quiver (it came out as a frontal close-up at full draw): clip refused by the safety filter. R3b redraw as a back view: count right, but an arrow came down from the sky into his empty hand 261.17–261.30, shots 2 and 3 flew backward (blockers). R4 hand drops to the hip before each reload, arrows fly "straight on the way it points, past the bow": shot 2 doubled on the bow 261.96–262.83 (blocker). R5: reload 3 went behind his hip and through his body, the arrow appeared on the string 263.15–263.43 (blocker). R6 every reload "up over his right shoulder into the quiver ... in plain view": a phantom arrow flew off while the real one stayed drawn 259.97–260.20 (blocker). R7 the release spelled out ("pulls the string back to his cheek ... then his fingers open, and only then does the whole arrow leave the bow"), the third arrow "just like the first two", the count tied to the release | passed v10 |
| 39 | 295.80–301.91 | a cut inside the clip at 300.70: the spared sun blinks out and returns as a white ball, his pose jumps (blocker) | R1 "one continuous shot": no cut, but two big birds burst out of the struck suns (blockers) and the last sun slid over his head (should-fix). R2 no bird word, suns drop "behind the far ridges": no birds, but four suns at the open and two at the end (blockers). R3 suns named left to right: count right, but both struck suns hatched black crows, an arrow popped back on the string, a burning crow crashed at his feet (blockers). R4 `"cast": {"39": ["hou-yi"]}`: no crows, but the wrong sun was hit, a sun re-formed and drifted to him, a burst by his head 298.87 (blockers). R5 shoot the sun the arrow points at first: a sun re-formed in the burst 297.47–300.07 (blocker). R6 the suns fall whole: the fall's smoke curled into a ring that became a whole sun 298.07–300.30 (blocker). R7 each sun "the same clean orange disc ... sinks whole behind the far blue-green ridges like a setting sun, leaving no flame and no smoke behind it; where it was, the sky stays plain clear orange", the aim "swings ... to the right until the arrow points straight at the middle sun" | passed v10 |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 8 | 61.80–62.50 | (posted take) mid-flight the sun's big outer disc fades away while a sun half its size carries on: two sizes of one sun for 0.7 s (should-fix) | dense round 1's retake was far worse (金乌 snapped to a three-quarter view with two legs from 60.767 and flew out of its shrinking sun: blockers); the posted take keeps the crow in its sun with three legs and cuts cleanly into 9 | the v1 recheck's untested wording: "Starting exactly as drawn, the whole sun drifts slowly up and toward the right with Jinwu standing in its pale centre, facing us, its wings held spread wide and still; the camera stays still. Jinwu never turns sideways, never flaps or flies, never leaves the middle of its sun, and its three legs stay planted on the inner rim to the last frame. The sun keeps its size, outer glow and rays the whole way; one sun, one crow." Replace motion 8 in the manifest first: don't send its current round-1 wording. (Beat 8's cast is 金乌, so its sheet goes with the clip; unlike 37, the crow is the subject here, so emptying the cast is untested and could change how it looks.) Fallback stays 8@4k on films/ |
| 27 | 209.36–209.82 | right after the 26>27 dissolve the clip opens closer than its keyframe, holds 0.5 s, then cross-fades into the climb: legs and bow double for ~0.3 s (borderline should-fix) | best of four takes; it sits at the cut and reads as a long dissolve; each retake broke somewhere new | if tried: keep keyframe and round-3 motion, open it with "Starting exactly as drawn, with Houyi a small full figure low in the middle of the frame: from the very first frame he climbs ...". Don't put back 27@1 (its cross-fade is mid-beat); don't go back to R2's wording (bow vanished) |
| 34 | 260.50–260.58, 262.67–262.73, 264.20–265.00 | minors: at reloads 2 and 3 the arrow starts rising out of the quiver 2–3 frames before the hand reaches it; 第四箭 is said over the empty bow as arrow 3 leaves | passed; reads right at speed | none. Don't put back 34@8 (v10 replaces it) |
| 39 | 296.92–297.6, 298.62–298.78, 301.3 on, 302.13–302.38 | minors: the struck sun hangs 0.7 s before it drops; a quick reload flick, the nock passing his eye for two frames; paper clouds drift in at the edges; in the 39>40 dissolve three faint sun shapes for ~0.25 s (39's sinking and kept suns, 40's sun) | passed | none; keep round 7's motion and the cast entry so a re-run doesn't touch it |
| 37 | 282.567–282.600, 282.8–286.36 | minors: the arrow swings ~35° in one frame at impact and tilts as the sun sinks; flames and a grey smoke plume on the struck sun 283.0–284.6; the fletching fades out in the spray | passed | none; keep `"cast": {"37": []}` |
| 41 | 308.6–310.5 | minors: no reaching movement under 后羿又把手伸向背后 (the hand is already on the feathers); the hidden sun is a hollow golden ring on the cloud; the sky is cream-gold, not pale blue | passed; every take that moved the hand let go of the feathers | none |
| 10 / 14 / 32 / 36 / 43 / 45 | | minors: the middle farmers' blades touch at shin height (76.6–77.4, 79.2–79.8); the ten crow silhouettes morph between dove and crow shapes (108.2–108.7, 110.6–110.75); the sun style changes at the 32>33 cut (spiky red with raised-wing crows, then yellow discs; nine stays nine); the archer on 36's far peak is big for the distance; 43's bow is laid right behind the shoot's stem 326.4–333.6; 45's water pools in hollows rather than filling one channel | passed | 43 if ever retaken: "lays the bow down on the ledge on his far side, away from the shoot" |
| 7 / 13 / 15 | 50.73–59.46; 96.62–105.67; 115.3–117.7 | accepted minors, not retaken: a faint squiggle like pseudo-writing in a cloud (7); dove-like spread-winged crows in the ten suns (13); small flames among the sprouts and a floating flame sheet 117.30–117.60 for "scorched crisp" (15) | fixing 13 or 15 means redrawing a counted ten-sun sky | 7 if redrawn: "no writing or marks in the clouds"; 13: "each crow stays a small flat raven silhouette with its wings folded at its sides" |
| 19>20 / 26 / 33 | 153.9–154.9; ~203.5–208.8; 251.71–258.00 | accepted minors: 尧's handful changes across the dissolve (charred clump, then golden stalks; under the caption scrim); a pale cream disc low in 26's starry sky reads as a moon; the nine suns retreat calmly where the line says 乱窜 (darted wildly) | the count is right; a scatter invites splits and pop-ins | 33 if retaken: "they dart this way and that, then all nine flee far back" |
| 38 / 38>39 / 42 | 287.46–295.80; 295.88–296.30; 319.0–322.2 | accepted minors: 38's three suns are plain ringed balls with no rays or crows, and the feather lands small near the caption band (~292.2); up to six discs in the 38>39 dissolve for 0.4 s; 42's feather lies under the caption scrim (43 shows it) | redrawing 38 risks its three-sun count | 38 if redrawn: "three blazing sun discs with flame rays", the feather "in the middle of the picture, well clear of its lowest third" |
| 47>48 / 50 | 370.75–371.05; from ~390.6; 388.75–401.4 | accepted minors: two half-faded suns in the 47>48 dissolve after 天上又只有一个太阳; small trees grow on the far hills in 50; the last Chinese caption wraps with 个。 alone on its second line | dissolve overlap; the caption is an export layout matter, lines were off limits | caption: break before 就是 or shorten the line; 50 if retaken: "no trees grow" |

## Lessons for this film
- The 金乌 sheet hatches birds: a strike on a sun in a beat whose cast includes 金乌 brought out the sheet's big crow
  in five takes of 37 and three of 39, whatever the words (tucked, folded, falling, "no bird appears"; naming a bird
  invited one). The manifest's `"cast"` key (since commit 9c0f0fc; the beat must also be in the retake list) fixed
  both at once: 37 with no cast, 39 with 后羿 only.
- Sun counts are the story's spine: every sun beat states its exact count. Naming the suns by place (upper left,
  middle, low on the right) fixed 39's count. A struck sun needs a fate the picture can keep: bursts, scraps and smoke
  each re-formed a sun (v7–v9); a clean disc that "sinks whole ... like a setting sun, leaving no flame and no smoke
  behind it; where it was, the sky stays plain clear orange to the last frame" held. Name the aim by direction.
- A repeated action with a count (34): five rounds each had a new arrow fault; round 7 spelled out the release, the
  reload path over the shoulder in plain view, and tied the count to the release. One take; luck may have helped.
- Frontal heroic close-ups of 后羿 (34, 41) were refused in v5 by Google's third-party-content guardrail (the store
  says "refused by the safety filter"); redrawn as three-quarter back views, his face turned away, they went through
  in v6. Rate-limit and guardrail refusals were unbilled.
- Walkers on a treadmill (36): draw them inside the cave's shadow, the pose before the action, and let them stop early
  with their feet planted. Props (35): name which hands hold what and that every other hand stays empty.
- A held moment (41): draw the held pose itself as the keyframe and move only the head and the breeze.
- A defect drawn in the keyframe (6's pale clearing, 24's eleventh sun) needs a redraw; a retake keeps it.
- A tracking camera rising past the drawn peak made Omni invent a new summit (27); don't chase a beat whose every
  retake breaks somewhere new: accept the best take.
- Beat 8: the posted take beat the only retake; try a still-winged wording only if the owner minds the halo.

## Listen
- The owner asked to listen for 后羿 (Hòu Yì; guide 后羿 = 后义, recorded with it): beats 22 (169.87–180.65), 23
  (180.65–187.01), 26 (200.71–208.81), 28 (215.85–222.91), 29 (222.91–229.16), 34 (258.00–265.52), 36
  (272.73–279.81), 38 (287.46–295.80), 41 (308.58–315.53), 43 (322.16–333.66), 49 (379.05–388.15), 50
  (388.15–402.42). If one is misread, use the voice-fix skill (`voice_takes` for that beat, pick, `use_voice_take`);
  don't change the guide alone (the whole narration would be recorded again).
- From the long-film rounds' notes (the narration is unchanged since): 澡 in 洗过澡, beat 5 (35.52–42.63), heard as
  jiǎo by ear (a consonant, which pitch can't show; 澡 also in 6 and 46). 一场 in beat 45 (344.30–351.40) is read
  chǎng; for a rain the usual reading is cháng; kept because no take had it right (owner's ear). 一齐 in beat 15
  (113.13–122.50) was flagged by pitch (齐 not rising); the manifest splices take 6 of beat 15, and take 2 of beat 2
  for 汤谷, both picked in those rounds; the sources don't record a check after them.
- 水涨 is not in this film.

## RedNote version (Chinese only)
- `experiments/houyi-zh-only` v4 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions and
  its Chinese title only (`paperwing/runs/pw_houyi_zh_only.json`, `"captions": "zh"`), 6:46, $0. Its picture and
  narration are the film's own.
- Re-rendered on 2026-12-28, $0, with Chinese captions that never end on a line of one or two characters (its last
  caption, beat 50, had left 个。 alone on a line).
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
