# CLAUDE.md

Working notes for Claude Code in this repo. Read `docs/ARCHITECTURE.md` for how everything works; this file is
what to do and what not to do. Owner: Paperwing Animation Studios (YouTube @PaperwingAnimation).

## What this repo is now

One pipeline that turns a public-domain story into a narrated painted-paper picture-book film: **`paperwing/`**, a
Python port of Paperwing Studio (zwangab91/paperwing-studio, pinned at `32bc637`). It covers the Gemini storyboard,
One-Take TTS, per-character sheets, keyframes, one Omni clip per beat, Lyria mood cues and Paperwing's Screening Room
export (ARCHITECTURE.md section 4). Runs happen on Cloud Run, films live in a private Google Cloud Storage bucket, and
the owner works on them on the hosted site. (Removed on 2026-12-08, and in the git history: the earlier procedural
puppet pipeline, `storyvid/` and `hybrid/`; storage on the `generated-assets` branch and runs on GitHub's runners; the
classic studio page and the `/studio/` app.)

**Long films** (about 5 minutes, studio grade): follow the project skill `.claude/skills/paperwing-long-film/`
(`/paperwing-long-film`), the process that made `experiments/kuafu-long` v26: the manuscript from the sources, pictures
before clips, review-driven rounds of direction, cut fixes, the verdict. Its `references/directing.md` is the
catalogue of what Omni does badly and the wording that fixes it; add to it when a fix works on a new story.

**Fixing a finished film** (the owner watched it and names what is wrong, or a batch is about to be posted): the same
skill's `references/fix-rounds.md`, with its inspector, fixer and recheck briefs and `queue.sh`, `takes.py` and
`finish.sh`. Each film's ledger, `docs/films/<film>.md`, says what every round tried on each beat, how it ended and what
is still open: read it before touching the film, and add the round to it when you finish.

**Misread words in a film's narration** (a name, a Mandarin tone, an English word): follow the project skill
`.claude/skills/paperwing-voice-fix/` (`/paperwing-voice-fix`), the process that fixed Kuafu's 夸父, 邓林 and 树荫
(pw_kuafu_r3 v13): takes of only those lines, chosen by pitch or by the owner's ear, spliced into their One-Take
chapters, checked in the rendered film, a before/after clip for the owner.

