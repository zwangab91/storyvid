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
- **Phase 7, before the verdict**: all dimensions on the cut, and every frame of it (the every-frame watch below), **on the first full
  cut**, before any round steered by a judge's findings.
- **Before posting a batch**: all dimensions on every film, one inspector per two or three films in parallel, plus
  one for sound across all of them and one for the cross-film view (shared characters, one studio's look); and the
  every-frame watch of every film, one inspector per ~6 beats.

## Tools

```bash
python3 -I $S/castsheet.py <dir> cast.jpg          # every character sheet in one grid: read it first
python3 -I $S/storysheet.py <dir> <out>            # each beat's line and caption beside its pictures, in order
python3 -I $S/contact.py <dir> c.png "<beats>"     # keyframe + clip at 2/35/65/97 %: a quick look, never a pass
python -m paperwing review <dir> --free            # sheet frames, cuts, openings
python3 -I $S/everyframe.py <dir> <film.mp4> <out> # every frame of the film, none skipped (the every-frame watch)
python3 -I $S/sheets.py <dir> <film.mp4> <out>     # glitch.tsv: sudden changes to open (and a frame every 1/8 s)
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
   appearing, vanishing or changing hands; the sheet pasted into a clip; an opening far from the keyframe. Also
   (Dec 16): a body facing two ways at once (face to us, hips away) or flipping in one frame; one person turning
   into another; two people fused at the arms; things melting away, or land, trees and huts growing, in mid-shot; a
   toy or carving coming alive; a creature at the wrong size; feet sliding while the body walks.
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
cheap or embarrassing for the brand? **Blocker**: a viewer would notice on a normal watch (everything the owner has
found). **Should-fix**: noticeable on a careful watch. **Minor**: a quibble, listed and not fixed. When in doubt,
the higher. Judge severity at normal speed, but find at every frame: the owner's three in 嫦娥奔月 (below) were
plain at normal speed and invisible in four samples a clip. Never wave a picture through because its prompt asked
for it.

## Fixing

- A design wrong everywhere: `recast` the character (its full new description; keep `locked_cast` in step), and give
  a `visual` to every beat that shows them, since their keyframes are redrawn only through a `visual`. Count the
  beats and cost them before proposing it.
- A beat wrong on its own: a `visual` that names positively what is there, then a plain exclusion.
- Cost: a keyframe ~$0.04, a clip ~$0.07 a second (~$0.70–1.00 a beat), a narration re-record ~$0.10–0.20.

## Watching every frame

**No sampling (the owner's rule, 2026-12-29).** Claude takes still images, not video or sound, so "watching" is reading
every frame the film has, in order (`everyframe.py`). Measured on Kuafu's 42 clips against the owner's own answers
(`docs/calibration/kuafu-judges-2026-12/claude_every_frame.md`): 8 frames a clip caught 2 of the owner's 7 remakes,
every frame 5. The Gemini judges sample too (`paperwing/review.py`: 4 frames a second for a clip, 1 for the film).
The sheets below at 1/8 s are how the 14 films of December were inspected; `glitch.tsv` is still worth opening. On
美猴王出世 v6, passed that way, the every-frame watch found five beats nobody had listed. Most of them play at a speed
1/8 s shows, so ask the plain question of every beat: **does the picture do what the line says?** (Rain that hangs
still under "the rain poured down"; a pool in the cave under "inside there was no water".)

What the owner hears (narration, music, tones) nobody has heard for them: say so in the report.


On Dec 16 the owner found three defects in 嫦娥奔月 in minutes, after every check had passed it: 嫦娥 on the bench
with her face and chest turned to us while her hips still faced away (beat 13, 2.5–6 s), her shuttle melting into
the threads in 0.15 s (beat 10), a dancer whose shape morphed (beat 7). We had looked at four frames a clip, judged
each on its own, and nobody watched the motion: the twisted frame alone reads as a woman smiling beside her husband,
and the melt fell between two samples. So watch every frame, and reason about it:

1. Know the story first: `python3 -I $S/audit_storyboard.py <dir> --full` and the cast in `project.json`, so you
   know what each beat must show and what its neighbours show.
2. `python3 -I $S/everyframe.py <dir> <film.mp4> <out> [--beats "3 4 5"]`: every frame, 25 a sheet, about 9 sheets a
   beat. Then `python3 -I $S/sheets.py <dir> <film.mp4> <out2>` (about a minute for a 5-minute film): every
   beat of the render as sheets of a frame every 1/8 s, captions as viewers see them, the keyframe as the first tile;
   and `glitch.tsv`, up to four moments a beat where part of the picture changes abruptly from one frame to the next.
3. Read every sheet in order. Follow every person, body, hand, prop and background thing from tile to tile; compare
   tile 1 with the keyframe and each tile with the one before; take the cut in and the cut out with the beat. Ask of
   each frame: does this make sense after the frame before, the keyframe, the line and the story?
4. Open every glitch row, and anything that looked slightly off, at full frame rate:
   `python3 -I $S/filmzoom.py <film.mp4> <t0> <t1> <out.png> --crop x,y,w,h` (every frame, 2 s at most; on a clip in
   `media/` too). Rows are pointers: leaves and blinks score, a slow morph does not. Report only what the frames show.

Give the work to read-only subagents, one per ~6 beats (50-60 sheets each, eight for a 48-beat film; more does not fit
one context), each with `briefs/inspect.md` (the
owner's examples, the dimensions and this method, as the 14 films' inspectors had them). Each writes `findings.md`: a table (beat, film time, beat time, severity, what,
why it does not make sense, evidence image, fix wording), then "Looked at and judged fine", one line per glitch row.
Keep a ledger per film: every finding, the decision (retake, redraw, accept), the wording sent, each round's verdict.

Fix the blockers and should-fixes in one run (directing.md section 3 for the wording), then **recheck every remade
beat** the same way, whole, with its cuts in and out: a new take fixes one thing and breaks another, and a redrawn
keyframe can break a neighbour that was not redrawn. Of 100 beats remade in six films' first round, 59 passed and
about one new take in ten was worse than the one it replaced. Each beat gets a verdict: **pass** (the old defect gone,
nothing new at should-fix or above), **retake again** (say what went wrong this time, so the new wording targets
it), **put back** an earlier take (free: `task=take`, `retake="17@1k"` for v1's clip and keyframe), or **accept**
(every fix so far made it worse; say why). Write each beat's fallback before the run. `task=take` reaches only the
same experiment's versions: the posted film's take goes back after promotion (`-f task=take -f film=pw_<name>
-f retake="5@5k"`). A manifest with a `"visual"` refuses `stages=keyframes`, so a redrawn picture arrives with its
clip: look at the new keyframes first. `python3 -I $S/glitch.py <dir> [<beat> ...]` scans the raw clips in `media/`
the same way, to compare takes before choosing one.

Stop on a beat when it passes, or when one of its takes is better than the posted one and the next fix would only be
another draw. The same fault twice is the request or the keyframe, not chance: change the wording or the picture.
