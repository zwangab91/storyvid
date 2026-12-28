# The Nightingale / 夜莺 (films/pw_nightingale v6)

State: films/pw_nightingale v6 (2026-12-17 18:32 UTC), total $153.13 (+$26.14 in the dense-recheck fixes, over the
posted v5's $126.99). English narration with Chinese captions, 50 beats, beat 50 ends at 393.96. Film times are the
same in every version below (no narration was re-recorded). Fix manifest: paperwing/runs/pw_nightingale_long_fix.json
(last changed in commit f0a30af, round 4). Its budget_usd is 175. It recasts death, music-master and emperor, sets
mood {"40": "heroic-warm"} and title_order "narration", and has every beat's line. It has no house_look and no
locked_cast: keep these as they are in later fix manifests. Experiments:
- nightingale-long: the long film's production (v8 promoted as films v2, v20 as films v3, v24 as films v4).
- nightingale-en-title: v2 promoted as films v5, the posted film.
- nightingale-dense-r1: the dense-inspection fixes. v1 round 1 (Dec 16 07:34, $15.21: 21 clips, 15 keyframes; total
  $142.20). v2 (13:19) and v3 (13:27) are a first try at round 2 that billed nothing. v2's history note, cut short,
  says scene 5's keyframe failed; v3 is "no changes". The cause is not recorded in what I read, but the timing matches
  the Dec 16 spend cap in CLAUDE.md. v4 round 2 (Dec 17 16:08, $6.06; total $148.26). v5 round 3 (16:55, $3.11; total
  $151.37). v6 round 4 (18:17, $1.76; total $153.13). v7 verdict pass (Claude), promoted as films v6.
- No put-backs: each beat's take in the film is its latest, so the manifest's wording is what made the film.
- Next round: a NEW experiment id with `-f from=films/pw_nightingale`. nightingale-dense-r1 would continue from its
  own v7 and ignore `from`.

## History
- Posted films v5 ($126.99). Andersen sets the tale in China. Before posting, commit 63d8854 made these changes: the
  emperor's and Death's European crown became a Ming gold winged crown; Death got a jian and a red dragon banner; the
  Music Master lost his spectacles; the kitchen (11) and the cow (14) became Chinese.
- Dense inspection, every 1/8 s of every beat: 40 findings, 8 blockers, 11 should-fix and 21 minor. The plan fixed 23
  (every blocker and should-fix, plus four minors) and accepted 17 minors.
- Round 1 (v1) retook 5 8 10 12 13 18 20 25 28 29 32 34 37 39 40 41 42 43 45 47 49. It redrew 5 12 13 18 20 34 37 39
  40 41 42 43 45 47 49.
  - One design each from 36 on: the crown is the 36–43 crown from Death's sheet; the banner is beat 36's.
  - Passed: 8 10 12 18 20 25 37 39 40 41 42 43 47. Back: 5 13 28 29 32 34 45 49.
- Round 2 (v4) retook 5 13 28 29 32 34 45 49 and redrew 5 13 45 49. Passed: 5 28 34 45. Back: 13 29 32 49.
- Round 3 (v5, commit 3752316) retook 13 29 32 49 and redrew 13 32.
  - 13 passed.
  - 32 was accepted as the best of four takes.
  - 29 and 49 went back.
- Round 4 (v6, commit f0a30af) retook 29 and 49. Both passed.
- Finish: the pass at v7, promoted as films v6. No films put-backs.

## Beats fixed
R1–R4 are rounds 1–4. "Passed vN" is the nightingale-dense-r1 version whose take is in the film.

| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 5 | 25.29–35.07 | the nightingale is dove-sized (should-fix) | R1 redraw, high on a branch, "no bigger than his hand and much smaller than his head": worse. She came out sheet-sized, about three times his head, at his eye level, and he never looked up. R2 redraw as a medium shot, him waist-up, with "her whole body smaller than his face" on a branch a little above his hat brim. Motion: "slowly turns his face up toward the little bird" | passed v4 |
| 8 | 49.97–56.39 | the emperor's finger runs into the Chamberlain's face, 54.17–55.25 (blocker) | R1: the emperor points away to the doors. "His arm never reaches toward him and the two never touch" | passed v1 |
| 10 | 65.20–72.38 | the Chamberlain turns to face the other way in 3 frames, 68.45–68.55 (blocker) | R1: "his body facing us the whole time; he turns only his head". "Looks up the steps", which had started the turn, was dropped | passed v1 |
| 12 | 81.11–89.18 | the bird and her twig fade in from nothing, 83.47–83.73 (blocker) | R1 redraw: the bird is perched from frame 0, tiny, the only bird, and never flies off. The beat's cast is only the maid, so the bird comes from the text | passed v1 |
| 13 | 89.18–95.08 | a fifth courtier fades in (91.60–91.68), a cross of two others with the white-haired old courtier's head (blocker) | R1 redraw, a tight group of six walking away: at 90.10 the grey courtier turned into a second, larger kitchen maid. The keyframe drew the maid tiny and far ahead, and her sheet goes with the clip. The "young" and "old" courtiers also came out as a boy and a white-haired old man. R2 redraw: the group walks toward us with the maid in front, "four grown courtiers, all men of middle age ... no old men and no white hair". The people were fixed, but the keyframe copied 12's tree and the singing nightingale, who must not be found until 15–16 (blocker). R3 redraw: "deep inside the wood ... no big tree in the foreground ... there is no bird anywhere in the picture: the branches hold only leaves", with the motion word for word | passed v5 |
| 18 | 118.39–124.19 | the bird is pigeon-sized (should-fix) | R1 redraw: "just beyond her fingertips ... as small as a sparrow: shorter than one of the girl's small hands and much smaller than her head" | passed v1 |
| 20 | 131.53–140.47 | the song is drawn as Western sheet music across the emperor's face, 133.50–139.62 (should-fix); the maid stands in full view (minor) | R1 redraw: "soft golden sparkles ... no musical notes, clefs or lines of music; nothing passes in front of the emperor's face". The maid shows only her head, one shoulder and one hand round a half-open door | passed v1 |
| 25 | 165.03–173.86 | the toy fans a peacock tail and flaps before it is wound, 167.0–173.86 (should-fix) | R1: "A stiff toy, not yet wound up ... tail folded, never spreading or fanning out ... the only bird in the picture" | passed v1 |
| 28 | 193.06–203.69 | the emperor grins and sweeps his arm toward the Music Master, though the line is angry (minor) | R1, the emperor scowls and flings a sleeve away from him: now the Music Master acted out the emperor's angry line (199.4–202.0), and the emperor's open palm looked like pleading (should-fix). R2: the emperor "turns toward the empty open birdcage beside him and points down at it ... The Music Master stands still, his mouth closed" | passed v4 |
| 29 | 203.69–214.50 | the fisherman never shakes his head (should-fix) | R1, the shake as the only action: he shook three times, but the toy's tail became a five-eyed peacock fan that whipped for 9 s. R2 added "only its beak moves, and its wings and slender tail stay folded, never fanning out": the tail held, but there was no shake, and "Pretty" was lettered on the paving (210.86–211.33). R3, "from the very first frame ... left, then right, then left": no shake; his whole body glided and he grinned (206.97–211.62). R4: "slowly shakes his head no ... a little to the left, then a little to the right, his white beard and conical hat swinging with it; his shoulders stay still. His lips stay pressed shut, sad and never smiling" | passed v6: one slow shake, 205.8–207.7 |
| 32 | 226.22–234.54 | the Music Master neither looks inside nor shakes his head (should-fix); the hatch wobbles and the eye flashes (minor) | R1 had a gaze lock: no shake, only a tilt. R2 dropped the gaze lock: still no shake, just one look up and down, because the keyframe has him bent low over the bench. R3 redraw, upright behind the bench and facing us, with "shakes his head slowly from side to side, again and again": he turns down toward the bird and back, wobbles slightly, then sways. The bird stays still | accepted v5, the best of four takes (see Still open) |
| 34 | 241.33–247.43 | the Music Master wears crimson, and spectacles appear (should-fix) | R1 redraw, "deep plum-purple-and-gold brocade robes (purple, not red or crimson), no spectacles", backs to us: the costume was fixed, but they hurried in place and drifted toward us (241.9–244.3). R2, same keyframe: "From the very first frame ... walk briskly away from us ... growing smaller step by step at a steady pace" | passed v4 |
| 37 | 269.89–279.40 | the emperor reaches toward Death, not the bird, 272.9–277.3 (blocker) | R1 redraw, a close view: he lies on his side, his face in profile toward the bird on a table level with his face, his back to Death, who is small at the far right. Motion: "he never turns toward Death" | passed v1 |
| 39 | 288.68–297.33 | two nightingales, the sheet's bird pasted in (289.10–289.80), and a giant bird all beat that pops small at the 39>40 cut (2 blockers) | R1 redraw, plus "She stays tiny, no bigger than Death's hand, the only real bird to the last frame, and never grows or comes inside" | passed v1 |
| 40 | 297.33–304.04 | the lantern and the jewelled bird vanish in 40–41 (297.40–309.64, should-fix) | R1 redraw: the bedside table with the lantern and the toy at the far left, kept in plain view in the motion | passed v1 |
| 41 | 304.04–309.64 | the same | R1 redraw: the table at the very edge beside the pillow, and "no moon" kept | passed v1 |
| 42 | 309.64–317.49 | cartoon clouds fade in, 314.93–317.49 (should-fix) | R1 redraw and motion: "dark blue with only small scattered stars: no clouds and no moon appear" | passed v1 |
| 43 | 317.49–326.15 | the crown swells to double size at the 42>43 cut, 317.70–318.10 (should-fix); the garden of white roses is not shown (minor) | R1 redraw: the crown is "no bigger than the emperor's head" and the props lie "just where Death laid them", keeping their size and place. Death stands at the window gazing at a moonlit garden of white roses | passed v1 |
| 45 | 331.13–339.75 | the crown and banner change design from 43 to 45, 47 and 49 (should-fix) | R1 redraw with the 36–43 crown on the quilt: the banner was fixed, but the crown was still the emperor's own round cap (his sheet wins). He also lost his top-knot, the sword was gold and he faced the camera. R2 redraw: waist-up with the props out of frame, the top-knot back, his face toward the bird | passed v4: no crown in frame |
| 47 | 349.04–358.15 | the crown and banner design (should-fix) | R1 redraw: the 36–43 crown, and beat 36's banner lying flat on the quilt | passed v1 |
| 49 | 367.41–379.29 | the Chamberlain teleports back behind the door, 372.00–372.10 (blocker) | R1, the Chamberlain half behind the door: his head snapped to face us and he squared up in his sheet's frontal pose (371.63–372.00). R2 redraw, him frozen in the doorway facing us, hands folded in his sleeves, with the emperor "raises one wide sleeve in a cheerful greeting": in one frame (370.363→370.397) the emperor's arm jumped up and his sleeve became the sheet's crimson dragon robe, which stayed for 9 s. There was also a 0.17 s camera jump at 368.62. R3, "laughs warmly and nods ... one hand staying on his heart; his robe stays plain pale ivory, both sleeves too", with the toy line cut to "stay where they are": the brown toy came alive, flapped from 368.83 and split into two birds at 372.93. R4 restored "The one jewelled bird is a stiff toy, not yet wound up: it stands perfectly still on its cushion, its wings folded, the only bird in the room" | passed v6 |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 36–49, the crown | 259.33–379.29 | The owner's item. 36–43 show Death's sheet crown: a gold dome with two small standing dragons and a feathered wing on each side. 47 and 49 show a winged gold dome with a small finial instead of the dragons (minor). 45 has no crown in frame. In 7–28 the emperor wears his own round cap, which this crown does not match. | The plan took the 36–43 crown as the one design. Omni repaints Death's crown from his sheet whatever the keyframe draws (36, 37), so matching 7–28 needs a new Death sheet, and the plan ruled that out. | To match 7–28: a `"recast"` of death describing the emperor's own cap, then new keyframes and clips for 36, 37 and 39–43. To make 47 and 49 match 36–43: redraw them naming "two small gold dragons standing on top of the dome" (untested; risky, since 49's people and toy took four rounds). Don't repeat: a crown on the quilt near the emperor, which his sheet turns into his round cap (45, R1). |
| the jewelled bird's colour | 269.89–379.29 | The owner's item. The toy's sheet is gold and silver with rubies and sapphires, but it changes from beat to beat: golden-tan beside a round paper lantern in 37; silver-white beside a square iron lantern in 39–41; silver in 40–43; jewelled in 47's keyframe but a plain brown, sparrow-like bird from the clip's first frame; olive-brown with a white breast in 49, as the R2 keyframe drew it. Minor in each beat. In 49 a brown toy looks like the real nightingale, who has just flown off in 48. The real nightingale stays plain grey-brown. | Accepted "unless a redraw touches it" (round-1 recheck). | Untested: redraw 49's toy as "an unmistakable gold-and-silver jewelled ornament" (R3 recheck), keeping R4's motion and the Chamberlain's wording word for word. Beat 49 sends no bird's sheet (its cast is `emperor`, `lord-chamberlain`), so its toy is drawn from the words alone: also send the toy's sheet with `"cast": {"49": ["emperor", "lord-chamberlain", "mechanical-nightingale"]}` (since 9c0f0fc; untested). Beat 47 sends `nightingale`, `emperor` and `mechanical-nightingale`; the real bird sings in its line, so her sheet stays. The beat must be in the retake list. |
| 45 | 331.13–339.75 | The owner's item, "the quilt". The R2 redraw put him under a cream patchwork quilt on a plain low bed. 43, 47 and 49 have a deep-blue quilt and a carved dark-wood frame, and 46 shows a deep-blue corner. Mostly in the caption band (minor). His whispered thanks are played as an open-mouthed laugh at 332.1, 335.9, 338.4 and 338.9 (minor). The toy and the lantern are outside this closer view (accepted in the plan). | Passed: crown, top-knot and gaze were all fixed in this take. | If 45 is redrawn: add "under his deep-blue quilt, on the carved dark-wood bed" to the R2 visual and keep the props out of frame. |
| 32 | 226.22–234.54 | The owner's item, "the sway". Under "looked inside and shook his head" he turns down toward the bird and back (227.25–230.0). A barely visible wobble follows (230.05–230.85), then three slow, sorrowful sways with his eyes closing (231.5–234.85). It is not a crisp "no" (should-fix). The toy is about twice as long as his head is wide (minor). Orange autumn leaves fade in at the top of the window (227.73–228.0) and fall while the view stays green (minor). | Accepted v5: four takes from two keyframes and three wordings never gave a clear shake. | Untested, same keyframe: "Starting from the picture, the Music Master shakes his head no, slowly, again and again, turning his face to one side and then the other, as far one way as the other, his eyes open and sad, his mouth turned down, never smiling; his shoulders stay still and he is still shaking his head at the last frame. The jewelled bird stays still on its cushion, exactly as large as in the picture, its head and wings unmoving and its hatch open. The scroll stays under his arm and the camera stays still." Don't repeat: the gaze lock, or the bent-over keyframe (it gives looks up and down). |
| the old man | — | The owner's question: why does the old man look Chinese in a European tale? The fisherman (5, 29, 50) and the whole court are drawn ethnic Chinese. | Not changed, and no answer is recorded in the sources. Andersen sets the tale in China ("the emperor of China lived in a porcelain palace"), and the inspections judged the fisherman not out of place. The sources don't say which old man the owner meant. The round-1 recheck guessed the little white-haired courtier in 13, who has been gone since R2. | Ask the owner which beat he meant. If it is the fisherman, the look is a design call against the text's setting (a `recast`, then redraws of his beats). The manifest names no `house_look`. |
| 29 | 203.69–214.50 | One slow shake (205.8–207.7) that has settled before the words "shook his head" (207.77–208.47); then his head is still for 6.8 s. His mouth moves on the narrator's "he said" (210.2–211.3, 213.8–214.2). Small swirl clouds fade into the empty sky (204.2–205.2). The toy bobs on its feet as it sings. All minor. | Accepted: the shake came in 2 of 4 takes, and every other take grew a should-fix. | Untested (R4 recheck): "shakes his head no three times, slowly, his face turning toward us and back toward the bird each time ... even when the words are spoken". Don't repeat: "from the very first frame" (it gave a glide of the whole body) or "mouth closed in a sad frown" (it gave grins). |
| 49 | 367.41–379.29 | The camera pushes in slowly to 1.46× from 368.2, so the crown leaves the left edge from about 373.9, though the motion says the camera stays still. The Chamberlain's open-mouthed astonishment in the keyframe has closed by the clip's first frame. The emperor laughs mostly toward us. All minor. | Accepted as the best of four takes; the push-in reads as deliberate. | Don't retake just to hold the camera still: the toy and both people took four rounds. |
| 5 | 25.29–35.07 | She is about the size of his face, not smaller. He turns his eyes, not his face, up toward her. She sits at his eye line, not above his hat. Minor. | Accepted; better than every earlier take. | — |
| 13 | 95.3–95.6 | The maid's basket moves from her right hand in 13 to her left in 14, under the caption scrim. Minor. | Accepted. | — |
| 28 | 193.06–203.69 | The emperor's mouth moves about 1.5 s before his line (198.35–200.3). His other arm sweeps out, palm open, toward the Music Master (197.4–197.85). He drops his arms at 200.9 and stands calmly for the last 2.8 s. The cage is a different design from 23/27's. Minor. | Accepted. | — |
| 34 | 241.33–247.43 | The clip doesn't open on its keyframe (unseen, under the dissolve). They end half-size in the middle distance, not small at the far end. Minor. | Accepted. | — |
| 20 | 131.53–140.47 | Golden notes still drift from her beak (133.2–135.7), clear of his face. The maid's basket slides behind the door (138.6–139.3). Minor. | Accepted. | — |
| 8, 10, 12 | 49.97–89.18 | 8: the Chamberlain's bow is small. 10: a quick 12-fps snap (68.85–69.05), and the palace has red walls and yellow roofs. 12: the girl stands, and doesn't tilt her head up. Minor or quibbles. | Accepted. | — |
| 37, 40, 43, 47 | 269.89–358.15 | 37: the toy turns its head. 40: Death only tilts his head (297.4–304.0). 43: the moon fades in at the 42>43 dissolve (317.5–318.0), and Death faces us at the 43>44 cut (325.9–326.8). 47: the crown's finial, the brown toy, and a distant flock crossing the dawn sky from 352.65. Minor. | Accepted. | — |
| not retaken | — | All minor, accepted in round 1: 7 a 12-fps stretch (43.33–43.87); 14 a breath cloud from the cow (96.3–97.5); 16 the maid doesn't look up (108.9–112.5); 23/27 the cage trim differs; 26 the wound toy flaps (180.90–181.93); 27 a sunset between two daylight beats, and the bird hovers with a needle-thin wing tip (186.9–190.2); 30–31 the toy flaps while singing and its tail springs at "Whizz"; 31 a 12-fps jolt (224.17–224.87); 35 a serene smile; 35–37 the furniture is redrawn; 38>39 two moons in the dissolve (288.97–289.13); 41 the moon fades out (304.20–304.60, deliberate); 48 a curtain slides in (360.73–361.40); 50 the fisherman doesn't look at the bird (379.90–393.96). | Accepted. | — |

