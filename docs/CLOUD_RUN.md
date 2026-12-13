# Film runs on Google Cloud Run

Paperwing films are made by a **Cloud Run job**, `paperwing-run`, in the "Paperwing Animation Production" project
(us-east1, beside the bucket). It is the only place paid runs happen: a run starts in about 10 seconds, and the job's
machine is sized for the export (4 vCPU, 8 GiB: a 65-second film exports in about 2 minutes). GitHub Actions builds
and deploys the job and starts manifest runs (`.github/workflows/cloud-run.yml`, which a Claude Code session
dispatches); the site starts runs too, from Paperwing's Auto Produce and the Screening Room's .mp4 render. The site's
Generate buttons (one scene at a time) go to a **Cloud Run service**, `paperwing-api`, made from the same image
(below). The films themselves never touch GitHub.

## What a run does

`paperwing/job.py` makes one Paperwing manifest's film:

1. **Load.** An unfinished checkpoint of the same film (a run that died before its save) first, so nothing paid is
   paid for again; else the film's latest version; else, for an experiment, the version it starts from. A film with
   no version in the bucket is refused unless the run says `NEW=true` (`from=new` in the workflow), so a typo
   in a manifest's name does not pay for a whole film.
2. **Run** `python -m paperwing make <manifest>` (budget, time limit, export, dubs), while `store.watch` uploads each
   paid file as it lands and keeps the run's checkpoint.
3. **Save** the run as one version (three tries), then the Library card's preview copy. A run that fails still saves
   what it made, then exits with an error.

Before loading, a run checks that no other execution of the job is making the same film; two would both pay and then
race to save. Cancelling an execution stops the run with SIGTERM; its checkpoint keeps every paid file, and running the
same inputs again carries on from it.

**Inputs** are the job's environment, set per run (`paperwing/cloudrun.py`, `check_inputs`): `MANIFEST` (a file in
`paperwing/runs/`, baked into the image), `AREA` (`films` or `experiments`), `EXPERIMENT`, `FROM` (`films/<id>[@N]`,
`experiments/<id>[@N]`, `new`, `new:films/<id>[@N]` or `new:experiments/<id>`), `NOTE`, `PAPERWING_STAGES`,
`PAPERWING_RETAKE` (beats whose clips to make again, e.g. `8`), `PAPERWING_REMAKE` (what to make again for the whole
film, e.g. `sheets keyframes`), `PAPERWING_CLIPS` (how the clips are asked for: `heroic`,
`native`; for experiments only, none adopted; docs/ARCHITECTURE.md, Deviations), `PAPERWING_REVIEW`, `PAPERWING_BEATS`
(how many beats a new storyboard is asked for: `story`, as many as the story text needs, or 5–60; Deviations),
`DRY_RUN`, `NEW`. A run the site starts names the film instead of a manifest: `FILM`, `BUDGET_USD` (what this run may
spend), `MODE` (`smart-complete` or `fresh-rebuild`), `PAPERWING_PARALLEL`, `PAPERWING_BEATS` (the dialog's Film
length), `MINUTES` (default 150) or `EXPORT_ONLY=true` (render the film, no paid call); the job writes its manifest
after loading the film. The image, the service account and `GEMINI_API_KEY` (from Secret Manager) are the job's own; a
run cannot change them, and the image's entrypoint is fixed.

## Starting and following runs

```bash
# from a Claude session or anywhere with GitHub access: the workflow (deploys the ref first if the job runs
# other pipeline code), starts the run and ends at once; dry_run defaults to true (the estimate only)
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_red_r3.json -f dry_run=false
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_red_r3.json \
  -f area=experiments -f experiment=red-warm-light -f note="warmer key light" -f dry_run=false
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_tortoise_r3.json \
  -f area=experiments -f experiment=tortoise-r3-fresh -f retake=8 -f dry_run=false   # beat 8's clip again
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_kuafu_r3.json -f area=experiments \
  -f experiment=kuafu-heroic -f from=films/pw_kuafu_r3 -f retake="1 3" -f clips=heroic -f dry_run=false
gh workflow run cloud-run.yml --ref <branch> -f task=deploy     # deploy only
gh workflow run cloud-run.yml --ref <branch> -f manifest=paperwing/runs/pw_kuafu_r3.json -f area=experiments \
  -f experiment=kuafu-try -f review=on -f dry_run=false   # then the automatic review (review=only: just the review)
gh workflow run cloud-run.yml -f task=mark -f experiment=red-warm-light -f verdict=pass -f note="..."
gh workflow run cloud-run.yml -f task=mark -f experiment=red-warm-light -f verdict=fail -f marked_by=claude  # Claude's
gh workflow run cloud-run.yml -f task=promote -f experiment=red-warm-light -f film=pw_red_r3
gh workflow run cloud-run.yml -f task=take -f area=experiments -f experiment=red-warm-light -f retake="3@1 8@2" \
  -f marked_by=claude                                # put back beat 3's clip of v1 and beat 8's of v2
# with Google credentials (Cloud Shell: PAPERWING_GCS_TOKEN=$(gcloud auth print-access-token))
python -m paperwing.cloudrun start paperwing/runs/pw_red_r3.json [--area experiments --experiment ID --from REF \
  --note TEXT --stages "videos" --retake "8" --clips heroic --review on --dry-run --new]
python -m paperwing.cloudrun list | status <execution> | logs <execution> | wait <execution> | cancel <execution>
```

