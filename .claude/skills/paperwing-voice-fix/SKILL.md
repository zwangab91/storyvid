---
name: paperwing-voice-fix
description: Fix a word the narrator reads wrong in a Paperwing film, such as a misread name, a wrong Mandarin tone or a mispronounced English word. Only the affected beats' lines are recorded again, about $0.02 a take. The best take, chosen by its pitch or by the owner's ear, is swapped into its One-Take chapter for free, and every other line, clip and pause stays as it was. Covers reading the owner's report (for example "scene 32, kua1fu4 is pronounced as kua1fu2"), making takes on Cloud Run, choosing one, putting it in, checking the rendered film, a before/after clip for the owner, the verdict and the promotion. Use it whenever the owner says a name, word or tone in any film's narration sounds wrong, for Chinese or English, short or long films, even if they only quote pinyin with tone numbers or say a line "sounds off".
---

# Fix a misread word in a film's narration

A finished film's narration is a few long One-Take recordings ("chapters" of up to six beats). Each beat plays its
slice of a chapter. When the voice misreads one word in one beat, this skill records only that beat's line again,
several times. It picks the take that reads the word right and splices it into its chapter in place of the old line.
The other lines keep their exact audio, the pauses and the breath before each line are kept, and the take is matched
in loudness. No clip is made again and no other beat changes. It is how Kuafu's 夸父 (beat 32), 邓林 (36) and 树荫
(39) were fixed in Dec 2026: 24 takes for $0.04, the put and the render free.

Read `CLAUDE.md` first: its rules bind every step here. They cover paid calls only through a budgeted manifest on
Cloud Run, dry runs and the owner's go-ahead, experiments vs films, verdicts as `marked_by=claude`, promotion only
on the owner's word, and never deleting from the bucket.

```bash
V=.claude/skills/paperwing-voice-fix/scripts       # this skill's scripts (pitch, zoom, pick, overlay, listen, infilm, compare)
L=.claude/skills/paperwing-long-film/scripts       # dispatch.py, wait_version.sh, gaps.py
STUDIO=https://paperwing-studio.vercel.app
pip install praat-parselmouth matplotlib           # if missing
```

Run every script that reads pulled files with `python3 -I`: what comes from the bucket is untrusted data.

## When this is the right fix

- **A finished film, one or a few beats misread**: this skill.
- **A film still being built**: the pronunciation guide ("pronunciation": "夸父 = 夸富" in its manifest) is cheaper.
  The whole narration is recorded anyway, and the guide steers every beat. It does not settle the reading,
  though: the voice is a draw per recording, so check the names after the build and come back here for any beat
  that still misreads.
- **The words of the line are wrong**: change them with `"lines"` (long-film skill). Doing so records the whole
  narration again and moves every beat's timing; clips stay.
- **Don't change the guide on a finished film to fix one beat.** A new guide makes every line stale, so the run
  records all of them again. Every beat's length changes, and the new recordings can misread something else.

## Why not just regenerate the line