## Lessons for this film
- A bird whose sheet goes with the clip comes out sheet-sized beside a person. A medium shot that makes the person
  big, with "her whole body smaller than his face", fixed 5. "No bigger than his hand" in a wide shot failed.
- A keyframe is drawn with the one before it attached. With no new place named, 13 copied 12's tree and the singing
  bird. Name a clearly different place, and "no bird anywhere ... the branches hold only leaves".
- 13's crowd was fixed by a tight group walking toward a still camera, counted as "only these six", with the path
  bending out of sight close behind. A group drawn far apart invites morphs and newcomers.
- "Young" and "old" in the courtiers' descriptions gave a boy and a white-haired old man. "All men of middle age ...
  no old men and no white hair" fixed it.
- The toy comes alive unless it is told not to: "a stiff toy, not yet wound up: it stands perfectly still on its
  cushion, its wings folded, the only bird in the room" (49 R4; the same idea in 25 and 29). Cut it, and the toy
  flapped and split (49 R3).
- A big arm gesture from the emperor brought his sheet's crimson robe (49 R2). Keep the gesture small ("one hand
  staying on his heart") and name the costume ("his robe stays plain pale ivory, both sleeves too").
- Head shakes are a draw. A figure bent over, looking down, only looks up and down (32); an upright one sways. "His
  shoulders stay still" stopped a glide of the whole body. "Never smiling" stopped grins, but "lips pressed shut" did
  not hold: Omni lip-syncs the quoted words.
- To give a line to the right speaker, give him one action toward what he speaks of, and have the other man "stand
  still, his mouth closed" (28).
- Walkers seen from behind stop hurrying in place with "from the very first frame ... at a steady pace" (34).
- Death's sheet decides his crown in clips (36, 37). The emperor's sheet turns a crown near him into his round cap
  (45 R1). Frame it out, or recast.
- "The camera stays still" at the end of a long motion prompt did not stop a 1.46× push-in (49 R4).
- A quoted word in the line can turn up written in the picture ("Pretty" on the paving, 29 R2). It is chance; don't
  name it in the prompt.

## Listen
- None recorded. The narration is English, the manifest has no pronunciation guide, and the sources I read note no
  misread words.

## RedNote version (Chinese only)
- `experiments/nightingale-zh-dub` v3 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with Chinese
  captions and the Chinese title only (`paperwing/runs/pw_nightingale_dub_zh.json`), 6:12, +$0.56 over the film
  (spend.json total $153.69). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 50, 0.47 s).
- Listen: 乐师 (guide 乐师 = 月师, for yuè): probably yuè by its formants; the owner's ear decides.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