**Story texts** (a new film, a longer version, any manuscript a storyboard is built from): follow the project skill
`.claude/skills/paperwing-manuscript/` (`/paperwing-manuscript`). First the spirit, the ending and the register for the
story's kind (not every story poetic). Then an independent reading against its rubric, the caption translation, and the
owner's read before any spending. After the storyboard, the skill's `scripts/fidelity.py` and a read-through check that
the Director's retelling kept the spirit, the facts and the payoffs, with no contradictions, before the clips. Word for
word is not the goal: the picture shows what the manuscript describes. **The source book is the ground truth** (the
owner's rule): its events and its ending, never the TV or Disney version's. Every story has a file of its
facts, `docs/stories/<name>.md` (the skill's `references/facts.md`): each fact with the book's own words, each
character's look, each sentence traced or marked ours. The sheets, storyboard and keyframes are checked against it too.

## Commands

```bash
pip install -r requirements.txt                 # plus ffmpeg on PATH
python -m pytest -q tests/                       # all offline; test_paperwing.py uses tests/paperwing_fake.py
python -m paperwing make paperwing/runs/pw_tortoise_r3.json --out /tmp/x --dry-run   # plan + cost estimate, no calls
python -m paperwing status <project dir>         # beats, voices, sheets, keyframes, clips, cues, errors
python -m paperwing review <project dir> --free  # the automatic review's free frame checks (paperwing/review.py)
python -m paperwing review <project dir> --strips <out dir>   # every frame around each major finding (free)
PAPERWING_FONTS=~/.cache/paperwing/fonts python -m paperwing export <project dir> --webm film.webm --mp4 film.mp4
python paperwing/parity/compare.py --paperwing <paperwing-studio checkout> --project <finished project dir>
python paperwing/parity/compare.py --paperwing <b6556b2 worktree> --project <...> --version b6556b2   # Nov 30 mode
python paperwing/parity/archive_check.py --paperwing <b6556b2 worktree> paperwing/runs/pw_kuafu_aistudio.json
                                                 # a run from a Paperwing archive: every keyframe/clip request
bash scripts/build_site.sh                       # build the site's pages into paperwing/ui/dist (npm)
python -m paperwing studio                        # the site locally: built pages + API over the bucket, :8765
                                                 #   (needs PAPERWING_GCS_TOKEN; docs/VERCEL.md, Trying it locally)
(cd paperwing/ui && npm run dev)                 # Paperwing's screens with Vite, /api proxied to PAPERWING_API (:8765)
# the site: https://paperwing-studio.vercel.app/ (Vercel project paperwing-studio, team ZTW; docs/VERCEL.md), all of
#   it behind the sign-in (middleware.ts). / opens /paperwing/, Paperwing's own screens (paperwing/ui + overrides/):
#   every story, a versions page per story, every change kept in the film's draft, the Drive panel's Sync makes a
#   version (Paperwing's Drive panel and Library, over the bucket). Its Auto Produce and .mp4 render start the
#   Cloud Run job (estimate and budget first), its Generate buttons call the Gemini service paperwing-api on Cloud
#   Run (one scene, within the film's fix budget); only the studio password spends (Milestone 2, ARCHITECTURE.md).
python -m paperwing.store --help                 # films in the bucket (docs/STORAGE.md): history, pull, promote, restore
python -m paperwing.store --studio https://paperwing-studio.vercel.app pull films/pw_<name> <dir>
                                                 # read a film from a Claude session: through the site (read token)
scripts/sync_paperwing_ui.sh <paperwing-studio checkout> <commit>   # re-copy Paperwing's screens when upstream moves
```

Paid generation runs only on the Cloud Run job (docs/CLOUD_RUN.md), never from the sandbox (it cannot reach Gemini;
the key is the repo secret `GEMINI_API_KEY`, which the deploy copies into Secret Manager). The Cloud Run workflow starts
a run and ends at once; it first deploys the run's ref to the job when the job runs other pipeline code. `dry_run`
defaults to true (the plan and estimate only):

```bash
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f dry_run=false   # a film
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f area=experiments \
  -f experiment=<name>-<what changed> -f note="<what changed and why>" -f dry_run=false   # an iteration
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f from=new -f dry_run=false
                                                 # a film with nothing in the bucket yet
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f area=experiments \
  -f experiment=<id> -f retake=8 -f dry_run=false   # make beat 8's clip again (drifted off-model), one paid clip
                                                 #   experiments may add -f clips=heroic for the action played big,
                                                 #   or "native" (with a clip_model) for that model's own kind of
                                                 #   prompt; a manifest's "takes": 2 makes two of each clip and the
                                                 #   judge keeps the better (deviations; ARCHITECTURE.md, Deviations)
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_rebuild_story_beats.json \
  -f area=experiments -f experiment=<name>-story-beats -f from=films/pw_<name> -f dry_run=false
                                                 # Rebuild From Scratch of the film's current story text with as
                                                 #   many beats as it needs (one per ~8 s of it read aloud), not
                                                 #   Paperwing's 5 to 8 (a deviation; the site's Auto Produce offers
                                                 #   it as Film length). Its budget_usd is absolute (the film's
                                                 #   spend.json total + this run's): set it first. (from=new:... is
                                                 #   refused: this manifest works on a film the run pulls.)
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f area=experiments \
  -f experiment=<id> -f review=only -f dry_run=false   # the automatic review of what <id> holds: the owner's
                                                 #   evaluation dimensions scored 1-5 (~$0.55 for a 1-min film)
                                                 #   review=on: after a run; review=free: frame checks only, $0
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_kuafu_judge.json -f area=experiments \
  -f experiment=<id> -f from=films/pw_kuafu_r3@13 -f review=again -f dry_run=false   # measure the clip judge: ask
                                                 #   it again about every clip (rejudge.json); review=pairs: each
                                                 #   clip beside the same beat's in the manifest's "compare_with"
                                                 #   version, judged side by side in both orders (pairs.json)
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_kuafu_nb3.json -f area=experiments \
  -f experiment=<id> -f from=films/pw_kuafu_r3@11 -f stages="sheets keyframes" -f remake="sheets keyframes" \
  -f dry_run=false                               # redraw a film's sheets and keyframes (remake: voices sheets
                                                 #   keyframes clips music) with the manifest's "image_model"
                                                 #   (pw_kuafu_pictures_*.json: "fal:<name>", through fal.ai)
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_kuafu_clips_kling3.json \
  -f area=experiments -f experiment=<id> -f from=films/pw_kuafu_r3@11 -f retake="2 3 8 12 13" -f dry_run=false
                                                 # those beats' clips from another model through fal.ai (the
                                                 #   manifest's "clip_model"; needs the repo secret FAL_KEY and the
                                                 #   fal-api-key secret setup_cloud_run.sh makes; docs/CLOUD_RUN.md)
gh workflow run cloud-run.yml --ref <branch> -f task=deploy                 # deploy only
gh workflow run cloud-run.yml --ref <branch> -f task=runs -f note="paperwing-run-abcde"   # the job's newest
                                                 #   executions, and the status and last log lines of each one named
                                                 #   (reads only: where a session has no Google credentials)
gh workflow run cloud-run.yml -f task=mark -f experiment=<id> -f verdict=pass -f note="..." -f marked_by=claude
                                                 # record a verdict: always marked_by=claude for Claude's own
gh workflow run cloud-run.yml -f task=promote -f experiment=<id> -f film=pw_<name>   # only when the owner says so
gh workflow run cloud-run.yml -f task=take -f area=experiments -f experiment=<id> -f retake="9@1 13@2" -f marked_by=claude
                                                 # put back beat 9's clip from v1 and beat 13's from v2 (after rounds
                                                 #   of retakes, the best each beat has had); free; the next run renders;
                                                 #   "13@2k" also puts back the keyframe that clip opened on
gh workflow run cloud-run.yml -f task=story -f film=pw_<name> -f story=paperwing/runs/<text>.txt
                                                 # the film's next version with that story text (paperwing/runs/
                                                 #   stories.md), for Rebuild From Scratch; free, refused while the
                                                 #   film has unsaved changes on the site
gh workflow run cloud-run.yml --ref <branch> -f task=archive -f folder=docs/calibration/<name> -f marked_by=claude
                                                 # run <folder>/archive.sh on a fresh runner (it rebuilds and checks
                                                 #   the files) and keep its output as archive/calibration/<name>/ in
                                                 #   the bucket: for files the public repo may not hold (a calibration's
                                                 #   clips); written once, never replaced; free
```

Right after a push, a dispatch can still start on the previous commit even when the branch already shows the new one:
check the new run's `head_sha` and, if it is the old commit, cancel the run before its start step (nothing is spent)
and dispatch again. An experiment starts from `films/<the manifest's file name>` unless `-f from=` says otherwise: a
fix manifest (`pw_<name>_long_fix.json`) run as a new experiment needs `-f from=films/pw_<name>` (or
`experiments/<id>`), or the job stops at once (English titles, Dec 16: seven runs ended in seconds, $0, while
GitHub showed success; the start step now waits two minutes and fails with the log when that happens). Several runs
dispatched while the job must be deployed first queue on the deploy, and GitHub cancels all but the newest waiting
one: dispatch one, let its deploy finish, then the rest. Follow a run at the Cloud console link the workflow's start step prints, or with
`python -m paperwing.cloudrun status|logs <execution>` where Google credentials exist; its version then shows on the
site. Runs save to the private bucket named in `paperwing/store.json` (each paid file as it lands, a version at the
end, then the Library card's preview): read them with `python -m paperwing.store --studio ...` above
(`STUDIO_READ_TOKEN` reaches the site as a network secret of this environment), or on the site.

A Paperwing manifest has `budget_usd` and `minutes`; a run that hits either saves what it has, and running the same
manifest again continues from `project.json` without paying twice, except a `"film"` manifest with `"mode":
"fresh-rebuild"` (`pw_rebuild_story_beats.json`, a long film's build manifest), which rebuilds from scratch every time:
carry on from such a stop with a smart-complete manifest (a long film's fix manifest). An optional `"parallel": N` (1–8;
the `PAPERWING_PARALLEL` env var overrides it) overlaps independent paid steps (later sheets together, each clip as soon
as its keyframe lands, cues alongside) with the same requests; absent, a run is Paperwing's one call at a time. A run
renders the film when every beat has a clip (even after a budget or time stop); if that fails, the run is marked failed
after saving everything: export locally with the command above.

## Rules

- **Spending.** No clip is paid for until the owner has approved that film's character sheets, storyboard and keyframes,
  and a scene gets at most three paid clips before we pivot (the long-film skill, Cost control). Hard caps on a new film's
  whole spending: $80, and $130 for each 大闹天宫 part; at the cap, stop and ask the owner. Every paid call goes
  through a manifest with a budget. Dry-run first and tell the owner the estimate
  before dispatching. Report each film's actual cost from its `spend.json` when it finishes. Never retry a paid step in
  a loop; a re-run of the manifest is the retry.
- **Parity with Paperwing.** `paperwing/pipeline.py` and `genai.py` must keep sending exactly what Paperwing sends.
  After touching them (or when Paperwing changes upstream), run the parity check; all 15 cases must say IDENTICAL,
  and also with `--version b6556b2` against a `b6556b2` checkout (the `"paperwing": "b6556b2"` mode, which sends what
  AI Studio's Nov 30 Kuafu was made with).
  After touching `studio.py`, `archive.py` or `manifest.py`, also run `archive_check.py` on
  `pw_kuafu_aistudio.json` and `pw_kuafu_aistudio_keyframes.json`: every request must say IDENTICAL.
  Improvements that change requests or orchestration (identity checks, shorter clips, pilot fixes) go behind an
  explicit option that defaults to Paperwing's behaviour, and are documented as deviations.
- **Docs move with the code.** Any commit that changes the architecture updates `docs/ARCHITECTURE.md` in the same
  commit.
- **Commits** are authored `Claude <noreply@anthropic.com>` and end with a `Co-Authored-By: Claude ...` trailer: the
  owner wants Claude listed as a contributor.
- **Branches.** `main` is what the owner looks at. Ask before merging or force-pushing anything to `main`. (The
  `generated-assets` branch of paid outputs from before the bucket was deleted on 2026-12-11, the owner's
  decision.)
- **Experiments vs films.** Runs that try a change to prompts, settings or code are
  experiments (`-f area=experiments`, with a note saying what changed); they start from the film's latest version and
  reuse its files. Parallel explorations (subagents in a `/goal` session) each get their own experiment id; to build on
  one, start the next from it (`-f from=experiments/<id>`; an older film version: `-f from=films/<id>@N`). The
  versions page draws them as branches. One that must make everything again (a timing test, a fresh rebuild) uses
  `-f from=new:films/<id>`: from scratch, but still drawn as a branch of that film (plain `from=new` shows nowhere). Promotion replaces the film with one experiment (no merge), so to combine two
  directions, run a new experiment from the better one with the other's change. A run makes one version, at its end. Unsaved changes on the site (the film's draft, shown by
  `store history`) are not in any version, so no run sees them: if a film has one, tell the owner before iterating.
  Record a verdict (`-f task=mark` above with `-f marked_by=claude`, or `store mark`; the versions page shows it and
  who gave it: never record one as if it were the owner's). The automatic review (`review` input) is a separate
  "Automatic check" line, not a verdict. Promote one into `films/` only when
  the owner says so ("promote it if it passes" counts). Never delete anything from the bucket.
- **Stories must be free to use.** Public-domain tales only (Aesop, Grimm, Andersen, Perrault, Kipling's *Just So
  Stories*, Chinese myths), from translations published before 1931 or retold in our own words. No modern characters
  or franchises (e.g. Llama Llama), and nothing from studio versions (Disney names, designs, songs, plot changes).
  Paperwing's `pilot-caterpillar` retells Eric Carle's *The Very Hungry Caterpillar*: it stays on the private site
  (the hosted site is behind its sign-in), with Paperwing's prompts naming Eric Carle as the owner wants, but is never
  published. Keep Eric Carle's name and book titles out of anything public (YouTube titles, descriptions, thumbnails,
  published films).

## Gotchas

- skia-python: keep `FontArguments.VariationPosition` coordinates referenced until `makeClone` returns, or the font
  silently stays at its default weight (`canvas.FontBook` checks this).
- libvpx-vp9 with only `-b:v` overshoots ~7× on full films; the export passes `-qmin 4 -qmax 56`.
- Skia on a bare Linux image needs `libegl1 libgl1 libfontconfig1` (cloudrun/Dockerfile installs them).
- A pilot manifest without `"mode": "fresh-rebuild"` keeps the pilot's own five-beat storyboard (old prompts, Kuafu in
  only three beats). Paperwing's current films come from a fresh rebuild (the Director re-run on the manuscript with
  search grounding); use the `*_r3` manifests, which do that, to match them.
- A character two films share (后羿 in `pw_houyi` and `pw_change`), or one whose design the owner fixes: a manifest's
  `"locked_cast": [{"id", "name", "role", "description", "sheet_from": "films/pw_houyi@3"}]` (ARCHITECTURE.md,
  Deviations). It acts only when the run makes a storyboard (or puts back remade sheets), so add it before the first
  run, pin `sheet_from` to a version (`@N`), and repeat it in later fix manifests; the site's own Rebuild From Scratch
  sends no locked cast. To change one character's design in a film already made, a fix manifest's `"recast":
  {"<id>": "<new description>"}` redraws only that sheet; its beats' keyframes need a `"visual"` to be redrawn.
- The clip judge's "retake" verdict does not match the owner's eye (`docs/calibration/kuafu-judges-2026-12/`): of the
  clips it would remake, about one in five are ones the owner would. It flags prompt compliance (stillness, walking in
  place, which hand holds a prop) the owner tolerates, and misses what the owner remakes for: props appearing or
  jumping, identical cloned people, a figure of speech drawn literally, a shot out of style. Treat its findings as a
  list to look at, not a gate, but look at every one about walking: people walking backwards (facing us while they
  shrink), sideways against their facing, or obviously in place are not tolerated (愚公 v7, Dec 13: the clip judge
  flagged three of its four such beats, as "in place", and they were waved through). The long-film skill's
  `references/directing.md` has the fix. To choose between two takes of a beat, the pair judge (`review=pairs`, both orders)
  matched the owner on 22 of 30. The judges are `paperwing/review.py`; a change to a judge's questions is measured
  on that calibration's labels (held-out beats, or a second film the owner labels) before a run relies on it.
- Omni sometimes ignores the keyframe as frame 0 and drifts off-model late in long multi-character clips. Inspect
  every clip (keyframe vs frames at 0/35/65/97 %; `python -m paperwing review <dir> --free` flags sheet frames, cuts
  and wrong openings first) before calling a film done; retake one that drifted (`retake`).
  The usual drift is the character sheet pasted into the clip (a frontal bust as a second head, a second copy of a
  character, a pose from the sheet): Paperwing sends the sheets to Omni and asks it to keep moving for 10–13 s, and
  AI Studio's own Kuafu shows the same drift. It is usually chance: one new take of the beat (the long-film skill's
  `references/directing.md`).
- Narration is recorded in One-Take chapters of up to six beats, and each scene lasts exactly its slice of the take:
  inside a chapter two lines are the narrator's own pause apart (~1.1 s), but where one chapter meets the next the
  next line starts ~0.1 s after the last one ends (Kuafu's 5-minute film: eight such seams). `"seam_pause": true` in
  a manifest (saved with the film as `"seamPause"`) gives each seam (and each cut into or out of a line recorded on
  its own, a pickup) the film's own pause, free (a deviation;
  ARCHITECTURE.md). The long-film skill's `scripts/gaps.py` measures every cut.
- Lyria's mood cues open with ~50 ms of encoder silence and most end at full level, so Paperwing's loop drops the
  music out and restarts it every ~30.8 s (Fisherman's Wife: the whole mix at -75 dB at 123.1 s). `"music_loop":
  "seamless"` in a manifest (saved with the film as `"musicLoop"`; `export --music-loop`) trims the padding and
  crossfades each cue's tail into its head, free (a deviation; ARCHITECTURE.md).
- Paperwing's mix comes out at about -13 LUFS for a Chinese film but -17.4 for an English one, and YouTube never turns
  a quiet film up. `"loudness": -14` in a manifest (saved as `"loudnessTarget"`; `export --loudness`) brings the
  render to -14 LUFS under a -1 dBTP peak, free (a deviation; ARCHITECTURE.md). A beat whose music fades out under
  its line (Jack beat 38) gets another of the film's cues with `"mood": {"38": "heroic-warm"}`, free.
- `paperwing/runs/aistudio/kuafu/` is AI Studio's own 夸父 as a Paperwing Studio archive (its Drive folder, without
  clips or master films). A manifest's `"archive"` starts a run from it (`archive.py` opens it as Paperwing's "Load
  from Drive" does), `"locale"` picks the audio locale and `"remake"` names what to make again. `pw_kuafu_aistudio`
  makes only its six clips ($4.38); `pw_kuafu_aistudio_keyframes` with `-f stages=keyframes` redraws only its six
  keyframes (~$0.27); `pw_kuafu_aistudio_prompts` keeps only AI Studio's text and makes everything else ($5.28).
  Use them to compare our generations with AI Studio's on exactly AI Studio's inputs.
- Gemini's TTS reads 夸父 as kuā fù or the literary kuā fǔ, a draw (AI Studio's archive has no pronunciation guide
  either). A manifest's `"pronunciation"` sets Paperwing's Pronunciation Guide; a re-run then records the narration
  again and keeps the clips. Check a Chinese film's names by ear (or by pitch) before calling it done.
  The guide does not settle it: the voice is a draw per recording (Kuafu v12 read 夸父 as kuā fú in one beat of nine,
  邓林 as dēng lín, 树荫 as shù yìn), and the Gemini narration judge passes wrong tones. On a finished film, don't
  change the guide alone (the whole narration is recorded again, every beat's length with it): give the misread
  beats `"voice_takes": {"32": 6}` (six takes of that line, ~$0.02 each), pick by pitch (the
  `paperwing-voice-fix` skill's `scripts/pick.py`: tone 1 level, 2 rising, 3 dipping, 4 falling) and run again with
  `"use_voice_take": {"32": 4}` instead (free): the take goes into its One-Take chapter in place of the line
  (ARCHITECTURE.md, Deviations). A `"dub"` entry takes the same keys for that language's lines: the way to fit a dubbed
  line that outruns its clip once trimming has brought it close (a whole re-record re-draws every line's pace; a beat
  with takes and a hold gets the take that fits it).
- Since Dec 2026 Omni occasionally refuses a clip with `400 : Interpolation duration 12 seconds exceeds maximum
  duration 10 seconds`, though it accepts the same kind of request at 11–14 s for other beats. It is intermittent: the
  run saves the other clips, and one re-run of the manifest (which asks only for the missing clip) has filled it
  (Kuafu's beat 12 took two; the refusals are not billed).
- A `429 : Your project is temporarily rate-limited to prevent exceeding its monthly spending cap` on every keyframe
  and clip is the Gemini spend cap, not a passing rate limit and not the credit balance (an empty balance gives 402):
  the project's cap (AI Studio, Spend, "Edit spend cap") or the billing account's monthly tier cap. Each run then ends
  with "no changes" or "too many requests (rate limited)" on every paid step, unbilled (Dec 16, from ~11:40 UTC).
  Once the cap is fully reached the error reads `429 RESOURCE_EXHAUSTED: Your project has exceeded its monthly spending
  cap`, and a run whose every paid step is refused saves no version at all ("nothing new since version N"; Dec 16,
  14:30). Stop dispatching and ask the owner to raise the cap; a re-run afterwards fills exactly what is missing.
- Omni keeps a traveling character where the keyframe puts him and walks him in place ("treadmill"), whether he
  faces the viewer or is drawn in profile with room to cross the frame. What works (experiments/kuafu-long, rounds
  4-6): a motion prompt that asks for the shot Omni makes anyway, "the camera tracks sideways along with Kuafu ... the
  land glides past behind him", or a figure moving toward or away from the camera (seen from behind, he runs into
  the dawn and shrinks). A keyframe drawn mid-action (mid-leap) is often not taken as frame 0: draw the pose before it.
  Vary the compositions of a run of travel beats, or the review calls the middle repetitive. Props (Kuafu's staff)
  are the usual continuity break: a motion prompt naming the hand ("in his right hand") makes Omni swap hands when
  the keyframe drew it in the other one; "the staff stays in the same hand" holds better, and a prop laid down stays
  put only if the prompt says it stays in plain view. A film's motion, visual
  and lines changes go in its manifest ("motion", "visual", "lines"); `task=take` then puts back each beat's best
  clip after rounds of retakes.

## Next (agreed with the owner, Dec 2026)

- **Batch 2: 25 new films.** The owner approved all 25 scripts on 2026-12-30: `docs/stories/batch-2.md` has the record, the
  estimate of each film and what each still needs before its pictures. An approved text changes only with the owner's yes
  (`sha256sum -c --quiet docs/stories/approved.sha256`). Nothing paid is approved yet. The art style is
  settled for the six Monkey King films (工笔重彩 on golden silk, pale blue only under the mountain; `style-trial.md`) and open for
  the other nineteen.
- **Storage** (`docs/STORAGE.md`): in the private bucket `gen-lang-client-0687362599-paperwing` (project "Paperwing
  Animation Production") since 2026-12-06. Still to come: a Files view, "Run from this version", reuse of unchanged
  steps, the Drive delivery copy (STORAGE.md, Status). `generated-assets` was deleted on 2026-12-11.
- **Milestone 2: the site's own buttons make films, on Google Cloud** (the owner chose Cloud Run over Vercel Pro on
  2026-12-07; Vercel only serves the site's pages and API). Built 2026-12-09 (ARCHITECTURE.md, "Making films from the
  site"): Auto Produce and the .mp4 render start the Cloud Run job (`webapp/runs.py`, the job's `FILM` runs), the
  Generate buttons go to the Cloud Run service `paperwing-api` (`service.py`, `ticket.py`, `fixes.py`; live since
  2026-12-09 at https://paperwing-api-720381184131.us-east1.run.app, deployed with the job). The site's part is live
  since 2026-12-09 (main at `cde99da`). A Claude session still starts manifest runs and experiments through `cloud-run.yml`.
- **Clips: Omni with Paperwing's own prompt** (the owner's decision, 2026-12-09). Films keep the default clip request:
  no `clip_model`, no `clips` words, one take. It came from two clip comparisons on Kuafu v11's beats 2 3 8 12 13
  (experiments `kuafu-clips-*`, `kuafu-omni-heroic-takes`). In the first, through fal.ai, MiniMax H3 barely moved,
  Seedance 2.5 Flash played Kuafu drinking the Wei river as a man sipping water, and Kling 3.0 and Wan 3.0 were
  unusable. In the second, Seedance 2.5 with its own kind of prompt (`native heroic`) was the cleanest but the
  stillest, at about 7× Omni's price. Omni with `heroic` and `"takes": 2` was a little livelier, but its clips still
  had the staff changing hands and openings that miss the keyframe. The fal.ai models and the `heroic`, `native` and
  `takes` options stay as opt-in tools for experiments. Don't propose another clip-model comparison, or make any of
  them a film's default, without new evidence and the owner's say.
- **Where model choices live.** `paperwing/models.toml` lists every model a manifest may name instead of Paperwing's
  (`image_model`, `clip_model`), with its settings and list prices: to try a new one, add an entry there and name it
  in a manifest. `paperwing/choices.py` holds a run's choices (those two, `clips`, `takes`); `studio.py` only calls it
  at three hooks. Paperwing's own models stay in `pipeline.py` as Paperwing writes them (the parity check compares
  those requests), so changing what films use by default is a code change, a documented deviation and the owner's
  call.
- **The house look for people** (the owner's brand decision, 2026-12-13): every new film's manifest names its house
  look, `"house_look": "chinese"` (Chinese myths and stories set in China), `"european"` (Grimm, Andersen, Perrault,
  English tales) or `"people"` (no particular folk). The texts are in `paperwing/house_look.toml`; the film keeps the
  one it was given, and it goes into every sheet and keyframe request (ARCHITECTURE.md, Deviations). Films in
  production change only if their manifest names one.

## Backlog (proposed in chat, Dec 2026; confirm priorities with the owner)

1. Identity safeguards, opt-in (the automatic review, `paperwing/review.py`, now finds drift after a run; still to
   come: acting on it): cap clips near 8 s by splitting longer beats; after each clip, compare sampled frames
   with the character sheets (Gemini) and re-render failures within the budget.
2. Vertical 9:16 Shorts export of each film (60–90 s around its best moment), from the same project.
3. Caption files (`.srt`, English and Chinese) for YouTube tracks, and an export option without burned-in captions.
4. English narration for the Chinese films (a second audio track timed to the same beats): a `"film"` manifest's
   `"dub"` with its own `"lines"`, written for the ear to each beat's clip (Kuafu's: `pw_kuafu_dub_en.json`, recorded
   as experiments/kuafu-en-dub v1 for $0.19, a 4:41 English film; promotion is the owner's call).
5. Pilot data fixes as opt-in overrides: redraw 精卫 beat 5 from the generated sheet; put Kuafu in 夸父 beat 4. (A
   fresh rebuild replaces both beats, so this only matters for "smart-complete" pilot runs.)
6. New films from public-domain stories that English-speaking audiences know (custom-story manifests in `runs/`),
   made long with the `paperwing-long-film` skill.
