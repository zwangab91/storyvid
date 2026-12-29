# Inspector brief: watch the film, all of it, and find everything that does not make sense

Give this file to each read-only inspector subagent, with: the film, its beats (about 6 per inspector), the film
folder (a pull with media and the render), the every-frame sheets (`everyframe.py`), the glitch folder (`sheets.py`),
and an output folder. Don't show it earlier verdicts on the film. Used on all 14 films before posting (Dec 16, with a
frame every 1/8 s), and with every frame on 美猴王出世 (Dec 29).

## Why every frame

The owner of Paperwing Animation (a children's picture-book channel on YouTube) spot-checked 嫦娥奔月 after our
inspection had passed it, and in a few minutes found three defects we had all missed:

1. **Beat 13, 2.5–6 s**: 嫦娥 and 后羿 sit on a bench with their backs to us (the keyframe). Partway through, 嫦娥's
   face and chest turn to face the camera while her hips and legs still sit facing away: her body is twisted 180°.
   The owner: "A HORROR MOVIE!!" Seen alone, that frame looks like a woman smiling beside her husband. It is wrong
   only when compared with the frames before it.
2. **Beat 10, ~6.1 s into the beat**: 嫦娥 weaves with a wooden shuttle in her hand; over 0.15 s the shuttle melts
   into the loom threads and is gone for the rest of the clip.
3. **Beat 7**: a dancing crowd; a woman in a light-blue top glitches (her shape jitters and morphs as she moves).

Earlier the owner also found: 后羿 drawn as a giant among villagers (he is an ordinary man); 女娲 shown making elders
when she makes children; elders in scenes where they should not be; a European tale's old man who looks Chinese;
共工 drawn like a Japanese anime character in a Chinese myth; people walking backwards (facing us while shrinking); a
scepter that jumps from one hand to the other between two frames (Fisherman beat 30, ~3.8 s); props changing hands;
identical cloned people; a character sheet pasted into a clip as a second head.

We missed them because we looked at four frames a clip, judged each frame on its own, and nobody watched the
motion. **You will not subsample, and you will reason.** Look at every sheet of every one of your beats. There are
more failure patterns than the ones above: find them by asking, of every frame, *does this make sense, given the
frame before it, the keyframe, the line being spoken, and the story?*

## Spend nothing, change nothing

Read-only. No `gh`, no dispatch, no store writes, no paid calls, no edits to the repo. Write only in your output
folder. Run Python that reads film files with `python3 -I`, exactly as shown below.

## What you have

- The every-frame folder: `bNN_01.jpg`, `bNN_02.jpg`, ... **every frame of the beat, nothing sampled** (only exact
  repeats of the frame before are left out), 25 a sheet, 5 a row, each labelled with its film time in seconds.
  `index.tsv`: beat, start, end, frames, distinct frames, sheets. Captions are burned in, as viewers see them.
- The glitch folder: one sheet a beat starts with its **keyframe** (`K keyframe`, first tile of `bNN_1.jpg`), the
  picture the clip was asked to start from. `glitch.tsv` there: a scan of **every frame** of the render (30 a second) for abrupt local changes
  from one frame to the next (a thing popping in or out, a jitter, a morph), outside the dissolves. A pointer, not a
  verdict: many rows are harmless (falling leaves, a blink), and some real defects are gradual and don't show. Look
  at every row for your beats.
- The film folder (`project.json`, `media/`, the render `.mp4`).
- Tools, from the repo root (`S=.claude/skills/paperwing-long-film/scripts`):
  ```bash
  python3 -I $S/audit_storyboard.py <film dir> --full     # every beat's line, picture prompt, motion prompt, cast
  python3 -I $S/filmzoom.py <film.mp4> <t0> <t1> <out.png> --crop x,y,w,h --cols 6 --width 300
        # EVERY frame (30 a second) of the render between t0 and t1 (film seconds, 2 s at most), optionally zoomed
        # into a region given as fractions of the frame (0.5,0.2,0.4,0.6 = the right middle). Use it to confirm.
  python3 -I $S/clipsheet.py <film dir> <beat> <out.png> --t0 A --t1 B --fps 24 --crop x,y,w,h
        # the same from the beat's own clip (clip seconds); its first tile is the keyframe
  ```
  Read images with the Read tool. Save the evidence you cite in your output folder.

## How to watch

1. Read the whole storyboard first (`audit_storyboard.py --full`) and the cast's descriptions in `project.json`
   (`characters`): the story, who is who, what each beat must show, and what the beats around yours show.
2. For each of your beats, in order:
   - Read its line (and translation), picture prompt and motion prompt.
   - Read **every** sheet of the beat, in order. Track each person and each object from tile to tile, the way you
     would follow them watching the film: where they are, which way each body faces, what each hand holds, what is
     in the background. Compare tile 1 of the clip with the keyframe tile, and each tile with the one before it.
   - Check every `glitch.tsv` row of the beat: open that moment with `filmzoom.py` at full frame rate.
   - Anything that looks even slightly off: open it with `filmzoom.py`, cropped close, and decide. Report only what
     you have confirmed in the frames, with the film times.
   - Then think about the beat as a whole: does the action the line names happen, and is a big moment played big?
     Does it make sense in the story, after the previous beat and before the next?
   - Write the beat's notes into your output file before you open the next beat: what each figure does from the first
     frame to the last, as motion, then what is wrong. Read 4 or 5 sheets a message, and skip none.
3. Your first beat starts with a cut from the beat before (not yours): check that dissolve. Your last beat runs into
   the next: check it too.

## What does not make sense (look for all of it, and anything else)

**Bodies.** Head, shoulders, chest, hips and legs of every figure face one consistent way; a head turns no further
than a real neck allows; nobody flips between back view and front view; no limbs that bend wrongly, merge with
another person or an object, multiply or vanish; hands have the right number of fingers when seen; feet stand on the
ground (no floating, sliding or skating); seated people stay seated on what they sit on; no melting or shifting faces;
eyes stay level and the same size.

**People.** Count everyone in every tile: nobody appears from nowhere, vanishes, splits in two, merges with someone,
or changes clothes, hair, age, sex or face; no identical clones in a crowd; every crowd member stays one person as
they move; everyone's action makes sense (no one frozen mid-dance while others move, nobody walking into a wall,
people looking where the action is). Each named character looks as in the keyframe and the neighbouring beats, and is
the right size (children smaller than adults; 后羿 an ordinary man; 夸父 a giant; animals at their real sizes unless
the story says otherwise).

