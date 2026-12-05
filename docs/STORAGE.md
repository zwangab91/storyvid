# Long-term storage for pipeline outputs

Agreed with the owner in chat, December 2026. **Not implemented yet.** This is the spec the implementation follows; when
it lands, ARCHITECTURE.md section 8 describes what was built and this file keeps the reasons.

## Why change

Today every run commits its outputs to the `generated-assets` branch of this (public) repository. That does not scale:

- git keeps every version forever, so a re-rendered clip never frees space, and removing files means rewriting history;
- GitHub wants repositories under about 5 GB and refuses files over 100 MB; the branch was 2.1 GB in December 2026
  (26 folders), and a finished film's folder is 50–155 MB;
- the repository is public, so every output is public: unreleased films, failed experiments, prompts, costs.

**The rule:** the repository holds code, docs, tests and the manifests that define a film (story, settings, budget).
Generated outputs live in object storage.

## The store

- **Google Cloud Storage** (recommended; Cloudflare R2 was the runner-up), one bucket, in the Google Cloud project of
  the Gemini key.
- **Private** (recommended). The studio hands out short-lived signed links, so the site needs its view password
  (`STUDIO_VIEW_PASSWORD`) too: a private bucket is only as private as the site that links into it. Publishing is a
  deliberate step (YouTube; optionally a public showcase area that only promoted films are copied into).
- **Keyless access.** GitHub Actions (Workload Identity Federation) and the Vercel function (Vercel OIDC) get
  short-lived credentials; no long-lived key in any secret. Claude Code sessions read through the studio's API or a
  read-only credential.
- Code reaches it through the existing storage interface (`model.ProjectFolder`, which has a local and a GitHub
  implementation today): a third implementation for the bucket, used by the workflow, the hosted app and local runs.

## Layout

```text
films/<film-id>/          official results, kept forever; the gallery shows only these
experiments/<run-id>/     pipeline iterations; their own tab in the studio
notebook/                 one small entry per experiment (kept forever)
```

- A film's id is its manifest name today (`pw_kuafu_r3`); paths are never typed by hand, so nothing can save into
  another film's folder.
- Media files are never overwritten. Names are readable plus a short content hash
  (`media/beat-03-clip-1a2b3c4d.mp4`), so a re-render adds a file, browsers can cache forever, and the console listing
  still makes sense.
- The film's record (`project.json`, the spend ledger, the edit log) is small JSON. Every save is a new version, written
  only if nobody else saved since it was read (a generation precondition), so parallel runs and fix clicks cannot
  overwrite each other.

## Saving and loading

- **Automatic and immediate.** Each paid file is uploaded as soon as it is generated, and the record is saved after
  every step. (Today a run saves only at the end.) There is no Sync button and no path to type.
- **Every save is a checkpoint.** A film's History lists its versions (time, what changed, cost). Restore makes an old
  version current by saving it as a new version, so a restore can be undone. A re-run continues from the latest version
  as today; "Run from this version" starts from an older one.
- **Deliberate actions only:** new film; copy a film to try a variation (new id, refused if taken); restore; promote;
  delete (with confirmation); publish.
- **Paperwing's own screens** keep their look: the Drive path box shows where the film is stored (editing it means
  "save a copy as a new film"); Sync becomes "Saved · version N · time"; Browse opens Paperwing's archive browser,
  filled with the films and their versions from the bucket.

## Takes, iterations and promotion

- **A take** is a fix inside an official film (re-render beat 3's clip). Every paid take is kept; History shows it.
- **An iteration** is a whole run after changing prompts or code (v1–v4 between two official results). Iteration runs
  write to `experiments/` by default, including everything Claude runs while iterating (`/goal`). Each records what
  changed, the code commit, its cost and its quality verdict.
- **Promote** turns an experiment into the next version of an official film. Its files are moved, not regenerated.
  It is a deliberate step: the owner clicks it, or Claude does it only when told "promote it if it passes".
- **Reuse unchanged steps** (opt-in, off by default because it changes Paperwing's orchestration; on for experiments):
  an iteration that changed only the animation prompts reuses the previous iteration's sheets and keyframes instead of
  paying for them again.

## What is kept

| Kind | Examples | Kept |
|---|---|---|
| Paid outputs | storyboard text, voices, character sheets, keyframes, clips, music | every take, forever |
| The film's record | `project.json`, spend ledger, edit log | every version, forever |
| Free to rebuild | rendered films (MP4/WebM), thumbnails, sampled frames, audio mixes | latest only; experiment renders deleted after 30 days |
| Scratch | ffmpeg temp files, downloads, caches | never saved |

Experiments are kept forever too (the owner's choice): storage costs about 0.3 % a year of what the files cost to
generate in Standard, and much less once cold. They are a lab record and labelled data for the automatic quality check
(backlog item 1).

## Retention settings

- **Autoclass on, final class Archive.** Files nobody opens move Standard → Nearline (30 days) → Coldline (90) → Archive
  (365) and stay there; opening one moves it back to Standard. Every class opens in milliseconds; Autoclass has no
  retrieval or minimum-duration fees, only about $0.0025 per 1,000 files a month. Files under 128 KB stay in Standard.
- **Autoclass never deletes.** The only deletion rule: experiment film renders after 30 days (prefix `experiments/`,
  film suffixes). Nothing is deleted for inactivity.
- **Soft delete 30 days**, so a mistaken delete can be restored.
- **Budget alert** on the Google Cloud billing account, e.g. $5 a month, to catch a runaway loop.
- Data lasts as long as the billing account stays in good standing.

## Browsing

- The studio is the main viewer: each film gets a Files view (current version's files with thumbnails, players and
  downloads; older takes under History) and experiments their own tab with filters (film, date, verdict, pinned).
- Google Cloud Console's Storage browser, or Cyberduck / Mountain Duck on a computer, for managing files directly.
- **Drive is a delivery copy, never the store.** When a run finishes an official film, the workflow copies it (with
  thumbnail and captions) to a Drive folder that only the pipeline writes, for watching and sharing on a phone. That
  needs one long-lived Google sign-in for the workflow, approved once by the owner.
- AI Studio's Paperwing keeps its own manual Drive sync, untouched. Its `drive.file` permission only sees files its own
  app created, so the two libraries stay separate; moving a film between them is an explicit one-way copy.

## Migration

1. Add the bucket implementation; point the workflow's save step and the hosted app at it.
2. Copy only the films in use (the four r3 films, about 490 MB), check every file against the branch.
3. Freeze `generated-assets` read-only. Deleting it, or making the repository private to hide what is already public,
   is a separate owner decision: neither can be fully undone.
4. Do this before milestone 2 (scene-level fix buttons in Paperwing's screens), so fixes write to the bucket from the
   start.

## Waiting on the owner

- Confirm Google Cloud Storage (vs R2), private (vs public), and which Google Cloud project.
- Then a one-paste Cloud Shell script creates the bucket (Autoclass to Archive, soft delete, the deletion rule) and the
  keyless access for GitHub Actions and Vercel; this session cannot sign in to Google Cloud.
- Optional: keep MP4 only (halves film storage; YouTube needs only the MP4).
