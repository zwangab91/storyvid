# The Fisherman and His Wife (films/pw_fisherman_wife v7)

State: films/pw_fisherman_wife v7 (2026-12-17), total $124.91 (+$13.82 in the dense-recheck fixes, over the posted
v4's $111.09). English narration, Grimm, 48 beats (beat 48 ends at 384.90; the end card runs to 388.4). Fix manifest: paperwing/runs/pw_fisherman_wife_long_fix.json
(budget_usd 148; its `motion`/`visual` maps hold the wording of every beat's film take except 37 and 48: their posted
takes were put back, and the manifest's `motion` still holds the failed rounds' wording, R2's for 37 and R1's for 48).
Experiments:
- fisherman_wife-long (v19 promoted as films v2: the long film), fisherman_wife-en-title (@2 -> films v3, English
  title), fisherman_wife-b30 (@2 -> films v4, the posted film: beat 30's sceptre retake).
- fisherman_wife-dense-r1: the dense-inspection fixes. v1 (round 1, $4.58: 6 clips, 5 keyframes; the other 9 clips
  were refused with "too many requests (rate limited)"), v2 (round 1 refill, $6.36: 9 clips, 1 keyframe, render),
  v3 (round 2, $2.89: 4 clips, 1 keyframe, render), v4 verdict pass (Claude). Promoted as films v5.
- films v6: clips put back from films v4 (the posted film): beat 37 and beat 48 (task=take `37@4 48@4`).
- fisherman_wife-final: v1 a render of films v6 after the put-backs (free), v2 verdict pass (Claude) -> films v7.

Beat times below are film times; they are the same in v4, the experiment's v2/v3 and v7 (no line changed).

A next round: start a NEW experiment id from films/pw_fisherman_wife (`-f from=films/pw_fisherman_wife`). A run on an
experiment that already has versions (fisherman_wife-dense-r1, fisherman_wife-final) continues from that experiment's
latest version and ignores `from`; so does a render after further put-backs on films/, which needs its own new id.
Since commit 9c0f0fc a fix manifest's `"cast": {"N": ["id", ...]}` sets beat N's characters (`[]` sends no sheets);
like `motion` it remakes nothing unless N is in the retake list.

## History
- Posted film: films v4. Four inspectors watched every frame (beats 1-12, 13-24, 25-36, 37-48): 4 blockers (3, 24,
  27, 31), 7 should-fix (9, 16, 17, 22, 26 sync, 26 sea, 43), 17 minor (one of them the story note: no Pope stage).
- Round 1 (experiment v1+v2): 15 beats retaken, 6 of them redrawn (16 24 26 27 43 44); retake string
  `3 9 16 17 22 24 26 27 31 32 37 42 43 44 48`. Rechecks: 10 passed (9 16 24 26 27 31 32 42 43 44); 3 17 22 needed
  another take; 37 grew a new blocker (costume swap); 48 was unchanged (the keyframe causes it).
- Round 2 (experiment v3): retake `3 17 22 37`, redraw 17. 3, 17, 22 passed; 37 never falls out of bed.
- Finish: promoted, then the posted takes of 37 and 48 put back (films v6), rendered as fisherman_wife-final, films v7.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 3 | 13.99-18.51 (defect 18.28-18.70) | Hard cut inside the tracking walk at clip +4.3 s: the shore re-frames and he is on the flat rocks (blocker) | Posted motion ended "stops at the flat rocks": Omni cut to the arrival. R1: continuous side-on tracking walk, no arrival, "still walking at the last frame": no pop, but at +4.3 s the background cross-faded back to the clip's opening (should-fix). R2 (keyframe kept): "After a few steps he slows and stops, and the camera stops with him... from then on the shore stays where it is, and the waves keep rolling in to the last frame." | Passed in v3. Minor left: he stops by turning to face us, not in profile (17.6-18.0). |
| 9 | 48.15-54.59 (defect 53.5-54.5) | Flounder turns edge-on, becomes a spiky faceless fish, face pops back (should-fix) | R1: "always seen flat from the side with its two eyes and small golden crown toward us... never turns round or edge-on... only one flounder... still gliding just above the sand at the last frame." | Passed in round 1. |
| 16 | 104.91-110.88 | Sea clean teal right after "the clear sea had turned green and yellow" (should-fix) | R1 redraw: "murky chartreuse and olive-green with dull yellow streaks... with no blue or turquoise in it", "exactly three red-and-brown hens... well apart"; motion keeps the three hens in their spots. | Passed in round 1 (three hens held throughout). |
| 17 | 110.88-124.81 | A fourth hen pops in at 117.85 (should-fix) | R1: "only ever three hens, the same three... no hen comes into or leaves the picture": a cream hen turned brown in one frame (113.70), a hen appeared from nothing at her feet (114.40), 5-6 hens. R2 redraw with no hens at all (beat 16 shows them), flower beds down to the bottom of the frame, bench to the right of the door (as in 16); motion "Only the two of them are in the picture the whole time". | Passed in v3. Minor: he gestures as if talking ~2 s before his own line (112.4-115.0). |
| 22 | 162.53-170.62 | Fisherman walks in place at the foot of the steps (should-fix) | R1: he stands still, tips his head back: fixed, but the wife stepped out of the doorway, swelled 1.6x in half a second (164.9-165.4), walked down and ended as tall as him (blocker). R2: "She stays standing small in the arched doorway at the top of the steps, her head well below the top of the arch, the same size from the first frame to the last; she never steps out or comes down." | Passed in v3. Minor: he takes one or two small steps toward the steps at 163.0-163.8, inside the dissolve. |
| 24 | 178.01-186.33 | Ilsabill seen from behind turns her face round over her own back (179.7-181.7) (blocker) | Cause: "she looks from left to right" on a back view. R1 redraw: seen exactly from the side, she stands in profile facing left toward a wide arched window on the left half; motion "her face turned toward the window the whole time; she never turns her head or her body toward us". | Passed in round 1. Minor: head eases 20-30 deg toward three-quarter at 185.5-186.3, still looking away; redrawn profile a little gaunt. |
| 26 | 195.97-209.87 | (a) flounder dives at 203.9 so "Go home. She is king already." is spoken over empty water (should-fix); (b) sea no darker than the purple trip (should-fix) | R1 redraw: "dark slate-grey now, almost black-grey, with no purple, green or blue... heavy dark grey sky with no warm light"; motion: the flounder "stays up on the swell... does not dive or sink, and it is still there, speaking, at the last frame". | Passed in round 1. Minor: the fish is there before "He called"; his mouth opens during the narrator's words (198.1-202.4). |
| 27 | 209.87-215.88 | Palace with gilded onion domes and a minaret, Mughal/Agrabah (blocker) | R1 redraw: "a great old German royal palace of pale grey and cream stone... steep slate-blue roofs, pointed turrets with tall conical spires... Gothic arched windows... one very tall square stone tower with a steep pointed spire... No domes, no onion domes, no minarets, no cypresses." Motion unchanged. | Passed in round 1. |
| 31 | 232.38-241.87 | Head turns past the neck (235.3), torso snaps round, he broods facing us for 3.7 s (blocker) | R1: "Seen from behind... he keeps his back to us the whole time and never turns round, his face stays toward the sea, and only his shirt and hair stir in the wind." | Passed in round 1. |
| 32 | 241.87-252.07 | Fish's head goes under during "Go home" (248.25) (minor) | R1: "it stays up at the surface to the last frame and does not dive or sink." | Passed in round 1. |
| 42 | 323.67-336.00 | Letter-like marks ("COIK") in the foam for 3 frames at 333.15 (minor) | R1: speaks "for most of the shot; only near the end does it tip head first and plunge", "The foam and spray stay plain white, with no marks or letters in them." | Passed in round 1. Minor: its last sentence plays as its tail goes under (333.6-335.5). |
| 43 | 336.00-341.45 | The beat-16 cottage stands at home before the reveal and turns into the hovel in the dissolve; he drifts instead of walking (should-fix) | R1 redraw: seen exactly from the side, him on the right half facing left, mid-step, "No house, cottage, hut or building anywhere in the picture"; motion: sideways tracking walk to the left, the land gliding right, "still trudging on at the last frame". | Passed in round 1. Minor: torso and face are turned three-quarters toward us (feet in profile). |
| 44 | 341.45-348.69 | Same sideways glide as 43, he never recedes (minor; repetition) | R1 redraw: a muddy path runs straight away from us up the middle to the lone hovel (asked for b1's shuttered gable window), him seen from behind as a full figure; motion: walks up the path away from us, growing smaller, "still walking up the path, small, not yet at the hovel". | Passed in round 1. Minor: sky lightens across the 43->44 cut; hovel drew its door and window on the long side, not b1's gable window. |
| 37 | 280.39-288.94 | Window dawn drifts from red to a pale sun in a purple-grey dusk (286.0-288.9), back to red at 38 (minor) | R1: added "the window glows the same red the whole time": window fixed, but at 283.70 his nightshirt became the sheet's day smock and breeches in one frame, kept to the end (blocker; 39's line is "He pulled on his trousers"). R2: nightshirt named positively ("The whole time he wears only his long collarless slate-blue nightshirt..."), "loses his balance... at once" dropped: costume and window held, but he never falls out of bed; the fall happens off-screen in the 37->38 dissolve (should-fix). | Not fixed: posted v4 take put back (films v6). See Still open. |
| 48 | 375.08-384.90 | Wife's face bowed, eyes closed, mouth down at the warm ending (minor) | R1 motion-only retake ("she slowly lifts her face up into the warm ray... a small contented smile"): unchanged, because the keyframe draws her bowed; it added a worried glance (376.9-377.7). | Not fixed: posted v4 take put back (films v6). See Still open. |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| story | beats 25-37 | No Pope stage: king (25-30) -> emperor (31-34) -> sun and moon (35-37). | A manuscript/storyboard choice, not a frame fault; reported to the owner as their call. | Only if the owner wants it: a manuscript change and new beats (paperwing-manuscript skill). Changing lines re-records the narration and every beat's length. |
| 48 | 375.08-384.90 | The last shot: she keeps her head bowed, eyes closed, mouth turned down; the light falls on the wall, not their faces. Reads peaceful but a little sad against "let it warm her". | Owner's call (reported). The posted take was put back; Claude judged the bowed, quiet close suits Grimm. | Redraw + retake (the recheck's proposal). Visual: "...on the right his wife, slender with her chestnut-brown braid, cream kerchief and russet-grey dress, her face lifted into a bright ribbon of golden morning sunlight that falls across both their faces, eyes closed, a small contented smile on her lips, not sad; her hands folded in her lap, well clear of the lowest third." Motion: "She sits still with her face lifted into the warm sunlight, eyes closed, smiling softly and contentedly the whole time, never frowning and never opening her eyes; he looks at her and smiles... at the last frame she is still smiling in the sunlight." Do NOT retake from the current keyframe: round 1 proved a motion-only take cannot lift her face. The manifest's motion 48 still holds round 1's failed wording. |
| 37 | 286.0-288.94 (and 280.0->281.0) | In the posted take the red dawn in the window fades to a pale sun in a purple-grey sky, then is red again when 38 opens; across the 36->37 dissolve the half-risen sun sinks back to a sliver. | Owner's call (reported). Both new takes were worse (costume swap; no fall). The posted take has the clean fall in the nightshirt. | Retake from the same keyframe with the posted take's own motion (which made the fall) plus the window clause: "Starting from this pose, at her first words he jerks back in fright, loses his balance and slides off the left edge of the mattress at once, landing sitting on the carpet below the window, his back against the side of the bed, staring up at her; he stays sitting there to the last frame and never climbs back onto the bed. She stays kneeling on the bed, pointing at the window, which glows the same red the whole time, the red sun low over the far hills. There is only one fisherman; his white nightcap and long slate-blue nightshirt stay on, legs bare. There is only one crown, on the bedside table, and the camera stays still." Check the fall at 30 fps for the sheet's costume. If the day costume comes back, the same retake again with `"cast": {"37": ["wife-emperor"]}` (beat 37 now sends `fisherman` and `wife-emperor`), so his sheet's smock and breeches are not sent and he is drawn from the keyframe alone: untested on this film (Monkey King's beat 32 stayed on-model from its keyframe with no sheets). Do NOT repeat R1's wording (costume swap) or R2's long nightshirt clause without "loses his balance... at once" (he stayed on the bed). The nightshirt is slate-blue (only the cap is white). The manifest's motion 37 holds R2's wording, not the film's take. |
| 8 | 42.05-48.15 | The rod on the rock has a metal reel and line rings (3-7: a plain bamboo pole). | Minor, small in the corner; beat not retaken. | Only if 8 is redone: "his plain bamboo pole with a thin white line, no reel and no rings, lies on the rock beside him". |
| 10 | 57.03-57.30, 58.30-58.40 | His spreading hand sweeps into her folded arms; three hands tangle for a moment. | Minor, quick. | Only if retaken: "his hands stay in front of his own body and never touch her; she keeps her arms folded." |
| 1/12, 44, 46 | 2.6-8.6, 68.5-71.6, 345, 360 | The hovel's outside differs between views (door/window placement; 46 is a windowless shed drawn mirrored). | Minor; materials match, a child reads it as the same hut. | If 46 is retaken: add "a small shuttered window in its gable, as at the start". |
| 28->29->30 | 215.88-232.38 | The King's sceptre is in her right hand in 28, her left in 29 and 30 (steady within each beat). | Minor, across cuts. | If 28 is retaken, its visual could name the left hand. |
| 33 | 252.07-260.12 | The small fisherman wears his shirt tucked under a leather belt; trousers lose their patches. | Minor at that size. | If redrawn: "his loose untucked slate-blue smock-shirt tied at the waist with a plain rope (no leather belt), patched dark-brown trousers". |
| 34 | 260.12-266.93 | The tiny fisherman sits in shadow at lower left, hard to find as he speaks. | Minor, the composition works. | None. |
| 41-42 | 311.92-336.00 | After 40's pitch-black sea, a dark teal and grey-blue sea. | Minor, still a storm; 42's keyframe is teal, so the motion must not ask for black. | On a redraw of 41/42: "the sea stays black, with black waves as high as hills." |
| 45 | 348.69-354.44 | He stays in the doorway instead of stepping in. | Minor, reads as "He went in". | None. |
| 46 | 354.44-365.84 | The sun stays in one spot; it does not climb. | Minor; one sun, the clouds part. | Optional: "The golden sun climbs slowly up the open blue sky from just above the parting clouds; there is only ever one sun..." |
| 3, 17, 22, 24, 26, 42, 43, 44 | see Beats fixed | The minors left in the passing takes (listed in that table). | Minor. | None. |

## Lessons for this film
- Never end a short walk on an arrival ("stops at the flat rocks"): Omni cuts to it. "Keep walking to the last frame"
  in a 6 s clip looped back to its opening. Ending on a held pose with something still moving (waves) worked (b3).
- Hens: "only ever three hens" failed in two takes (b16 posted, b17 twice); hens drawn low under the caption multiply
  and swap colours. Leave them out of the close shot (b17 redraw).
- A back view told to "look from left to right" twists the head over the back (b24). Redraw her in profile at the
  window instead; "keeps his back to us the whole time and never turns round" held for the fisherman (b31).
- "Gilded domes" gives onion domes and minarets: name the European building outright and list "no domes, no onion
  domes, no minarets, no cypresses" (b27).
- Fish that must speak: "stays up... does not dive or sink, and it is still there, speaking, at the last frame"
  (b26, b32). "Only near the end does it plunge" left the last sentence over the dive (b42, minor).
- A figure in a doorway grows when the motion lets her move: anchor her size to the arch and say she never steps out (b22).
- The fall out of bed (b37) pulled in the sheet's day costume; naming the nightshirt fixed that, but only the posted
  wording ("loses his balance and slides off... at once") makes him actually fall. Where a sheet keeps being pasted
  in, a beat-level `"cast"` without that character's sheet is the remaining lever (untested here).
- The ending's feeling is in the keyframe (b48): a motion-only retake reproduced the same face.
- The sea's darkening across trips holds only when each trip's visual names its colour and "no blue/purple/warm light":
  clear blue -> murky chartreuse/olive (13-16) -> purple-grey (20-21) -> dark slate-grey (26) -> black under red (31-32).

## Listen
- "good Ilsabill" in the flounder rhyme, said twice: beat 14 (83.19-93.43) and beat 41 (311.92-323.67). No
  pronunciation guide is set in the manifest; nobody has checked it by ear in these rounds.

## RedNote version (Chinese only)
- `experiments/fisherman-wife-zh-dub` v6 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with Chinese
  captions and the Chinese title only (`paperwing/runs/pw_fisherman_wife_dub_zh.json`), 6:02, +$0.81 over the film
  (spend.json total $125.72). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 12, 0.18 s). Re-rendered on
  2026-12-28, $0, with Chinese captions that never end on a line of one or two characters (beats 15 and 26).
- Listen: 伊尔莎比尔 (beats 14, 41; guide 伊尔莎比尔 = 伊尔沙比尔) for the owner's ear; 墙缝 as fèng (2, 47) by pitch.
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
