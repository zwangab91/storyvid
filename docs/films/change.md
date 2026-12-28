# 嫦娥奔月 / Chang'e Flies to the Moon (films/pw_change v3)

State: films/pw_change v3 (2026-12-17 18:42), total $101.97 (+$18.45 in the dense-recheck fixes, over the posted v2's
$83.52). Chinese narration, 48 beats, beat 48 ends at 375.94. Fix manifest: paperwing/runs/pw_change_long_fix.json
(budget_usd 117; `locked_cast` 后羿 from films/pw_houyi@1, `recast` 帝俊, peak_limit -3: keep all three in later
fix manifests). Experiments:
- change-long: the long film (v34 promoted as films v2, the posted film).
- change-dense-r1: the dense-inspection fixes. v1 round 1 ($10.13: 15 clips, 4 keyframes). v2 round 2 ($3.36: 5
  clips, 4 keyframes; beat 17's clip refused by the safety filter). v3 "no changes", v4 and v5 beat 17's clip "too
  many requests (rate limited)": the Gemini spend cap of Dec 16, not a fault of the beat; round 2 was rechecked on a
  local render of v5. v6 round 3 ($3.13: 5 clips, 1 keyframe). v7 round 4 ($1.26: 2 clips, 1 keyframe). v8 put back
  4@6. v9 round 5 ($0.57: 1 clip, rendered with 4@6 in it). v10 verdict pass (Claude), promoted as films v3. No
  put-back was needed on films/ afterwards.
Film times below are the film's own seconds; the narration was never re-recorded, so they hold in every version.

**The manifest does not match the film for beat 4.** Its motion 4 is round 4's ("lays the red bow and the quiver ...
together", which floated the quiver); the film holds round 3's take (4@6), made from "hands the red bow and then the
quiver ... keeping hold of each until Hou Yi's hands have closed on it ... holds the bow upright at his side". A put-back
leaves the saved prompts as they were, so `retake 4` would send round 4's failed wording. Every other beat's manifest
wording is the one that made its passing take.

## History
- Posted v2; the dense inspection (four inspectors, every 1/8 s) found 33 findings: 7 blocker, 8 should-fix, 18 minor,
  including the owner's three (7 the glitching dancer, 10 the melting shuttle, 13 the 180° twist).
- Round 1 (v1): 15 beats retaken (4 7 10 13 17 24 32 34 35 37 40 41 45 47 48), 4 redrawn (32 40 41 47). 9 passed;
  4 17 32 34 40 47 came back.
- Round 2 (v2, rechecked on v5): 4 17 32 34 40 47, redrawn 17 32 40 47; 17's clip never came (safety filter, then the
  spend cap). 40 passed; 4 32 34 47 still wrong.
