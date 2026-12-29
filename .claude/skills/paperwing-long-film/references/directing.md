# Directing Omni: from a finding to a fix

What took Kuafu's clips from 10/42 passing to a film the judge scored 4/5 on every dimension. Every wording below
is quoted from `paperwing/runs/pw_kuafu_long_fix.json` (Kuafu beats in brackets) and worked in the film; entries from
later films name their film and beat, and say when a wording is still untested.

Contents: 1 How a fix gets into the film · 2 Diagnose before you fix · 3 The catalogue · 4 Writing a visual override
· 5 Writing a motion override · 6 What did not help

## 1. How a fix gets into the film

All fixes live in the film's fix manifest (`pw_<name>_long_fix.json`, with `"film": true`); each run applies them all
again, so the manifest is the film's whole direction. Keep it in git.

| Manifest key | What it changes | Cost | Needs |
|---|---|---|---|
| `"motion": {"12": "..."}` | the beat's direction for Omni | one clip (~$0.55–0.75) | the beat in the run's `retake` |
| `"visual": {"12": "..."}` | redraws the keyframe, then animates it | one image (~$0.10) + one clip | nothing: a changed visual remakes both once |
| `"lines": {"12": [zh, en]}` | the narration line and caption | the narration re-recorded + that beat's clip | nothing |
| `"pronunciation"` | how the voice reads names | the narration re-recorded | nothing |
| `"voice_takes": {"32": 6}` | six new takes of one beat's line, kept side by side (the `paperwing-voice-fix` skill) | ~$0.02 a take | – |
| `"use_voice_take": {"32": 4}` | puts take 4 into the beat's One-Take chapter in place of its line | free | the takes made |
| `retake` input, no prompt change | a new take of the same request | one clip | – |
| `task=take`, `retake="12@6 33@24k"` | puts back the clip a beat had in that version (`k`: and its keyframe) | free (the next run renders, ~$0.18 with review) | – |
| `"peak_limit": -2` | limits the soundtrack's peaks when rendering | free | – |
| `"seam_pause": true` | about a second of the narrator's own pause where One-Take chapters meet (else ~0.1 s) | free | – |

A visual and a motion override for the same beat are normal: the new picture and its direction go together.
Visual overrides apply once (the next run's prompt is the film's own); motion overrides stay in force but only reach a
clip that is retaken.

## 2. Diagnose before you fix

1. Read the finding (`triage.py`), then **look at the contact strip** (`contact.py`): the judges miss faults and
   invent some, and a fault you can see in the strip tells you which fix fits.
2. **Chance or cause?** Omni's faults are partly random. A fault seen once (the character sheet pasted in, a hard cut,
   an extra copy of a character, odd anatomy) is worth **one** new take of the same request. The same fault in two
   takes is the prompt or the picture: rewrite. Kuafu's numbers: two rounds of blind retakes (54 clips, $34.78) turned
   10 failing clips into passes; in round 1 alone 13 takes improved, 10 got worse and 7 didn't change.
3. **Is it the clip or the cut?** The film judge's continuity and transition notes are about the joins between beats
   (section 3, "The cut between two beats jumps"). Map their time to a beat with the timeline triage prints.
4. **Look at the earlier takes before paying for a new one.** After a few rounds a beat has several takes, and the
   best is often an old one: a put-back (`task=take`, `beat@version`, `k` for its keyframe) is free. In the 14 films'
   last rounds, free put-backs removed a cloned son (愚公 46), a hard cut with an invented door (Town Mouse 27), ice
   that healed itself (Ugly Duckling 37) and a hero walking in place (嫦娥 16). The film judge scores the same take
   differently next to different neighbours (Town Mouse 38@10: no note, minor or major across five reviews), and its
   engaging and music scores move between 3 and 4 on cuts that changed nowhere they look (后羿 music, 愚公 engaging),
   so a 3 that cites no fault needs a look at the film, not a retake.
5. **Fix what a viewer sees first**: the hero off-model or doubled, props jumping, a broken cut, the action not
   done. A minor note about mist curling oddly can wait, possibly forever.

## 3. The catalogue

Each entry: the symptom → why it happens → what to write → the Kuafu beat where it worked.

Dec 16: the owner found three faults in 嫦娥 that every sampled check had passed (a body twisted 180°, a shuttle
melting into the loom, a dancer morphing), so every frame of 14 films was watched, the faults were fixed in a round of
retakes, and every remade beat was watched again frame by frame (`references/inspection.md`, "Watching every frame").
**Verified** below means that recheck passed the wording on that beat; **untested** means round 1's wording failed
and round 2's has not been watched yet. In round 1, 59 of 100 remade beats passed, and about one new take in ten was
worse than the take it replaced.

**A picture that can't exist at that point of the story.** Every other entry here compares a picture with its own
prompt. This one compares it with the story, because the prompts themselves can be wrong. Examples, all passed by
every judge and every frame check before the owner saw them:
- 女娲 (Dec 15): grey-haired grandmothers among the very first people she has just shaped from clay, who call her
  妈妈 (beats 8, 9, 11). The Director's "earth people" sheet itself listed "elders with silver hair", and a sheet goes
  into every beat it is cast in.
- 后羿射日: 后羿 drawn twice the villagers' height. He is a man, an archer, not a giant like 夸父.

Read the film as a story with `storysheet.py`, against a ledger of who exists at each stage, their ages, sizes, counts
and states (Phase 3, step 5). The fix names exactly who is there, with their ages, counts and sizes, then excludes the
rest in plain words. For 女娲 8: "six tiny clay children she has just made, each no bigger than her hand ... They are
all little children of the same young age, the very first people in the world: there are no adults, no grown men or
women, no old people and no grey or silver hair anywhere in the picture." Put the same exclusion in the motion, since
the sheet is sent with the clip too. For a size: anchor it to something in the frame ("an ordinary man, the same
height as the villagers beside him"). When the sheet is what's wrong for the whole film, `recast` it.

**A character drawn in another culture's or medium's style.** The image model drifts to anime, manga and
video-game looks for fierce gods, warriors and monsters, and to modern clothes for plain working people, whatever
the story's tradition. 女娲 (Dec 15): 共工, the water god of a Chinese myth, came out as a Japanese anime hero (spiky
upswept flame hair, a shonen scowl, game armour) from a description that said only "wild flame-red hair ... water-
ripple scale armor". The red hair is right (the sources call him 朱发); the styling is not. No check looked, the
owner did. Judge every cast sheet as a viewer from the story's culture (`castsheet.py`; `references/inspection.md`,
dimension 1). The fix names the tradition and excludes the drift, in the sheet's description (`recast`, and the same
text in `locked_cast`) and in every visual that describes the character: "drawn the way Chinese temple murals and old
woodblock illustrations draw a fierce god, retold in the same warm painted tissue-paper picture-book style as the rest
of the film ... long heavy dark-red hair drawn up into a high topknot ... falling down his back in thick wet locks like
river weed, never spiky ... a cross-collared robe of deep indigo silk patterned with curling Chinese wave scrolls ...
Not anime, not manga and not a video-game warrior: no spiky hair, no big shiny eyes, no plate armour."

**Water drawn as a Japanese woodblock wave** (towering curling crests, claw-fingered foam: 后羿 45 after "rushing ...
swirls", 大禹 46, 愚公 20; a river of stars as the Great Wave in 牛郎织女 34–36). Ask for calm paper water and name
what not to draw: "The water stays smooth and calm: no breaking waves, no surf, no foam and no tall splashes" (verified,
后羿 45); "the sea stays calm, with low paper ripples and no tall curling or breaking waves" (verified, 大禹 46). A
wave that must break, from a redrawn keyframe: "breaks gently into white foam ... behind it the sea settles into calm,
flat bands of blue paper ripples; no new wave rises and no tall curl forms" (verified, 愚公 20). Someone crossing
water on stones: a round without the splashes clause gave big white splashes at every landing; "each time landing
with both feet in the middle of the dry top of a flat stone ... His feet touch only stone, never the water, and the
dark water stays smooth with no splashes and no spray, only small rings spreading round the stones" (verified, 嫦娥
17 round 5, after four rounds of sandals on the water). A feather drawn floating on water that "sinks at once" floats
on: draw no feather and name none. A wave rearing behind a figure (女娲 13: the Great Wave behind 共工) went once the
visual drew "a wide dark-blue sea that lies low behind him in flat bands of paper ripples" (verified, 女娲 13 round 3).
Where water meets fire, "a long, low surge ... no higher than his knees" still rose into a waist-high curling crest
(the same take: partly held).

