# CLAUDE.md

Working notes for Claude Code in this repo. Read `docs/ARCHITECTURE.md` for how everything works; this file is
what to do and what not to do. Owner: Paperwing Animation Studios (YouTube @PaperwingAnimation).

## What this repo is now

Two pipelines that turn a story into a narrated painted-paper picture-book film:

- **`paperwing/` — the current one.** A Python port of Paperwing Studio
  (zwangab91/paperwing-studio, pinned at `32bc637`): Gemini storyboard, One-Take TTS, per-character sheets, keyframes,
  one Omni clip per beat, Lyria mood cues, Paperwing's Screening Room export. ARCHITECTURE.md section 8.
- **`storyvid/` + `hybrid/` — the earlier procedural and hybrid pipeline** (rigged paper puppets, local TTS). Kept and
  tested; not where new work goes unless asked.

## Commands

```bash
pip install -r requirements.txt                 # plus ffmpeg on PATH
python -m pytest -q tests/                       # all offline; test_paperwing.py uses tests/paperwing_fake.py
python -m storyvid.assets paperwing/runs/pw_tortoise.json --out /tmp/x --dry-run   # plan + cost estimate, no calls
python -m paperwing status <project dir>         # beats, voices, sheets, keyframes, clips, cues, errors
PAPERWING_FONTS=~/.cache/paperwing/fonts python -m paperwing export <project dir> --webm film.webm --mp4 film.mp4
python paperwing/parity/compare.py --paperwing <paperwing-studio checkout> --project <finished project dir>
python -m paperwing studio --projects <dirs>      # web app: every stage + knobs, http://127.0.0.1:8765
python -m paperwing studio --snapshot <out> --projects <dirs>   # static read-only copy for sharing
# hosted: https://paperwing-studio.vercel.app/ (Vercel project paperwing-studio, team ZTW); docs/VERCEL.md
#   the whole site is behind the sign-in (middleware.ts); /, /studio/ and /classic/ go to /paperwing/:
#   /paperwing/ = Paperwing's own screens (paperwing/ui + overrides/): every story, a versions page per story, every
#     change kept in the film's draft, the Drive panel's Sync makes a version (Paperwing's Drive panel and Library,
#     over the bucket). Its Generate buttons are off until Milestone 2: runs are dispatched from a Claude session.
#     The page above (paperwing/webapp/static) is the local web app only; it is no longer on the site.
#   /studio/ (paperwing/ui/studio, docs/STUDIO.md) is retired: not built (npm run build:studio still builds it)
bash scripts/build_site.sh                       # build the hosted site's pages into paperwing/ui/dist (npm)
(cd paperwing/ui && npm run dev)                 # Paperwing's screens with Vite, /api proxied to PAPERWING_API (:8765)
python -m paperwing.store --help                 # films in the bucket (docs/STORAGE.md): history, pull, promote, restore
python -m paperwing.store --studio https://paperwing-studio.vercel.app pull films/pw_<name> <dir>
                                                 # read a film from a Claude session: through the studio (read token)
scripts/sync_paperwing_ui.sh <paperwing-studio checkout> <commit>   # re-copy Paperwing's screens when upstream moves
```

Paid generation runs only in GitHub Actions or on the Cloud Run job, never from the sandbox (it cannot reach Gemini;
the key is the repo secret `GEMINI_API_KEY`, which the deploy copies into Secret Manager for Cloud Run). Cloud Run
(docs/CLOUD_RUN.md, live since 2026-12-08) starts faster and exports faster: send runs there with `-f task=cloud-run`
and the same inputs, after `-f task=deploy-cloud-run` whenever the pipeline's code changed:

```bash
gh workflow run assets.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f max_images=12 -f dry_run=false
gh workflow run assets.yml --ref <branch> -f task=cloud-run -f manifest=paperwing/runs/pw_<name>.json -f dry_run=false
gh workflow run assets.yml --ref <branch> -f task=deploy-cloud-run   # put this branch's code in the Cloud Run job first
git fetch origin generated-assets && git archive FETCH_HEAD pw_<name> | tar -x -C <dir>   # get the outputs (branch)
gh workflow run assets.yml --ref <branch> -f manifest=paperwing/runs/pw_<name>.json -f area=experiments \
  -f experiment=<name>-<what changed> -f note="<what changed and why>" -f dry_run=false   # an iteration
gh workflow run assets.yml --ref <branch> -f task=make-previews -f films="pw_<name> ..."   # Library card previews (free)
```

