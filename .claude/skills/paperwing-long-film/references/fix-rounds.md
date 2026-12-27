# Fix rounds on a finished film

A finished film is never quite done. The owner watches it and names what is wrong ("嫦娥's shuttle melts", "后羿 is
a giant"), or a batch is about to be posted and every film gets the dense inspection (`inspection.md`, "Watching
every frame"). This is the loop that took all 14 films through it on Dec 16–17: 14 films, 3–6 rounds each, $355.50
in fixes (about $25 a film), every remade beat watched frame by frame before it was kept.

Each film has a **ledger**, `docs/films/<film>.md`: what was found, what each round tried on each beat (and what Omni
did wrong each time), how each beat ended, and what is still open. Read it before you touch the film: it says which
wordings already failed and which take to fall back to. Update it after every round you finish.

```bash
S=.claude/skills/paperwing-long-film/scripts; B=.claude/skills/paperwing-long-film/references/briefs
W=/tmp/pw                                 # a working folder; one sub-folder per film
```

## 0. Before anything

- Read the film's ledger, and the owner's notes in their words.
- `python -m paperwing.store --studio $STUDIO history films/pw_<film>`: the version the owner watched, and no unsaved
  draft on the site (a draft is in no version, so no run sees it: tell the owner first, CLAUDE.md).
- Spending: every round's dry runs give its estimate. Tell the owner the total before the first paid run, unless they
  have already approved the fixes' spending in this conversation; report the actual cost at the end.

## 1. Pull and sheet the film

```bash
bash $S/pull_render.sh films/pw_<film> $W/<film>/film all       # or the owner's beats: "13 27"
```

The film with media and its render in `$W/<film>/film`, and the sheets of every frame at 8 a second (with their
`glitch.tsv`) in `$W/<film>/film-sheets-v<N>`. A film is about 300 MB: delete the folder when the film is finished.

## 2. Look

- **The owner's beats**: look at them yourself first, every sheet with the cut in and out (`inspection.md`, "Watching
  every frame"), and confirm each note at full frame rate (`filmzoom.py`). A note is often the visible end of a wider
  fault: look at the beats around it, and at the other beats that show the same character or prop.
- **A whole film** (before posting, or when the owner says "watch everything"): read-only inspector subagents, one
  per ~12 beats, each given `$B/inspect.md`, its beats, the film folder, the sheets and an output folder. Each writes
  `findings.md`.
- Then decide yourself what to fix. The owner's notes outrank the inspectors'; anything a viewer would see on a
  normal watch is fixed.

## 3. Write the round

- A fixer subagent per film, given `$B/fix.md`, the findings, your decisions, the ledger, the film folder and the
  manifest. For two or three beats, write it yourself the same way. It edits `"motion"` and `"visual"` in the fix
  manifest and dry-runs; read its wording against `directing.md` and the ledger before you accept it.
- One experiment per film for a set of fixes: `<film>-<what>-r1` (e.g. `jack_beanstalk-dense-r1`), its first run
  `from=films/pw_<film>`. Later rounds use the same id and carry on from its latest version: once an experiment has
  versions, a run ignores `from` (`paperwing/job.py`). To start again from the film, use a new id.
- Commit the manifests (a message saying what each override is for) and push. Then dry-run each round on the folder
  it starts from:
  `python -m paperwing make <manifest> --out <pulled folder> --dry-run --retake "<beats>"` (a `--no-media` pull of
  that version is enough). It must plan exactly the beats you meant. The estimate's review line (~$3.77) is for a paid review; the queue uses
  `review=free`.

## 4. Run

Put each run in a queue file and run the queue in the background; it keeps two films in flight and waits for
GitHub to be idle before each dispatch:

```bash
echo "<film>|<film>-dense-r1|4 7 18|Round 1: <what changed and why>|films/pw_<film>" >> $W/queue.txt
bash $S/queue.sh $W/queue.txt              # run_in_background; it logs to $W/queue.txt.log and exits when done
```

A single run can go through `python3 $S/dispatch.py task=run ...` instead (SKILL.md, Phase 5 step 7), followed by
`bash $S/wait_version.sh experiments/<id> <N>` in the background.

## 5. Recheck every remade beat

When a run's version lands:

```bash
bash $S/pull_render.sh experiments/<id> $W/<film>/exp "<the beats the run remade>"
```

It says which clips and keyframes changed since the last pull (check the run made what you asked) and makes sheets of
the remade beats and their neighbours. Then recheck subagents, one per ~8 beats, given `$B/recheck.md` and
`$B/inspect.md`, the new folder and sheets, the previous folder, the findings and the plan. Every beat gets a
verdict:

- **pass**: the old defect gone, nothing new at should-fix or above.
- **retake again**: the next round's wording targets what went wrong this time (step 3, from the recheck rows).
- **put back** an earlier take: free, `python3 $S/dispatch.py task=take area=experiments experiment=<id>
  retake="17@1k" marked_by=claude` (v1's clip and keyframe; without `k` the clip only). The next run renders it.
- **accept**: every fix tried so far made it worse; write down why, in the ledger.

Stop on a beat when it passes, or when one of its takes beats the posted one and the next fix would only be another
draw. The same fault twice is the request or the keyframe, not chance: change the wording or the picture. A beat
whose every new request is refused by the safety filter (美猴王 32) keeps its best take.

## 6. Finish

1. **The last render.** When every beat has passed or has its fallback in place, the experiment's latest version
   must be a render of exactly those takes. After put-backs, queue a run with no retake (`<film>|<id>||Render after
   the put-backs|experiments/<id>`); dry-run it first: it must plan 0 s of video.
2. **Verify** before any verdict:
   `python3 -I $S/takes.py experiments/<id> experiments/<id>@<earlier> films/pw_<film>`: only the beats you fixed
   differ from the posted film, and each put-back beat equals the version it came from. Then look at the cut sheets
   of every changed beat with its neighbours (`pull_render.sh ... "<beats>"`).
3. **Mark and promote** (promotion only on the owner's word; "promote it if it passes" counts):
   `bash $S/finish.sh <film> <id> "v<N>: <what passed, what was put back, what is left>" ["<takes>"]`.
   `task=take area=experiments` reaches only the experiment's own versions, so a take from the posted film (a beat
   whose new takes were all worse) goes back on the film after promotion: give it as `<takes>` ("22@3k"), then
   render the film with a NEW experiment from it (`finish.sh` prints the queue line, `<film>-final-<date and
   time>`: a reused id would carry on from that experiment's own latest version, not from the film; dry run: 0 s of
   video), verify it with `takes.py` (the new experiment equals `films/pw_<film>` on every beat), and run
   `finish.sh <film> <that experiment> "<note>"` without takes. (大禹 Dec 17: a re-run of `dayu-dense-r1` meant to
   render the film rendered the experiment's own failed take of beat 29 instead.)
4. **Report** the cost from `spend.json` (the film's total now, minus the version the owner watched), what was fixed,
   and what is left for the owner's call, with film times.
5. **Write it down**: the round's rows in `docs/films/<film>.md` (what was tried, what Omni did, the outcome, what is
   still open); any wording that worked, or a rule that failed, in `directing.md` with the beat. Commit and push.

## Gotchas

- An experiment that has versions carries on from its latest one, whatever `from` says: a new start needs a new id.
- A put-back changes the takes, not the manifest: the manifest (and the film's `project.json`) keep the later round's
  wording for that beat, the wording that failed. Rewrite the beat's `motion` and `visual` before you retake it; the
  ledger names such beats.
- `"cast": {"N": []}` sends beat N no character sheets (a sheet keeps being pasted in, or its creature hatches out of
  the action); `"cast": {"N": ["id"]}` names who is in the beat. Like `motion`, it needs the beat in the retake list.
- A changed `"visual"` remakes that beat's keyframe and clip even when it is not in the retake list, and a manifest
  with a `"visual"` refuses `stages=keyframes`: the redrawn picture arrives with its clip, so look at it first.
- A changed `"lines"` records the whole narration again (every name read afresh, every voice-fix take redone): fix
  lines only on purpose, and check the names by ear afterwards.
- GitHub cancels dispatches queued behind a deploy, all but the newest; `queue.sh` waits for idle, a hand dispatch
  must too. A deploy can fail before Cloud Run starts (an image push cut off): nothing is spent; run it again.
- A `429` on every paid step is the Gemini spend cap (CLAUDE.md): stop dispatching and ask the owner.
- Experiment renders expire from the bucket after 30 days (the records stay): pull a render you will need.
- A version landing is not the run doing what you meant: `pull_render.sh` prints what changed, `takes.py` proves it.
- Judge a fix by watching the clip it targets, not by the automatic review's scores.