**Travelling: he walks in place ("treadmill").** Omni keeps a character where the keyframe puts him and scrolls
nothing, whether he faces us or is drawn in profile with room to cross. Don't ask him to cross the frame; ask for the
shot Omni makes anyway, a tracking shot, or movement along the camera axis:
- "The camera tracks sideways along with Kuafu as he strides toward the sun on the right: the grassland and far hills
  glide past behind him from right to left, and the deer bound along beside his ankles at the same pace; the staff
  stays in the same hand." [14]
- "Kuafu leans forward and breaks into a fast run straight toward the rising sun, away from us along the ridge,
  growing smaller as the morning rays fan wider across the sky; the camera stays still and the staff stays in his
  right hand." [18]

The tracking shot is a draw, not a guarantee: in 愚公 v8 the same wording tracked in beat 9 and stayed a treadmill in
16 and 21 (profile, facing the right way, the land never moved). Away from the camera, seen from behind and shrinking,
has been the surer of the two; check every travel beat in a strip whichever you choose. But the walk away depends on a
small figure, and the image model would not draw one: 牛郎织女 10 asked three times for a man and his ox small in the
middle distance ("no taller than a fifth of the picture's height, their feet on the halfway line") and got them 43 %,
then 31–34 % tall with their feet at the bottom, and all three takes walked in place. Redrawn in profile facing the
sun they walk toward, "The camera tracks sideways along with them as the old ox and Niulang walk home at a steady pace
toward the setting sun on the left: the rice fields, willows and far hills glide past behind them toward the right.
Both keep facing left, the way they walk, the whole time" tracked at once (verified, 牛郎织女 10 round 4: the path at
their feet moved 640 px under hooves planted on it). When a walk away fails twice, switch to the tracking shot rather
than redrawing smaller again.

What the size of the walkers decides (Dec 16): walks toward or away from a still camera passed where the keyframe drew
them small, full-length and a little way off: "The camera stays still. The five walk down the path toward the camera
and grow larger step by step ... they are still walking toward us at the last frame" (verified, 愚公 15; away from us:
后羿 17, 大禹 25, 愚公 44; a tracking shot passed in 愚公 16). They failed where it drew them big (愚公 38 at three
quarters of the frame's height, 40 at nine tenths: marching on the spot) or already out in the open mid-stride (后羿
36: two seconds of walk, then 4.6 s stepping in place). "Hurry away ... lifting their silk hems" hurried in place for
2.4 s, drifting toward us, before they receded (Nightingale 34). Overlaying the first and last frames shows a treadmill
at once. Where the line does not need the journey, give it its action on the spot: "His bare feet stay planted flat
on the same spot the whole time: he takes no step" (verified, 愚公 38 round 2, heaving at the mountain). A small,
distant figure stepping in place and fading: "his feet stay planted on the same spot the whole time: he takes no
step, and he stays solid and in plain view to the last frame" (verified, 女娲 14 round 3). "From
the very first frame ... walk briskly away ... at a steady pace" (verified, Nightingale 34 round 2: backs to us,
shrinking steadily from frame 0). Giants drawn
small from high behind, with the camera rising and pulling back, still walked in place, drawn big again and pushed
in (愚公 40 round 2); rounds 3 and 4 are under "A small creature at its sheet's size" (sheets repaint them big; no
sheets walk them on the spot).
A climb is a travel beat too: Jack climbing down the beanstalk stayed on the spot for a whole clip (Jack 44 round 3).
The vertical tracking shot moved him: "One continuous shot: the camera moves slowly down the beanstalk together with
Jack, keeping him the same size in the middle of the frame, and the braided stalk and its leaves slide smoothly up
past him without changing shape. Jack climbs down hand over hand and foot after foot the whole time ... Jack is still
climbing down at the last frame" (verified, Jack 44 round 4: the stalk slid up past him in two moves, his hands and
knees reaching for vines, the giant's boots following at the top edge).

**Travelling: they walk backwards, or crab sideways.** Two ways a travel beat reads as people walking the wrong way,
both missed by the film and clip judges (愚公 v7, beats 17, 16, 9 and 21; the owner caught it):
- Walkers drawn facing us, with a motion that asks "the camera moves slowly back ahead of them": Omni pulls back
  faster than they walk, so they shrink while facing us and recede face-first. Never pair "toward the camera" with a
  camera that moves back; write "The camera stays still. They walk toward the camera and grow larger step by step".
  Draw them a little way off, full figures, so they have room to grow.
- Walkers drawn facing us or the other way, with a motion that asks them to travel sideways ("trudge to the right"
  with a tracking camera): the land slides one way while they face another, so they drift sideways or backwards, or
  walk in place. Redraw them "seen exactly from the side ... drawn in profile facing right, mid-step toward the
  right", and in the motion name the direction the land glides ("glide past behind them toward the left") and "every
  one facing right, the way he walks". Give a return journey the other direction (going home: facing left).
To check: in a strip of the clip (frames at 0/35/65/97 %), compare each walker's facing with the way he moves
against the ground; a figure facing us that shrinks, or one whose back leads, is walking backwards. Overlaying the
first and last frames (`mergeplanes`) shows the move at a glance.