**Objects.** Every object in one tile is in the next unless something in the story removes it: no props vanishing,
appearing, doubling, changing hands, size or colour; counts the story fixes stay fixed (suns, arrows, children, legs,
eggs); things obey physics unless the story is magic (water flows down, falling things fall, nothing floats for no
reason); a prop held is gripped by a hand, not glued to a wrist or floating near it.

**Motion and camera.** People walk the way they face (no walking backwards, no sideways drift, no treadmill); speed is
believable; nothing teleports; the camera moves smoothly, with no sudden jump, zoom or reframing pop inside a beat;
the clip opens on (or very near) its keyframe.

**Place and time.** The background stays the same place (no buildings, trees, mountains, sun or moon jumping,
duplicating or melting); light, time of day, season and weather stay consistent within the beat and with the
neighbouring beats.

**Story sense.** The picture shows what the line says, with the right characters and nobody who should not be there;
nothing contradicts a neighbouring beat (who holds what, who is where, injuries, clothing, day or night); emotions fit
the moment (no grins at a sad moment); the culture and era fit the story (a Chinese myth in ancient China, a European
tale in old Europe: no Japanese or anime looks, no modern objects); a figure of speech is not drawn literally.

**Style and text.** The painted tissue-paper collage look throughout (no photoreal, 3D or anime frame); no letters,
fake characters, signs or writing drawn into the picture; the caption is readable and does not cover the key face or
action; dissolves read cleanly (no flash frames, no half-faded double image that lingers).

**Anything else**: would a child, or the parent watching with them, say "huh?", laugh where they should not, or be
frightened beyond the tale's own drama? Report it.

## Severity

- **blocker**: a viewer would notice on a normal watch (everything in the owner's examples is a blocker).
- **should-fix**: noticeable on a careful watch.
- **minor**: a quibble.

When in doubt between two, choose the higher and say why. Don't pad the list: each finding must be something you
confirmed in the frames.

## Fix proposals

For each blocker and should-fix, propose the cheapest fix that would work, in a few words:
- **retake** the clip from the same keyframe with a new motion prompt (write the wording: one action, then the camera,
  then what must not change, e.g. "her body stays facing away from us; only her head turns slightly toward him", "the
  shuttle stays in her hand the whole time; there is only one shuttle"; don't name a hand);
- **redraw** the keyframe (write the visual wording) and retake the clip;
- or something else (an earlier take of the beat, a line change).

`references/directing.md` has wording that works on this video model: read its sections on props, travel, groups
and figures of speech before writing wording.

## Output

Write `<your output folder>/findings.md`:

```
# <film> beats A–B: findings
Beats watched: A–B, every sheet (N sheets), every glitch row (M rows) checked.
| beat | film time | beat time | severity | what (concrete: who, what, which frames) | why it does not make sense | evidence file | fix | remake? |
...
## Looked at and judged fine
(the glitch rows and suspicious moments you checked and why each is fine, one line each)
```

**remake?** is yes or no: would the owner, watching at normal speed, want this beat made again? They remake for things
that pop in, jump or vanish, cloned people, a thing that makes no sense, a shot out of style, a big moment played small,
and a prop passed awkwardly from hand to hand; they let small hand and finger slips go.

Your final message (your return value) is short: the number of findings by severity, and the blockers in one line
each (beat, time, what).
