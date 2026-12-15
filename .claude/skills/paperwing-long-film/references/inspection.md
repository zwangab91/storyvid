# Inspecting a film as its viewers will

Every automatic check we have compares a picture with its own prompt: is the clip clean, does it open on the
keyframe, is the sheet pasted in? A prompt can be wrong, and a picture can be faithful to its prompt and still be
wrong for the story, the culture or the brand. On Dec 15, before posting 14 films, the owner found three such things
in minutes that every check had passed:

- 女娲: grey-haired elders among the very first people, who call her 妈妈 (the cast sheet of "earth people" listed
  elders). Story logic.
- 后羿 twice the villagers' height, though he is a man, not a giant like 夸父. Story logic (scale).
- 共工 drawn like a Japanese anime hero (spiky flame hair, shonen scowl, game armour) in a Chinese myth. Look and
  culture: nobody had checked this at all.

The owner's rule: find **all** the issues yourself, on every dimension, without waiting to be told what to look for.
So inspect each film as the owner, a parent, a child, and a viewer from the story's own culture would. The
dimensions below are where to start, not where to stop. When you find a kind of problem not listed, add it here.

## When

- **Phase 3, before any clip**: dimensions 1–6 on the cast sheets and keyframes. A wrong design caught here costs a
  sheet and its keyframes; caught after the clips, every beat it appears in is a paid retake.
- **Phase 7, before the verdict**: all dimensions on the cut.
- **Before posting a batch**: all dimensions on every film, one inspector per two or three films in parallel, plus
  one for sound across all of them and one for the cross-film view (shared characters, one studio's look).

## Tools

```bash
python3 -I $S/castsheet.py <dir> cast.jpg          # every character sheet in one grid: read it first
python3 -I $S/storysheet.py <dir> <out>            # each beat's line and caption beside its pictures, in order
python3 -I $S/contact.py <dir> c.png "<beats>"     # keyframe + clip at 2/35/65/97 %
python -m paperwing review <dir> --free            # sheet frames, cuts, openings
```

Look closely at faces, hands, costumes and backgrounds of the main shots with ffmpeg crops, not only at contact-sheet
scale: 共工's anime styling was plain at full size.

## The dimensions

1. **Look and culture.** Every character, costume, building, object and the drawing itself belongs to the story's
   own tradition and era.
   - Chinese myths and stories: people, gods and immortals as Chinese tradition draws them (classical painting,
     temple murals, old woodblock illustrations; Chinese costume of the legendary past), told in our painted
     tissue-paper picture-book style. Never anime or manga (spiky hair, huge shiny eyes, shonen poses), never
     video-game or Western-fantasy armour heroes, never Japanese or Korean costume or buildings.
   - Gods and creatures: what the sources say they look like (共工 朱发, red-haired; 女娲 serpent-bodied) and whether
     the picture reads as that god in that tradition. Write character descriptions that name the tradition ("drawn
     the way Chinese temple murals draw a fierce god") and exclude the drift ("not anime, no spiky hair, no plate
     armour"): fierce gods, warriors and monsters are where the image model drifts to anime and games.
   - European tales: the folk-tale past of that country. No modern clothes (button-down shirts, jeans, zips,
     trainers) or objects. A story set elsewhere by its author is drawn there (Andersen's *The Nightingale* is in
     China), but coherently: a European crown on a Chinese emperor is a question to raise.
   - Anachronisms anywhere: glass lanterns, light bulbs, chimneys or half-timbered houses in ancient China, Western
     hardback books, clocks, spectacles, guns, plastic.
   - No stereotype or caricature of any people.
   - Wildlife, plants and landscapes of the story's own country (bald eagles and American red-rock canyons in a
     Chinese myth; Greek columns for 天柱; a spotted European dairy cow in Andersen's China), and its own interiors
     (a kang, not futons on floor mats; plank doors, not Western barn doors with strap hinges).
2. **Art style.** The painted tissue-paper collage look in every shot. Flag a shot that looks 3D-rendered,
   photographic, anime or flat vector, or jars against its neighbours; writing, letters, signatures or watermarks.
3. **Character consistency.** The same character keeps the same face, age, hair, costume, colours and size from
   beat to beat unless the story changes them, and in every film that shares them (`locked_cast` with `sheet_from`
   for a character two films share, set before the first storyboard).
4. **Story logic.** A ledger of who exists at each stage (ages and generations, sizes relative to one another,
   counts, states and belongings, place, time, season), then every beat against it: can this picture exist now?
   (SKILL.md, Phase 3 step 5.)
5. **Picture against line.** The right characters, action and emotion for each line; nothing the line names that
   nobody can see.
6. **Captions.** Accurate, natural, no typos, consistent names, nothing unintentionally funny. Chinese captions use
   Chinese quotation marks (“ ”), never typewriter quotes; a translation reads in time (about 13 characters a second
   or fewer); a word means what the line means (见 here is "meet", not "see").
7. **Motion faults.** Walking backwards, sideways or in place; melting faces; extra limbs; cloned people; props
   appearing, vanishing or changing hands; the sheet pasted into a clip; an opening far from the keyframe.
8. **Sound.** Loudness (−14 LUFS, under −1 dBTP), music dropouts and wrong moods, seams and dead air, names and
   tones (Chinese names by pitch: the narration judge passes wrong tones), clicks at the ends. One beat of another
   mood in a run of beats (a single somber beat in a climax) makes the music drop out and restart: give it its
   neighbours' mood (`"mood"`, free). A name that turns into another word is a should-fix: 女娲 with a rising 娲 is
   heard as 女娃 "little girl", 汤谷 with a rising 汤 as 糖果 "candy", 石猴 with a flat 猴 as 时候 "time".
9. **Tone and child-appropriateness.** Nothing more frightening, graphic or cruel than the story needs; the mood
   right for the moment (not smiling at a deathbed).
10. **Opening and ending.** The first shot invites, the last shot lands the story's turn.
11. **Publishing safety.** Public domain only: nothing from studio versions (Disney names, designs, plot changes),
    no modern franchise's look, no real brand.

## Severity

Ask: would a careful parent, a child, or a viewer from the story's culture notice it, be confused, or find it wrong,
cheap or embarrassing for the brand? Those are blockers or should-fixes. A flaw only a frame-by-frame inspector would
find is minor: list it, fix nothing. Never wave a picture through because its prompt asked for it.

## Fixing

- A design wrong everywhere: `recast` the character (its full new description; keep `locked_cast` in step), and give
  a `visual` to every beat that shows them, since their keyframes are redrawn only through a `visual`. Count the
  beats and cost them before proposing it.
- A beat wrong on its own: a `visual` that names positively what is there, then a plain exclusion.
- Cost: a keyframe ~$0.04, a clip ~$0.07 a second (~$0.70–1.00 a beat), a narration re-record ~$0.10–0.20.