**A run of travel beats is repetitive.** Five side-on tracking shots in a row read as one long shot. Vary the
framing with visual overrides: high and behind ("seen from high above and behind: small in the middle distance,
giant Kuafu ... walks away from us toward the blazing sun on the horizon, and a long winding trail of huge, deep, dry
footprints ... leads back from his heels" [15]), from behind into the light [18, 20], toward the camera.

**A leap or jump: the clip doesn't open on the keyframe.** A keyframe drawn mid-action (mid-leap) is often not taken
as frame 0. Draw the pose *before* the action, then direct the action:
- visual: "crouched low on the near riverbank on the left third of the frame, knees bent and ready to leap toward the
  far bank on the right" [12]
- motion: "Kuafu springs up from his crouch and leaps across the rushing turquoise river in one great bound toward the
  right, lands on the far bank and runs straight on toward the right without stopping or turning; the camera follows
  him across, the blazing sun stays ahead of him ..." [12]

**A jump that hangs in the air.** "Leaps up toward her" kept 后羿 in the air for about 2 s, lingering at the top like
slow motion (嫦娥 34, the posted take and round 2), so he seemed to fly after her. Ask for short jumps and say how
they end: "three short quick jumps one after another on the same spot: each time he springs up with one arm
stretched high and lands back on his feet at once, his sandals off the ground only for a moment, and he never stays up
in the air ... After the third jump he stands on the ground" (verified, 嫦娥 34 round 3: three jumps of 0.55 s each).

**A prop changes hands, floats, doubles or vanishes.** The commonest continuity break (Kuafu's staff). Three rules:
- Say "**the staff stays in the same hand**" or "it never changes hands". **Naming a hand** ("in his right hand") in a
  motion prompt **makes Omni swap hands** when the keyframe drew it in the other one. [10, 12, 14, 23]
- Keep the prop in the same hand and state across **consecutive keyframes** (visual overrides may name the hand: a
  picture is drawn, not animated). Kuafu's staff was held, planted, laid down and strapped to his back across beats
  21–24; redrawing them all with it in his right hand fixed the run. [21, 23, 24]
- A prop laid down: "stays in plain view", "does not fall"; a prop that doubles: "there is only one staff". [31, 33, 39]
  A staff that faded out mid-fight came back for good once the visual drew it, for each god, as "one plain gnarled
  wooden staff upright in his left hand" and the motion kept "each holds his one wooden staff upright in the same hand the whole time and never swings it ...
  each staff stays gripped in plain view to the very last frame" (verified, 女娲 13
  round 3).
- When the action needs both hands, give the prop somewhere to be: "one hand braced on the bank and the other still
  gripping his long wooden staff, planted upright in the ground beside him" [27, visual].
- A prop lifted in both hands and lowered again jumped to the other hand in one frame (嫦娥 37). Leave it where it
  is: "The bow stays in the same hand at his side the whole time and never changes hands ... he never lifts it"
  (verified). A working group: "Each holds only their own one tool, in the same hands the whole time ... no tool
  changes shape or crosses another person" (verified, 大禹 39); "a single pole with its two prongs at one end only"
  (verified, 大禹 40, where the spade had grown a second head).
- A prop lying across the place where two hands must meet splits in two, one half for each (大禹 36, twice: the boy
  grabbed a second fork instead of 禹's hand). Redraw it planted upright on the far side, the meeting hand empty
  (verified, 大禹 36 round 2: one spade, the boy takes the empty hand and holds it), but name the place the next beat
  shows, or the redraw changes it ("A fix that breaks a neighbour", below).
- A hand-hold for the whole clip: "takes Yu's empty hand ... and keeps hold of it to the end" let go twice, once under
  the very line that names the hold, and ended apart, so the next beat's "let go" was spent (大禹 36 round 3). Name the
  hands and the grip to the last frame: "from then to the last frame his two hands stay closed around Yu's hand and
  never open or let go" (verified, 大禹 36 round 4: held in both his hands, checked every 1/8 s, to the last frame).
- Both arms raised get a tool each. "The four cheer, holding up their tools" gave the young man a second shovel in
  his raised free hand, then fused the two into one double-bladed tool (大禹 40 round 2, a blocker the take before
  did not have). Name each person's one tool and that nobody picks up a second one; don't ask for raised tools.
- A free hand grows the prop its other hand holds. A girl learning to thread a needle grew a second needle in her
  free hand in four takes running, whatever the words said about that hand ("rests on the ball", "stays closed around
  the ball ... never opens, lifts or leaves her lap"), and with "holds the needle up ... beaming" both arms went up, a
  needle in each (牛郎织女 23). Take the free hand away in the picture: a close two-shot where the mother's other hand
  rests over the girl's hand on the ball, the needle kept low, "nothing is raised" (verified, 牛郎织女 23 round 4: one
  needle and four hands in every frame; a faint thread-end stroke remained, read as threading).

**A thing melts, vanishes or fades in mid-shot** (the owner's shuttle, 嫦娥 10: laid on the warp, it melted into the
threads in 0.15 s). Keep a prop gripped, in plain view, never put down, and end on it still in use: "There is only one
shuttle: it stays a solid wooden shuttle gripped in her fingers and in plain view to the very last frame, and she
never lays it down on the threads ... She ends still sliding the shuttle slowly through the threads" (verified).
A stone laid in a basket melted and popped back into her hand, and a copy faded into her fingers (女娲 29, three
takes); lifting it instead held: "slowly lifts the one red stone she holds up toward the light ... never letting go
of it and never putting it down: at the last frame it is still in her fingers above the basket; her other hand stays
empty at her side; there is only one stone in her hand; the stones in the basket and on the ground stay exactly where
they are" (verified, 女娲 29 round 4). Give the hand an action that keeps the prop, not one that puts it down.
"Nobody picks up anything new: no branch appears or grows, the pole he holds stays the same bare pole" stopped a pole
sprouting a branch that then vanished (verified, 大禹 5). Something the line introduces fades in from nothing unless
the keyframe already shows it: draw it there (verified, Nightingale 12, the bird already perched). Never ask for a
thing to vanish, fade or disappear: show it going (flying off and growing smaller, behind something) or keep it.
Plank doors pushed open swung out, vanished, and other doors faded in, already open inward (愚公 42, three takes,
including one asking for the inward swing). What held was drawing the end state and asking for no door movement at
all: the keyframe redrawn with both doors already wide open inward, flat against the inside walls, and "The two doors
stay wide open, flat against the inside walls at each side and in plain view the whole time, and never move; there
are only these two doors" (verified, 愚公 42 round 3: best of four takes). A mother's baby melted out of her arms
three times in one clip (Monkey King 33); "stays sitting exactly as in the first frame with both arms wrapped round
her one small baby, rocking it gently; she never stands, lifts her arms or lets go, and the baby stays hugged to her
chest in plain view to the last frame" kept it (verified, Monkey King 33 round 3, which also kept nine monkeys from
cloning, each placed by name, with "each stays one monkey, and none appears, leaves or changes places"). A fan grew in
an empty hand under a breeze ribbon although the motion said "nothing new appears" (后羿 35), so say which hands hold what and that "every other hand stays empty" (verified,
后羿 35 round 2: the empty hand at the brow stayed empty).

**Extra things appear: a second sun, trees growing, flowers.** Negate them in the motion prompt: "there is only ever
one sun" [20]; "no trees grow and no flowers bloom, and the far mountain ridge stays still" [35]. Omni also fills a
gap the keyframe marks: in 后羿 v12 it lit a tenth sun where a smoke curl showed the shot one had been (b32), and a
fourth where the arrow aimed (b39). Draw a counted formation without gaps ("nine suns in three neat rows of three"),
draw only whole things in the keyframe, and say the count at each stage in the motion ("three at the start, two after
the first arrow, one at the end"). Don't draw a burst or a fall into the keyframe: in 后羿 v15 a burst drawn there
re-formed into a whole sun (b39) or stayed lit the whole clip (b37), while a strike asked for as an action on a whole
sun burst cleanly (b31, b34). End such a clip on something still moving (embers still falling at the last frame):
when the action is spent early, Omni cuts back to its opening and the shot sun comes back whole (b31). The picture
model miscounts a whole sky too (b37's keyframe drew eight suns for six): for the last few, show only the targets in
a closer view. Crows hatching out of struck suns: the next entry. Count them yourself in the frames: the judges
miscount, and the film judge gave this film 4 on all eight with the count broken in three beats.
Small birds in a sky multiply and merge: three eagles drawn far apart fused into a two-headed bird, and two hawks drawn
in opposite corners grew a third and then fused (女娲 20, three takes). One large bird held: the visual "one single
large dark-brown hawk with its wings spread wide ... it is the only bird in the picture, and the rest of the sky is
thick drifting red-grey smoke", and the motion "the one hawk circles slowly near the top left of the sky ... there is
only ever one bird in the sky and only ever two tigers, from the first frame to the last" (verified, 女娲 20 round 4:
one hawk in every frame, checked at 24 fps through its bank). Its line still says eagles, plural: when one bird
replaces several the line names, list the mismatch for the owner.

**A repeated action comes out with the wrong count.** Asked for three shots, 后羿 34 shot four in two takes and faked
one in another: its keyframe drew an arrow already nocked, Omni shot it in the first second, and three more
draw-and-shoot cycles of about 2 s fit in the 8 s left. Each reload right after that first shot broke too (an arrow
popping in, a dry release, an arrow flying back out of the sky onto the bow). Draw the pose before the first cycle
(the string empty, the hand at the quiver) so that the counted cycles fill the clip, and end on the last one still
happening ("the third arrow ... is still flying up out of the frame at the last frame"). What finally held, after
four failed takes, spells out each release and when the hand may move: "pulls the string back to his cheek with that
same hand and holds it there; then his fingers open, and only then does the whole arrow leave the bow ... Only after the
arrow has flown does his drawing hand drop ... Exactly three arrows fly, each only when his fingers let go of the
string" (verified once, 后羿 34 round 7: three arrows, no phantom, no arrow hanging in the air). Count the cycles
yourself in the frames.

**A crow hatches out of a struck sun (金乌).** With the 金乌 sheet sent with the beat, an arrow striking a sun makes
Omni hatch a big bird out of it, usually black and two-legged, that flies off or falls burning, feet up (后羿 37 in
four takes, 39). This file's old advice failed: "its small flat crow silhouette tumbling down among them, wings
closed ... No crow ever opens its wings or flies" (37), and "no bird appears" (39, whose keyframe drew plain discs of
fire). A beat that shows only the aftermath hatched nothing (verified, 后羿 32: "the tall white splash falls back into
the sea ... the few golden feathers drift down and settle on the water ... nothing dives in and nothing rises").
Round 2: 39's suns "drop out of the sky as a ball of fire behind the far ridges ... each sun stays a plain disc of
fire" hatched no bird (verified), but "the lowest sun", "the middle sun" and "the top sun" made Omni add a new lowest
sun to shoot: four at the start, two at the end. Name counted things left to right, shoot first the one the drawn
arrow aims at, and say the count first (round 3, untested). In 37, where the line itself drops one 金乌 into the sea,
"drops straight down like a stone, wings folded and legs tucked ... no bigger than in its sun" hatched a crow the
size of a sun at the strike, with the arrow frozen in the sky behind it: asking for the crow at all brings the
sheet's bird. Round 3 sinks the whole struck sun "like a setting sun, a bright golden disc with its small flat crow
silhouette inside" (untested). A falling sun that re-formed from its own smoke (39, round 6: three, two, three,
two, one) stopped when the fall left nothing behind and the aim had a direction: "drops slowly straight down and sinks
whole behind the far blue-green ridges like a setting sun, leaving no flame and no smoke behind it; where it was, the
sky stays plain clear orange to the last frame ... swings his aim to the right until the arrow points straight at the
middle sun ... still sinking toward the far ridges at the last frame ... Three suns, then two, then one" (verified,
后羿 39 round 7: the count right in every frame, no bird, no smoke). Sending a strike beat without the 金乌
sheet would be surer: a code change and the owner's call. A crow that must stay in its sun: "keeps facing us the whole
time ... and never turns sideways; its three legs ... stay planted on the sun's lower rim in plain view to the last
frame" (verified, 后羿 9). Asked to drift with its sun, 后羿 8's crow turned side-on, lost a leg and flew out: the
posted take went back.

