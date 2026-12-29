---
name: paperwing-long-film
description: Make a studio-grade, ~5-minute Paperwing picture-book film from a public-domain story, end to end. Covers writing the manuscript from the original sources, the build (storyboard, cast sheets, keyframes, Omni clips, narration, music), review-driven rounds of retakes and re-direction, cut fixes, and the final verdict. It is the process that took Kuafu (夸父逐日) from a 2.6-minute short to a 5:17 film that the judge scored 4/5 on every dimension. Use it whenever the owner asks for a new long film, a longer or better version of an existing film, "do what we did for Kuafu" for another story, producing several films in a batch, raising any Paperwing film to studio grade, or fixing what the owner found when they watched a finished film (fix rounds, docs/films/ ledgers), even if they don't say "skill" or "5 minutes".
---

# A public-domain story → a studio-grade 5-minute Paperwing film

This is the workflow that turned `films/pw_kuafu_r3` (2.6 min, 7/19 clips passing) into `experiments/kuafu-long`
v26 (5:17, film judge 4/5 on all eight dimensions, no major issue) for $143.76. It is written so the next film needs
fewer rounds and less money. The full Kuafu history is in `references/kuafu-case-study.md`.

Read `CLAUDE.md` first: its rules bind every step here. They cover paid calls only through a budgeted manifest on
Cloud Run, dry runs and the owner's go-ahead, experiments vs films, verdicts as `marked_by=claude`, promotion only on
the owner's word, never deleting from the bucket, public-domain stories only, Omni's default clip request, and keeping
Eric Carle's name out of anything public.

## Cost control (the owner's rules, 2026-12-29)

They come before anything below that says otherwise. Why: the first 14 films averaged $134, 85 % of what they cost up
to their inspection went to Omni clips ($0.66 each; a picture is $0.055), and half of the $134 went to the judge-led
rounds between the first full cut ($35) and the inspection ($28 more).

1. **No clip before the owner has approved the character sheets, the storyboard and every keyframe**, in writing, for
   that film. The pictures run (Phase 3) has no `videos` stage and a `budget_usd` that cannot pay for the clips. Show
   the owner each beat's line, picture and planned motion together; redraw until they say yes. Before showing them, ask
   of each keyframe: is this the moment **before** the action, and does it agree with the line? (美猴王 v6: the egg drawn
   already open, the beams already out of his forehead, a pool in the dry cave, raindrops that then hung still.)
2. **Every frame of the first full cut is watched** (`references/inspection.md`), and its list decides the fix round.
   The film judge's score steers nothing; the pair judge (`review=pairs`) helps choose between two takes.
3. **Known fixes go into the first prompts** (`references/directing.md`), and size, age and culture are settled in
   gate 1.
4. **Three trials a scene.** A trial is one paid clip of the scene, the first included. An edit of its clip
   (`"edit_clips"`) costs as much and counts too: for taking out something that should not be there, not for motion. A
   slip that looks like chance: one more take. The same fault again: change the prompt or the keyframe, never send the
   same words. After the third, stop paying for that scene and pivot: another shot, the action split or simplified, or
   the best take so far. A fourth clip needs the owner's yes.
