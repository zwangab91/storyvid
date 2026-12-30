---
name: paperwing-manuscript
description: Write the Source Story Manuscript for a Paperwing film to the standard of Kuafu's (literary, true to its sources, natural transitions, an ending that lifts the story into art), in the voice that suits the story's own kind and spirit, and make sure what matters in it survives into the film. Covers the spirit and the ending first, the register for each kind of story (Chinese myth, fable, folk legend, Aesop, Grimm, Andersen, Kipling), drafting for the ear and the camera, an independent reading against a rubric, the caption translation, the owner's read before spending, and, once the storyboard exists, checking what the Director's retelling kept and lost and fixing those lines before the clips. Also covers a finished film's narration in its other language (an English dub of a Chinese film, or the reverse), written for the ear to each beat's clip. Use it whenever a film needs a new or better story text (a new film, a longer version, Rebuild From Scratch, "do what we did for Kuafu"), or a dub, when the owner says a story, narration or ending feels flat or wrong, and right after any storyboard is built, even if nobody says "manuscript".
---

# The manuscript: write it well, then keep what matters

The manuscript is the film's soul. The owner, on Kuafu's (`paperwing/runs/kuafu_long_zh.txt`): "very literary and
poetic, with natural scene transitions, and a beautiful ending ... which sublimates the story into art. I want to
maintain the same quality for any of our future films." This skill has two halves:

1. **Write it well**, in the voice of its own kind of story: not every story poetic, every story built like art.
2. **Keep what matters.** The storyboard's Director retells the manuscript in beat-sized lines of its own. That is
   fine: word for word is not the goal. Kuafu's film kept 72 % of the manuscript's words, and the owner judged its
   ending still carries the spirit. What must survive is the spirit and the ending's turn, the facts from the
   sources, the plants and their payoffs, and a story with no contradictions. Kuafu's storyboard dropped 后土 (the
   story judge then marked the film down) and added a contradiction (一刻也不肯停下, two beats before he rests). Both
   were caught only after the clips were paid for. Check the storyboard before the clips.

The references:

- `references/core.md`: finding a story's cultural core, and holding the script against it.
- `references/voice.md`: what makes a manuscript art. The spirit, the ending, plants and payoffs, transitions,
  music, plain words, restraint, the register for each kind of story, the caption translation, Kuafu paragraph by
  paragraph, and what the Director does.
- `references/craft.md`: what makes it filmable. Choosing the story, sources, what is ours, shape, writing for the
  camera, length, names, saving and recording.
- `references/critique.md`: the independent reading's rubric and how to run it.
- `references/facts.md`: the story file (`docs/stories/<name>.md`): every fact with the book's own words, every
  character's look, every sentence of the manuscript traced or marked ours; and the fact-checker's brief.

The scripts:

- `scripts/source.py`: downloads whole Wikisource pages as text, for the story file.
- `scripts/facts.py`: checks a story file: the quotations against the source texts, the lines against the manuscript.
- `scripts/fidelity.py`: the storyboard set against the manuscript, beat by beat, to show where to look.
- The long-film skill's `storylen.py`: the length.
- `scripts/dubfit.py`: a dub's lines against the finished film's clips (section 12).

All commands run from the repo root:

```bash
M=.claude/skills/paperwing-manuscript/scripts
L=.claude/skills/paperwing-long-film/scripts
STUDIO=https://paperwing-studio.vercel.app
```

CLAUDE.md's rules bind every step. Public-domain stories only, retold in our own words, with nothing from studio
versions. Nothing paid without a budgeted manifest and the owner's go-ahead.

## 1. The brief

- **The story**, and that it is free to use (`craft.md` section 1).
- **Its kind** (`voice.md` section 8): Chinese myth, Chinese fable or idiom story, Chinese folk legend, Aesop,
  Grimm, Andersen, Kipling, Perrault. The kind sets the register.
- **Language**: Chinese myths and fables in `zh`, European tales in `en`. Captions carry the other language.
- **Length.**
  - A long film (the long-film skill): 360–380 s read aloud, about 1,150 Chinese characters or 800 English words.
  - A short Paperwing film: the Director makes 5–8 beats of about 25 Chinese characters or 18 English words each.
    So write about 200–250 characters or 150–180 words: a text it can keep whole. A longer one gets condensed.

## 2. The sources

Read the oldest public-domain versions whole and list the facts the film keeps (`craft.md` section 2). Record where
each came from; step 9 needs it.