**The land changes in mid-shot.** A second dead tree and new branches popped in (后羿 16); a cliff melted into the sea
(大禹 46). Keep the camera still, name the landscape as fixed and say what alone moves: "The landscape stays exactly
as in the first frame: every tree keeps its shape and place, no tree appears, grows or splits, no branch grows ... Only
heat shimmer, drifting dust and falling leaves move" (verified, 后羿 16); "Both cliff walls ... stay exactly where they
are and keep their shape: the land never turns into water" (verified, 大禹 46, whose camera had glided forward). Water
too: "the men's side stays dry and no water ever appears in front of the bank" (verified, 大禹 13). A moving camera
invites the change: rising behind the climbing 后羿, it cross-faded the stone stairway into another summit in four
frames (后羿 27). "One continuous shot, no cut or dissolve: the camera rises slowly behind him, keeping him the same
size, and the steps and rocks slide smoothly down the frame without changing shape" kept the land (verified, 后羿 27
round 2), but the camera still pushed in, and where the motion had him arrive and stand for his last 3 s, Omni
redrew him at that moment without the bow on his back. Both takes broke at the arrival: keep the action going to the
last frame ("he is still climbing at the last frame") and name the prop on his back (round 3, untested); for a
branch that faded into an empty corner of sky (愚公 14), "The sky above them stays clear and empty: no tree, branch or
leaves grow into the picture" (verified, 愚公 14 round 2). A broken column grew a second stump beside the first in
two takes drawn off-centre (女娲 16). Redraw it in the exact middle with nothing else that could be copied, "To its
left and right are only open sea and clouds: no other rock, island or column anywhere", and say "the lower half is
the only stump ... the open sea to its left stays empty water" (verified, 女娲 16 round 3: one stump to the cut).

**Two moons in the dissolve.** Each clip keeps playing under the next one's 0.9 s dissolve, so two beats that
both show a moon, a sun or a figure in nearly the same place stack them for a moment: the Nightingale v12's film judge
called "two overlapping crescent moons" at 41 a major, though the clip itself showed one moon throughout (the 40>41
and 41>42 dissolves held 40's and 42's moons beside it). Before you redraw a beat for a doubled thing, blend the frames
either side of each cut it sits in. The fix is to leave the thing out of the beat whose camera faces away from it
("no moon anywhere in it, only small scattered stars") [Nightingale 41], or to draw it in the same place in both
beats.

**A group drawn as copies of one sheet** (identity, extra-character). Paperwing draws a group character from one
sheet, so four elders come out as one elder four times. Name each member's distinct features in the visual: "four
small-scale Tribe Elders who each look clearly different (a stooped grandmother with a silvery bun, a bald grandfather
with a long white beard, a round-faced grandmother with two grey braids, and a thin grandfather with a wispy
moustache and a cloth cap)" [3]; the same for the children [4, 7, 40, 41] and the travellers [39]. Count them in the
motion too, and keep the space beside them empty, or a sixth one fades in there: "There are only ever these five
children, the same five from the first frame to the last, and the paved yard to their left stays empty" (verified,
嫦娥 47 round 3, after a sixth child faded in beside the five in round 2).