5. **Hard caps: $80 a new film, $130 for each 大闹天宫 part** (approved 2026-12-29). Every paid call for the film counts:
   voice, pictures, clips, edits, music, reviews, and experiments that were not kept (a side branch's spending is not
   in the main line's `spend.json`: add it). No manifest's `budget_usd` goes above what the cap leaves. At the cap,
   stop, show the owner what is left to fix, and ask; only the owner raises it.

## The phases

| Phase | What | Typical cost | Output |
|---|---|---|---|
| 0 Brief | story, language, length, budget, ids | free | a plan the owner agreed to |
| 1 Manuscript | sources → our retelling, ~360–380 s read aloud | free | `paperwing/runs/<name>_long_<lang>.txt`, a stories.md row |
| 2 Manifests | build + fix manifests, dry runs | free | the estimate the owner approves |
| 3 Pictures | storyboard, sheets, keyframes, voice, music; audit; overrides | ~$2–5 | a storyboard that follows the directing rules |
| 4 Clips | every clip, render, review | ~$25–45 | the first watchable film |
| 5 Rounds | triage → fix → retake → compare, repeated | ~$3–15 a round | clips that hold up |
| 6 Cut | joins between beats, repetition, sound, length | ~$1–3 | a film that flows |
| 7 Finish | best takes, final render, verdict, report | ~$0.20 | a version with a verdict |

All commands run from the repo root. The scripts are in `.claude/skills/paperwing-long-film/scripts/` (`$S` below).
Run the ones that read pulled files with `python3 -I`.

```bash
S=.claude/skills/paperwing-long-film/scripts
STUDIO=https://paperwing-studio.vercel.app
```

## Phase 0: The brief

Settle these before writing anything:

1. **The story**, and that it is free to use (CLAUDE.md). For a batch, list them all now.
2. **Language**: Chinese myths in `zh`, European tales in `en` (captions carry the translation either way).
3. **Length**: 5:00–5:30 by default. The review's target is 5–10 min, and the storyboard tops out at 60 beats
   (about 7 minutes).
4. **Budget ceiling** for the whole film: the hard cap in Cost control, unless the owner names another for this film.
   In Phase 2, show the dry-run estimate and what the cap then leaves for fix rounds, and wait for a yes before
   anything paid.
5. **Ids**: a short lowercase `<name>` with underscores (e.g. `ugly_duckling`); the film `pw_<name>`; the iteration
   experiment `<name>-long` with hyphens (`ugly-duckling-long`, as `kuafu-long`).
6. **Existing film?** `python -m paperwing.store --studio $STUDIO exists films/pw_<name>` prints its latest version
   (exit 1: none). If the film exists, use Path A below; if not, Path B. For an existing film, `history` shows whether
   it has a `draft`: unsaved changes on the site, which no run sees; tell the owner before iterating.

## Phase 1: The manuscript

Follow the `paperwing-manuscript` skill (`/paperwing-manuscript`). The manuscript decides the film's quality more
than any later round. In short:

1. Read the oldest public-domain sources whole and list the facts the film keeps.
2. Before drafting, write down three things: the spirit sentence, the ending (its last picture and line, and what
   it turns), and the register for this kind of story. A myth, a fable and a Grimm tale each have their own voice.
3. Decide what is ours, and give it a shape: the world and the want, the decision, the journey through distinct
   places, the climax, the cost, the transformation and the coda, with plants for the ending. Kuafu's 18 paragraphs
   became 42 beats.
4. Draft the ending first. Write for the ear (pairs, refrains, breath-sized sentences), in plain words, and for the
   camera: one picture and one action per sentence, no figures of speech, no thought bubbles, nothing that
   vanishes, and one hero prop with a free hand to hold it.
5. Measure with `python3 -I $S/storylen.py paperwing/runs/<name>_long_<lang>.txt`. Aim at 360–380 s (about 1,150
   Chinese characters or 800 English words).
6. Get an independent reading: a fresh subagent with the skill's rubric. Revise until every dimension is 4 or more.
   On Kuafu it found, for free, the picture problems that later cost paid retakes.
7. Write the caption translation with the same care.
8. List the names, with "A = B" pronunciation entries for the ones that matter (`夸父 = 夸富`). A plain hint like
   `禺谷 (Yú Gǔ)` may be ignored by the voice. If no name needs a guide (many English tales), leave
   `"pronunciation"` out.
9. Show the owner both texts and wait for their yes. Save them, add the stories.md row, and commit.

## Phase 2: Manifests and the estimate

Two manifests in `paperwing/runs/`.

**The build manifest** makes the storyboard and everything after it.

Path A, a film that already exists (`films/pw_<name>`); the run is an experiment, so the film stays untouched:

```json
{"kind": "paperwing", "film": true, "story": "<name>_long_<lang>.txt", "mode": "fresh-rebuild", "beats": "story",
 "image_model": "gemini-nano-banana-3", "pronunciation": "<entries>", "house_look": "<chinese|european|people>",
 "budget_usd": <the film's spend.json total + this run's cap>, "minutes": 130,
 "export": true, "review": true, "parallel": 4, "seam_pause": true}
```

Path B, a new story: the manifest's file name becomes the film id, so `pw_<name>.json` makes `films/pw_<name>`.
`nativeTitle` is the title in the other caption language: an English film gets its Chinese title (丑小鸭), as
`pw_tortoise_r3.json` does. `budget_usd`: the full build's estimate plus about 10 %; it also caps the pictures-only
run, which spends far less, and lets the proven fallback (one full build) run without editing it:

```json
{"kind": "paperwing",
 "custom": {"title": "<English title>", "nativeTitle": "<native title>", "language": "<zh|en>", "source": "<name>_long_<lang>.txt"},
 "beats": "story", "image_model": "gemini-nano-banana-3", "pronunciation": "<entries>",
 "house_look": "<chinese|european|people>",
 "budget_usd": <this run's cap>, "minutes": 150, "export": true, "review": true, "parallel": 4, "seam_pause": true}
```

`house_look` draws the film's people in the Paperwing house look (the owner's brand decision of 2026-12-13): round,
simple picture-book faces with warm cheeks, adults with real proportions, and the dress of the story's folk
(`paperwing/house_look.toml`). Every new film sets it: `"chinese"` for Chinese myths, fables and stories set in China;
`"european"` for Grimm, Andersen, Perrault and English tales set in Europe; `"people"` otherwise (Aesop's or Kipling's
animals with the odd human). It is saved with the film, so the fix manifest need not repeat it. On Path A the rebuild
draws every picture again, so the long version takes it; the film's older versions keep their look.