- Round 3 (v6): 4 17 32 34 47, redrawn 32. 32 34 47 passed; 4 best so far; 17 grew a blocker.
- Round 4 (v7): 4 17, redrawn 17. 4 grew a blocker (4@6 put back, v8); 17 down to splashes.
- Round 5 (v9): 17 passed. Verdict, promotion.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 7 | 43.93–51.53 | (owner) the dancing ring morphs 45.33–45.47: the bearded man and the light-blue-top woman doubled, figures jump (blocker); a dancer's short hair grows into a bun 46.50–46.60 (should-fix) | R1: a loose ring that stays in place, swaying and lifting joined hands, nobody moves round it; "no two villagers look alike", "every villager stays one person with the same face, hair, clothes and size", "those with their backs to us keep their backs to us" | passed v1 |
| 10 | 65.63–72.33 | (owner) the shuttle melts into the warp 71.73–72.33 (blocker) | R1: "stays a solid wooden shuttle gripped in her fingers and in plain view to the very last frame, and she never lays it down on the threads"; ends still sliding it ("disappears into the threads" dropped) | passed v1 |
| 13 | 88.33–97.43 | (owner) her chest swings round to face us while her hips face away, 90.85–94.30, then snaps back in one frame (blocker) | R1: his arm round her shoulders, her head on his shoulder, no head turn asked; "their heads, shoulders and bodies never turn toward us ... we never see Chang'e's face, only the back of her head and her long black hair" | passed v1 |
| 24 | 167.81–179.61 | the right window turns to night with a full moon ~177.4–179.6 (should-fix) | R1: "The daylight in the room and the daylit green hills in both windows stay exactly the same the whole time: no moon and no night sky"; ends on the elixir glowing in the nook | passed v1 |
| 35 | 254.89–262.13 | fingertips overlap 259.1–259.8 while the line says they missed (blocker); clouds round his waist (minor) | R1: "a clear gap of dark starry sky, about a hand's width" that grows wider; she drifts up and away; he stays where he stands; camera still and "does not move closer"; "No clouds come into the picture" | passed v1 |
| 37 | 270.32–277.45 | the bow jumps to his other hand in one frame 276.280→276.313 (blocker) | R1: one action, the bow hanging from one lowered hand at his side; "never changes hands", "never lifts it, aims it or touches the string" (the old motion lifted it in both hands and let it sink) | passed v1 |
| 41 | 300.65–306.79 | the Jade Rabbit about twice a real rabbit (should-fix, with 40) | R1 redraw "seen from a little above", the rabbit "tiny: small enough to hold in her arms"; a short hop to her, not across the frame | passed v1 |
| 45 | 335.67–345.73 | his half-eaten cake turns into a third plate of cakes 342.43→342.63 (blocker); he sits half a head taller (minor) | R1: he takes one cake and "keeps holding it in his fingers ... never eats it and never holds a plate"; "only two plates of cakes" | passed v1 (height minor left) |
| 48 | 364.22–375.94 | father and girl let go to point during the closing moral 370.6–374.6; the camera rises off the hands (should-fix) | R1: "Every hand stays joined to the last frame: no one lets go, points or raises an arm"; camera still instead of rising | passed v1 |
| 40 | 293.13–300.65 | the rabbit about twice a real rabbit, ears at her eye level (should-fix) | R1 redraw "ear tips below her elbow": ignored, ears reached her shoulder, still 2x 41's rabbit. R2 redraw "no bigger than a real rabbit: sitting up, the tips of its ears come no higher than the red sash at her waist" + the same anchor in the motion | passed v5 (ears reach her chest; same size as 41/42) |
| 32 | 234.12–241.87 | camera pushes in, her slippers sit on the caption, she never visibly leaves the floor (should-fix) | R1 redraw "well clear of its lowest third" + still camera: she rises, but her slippers at ~89% of frame height, behind the caption. R2 redraw "slippers on the halfway line ... bottom third empty floor": 86% again. R3 changed the camera: "seen from high up under the roof beams, looking steeply down ... floorboards fill the whole lower half ... Chang'e is small ... no taller than a third of the picture" + "higher than she began": slippers at 76%, floor and shadow visible | passed v6 |
| 34 | 248.69–254.89 | Hou Yi hangs in the air 1.6 s beside the floating Chang'e, then drops in 3 frames (blocker) | R1 "one quick leap ... never hangs or floats": opened off the keyframe with Chang'e standing in the yard, he ran at her, both teleported at 251.10 (blocker). R2 "starting from the keyframe's pose ... one quick jump": hung ~2 s again (250.2–252.3). R3 "three short quick jumps one after another on the same spot ... he never stays up in the air. Only Chang'e floats": each jump ~0.55 s | passed v6 |
| 47 | 355.12–364.22 | the children, the line's subject, sit in the caption band and leave the frame as the camera rises (should-fix) | R1 redraw with five named children mid-picture: the clip pasted the sheet as a giant Chang'e in the sky, a second Chang'e and rabbit faded into the moon, six children (blockers). R2 redraw with Chang'e "small and clearly visible inside the glowing moon's disc", "nobody stands in the sky outside it": one Chang'e, faces above the caption, but a sixth child faded in at 357.55 (blocker). R3 same keyframe, each child named in the motion, "the paved yard to their left stays empty" | passed v6 |
| 17 | 117.16–123.49 | white splashes at every landing in the Weak Water (should-fix) | R1 "landing each time on the dry top of a flat stone ... no splashes, and his feet never touch it": splashes gone, but a sandal stood on the water 0.7 s and the keyframe's feather floated ~4 s. R2 redraw with the feather "drawn under, only the white tip showing": clip refused by the safety filter, then blocked by the spend cap; R3 made it: the feather lay flat and floated ~2 s (blocker) and he stepped onto it. R4 redraw with no feather at all, motion naming none: no feather, all feet on stone, but big splashes again (R4 had dropped the "feet touch only stone ... no splashes" clause). R5 same keyframe, the clause restored + "landing with both feet in the middle of the dry top" | passed v9 |
| 4 | 21.54–29.20 | the quiver hangs in the air ~6 frames at the handover 24.43–24.62 (should-fix) | R1 "keeps hold until Hou Yi's hand has closed on it": handover fixed, but with 3 s left to fill, the quiver teleported onto his back 27.70→27.73 and the bow jumped into a chest sling across his face (blockers). R2 "hugs both against his chest ... never on his back": the bow top whipped across his face 25.87–25.97 (should-fix). R3 "bow upright at his side, clear of his face": he passed the bow between hands and it slid over his face 0.3 s, 24.31–24.60 (should-fix, best). R4 "together into both hands ... each stays in the hand that took it": the quiver floated unheld 0.55 s, 24.43–24.97 (blocker) | 4@6 (round 3's take) put back; its 0.3 s bow pass accepted (still open) |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 4 | 24.31–24.60 | the bow's top slides up over Hou Yi's face for 0.3 s, solid and held, as he passes it between his hands; then it lies diagonally across his chest (minor) | five takes each traded one handover fault for another; accepted | the v7 recheck's untested idea: redraw the keyframe with the handover already made (Hou Yi holding the quiver at his chest and the bow upright beside it, clear of his face; Di Jun's hands still out, palms up) and a motion with no handover. Don't use "then the quiver" (forces the hand switch), "together" (lets go of the quiver), "hugs both against his chest" (whips the bow), or leave the last seconds empty (props get slung) |
| 1 / 6 | 2.58; 38.57 | the foreground pops as the title card ends (export, masked by the caption scrim); the last sun grows its rays in one frame (reads as "lighting up") | minor | if 6 is retaken: "the last whole sun slowly glows warmer and its rays grow" |
| 11 | 72.33–80.32 | the moon never rises (line: 看月亮慢慢升起来); it sits still behind them | minor, would need a redraw | redraw if ever needed |
| dissolves | 80.55–80.80, 88.55–88.85, 242.18–242.32, 345.97–346.17, 355.45–355.65, 364.45–364.70 | two moons side by side for ~0.25 s in the 11>12, 12>13, 32>33, 45>46, 46>47 and 47>48 dissolves | minor; each beat alone has one moon | draw the moon in the same place in neighbouring beats |
| 12 / 14 / 16 / 20 | | lopsided blinks (12); her fingertips rest in his palm, no clasp (14); 16 doesn't open on its keyframe (hidden by the dissolve); one of the three birds dips back into frame (20) | minor | 14 if retaken: "his fingers close gently around hers"; beware that 14 was refused several times as third-party content in the long-film rounds (its take is 14@3 from those rounds) |
| 24 / 25–30 / 27 / 28 | | he holds her hand from the stool (24); the cottage is a plank room in 24–25 but thatch and wattle in 28–30; she smiles calmly where the line wants worry (27); a waist ribbon floats in still air before the pill (28) | minor | 25 if redrawn: "thatch under the sloping roof, woven bamboo-wattle walls, a dark wooden roof beam with a small glowing hollow"; 28: "her ribbons hang straight down in the still air" |
| 32 | 235.0–236.4 | minors: she is drawn ~60% of the frame height (asked a third) and grows ~8% as she rises; white petals where silver dust motes were asked | passed | none |
| 34 | 249.9–252.5 | minor: the three jumps fall under 这时后羿正好走进院子, before 猛地跳起来 is spoken; at 33>34 she moves from above the eaves to eave height | passed | none |
| 17 | 123.50–123.66 | minors under the 17>18 dissolve: he swivels to face the camera after landing; the bow's tip hangs by his open hand | passed | none |
| 38 / 42 / 43 | | a tiny blue-green Earth globe in the sky and the landing not shown (38); she looks at the rabbit, not down at the world (42); the cottage sits right beside the moon (43) | minor | 38 if redone: "only stars in the sky, no planets or globes", draw her a hand's width above the ground; 43: "far below and much smaller, deep beneath the clouds" |
| 40 | 293.13–300.65 | minors: the rabbit's ear tips reach her chest, not her sash; its red ribbon is a belly sash in 40 but a neck bow in 41/42 | passed | if redrawn: "a red ribbon tied in a bow at its neck" |
| 45 / 46 / 47 | | Hou Yi sits about a head taller than the women (45); the mooncake table is under the caption (46); the children's legs are under the caption, faces clear (47) | minor | 46 if redone: the table "in the middle of the picture, well clear of its lowest third" |
| 7 / 10 | | petals settle in the foreground grass (7); the shuttle looks larger near her body (perspective) (10) | minor | none |

## Lessons for this film
- From behind: "their heads, shoulders and bodies never turn toward us ... we never see her face, only the back of her
  head" stopped the 180° twist (13), and asks no head turn of anyone.
- A prop to keep: "stays ... gripped in her fingers and in plain view to the very last frame, and she never lays it
  down" (10); "never changes hands ... never lifts it" with one action (37); "holds only that one cake and never holds
  a plate; only two plates" (45).
- A jump that hangs (34): one jump in a 7 s clip plays in slow motion (posted, R2); "three short quick jumps one after
  another on the same spot ... never stays up in the air. Only Chang'e floats" worked.
- Feet in the caption band (32): three wordings about where the feet go did not move them; changing the camera (seen
  steeply down from under the roof beams, the figure small) did.
- A feather the line names (17): any feather in the keyframe floats, lying or "drawn under"; take it out of the picture
  and out of the motion. Dropping "his feet touch only stone, never the water ... no splashes" brought the splashes back.
- A sheet pasted as a giant in the sky (47): draw her small inside the moon and say "nobody stands in the sky outside
  it"; a small figure in a wide shot clones into empty ground: name each child and give the empty yard a state.
- Two-prop handovers (4): each wording kept one rule and broke another; redraw the keyframe after the handover instead.
- The image model ignored "ear tips below her elbow" (40); anchoring to a costume part ("no higher than the red sash
  at her waist") got the size right.
- Safety filter: beat 17's clip was refused once (v2) and went through on a later run. In the long-film rounds before
  this, 12, 14 and 34 were refused as third-party content: put back an earlier take rather than restoring old prompts
  (a version holding the refused prompts reads the restore as a change and redraws).

## Listen
- Pronunciation guide: 后羿 = 后义 (Hòu Yì: beats 4–9, 13, 15, 23, 26, 27, 34, 36, 43–45), 帝俊 Dì Jùn (4), 昆仑山
  Kūnlún Shān (18), 弱水 Ruòshuǐ (17), 只差 zhǐ chà (35), 空着 kòngzhe (44). Also 西王母 (20–23).
- From the long-film rounds' notes (the narration is unchanged since): beat 43 (313.32–324.42) has both 后羿 and 后悔
  (她后悔了): check that 后羿 is not heard as 后悔 or the reverse. Owner's ear.

## RedNote version (Chinese only)
- `experiments/change-zh-only` v2 (2026-12-27), verdict pass (Claude): the film re-rendered with Chinese captions and
  its Chinese title only (`paperwing/runs/pw_change_zh_only.json`, `"captions": "zh"`), 6:19, $0. Its picture and
  narration are the film's own.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