**A crowd asked to dance or mill about doubles and morphs** (嫦娥 7, the owner's dancer: a woman's shape jittered, a
man and a woman doubled, a dancer's short hair became a bun, under "dance in a ring ... clapping ... the camera slowly
pulls back"). Keep the keyframe's pose and give the crowd something done in place: "The villagers stand in a loose ring
around Houyi, still holding hands as in the first frame; they sway and bob gently in time and lift their joined hands
... Nobody lets go, walks around the ring or changes places; every villager stays one person with the same face, hair,
clothes and size the whole time, no two villagers look alike, and those with their backs to us keep their backs to us.
... The camera stays still." (verified) A ring of children, where heads budded in at the edges: "There are only
ever these six children in the ring, the same six from the first frame to the last: they stand in place in their
ring, still holding hands ... nobody lets go, walks around the ring or changes places, and the grass around the ring
stays empty" (verified, 女娲 8 round 3: six in every quarter second of a 10 s clip).

**One person turns into another.** In two frames of Nightingale 13 the grey courtier nearest us became a second,
bigger kitchen maid with her own basket, and walked on as her. The maid was drawn tiny, far ahead and half hidden; her
sheet goes with the clip, and Omni brought her forward by repainting the nearest figure as her. Untested (round 2):
draw the character the viewer must follow in front, nearest and largest, and count everyone: "Only these six people
the whole time: no one changes into someone else, appears or leaves ... she is the only girl and carries the only
basket."

**A figure of speech drawn literally.** 嗓子干得冒烟 became smoke from his mouth; show the feeling as heat shimmer.
Big sweat drops: "his skin glistens". [25, 24]

**An imagined or remembered place.** A thought bubble looks wrong; show it as a mirage on the horizon. [29]

**The action is not done** (he sips; the river stays full). Spell out the visible stages: "lowers his mouth to the
swirling water and gulps in rapid rhythmic swallows as the golden paper river layers shrink inward, sink downward, and
peel away to reveal bare cracked brown mud" [27]. And make each beat's picture different when two beats do the same
thing: the Wei River was seen from across the water so it no longer repeated the Yellow River. [28]

**A walk loops or the clip never settles.** End in a held pose: "Kuafu halts at the canyon's edge ... and lifts his
other hand flat above his brow to shade his eyes" [21]. Clips that end mid-stride cut badly into the next beat.

**The action is spent early, and Omni fills the rest.** 嫦娥 4's handover was done with 3 s left and nothing more
asked than "holds them both and bows his head": in one frame the quiver jumped onto his back and the bow into a sling
across his face. Elsewhere a spent clip cuts back to its opening (后羿 31, above) and a hand told to stop and stay
still drifted off and froze in mid-air (后羿 41). End every motion on something still happening: "She ends still
sliding the shuttle slowly through the threads" (嫦娥 10), "the leaves keep drifting down to the last frame" (嫦娥 13),
both verified. A held pose can hold while something else keeps moving (the couple under the falling leaves, 嫦娥 13),
but not a hand held in mid-air: 后羿 41's drifted though his face kept moving. Untested (round 2): give the last
seconds the line's own action with the props kept: "hugs both against his chest and slowly bows his head ... still
hugging them in front of him to the last frame; he never puts them on his back or over his shoulder" (嫦娥 4).
A clip that walks back to its opening pose (Thumbelina 23: welcomed in, she stepped back to the doorstep) held once
the end of the action was drawn as frame 0, the mouse's paw already on her shoulder in the doorway, with "the pose holds
to the last frame" (verified, Thumbelina 23 round 3).

**The clip opens on something else** (free check "does not open on its keyframe", likeness < 0.8). Begin the motion
from the keyframe's pose: "Starting from his low kneeling pose, Kuafu slowly sinks down to lie on his side ..." [33].
If it repeats, the keyframe's pose is too far from the action: redraw it.

**The keyframe's fault plays on, whatever the motion says.** Omni animates what frame 0 shows: stones drawn mid-fall
kept falling to the last frame though the motion said nothing more falls (愚公 19, two takes); a pale clearing drawn
behind a sun opened into a hollow in the tree as the sun climbed (后羿 6, two takes; redrawn with a full crown of
leaves, it passed in round 2); a feather drawn lying on the
water floated for 4 s under "even a feather could not float" (嫦娥 17); a face drawn beaming beamed at the saddest line
(Thumbelina 41). The same fault in two takes: look at the keyframe first, and redraw it to hold only what may be there
at frame 0 (empty baskets, a full crown of leaves, the feather half under). Verified on 愚公 19: empty baskets held
out over the drop, a clean ledge and the splash drawn out at sea, and nothing fell in round 2. Verified again on Thumbelina 13 (round 3): after two takes in which Omni only nicked a whole
stem, the stem drawn already bitten in two (a stub under the pad, a ragged lower piece, a gap of water between) never
joined, and the gap widened to the last frame.

**The face plays the wrong feeling, or plays to the camera.** Thumbelina beamed and cheered at "where the sun never
shines. 'Goodbye, bright sun!'" (41); villagers smiled at the camera instead of looking up at the hero (后羿 36); the
fisherman smiled at us instead of at the bird (Nightingale 5). Name the feeling and its opposite, and where they look:
"slowly shakes her head, sad and not smiling, her eyes lowered" (verified, Thumbelina 36); "scowls, never smiling"
took away a grin at an angry line (verified, Nightingale 28, whose other fault remained). A face drawn wrong stays
wrong, so put the feeling in the visual too (untested: "her face sad, her mouth turned down and tears on her cheeks,
not smiling", Thumbelina 41; "they tilt their faces up toward the far peak on the right, not toward us", 后羿 36).

**The cut between two beats jumps** (the film judge's continuity/transition note). End beat N in beat N+1's opening
pose and light, and keep the camera still: "... his head toward the right of the frame, propped on his elbow, his eyes
still open and gazing softly toward the warm western clouds; his outstretched hand keeps loosely holding his wooden
staff just above the soil the whole time, and the staff does not fall. The warm dusk light stays the same and the
camera does not move." [33, ending in 34's opening]

**A character simply vanishes** between beats (a death, a departure). Show a transformation instead: "far away on the
horizon a long, low ochre mountain ridge has the gentle shape of a giant lying on his side, as if Kuafu himself had
become the hills." [35, visual]

**The narration names something the picture lacks** (the footprints "like small lakes"): put it in the keyframe
("a long winding trail of huge, deep, dry footprints, each as wide and deep as a small empty lake" [15]). The film
judge scores "match".

**The hero turns to the camera when he should face away.** "keeps his back to us" [29]. Worse, a figure seen from
behind turns its head past what a neck allows, or its face and chest toward us while its hips still face away (嫦娥 13,
the owner's "horror movie"; the Fisherman's Wife 24 and 31). It comes from asking a back-view figure to turn its head
toward someone ("Hou Yi turns his head toward Chang'e ... she turns her head toward him"). Never ask that; give them
an action done facing away and lock the whole body: "Both keep facing the moon with their backs to us the whole time:
their heads, shoulders and bodies never turn toward us, neither of them turns around, and we never see Chang'e's
face, only the back of her head and her long black hair" (verified, 嫦娥 13, with his arm round her shoulders as the
action; also 后羿 17, "Everyone keeps their back to us the whole time and nobody turns around or looks back").
A walk away that opens on standing turns too: 大禹 32's "Yu walks away from us down the moonlit lane" stood him
still for 2 s first, then turned him to the camera as a different man (bald crown, another face) before he walked.
Start the walk at frame 0 and lock the back view the same way: "From the very first frame Yu walks away from us ...
He keeps his back to us the whole time ... we never see his face" (verified, 大禹 32 round 4: no turn, one man, one
hat, though he took slow short steps near the spot for 3 s). Don't then push the pace: round 5's "walks briskly away
... with long, purposeful strides: every step carries him clearly farther ... about half his first size" walked him
backwards toward the camera for 0.6 s (growing 1.4×) before he slowed to round 4's pace, so round 4's take went back.
Asking a figure drawn big in the keyframe to shrink to a set size fights the picture; a slow walk away is acceptable.

**A body flips its facing in one frame** (front to back, or a mirror flip). It comes with a turn, a lift or a flight
the motion asked for. Remove the turn and say which way the body faces: "his body facing us the whole time ... He
turns only his head, never his body" (verified, Nightingale 10); "he never lifts it or turns around" (verified, 大禹 34,
which flipped when asked to lift his spade and turn away); a bird flying off, "we see him from below the whole time,
his cream breast toward us, and he never turns over" (verified, Thumbelina 37).