**The source book is the ground truth (the owner's rule, 2026-12-29).** The film tells what the book tells: its events,
their order and causes, who does what, and **its ending**, even where the version people remember differs (a TV series,
Disney, a picture-book abridgement). List those differences in the notes for the owner, each with the book's own words,
and check a surprising one in the original language. Ours is only what the book leaves blank: details to look at, a
line of speech, joins between scenes. A cruel moment stays in the story, told gently and never shown (`voice.md`
section 7); a scene cut for length changes nothing that remains. Anything else goes to the owner first.

**Fidelity comes before scores, length and taste** (the owner, 2026-12-30: 请不要为了分高瞎改，还是要忠于原著 / 在原著基础之上). A film stops
where the book stops. A reader's complaint is repaired only with something the book has, or with a cut. Before acting on a
reader's claim about the book, read the passage yourself: one was half wrong (who strikes first, 巨灵神 or 悟空). When a weakness is the
book's own, keep it and tell the owner so. A longer film is better than a book cut to fit.

**The story file comes before the draft** (`references/facts.md`): the facts with the book's exact words, the
characters' ages, looks, clothes and relations, the places and things. Read the original language; a translation is a
help, never the authority. Get the source texts themselves (`curl` from Wikisource or Gutenberg), not a web-reading
helper's summary of them.

## 3. Before drafting: the spirit, the ending, the register

First find the story's **cultural core** (文化内核) by reading widely: what the oldest text rests on, what later readers made of
it, what it means now (`references/core.md`). The owner asks for it of every story. Save it as `docs/stories/cores/<name>.md`.

Then write these three down in your working notes. This is the step that separates a masterpiece from a summary.

1. **The spirit sentence**: what the story means, and what the audience should feel at the end (`voice.md`
   section 1). It grows from the core; don't impose one.
2. **The ending**: its last picture and its last line, and what it turns (`voice.md` section 2). Ask:
   - What kind of ending does this story want? If the book has an ending, that is the film's, and nothing of ours follows it.
     Kuafu's is one kind, not the form for all: a hero still at work, a part with a sequel, a fable and a fairy tale each end differently.
   - What does the opening set up that the ending answers?
   - What does the hero's cost become?
   - Does the story reach the audience's own time?
   - Where is the meaning said, once?
3. **The register**: the row of `voice.md` section 8. Write the first paragraph in it, read it aloud, and if unsure
   write it in a second register too.

Then decide what is ours and the shape (`craft.md` sections 3–4). Make the plants for the ending a table
(`voice.md` section 3).

## 4. The draft

Write the ending first, then the opening that it answers, then the middle.

- Write for the ear: pairs, threes, refrains, breath-sized sentences, a short sentence after long ones (`voice.md`
  section 5).
- Use plain words and concrete things. The poetry comes from structure, never from stacked adjectives (`voice.md`
  section 6).
- Tell the hardest moment most gently, but clearly (section 7).
- Write for the camera: one picture and one action per sentence (`craft.md` section 5). Avoid these, because the
  models draw them literally or badly:
  - figures of speech;
  - thought bubbles;
  - writing in the picture;
  - something that simply vanishes;
  - a prop with no free hand to hold it.
- Measure: `python3 -I $L/storylen.py <file>`.

## 5. Revise it yourself

Read it aloud slowly, in your head, as the narrator will. Then:

- **The hinge test**: the first few words of each paragraph, in order, tell the story (`voice.md` section 4).
- **The plants table**: every plant is paid off, and every payoff was planted.
- **Adjectives**: cut every one that a more exact noun or verb could replace.
- **The camera**: no sentence breaks `craft.md` section 5.

## 6. The independent reading

Give the draft to a fresh subagent, following `references/critique.md`. Don't give it your notes. Revise from its
report and run a fresh reader on the revision. Stop when:

- no dimension is under 4;
- its spirit sentence matches yours;
- its weakest passages are matters of taste.

The reader earns its keep. On Kuafu's manuscript it found every picture problem that later cost paid rounds of
retakes (`voice.md` section 10). On Red Riding Hood it judged a Grimm voice as Grimm, gave the voice 5/5, and found
a gun nobody explains and an ending on speech.

**The fact-check** is a second, separate agent with its own brief (`references/facts.md`): it looks only for what the
book does not support. Run `facts.py` first (no problems), then the fact-checker, then again after the last edit.

## 7. The caption translation

Write the other language's version with the same care (`voice.md` section 9), paragraph by paragraph, as
`<name>_long_<lang>.<other>.txt` (short films: `<name>_<lang>.<other>.txt`). It supplies the captions of any line you fix in
step 10. If the readers' first reading had no translation, have the second reader judge it too.

## 8. The owner reads it

Send the owner both texts (SendUserFile), and for a Chinese story a few lines on the choices:

- the spirit sentence;
- what is ours, as a list to approve or strike out, and what was left out;
- the fact-check's result, and where the quoted sources are (`docs/stories/<name>.md`);
- the reader's scores.

Nothing paid starts until they say yes. Their notes outrank the reader's. This is the cheapest moment to change the
film: the text costs nothing, and every later fix costs a clip.

## 9. Save and record

Save the manuscript and its translation under `paperwing/runs/` and add the stories.md row (`craft.md` section 8),
with the readers' final scores. Commit and push.

## 10. Keep what matters: after the storyboard

The Director writes the beats' narration from the manuscript, in its own words (`voice.md` section 11). Its
beat-sized retelling is often good, and the owner judged Kuafu's good. So don't restore words for their own sake.
Check that what matters survived, as soon as a storyboard exists and before any clip is made. In the long-film skill
this is right after Phase 3's pictures run. For a short film, run the storyboard first (`stages="storyboard"`), or
the pictures before the clips.

```bash
python -m paperwing.store --studio $STUDIO pull <ref> /tmp/<name>/sb --no-media
python3 -I $M/fidelity.py /tmp/<name>/sb paperwing/runs/<name>_long_<lang>.txt \
  --protect "<a line that must survive>" ... --lines /tmp/<name>/fixes.json
python3 -I $L/audit_storyboard.py /tmp/<name>/sb --full      # every beat's line, picture and motion together
```

fidelity.py shows where to look. It prints:

- each beat beside its stretch of the manuscript, with `!!` where the wording changed most;
- what the Director dropped and what it added;
- how much of the first and last paragraph and of each `--protect` text kept its words.

Then read the storyboard's lines in order, as the audience will hear them, and check five things:

1. **The spirit and the ending's turn.** Do the last beats still answer the opening, and is the meaning still
   there? It need not be in the manuscript's words. Kuafu's film ends on 人们总会想起那位追过太阳的勇敢巨人: the
   sunset, the memory and the courage survived.
2. **The facts.** Is every fact on step 2's list still told? 后土 was dropped from Kuafu.
3. **Plants and payoffs.** Does every payoff in the plants table still have its plant, and the other way round?
4. **Contradictions.** Does any added phrase contradict a later beat? Kuafu's had 一刻也不肯停下, two beats before
   he rests.
5. **Ornament and pictures.** Has added padding weakened a line the owner or the reader called strong? Has an added
   simile asked to be drawn (像云霞落满山野)?

Fix only what fails these checks. For each such beat, write a concise line in the manuscript's voice, sized for the
beat. Say only what the picture can't show; the manuscript, written to be read, would be too wordy word for word
(`voice.md` section 11). fidelity.py's `--lines` gives the manuscript's stretch as a starting point to trim, with the
translation left `null`. Often the best line keeps the Director's shape and puts back the one thing it lost. Then:

- **Write each translation** from your translation file. The dry run refuses a `null` translation, so nothing
  unfinished goes out.
- **A line too long for one beat** (over ~11 s; fidelity.py marks such stretches `~N s`): trim it, or move part of
  it to the neighbouring beat. If a beat's picture no longer fits its new line, give it a `"visual"` override too.
- **Put the lines in the film's fix manifest** as `"lines"` (`{"<beat>": [narration, translation]}`; the long-film
  skill's Phase 2 has the manifest). Dry-run, run, and read the new storyboard once more.

Lines changed now cost almost nothing: there are no clips yet. But any changed line makes Paperwing record the
whole narration again (one One-Take for the film), so every name is read afresh. Check the names by ear or pitch
after the last change (the `paperwing-voice-fix` skill).

If you're unsure whether a change lost something, put the two versions side by side for the owner and let them
decide.

## 11. Keep what matters: in later rounds

A line written later, to lengthen the film or fix a beat, must pass the same five checks. Write it in the
manuscript's voice: Kuafu's 一刻也不肯停下 came from a lengthened line in a later round. Run fidelity.py and read the
lines again after any round that changes them.

## 12. A dub: the finished film in its other language

A dub records the other language's narration over the finished picture (a `"film"` manifest's `"dub"`;
ARCHITECTURE.md, "Audio locales"). Left to itself, it reads the captions aloud. Those were written to be read, so they
run long and some of them run past their clips. Write the dub's own lines instead, as narration, one per beat. This
is how Kuafu's English (`paperwing/runs/kuafu_long_zh.en_narration.txt`, `pw_kuafu_dub_en.json`) was made.