**The fix manifest** `pw_<name>_long_fix.json` continues the film without a new storyboard. Every round edits it,
and every run applies all of it again, so it holds the film's whole direction:

```json
{"kind": "paperwing", "film": true, "story": "<name>_long_<lang>.txt", "image_model": "gemini-nano-banana-3",
 "pronunciation": "<entries>", "budget_usd": <lineage total + this round's cap>, "minutes": 90,
 "export": true, "review": true, "parallel": 4, "peak_limit": -2, "seam_pause": true}
```

Add `"lines"`, `"motion"` and `"visual"` (maps from beat number to text; `lines` to `[narration, translation]`) when
each gets its first entry: an empty map is refused. Set `budget_usd` the first time you use it, from the version's
`spend.json` (`jq .total_usd`). It can only be dry-run on a pulled version (Phase 4); before that, its folder has
no film.

`budget_usd` is absolute: the lineage's `spend.json` total plus what this run may spend. Raise it each round by that
round's cap, so a round that goes wrong stops at its own cap. `peak_limit: -2` keeps the true peak under -1 dBFS
(Kuafu's build peaked at -0.4; a louder film's limit goes lower on its own until the encoded film is under -1). `seam_pause: true` gives every scene change the narrator's own pause: without it,
where one One-Take chapter (about five beats) meets the next, the next line starts about 0.1 s after the last one
ends (Kuafu had eight such seams until it was added; it is free and saved with the film).

**Dry runs** are free and make no calls:

```bash
PICS="storyboard voices sheets keyframes music"
# Path A: the film's records, then the pictures-only plan (as Phase 3 dispatches it: no review) and the full build's
python -m paperwing.store --studio $STUDIO pull films/pw_<name> /tmp/pw_<name> --no-media
PAPERWING_STAGES="$PICS" PAPERWING_REVIEW=off python -m paperwing make paperwing/runs/pw_<name>_long.json --out /tmp/pw_<name> --dry-run
python -m paperwing make paperwing/runs/pw_<name>_long.json --out /tmp/pw_<name> --dry-run
# Path B: the same two, on an empty folder
PAPERWING_STAGES="$PICS" PAPERWING_REVIEW=off python -m paperwing make paperwing/runs/pw_<name>.json --out /tmp/pw_<name>_new --dry-run
python -m paperwing make paperwing/runs/pw_<name>.json --out /tmp/pw_<name>_new --dry-run
```