**The sheet pasted into the clip, a second head, a hard cut inside the shot.** Usually chance: one new take. If it
comes back, the motion asks for too much (several characters moving, a long action for 11+ s): ask for one action.
The sheet comes in other forms too (Dec 16): the sheet itself as frame 0, then a hard cut and its colour swatches down
the frame's edge to the end (愚公 35, a 13 s beat asking several things); the character standing giant in the sky
beside the small one the keyframe drew, then a second copy fading in (嫦娥 47); both places a sheet allows for a prop
("on his head or slung across his back": a second straw hat on 禹's head while his own hung behind, 大禹 32); the
sheet's pose snapped into on a line (the Lord Chamberlain, peeking round a door, squared up to us with folded arms on
"Good morning!", Nightingale 49, two takes); the sheet's design beating the text (the crown redrawn as the emperor's
own cap, Nightingale 45). Twice in a row is the request, not chance. One action for the long beat, from the same keyframe, held the
picture (verified, 愚公 35 round 2). Untested (round 2): draw the pose Omni goes to anyway and give that character nothing to do (49); frame the object out (45);
"His head stays bare and his one straw hat hangs on his back the whole time" (32). "One continuous shot, no cut" did
remove 后羿 39's cut inside the clip (verified for the cut; the beat failed on other counts).
When the same keyframe pastes a different sheet in each take (the Ugly Duckling 27: the cat's sheet as a giant cat
in the old woman's chair, then the duckling's bust as a bodiless second head stacked on him, already in frame 0),
send the clip no sheets at all: `"cast": {"27": []}`, the same keyframe, and one action ("the hen and the cat scold
him; everyone else stays as drawn ... each with one head"). The keyframe alone held all four characters on model
(verified, the Ugly Duckling 27 round 3: no extra head, it opens on its keyframe, nobody drifts off-model). It suits
a short beat whose keyframe already draws everyone and in which nobody moves far; a long beat with a character who
turns or travels still needs that character's sheet.

**Omni refuses a clip: "Interpolation duration 12 seconds exceeds maximum duration 10 seconds".** Intermittent and
unbilled; the run saves the rest. One re-run of the same manifest asks only for the missing clip and has filled it.

**Omni refuses a clip: "refused by the safety filter".** A redrawn beat can be refused again and again (Monkey King
32, the monkeys stepping through the water curtain, four times). Re-queue once with no retakes; if it is refused
again, put back the beat's last good take with its keyframe (`task=take`, `32@12k`) and **leave the manifest's visual
and motion for that beat as they are**. A put-back restores only the keyframe and the clip, and the next run compares
the manifest with the prompts the version holds now (the ones that were refused), not with the ones the old take was
made from. Restoring the old prompts in the manifest reads as a change: the run redraws the keyframe, asks for the
clip again and is refused once more (Monkey King v15).

**A prop reads as gone when it is only hidden.** A bow slung behind the body, or showing only its string and tips
against a wall of the same colour, is scored as "the bow vanishes" (嫦娥 v27, beats 17 and 34; the bow was there in
every frame). Draw the prop on the side of the body that faces the camera, against a contrasting background, and name
that in the visual ("the red bow's whole arc plain across his back against the pale sky"). A take that cuts to a
close shot hides props the same way.

**A count the judge gets wrong.** The film judge counts across the dissolves between beats, so a burst landing just
after a cut, or a big sun with a crow in it beside nine small ones, is counted short ("only nine suns", 后羿 v24, beats
31 and 39; both right in the clips). Count in the clip's own middle frames before you redraw. If the count is right,
make the counted thing unmistakable rather than redrawing it.

**A line that contradicts a locked costume.** A character locked with `locked_cast` (or recast) keeps its costume in
every redraw, so a line naming something the sheet lacks, or lacks something the sheet has, cannot be fixed with a
visual (Thumbelina v17, beat 43: the sash). Change the line (it re-records the narration) or accept the 3. A feature
can be hidden instead: the boy's locked sheet has a gap-toothed grin, and a redraw for "the boy's new front tooth had
grown in" drew the gap large and centred (愚公 22). "Keeps the same small smile with his lips closed" kept it out of 46
(verified; 27, lips pressed shut, too); round 2 gave 22 "with his lips closed, no teeth showing": the lips still parted, but the boy was drawn small (about
a third of the frame) and his upper teeth showed one full, even row with no gap, which passed. A close-up would bring
the sheet's gap back.

**A hero recoloured from frame 0 in a small, far shot.** Omni can repaint a figure in another colour when it is
small (Monkey King 47 since v17: the ash-grey King on the raft painted brown, with a brown pole); no judge flagged it
in seven versions. In every far shot, check the hero's colours against the sheet. An earlier take that kept them is a
free put-back.

**The clip judge's anatomy and prop flags are often wrong.** A second tail (Town Mouse 39 and 41), a pea appearing
from nowhere (Town Mouse 50: her paw dips into the bowl), steam "reversing" (后羿 3: optical flow rises in every
quarter-second): check each frame by frame before acting. The real faults it misses are usually the ones above.

**A bridge of birds becomes a bridge of stone or wood.** 牛郎织女 44 (Dec 15, two takes): the magpie bridge turned
into a stone arch, then a wooden one, mid-clip, however firmly the prompt said "only living magpies". Omni reads any
arch over water as a bridge. Show the moment without the arch: the parting on the bank, the magpies scattering and
flying apart in the sky.

**A mound or crowd sits in the caption band.** 愚公 6: "its top on the halfway line" did not lift the mound out of the
bottom third. Write the shot instead: "a wide shot from a little above, the family's feet on the halfway line, the
bottom third of the picture an empty yard". The image model ignores "well clear of the lowest third" as often as not
(Dec 16): 嫦娥 32's redraw put her slippers at 89 % of the frame's height again, so the hover the line describes
happened under the caption; 嫦娥 47's children sat there too, and 愚公 6's "its grassy top just above the picture's
halfway line" came out at 70 % (readable, passed). Round 2 writes the shot for 嫦娥 32 and 47: "a wide shot of the room
from a little above ... her embroidered slippers on the halfway line of the picture ... the bottom third of the picture
is empty wooden floor" (untested).

**Crossing the frame clones the character.** Asking someone to cross the picture to reach someone, or leaving open
room behind a group, made copies: 愚公 22 (a boy running across), 大禹 45 (a mother and two sons doubled in an open
room), 牛郎织女 44. Keep them where they stand ("no running; he stays where he is"), put a group against a plain back
wall with nothing behind them, and count them ("only three people"). Small figures in a wide shot clone without
crossing anything: a second, identical 禹 dug beside the first for the whole of 大禹 29 (five diggers for the
keyframe's four). Untested (round 2): name each digger in the visual and count them in the motion, "There are only
ever four diggers and only one Yu".
An escape out of a door doubles everyone in it: Jack running out with the harp gave two Jacks, a cut inside the
clip, a second giant at the door and the waking giant a log for a club (Jack 43, two takes). Draw the runner already
in the far doorway and keep everyone where they are: "One continuous shot with no cut, the camera still ... his
hands stay empty, he stays seated facing left ... his feet stay planted on the same spot the whole time: he takes no
step, and he stays solid and in plain view to the last frame. There is only one Jack and one giant" (verified, Jack
43 round 3: one of each to the last frame, no cut, no club, the harp on the same side throughout).

**Two people standing close fuse at the arms or tools.** The brothers' inner arms clasped and became one arm with a
single hand (愚公 37, two takes); two farmers' hoes fenced and crossed whenever one was lifted (后羿 10, two takes).
No arm action at all, from the same keyframe, with the clouds kept behind their heads: "their arms hang at their
own sides the whole time and never move toward each other" (verified, 愚公 37 round 2). Tools kept low, "no hoe rises above the knee or comes near anyone", stopped the fencing (verified, 后羿 10 round 2; two
blades still touched at the shins for a moment, a minor); failing that, redraw them well apart.
Verified neighbour: a grandson cheered "only with his free hand", his pole "steadied by one hand", and his arm no
longer passed through the pole (愚公 5).

**A child with an adult's sheet grows to the sheet's size.** 美猴王 7 and 8 (Dec 15): the newborn Stone Monkey stood
up and grew into the sheet's grown monkey within the clip, and every beat that day drawn from the sheet showed the
adult (9, 10, 11, 14). Keep him sitting where the line allows, anchor his size ("no taller than a third of the
stone; he never grows"), and give every beat of that age the same young wording, or recast the sheet as the child.

**A small creature at its sheet's size, or at a size Omni picks.** A cast creature is painted at the size its sheet
suggests, whatever the keyframe draws: the nightingale drawn tiny high in a tree came out on a low branch at the
fisherman's eye level, three times his head (Nightingale 5). What held is a medium shot where she really is near a
person, her size anchored to that person: "a little songbird as small as a sparrow: her whole body is shorter than one
of the girl's small hands and much smaller than the girl's head" (verified, Nightingale 18; 39: "no bigger than
Death's hand and much smaller than his head"). Something that flies in as a speck lands at the size Omni picks: the
swallow landed as tall as Thumbelina, just before she hides behind one of his feathers (Thumbelina 42, two takes);
"the great white flower ... reaches only up to his breast" took 45 from 1.06 to 1.6 times her height (verified, though
3 was asked). The image model also misses sizes against a body part: "ear tips below her elbow" drew the rabbit's ears
at Chang'e's shoulder (嫦娥 40). Drawn already standing beside her in frame 0, the swallow kept the keyframe's size to the last frame (verified,
Thumbelina 42 round 3: 1.62 times her height, though 3 was asked): the image model sets the size, so check the
keyframe's size before paying for the clip. Untested:
"no higher than the red sash at her waist", something drawn at that height (嫦娥 40); a medium shot for Nightingale 5.
A tiny far-off figure sent no sheet needs its size said too. Town Mouse 44 round 4 (`"cast": {"44": []}`, the
size phrase dropped, her back-view details listed: ears, crossed apron straps, tail) swapped the keyframe's mouse,
0.07 of the frame tall, for a near one 0.39 tall in one frame inside the dissolve, then ran her up the street two
doors tall. Round 3, with "exactly as small as in the first frame", had kept her small. Keep a phrase saying she
stays that size, and name only details that can be seen at that size: Omni draws her big enough to show them.
A tiny figure who must vanish behind something: sent no sheets, the falling giant stayed tiny (Jack 47 round 3), and
"drops behind the crest of the big hill, the whole of him hidden by it at once; he stays tiny and never grows
larger. A moment later a small puff of brown dust, small with distance, rises far away from behind the crest" put
the landing behind the hill on its word (verified, Jack 47 round 4; round 3's dust burst up in front of the hill).
Two far-off travellers carried both ways: with their sheets, the giants drawn at a fifth of the frame were repainted
at the sheets' size from frame 0 but then really walked away, shrinking to about half (愚公 40 round 3, kept: still
half the frame when the line says they can no longer be seen). With no sheets and "from the first frame they are as
small as in this picture", the clip opened on the keyframe at its size with both giants on model, but walked them on
the spot and pushed in (round 4; the wording changed too, so the cause is not isolated). Five takes never reached
"out of sight". Untested: let the beat end on the empty far hills, the giants gone behind them, instead of asking
for a shrink.

