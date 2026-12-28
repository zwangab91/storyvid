# 大禹治水 / Yu Tames the Flood (films/pw_dayu v7)

State: films/pw_dayu v7 (2026-12-17 18:42), total $91.34 (+$20.80 in the dense-recheck fixes, over the posted v4's
$70.54). Chinese narration, 48 beats, beat 48 ends at 394.63, end card to 398.13. Fix manifest:
paperwing/runs/pw_dayu_long_fix.json (budget_usd 108). Experiments:
- dayu-long: the long film (v14 promoted as films v4, the posted film).
- dayu-dense-r1: the dense-inspection fixes. v1 round 1 ($12.18: 17 clips, 5 keyframes). v2 a run whose scene-1
  keyframe failed, nothing spent (its note is cut off; the cause is not recorded in the sources). v3 round 2 ($4.54:
  6 clips, 3 keyframes). v4 put back 40@1. v5 round 3 ($2.11: 3 clips, 2 keyframes). v6 round 4 ($1.41: 2 clips).
  v7 round 5 ($0.57: 1 clip). v8 put back 32@6. v9 verdict pass (Claude), promoted as films v5. v10 a render made
  from the experiment's own v9 (an existing experiment continues from its own latest version; `from` is ignored), so
  its beat 29 is the experiment's failed take: NOT promoted.
- films v6: beat 29's clip and keyframe put back from films v4 (29@4k).
- dayu-final: v1 a free render of films v6 (matches it: posted 29, 32@6), v2 verdict pass (Claude) -> films v7.
Film times below are the film's own seconds; the narration was never re-recorded, so they hold in every version.

**The manifest does not match the film for three beats.** Its `motion`/`visual` for 29 are round 2's (the take that
grew a second maiden), 32's motion is round 5's (walked backwards), 40's motion is round 2's (doubled shovel). The film
holds the posted 29, round 4's 32 and round 1's 40. A put-back leaves the saved prompts as they were, so the film's
project.json also carries those later prompts; a plain re-run redraws nothing, but `retake` of 29, 32 or 40 would send
the failed wording. Rewrite those entries before retaking them.

## History
- Posted v4; the dense inspection (four inspectors, every 1/8 s) found 32 findings: 11 blocker, 13 should-fix, 8 minor.
- Round 1 (v1): 17 beats retaken (1 5 8 9 12 13 19 20 25 29 32 34 36 39 40 43 46), 5 redrawn (8 9 19 32 43). 11 passed;
  1 20 29 32 36 40 came back.
- Round 2 (v3): 1 20 29 32 36 40, redrawn 1 29 36. 1 passed; 40 grew a blocker (40@1 put back, v4); 29 grew a blocker
  (posted take to be put back after promotion); 20 32 36 improved but not right.
