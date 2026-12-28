# Thumbelina (films/pw_thumbelina v4)

State: films/pw_thumbelina v4 (2026-12-17), total $117.51 (+$19.13 in the dense-recheck fixes, over the posted v3's
$98.38). English narration, Andersen, 49 beats (beat 49 ends at 381.19; the end card runs to 384.69). Fix manifest:
paperwing/runs/pw_thumbelina_long_fix.json (budget_usd 145; its `motion`/`visual` maps hold what the film's clips were
made with: every beat fixed here kept its last, passing take). Experiments:
- thumbelina-long (@22 -> films v2, the long film), thumbelina-en-title (@2 -> films v3, the posted film).
- thumbelina-dense-r1: v1 round 1 ($11.22: 16 clips, 11 keyframes), v2 round 2 ($5.06: 7 clips, 3 keyframes),
  v3 round 3 ($2.86: 4 clips, 3 keyframes), v4 verdict pass (Claude). Promoted as films v4.
- No put-backs and no separate final render: v4 is the experiment's own v3 render.

Film times below are the same in v3 (posted), every experiment version and v4 (no line changed).

A next round: start a NEW experiment id from films/pw_thumbelina (`-f from=films/pw_thumbelina`). A run on an
experiment that already has versions (thumbelina-dense-r1) continues from that experiment's latest version and ignores
`from`; a render after put-backs on films/ also needs its own new id, and after a put-back the manifest still holds
the later (failed) round's wording for that beat. Since commit 9c0f0fc a fix manifest's `"cast": {"N": ["id", ...]}`
sets beat N's characters (`[]` sends no sheets); like `motion` it remakes nothing unless N is in the retake list.

## History
- Posted film: films v3. Four inspectors watched every frame (beats 1-12, 13-24, 25-37, 38-49): 38 findings,
  7 blockers (12 scale, 13 fish, 13 stem, 29 canes, 42, 45, 48), 14 should-fix, 17 minor.
- Round 1 (v1): 16 retakes, 11 of them redrawn (12 17 20 22 23 29 31 41 42 45 49); retake string
  `9 12 13 17 20 22 23 29 31 36 37 41 42 45 48 49`. Passed: 17 20 22 29 36 37 45 48 49. Retake again: 9 12 13 23 31
  41 42.
- Round 2 (v2): `9 12 13 23 31 41 42`, redrawn 12 41 42. Passed: 12 31 41. Retake again: 9 13 23 42.
- Round 3 (v3): `9 13 23 42`, redrawn 13 23 42. All four passed. Marked pass and promoted; nothing put back.
- The rule Claude kept throughout: every retake or redraw that shows her gives her size against something beside her.

