# Paperwing Studio on Vercel

The site: Paperwing Studio's own screens (`paperwing/ui`) over the films in the private storage bucket
(docs/STORAGE.md). The whole site is private: every page and file needs the sign-in (`middleware.ts`), for the view or
the studio password.

- **`/paperwing/`** (`/` opens it, a temporary redirect): every story, a versions page per story, the pipeline's
  screens and the Screening Room. Every change is kept in the film's draft in Google Cloud, and the Drive panel's
  Sync (Paperwing's own, over the bucket) makes it the film's next version.
- Paperwing's Generate, Auto Produce and .mp4 render buttons make films on Google Cloud Run, not on Vercel (no Vercel
  Pro; docs/CLOUD_RUN.md): Auto Produce and the render start the Cloud Run job, with the estimate and the budget shown
  first, and each Generate button calls the Gemini service `paperwing-api` with a ticket the API signs, within the
  film's fix budget. Only the studio password can spend; the view password follows runs.

The API is `api/studio.py` (the Vercel function) over `paperwing/webapp/hosted.py`. ARCHITECTURE.md section 4
describes how it works.

## The live deployment

- **URL:** https://paperwing-studio.vercel.app/
- **Vercel project:** `paperwing-studio` in the ZTW team, linked to `zwangab91/storyvid`. A push to the production
  branch deploys it.
- **Production branch:** `main` (Settings → Git).
- **Set:** `STUDIO_SESSION_SECRET` (random, type Secret), and by the owner `STUDIO_PASSWORD`, `STUDIO_VIEW_PASSWORD`
  and `STUDIO_READ_TOKEN` (random, type Secret; the read token is also a network secret of the `storyvid` Claude Code
  environment). The studio password signs in too.
- **What expires:** the Vercel API token Claude Code sessions use for settings and redeploys (network secret for
  `api.vercel.com`, named "storyvid", expires 2026-12-11; pushes still deploy without it, so renew it only when a
  setting must change). The passwords, the session secret and `STUDIO_READ_TOKEN` never expire; Google Cloud access
  is keyless (one-hour credentials made per use).
- Vercel Authentication protects preview and deployment URLs. Only the production domain is open, and it asks for
  the sign-in.

## Setting up a new project

1. The bucket and its keyless access must exist (`scripts/setup_storage.sh`, docs/STORAGE.md): it trusts this Vercel
   project's production environment.
2. Choose a studio password (long, used nowhere else), and optionally a view password.
3. Create the project in the team, separate from any other project there:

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

In Settings → Security, "Secure backend access with OIDC federation" must be on with issuer mode **Team** (the default
for new projects). Keep the defaults for Fluid compute and the Python version (3.12).

`vercel.json` sets everything else:
- the build: `scripts/build_site.sh` builds Paperwing's screens into `paperwing/ui/dist/paperwing/`.
- redirects: `/` and `/paperwing` to `/paperwing/` (temporary).
- the sign-in gate: `middleware.ts` at the repository root (Vercel Routing Middleware, Node.js) runs before every
  request but `/api/*`. Without the `pw_studio` cookie (or, for a GET, the read token) a page answers the sign-in form.
- the function `api/studio.py`: Python, 60 s maximum. Its bundle leaves out the media pipeline's extras,
  `paperwing/ui`, the manifests, tests and docs.
- rewrites: `/api/*` goes to the function.
- security headers.

### Environment variables (Production)

Add each with type **Secret** (Vercel's current name for what it used to call Sensitive: the value cannot be read back
after saving) and the Production environment.

| Name | Value | Required |
|---|---|---|
| `STUDIO_PASSWORD` | the studio password | yes, for changes; without it the site is read-only |
| `STUDIO_VIEW_PASSWORD` | a second password for viewing only | optional: a sign-in that can look but not change anything (once any password is set, every page and every API call needs a sign-in) |
| `STUDIO_SESSION_SECRET` | 32 or more random characters, e.g. from `openssl rand -hex 32` | recommended |
| `STUDIO_READ_TOKEN` | 32 or more random characters | optional: lets Claude Code sessions read films (`python -m paperwing.store --studio`) without a password |
| `STUDIO_REPO` | `zwangab91/storyvid` | optional: where Paperwing's pilot art is read from (default: the project's Git repository) |
| `STUDIO_FOLDERS` | e.g. `pw_*` (comma-separated patterns) | optional: which films to list (default: every film); an experiment is listed when its id or the film it was made from matches |

Changing `STUDIO_PASSWORD`, `STUDIO_VIEW_PASSWORD` or `STUDIO_SESSION_SECRET` signs everyone out. Redeploy after
changing a variable.

## The bucket

The site lists the films and experiments in the bucket named by `paperwing/store.json` and serves their media through
signed links (each made for a 6-hour step and valid for 12 hours from its start, so a link handed out works for 6 to
12 more hours and a page reload in that time gets the same one). Changes are kept in the film's draft and saved as
versions (Sync, Save Version, a restore, a promotion). Before saving a version the site checks that no run of the film
is going: it asks Cloud Run for an execution saving to that film (a refusal because Cloud Run is not set up counts as
none), then the bucket for an open run checkpoint, which a run writes from its first paid file on.

- **No key in Vercel.** The function signs in to Google Cloud with the Vercel OIDC token of each request, which
  `scripts/setup_storage.sh` trusts for this project's production environment only (as the `paperwing-store`
  service account; `scripts/setup_cloud_run.sh` lets it start the Cloud Run job with a run's inputs and read Cloud
  Run's executions and logs). The same account signs the Gemini service's tickets (IAM signBlob, as for media links),
  so no secret is shared between Vercel and Cloud Run.
- **Nothing is readable without a sign-in.** The bucket is private, but the signed links work for anyone who has
  them, so the site must not show them to everyone: once a password is set, `middleware.ts` locks every page and the
  API refuses every call without a sign-in (or, for a GET, the read token), `POST /api/ui/load` and `/api/ui/plan`
  included, since they answer whole films.
- Preview deployments are not trusted by the bucket; they show an error instead of the films.
- **Claude Code sessions** read through `GET /api/films`, `/api/projects/<key>/history` and
  `/api/projects/<key>/record` (a version with a signed link per file) with `Authorization: Bearer
  <STUDIO_READ_TOKEN>`. The token only reads. Store the same value as a network secret of the Claude Code environment
  for host `paperwing-studio.vercel.app`, so it never appears in a chat.

## Trying it locally

```bash
bash scripts/build_site.sh
```

```bash
PAPERWING_GCS_TOKEN=$(gcloud auth print-access-token) STUDIO_PASSWORD=… python -m paperwing studio
```

serves the built pages and the API on http://127.0.0.1:8765 over the bucket, laid out as on Vercel (`/` opens
`/paperwing/`). The token must belong to an account that can read the bucket and sign blobs as `paperwing-store`.
Without `STUDIO_PASSWORD` it is read-only. For work on the screens themselves, `(cd paperwing/ui && npm run dev)`
serves them with Vite and proxies `/api` to `PAPERWING_API` (default `http://127.0.0.1:8765`). The Generate buttons go
to the Gemini service at Cloud Run's address; `PAPERWING_SERVICE_URL=http://127.0.0.1:8080` points them at a local one
(`GEMINI_API_KEY=… PAPERWING_GCS_TOKEN=… python -m paperwing.service --port 8080`, which pays Gemini).