Measured (pictures only / everything with the review): Kuafu, 43 beats, $3.65 / $40.05 (the build actually cost
$30.22); The Ugly Duckling, 47 beats, $3.90 / $43.53; Red Riding Hood, 24 beats, $2.17 / $22.45. Tell the owner the estimate, your proposed ceiling for the whole film, and
the plan, then wait for the go-ahead. Commit and push the manuscript and manifests.

## Phase 3: Pictures first

Kuafu paid for 42 clips of a storyboard that broke the directing rules in about 20 beats, and spent two rounds
undoing that. Draw everything except the clips first, fix the storyboard, then animate. This path follows from
Kuafu's lessons but has not been run end to end yet; the proven fallback is one full build (Phase 4 with no
`stages`), followed by the audit and overrides as Round 1.

1. **Dispatch the pictures** (`dispatch.py` waits for the push, then checks the run is on your commit):
   ```bash
   # Path A
   python3 $S/dispatch.py task=run manifest=paperwing/runs/pw_<name>_long.json area=experiments \
     experiment=<name>-long from=films/pw_<name> stages="storyboard voices sheets keyframes music" review=off \
     note="<Name> at ~5 min: storyboard, sheets, keyframes, narration and music of <file> (no clips yet)" dry_run=false
   # Path B (the film's first version)
   python3 $S/dispatch.py task=run manifest=paperwing/runs/pw_<name>.json from=new \
     stages="storyboard voices sheets keyframes music" review=off note="..." dry_run=false
   ```
   Then wait in the background (Monitor) with `bash $S/wait_version.sh experiments/<name>-long 0` (Path B:
   `films/pw_<name> 0`). If the run stops on its budget or minutes, don't dispatch the build manifest again: a
   `"film"` manifest with `"mode": "fresh-rebuild"` rebuilds from scratch on every run, storyboard included. Carry on
   with the fix manifest (smart-complete), the same `stages` and `from=experiments/<name>-long`.
2. **Pull it with media**: `python -m paperwing.store --studio $STUDIO pull <ref> /tmp/<name>/1`.
3. **Read the storyboard**: `python3 -I $S/audit_storyboard.py /tmp/<name>/1 --full`. Check that it tells the whole
   manuscript in order, that the lines are complete sentences, that each beat has one action, and that the beat count
   is near the estimate. On Kuafu's v1 storyboard the audit flags 23 beats, and 19 of those failed their first clip.
