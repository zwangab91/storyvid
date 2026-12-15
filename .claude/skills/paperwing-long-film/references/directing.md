# Directing Omni: from a finding to a fix

What took Kuafu's clips from 10/42 passing to a film the judge scored 4/5 on every dimension. Every wording below
is quoted from `paperwing/runs/pw_kuafu_long_fix.json` (Kuafu beats in brackets) and worked in the film.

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
has been the surer of the two; check every travel beat in a strip whichever you choose.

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

**A prop changes hands, floats, doubles or vanishes.** The commonest continuity break (Kuafu's staff). Three rules:
- Say "**the staff stays in the same hand**" or "it never changes hands". **Naming a hand** ("in his right hand") in a
  motion prompt **makes Omni swap hands** when the keyframe drew it in the other one. [10, 12, 14, 23]
- Keep the prop in the same hand and state across **consecutive keyframes** (visual overrides may name the hand: a
  picture is drawn, not animated). Kuafu's staff was held, planted, laid down and strapped to his back across beats
  21–24; redrawing them all with it in his right hand fixed the run. [21, 23, 24]
- A prop laid down: "stays in plain view", "does not fall"; a prop that doubles: "there is only one staff". [31, 33, 39]
- When the action needs both hands, give the prop somewhere to be: "one hand braced on the bank and the other still
  gripping his long wooden staff, planted upright in the ground beside him" [27, visual].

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
a closer view. A line about a crow-sun falling, with the 金乌 sheet sent along, makes Omni hatch a big crow from the
sun, usually standing on two legs: say the crow stays a flat silhouette inside its sun. Count them yourself in the
frames: the judges miscount, and the film judge gave this film 4 on all eight with the count broken in three beats.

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
moustache and a cloth cap)" [3]; the same for the children [4, 7, 40, 41] and the travellers [39].

**A figure of speech drawn literally.** 嗓子干得冒烟 became smoke from his mouth; show the feeling as heat shimmer.
Big sweat drops: "his skin glistens". [25, 24]

**An imagined or remembered place.** A thought bubble looks wrong; show it as a mirage on the horizon. [29]

**The action is not done** (he sips; the river stays full). Spell out the visible stages: "lowers his mouth to the
swirling water and gulps in rapid rhythmic swallows as the golden paper river layers shrink inward, sink downward, and
peel away to reveal bare cracked brown mud" [27]. And make each beat's picture different when two beats do the same
thing: the Wei River was seen from across the water so it no longer repeated the Yellow River. [28]

**A walk loops or the clip never settles.** End in a held pose: "Kuafu halts at the canyon's edge ... and lifts his
other hand flat above his brow to shade his eyes" [21]. Clips that end mid-stride cut badly into the next beat.

**The clip opens on something else** (free check "does not open on its keyframe", likeness < 0.8). Begin the motion
from the keyframe's pose: "Starting from his low kneeling pose, Kuafu slowly sinks down to lie on his side ..." [33].
If it repeats, the keyframe's pose is too far from the action: redraw it.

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

**The hero turns to the camera when he should face away.** "keeps his back to us" [29].

**The sheet pasted into the clip, a second head, a hard cut inside the shot.** Usually chance: one new take. If it
comes back, the motion asks for too much (several characters moving, a long action for 11+ s): ask for one action.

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
visual (Thumbelina v17, beat 43: the sash). Change the line (it re-records the narration) or accept the 3.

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
bottom third of the picture an empty yard".

**Crossing the frame clones the character.** Asking someone to cross the picture to reach someone, or leaving open
room behind a group, made copies: 愚公 22 (a boy running across), 大禹 45 (a mother and two sons doubled in an open
room), 牛郎织女 44. Keep them where they stand ("no running; he stays where he is"), put a group against a plain back
wall with nothing behind them, and count them ("only three people").

**A child with an adult's sheet grows to the sheet's size.** 美猴王 7 and 8 (Dec 15): the newborn Stone Monkey stood
up and grew into the sheet's grown monkey within the clip, and every beat that day drawn from the sheet showed the
adult (9, 10, 11, 14). Keep him sitting where the line allows, anchor his size ("no taller than a third of the
stone; he never grows"), and give every beat of that age the same young wording, or recast the sheet as the child.

**Action played ahead of its line.** The swallow woke in Thumbelina 31 when 33 says he opened his eyes; a tulip
opened while she kissed its closed petals. Keep the payoff for its own beat in the motion: "his eyes stay shut, his
beak closed, to the last frame".

**A size phrase met by changing the other figure.** Jack 28: "the giant's head stays as big as Jack" was met by Jack
growing to 1.3 times his size. Say which figure keeps its size: "Jack stays the same small size as in the first
frame". And a giant whose boots alone fill the frame shrank to a kneeling giant 1.5 times Jack (Jack 37): keep only
his boots in the picture ("his body, hands and head stay above the top edge of the frame").

**A fix's own words invite the error.** "Plain grey jacket" drew a modern jacket over a T-shirt; "hemp tunics" a
waistcoat and jeans; "dark eagles" bald eagles; "warm countries" domes and minarets; "cottages" and "village" alone
European gables and chimneys in a Chinese film; "stubble" ripe standing grain. Name the period form positively
("cross-collar tunic wrapped right over left, tied with a sash"; "mud-walled thatched houses, no chimneys") and
exclude the modern or foreign one by name.

**A sheet's wording contradicts what the character is.** "A sharp curved beak" made 金乌, a crow, an eagle; spread
wings in a sun disc read as a heraldic eagle. A described complexion became another people: 黑脸膛 drew a
Polynesian-looking man (say "Han Chinese face" and the colour). A mother goddess drawn as a girl in a one-shoulder
top. Read every sheet as a picture before the keyframes: species, age, people, era.

**A fix that breaks a neighbour.** Fixing the size or look on some shots of a scene leaves the others contradicting
it (Ugly Duckling 27 after 24 to 26 were fixed). Look at every shot of the scene before and after.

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

## 5. Writing a motion override

One action, then the camera, then what must stay, then the ending:

- one action, in present tense, starting from the keyframe's pose
- the camera: "the camera tracks sideways along with ...", "the camera stays still", "the camera does not move"
- what must not change: the prop ("stays in the same hand"), the light ("the warm dusk light stays the same"),
  the count ("there is only ever one sun")
- how it ends: a held pose, or the next beat's opening pose

Under ~70 words. Don't name a hand; don't ask a traveller to cross the frame; don't ask for two actions.

## 6. What did not help (don't repeat without new evidence)

- **Blind retake rounds** past the first: by round 2 the clips that still failed kept failing the same way.
- **Two takes per beat** (`"takes": 2`) and the `heroic` clip words: a little livelier, but the staff still changed
  hands and openings still missed the keyframe (experiment `kuafu-omni-heroic-takes`).
- **Other clip models** through fal.ai (MiniMax H3, Seedance 2.5, Kling 3.0, Wan 3.0): stiller or unusable for this
  style (CLAUDE.md, "Clips: Omni with Paperwing's own prompt"). Films use Omni's default request, one take.
- **Naming a hand** in a motion prompt (above).
- **Profile shots for travel** without a tracking camera (round 4): still on the treadmill.