**Action played ahead of its line.** The swallow woke in Thumbelina 31 when 33 says he opened his eyes; a tulip
opened while she kissed its closed petals. Keep the payoff for its own beat in the motion: "his eyes stay shut, his
beak closed, to the last frame".

**Someone else acts the line, or the speaker turns to the wrong person.** During the emperor's "Then she shall never
come back" the Music Master scowled, opened his mouth and flung out his arm, so the wrong man seemed to say it
(Nightingale 28). Give the speaker one action toward what he speaks of and still the others in words (verified,
Nightingale 28 round 2: the Music Master's mouth stayed closed in every frame), "the emperor ... turns toward the empty open birdcage beside him and points down at it ... The Music Master
stands still, his mouth closed, the scroll upright against his chest". Verified neighbours: the dying emperor reached
toward Death at "Sing, jewelled bird!" until the motion said where he looks and where he never turns, "gazes at the
silent jewelled bird in front of his face ... he never turns toward Death" (Nightingale 37); a pointing finger ran
across another man's face until "points one finger away to the left, toward the far doors ... the two never touch"
(Nightingale 8).

**A toy or carving comes alive.** A jewelled toy bird fanned its tail into a peacock's fan with eyes (Nightingale 25,
and for 9 s in 29); a harp's carved bird head grew wings and flapped (Jack 48). Omni animates anything shaped like a
creature as that creature, and any action asked of it ("sings stiffly ... ticking its head", 29) sets it off. Keep it
a thing: "The jewelled bird is a stiff toy, not yet wound up: it stands perfectly still on its silk lining, its wings
folded and its slender silver-and-gold tail folded behind it, never spreading or fanning out" (verified, 25). Even
"perfectly still" lets it turn its head now and then (37, minor). Where the line has it sing:
"only its beak moves, and its wings and slender tail stay folded, never fanning out" (verified, Nightingale 29 round
2: folded in every frame). Keep the toy's line in every later rewrite of the beat, even one about someone else: when
round 3 of Nightingale 49 cut "the one jewelled bird ... stays silent and still on its cushion" to "the crown, sword,
banner and jewelled bird stay where they are", the same keyframe's toy flapped and split into two birds. Round 4 put
it back: "The one jewelled bird is a stiff toy, not yet wound up: it stands perfectly still on its cushion, its wings
folded, the only bird in the room" (verified, Nightingale 49: one still toy in every frame).

**A head shake that never happens.** "Keeps his eyes on the open brass hatch ... and slowly shakes his head" held his
gaze, and with it his head: it only tilted (Nightingale 32). Ask for the shake alone, with something that swings with
it, and keep it going: "slowly shakes his head from side to side, again and again, his wide conical hat swinging left
and right with it, his mouth closed in a sad frown ... he is still shaking his head at the last frame" (Nightingale 29, round 1; the same words gave one slow lean and a hold in round 2, so a shake is a draw).
"Slowly shakes her head, sad and not smiling, her eyes lowered" gave one slow sway, enough for a gentle refusal
(verified, Thumbelina 36). The pose decides more than the words: a figure drawn bent low over a bench, looking down,
never shook in three takes, with or without the gaze, and lifted his head up and down instead (Nightingale 32). Draw
him upright, facing us, and ask only for the shake; round 3 of 29 also starts it "from the very first frame ... his
face turning left, then right, then left" (that take never turned his face, and grinned). What finally shook, on
the redrawn keyframe (the fisherman upright, waist up, turned to the left): "slowly shakes his head no, again and
again, his face turning a little to the left, then a little to the right, his white beard and conical hat swinging
with it; his shoulders stay still. His lips stay pressed shut, sad and never smiling. He is still shaking his head at
the last frame" (verified, Nightingale 29 round 4: one slow, visible swing, no grin; "pressed shut ... never smiling"
stopped the grin the round before's "sad frown" let through).

**A big gesture pulls in the sheet's costume.** "Raises one wide sleeve in a cheerful greeting" raised the emperor's
arm in one frame, and the raised sleeve came out crimson with a gold dragon, from his sheet's imperial robe, while the
rest of him stayed in his ivory sleeping robe (Nightingale 49). A limb that moves far, fast, is redrawn from the sheet.
Keep the gesture small and name the clothes: "laughs warmly and nods ... one hand staying on his heart; his robe stays
plain pale ivory, both sleeves too" (verified, Nightingale 49 round 3: hand on his heart, both sleeves ivory in every
frame).

**Google refuses the clip: "guardrails related to third-party content".** Omni refused 后羿 34 and 41 (Dec 17) with
`400 : Input blocked ... guardrails related to third-party content`: both keyframes were frontal, heroic close-ups of
a young archer in a topknot, the look of a studio-animation hero, while 27, from behind, passed in the same run. The
refusal is not billed and is not chance. Redraw the shot so the face is not its subject: a three-quarter back view,
the figure smaller, "he never turns toward the camera" in the motion (verified, 后羿 34 and 41 round 3: both clips
made, his face never toward us). Treat it as a warning about the look as well: a published film must not resemble a
studio's character.

**A sheet's creature hatched out of the picture.** 后羿's 金乌 is the crow inside each sun, which the keyframes draw as
a small flat silhouette. In five takes of beats 37 and 39 a struck sun hatched the 金乌 sheet's bird, a big black crow
that flapped, rode the sun down or crashed at the archer's feet, whatever the wording ("drops like a stone, wings
folded", "no bird appears", "each falling sun stays a plain disc"). Every take whose motion named the crow brought the
sheet's. When a beat should show a character only as part of something else, don't send its sheet: the manifest's
`"cast"` ({"37": [], "39": ["hou-yi"]}) sets the beat's characters as the storyboard stage does, and a retake sends
the clip only those sheets. Then name no creature at all: "one flat golden disc with nothing leaving it ... no bird,
crow or wing appears anywhere" (verified, 后羿 37 and 39 round 4: no bird in either take, the first of six). The
cast removes the creature, not the other faults: 39 then shot the sun the keyframe's arrow points at instead of the
one named, re-made it, and "nothing flies back toward him" brought a fireball down at his feet. Shoot first what the
drawn arrow aims at, and say where the pieces fall ("flutter down far away behind the distant ridges").

**A size phrase met by changing the other figure.** Jack 28: "the giant's head stays as big as Jack" was met by Jack
growing to 1.3 times his size. Say which figure keeps its size: "Jack stays the same small size as in the first
frame". And a giant whose boots alone fill the frame shrank to a kneeling giant 1.5 times Jack (Jack 37): keep only
his boots in the picture ("his body, hands and head stay above the top edge of the frame").

**A stretch between two figures grows only as far as they move apart.** The Elephant's Child 28 (Dec 17), the nose pulled between the Crocodile's jaws and the calf: round 4 slid the calf back through the mud, and the nose grew 3.4x on "longer, and longer, and longer" (kept), but it grew exactly as far as he slid (0.21 of the frame width) and ignored "as long as his front leg", so beat 29, which opens on 28's layout, starts with a nose a third as long. Round 5 kept him sitting where he was: the cut matched, but the nose grew only 1.19x and the line showed nothing, whatever length the words asked for. Decide the stretch by where the figures stand at the last frame, and draw the next beat's keyframe with that layout and that length (here: 29 redrawn with the long nose; untested).

