# Long-term storage for pipeline outputs

Agreed with the owner in chat, December 2026: Google Cloud Storage, private, in the Google Cloud project
"Paperwing Animation Production". **Switched on 2026-12-06**: the owner ran `scripts/setup_storage.sh`, and its
settings are committed as `paperwing/store.json` (bucket `gen-lang-client-0687362599-paperwing`, us-east1). ARCHITECTURE.md section 4
describes what was built; this file keeps the reasons. "Status" at the end lists what is built, what differs from the
plan below, and what is still to come.

## Why a bucket

Until 2026-12-06 every run committed its outputs to the `generated-assets` branch of this (public) repository. That
did not scale:

- git keeps every version forever, so a re-rendered clip never frees space, and removing files means rewriting history;
- GitHub wants repositories under about 5 GB and refuses files over 100 MB; the branch was 2.1 GB in December 2026
  (26 folders), and a finished film's folder is 50–155 MB;
- the repository is public, so every output was public: unreleased films, failed experiments, prompts, costs.

**The rule:** the repository holds code, docs, tests and the manifests that define a film (story, settings, budget).
Generated outputs live in object storage.

## The store

- **Google Cloud Storage** (recommended; Cloudflare R2 was the runner-up), one bucket, in the Google Cloud project of
  the Gemini key.
- **Private** (recommended). The site hands out short-lived signed links, so the site needs its view password
  (`STUDIO_VIEW_PASSWORD`) too: a private bucket is only as private as the site that links into it. Publishing is a
  deliberate step (YouTube; optionally a public showcase area that only promoted films are copied into).
- **Keyless access.** GitHub Actions (Workload Identity Federation), the Vercel function (Vercel OIDC) and the Cloud
  Run job (its own service account) get short-lived credentials; no long-lived key in any secret. Claude Code
  sessions read through the site's API with a read-only token.
- Code reaches it through `paperwing/gcs.py` and `paperwing/store.py`; the site reads and saves a film's version
  through `paperwing/webapp/bucket.py`.

## Layout

```text
films/<film-id>/          official results, kept forever; the gallery shows only these
  versions/000001.json    one record per save: project.json, spend.json, studio.json, review.json (the automatic
                          review, when made), and a map of every file
  media/<stem>.<hash8>.<ext>   content-named files, never overwritten
experiments/<run-id>/     pipeline iterations, laid out the same; shown on their film's versions page
renders/films/<film-id>/        the latest rendered film (MP4/WebM), overwritten by the next render of the film; a
                                promotion or copy puts its render beside it (<stem>.<hash8>.mp4), never over it
renders/previews/<sha16>/       a rendered film's small copy and storyboard for the Library cards, named by its content
renders/experiments/<run-id>/   the same for experiments; deleted after 30 days
renders/drafts/films/<film-id>.json        the site's unsaved changes to a film (its draft), replaced as you edit
renders/checkpoints/<area>/<id>.json      a running run's progress, until its end saves it as one version
renders/locks/films/<film-id>.json         Lock as Golden Master (every version the site would save is refused)
renders/current/films.json                 which film each story opens as, after a Sync to a new folder or a Load
renders/fixes/<area>/<id>.json             what the film's Generate buttons may spend and have spent (its fix budget)
archive/<name>/<path>     files kept as a record that the public repository may not hold (a calibration's clips and
                          pages), each written once with its sha256 and never replaced; not shown on the site
```

- A film's id is its manifest name today (`pw_kuafu_r3`). The one path typed by hand is the Story Folder in the
  site's Google Cloud panel: a new name saves a copy there as a new film, another film of the same story gets its
  next version, and a folder holding another story is refused, so nothing can save into another story's film.
- Media files are never overwritten. Names are readable plus a short content hash
  (`media/beat-03-clip.1a2b3c4d.mp4`), so a re-render adds a file and the console listing still makes sense. Files
  saved since December 7, 2026 carry `Cache-Control: private, max-age=43200, immutable`, so a browser keeps each for
  as long as the signed link it came by lives (links change every 6 hours, so it is not forever); older files have
  none and are asked for again on each view.
- The film's record (`project.json`, the spend ledger, the edit log) is small JSON. Every version is written only if
  nobody else saved since it was read (a generation precondition), so parallel runs and fix clicks cannot overwrite
  each other.
- What a Generate button makes (the Gemini service, docs/CLOUD_RUN.md) is saved as one of the film's files at once
  (`media/studio-<kind>-<hash>.<ext>`, never overwritten), so a press is never paid for twice; it joins the film's
  draft when the page saves the change, and its next version from there.
- Drafts, checkpoints, locks, fix budgets and the story pointer are the only records that are replaced: one per film, each holding work that is not a version
  yet. They live under `renders/` because that is the one prefix the service account may overwrite; replaced copies
  stay recoverable for 30 days (soft delete).

## Saving and loading

