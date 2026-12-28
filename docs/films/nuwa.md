# 女娲补天 / Nüwa Mends the Sky (films/pw_nuwa v6)

State: films/pw_nuwa v6 (2026-12-17, ~22:59 UTC), total $168.40 (+$37.81 in the dense-recheck fixes, over the posted
v3's $130.59). Chinese narration with English captions, 49 beats, beat 49 ends at 419.65, end card to 423.15. Film
times are the same in every version below (no narration was re-recorded). Fix manifest:
paperwing/runs/pw_nuwa_long_fix.json (last changed in commit 6cce8ef, round 4; budget_usd 188; keep its
`pronunciation`, `use_voice_take`, `mood`, `recast` of gong-gong, zhu-rong and nu-wa, and `locked_cast` of nu-wa and
gong-gong in any later fix manifest). Experiments:
- nuwa-long: the long film's production (v22 promoted as films v2, v26 as films v3, the posted film).
- nuwa-dense-r1: the dense-inspection fixes. v1 round 1 ($18.39: 27 clips, 8 keyframes; beat 31's clip refused, "too
  long for the model"). v2 no changes. v3 beat 31 refused again ("prepayment credits are depleted"). v4 beat 31 and
  the render ($0.78, total $149.76). v5 round 2 ($9.98). v6 round 3 ($6.30). v7 round 4 ($2.37). v8 verdict pass
  (Claude), promoted as films v4.
- films v5: put back beat 47 from v3 (task=take 47@3, the posted take).
- nuwa-final: a new experiment, needed because a run on an experiment that has versions continues from its own
  latest version and ignores `from`. v1 rendered films v5, v2 verdict pass (Claude), promoted as films v6.
- Next round: a NEW experiment id with `-f from=films/pw_nuwa` (not nuwa-dense-r1 or nuwa-final).

## History
- Posted films v3 ($130.59). Before posting, 女娲 had been recast from a girl of about twelve into a woman of about 35
  (commit c92df10). 共工 and 祝融 had been redrawn as Chinese temple-mural gods; the owner had said 共工 looked like a
  Japanese anime hero (directing.md has the wording). The first people's sheet had its elders taken out of 6–12.
- Dense inspection, every 1/8 s of every beat: 56 findings, 14 blockers, 20 should-fix and 22 minor.
- Round 1 (v1–v4) retook 28 beats: 4 6 7 8 9 11 12 13 14 15 16 19 20 21 24 27 28 29 30 31 32 33 34 37 42 45 46 47.
  It redrew 6 13 14 16 24 27 28 31.
  - The recheck passed 13: 4 7 9 11 12 15 19 21 27 28 32 33 45.
  - Beat 47's take was worse than the posted one, so the posted take was put back.
  - The other 14 beats went back for another round.
- Round 2 (v5, total $159.74) retook 6 8 13 14 16 20 24 29 30 31 34 37 42 46 and redrew 6 13 14 20 24 30 31 42.
  - Passed: 6 31 34 37 42.
  - 29 passed with a should-fix left (a copy stone) and was retaken anyway.
  - 8 13 14 16 20 24 30 46 went back.
- Round 3 (v6, total $166.03, commit 4a9b656) retook 8 13 14 16 20 24 29 30 46 and redrew 13 16 20 24.
  - Passed: 8 13 14 16 30 46.
  - 20 and 24 were kept as the best so far.
  - 29 was worse.
- Round 4 (v7, total $168.40, commit 6cce8ef) retook 20 24 29 and redrew 20 24. All three passed and are kept:
  20@7, 24@7, 29@7.
- Finish: films v4 came from nuwa-dense-r1@8. Then 47@3 was put back (films v5) and nuwa-final rendered it and marked
  it pass, which became films v6.

## Beats fixed
R1–R4 are rounds 1–4. "Passed vN" is the nuwa-dense-r1 version whose take is in the film.

| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 4 | 27.24–35.16 | the tail grows a second tip, 30.13–33.5 (blocker) | R1 motion: "her one golden serpent tail stays coiled ... with only one pointed tip ... no loop of the coil opens or uncurls" | passed v4 |
| 6 | 44.26–52.14 | the keyframe has three figures, though the line says one (should-fix) | R1 redraw: the river came out blue-teal, so the colour jumped at both dissolves. R2 redraw: a golden-ochre Yellow River, as in 5 and 7, with R1's motion kept ("it stays one tiny clay child ... no other figure appears anywhere") | passed v5. Minor: it shows the finished child, not the scooping |
| 7 | 52.14–61.13 | across 6>7 the figure becomes a "praying monk", then a toddler 8–10× bigger, and 7 doesn't open on its keyframe, 51.1–52.72 (should-fix) | R1: "Starting from the picture as it is ... the same tiny bare clay child, no bigger than her hand, the only little person anywhere, and no adult or old person appears" | passed v4 |
| 8 | 61.13–70.03 | a child ghosts out at 63.05–63.35; the newborn merges, its clothes swap and the ring goes from 8 to 6 at 64.2–65.15 (2 blockers) | R1: the newborn turned see-through and came out dressed (62.9–63.3); a child popped into her palm (64.07); the palm child vanished and popped back (68.53, 69.33). Three blockers. R2: "she never puts it down" and 嫦娥 7's ring wording. The palm was fixed, but the ring circled and grew from 6 to 8 (pops at 65.59–65.84 and 68.51–68.67). R3: "There are only ever these six children in the ring, the same six from the first frame to the last ... nobody lets go, walks around the ring or changes places, and the grass around the ring stays empty" | passed v6: six in every quarter second |
| 9 | 70.03–77.13 | the ring goes from 8 to 6 with a merge, a vanish and a colour change, 73.0–73.32 (blocker); a clay lump pops in at 74.0 (should-fix) | R1: "her hands staying up in front of her chest, never over the children ... the number never changes: nobody merges, appears or disappears" | passed v4 |
| 11 | 85.23–93.73 | the hearth fire licks the wall, 87.2–88.5 (should-fix) | R1: "its flames staying inside the hearth opening and never rising above it" | passed v4 |
| 12 | 93.73–101.82 | the tail tip curls round the moon and slips behind it, 95.9–96.8 and 100.6–101.77 (should-fix) | R1: "its raised tip never moves toward the moon or touches it" | passed v4 |
| 13 | 101.82–110.42 | 祝融 gains a second staff (103.43); 共工 gains a second staff, then it vanishes and his pose jumps (107.37–108.93). Two blockers. A staff pops (104.47, should-fix) | R1 redraw plus staff wording: the staffs were fixed, but the Hokusai "Great Wave" stayed in the keyframe (103.45–103.92). R2 "robe-hem" sea: worse. The wave was bigger, and the R2 visual left out the staffs, so the staff faded from 共工's hand (104.49–104.75). R3 redraw: a low surge only at his feet, the sea "in low, flat bands of dark blue paper ripples", and one staff each named in the visual. Motion: "each holds his one wooden staff upright in the same hand ... nobody gains a second staff" | passed v6 |
| 14 | 110.42–116.41 | 祝融 fades out, 114.6–115.95, and claw-foam waves (minor) | R1 redraw: the tall curling crest stayed and 祝融 ghost-faded. R2: 后羿 45 / 大禹 46's calm-sea wording, and 共工 in boots. The waves were fixed, but 祝融 walked on the spot in the background, 111.0–115.4 (should-fix). R3: "his feet stay planted on the same spot the whole time: he takes no step" | passed v6 |
| 15 | 116.41–123.51 | 不周山 bursts with lava too early, 121.3–123.4 (should-fix) | R1: "the column stays whole and standing to the last frame, with no piece breaking off and no fire, glow or lava anywhere" | passed v4 |
| 16 | 123.51–132.12 | a ghost "seal" shape in the sky, 129.5–132.1 (should-fix) | R1, same keyframe: a second, identical stump rises at 127.837 (blocker). R2: the same clone at 127.000→127.033; the cause was the column standing off-centre in the keyframe. R3 redraw: the column "stands in the exact middle of the picture". Motion: "the lower half is the only stump ... the open sea to its left stays empty water" | passed v6; the planned 16@3k put-back was dropped |
| 19 | 148.01–155.68 | the waterfall re-forms six times, 149.9–154.1 (should-fix) | R1: "one steady, unbroken torrent that keeps the same shape" | passed v4 |
| 20 | 155.68–163.56 | an eagle grows a second head and splits, 3 birds become 5, 159.75–160.10 (blocker) | R1: two eagles merged into one two-headed bird (161.2–161.8), then tangled (162.45–162.8); the keyframe had put them in a tight triangle. R2 redraw, "three small far golden eagles": a fourth faded in (156.39), one split (159.98–160.18), and they had white heads. R3 redraw, two brown hawks in the top corners: a third grew in (156.95–157.20) and two fused (161.6–162.6). R4 redraw: "one single large dark-brown hawk ... the only bird in the picture". Motion: "there is only ever one bird in the sky and only ever two tigers" | passed v7. The tigers' trot is still open |
| 21 | 163.56–173.04 | a girl's arm ends in the man's hand, 166.2–170.5 (should-fix); sunbeams at night (minor) | R1: "each person keeps their own arms, and nobody's hand touches another person's face ... no light breaking through the clouds" | passed v4 |
| 24 | 190.80–200.85 | the turtle never turns to stone (blocker; the change had failed about seven times in production) | R1 redraw: no stone legs, its eyes open (195.75–197.0), crags grew and receded. R2, the result drawn as a stone statue on pillar legs: it drew a tortoise on its own legs with four separate pillars beside it. R3, "a stone turtle on four pillars, like a table top": four short tortoise legs and no pillars, so the line's 四条腿变成了石柱 went unshown. R4, an island-led visual: still a turtle, but on four tall, round, scaly grey columns of the same stuff as b25's pillars | passed v7 |
| 27 | 218.88–226.58 | she holds the dragon's whiskers, not its horns (should-fix); a fish fluke in 27–28 (should-fix) | R1 redraw: "holds the black dragon fast by its two antlers" | passed v4 |
| 28 | 226.58–234.21 | the fish fluke, shared with 27 (should-fix) | R1 redraw: she pushes its head under "until the whole dragon has sunk beneath the foam, tail last" | passed v4 |
| 29 | 234.21–244.85 | a red stone turns teal, 238.05 (should-fix) | R1: a yellow stone turned red in her fingers (238.42–238.60). R2, one action (lay the red stone in): it passed, but a copy stone faded into her fingers at 243.43, hidden under her hand. R3, a held pose after laying it in: worse; the stone melted (237.10–237.33) and popped into her hand (238.68). R4, the grip rule: "never letting go of it and never putting it down: at the last frame it is still in her fingers" | passed v7 |
| 30 | 244.85–251.95 | her hands are in the bonfire for 5 s, 246.9–251.9 (should-fix) | R1: a second black stone appeared (246.80, blocker); her hands were in the flames; the stones sat under the caption. R2 redraw, the hearth on the halfway line and the stone held over its far rim: the stone she set down jumped back into her hand (249.4–250.0). R3, same keyframe: "lowers the one black stone toward the low flames, taking the whole shot, and never lets go ... her hands never go into the flames" | passed v6, with a should-fix left (see Still open) |
| 31 | 251.95–263.05 | the black stone was drawn blue (should-fix) | R1 redraw (made in v4 after two refusals): four stones and no black one, the hearth under the caption, hands into the fire (258.2), the fire went out (259.5) and the melted pool turned back into stones. R2 redraw, "seen from the side and well above", five stones, one of each colour, including a glossy coal-black. Motion: "both hands folded in her lap to the last frame, never reaching toward the fire" | passed v5, better than the posted take, so no 31@3k |
| 32 | 263.05–271.43 | the hole is mended at once, 268.0–271.4 (blocker) | R1: "most of the hole stays wide, black and torn ... in plain view to the very last frame; no rays, ribbons or glow" | passed v4 |
| 33 | 271.43–278.91 | the lump crosses her face, 275.5–276.1 (should-fix) | R1: "to one side of her face and never in front of it" | passed v4 |
| 34 | 278.91–287.34 | the lump fades from her hands, 287.07 (blocker); day turns to night and the hole becomes a rainbow wreath, 283.5 (should-fix) | R1: the lump vanished (284.1–284.55), a fish fluke, a rainbow ring (285.0–286.4). R2: "holds the glowing lump up against the ragged lower rim ... in plain view to the last frame, with no rays ... the sun, the sky and the camera stay still" | passed v5 |
| 37 | 306.62–314.31 | the patch bursts and the ball floats up and fades, 309.33–314.2 (blocker); a boy vanishes at 308.92 (should-fix) | R1: the patch burst into petals (309.1); an in-clip dissolve showed two Nüwas (309.6–310.3); the patch sat on her head. R2: "One continuous shot, no cut or dissolve ... never bursts apart ... the tiny people on the ledge stay where they are, all of them" | passed v5 |
| 42 | 351.54–360.46 | bald eagles, 353.5–360.46 (blocker) | R1: a bald eagle again, a third eagle (356.2) and a nest (355.0). R2 redraw: "two small hawks", with no "eagle" and no "white-headed" | passed v5 |
| 45 | 376.71–384.81 | the team flips in 7 frames and the dragons pass through her, 379.57–379.80 (blocker) | R1: "the dragons and the chariot keep facing right the whole time and never turn around; there are only ever two dragons, each with one head" | passed v4 |
| 46 | 384.81–393.99 | the chariot falls apart, with a dragon head that has no body and her head floating, 388.0–392.3 (blocker); a 7th person walks in and merges, 385.4–387.4 (should-fix) | R1: it opened off its keyframe (the chariot faced left) and flipped at 389.17. R2, "starting exactly from the picture as it is": the dragons faded into the cloud (391.0–392.3), the chariot flew on with no dragons and a lone head, and it hovered for 5.5 s. R3: "from the very first frame the two dragons ... pull the chariot at a steady pace up and to the right ... both dragons stay solid and in plain view, harnessed ... only ever six people and two dragons" | passed v6 |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 20 | 155.68–163.56 | The owner's item. The two tigers are drawn in profile. Under 冲出 they trot almost on the spot (156.1–158.2, should-fix), then turn to a rear view (157.7–159.7) and bound away. The English caption says "eagles wheeled", but there is one hawk (minor). | Passed, because the bird count is finally right after v4–v6 each failed it. v6's tigers trotted the same way. | Untested: a motion-only take on the v7 keyframe with the tracking shot (verified on 牛郎织女 10): "The camera tracks sideways along with the two tigers as they race on toward the right in long leaps: the burning trunks and dark rocks glide past behind them toward the left; both tigers keep facing right ... there is only ever one bird in the sky and only ever two tigers ...". The risk is that a moving camera brings back a second bird. The caption is the owner's call (老鹰 can be one bird); find out whether changing the caption half of line 20 re-records the narration before doing it. Don't repeat: two or three birds, or the words "eagle" or "white-headed". |
| 24 | 190.80–200.85 | The owner's item, "the turtle sheet". A grey stone turtle, with a turtle's head and a grassy shell, stands on four tall scaly columns, where the visual asks for an island. Minors: its head rises back a little (196–199); Nüwa's hand reaches toward it (196.6–198.4), which reads as thanks. At the 23>24 cut (191.07–191.3), b23's jade-green swimming sea turtle with flippers becomes this grey turtle on pillar legs, and b23's sea stacks vanish (pre-existing). | Accepted: the island look was judged out of reach after three redraws (v5, v6, v7) each drew a turtle on its own legs. The sources don't say exactly what the owner meant by "the turtle sheet". The round-2 plan named the risk: the giant-ao sheet ("four massive wrinkled slate-green flippers ... wise amber eyes") goes with 24's keyframe and clip and pulls it toward the living turtle. | Untested: leave the turtle's sheet out of beat 24 with the manifest's `"cast"` (since commit 9c0f0fc), `"cast": {"24": ["nu-wa"]}` (beat 24 now sends `nu-wa` and `giant-ao`). Beat 24 must also be in the retake list. Redraw first (`stages=keyframes`, about $0.10) and make the clip only if the picture shows the island. Note: the manifest's 24 visual is already the island-led R4 text, and the take in the film is a turtle on column legs. Don't repeat: animating the change itself (failed about 7 times), or a visual led by "turtle". If 24 changes, redraw 23 to match. |
| 23 | 181.77–190.80 | The owner's item, "the flipper". A flipper slides through the shell (185.2–185.8, should-fix). The leaning pillars read as sea stacks (minor). | Accepted in round 1 ("fix only if retaken anyway"); 23 was never retaken. | A retake of 23 whose motion keeps each flipper outside the shell (untested). Do it together with any change to 24, so that the cut matches. |
| 30 | 244.85–251.95 | The owner's item. Flame tips lick her hands (245.50–245.85, and on and off after; should-fix). The clip's last 0.43 s is Nüwa's character sheet, which ghosts at 10–20% under the 30>31 dissolve (252.48–252.52, minor). The margin is only about 0.13 s if the render timing shifts. | Accepted as the best of three takes ("the cost of a beat about putting stones into a fire"). | Untested: a keyframe with her hands higher above the rim and a lower fire; 30@6 stays the fallback. Don't repeat: setting the stone down (it jumps back into her hand) or showing the stones in her hands at the fire's edge (a second black stone appears). |
| 29 | 234.21–244.85 | The owner's item, "the stone glow". A pink glow with sparkles round the stone (238.0–239.5) and a flare (242.7–243.4). Her mouth makes an "oh" (240.7–242.0). Her face reads young (pre-existing). All minor. | Accepted: the first take that keeps the one stone in her hand. | Untested: "a plain matte red stone", not recommended, because the stone count took four rounds. Don't repeat: laying the stone in (a copy appears) or a held pose afterwards (the stone melts and pops). |
| 21 and elders | 163.56–173.04 | The owner's item. Elders appear in 21, where the line names them (扶着老人). Later generations show grey-haired people too: 26 (two grandmothers), 35 (a grandmother and a bald old man), 37 (a grey-haired man on the ledge), 44 (a grandmother), 46 (a grandmother with a silver bun) and 47 (silver-haired grandmothers, whom the line names as 老人们). | No recheck found elders among the first people (6–12). Claude's earlier "elders only in 21" holds only for beats 14–25. | The owner's call. Taking them out of 21 or 47 means changing the line (the paperwing-manuscript skill), which re-records it. |
| 47 | 393.99–403.92 | The old folk don't point at the sunset, though the line has them do it (minor). | The film has the posted take (47@3). R1's take put the teal woman's hand on the red-robed woman's forehead (396.2–397.7) and still nobody pointed. | Rewrite the wording before retaking. The manifest's 47 motion is R1's rejected text ("The silver-haired grandmother on the left keeps one hand on her cane and slowly lifts her other arm to point ..."), so a plain retake repeats it. |
| 13 | 101.82–110.42 | A waist-high curling crest with fingered foam where water meets fire (102.9–104.8 and 106.8–110.4). Both gods stand in frontal sheet poses, static. Minor. | Accepted after three rounds. | The round-3 recheck offered fight wording but did not recommend it. Don't repeat "robe-hem". |
| 14 | 110.42–116.41 | A band of flames on the water fades in and out (110.67–111.17, 114.9–115.6). 共工 is stocky, then grows (112.4–113.8), and holds no staff. 祝融's staff is in his right hand here and his left in 13. Minor. | Accepted. | — |
| 16 | 123.51–132.12 | The slab rotates in one frame (127.14→127.18). A small woodblock curl at the right edge (127.27–130.3). The upper half bends like paper. Minor. | Accepted. | — |
| 19, 27, 28 | 148.01–155.68, 218.88–234.21 | 19: a one-frame strand reset (154.00→154.033). 27–28: a curling claw-foam wave at the right edge. Minor. | Accepted. | — |
| 31 | 251.95–263.05 | The black stone melts with no black streak (258.9–259.4). The first frame is held (the voice take). A three-quarter view, not a profile. Minor. | Accepted. | — |
| 32 | 263.05–271.43 | Faint rays from 269.5. Her hands are lowered palms up. The patch floats in the middle of the hole. Minor. | Accepted. | — |
| 34 | 278.91–287.34 | She holds the lump at her chest (280.9–286.4) rather than pressing it into the rim. A colour flare (280.8–281.7) and light ribbons (283.3–286.0). The moon half of the line is not shown. Minor. | Accepted. | — |
| 37 | 306.62–314.31 | The lump turns see-through and is gone (312.3–312.7), which reads as pouring into the sky. She holds it rather than pressing it. Minor. | Accepted. | — |
| 42, 45, 46 | 351.54–393.99 | 42: fern fronds fade in (357.9–358.7) and the tigers are partly behind the caption. 45: small children come into view from behind the cart (381.47–382.9). 46: a green feathery tail, and the camera rises with the chariot. Minor. | Accepted. | — |
| 6 | 44.26–52.14 | It shows the finished child, not the scooping of the clay. Minor. | Accepted. | — |
| 22, 29, 33 | 173.04–181.77, 234.21–244.85, 271.43–278.91 | Nüwa's face reads young or girlish in these keyframes, though her sheet is the grown woman. 22 also doesn't look up, and its tail is drawn in. Minor. | Accepted earlier, as pre-existing. | A redraw of those keyframes if the owner minds. |
| not retaken | — | All minor, accepted in round 1: 1 a sunburst rises and fades (6.0–10.5); 5 the reflection's chin is under the caption; 10 a branch fades in at the top left (78.0–78.33); 17 hairline cracks, not chasms; 19 the village sits in the caption band; 25 a pillar overshoots and light at the end (206.9–209.95); 26 a limb morphs (218.15) and the people stand low; 35 the flood doesn't rise and Nüwa is smallish; 36 her hands are skin-coloured again; 37 the caption covers the ledge people; 38 water on both sides of the dike. | Accepted. | — |

## Lessons for this film
- Birds: two or three in one sky merged, split or grew in v4, v5 and v6. One bird named as "the only bird in the
  picture", in both the visual and the motion, held (20, R4).
- "Eagle" and "white-headed" bring bald eagles (20, 42); "hawks", dark brown, fixed 42.
- The woodblock "Great Wave": the "robe-hem" wording made it bigger (13, R2). What held in 13, 14 and 16 (R3) was "low,
  flat bands of dark blue paper ripples" plus a low surge only where it is needed. "Calm sea, no tall curling or
  breaking waves" worked for 14.
- A redraw whose visual doesn't name a prop loses it in the clip: 13's R2 visual left out the staffs, and 共工's staff
  faded. Name each staff in the visual as well as the motion.
- A column off-centre in the keyframe grew a clone stump twice (16). A centred column, with "the open sea to its left
  stays empty water", fixed it.
- A transformation doesn't animate: draw the result (24). A visual led by "turtle" drew a turtle on its own legs three
  times; the island-led text got the column legs, though still not an island.
- A stone set down comes back as a copy or jumps into her hand (29, 30). The grip rule fixed both: never let go, and
  at the last frame it is still in her hand.
- A child set down turns into another child. "She never puts it down", plus a counted ring and "the grass around the
  ring stays empty", fixed 8.
- A small background figure walks on the spot unless he is told "his feet stay planted on the same spot ... he takes
  no step" (14).
- "Starting exactly from the picture" alone let the dragons dissolve. What fixed 46 was "both dragons stay solid and
  in plain view, harnessed ... the whole time", plus a steady climb from the very first frame.
- "One continuous shot, no cut or dissolve" stopped an in-clip dissolve that had shown two Nüwas (37).
- To draw the black stone, it took a view "from the side and well above" with the five stones named one by one, one of
  each colour (31).

## Listen
- 女娲: the guide spells it 女娲 = 女蛙. The narrator's 娲 sometimes rises toward 女娃 (commit 63d8854). Voice takes are
  in for beats 8 (take 3), 31 (6), 36 (2), 38 (5) and 39 (3); the sources say only 31's was for 女娲.
- Beat 4 (27.24–35.16): commit 63d8854 recorded six takes of it for 女娲, but no beat-4 take was ever put in (commit
  2bb61ed kept only 31's). Nothing I read says whether beat 4 reads 女娲 right. Listen to it.
- The guide also sets 共工 = 贡工, 巨鳌 = 巨遨, 冀州 (Jì Zhōu), 祝融 (Zhù Róng), 不周山 (Bù Zhōu Shān) and 五色石 (wǔ sè
  shí). Each recording is a fresh draw, and no ear check of these names is recorded.

## RedNote version (Chinese only)
- `experiments/nuwa-zh-only` v2 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions and
  its Chinese title only (`paperwing/runs/pw_nuwa_zh_only.json`, `"captions": "zh"`), 7:03, $0. Its picture and
  narration are the film's own.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