`from=new` in the workflow also starts a *film* with nothing in the bucket (`--new`); an experiment's
`from=new:films/<id>[@N]` (`--from new:films/<id>`) starts it from scratch as a branch of that version. The workflow's
start step prints the execution's link in the Cloud console. A run's progress is also visible in the bucket as it goes
(the checkpoint), and every version it saves names the execution (`by`, with a link to it in the Cloud console) and
the commit it ran. While a run of a film is going, the site holds any save to that film (docs/VERCEL.md).

The same workflow records an experiment's verdict and note (`task=mark`) and promotes an experiment into its film
(`task=promote`, only when the owner says so; refused while the film is locked as Golden Master on the site), with
`python -m paperwing.store` signed in as the storage account, so a Claude Code session needs no Google credentials or
site password for either. It also puts back clips that beats had in earlier versions (`task=take`, `retake` as
beat@version, or `13@2k` for the clip and the keyframe it opened on: `python -m paperwing.store take`, the Library's
Restore by beat), as a new version whose film the next
run renders, so a session that retakes beats over several rounds keeps the best clip each one has had; it is refused
while an official film is locked. A verdict records who gave it: the dispatching account, or with `marked_by=claude`
"Claude, dispatched by <account>"; a Claude session always passes `marked_by=claude`, so the versions page never shows
its verdicts as the owner's.

`review` (`on`, `free`, `only`, `again`, `pairs`, `off`; empty: the manifest's `"review"`) runs the automatic review
(paperwing/review.py, ARCHITECTURE.md section 4): after the run, or, with `only`, on the film or experiment as it is and
nothing else. `again` asks the clip judge again about every clip and `pairs` judges each clip beside the same beat's in
the manifest's `"compare_with"` version, both on the film as it is (measuring the judges; CLAUDE.md). Its summary shows
on the versions page as "Automatic check: ...".

## Runs from the site

Signed in with the studio password (the view password only follows runs), Paperwing's own buttons start the job:

- **Auto Produce** (Run Full Pipeline): a dialog shows what the run would make and pay for (the estimate, the
  automatic review, what the film has spent), and asks for a budget (suggested a third above the estimate, at most
  $100), whether to run the review and whether to overlap calls three at a time. The film's unsaved changes are saved
  as a version first, then the job runs the film with `FILM` and `BUDGET_USD` and saves its next version at the end.
  The page shows each step as the run's checkpoint fills in, what it has spent, its log's last lines and a link to the
  execution; leaving the page leaves it going, and Stop (asked first) cancels the execution. A film runs one run at a
  time.
- **Render Film (.mp4)** in the Screening Room: `EXPORT_ONLY=true`, the film rendered from its clips (no Gemini call),
  kept with a new version.

## The Gemini service (Generate buttons)

`paperwing-api` (`paperwing/service.py`) answers Paperwing's `/api/pipeline/<step>` calls for one scene at a time (a
keyframe, a clip, a voice, a sheet, a cue, a storyboard): the same request Paperwing's server sends, one Gemini call
per press, the result saved as one of the film's files in the bucket. The browser calls it directly with a ticket the
site signs for one film and one signed-in editor (20 minutes); Cloud Run's own sign-in check is off for it, because
a browser cannot sign in to Cloud Run. Each film's fixes share a budget ($5 until changed on the site, at most $50;
`renders/fixes/<area>/<film>.json`): a press is refused if its estimate does not fit, and recorded at its real price.
No tickets are given while a run of the film is going. The service runs as `paperwing-run` with the Gemini key from
Secret Manager; 1 vCPU, 2 GiB, up to 2 instances, none while idle; a request may take up to an hour (Omni clips).
Its logs: Cloud console, Cloud Run, `paperwing-api`, Logs.

## Deploying