Paperwing runs save to the private bucket named in `paperwing/store.json`, not to `generated-assets` (each paid file
as it lands, and a version at the end; the branch keeps only older outputs and the hybrid pipeline's): read them with `python -m paperwing.store --studio ...`
above (`STUDIO_READ_TOKEN` reaches the studio as a network secret of this environment), or in the hosted studio.

A Paperwing manifest has `budget_usd` and `minutes`; a run that hits either saves what it has, and running the same
manifest again continues from `project.json` without paying twice. An optional `"parallel": N` (1–8; the
`PAPERWING_PARALLEL` env var overrides it) overlaps independent paid steps (later sheets together, each clip as soon as
its keyframe lands, cues alongside) with the same requests; absent, a run is Paperwing's one call at a time. The
workflow renders the film when every beat has a clip (even after a budget or time stop); if that fails, the run is
marked failed after saving everything: export locally with the command above.

## Rules

- **Spending.** Every paid call goes through a manifest with a budget. Dry-run first and tell the owner the estimate
  before dispatching. Report each film's actual cost from its `spend.json` when it finishes. Never retry a paid step in
  a loop; a re-run of the manifest is the retry.
- **Parity with Paperwing.** `paperwing/pipeline.py` and `genai.py` must keep sending exactly what Paperwing sends.
  After touching them (or when Paperwing changes upstream), run the parity check; all 14 cases must say IDENTICAL.
  Improvements that change requests or orchestration (identity checks, shorter clips, pilot fixes) go behind an
  explicit option that defaults to Paperwing's behaviour, and are documented as deviations.
- **Docs move with the code.** Any commit that changes the architecture updates `docs/ARCHITECTURE.md` in the same
  commit.
- **Commits** are authored `Claude <noreply@anthropic.com>` and end with a `Co-Authored-By: Claude ...` trailer: the
  owner wants Claude listed as a contributor.
- **Branches.** `main` is what the owner looks at; `generated-assets` holds paid outputs written by the workflow and is
  never merged into `main`. Ask before merging or force-pushing anything to `main`.
- **Experiments vs films.** Runs that try a change to prompts, settings or code are
  experiments (`-f area=experiments`, with a note saying what changed); they start from the film's latest version and
  reuse its files. Parallel explorations (subagents in a `/goal` session) each get their own experiment id; to build on
  one, start the next from it (`-f from=experiments/<id>`; an older film version: `-f from=films/<id>@N`). The
  versions page draws them as branches. One that must make everything again (a timing test, a fresh rebuild) uses
  `-f from=new:films/<id>`: from scratch, but still drawn as a branch of that film (plain `from=new` shows nowhere). Promotion replaces the film with one experiment (no merge), so to combine two
  directions, run a new experiment from the better one with the other's change. A run makes one version, at its end. Unsaved changes in the studio (the film's draft, shown by
  `store history`) are not in any version, so no run sees them: if a film has one, tell the owner before iterating. Record a verdict (`store mark`, or the studio's History view). Promote one into `films/` only when
  the owner says so ("promote it if it passes" counts). Never delete anything from the bucket.
- **Stories must be free to use.** Public-domain tales only (Aesop, Grimm, Andersen, Perrault, Kipling's *Just So
  Stories*, Chinese myths), from translations published before 1931 or retold in our own words. No modern characters
  or franchises (e.g. Llama Llama), and nothing from studio versions (Disney names, designs, songs, plot changes).
  Paperwing's `pilot-caterpillar` retells Eric Carle's *The Very Hungry Caterpillar*: it stays in the private studio
  (the hosted site is behind its sign-in), with Paperwing's prompts naming Eric Carle as the owner wants, but is never
  published. Keep Eric Carle's name and book titles out of anything public (YouTube titles, descriptions, thumbnails,
  published films).

## Gotchas

- skia-python: keep `FontArguments.VariationPosition` coordinates referenced until `makeClone` returns, or the font
  silently stays at its default weight (`canvas.FontBook` checks this).
- libvpx-vp9 with only `-b:v` overshoots ~7× on full films; the export passes `-qmin 4 -qmax 56`.
- GitHub rejects files over 100 MB; the workflow's save step drops them with a warning so paid media still lands.
- Skia on GitHub runners needs `libegl1 libgl1 libfontconfig1` (installed by the workflow).
- A pilot manifest without `"mode": "fresh-rebuild"` keeps the pilot's own five-beat storyboard (old prompts, Kuafu in
  only three beats). Paperwing's current films come from a fresh rebuild (the Director re-run on the manuscript with
  search grounding); use the `*_r3` manifests, which do that, to match them.
- Omni sometimes ignores the keyframe as frame 0 and drifts off-model late in long multi-character clips. Inspect
  every clip (keyframe vs frames at 0/35/65/97 %) before calling a film done.
- Since Dec 2026 Omni occasionally refuses a clip with `400 : Interpolation duration 12 seconds exceeds maximum
  duration 10 seconds`, though it accepts the same kind of request at 11–14 s for other beats. It is intermittent: the
  run saves the other clips, and one re-run of the manifest (which asks only for the missing clip) has filled it.

## Next (agreed with the owner, Dec 2026)

- **Storage migration** (`docs/STORAGE.md`): outputs move from the `generated-assets` branch to a private Google Cloud
  Storage bucket (project "Paperwing Animation Production"), saved automatically, with `experiments/` for pipeline
  iterations and promotion to `films/`. Switched on 2026-12-06 (bucket `gen-lang-client-0687362599-paperwing`);
  still to come: a Files view, "Run from this version", reuse of unchanged steps, the Drive delivery copy, and the
  owner's decision on freezing `generated-assets` (STORAGE.md, Status).
- **Milestone 2:** scene-level fix buttons in Paperwing's screens on the hosted site, calling Gemini from Vercel under
  each film's budget (needs Vercel Pro, `GEMINI_API_KEY` in Vercel, Gemini credits). After the storage migration.

## Backlog (proposed in chat, Dec 2026; confirm priorities with the owner)

1. Identity safeguards, opt-in: cap clips near 8 s by splitting longer beats; after each clip, compare sampled frames
   with the character sheets (Gemini) and re-render failures within the budget.
2. Vertical 9:16 Shorts export of each film (60–90 s around its best moment), from the same project.
3. Caption files (`.srt`, English and Chinese) for YouTube tracks, and an export option without burned-in captions.
4. English narration for the Chinese films (a second audio track timed to the same beats).
5. Pilot data fixes as opt-in overrides: redraw 精卫 beat 5 from the generated sheet; put Kuafu in 夸父 beat 4. (A
   fresh rebuild replaces both beats, so this only matters for "smart-complete" pilot runs.)
6. New films from public-domain stories that English-speaking audiences know (custom-story manifests in `runs/`).