4. **Look at the pictures**: `python3 -I $S/film_grid.py /tmp/<name>/1 /tmp/<name>/grid1.png` (keyframes, since there
   are no clips yet) and the cast (`python3 -I $S/castsheet.py /tmp/<name>/1 /tmp/<name>/cast.jpg`); Read the
   images. First judge every design as a viewer from the story's own culture would (`references/inspection.md`,
   dimension 1): 女娲's 共工 came out as a Japanese anime hero in a Chinese myth and nobody looked (Dec 15). Look for groups drawn as
   copies, a prop that changes hands or vanishes between neighbouring keyframes, mid-action poses, five similar
   framings in a row, details the narration names but the picture lacks, and an off-model hero. Check the people:
   drawn in the house look (round, simple faces with warm cheeks, adults with adult proportions, not baby-faced; the
   folk's dress, never modern), and every person in a group different in age, height, build, face, hair and colours.
   A sheet or keyframe that misses it gets a `visual` (keyframe) or `recast` (sheet) that says what is wrong.
5. **Read the pictures as the story.** Every check in step 4 compares a picture with its own prompt, and the prompts
   can be wrong. 女娲's cast sheet of "earth people" included elders, so grey-haired grandmothers stood among the
   first people she had just made, who call her 妈妈. Every check passed them, and so did 后羿 drawn twice the
   villagers' height, though he is a man, not a giant (Dec 15; the owner caught both). Before any clip:
   - Read the manuscript and write a ledger of who exists at each stage of the story: their ages and generations,
     their sizes relative to one another, the counts that matter (suns, sisters, children), and each one's state and
     belongings as the story changes them (a nose that grows, a house that grows and shrinks). Note the place, the
     time and the season of each stage.
   - Then run `python3 -I $S/storysheet.py /tmp/<name>/1 /tmp/<name>/story` (each beat's line beside its pictures,
     in story order) and ask of every beat: given what the story has told us so far, can this picture exist now?
   - Check every sheet and keyframe against the story file (`docs/stories/<name>.md`, Characters and Places): age, look,
     clothes, number and the things' materials. A picture that contradicts the book is redrawn before the owner sees it;
     what the file marks `silent` may vary, but never toward a famous film's design.
   - Check the cast sheets against the ledger too. A sheet with someone who can't exist yet puts them into every beat
     it is cast in.
   - Fix a failing beat with a `visual` that names exactly who is there and excludes the rest, or fix the sheet with
     `recast` (`references/directing.md`, the first catalogue entry).
6. **Check what the storyboard kept of the manuscript.** The Director retells it in its own beat-sized lines, which
   is fine; word for word is not the goal. But Kuafu's storyboard dropped 后土 and added a contradiction, and both
   were found only after the clips were paid for. Run:
   ```bash
   python3 -I .claude/skills/paperwing-manuscript/scripts/fidelity.py /tmp/<name>/1 paperwing/runs/<name>_long_<lang>.txt \
     --protect "<the spirit line>" --protect "<the last line>" --lines /tmp/<name>/fixes.json
   ```
   Read the lines in order and check the spirit and ending, the facts, the plants and payoffs, contradictions, and
   ornament (the manuscript skill, step 10). Fix only beats that fail, with `lines` and your own translations. Do it
   now: there are no clips yet, so it costs only a new narration.
7. **Write overrides** in the fix manifest, using `references/directing.md`: `visual` for pictures that must change,
   `motion` for flagged directions (travel as a tracking shot or toward/away from the camera; the prop "stays in the
   same hand"; end in a held pose; negate extras), `lines` for the beats step 6 found and lines the Director cut too short or got wrong. Fix what
   the catalogue says breaks; leave the rest to Paperwing.

## Phase 4: The clips

1. Set the fix manifest's `budget_usd` (the pictures version's `spend.json` total plus the clips' estimate and a
   margin), commit and push it, dry-run it on the pulled pictures (`--out /tmp/<name>/1`: it should plan every clip
   and only the keyframes you changed), then dispatch:
   ```bash
   python3 $S/dispatch.py task=run manifest=paperwing/runs/pw_<name>_long_fix.json area=experiments \
     experiment=<name>-long from=experiments/<name>-long note="Clips: every beat, with the storyboard fixes for <beats>" dry_run=false
   ```
   Path B: the same command with `from=films/pw_<name>` (the experiment starts from the film's pictures-only v1; the
   fix manifest can't run in the films area, where a manifest's file name is the film's id).
2. The run draws the changed keyframes, makes every clip (one Omni call per beat, about $0.07 a second: $0.60–0.80),
   renders the film and reviews it (about $0.07 a clip). Kuafu's 42-beat build took about 50 minutes at `"parallel": 4`; a round of
   20–30 clips about 35–40.
3. If Omni refuses a clip ("exceeds maximum duration 10 seconds"), the run saves the rest; dispatch the same manifest
   once more and it asks only for the missing clip. Never retry in a loop.

## Phase 5: Rounds

Each round: look, decide, change the fix manifest, retake, compare. Kuafu needed 15 rounds; with Phase 3 done, plan
on 4–6.

1. **Pull** the new version twice: records into a numbered folder for comparisons, media for looking.
   ```bash
   python -m paperwing.store --studio $STUDIO pull experiments/<name>-long@<N> /tmp/<name>/rec/<N> --no-media
   python -m paperwing.store --studio $STUDIO pull experiments/<name>-long /tmp/<name>/cur
   ```
   (Pulling into the same folder again skips the files that haven't changed.)
2. **Triage**: `python3 -I $S/triage.py /tmp/<name>/rec/<N> --before /tmp/<name>/rec/<N-1>`. It prints the film judge's
   eight scores with reasons, the film-level issues by beat, the story and voice problems, every failing clip's major
   findings with a first move, and which new takes got better or worse.
3. **Look** at every beat you might touch: `python3 -I $S/contact.py /tmp/<name>/cur /tmp/<name>/c<N>.png 12 14 27`
   (the keyframe, then frames at 2/35/65/97 %). The judges miss faults and invent some; the strip decides. Check the
   people too: still in the house look, and no two alike in a group.
   `python -m paperwing review /tmp/<name>/cur --strips /tmp/<name>/strips<N>` shows close-ups of each major finding.
4. **Put back** takes that got worse: `python3 $S/dispatch.py task=take area=experiments experiment=<name>-long
   retake="14@3 22@3" marked_by=claude` (free). The next run renders with them. If the beat's keyframe was redrawn
   since that version, put back the keyframe too (`14@3k`): a clip alone shows in the free checks as a wrong
   opening (likeness near 0), and a later retake of the beat would start from a picture the clip never had.
5. **Decide each beat's fix** (`references/directing.md`):
   - a fault seen for the first time that is usually chance (the sheet pasted in, a cut inside the shot, an extra
     copy, odd anatomy): one new take, no prompt change. **One blind round at most**, right after the clips.
   - the same fault twice, or anything about direction, props, travel or groups: a `motion` and/or `visual` override.
   - narration too short, wrong or contradicting another beat: `lines`, written in the manuscript's voice. Read the
     lines again after any round that changes them (the manuscript skill, step 11).
   - names misread: before the film is finished, `pronunciation` with "A = B" (the whole narration is recorded
     again). On a finished film, or when the guide is right and one beat still misreads (the voice is a draw per
     recording), follow the `paperwing-voice-fix` skill (`/paperwing-voice-fix`): takes of only those lines
     (`"voice_takes"`, ~$0.02 each), chosen by pitch, spliced into their chapters (`"use_voice_take"`, free). The
     Gemini judge does not hear tones; a native listener or the pitch plot does.
   - a minor note a viewer won't see: leave it.
   About 10–15 beats a round keeps the before and after readable and the cost per round near $5–10.
6. **Edit the fix manifest** and raise `budget_usd` by the round's cap. Commit with a message saying what each
   override is for, then push.
7. **Dry-run** the round on the pulled folder with `--retake "<beats>"`, then **dispatch** with the same `retake` and a
   note that says what changed and why (it shows on the versions page):
   ```bash
   python3 $S/dispatch.py task=run manifest=paperwing/runs/pw_<name>_long_fix.json area=experiments \
     experiment=<name>-long from=experiments/<name>-long retake="10 12 14" \
     note="Round 3: tracking shots for the travel beats 12 14; staff stays in the same hand in 10" dry_run=false
   ```
   Beats with a changed `visual` or `lines` are remade without being listed; list the beats whose `motion` changed and
   the blind retakes.
8. **Wait** in the background: `bash $S/wait_version.sh experiments/<name>-long <N>`.
9. **Compare** (`triage.py --before`) and look at the strips of the retaken beats. Keep what improved; put back what
   got worse (step 4); write down what each fix did. That log becomes the owner's report, and it is how the
   catalogue grows.

**When to stop**: the every-frame list has nothing left that the owner would remake, the free checks are clean,
the film is at least 5:00, watching the contact grid and the joins shows nothing a viewer would stop on, and reading
the cut as a story (`storysheet.py`, Phase 3 step 5's question at every beat) finds nothing that couldn't happen at
that point. Also
stop at the budget, or after three rounds without a gain: then report and ask the owner. Don't chase the review's
"correctness" line to 4; it stays at 2 while more than one clip has any major direction finding (Kuafu ended there).
The film judge varies by about ±1 between near-identical cuts, so judge a fix by the clip it targets.

## Phase 6: The cut

The film judge's `continuity` and `transition` issues are about joins, and they decide coherence:

- **A jump between two beats**: end beat N in beat N+1's opening pose and light, with "the camera does not move"
  (Kuafu 33→34).
- **A body or prop that vanishes between beats**: show a transformation, or keep the prop "in plain view".
- **Repetition**: `python3 -I $S/film_grid.py /tmp/<name>/cur grid.png`; vary framings in runs of similar shots.
- **Sound**: triage shows loudness and true peak; aim for about -16 LUFS and a true peak under -1 dBFS (`peak_limit`).
- **Breathing room between lines**: every scene change should leave about a second between two lines of narration.
  `"seam_pause": true` does this where One-Take chapters meet (free; check it is in the film's manifests). To measure
  every gap: `python3 -I $S/gaps.py /tmp/<name>/cur` (a gap under 0.5 s is a line running into the next).
- **Length**: `python3 -I $S/storylen.py --film /tmp/<name>/cur`. If it is under 5:00, lengthen a few lines with
  `lines`, using the manuscript's own words. Kuafu needed nine.

## Phase 7: Finish

1. **Best takes**: pull the records of every version (`--no-media`, folders named by version number) and run
   `python3 -I $S/besttakes.py /tmp/<name>/rec/* --since <beats>:<version> --why`. Use `--since` for beats whose
   keyframe, line or direction you changed: an older take belongs to the old picture. Put back only picks you have
   looked at (`task=take`). Kuafu's final film used takes from 15 versions.
2. **Final render and review**: dispatch the fix manifest with no `retake` (about $0.18 with the review). Pull it,
   triage it, look at the grid, and check the names: the narration judge's readings, then by pitch
   (`.claude/skills/paperwing-voice-fix/scripts/pitch.py`) or the owner's ear, since the judge passes wrong tones.
   Fix a misread with the `paperwing-voice-fix` skill. Then inspect the cut on every dimension of
   `references/inspection.md` (look and culture, style, consistency, story logic, picture against line, captions,
   motion, sound, tone, opening and ending, publishing safety), reading it as a story one last time with
   `storysheet.py` against the ledger: retakes since Phase 3 can bring in people, sizes or props the story doesn't
   allow. Find everything yourself; the owner should not be the one to find it.
3. **Verdict**, recorded as yours:
   `python3 $S/dispatch.py task=mark experiment=<name>-long verdict=pass marked_by=claude note="v<N>: <length>, film judge <scores>, <loudness/peak>, minor notes left: ...; spend $<total> ($<new> since <start>)"`
4. **Report to the owner**: the length, the scores, what is left, and the actual cost from `spend.json` (the total
   and the part this film's work added: `jq '.total_usd' spend.json`, minus the starting version's). Offer the page of
   rounds if they want to see the progression; the Kuafu one is in `references/kuafu-case-study.md`.
5. **Promote only when the owner says so**: `python3 $S/dispatch.py task=promote experiment=<name>-long film=pw_<name>`.
   Experiment renders expire from the bucket after 30 days; the records stay.

## Producing many films

- **Write all the manuscripts first** (Phase 1 for each, free) and get the owner's yes on the stories table, then a
  ceiling for each film. A ceiling per film keeps one difficult story from eating the batch.
- **One experiment per film** (`<name>-long`), each with its own fix manifest.
- **Interleave**: while one film's round runs on Cloud Run (20–45 min), triage and write the next film's round.
  Cloud Run runs the executions side by side.
- **One session owns git and dispatches.** Pushes and dispatches go one at a time (`dispatch.py` checks each run's
  commit). Subagents can triage a film and propose overrides, but they hand them back instead of pushing.
- **Inspect the batch before it goes out** (`references/inspection.md`): every film on every dimension, one inspector
  per two or three films, one for sound across all of them, one for the cross-film view (shared characters, one
  studio's look). Give the inspectors the whole list of dimensions and tell them to find kinds of problems it lacks.
- **Keep a ledger**, `docs/films/<film>.md`: per film, its rounds, what changed, the clips passing, the film judge
  scores, and spend from `spend.json`; after it is finished, what each fix round tried and what is still open. Report the batch total from the ledger, not from estimates.
- **Feed the catalogue**: when a new fix works (or a rule fails) on another story, add it to
  `references/directing.md` with the beat and the wording, so the next film starts from it.

## Fix rounds on a finished film

When the owner has watched a film and names what is wrong, or a batch is about to be posted, follow
`references/fix-rounds.md`: read the film's ledger (`docs/films/<film>.md`) first, sheet every frame, look (yourself
for the owner's beats; inspector subagents with `references/briefs/inspect.md` for a whole film), write the round
(`references/briefs/fix.md`), run it through `scripts/queue.sh`, recheck every remade beat
(`references/briefs/recheck.md`), then verify with `takes.py`, mark and promote with `finish.sh`, and update the
ledger. All 14 films went through it on Dec 16–17 ($355.50, 3–6 rounds a film).

## Quick reference

```bash
python -m paperwing.store --studio $STUDIO history experiments/<name>-long         # versions, spend, notes
python -m paperwing.store --studio $STUDIO pull experiments/<name>-long@N <dir> [--no-media]
python -m paperwing make <manifest> --out <pulled dir> --dry-run [--retake "3 8"]  # plan + estimate, free
python3 $S/dispatch.py task=run manifest=... area=experiments experiment=... from=... [retake=...] [stages=...] note=... dry_run=false
python3 $S/dispatch.py task=take area=experiments experiment=... retake="9@1 13@2" marked_by=claude
python3 $S/dispatch.py task=mark experiment=... verdict=pass|unsure|fail marked_by=claude note="..."
bash $S/wait_version.sh <area>/<id> <current version>                              # in the background
python3 -I $S/storylen.py <text> | --film <dir>     # manuscript length / film length
python3 -I $S/audit_storyboard.py <dir> [--full]    # risky directions before clips
python3 -I .claude/skills/paperwing-manuscript/scripts/fidelity.py <dir> <text> --protect "..." [--lines out.json]
                                                    # where the storyboard departs from the manuscript
python3 -I $S/triage.py <dir> [--before <dir>]      # a round's plan
python3 -I $S/contact.py <dir> <png> <beats|all>    # keyframe + 4 frames per beat
python3 -I $S/film_grid.py <dir> <png>              # one frame per beat
python3 -I $S/castsheet.py <dir> <jpg>             # every character sheet: judge the designs
python3 -I $S/storysheet.py <dir> <out>            # lines beside pictures, in story order
python3 -I $S/gaps.py <dir> [--seam-pause natural]  # the pause between two lines at every cut
# a misread name or tone in the narration: the paperwing-voice-fix skill (/paperwing-voice-fix)
python3 -I $S/besttakes.py <rec>/<N>... [--since b,b:V] [--why]   # best take per beat across versions
python -m paperwing review <dir> --free | --strips <out>          # free checks / close-ups of findings
bash $S/pull_render.sh <area>/<id> <dir> "<beats>"|all           # pull with the render, what changed, sheets
python3 -I $S/everyframe.py <dir> <film.mp4> <out>  # every frame, none skipped (the every-frame watch; --clips)
python3 -I $S/sheets.py <dir> <film.mp4> <out>      # glitch.tsv + a frame every 1/8 s
python3 -I $S/filmzoom.py <film.mp4> <t0> <t1> <png> [--crop x,y,w,h]   # every frame between two times
python3 -I $S/clipsheet.py <dir> <beat> <png> [--fps 2]                # a beat's own clip, keyframe first
python3 -I $S/glitch.py <dir> [<beat> ...]          # sudden changes inside raw clips
bash $S/queue.sh <queue file>                       # paid fix runs for many films, two in flight (background)
python3 -I $S/takes.py <ref@N> <ref@M> ...          # which take every beat holds, version by version
bash $S/finish.sh <film> <experiment> "<note>" ["<takes>"]   # mark pass, promote (owner's word), put back takes
```

The equivalent without the helper: `gh api -X POST repos/<owner>/<repo>/actions/workflows/cloud-run.yml/dispatches
--input <json>` with `{"ref": "<branch>", "inputs": {...}}`. Right after a push, a dispatch can start on the previous
commit: check the run's `head_sha` and cancel before its start step if it is wrong (CLAUDE.md).