- **Fit each line to its clip.** In a dub each scene lasts its slice of the new take, so a line that runs longer than
  its clip makes the film hold the clip's last frame. Pull the film and print each beat's cap, with its line and
  caption:

  ```bash
  python -m paperwing.store --studio $STUDIO pull films/pw_<name>@N /tmp/<name>/film --no-media
  python3 -I $M/dubfit.py /tmp/<name>/film --caps --locale en
  ```

- **Write for the ear, in the same order as section 4.** Start from the spirit sentence and the ending. Keep each
  beat's picture and its turn, but not the caption's every clause. Leave out the Director's padding similes.
- **Fix the film's own faults where the dub can.** A dub is a cheap moment to fix lines that the story judge or the
  section 10 check flagged in the original. Kuafu's English left out "never stopping", two beats before he rests.
- **Watch for names that sound like words.** An English voice reads 邓林 "Deng" as "dung", so Kuafu's English leaves
  the forest unnamed (its caption keeps 邓林). Give the rest of the names in the dub's `"pronunciation"`, such as
  `Kuafu = KWAH-foo`.
- **Check the whole set.** Put the lines in the manifest's dub entry (`"lines": {"1": "..."}`) and run
  `dubfit.py /tmp/<name>/film <manifest>`. Every line should fit: the script exits 1 when one doesn't. Its pace
  figures are averages, and a line can run about a second over them, so leave the 0.8 s margin. Then run the
  independent reading (section 6) on the lines, each with its caption and its cap, and give the owner both texts
  side by side (section 8).
