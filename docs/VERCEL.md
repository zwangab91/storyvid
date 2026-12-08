# Paperwing Studio on Vercel

The studio web app, hosted. It reads the films in the private storage bucket (`STUDIO_STORE=gcs`, docs/STORAGE.md;
without it, the project folders on the `generated-assets` branch). The whole site is private: every page and file
needs the sign-in (`middleware.ts`), for the view or the studio password.

- **`/paperwing/`: Paperwing Studio's own screens** (`paperwing/ui`), the site: `/` opens it (a temporary redirect).
  Every story, a versions page per story, the pipeline; every change is kept in the film's draft in Google Cloud,
  and the Drive panel's Sync (Paperwing's own, over the bucket) makes it the film's next version. Paperwing's paid buttons are off until its server API runs here (needs the owner's setup, below).
- `/classic/`, this repo's earlier studio page (`paperwing/webapp/static`), and `/studio/`, the unified studio of
  early December 2026, are retired: both open `/paperwing/` and neither is built. The earlier page is still the local
  web app (`python -m paperwing studio --projects <dirs>`). Runs are dispatched from a Claude Code session (the
  "Generate assets" workflow) until Paperwing's Generate buttons work here.

The API is `api/studio.py`, `paperwing/webapp/hosted.py` and `paperwing/webapp/github.py`. ARCHITECTURE.md section 4
describes how it works.

## The live deployment

- **URL:** https://paperwing-studio.vercel.app/
- **Vercel project:** `paperwing-studio` in the ZTW team, linked to `zwangab91/storyvid`. A push to the production
  branch deploys it.
- **Production branch:** `claude/stoic-cerf-qloxr6`, set in Settings → Git, because this code is not on `main` yet.
  Runs start on that branch too (`STUDIO_WORKFLOW_REF` defaults to the deployed branch), and its `assets.yml` already
  has the `run-name` line. After the owner merges into `main`, set the production branch back to `main`.
- **Set:** `STUDIO_SESSION_SECRET` (random, type Secret), and by the owner `STUDIO_PASSWORD` and `GITHUB_TOKEN`
  (type Secret; the token expires 2027-03-04). Since 2026-12-06 also `STUDIO_STORE=gcs` (the films are read from the
  bucket), and `STUDIO_VIEW_PASSWORD` and `STUDIO_READ_TOKEN` (random, type Secret; the owner was given both, and the
  read token is a network secret of the `storyvid` Claude Code environment). The studio password signs in too.
- **What expires:** `GITHUB_TOKEN` (2027-03-04; the app warns 14 days ahead), and the Vercel API token Claude Code
  sessions use for settings and redeploys (network secret for `api.vercel.com`, named "storyvid", expires 2026-12-11;
  pushes still deploy without it, so renew it only when a setting must change). The passwords, the session secret and
  `STUDIO_READ_TOKEN` never expire; Google Cloud access is keyless (one-hour credentials made per use).
- Vercel Authentication protects preview and deployment URLs. Only the production domain is open, and it is
  read-only without the password.

## Before the first deploy


1. Merge the branch with this code into `main`. The production deployment and the workflow both need:
   - `api/` and `vercel.json` (for the deployment);
   - the `run-name` line in `.github/workflows/assets.yml`. The app reads each run's manifest from its title, so it
     can show the run's status and hold edits to that folder until the run has saved. Runs started before the merge
     have no such title, so the app does not show them.
2. Create a fine-grained personal access token at github.com → Settings → Developer settings → Fine-grained tokens:
   - **Resource owner:** `zwangab91`.
   - **Repository access:** Only select repositories → `zwangab91/storyvid`.
   - **Repository permissions:**
     - Contents: Read and write (to commit edits to `generated-assets`).
     - Actions: Read and write (to start runs and read their status and logs).
     - Metadata: Read-only (GitHub adds it).
   - **Expiration:** 90 days. Put a reminder in your calendar to replace it.

   A fine-grained token cannot be limited to one branch. If you want `main` safe from it, add a branch ruleset on `main`
   (Settings → Rules → Rulesets) that blocks direct pushes.
3. Choose a studio password. It must be long and must not be used anywhere else.

## Vercel project

Create a new project in the team, separate from any other project there. Use these settings:

| Setting | Value |
|---|---|
| Git repository | `zwangab91/storyvid` |
| Project name | `paperwing-studio` |
| Root Directory | leave empty (the repository root: `vercel.json` and `api/` are there) |
| Framework Preset | Other |
| Build Command | leave empty (`vercel.json` sets `bash scripts/build_site.sh`) |
| Install Command | leave empty (`vercel.json` sets `npm ci` in `paperwing/ui`; the Python runtime installs `api/requirements.txt`, which is only `requests`) |
| Output Directory | leave empty (`vercel.json` sets `paperwing/ui/dist`) |
| Production Branch | `main` |

`vercel.json` sets everything else:
- the build: `scripts/build_site.sh` builds Paperwing's screens into `paperwing/ui/dist/paperwing/`.
- redirects: `/`, `/studio`, `/studio/`, `/classic`, `/classic/` and `/classic/*` to `/paperwing/` (temporary), and `/paperwing`
  to its trailing-slash URL.
- the sign-in gate: `middleware.ts` at the repository root (Vercel Routing Middleware, Node.js) runs before every
  request but `/api/*`. Without the `pw_studio` cookie (or, for a GET, the read token) a page answers the sign-in form.
- the function `api/studio.py`: Python, 60 s maximum. Its bundle leaves out the media pipeline, `paperwing/ui`,
  tests and docs.
- rewrites: `/api/*` goes to the function.
- security headers.

Keep the defaults for Fluid compute and the Python version (3.12).

### Environment variables (Production)

Add each with type **Secret** (Vercel's current name for what it used to call Sensitive: the value cannot be read back
after saving) and the Production environment.

| Name | Value | Required |
|---|---|---|
| `STUDIO_PASSWORD` | the studio password (type Secret) | yes, for edits and runs; without it the app is read-only |
| `GITHUB_TOKEN` | the fine-grained token (type Secret) | yes, for runs (and for edits on `generated-assets`), and for GitHub's higher API limit; over the bucket it is also how a save learns that a run is going |
| `STUDIO_SESSION_SECRET` | 32 or more random characters (type Secret), e.g. from `openssl rand -hex 32` | recommended |
| `STUDIO_REPO` | `zwangab91/storyvid` | optional (default: the project's Git repository) |
| `STUDIO_VIEW_PASSWORD` | a second password for viewing only | optional: a sign-in that can look but not change anything (once any password is set, every page and every API call needs a sign-in) |
| `STUDIO_FOLDERS` | e.g. `pw_*` (comma-separated patterns) | optional: which folders to list (default: every folder with a `project.json`); an experiment is listed when its id or the film it was made from matches |
| `STUDIO_WORKFLOW_REF` | e.g. `main` | optional: the branch runs start on (default: the deployed branch) |
| `STUDIO_STORE` | `gcs` | set once the films are in the bucket: read and edit them there instead of on `generated-assets` |
| `STUDIO_READ_TOKEN` | 32 or more random characters (type Secret) | optional: lets Claude Code sessions read films (`python -m paperwing.store --studio`) without the view password |
| `STUDIO_RUNNER` | `cloud-run` or `github` | optional: where runs go (default: the Cloud Run job, docs/CLOUD_RUN.md, when the films are in the bucket and `paperwing/store.json` has its `"cloudRun"` settings; else GitHub Actions) |

Changing `STUDIO_PASSWORD`, `STUDIO_VIEW_PASSWORD` or `STUDIO_SESSION_SECRET` signs everyone out. Redeploy after
changing a variable.

## After the deploy

1. Open the production URL: it asks for a password, then opens Paperwing's gallery (`/paperwing/`).
2. Sign in with the studio password.
3. A free check of the workflow: dispatch a manifest with `dry_run=true` (CLAUDE.md, Commands). It makes no Gemini
   calls. Report each film's cost from its `spend.json` as usual.

## When the token expires

The app shows a banner from 14 days before the token expires (it reads the date from GitHub's replies). To renew:
open the token on GitHub (Settings → Developer settings → Fine-grained tokens → paperwing-studio), press **Regenerate
token**, paste the new value into `GITHUB_TOKEN` in Vercel, and redeploy. If it does expire first, nothing is lost: the
app stays viewable, runs (and, on `generated-assets`, edits) turn off with a banner saying why, edits over the bucket
go on, and runs already started in Actions finish (they
use the workflow's own token, not this one). Paid generation never uses this token; its key is the repository secret
`GEMINI_API_KEY`.

## The storage bucket (`STUDIO_STORE=gcs`)

With `STUDIO_STORE=gcs` the app lists the films and experiments in the bucket named by `paperwing/store.json`, serves
their media through signed links (each made for a 6-hour step and valid for 12 hours from its start, so a link
handed out works for 6 to 12 more hours and a page reload in that time gets the same one), saves each edit as the
film's next version, and adds Versions & History (restore, verdict, note, promote) to the API (Paperwing's screens use
them from each film's versions page). Edits need only the studio password. Runs go to the Cloud Run job
(docs/CLOUD_RUN.md), started with the function's own Google identity (no `GITHUB_TOKEN`; `scripts/setup_cloud_run.sh`
lets `paperwing-store` start that one job and read its runs and logs); with `STUDIO_RUNNER=github` they go to the
workflow and need `GITHUB_TOKEN`. Before saving a version (Save Version, Sync, a restore, a promotion) the app checks
that no run of the film is going: on Cloud Run it asks Cloud Run (a refusal because Cloud Run is not set up yet counts
as no run there), then the bucket; with `GITHUB_TOKEN` it asks GitHub (and if GitHub does not answer, the save waits: 503, the changes stay
in the draft); without a token, or with one GitHub refuses, it looks for the run's checkpoint in the bucket instead,
which a run writes from its first paid file on.

- **No key in Vercel.** The function signs in to Google Cloud with the Vercel OIDC token of each request, which
  `scripts/setup_storage.sh` trusts for this project's production environment only. In Settings → Security, "Secure
  backend access with OIDC federation" must be on with issuer mode **Team** (the default for new projects).
- **Nothing is readable without a sign-in.** The bucket is private, but the signed links work for anyone who has
  them, so the site must not show them to everyone: once a password is set, `middleware.ts` locks every page and the
  API refuses every call without a sign-in (or, for a GET, the read token), `POST /api/ui/load` and `/api/ui/plan`
  included, since they answer whole films.
- Preview deployments are not trusted by the bucket; they show an error instead of the films.
- **Claude Code sessions** read through `GET /api/projects/<key>/record` (a version with a signed link per file) with
  `Authorization: Bearer <STUDIO_READ_TOKEN>`. The token only reads: it never edits or runs. Store the same value as
  a network secret of the Claude Code environment for host `paperwing-studio.vercel.app`, so it never appears in a
  chat.

## What to know

- On `generated-assets` the repository is public, so the media files are public too. The sign-in hides
  the app, not the files. In the bucket they are private.
- Clip frames are the clips themselves, paused at 0, 35, 65 and 97 % in the browser.
- Videos up to 20 MB play from cdn.jsdelivr.net. Films over 20 MB play through the app's own `/api/media` proxy, in
  4 MB pieces. GitHub's raw host labels video as a download, which Safari may refuse.
- Runs and exports use GitHub Actions minutes and, when not a dry run, Gemini spend up to the manifest's budget.
- To try the hosted app without deploying:

  ```sh
  STUDIO_PASSWORD=… GITHUB_TOKEN=… python -m paperwing studio --github
  ```

  Without the two variables it is read-only. Once the pages are built (`bash scripts/build_site.sh`) it serves
  Paperwing's screens at `/paperwing/` (which `/`, `/studio/` and `/classic/` open); before that, the classic page at
  `/`.