- **Nothing is lost, automatically.** Each paid file is uploaded as soon as it is generated, and a run's progress is
  kept in its checkpoint as it goes; every change on the site is kept in the film's draft a moment after it is made.
- **A version is a deliberate checkpoint** (decided with the owner, December 2026, so the list stays readable): a run's
  end (one version per run, however many files it made), **Sync** or **Save Version** on the site (with an optional
  name), a restore, a promotion. A film's History lists its versions (time, name, what changed, cost); a run's says what it
  made ("3 clips, 1 music cue") and what failed ("scene 3 clip failed: refused by the safety filter"). Restore makes an
  old version current by saving it as a new version, so a restore can be undone; on the site, "Continue from version N"
  starts a draft from it instead, which Save Version then makes the newest. A re-run continues from the latest version
  as before, or from the checkpoint of a run that died before saving; an experiment can start from an older version
  (`from=films/<id>@N`). Runs never read a draft: unsaved changes on the site reach a run once they are saved as a
  version.
- **Deliberate actions only:** a new film (a run with `from=new`), a copy into a new Story Folder, a restore, a
  promotion, a new story text (`store story`). Nothing is ever deleted from the bucket by the code or by Claude.

## Takes, iterations and promotion

- **A take** is a fix inside an official film (re-render beat 3's clip). Every paid take is kept; History shows it.
- **An iteration** is a whole run after changing prompts or code (v1–v4 between two official results). Iteration runs
  write to `experiments/` by default, including everything Claude runs while iterating (`/goal`). Each records what
  changed, the code commit, its cost and its quality verdict.
- **Promote** turns an experiment into the next version of an official film. Its files are moved, not regenerated.
  It is a deliberate step: the owner clicks it, or Claude does it only when told "promote it if it passes". An
  experiment whose result the film already has (promoted before, nothing but a verdict or note since) is not promoted
  again: that would only copy a version the film has; restoring that version goes back to it.
- **Branches.** Several experiments can run at once from the same film (a `/goal` session's subagents, each trying
  one direction): each is its own folder under `experiments/`, started from a film version (`-f from=films/<id>@N`,
  default the latest) or from another experiment (`-f from=experiments/<id>@N`), so they never write over each other.
  An experiment that must make everything again (a timing test, a fresh rebuild) starts from scratch as a branch of a
  version (`-f from=new:films/<id>[@N]`): it reuses none of that version's files, but records it as where it started,
  so the film's versions page shows it. A plain `-f from=new` experiment has no film to hang from and does not appear
  on any versions page.
  The film itself stays one line: promoting an experiment makes the film exactly what the experiment made (versions
  are whole snapshots, not changes), so promoting two parallel experiments keeps only the second. Combining two
  directions means running a new experiment from the better one with the other's change applied; a scene-level merge
  is not built.
- **Reuse unchanged steps** (planned; opt-in, off by default because it changes Paperwing's orchestration):
  an iteration that changed only the animation prompts reuses the previous iteration's sheets and keyframes instead of
  paying for them again.

## What is kept

| Kind | Examples | Kept |
|---|---|---|
| Paid outputs | storyboard text, voices, character sheets, keyframes, clips, music | every take, forever |
| The film's record | `project.json`, spend ledger, edit log | every version, forever |
| Free to rebuild | rendered films (MP4/WebM), thumbnails, sampled frames, audio mixes | latest only; experiment renders deleted after 30 days |
| Records the repository may not hold | `archive/calibration/kuafu-judges-2026-12/`: the calibration pages and their 76 clips | forever, never replaced (`store archive`, the workflow's `task=archive`) |
| Scratch | ffmpeg temp files, downloads, caches | never saved |

Experiments are kept forever too (the owner's choice): storage costs about 0.3 % a year of what the files cost to
generate in Standard, and much less once cold. They are a lab record and labelled data for the automatic quality check
(backlog item 1).

## Retention settings

- **Autoclass on, final class Archive.** Files nobody opens move Standard → Nearline (30 days) → Coldline (90) → Archive
  (365) and stay there; opening one moves it back to Standard. Every class opens in milliseconds; Autoclass has no
  retrieval or minimum-duration fees, only about $0.0025 per 1,000 files a month. Files under 128 KB stay in Standard.
- **Autoclass never deletes.** The only deletion rule: experiment film renders after 30 days (prefix
  `renders/experiments/`). Nothing is deleted for inactivity.
- **Soft delete 30 days**, so a mistaken delete can be restored.
- **Budget alert** on the Google Cloud billing account, e.g. $5 a month, to catch a runaway loop.
- Data lasts as long as the billing account stays in good standing.

## Browsing

- The site is the main viewer: the Library (each story's films, and their History of earlier takes), each story's
  versions page (versions, experiments, Promote) and the Screening Room's download of the rendered film.
- Google Cloud Console's Storage browser, or Cyberduck / Mountain Duck on a computer, for managing files directly.
  The Library's Open in Google Cloud, and the panel's Open after a Sync, go straight to a film's folder there.
- **Drive is a delivery copy, never the store** (planned). When a run finishes an official film, the job copies it (with
  thumbnail and captions) to a Drive folder that only the pipeline writes, for watching and sharing on a phone. That
  needs one long-lived Google sign-in, approved once by the owner.
- AI Studio's Paperwing keeps its own manual Drive sync, untouched. Its `drive.file` permission only sees files its own
  app created, so the two libraries stay separate; moving a film between them is an explicit one-way copy.

## Migration (done 2026-12-06)

The bucket went in before milestone 2 (scene-level fix buttons), so fixes write to it from the start. The four r3
films (about 490 MB) were copied from `generated-assets` and checked file by file; nothing read or wrote the branch
after that. The owner deleted it on 2026-12-11, with what only it held (the first two rounds of the four Paperwing
films, the old puppet pipeline's outputs). It had been public, so clones made before then still have it.

## Status (December 2026)

**Built** (tests: `tests/test_store.py`, `tests/test_site.py`, `tests/test_paperwing_ui.py`,
`tests/test_cloud_library.py`, offline against `tests/gcs_fake.py`):

- `paperwing/gcs.py` (the bucket over Cloud Storage's JSON API, keyless credentials, signed links) and
  `paperwing/store.py` (versions, `pull`, `push`, `watch`, `restore`, `mark`, `story`, promote and copy;
  `python -m paperwing.store --help`).
- Every run is an execution of the Cloud Run job (docs/CLOUD_RUN.md, `paperwing/job.py`), started by the Cloud Run
  workflow (`.github/workflows/cloud-run.yml`): it loads the film's latest version first (or the checkpoint of a run that
  died before saving), saves each paid file as it lands (`Store.watch`) and the run as one version at its end (`store
  push`, also when the run fails or is cancelled). `area: experiments` runs an iteration.
- The site reads and edits films in the bucket: Paperwing's screens keep changes in the film's draft until Sync or
  Save Version, and each film's versions page has Continue from and Promote.
- One version per run: `Store.watch` uploads paid files and keeps a checkpoint; the run's final `store push` saves the
  version; `store resume` carries on from a checkpoint a dead run left, also when a version was saved after it (its
  paid files, spend and project changes are carried onto that version; where both changed the same thing, the saved
  version wins). `store history` also shows a film's unsaved
  draft from the site, so an iteration started from the film can say that it does not include those changes.
- Rehearsed before the switch against copies of the real branch: two r3 films copied in and checked byte for byte, a
  run with the watcher, an experiment reusing its film's files, a dry run that writes nothing.

**Differs from the plan above:**

- No separate `notebook/`: an experiment's note, verdict, parent, code commit and cost live in its own versions, and
  the versions page lists them from there.
- Renders live under their own `renders/` prefix, so the 30-day rule can name experiment renders by prefix alone.
- Paperwing's own screens, now the site, keep Paperwing's Drive panel and Drive Library, over the bucket: Sync (a
  confirm listing the files, then the film's next version; a new Story Folder name saves a copy as a new film),
  "Synced · time" (after a Sync, Open: the folder in Cloud Console), and Browse: the Google Cloud Library of the story
  on screen (its film and any copies) with Open in Google Cloud, History (each scene's earlier keyframes and clips: View, Restore), Lock as Golden Master and Load. Every
  change is kept in the film's draft until a Sync. The story's versions page draws the story as a tree: the film's
  versions on one line, the draft on top (Discard, Save Version, Continue Editing), and each experiment branching off
  the version (or the experiment) it started from, with Promote; "Continue from this version" on an older one. The
  film the pipeline rendered is downloaded in the Screening Room. ARCHITECTURE.md section 4 ("Paperwing's own
  screens: the site").

**Still to come:** a Files view; "Run from this version"; the opt-in "reuse
unchanged steps"; the Drive delivery copy (needs the owner's one-time Google sign-in). Optional: keep MP4 only (halves
film storage; YouTube needs only the MP4).

**Setting it up in a new project:** the owner runs `scripts/setup_storage.sh` once in Cloud Shell (a Claude Code
session cannot sign in to Google Cloud) and passes on the `PAPERWING_STORE {...}` line it prints (bucket and project
names, no secrets), which is committed as `paperwing/store.json`; then `scripts/setup_cloud_run.sh` (docs/CLOUD_RUN.md).
On the Vercel project, set `STUDIO_PASSWORD`, `STUDIO_VIEW_PASSWORD` and `STUDIO_READ_TOKEN` and redeploy
(docs/VERCEL.md), and give Claude Code's environment the read token as a network secret for the site's host, so
sessions can pull films (`python -m paperwing.store --studio`). Elsewhere, set `PAPERWING_STUDIO` (the site's URL, in
place of `--studio`) and `PAPERWING_STUDIO_TOKEN` (the read token, sent as the Authorization header).