- **A film in that language alone** (for a platform whose audience reads only it, such as RedNote): give the dub
  entry `"captions": "zh"` (or `"en"`), and its `master_<locale>` film shows only the dub's lines and that language's
  title. The film's own film keeps its bilingual captions.
- **After the run.** The run's log names any beat whose dub outlasts its clip. Check those beats and the names by ear
  (the `paperwing-voice-fix` skill). The long-film skill's `gaps.py` measures the cuts.
- **A line that still outruns its clip.** Every recording of the whole dub is a new draw of every line's pace, and
  quoted dialogue runs slowest, with a pause at every quote (most of the seven Mandarin dubs' last overruns were
  dialogue lines). So trim and record again only while many lines run over (the seven dubs took two or three
  recordings, about $0.25 each, to bring their overruns down to one or none). For the last one or two, shorten the
  line (fewer quote breaks count more than fewer characters) and give it `"voice_takes"` in the dub entry (`{"26":
  5}`, ~$0.02 a take): only that line is recorded, alone, and the take that fits its clip goes into the dub's chapter,
  never the whole dub again (ARCHITECTURE.md, Deviations). Then check that take by ear or pitch, and choose another
  with `"use_voice_take"` (free) if it misreads a word.

## Gotchas

- **A fresh rebuild researches the story again** (search grounding) and can bring back what we changed on purpose.
  Red Riding Hood's rebuild brought back Grimm's velvet cap and wine. If the change was a deliberate choice (milk
  for a children's film), put it back with `"lines"`.
- **The research notes are a check to read, not a guarantee.** The site's "Google Search Grounding Notes" are one
  search call made on the finished manuscript (`_ground_story`). The Director is told to follow them for looks only, so
  nothing takes an invention out of the plot. Kuafu's notes listed the suffering tribe, the vow to keep the light, the
  nine days and nights, the hug and the peaches for travellers as not in the old books, and all of them are in the
  film. After every storyboard, read the notes' list of inaccuracies and additions against `docs/stories/<name>.md`:
  each item is either already marked ours there, or fixed before the pictures.
- **Changing lines after the clips exist** remakes those beats' clips, at about $0.75 each, and records the whole
  narration again. That re-reads every name and redoes any voice-fix takes. Fix lines before the clips.
- **The story judge sees the film only after everything is paid for.** It caught Kuafu's dropped 后土 and the
  contradiction, but only in a review of the finished clips. The storyboard check finds the same things for free.
- **Don't let the reader rewrite the story.** It proposes, and you decide in the manuscript's voice. Keep its
  "strongest passages" untouched.
- **Short films are rewritten most.** On the ~200-character Kuafu and Jingwei texts, the Director's 6–7 beats held
  nearly as many characters as the text, yet kept only 27–32 % of its words. With so few beats, one lost fact or
  turn is a large share of the film: check them just as carefully.

## Checklist

- [ ] Free to use; sources read whole; kept facts listed; no event or ending changed from the book; differences from the
      popular version listed for the owner
- [ ] Cultural core researched and saved with its sources; the finished draft held against it, facet by facet
- [ ] Spirit sentence, ending, register and plants table written before drafting
- [ ] Draft: ending first; ear, plain words, restraint; camera rules; length measured
- [ ] Hinge test, plants table and adjective pass done
- [ ] The story file: facts quoted, characters and places, every line traced or marked ours; `facts.py` clean
- [ ] Fact-check by a separate agent; nothing left that changes the story, nothing unsupported left unmarked
- [ ] Independent reading: all dimensions 4 or more, spirit sentences match
- [ ] Caption translation written with the same care
- [ ] The owner has read both texts and said yes
- [ ] Saved, stories.md row with the scores, committed
- [ ] After the storyboard: fidelity.py and a read-through; spirit and ending, facts, plants, no contradictions,
      no harmful ornament; failing beats fixed with `lines` and your translations
- [ ] Later rounds: new lines pass the same checks; names checked by ear
- [ ] A dub: lines written for the ear to each beat's cap (`dubfit.py`), read independently, read by the owner