- Round 3 (v5): 20 32 36, redrawn 32 36. 20 passed; 32 and 36 each broke something new.
- Round 4 (v6): 32 36 from v5's keyframes. 36 passed; 32 a slow walk (should-fix).
- Round 5 (v7): 32 walked backwards (blocker): 32@6 put back. Then promotion, 29@4k on films, the dayu-final render.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 1 | 2.60–10.22 | a hut grows out of a terrace 6.63–7.10 (should-fix); plank barn-like sheds (should-fix, accepted at first) | R1 retake "only the huts there at the start; no new house": a bigger plank hut rose out of the flood 4.2–9.0 and sank. R2 redraw "only terraced fields, a few round trees and far green hills, with no houses, huts or sheds anywhere" + motion naming no building ("nothing rises up out of the water") | passed v3 (also settles the sheds; beat 2 brings the village) |
| 5 | 29.88–35.71 | the young man's pole sprouts into a leafy branch 31.15–31.45 and vanishes in one frame 32.37→32.40 (blocker) | R1: she ties the twine while he holds the bare pole; "nobody picks up anything new" (the old motion asked them to lift leafy branches) | passed v1 |
| 8 | 49.82–55.99 | homeless people on a dry green lakeshore with houses, right after the drowning (should-fix) | R1 redraw: bare mud at the edge of a wide brown flood, no houses | passed v1 (minor left) |
| 9 | 55.99–62.65 | intact village behind the wall-builders (should-fix) | R1 redraw: muddy bank at the flood's edge, framed differently from 8 | passed v1 (minor left) |
| 12 | 78.40–85.56 | mounds burst into a rock-strata cliff, clods hang and melt 82.40–83.32 (blocker); wall shrinks across 12>13 (should-fix) | R1: mounds "swell up like rising dough" into one smooth bank that "stops rising at the height of his chest"; "no rock layers, cliff, bricks or stones" (the old motion asked "above his head") | passed v1 |
| 13 | 85.56–97.83 | water fills the trough on the men's dry side 93.8–97.8, flood behind sinks (blocker) | R1: "one bank, one smooth slope with no tiers; the men's side stays dry and no water ever appears in front of the bank" | passed v1 (minors left) |
| 19 | 134.84–140.20 | the flood is gone between 18 and 19 (should-fix) | R1 redraw: the flood kept beyond the gap, level with its floor, a thin stream spilling downhill | passed v1 |
| 20 | 140.20–146.41 | clods thrown into the water, one vanishes 144.93→145.00, no channel opens (should-fix) | R1 "dropping each on the dry ground beside him": two clods floated across his shins 143.10–143.53, 144.23–144.57, and the spade glided by itself into his other hand 146.30–146.60. R2 "tips it onto the dry bank just beside them", both hands on the handle: clods tipped toward the water, one vanished 143.37–143.50. R3 no clods at all: "drags the spade's two prongs through the soft mud ... nothing is lifted, thrown or dropped, and nothing goes into the water" | passed v5 (minors left) |
| 25 | 177.32–183.96 | clip ignores its keyframe; the two-pronged spade becomes a flat hoe (should-fix) | R1 "starting from the picture as it is", one two-pronged spade on the same shoulder | passed v1 |
| 34 | 248.33–259.62 | Yu mirror-flips in one frame 255.880→255.913 (blocker); the spade passes through his hat 259.13–259.33 (should-fix) | R1: removed the lift and the turn; he waves and points, spade planted, "never lifts it or turns around" | passed v1 |
| 36 | 271.06–282.16 | spade doubles 273.4–276.4 (blocker); plays 37's crouch and hug, undone at the cut (should-fix) | R1 stays standing, one spade: the spade doubled again for ~7 s (273.6–280.5) and Qi grabbed the second fork. R2 redraw with the spade planted upright on Yu's far side, his empty hand toward the boy: spade and hands right, but the gate became a wooden roof in a plaster wall, not 37's thatched gate in dry stone (should-fix). R3 redraw naming 37's gate: gate right, Qi let go twice (276.9–278.8, 281.0–282.5) and the beat ended apart. R4 same keyframe: "from then to the last frame his two hands stay closed around Yu's hand and never open or let go" | passed v6 |
| 39 | 302.37–312.94 | young man's blade melts to dirt 305.10–305.75, Yu's fork sweeps his shins, a second basket pops in 307.583→307.617 (blockers) | R1: each one tool in the same hands, never crossing another person; "the maiden's one basket stays on the ground once she sets it down, and no other basket appears" | passed v1 |
| 43 | 339.55–348.59 | the grown maiden's bun comes and goes over two braids (blocker) | R1 redraw: "all her black hair pinned up in one neat round bun ... no braids at all (nothing hangs down)"; motion keeps the one bun | passed v1 |
| 46 | 368.92–377.45 | the right cliff melts into the sea 373.20–373.95 (blocker); woodblock-print waves (minor) | R1 still camera (was a glide forward), "the land never turns into water", "low paper ripples and no tall curling or breaking waves" | passed v1 |
| 32 | 232.05–239.15 | treadmill, 236.90–239.15 (blocker) | R1 redraw a step past the door, back to us: a second straw hat popped onto his head 234.33–236.93 (blocker), near-treadmill. R2 "head stays bare, one hat hangs on his back", brisk strides: hat fixed, still near-treadmill (keyframe drew him ~55% of frame height). R3 redraw small and full-length down the lane: real walk-away, but after 2.3 s standing he turned to the camera as a different man (bald crown, Edo-farmer look) 234.60–235.35 (blocker). R4 same keyframe, walking from the first frame with the back locked ("we never see his face, only the back of his head"): no turn, one man, one hat, but slow short steps, ~3 s near the spot 233.0–236.0. R5 "briskly ... long, purposeful strides ... about half his first size": he walked backwards toward the camera 232.30–232.93 (1.4x), then slowed to R4's pace, ending on the same spot | 32@6 (round 4's take) put back; slow walk accepted (still open) |
| 40 | 312.94–323.70 | double-headed fork and an extra pole (blocker); boulders float and stack into a pillar 316.0–317.3 (should-fix) | R1 "one spade, a single pole with its two prongs at one end only"; stones tumble and are swept away: both fixed, but "cracks" drew black branching lines over the water and cliff 313.9–314.45 (should-fix). R2 "gives way" instead of "cracks": no lines, but the young man's one shovel doubled into a two-handled tool 315.70–~318.2 (blocker), probably from "holding up their tools" | 40@1 (round 1's take) put back; its crack lines left (still open) |
| 29 | 205.52–216.74 | the pools never drain, the payoff missing (should-fix); surf on the horizon (minor) | R1 "drain one by one into the ditches": a second identical Yu dug beside him all beat (5 diggers, blocker), no drain. R2 redraw one wide pool with a fresh ditch and four named diggers, "only four": a second, larger Braided Maiden stood in the river all beat (blocker), a basket from nothing; still no drain | posted take and keyframe put back (29@4k on films); drain left (still open) |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 29 | 205.52–216.74 | **Owner's call.** The pools stay the same size; only the four tiny diggers move; white surf grows and fades on the horizon 214.5–216.3 (minor); the caption covers the diggers' feet | both retakes with diggers in shot pasted a fifth digger from a cast sheet (Yu, then the maiden): each fix made it worse | Recheck's idea, untested: an unpeopled landscape with `"cast": {"29": []}` in the fix manifest (no sheets sent; the key exists since commit 9c0f0fc, and like `motion` it needs 29 in the retake list) plus a `visual` with no people (29 now has yu, villager-elder, villager-youth, villager-maiden), the floodwater drawn near the camera (Omni did drain a near pool it invented), "No people appear". Don't send diggers again, and don't reuse the manifest's current 29 wording |
| 4 / 5 | 23.75–35.71 | **Owner's call.** The same Sturdy Young Man (red headband, brown vest) is in the cave group (4) and the tree group (5), though the lines set up two groups | accepted (Claude's ledger: minor, skip unless retaken); a retake alone can't take him out of keyframe 5 (his sheet goes with the beat and could paste him back); when this was decided the fix manifest had no way to change a cast | redraw keyframe 5 with the maiden alone (first inspector's wording: she ties one leafy branch on the roof, the other branches lying beside her) together with `"cast": {"5": ["villager-maiden"]}` (beat 5 now has villager-maiden and villager-youth) and 5 in the retake list; it also changes beat 5's clip, which passed in v1 |
| 32 | 233.0–236.0 | a slow, heavy walk away: ~5 short steps for ~1% of frame progress, ends at ~0.8 of his first size, far from the river | accepted after 5 takes; the 4th is the best | three takes from this keyframe stop at the same spot on the lane. Don't ask for more distance or brisk strides (walked backwards), don't open on him standing (he turns and his face drifts), don't draw him big (treadmill). If retried, change the shot, not the words (untested) |
| 40 | 313.9–314.45 | black branching crack lines grow out of the plug over the water and cliff for 0.55 s; minors: the plug swells into a heap 314.45→314.48, the maiden's shovel shaft smears across her face 316.72–316.85, a white puff above the elder 317.1–317.9 | the only retake (R2) doubled the young man's shovel | recheck's wording: keep "gives way" (no "cracks"), drop "holding up their tools", name each tool ("Yu one spade ... the other three one shovel each; nobody picks up a second tool"). Keep 40@1 if worse |
| 36>37 | 282.16–282.7 | minors: Yu's basket appears at the cut (keyframe 36 has none), the spade goes upright to diagonal, Yu ~15% bigger in 36 than 37 | minor; a basket alone isn't worth a redraw | if 36 is ever redrawn, add "a woven basket at his left hip" |
| 13 | 92.0–98.0 | minors: the bank tiers into a stepped earthwork with a dry ledge; the flood is hidden behind it for most of the beat while the line says it rose | passed | optional redraw: the bank fills the middle from edge to edge with a band of floodwater above its top |
| 12 | 81.8–85.5 | minor: the bank rises between us and Gun, who ends on the water side, hidden to the waist | passed | none needed |
| 8 / 9 | 49.82–62.65 | minors: 8's "hillside high above" is a flat mud bank level with the flood; 9's spades look like pointed grey steel shovels (also in keyframe 13) | passed | if redrawn: "wooden spades" named again |
| 20 | 141–146.4 | minors: the groove and inflow sit under the caption scrim; the ridges aren't clearly formed; the prongs lift briefly 142.35–142.65 with nothing falling | passed | none |
| 1 / 25 / 19 | | minors: 1's spreading flood is in the scrim-darkened lowest third; 25 opens on Yu large (continuing 24) and the prongs swap sides inside the 24>25 dissolve; 19's stream is a small waterfall, his hat moves from back to head at 19>20 | passed / accepted | none |
| 2 / 7 / 11>12 / 13–15 / 21 / 38 | | accepted minors: 2 ends with roofs still above water (line: only treetops); 7's house half under; the Xirang lump melon-sized then orange-sized; Gun's wall a bank, a wedge cliff, then a block dam with a beam; 21's waterfall dissolves instead of thinning; 38's mountain doesn't visibly block the river | minor, never retaken | 15 if redrawn: "the same long rounded bank of packed brown earth, now towering, with no blocks, beams or stones"; 38: "a long jagged ridge stretches right across the river from bank to bank" |