## Beats fixed
| beat | film time | defect (severity) | what was tried, round by round | outcome |
|---|---|---|---|---|
| 9 | 59.35-68.14 | Mother Toad's leap floats ~1.3 s then snaps pose in one frame (67.47) (should-fix) | R1 "turns her back to us and clambers heavily down off the outer edge of the sill": she turned away, then flipped back view -> front view in one frame (65.00) (blocker). R2 "still facing us... slides down off the far edge of the sill": her lower body popped from in front of the sill to behind it in one frame (65.70) (should-fix). R3 "climbs down over the front edge of the sill toward us, one webbed foot at a time, into the reeds below the window, and sinks out of sight below the bottom of the picture, the shell last; she does not turn around, jump or float". | Passed in v3. Minor: a bed of cattails rises from the bottom edge (63.40-64.85; the keyframe has no reeds and the motion named them). |
| 12 | 82.68-90.48 | She is the size of the Toad's Son's head and taller kneeling than the walnut shell she slept in (blocker); Son drawn off his sheet (should-fix); croak drawn as a soap bubble (minor) | R1 redraw "no taller than half the Son's head": the image model drew her at sheet size and shrank the toads: 1.5x the Son's head, worse (blocker). Son and pouch fixed. R2 redraw: the toads "so big and close that only their heads, shoulders and the Mother Toad's raised webbed hand fit into the picture", her "no taller than one eighth of the picture's height and shorter than the empty walnut shell". Drawn with b11's keyframe attached. | Passed in v2 (her height about equal to the Son's head and the shell; pad 3.4x her). Minor: she is about 1/4 of the picture, not 1/8; the shell is a smooth bowl, as in 10-11. |
| 13 | 90.48-98.78 | A fourth fish fades away (95.80-95.95) and the bitten stem grows back (96-98.9) (two blockers) | R1 "only ever three fish... the stem stays bitten through": three fish held, but the stem was only nicked and the pad drifted off on a whole stem (blocker). R2 the stages of the break spelled out: stem still never cut (blocker), a fourth fish materialised (93.25), a fish changed its markings (94.17). R3 redraw with the stem already bitten in two in frame 0 (stub under the pad, ragged lower piece, a gap of water); motion "its two pieces never join... the gap of open water... grows wider to the last frame". | Passed in v3: the gap grows from about 45 to 160 px through "and nibbled the stem in two" (96.26-98.33). Minor: see Still open (fourth fish). |
| 17 | 120.58-127.68 | Beetles stand upright on two legs like people while sneering at her two legs (should-fix) | R1 redraw "drawn as in the beat before: a real beetle resting low on all six jointed legs... none of them upright on two legs" (b16's keyframe attached); motion "every beetle keeps all six legs on the branch". | Passed in v1. |
| 20 | 141.51-148.41 | Robin, finch and blue tit only her size (should-fix) | R1 redraw from low and close: the birds fill the top half, "each three times as tall as Thumbelina, the robin's round red breast alone bigger than her whole body"; she sits on a clover leaf "no taller than the clover flowers". | Passed in v1. |
| 22 | 157.04-164.14 | Snow falls as tiny specks right after "every snowflake was as big as her head" (should-fix; specks drawn into the keyframe) | R1 redraw: "big white paper snowflakes, each one as big as her head... no tiny snow specks anywhere"; she is a small full figure walking toward us between stalks "many times taller than she is". | Passed in v1. Minor: cartoon shiver squiggles (161.52-161.95); a soft smile at the end (163.25-164.14) against "cold and hungry". |
| 23 | 164.14-172.44 | Same tiny snow specks (should-fix) | R1 redraw (head-sized flakes): fixed, but after the welcome she turned and walked back out onto the doorstep (170.6-172.4) (should-fix). R2 one small step and a held pose: she stepped back 55 px and the paw went back to mid-air (168.9-170.1) (should-fix). R3 redraw with the end of the action as frame 0 (the mouse's paw resting on her shoulder, both at the open door); motion "they stay side by side in the doorway in this pose to the last frame... big white paper snowflakes... keep drifting". | Passed in v3. Minor: 2-8 faint tiny specks per frame still fall; her head reaches the top of the apron, not its middle (b24 agrees). |
| 29 | 212.28-219.82 | Mole holds two canes at once (214.98) (blocker); grows a long pink rat's tail (should-fix); Mouse and Mole swap sides across the 28->29 dissolve and she jumps from kneeling to standing (should-fix) | R1 redraw "seen from the side exactly as in the beat before, with everyone in the same places" (b28's keyframe attached), "one paw on his single walking stick... his coat hanging down behind him with no tail showing"; motion: nobody walks, only one stick, in the same paw, "he has no long tail". | Passed in v1. |
| 31 | 229.42-238.58 | The "dead" swallow sits upright (should-fix); her head jumps between two poses three times in single frames (should-fix) | R1 redraw: he lies flat on his side as in 30 and 32 (b30's keyframe attached); motion: she keeps her ear pressed, lifts her head once. Both fixed, but "his breast feathers rise and fall... with his heartbeat" made his whole wing burst out from under the hay mat and flap (233.55-234.57) (blocker), and green leaves fell in the winter tunnel (236.0) (should-fix). R2 (motion only): "his wings stay folded under the woven hay mat and never open, lift or flap... Nothing falls from the roof, no leaves". | Passed in v2. |
| 36 | 268.00-274.90 | She smiles through her refusal and reaches as if to go (should-fix) | R1: "slowly shakes her head, sad and not smiling, her eyes lowered; then she reaches out and gently strokes the feathers of his russet throat in farewell, still sad". | Passed in v1. Minor: the head-shake is one slow sway. |
| 37 | 274.90-281.00 | The flying swallow flips breast-to-back in one frame (278.50) after hovering (should-fix) | R1: "climbs steadily up and away... in one smooth climb... we see him from below the whole time, his cream breast toward us, and he never turns over or hovers". | Passed in v1. Minor: still a slow climb at 276.0-278.9, he leaves at about half size; frame 0 has him perched on the rim (under the dissolve); she waves smiling right after 36's sad refusal. |
| 41 | 301.49-311.17 | Sunset sky and a knee-high flower against 42's midday sky and tall flower (should-fix) | R1 redraw: daylight, "no orange, pink or sunset colours", the tall red flower just above her head: fixed, but the Field Mouse's door came out 0.7x her height (b40 has 1.2x) and she cheered with both arms up on "Goodbye, bright sun!" (two should-fix). R2 redraw: she is "no taller than a third of the picture's height", "the doorway and its open round wooden door are each twice as tall as she is", one hand in a small wave, "her face sad, her mouth turned down and tears on her cheeks, not smiling"; motion "she never smiles". | Passed in v2 (door 1.3x her height, about b40's). Minor: during "Goodbye, bright sun!" (309.37-310.91) her head is bowed and eyes closed; she waved earlier. |
| 42 | 311.17-320.27 | The swallow lands only 1.2x her height, then she ties her sash to one of his feathers in 43 and rides him (blocker) | R1 redraw (her small in the left third, him a far speck): she came out over half the frame tall; he landed at 1.0x (blocker). R2 redraw with him gliding in, "three times as long as she is tall": Omni opened him smaller, landed at 1.1-1.2x; he lands during "She hugged a little red flower", she smiles at him during her plea, and he takes off at "There he was!" (blockers). R3 redraw with him already standing beside her, wings folded, his head at the top of the picture; motion "stands quietly beside tiny Thumbelina, watching her, while she keeps hugging the stem with her eyes closed and does not see him yet; only near the end he bends his head down close to her and chirps, and then she opens her eyes". | Passed in v3: 1.62x her height, kept from frame 0 to the end; story in order. Minor: still not the 3x asked; his chirp starts 0.37 s before "Tweet, tweet!"; she shuts her eyes again, smiling, in the last 0.35 s. |
| 45 | 336.37-345.34 | She is as tall as the swallow (blocker) | R1 redraw "about three times as tall as tiny Thumbelina; beside him the great white flower, wide open, reaches only up to his breast... her head no higher than his russet throat"; motion repeats the ratio. | Passed in v1 (1.6x her height, consistent with 43-44). Minor: two sashes (Still open); petals reach her hips, not her chest. |
| 48 | 360.75-370.65 | On take-off the swallow shrinks to 60% and regrows, and the column's carving changes (369.57-369.73) (blocker) | R1: "he does not take off: he stays perched on top of the same carved column to the last frame, at the same size, his wings still spread" (49 shows him home). | Passed in v1. Also removed the two swallows in the 48->49 dissolve (minor). |
| 49 | 370.65-381.19 | The storyteller's window sits under the caption for the whole line (should-fix) | R1 redraw "from a little further back", the swallow on his nest "in the upper middle", the window "in the middle of the picture well clear of its lowest third". | Passed in v1. Minor: the window's lower half is still in the darkened band; quick wing flicks. |

## Still open
| beat | film time | what a viewer sees | why it was left | the next fix to try, and what NOT to repeat |
|---|---|---|---|---|
| 43-45 | 320.27-345.34 (best seen 333.9, 339.0) | Two sashes: in 43 she ties "her sash" to his feather, yet she still wears her coral sash in 44 and 45 while he wears a red bow. | Owner's call (reported). Her character sheet has the sash, and every redraw drew it (directing.md's locked-costume case). | Either a line change for 43: "...and she tied a long ribbon to his strongest feather." It re-records the narration (every beat's length with it) unless done as a pickup. Or, untested: redraw 44 and 45 (both in the retake list) with `"cast": {"44": ["swallow"], "45": ["swallow"]}` (both now send `thumbelina` and `swallow`), so her sheet is not sent, and a visual that describes her dress "with no sash, no ribbon and no belt at her waist"; check her face and size against 43 before the clips, since without her sheet she may drift off her design. Do NOT redraw with her sheet still sent. |
| 13 | 90.70-93.63 | A fourth fish: the clip opens (under the 12->13 dissolve) on four fish, not the keyframe's three, and one fades out inside the school as they dart left (93.50-93.63, 3 frames, above the captions). | Owner's call (reported). The recheck judged it not worth a paid retake that could lose the stem, which took three rounds. | If wanted, one retake from the current v3 keyframe (it already draws three fish and the stem in two) with the same motion; keep the cut stem in frame 0. Do NOT go back to a whole stem in the picture: Omni would not cut it in two takes. Other minors in this take: the pad glides ~280 px in 1 s at 92.16-93.3; the fish are 0.85x her height, not longer than she is. |
| 35 | 259.95-268.00 | The swallow is small next to her in the beat before 36 (not retaken). | Never retaken. The sources disagree on his size here: the round-1 recheck measured about 1.1x her height, the first inspectors about 1.7-2x (25-37) and about 2.5x (38-49). | Measure it first; if the owner wants him 3x everywhere, 35 needs the same kind of redraw as 42/45. |
| 24-29 | 172.44-219.82 | The Field Mouse is only 1.2-1.45x her height (prompts asked 2-3x). | Minor, consistent across the film; the redraws kept the existing mouse wording. | None unless the owner asks; a change would have to cover 23-29 and 38-41 together. |
| 1->2 | 2.6-15.62 | The potted plant on the sill in 1 is gone in 2. | Minor. | None. |
| 3->4 | 15.62-28.38 | The tall tulip is short in 4, and the window changes. | Minor. | If 4 is redrawn: "the same tall tulip, its stem twice as tall as the pot". |
| 15 | 109.8-112.5 | Standing on tiptoe she is twice the water-lily flower's height. | Minor (posture). | If retaken: "she stays kneeling and is lifted from her knees". |
| 21 | 155.10-156.07 | One big snowflake rises while the others fall. | Minor. | If retaken: "every snowflake drifts downward". |
| 22, 23 | 157.04-172.44 | The "frozen stubble" was drawn as ripe standing wheat in the posted film. | Minor; left so 22-23 match the same field in 40-42. Not rechecked after the redraws. | Only together with 40-42: "short, cut-off dry golden stalks of a harvested field, no ears of grain left on them". |
| 24 | 172.44-179.83 | Her leaf shawl, hung on a peg, reads as a bundle of herbs. | Minor. | None. |
| 26 | 188.70-196.10 | The "golden note-shapes" are written music notation that flickers. | Minor, a picture-book convention. | If retaken: "soft golden sparkles of light drift from her toward the Mole". |
| 32 | 238.58-245.40 | "Though she trembled at his size": she never trembles. | Minor. | None. |
| 35 | 259.95-268.00 | "In spring she opened the hole in the roof": it is open from the first frame. | Minor. | None. |
| 37 | 274.90-281.00 | The roof hole is drawn as a huge cave mouth (a small hole in 35-36). | Minor; a redraw for a minor. | If redrawn: "a small round hole in the earthen roof, high above". |
| 44 | 330.04-336.37 | She rides on top of his back in full view, not "beneath his feathers". | Minor. | None. |
| 47 | 351.90-360.75 | Two flower people hover with their feet dangling; two look smaller than her; the new wings never open. | Minor, reads as fairy-like. | If redrawn: "each standing on the petals, feet hidden among them". |
| 9, 12, 22, 23, 36, 37, 41, 42, 45, 49 | see Beats fixed | The minors left in the passing takes. | Minor. | None. |

## Lessons for this film
- Her size: a ratio against another figure ("no taller than half the Son's head") was met by shrinking the other
  figure. Put the big creatures partly out of frame and give her size as a share of the picture (b12 R2).
- The image model under-draws asked ratios (asked 3x, drew 1.6x, b42/b45); check the keyframe's scale before the clip.
- A big creature drawn standing in frame 0 keeps its drawn size to the end; drawn flying in, or as a far speck, Omni
  picks a size about her height (b42 R1-R3).
- An arrival line with the arrival already in frame 0: "he is already there; she sees him only at his chirp" played
  in order (b42 R3).
- Omni will not cut a stem the keyframe draws whole (two takes); draw it already bitten in two (b13 R3).
- An embrace that is spent early comes undone; draw its end as frame 0 and hold it while the snow keeps falling (b23 R3).
- "Breast feathers rise and fall with his heartbeat" moved the whole wing; say the wings stay folded under the mat (b31).
- The toad's exit: a turn ("turns her back") gave a one-frame flip; "the far edge" gave a pop behind the sill; climbing
  down "over the front edge toward us... below the bottom of the picture" worked. Naming reeds the keyframe lacks made
  reeds grow (b9).
- Beetles upright came from the May-bug's sheet; "drawn as in the beat before" plus b16's keyframe and "a real beetle
  resting low on all six jointed legs" fixed it (b17). Attaching the previous keyframe also fixed b29's side swap and
  b31's posture.
- Tiny snow specks were drawn into the keyframes; only a redraw with "big white paper snowflakes, each one as big as
  her head... no tiny snow specks anywhere" fixed them (22, 23).

## Listen
- No word in this film was flagged for listening. The narration was not touched in these rounds.

## RedNote version (Chinese only)
- `experiments/thumbelina-zh-dub` v3 (2026-12-28), verdict pass (Claude): a Mandarin dub (voice Kore) with Chinese
  captions and the Chinese title only (`paperwing/runs/pw_thumbelina_dub_zh.json`), 6:07, +$0.51 over the film
  (spend.json total $118.02). The picture is the film's own; each scene lasts its slice of the dub's One-Take.
- Its lines were written for the ear to each beat's clip and trimmed between recordings of the whole dub; at this
  version no beat's narration outlasts its clip by more than 0.5 s (the longest: beat 34, 0.18 s).
- Never promote it: it would replace the bilingual film. The RedNote posting kit and handoff use its newest render.