**A fix's own words invite the error.** "Plain grey jacket" drew a modern jacket over a T-shirt; "hemp tunics" a
waistcoat and jeans; "dark eagles" bald eagles; "warm countries" domes and minarets; "cottages" and "village" alone
European gables and chimneys in a Chinese film; "stubble" ripe standing grain. Name the period form positively
("cross-collar tunic wrapped right over left, tied with a sash"; "mud-walled thatched houses, no chimneys") and
exclude the modern or foreign one by name. Motion words do it too (Dec 16): "cracks" drew black branching lines out
of the rock across water and cliff (大禹 40); "each sinks below the horizon" sank two giants into the ground (愚公 40);
"three thin white streaks glowing in the orange haze" became arrows falling back toward the archer (后羿 34); "the
small huts", named twice in a flood, grew a hut out of the water in two takes (大禹 1). Describe what the camera sees
("its stones tumble into the water", "they grow smaller"), and don't name what the shot must not grow, even to
place it: round 2's 大禹 1 names only "fields, trees and water" (verified: no hut). Negations of a shape do it too:
"no spoon appears" put a thin stick in the Country Mouse's empty paws (Town Mouse 23), and "his nose never stretches,
droops or curls", in all six of the calf's beats, got all three in 4, 5 and 7 (the Elephant's Child). Describe the
thing as it is ("his paws clasped and empty"; "a short, blackish, bulgy nose, like a little boot ending in a round
knob": untested).

**A sheet's wording contradicts what the character is.** "A sharp curved beak" made 金乌, a crow, an eagle; spread
wings in a sun disc read as a heraldic eagle. A described complexion became another people: 黑脸膛 drew a
Polynesian-looking man (say "Han Chinese face" and the colour). A mother goddess drawn as a girl in a one-shoulder
top. Read every sheet as a picture before the keyframes: species, age, people, era.

**A fix that breaks a neighbour.** Fixing the size or look on some shots of a scene leaves the others contradicting
it (Ugly Duckling 27 after 24 to 26 were fixed). Look at every shot of the scene before and after. A redraw that
names the action but not the place repaints the place: 大禹 36's redraw turned the thatched gate in a dry-stone wall,
which beat 37 still shows, into a wooden-roofed gate in a plaster wall, so the place changed across the dissolve
while father and son held still. Name the neighbour's setting in the redraw. And a redraw that copies its
neighbour's camera makes the dissolve jump: Jack 21's new keyframe nearly copied 20's, so Jack spun on the spot and
the pail jumped hands; 23 and 24 shared a camera, so the table vanished between them. Give it another framing.

**Dug earth goes into the water.** Three takes of 大禹 20 ("lifts out clod after clod ... tipping each onto the dry
bank") tipped clods into the pool he was draining, or let one vanish as it landed, or floated one across his legs.
No lifted earth at all fixed it: "Yu drags the spade's two prongs through the soft mud at the water's edge, pulling them
back toward his feet stroke after stroke, so a narrow groove opens ... nothing is lifted, thrown or dropped, and nothing
goes into the water ... Both hands stay on the handle and he never lets go of the one spade" (verified, 大禹 20 round 3:
no clods, one spade, and the end pose given for the next beat's opening carried the cut).

**A character two films share has two designs.** 帝俊 differed between 后羿射日 and 嫦娥奔月, and 天帝 between 愚公移山
and 牛郎织女. Give the second film's recast the first film's exact description (or `locked_cast` with `sheet_from`
when the ids match), and compare the two sheets side by side.

## 4. Writing a visual override

Write it as one sentence in the storyboard's own style, in this order (Kuafu's [23] as the example):

1. The style opening the storyboard's prompts share, **without any artist's name** (Paperwing's prompts name one;
   CLAUDE.md keeps it out of anything public, and the style held without it): "Full-bleed 16:9 painted tissue-paper
   collage"
2. Place and sky/light: "in Yugu under a blazing warm-dusk sky"
3. The viewpoint: "seen from the side" / "from high above and behind" / "seen from behind"
4. The hero with the sheet's own descriptors, so the picture matches the sheet: "giant Kuafu in profile in his ochre
   tunic, golden ear-snakes and wrist-snakes gleaming"
5. Where in the frame, facing where: "on the left third of the frame facing right toward a huge fiery sun that fills
   the right side of the frame"
6. The pose **before** the beat's action, and where the props are: "his arms still lowered at his sides and his wooden
   staff gripped in his right hand"

Under ~90 words. Check it against its neighbours' keyframes: the same prop in the same hand, the light continuing.

Keep what the line names out of the bottom third. The film's caption scrim darkens the lowest 220 px of 720 and the
two caption lines sit at about y 595–690, so a prop drawn "at the front of the table" or across a lap is hidden in
the film the judge watches, though the clip shows it plainly (Jack round 10: three golden eggs at y 590–640 read as
"only one egg", match 3; the Nightingale round 11: the banner on the bed read as "gone"). Place it "in the middle of
the picture, well clear of its lowest third". Before you redraw a beat the film judge says lacks something, look at
the clip itself: if the thing is there, only its place in the frame needs to change.

Redrawing two neighbouring beats in one run: the later keyframe is drawn with the earlier one attached as a
reference, so it can come out a near copy of the new picture before it (牛郎织女 round 6: 43 copied the redrawn 42,
lost the ball of thread its line names, and its clip opened zoomed in, likeness 0.58). Give the second one a clearly
different framing (a close two-shot after a wide one) and name in it what the line needs that the first does not show.
The same holds for one redrawn keyframe after an old one: it copies the place and whoever is in it. The Nightingale's
13 (the court on its way to the wood) copied 12's tree, branch and the singing nightingale, whom the court must not
find until 16. When the scene moves on, name the new place and its framing ("deep inside the wood ... a narrow path
coming straight toward us between two rows of tall trunks, no big tree in the foreground") and leave out anyone who
is not there yet ("no bird anywhere in the picture: the branches hold only leaves"; verified, Nightingale 13 round 3:
no bird in any frame, the six people kept).

## 5. Writing a motion override

One action, then the camera, then what must stay, then the ending:

- one action, in present tense, starting from the keyframe's pose
- the camera: "the camera tracks sideways along with ...", "the camera stays still", "the camera does not move"
- what must not change: the prop ("stays in the same hand"), the light ("the warm dusk light stays the same"),
  the count ("there is only ever one sun")
- how it ends: a held pose, or the next beat's opening pose

Under ~70 words. Don't name a hand; don't ask a traveller to cross the frame; don't ask for two actions. Four
actions in one shot (Jack 33: open the oven, climb in, the giantess turns, plates) gave two hard cuts inside the shot,
a second woman and floating plates, in both takes: redraw the pose of the one action that matters (Jack kneeling at
the open oven's mouth) and ask only for that.

## 6. Editing a clip instead of making it again

`"edit_clips": {"21": "Remove the third little monkey that climbs out of the stream near the end; the water below the
left boulder stays empty."}` in a fix manifest sends the beat's own clip back to Omni to change one thing. It costs
a tenth more than a new clip ($0.079 a second against $0.071), so it saves money only by needing fewer tries, and it
counts as one of the scene's three trials. Tested once on each of eight clips (`docs/films/monkey_king.md`, Clip edits test):

- **Use it to take out something that should not be there** when the rest of the clip is good: white puffs (美猴王 16)
  and an extra monkey that three remakes had not got rid of (21). Both came out clean, every other figure kept.
- **Recolouring or moving a detail** worked on the thing named and changed something else too: the elder beside the
  recoloured monkey went brown as well (48), the beams moved to his eyes and then swung down (10). Compare the whole
  frame, not the fault only.
- **Not for motion or timing** (0 of 4): a flight path (13), rain that hangs still (17), a jump in a walk (29), a flash
  in the middle (38). Remake those with a new motion prompt or keyframe.

## 7. What did not help (don't repeat without new evidence)

- **Blind retake rounds** past the first: by round 2 the clips that still failed kept failing the same way.
- **Two takes per beat** (`"takes": 2`) and the `heroic` clip words: a little livelier, but the staff still changed
  hands and openings still missed the keyframe (experiment `kuafu-omni-heroic-takes`).
- **Other clip models** through fal.ai (MiniMax H3, Seedance 2.5, Kling 3.0, Wan 3.0): stiller or unusable for this
  style (CLAUDE.md, "Clips: Omni with Paperwing's own prompt"). Films use Omni's default request, one take.
- **Naming a hand** in a motion prompt (above).
- **Profile shots for travel** without a tracking camera (round 4): still on the treadmill.