## Lessons for this film
- Buildings near water grow and sink (1, twice): a keyframe with no buildings and a motion naming none fixed it.
- Clods (20, three takes): any lifted clod vanished, fell in the water or floated across his legs. "No clods: drag the
  prongs to scrape a groove; nothing is lifted, thrown or dropped" worked.
- A spade's pole lying across where a child reaches for the hand doubles (36, twice). Planting it upright on the far
  side, the empty hand toward the boy, fixed it (verified, R2).
- A held hand: "keeps hold of it to the end" let go twice; "his two hands stay closed around Yu's hand and never open
  or let go" held (36 R4; worth marking verified in directing.md).
- A redraw beside an unredrawn neighbour moved the place (36's gate): name the neighbour's set in the visual.
- "holding up their tools" grew a second tool in a raised free hand (40 R2); "cracks" drew crack lines in the air (40 R1).
- Lift-and-turn with a prop gave a one-frame mirror flip and a spade through the hat (34); wave-and-point without it was clean.
- A high aerial shot of diggers with their cast sheets pastes in a fifth digger (29, twice). The manifest's `"cast"` key
  can leave the sheets out (后羿射日 37 and 39: it stopped the 金乌 sheet's crow at once).
- End each beat on the next keyframe's opening pose (12>13 bank height, 20>21 leaning, 36>37 hand in hand).
- After put-backs on films/, render with a NEW experiment id from films/pw_dayu (dense-r1 v10 rendered from its own v9).

## Listen
- 水涨 in beat 13 (85.56–97.83): 水涨一尺 … 水涨一丈 … 水也越涨越高; 涨 should be zhǎng. Also 涨 in beat 3 (17.84–23.75).
- Pronunciation guide: 鲧 = 滚 (gǔn: beats 8 9 11 17 18), 息壤 xī rǎng (11 17), 涂山氏 Tú shān shì (23 25 33 45). Also 启 qǐ
  (31 34 45; 小启 33 36 37) and 大禹 (47). No narration judge ran on early versions (rate limits): by ear.
- From notes made before the dense inspection (the narration is unchanged since): beat 1's 一场 read chǎng in all seven
  recordings (cháng is the dictionary reading here), and 漫 in beat 1 heard as mò; take 2 of beat 1 fixes 漫 but is
  creakier, a free switch with `"use_voice_take": {"1": 2}` (not in the manifest). Also 露 (beat 2, which already uses
  voice take 3) and 启已 in beat 45 (tone sandhi): owner's ear.

## RedNote version (Chinese only)
- `experiments/dayu-zh-only` v2 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions and
  its Chinese title only (`paperwing/runs/pw_dayu_zh_only.json`, `"captions": "zh"`), 6:38, $0. Its picture and
  narration are the film's own.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
