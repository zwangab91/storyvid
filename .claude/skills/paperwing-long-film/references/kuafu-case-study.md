# Case study: Kuafu, 2.6 minutes to 5:17 (experiments/kuafu-long, Dec 10 2026)

The run this skill is drawn from. Page with every round's keyframes and before/after strips:
https://claude.ai/artifact/5oLTikUpo4PVa7Usb9bR7G (private to the owner).

## Start and finish

| | films/pw_kuafu_r3 v11 (start) | experiments/kuafu-long v26 (finish) |
|---|---|---|
| Story text | kuafu_zh.txt, 484 characters | kuafu_long_zh.txt, 1,065 characters |
| Beats | 19 | 42 |
| Length | 2.6 min | 5:17 |
| Clips passing the clip judge | 7/19 | 25/42 |
| Film judge (identity, coherence, style, engaging, aesthetics, music, narration, match) | 3 3 4 3 4 4 4 3 = 28 | 4 4 4 4 4 4 4 4 = 32 |
| Film judge major issues | 3 | 0 |
| Loudness / true peak | | -15.9 LUFS / -1.4 dBFS |
| Spend | $34.36 | +$143.76 (lineage total $178.12 in spend.json) |

The review's 11-dimension line still showed correctness 2 at the end: it is capped at 2 while more than one clip has
a major "direction" finding, and 17 clips kept a clip-judge major finding, mostly moments a viewer barely notices
(a stiff run cycle, an ear-snake stretching). "Done" was the film judge at 4 on all eight with no major issue, the free
checks clean, and the film watched in full: see SKILL.md, Phase 6.

## Rounds

| Round | Versions | Cost | What changed | Clips ok | Film judge |
|---|---|---|---|---|---|
| Build | v1 | $30.22 | fresh rebuild of the long text: 42 beats, 4 sheets, 42 NB3 keyframes, 42 Omni clips, narration, 3 cues | 10/42 | 31 |
| 1 | v2 | $19.38 | names by "A = B" (夸父 = 夸富, 邓林 = 瞪林), narration re-recorded; 30 blind retakes | 14 | 29 |
| 2 | v3–v4 | $15.40 | 24 blind retakes; put back 25@1 | 20 | 29 |
| 3 | v5–v6 | $25.61 | 18 new motion prompts; crowds redrawn as distinct people (3 4 7 40 41); 9 lines lengthened (5.0 → 5.3 min); v5 hit its budget, v6 finished | 18 | 30 |
| 4 | v7 | $14.02 | chase redrawn in profile; looping walks end in a pose | 20 | 29 |
| 5 | v8–v11 | $12.01 | **tracking shots** for travel; crouch before the leap (12); peak limit -2 dBFS; beat 12 refused once, a re-run filled it; put back 7 31 32 33 41 | 24 | 30 |
| 6 | v12 | $5.92 | **varied the chase**: high shot from behind (15), into the dawn (18) | 26 | 31 (identity 4) |
| 7 | v13–v14 | $4.07 | heat shimmer not smoke (25), mirage not thought bubble (29), Wei seen across the water (28); put back 9@2 25@1 | 24 | 29 |
| 8 | v15 | $2.34 | beat 20 from behind into the huge sun; glistening skin not sweat drops (24) | 26 | 30 |
| 9 | v16 | $2.97 | **staff in his right hand through 21–24** (keyframes); 28 drains the river | 24 | 30 |
| 10 | v17–v18 | $4.26 | "stays in the same hand" (not naming a hand); put back 12@12 33@6 | 25 | 29 |
| 11 | v19–v20 | $3.00 | staffs and sticks "stay in plain view" (26, 39); put back 16@12 | 26 | 30 |
| 12 | v21–v23 | $2.01 | beat 12 redrawn with the sun ahead; put back 33@6; re-render and review | 27 | 30 |
| 13 | v24 | $0.86 | **cut fix**: 33 ends in 34's opening pose and light | 27 | 30 |
| 14 | v25 | $0.81 | 27 drinks with the staff planted upright beside him | 26 | 30 |
| 15 | v26 | $0.90 | **transformation**: the far ridge in the shape of the fallen giant (35) | 25 | 32, no majors |

Wall clock: about 08:36 to 17:31 UTC, nine hours, mostly waiting for Cloud Run (a round with a dozen clips takes
20–40 minutes at `"parallel": 4`).

## Where the money went (the lineage's spend.json, v26)

| What | Calls | Cost |
|---|---|---|
| Omni clips | 247 | $155.92 (about $0.63 a clip, ~$0.07 a second) |
| Automatic review (clip judges + film, story and narration judges) | 288 | $13.42 |
| Keyframes and sheets (Nano Banana 3 and 2.1) | 110 | $5.59 |
| Storyboard, alignment, narration, music, style | ~120 | $3.18 |

Clips are 88 % of the cost, so the lever is **fewer wasted clips**: every failing clip is ~$0.63, and the build's 32
failing first clips cost about $20 before any direction was fixed.

## What moved the scores

- **Identity 2 → 4** (11-dimension line): distinct crowd members (round 3), then fewer off-model clips (rounds 5–6).
- **Coherence 3 → 4**: the staff consistent across keyframes (9–11), the 33→34 cut (13), the transformation instead
  of a vanishing body (15).
- **Technical 4 → 5**: `"peak_limit": -2` (round 5; the build's true peak was -0.4 dBFS).
- **Engaging 3 → 4**: varying the travel framings (round 6).
- **Duration 3 → 5**: the long text plus nine lengthened lines.

## Yields

- Blind retakes (rounds 1–2): 54 clips, 10 failing clips became passing, none went the other way in the verdicts,
  and 6 of those takes are in the final film. Worth one round right after the build; not two.
- Directed retakes (rounds 3–15): 112 clips, 12 failing clips became passing, 28 takes in the final film.
- Put-backs (`task=take`, free): six beats in the final film came back from earlier versions (7, 9, 16, 31, 32, 41).
  The final film's 42 clips come from 15 different versions.
- The film judge varies about ±1 between near-identical cuts: judge a change by the clip it targets and by watching,
  not by one point on the film score.

## What this skill changes from Kuafu's path

- **Pictures before clips** (Phase 3): Kuafu paid for 42 clips of a storyboard that broke the directing rules in about
  20 beats. Auditing keyframes and motion prompts first (audit_storyboard.py flags 23 of Kuafu's v1 beats, 19 of which
  failed their first clip) should save most of the ~$20 of wasted first clips and two rounds. Untested end to end.
- **One blind round, not two**, then directed rounds only.
- **Rules from the catalogue applied up front**: tracking shots for travel, varied framings, distinct crowds, one hand
  for the prop, no figures of speech, transformations instead of vanishing.

Expected with these: roughly $70–100 and 6–8 rounds for a new 5-minute film. That is an estimate from Kuafu's numbers,
not a measurement; report the real figure from spend.json after the first film made with this skill, and update this
page.