`.github/workflows/cloud-run.yml` builds `cloudrun/Dockerfile` (Python 3.12, ffmpeg, Skia, Paperwing's fonts, the
pipeline and the manifests: about 1.3 GB), checks the image (imports, fonts, ffmpeg), pushes it to Artifact Registry,
copies the repository secret `GEMINI_API_KEY` into Secret Manager when it changed (the job carries a 16-character
fingerprint of the key as a label to tell), and points the job at the new image with these settings: 1 task, no
retries (re-running the same inputs is the retry, and pays for nothing twice), 3-hour task timeout (the manifest's
`minutes` stops a run long before), 4 vCPU, 8 GiB (Cloud Run has no disk; the film's files, a few hundred MB, live in
memory). It runs on every push to `main` that changes the pipeline, and before a run of the same workflow whenever
the job's commit and the run's ref differ in the files the image is built from (`python -m paperwing.cloudrun
needs-deploy`), and on its own with `task=deploy`. The job is labelled with the commit it runs, and `cloudrun start`
prints it. The same deploy points the service `paperwing-api` at the image (`python -m paperwing.service`), once the
setup below has made it; until then it says so in a notice and deploys the job alone. When the repository has the
secret `FAL_KEY` (optional: only a manifest's `"clip_model"`, or an `"image_model"` of `fal:<name>`, uses it, `paperwing/fal.py`; the models are listed in `paperwing/models.toml`), the deploy copies it into
the secret `fal-api-key` the same way (fingerprint label `fal-key`) and gives it to the job as `FAL_KEY`; if that
secret is not there yet, it says so in a warning and deploys without it.

## One-time setup (the project owner)

`scripts/setup_cloud_run.sh`, in Google Cloud Shell, after `setup_storage.sh`. It is safe to run again. It turns on
Cloud Run, Artifact Registry, Secret Manager and Logging, and creates:

| What | Who | Can do |
|---|---|---|
| Image repository `paperwing` | | keeps the 3 newest images; older ones go after 7 days |
| Secret `gemini-api-key` | | filled by the deploy workflow, never typed or shown |
| Secret `fal-api-key` | | likewise, from the repository secret `FAL_KEY` when there is one |
| Job `paperwing-run` (a placeholder until the first deploy) | runs as `paperwing-run` | the bucket as `paperwing-store` has it (read, add, replace `renders/` only), read the Gemini key, read Cloud Run |
| Service `paperwing-api` (a placeholder until the next deploy) | runs as `paperwing-run`; anyone may call it (Cloud Run's sign-in check off), the service refuses calls without the site's ticket | `paperwing-run` may also sign links to the bucket's files as itself |
| Service account `paperwing-deploy` | GitHub Actions runs of the repository only (keyless) | push images, update the Cloud Run job and service, add versions of the Gemini and fal.ai keys |
| `paperwing-store` (the storage identity of GitHub Actions and the site) | | start `paperwing-run` with a run's inputs (this job only), read Cloud Run and its logs |
| Budget alert "Paperwing Cloud Run" | billing admins | emails at 50/90/100 % of $5 a month |

Its settings are already in `paperwing/store.json` (`"cloudRun"`); nothing is pasted back.

## Cost

Cloud Run jobs bill per second of CPU and memory while a task runs; the service bills only while it answers a request
(a keyframe: seconds; a clip: a few minutes, about a cent). A whole film run (10–25 minutes) uses about
2,400–6,000 vCPU-seconds and 4,800–12,000 GiB-seconds, about 5–15 cents at list prices; the monthly free tier
(240,000 vCPU-seconds, 450,000 GiB-seconds) covers roughly 40 such runs. Images cost a few cents a month in Artifact Registry.
The Gemini calls cost what they cost anywhere, and each manifest's `budget_usd` caps them as before.

## Status

- Built and tested offline (`tests/test_cloudrun.py`); the image builds and exports a real film identical frame for
  frame to the render GitHub Actions made before runs moved here.
- Live since 2026-12-08: the owner ran `setup_cloud_run.sh` (the bucket's existing conditional binding made gcloud
  ask for a condition on the run account's two plain bucket roles; the script now passes `--condition=None`). The first
  deploy pushed the image, put the Gemini key into Secret Manager (version 1) and updated the job; a dry run started
  from GitHub (execution `paperwing-run-5chvc`) ran in about 12 s end to end.
- Milestone 2 (the owner chose Cloud Run over Vercel Pro on 2026-12-07), built 2026-12-09: the site's Auto Produce
  and .mp4 render start this job, and its Generate buttons go to the service `paperwing-api`. The owner ran
  `setup_cloud_run.sh` again on 2026-12-09 (it added the service and lets `paperwing-run` sign links) and the next
  deploy put the pipeline in it (revision `paperwing-api-00002`): it has the key, answers the site's preflight only,
  and refuses calls without a ticket, with a forged one, or from another site's page. The site's part went live
  with `main` (`cde99da`) on 2026-12-09; that push redeployed the job and the service (revision `paperwing-api-00003`),
  and the same checks passed again on it.
  Its first try stopped on Google's "Quota exceeded" (429) for project 618104708054: gcloud in Cloud Shell counts calls
  against a shared project unless told otherwise. The script now counts them against this project
  (`CLOUDSDK_BILLING_QUOTA_PROJECT`, for the script only) and tries a call refused as over quota again.
  Tested offline (`tests/test_runs.py`, `tests/test_service.py`) and in a local copy of the site with the real pages,
  a fake bucket, a fake Gemini and a fake Cloud Run.