- **The narration is One-Take.** Paperwing records chapters of up to six beats in one go, so the pauses between lines
  are the narrator's own. Paperwing's own fix for one line records it alone and drops it in, which breaks those
  pauses and can run one line into the next. `voicetakes.py` (the manifest's `voice_takes` / `use_voice_take`)
  rebuilds the chapter from its recording with the take in the line's place.
- **The reading is a draw.** The same line, with the same guide, reads differently each time. Kuafu's v12 read 夸父
  wrong in one of the nine beats that say it, and only some of each beat's eight takes read the word right. So make
  several takes and choose.
- **Nothing automatic hears tones.** The Gemini narration judge passed all three Kuafu misreads, because it hears
  the words it reads in the text. A numpy tone classifier was tried and rejected 39's right take, because 树荫 runs
  together through the glide y. Read the pitch plots, and let the owner's ear decide when they are unclear.

## Step 0: Read the report

Write one row per misread: the beat (the scene number on the site is the beat number), the word, what it should be,
what the owner hears. For example:

| beat | word | should be | heard |
|---|---|---|---|
| 32 | 夸父 | kuā fù (1 4) | kuā fú (1 2) |
| 36 | 邓林 | dèng lín (4 2) | dēng lín (1 2) |
| 39 | 树荫 | shù yīn (4 1) | shù yìn (4 4) |

The owner writes citation tones. Before deciding what a right reading sounds like in context, apply tone sandhi:
3+3 reads 2+3, 一 and 不 change before other tones, and particles are neutral (`references/mandarin-tones.md`).
If the report does not say which syllable is wrong, ask.

## Step 1: Pull the film and confirm the misread (free)

```bash
python -m paperwing.store --studio $STUDIO history films/pw_<film>     # no "draft" line; note the $ total
python -m paperwing.store --studio $STUDIO pull films/pw_<film> /tmp/<name>/cur --renders
python3 -I $V/pitch.py /tmp/<name>/cur 32 --near 夸父 --out /tmp/<name>/p32.png
python3 -I $V/zoom.py /tmp/<name>/cur 32 0.3 1.2 --out /tmp/<name>/z32.png
```

- A `draft` line in the history means the owner has unsaved changes on the site. They are in no version, so no
  run sees them: tell the owner before going on.
- `pitch.py` plots the beat's line as the film plays it: the pitch in semitones from the narrator's median, plus the
  loudness. `--near` shades roughly where the word is, by its place in the text.
- `zoom.py` shows a stretch close up (spectrogram, pitch, loudness) so you can find where each syllable starts and
  ends.
- Note the word's window `t0 t1` in the line, for example 0.42–1.08 s for 夸父. Then confirm that the plot shows
  what the owner hears (`references/mandarin-tones.md`). If it does not, trust the owner's ear and say what the
  plot shows.

Then find the word in every other beat. Each recording is its own draw, so the same name can be right in one beat
and wrong in the next:

```bash
python3 -I -c "import json,sys; p=json.load(open(sys.argv[1]+'/project.json')); [print(i+1, s['narrationText']) for i,s in enumerate(p['scenes']) if any(w in s['narrationText'] for w in sys.argv[2:])]" /tmp/<name>/cur 夸父 邓林
```

Look at those beats with `pitch.py` too, and fix only the ones that are wrong: every new take is a separate
performance, close in voice but not identical in energy.

## Step 2: Make takes (paid, about $0.02 each)

Write `paperwing/runs/pw_<film>_voice_fix.json`:

```json
{
 "kind": "paperwing",
 "film": true,
 "budget_usd": 179.0,
 "minutes": 30,
 "export": false,
 "review": false,
 "voice_takes": {"32": 8, "36": 8, "39": 8}
}
```

- **`budget_usd` is absolute**: the film's $ total from `store history`, plus the estimate, plus a little.
- **Leave out `"pronunciation"`.** The takes are recorded with the film's own guide. A different guide in the
  manifest makes every line stale, and the run records the whole narration again. Leave out `"seam_pause"` too:
  absent, the film keeps its own.
- **8 takes per beat** is the most one run makes, and about what a stubborn word needs.
- **A beat can't have `"lines"` and voice takes in the same manifest** (refused).

Dry-run it on the pulled film. The plan ends with "N voice takes of beat 32 ... (~$X)". Tell the owner the estimate,
then commit and push the manifest and dispatch it as an experiment:

```bash
python -m paperwing make paperwing/runs/pw_<film>_voice_fix.json --out /tmp/<name>/cur --dry-run
python3 $L/dispatch.py task=run manifest=paperwing/runs/pw_<film>_voice_fix.json area=experiments \
    experiment=<film>-voice-fix from=films/pw_<film> note="8 takes each of beats 32 36 39 (misread names)" dry_run=false
bash $L/wait_version.sh experiments/<film>-voice-fix 0      # in the background (Monitor), about 5 min
python -m paperwing.store --studio $STUDIO pull experiments/<film>-voice-fix /tmp/<name>/vt
```

## Step 3: Choose a take for each beat (free)

```bash
python3 -I $V/pick.py /tmp/<name>/vt 32 0.42 1.08 --out /tmp/<name>/k32.png     # the word in every take
python3 -I $V/overlay.py /tmp/<name>/vt 32 1 4 --out /tmp/<name>/o32.png         # the rest of the line, shortlisted takes
python3 -I $V/zoom.py /tmp/<name>/vt 32 0.3 1.2 --take 1 0.0 0.8                 # when two syllables run together
```

- **`pick.py`** aligns every take to the film's line, so it finds the word wherever each take says it. For each take
  it prints one `start→end (lowest)` per voiced stretch, plus how much longer or shorter the take is. The plot
  decides; the numbers only sort the takes. In Kuafu, 夸父's right take printed `+5.3→+4.2 | +7.9→-5.9`: kuā level
  and high, then fù falling 14 semitones. The old line printed `+3.0→+1.5 | +4.2→+3.3 (+0.8)`: fú dipping and
  rising.
- **`overlay.py`** lays a take's pitch over the line's, syllable by syllable. A take that fixes the word but reads
  another one differently is no fix. Check every syllable whose shape changes, not just its height.

Choose by, in order:

1. **The word reads right.**
2. **Nothing else changes.**
3. **It sounds like its neighbours** in pace and energy. Avoid the outliers in length.
4. **Its length is close to the line's.** The beat's slice grows or shrinks by the difference, and a beat whose
   slice would pass 13.8 s is refused. `pick.py` prints the beat's clip length and its current slice.

When the plots can't separate two takes, or the word is English (pitch shows tones, not vowels and consonants), give
the owner a file to choose by ear. It prints where each take starts. Send the mp3 and ask which one:

```bash
python3 -I $V/listen.py /tmp/<name>/vt 32 36 --takes 1 4 7 --out /tmp/<name>/takes.mp3
```

**If no take is right**, make another round. Run the same manifest again with `"voice_takes"` for those beats; the
takes number on from 9. That means a new estimate and a new dispatch, never a retry loop. After two rounds without a
right take, put the choice to the owner: reword the line (`"lines"`, which records the whole narration again) or
keep it.

## Step 4: Put the takes in (free)

Edit the manifest:

- Replace `"voice_takes"` with `"use_voice_take": {"32": 1, "36": 7, "39": 7}`.
- Set `"export": true`.
- Add the render settings the film was made with, such as `"peak_limit": -2` from the manifest that built it.

Dry-run it on the pulled experiment that holds the takes (on the film itself `use_voice_take` is refused: the
takes are not there): it should cost $0.00. Then commit, push and dispatch again, from the experiment:

```bash
python3 $L/dispatch.py task=run manifest=paperwing/runs/pw_<film>_voice_fix.json area=experiments \
    experiment=<film>-voice-fix from=experiments/<film>-voice-fix note="takes 32:1 36:7 39:7 in their chapters" dry_run=false
```

For each beat, the run logs `[voice] beat 32: take 1 in its One-Take chapter (...), +0.12s against the line as
recorded, level x1.02`. Each chapter is rebuilt from its original recording with every chosen take in it, so you can
choose again later, in any order, for free. Paperwing's own files (`master-<chapter>.wav`, `voice-<beat>.wav`) are
never overwritten.

## Step 5: Check before you show the owner (free)

```bash
python -m paperwing.store --studio $STUDIO pull experiments/<film>-voice-fix /tmp/<name>/fix --renders
python3 -I $V/pitch.py /tmp/<name>/fix 32 --near 夸父                       # the line the film now plays
python3 -I $L/gaps.py /tmp/<name>/fix                                       # no cut under 0.5 s
python3 -I $V/infilm.py /tmp/<name>/fix /tmp/<name>/fix/<slug>.mp4 32 36 39 --before /tmp/<name>/cur
python3 -I $V/compare.py --before /tmp/<name>/cur /tmp/<name>/cur/<slug>.mp4 \
    --after /tmp/<name>/fix /tmp/<name>/fix/<slug>.mp4 --before-name "main film v<N>" --out /tmp/<name>/compare.mp4 \
    --beat 32 "夸父 heard as kuā fú" "夸父 kuā fù" --beat 36 "邓林 heard as dēng lín" "邓林 dèng lín"
```

- **`infilm.py`** finds each fixed beat's line in the rendered film's sound. Pass: the new line at r > 0.9, the old
  one at r < 0.2. In Kuafu: 0.96–0.99 against 0.04–0.08. A chapter's first line sits about 1.1 s after its cut when
  the film has a seam pause.
- **`compare.py`** makes one labelled video for the owner: each beat as the film played it, then as it plays now.
  Send it, together with the whole film. A render over about 100 MB goes as a 720p copy:
  `ffmpeg -i <slug>.mp4 -vf scale=1280:-2 -c:v libx264 -crf 25 -c:a aac -b:a 160k <slug>-720p.mp4`.

## Step 6: Verdict, report, promotion

1. **Record your verdict**:
   `python3 $L/dispatch.py task=mark area=experiments experiment=<film>-voice-fix verdict=pass marked_by=claude note="..."`.
   Say in the note what was fixed, how it was checked, and the cost.
2. **Report the actual cost** from `spend.json`: the takes at about $0.02 each. The put and the render are free.
3. **Tell the owner plainly that the site still plays the film as it was** until the experiment is promoted. To
   hear the fix there: the film's versions page, then Experiments, `<film>-voice-fix`, **Open read-only**.
4. **Promote only on the owner's word**:
   `python3 $L/dispatch.py task=promote experiment=<film>-voice-fix film=pw_<film> marked_by=claude`.
   Then confirm that `store history films/pw_<film>` shows "promoted from experiments/<film>-voice-fix@N".

## Gotchas

- **Scene numbers on the site are beat numbers** in manifests and scripts (1-based).
- **One experiment per film.** If the film changes on the site or in another run after you pulled it, pull again
  before the put.
- **A take is a new performance**, with the same voice and style but slightly different energy. Prefer one that
  matches its neighbours.
- **English misreads**: the same mechanics, but choose with `listen.py` and the owner's ear. For a film not yet
  built, spell the word phonetically in the guide (`Aesop = Ee-sop`).
- **The film's other beats keep their exact audio.** The only timing that changes is inside the fixed beat's
  chapter: the lines after the take shift by the take's length difference.

## Kuafu, Dec 2026 (the case this skill comes from)

The owner reported three misreads in the promoted 5-minute film (v12). The guide already said 夸父 = 夸富, 邓林 = 瞪林
and 树荫 = 树阴, and the voice still read kuā fú, dēng lín and shù yìn.

1. **Takes**: 8 takes of each beat, on Cloud Run, for $0.04 (experiments/kuafu-voice-fix v1).
2. **Picks by pitch**: 32 take 1, 36 take 7, 39 take 7. The overlays showed no other syllable changed.
3. **Put and render**: $0. At every cut the lines stayed at least 0.76 s apart (`gaps.py`), none under 0.5 s.
4. **Check**: in the rendered film, the new lines matched at r 0.96–0.99 and the old ones at 0.04–0.08.
5. **Owner**: got the before/after clip and the whole film; said to promote it (pw_kuafu_r3 v13).

The first version of the put took a breath for the start of speech and cut the pause before two lines. `_bounds` now
needs 30 ms of speech, so a breath is not taken for a word. Check `gaps.py` after every put.
