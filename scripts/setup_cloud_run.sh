#!/usr/bin/env bash
# One-time Google Cloud setup for making films on Cloud Run (docs/CLOUD_RUN.md). Run it in Google Cloud Shell
# (https://shell.cloud.google.com), signed in as the owner of the "Paperwing Animation Production" project, after
# scripts/setup_storage.sh:
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/storyvid/claude/stoic-cerf-qloxr6/scripts/setup_cloud_run.sh)
#
# It is safe to run again: every step checks what is already there, and a call Google refuses as over quota is
# tried again. It creates, in that project (us-east1, next to the bucket):
#   - an image repository "paperwing" (Artifact Registry) that keeps the 3 newest images and drops older ones after
#     7 days;
#   - a secret "gemini-api-key" (Secret Manager), empty: the deploy workflow copies the Gemini key into it from the
#     GitHub repository secret GEMINI_API_KEY, so the key is never typed or shown here; and "fal-api-key", likewise
#     from FAL_KEY (optional: a manifest's clip_model asks fal.ai with it);
#   - the job "paperwing-run" (a placeholder until the first deploy puts the pipeline's image in it), which runs as a
#     new service account paperwing-run: the bucket roles the storage account has (read, add, replace renders/
#     only), the Gemini key, and read access to Cloud Run (so a run can see whether another run of its film is
#     going);
#   - the service "paperwing-api" (a placeholder until the next deploy puts the pipeline's image in it): the studio's
#     Generate buttons, one Gemini call per press (paperwing/service.py). It runs as paperwing-run too, which may sign
#     links to the films' files with its own key (it signs as itself, nothing else). Cloud Run's sign-in check is off
#     for it, because the site's pages call it from the browser: each call carries a ticket the site signs for one
#     signed-in editor and one film, and the service refuses calls without one;
#   - a service account paperwing-deploy for the deploy workflow (.github/workflows/cloud-run.yml), usable only by
#     GitHub Actions runs of zwangab91/storyvid (keyless, through the Workload Identity pool setup_storage.sh made): it
#     pushes images, updates the Cloud Run job and service and adds versions of the Gemini key, nothing else;
#   - for the studio and GitHub Actions (the storage account paperwing-store): starting the job with a run's inputs
#     (on this job only), and reading Cloud Run's state and logs, so the studio can show a run's progress;
#   - a $5/month budget alert on Cloud Run spending (emails the billing admins).
# Nothing to paste back: the settings it makes are already in paperwing/store.json ("cloudRun").
set -euo pipefail

PROJECT_NAME="Paperwing Animation Production"
REGION=us-east1
REPO_ID=1471463555                  # zwangab91/storyvid
POOL=paperwing
JOB=paperwing-run
SERVICE=paperwing-api
AR_REPO=paperwing
SECRET=gemini-api-key
FAL_SECRET=fal-api-key  # the fal.ai key (optional: a manifest's clip_model), filled from GitHub's FAL_KEY
RUN_SA_NAME=paperwing-run
DEPLOY_SA_NAME=paperwing-deploy
STORE_SA_NAME=paperwing-store
PLACEHOLDER_IMAGE=us-docker.pkg.dev/cloudrun/container/job:latest
PLACEHOLDER_SERVICE_IMAGE=us-docker.pkg.dev/cloudrun/container/hello:latest

say() { printf '\n== %s\n' "$*"; }

# Google's APIs sometimes answer "Quota exceeded" (429, RESOURCE_EXHAUSTED) for a minute, above all before the calls
# count against this project (below): every gcloud call here waits and tries again, up to 5 times.
gcloud() {
  local err rc i
  err=$(mktemp)
  for i in 1 2 3 4 5; do
    if command gcloud "$@" 2>"$err"; then
      cat "$err" >&2; rm -f "$err"; return 0
    else
      rc=$?
    fi
    if [ "$i" -lt 5 ] && grep -q -e RESOURCE_EXHAUSTED -e "Quota exceeded" "$err"; then
      echo "(Google's API is busy: trying again in $((i * 20)) s)" >&2
      sleep $((i * 20))
      continue
    fi
    cat "$err" >&2; rm -f "$err"; return "$rc"
  done
}

say "Finding the project \"$PROJECT_NAME\""
PROJECT_ID=$(gcloud projects list --filter="name='$PROJECT_NAME'" --format='value(projectId)' | head -1)
if [ -z "$PROJECT_ID" ]; then
  echo "No project named \"$PROJECT_NAME\" is visible to $(gcloud config get-value account 2>/dev/null)." >&2
  echo "Check the account at the top right of Cloud Shell, or edit PROJECT_NAME at the top of this script." >&2
  exit 1
fi
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
gcloud config set project "$PROJECT_ID" >/dev/null
BUCKET="${PROJECT_ID}-paperwing"
RUN_SA="$RUN_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
DEPLOY_SA="$DEPLOY_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
STORE_SA="$STORE_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
POOL_PATH="projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL"
echo "project $PROJECT_ID (number $PROJECT_NUMBER), region $REGION"
gcloud iam service-accounts describe "$STORE_SA" --format='value(email)' >/dev/null 2>&1 || {
  echo "The storage account $STORE_SA is missing: run scripts/setup_storage.sh first." >&2; exit 1; }

say "Turning on the APIs (Cloud Run, Artifact Registry, Secret Manager, Logging, and the ones setup uses)"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com \
  logging.googleapis.com cloudresourcemanager.googleapis.com iam.googleapis.com iamcredentials.googleapis.com \
  cloudbilling.googleapis.com billingbudgets.googleapis.com
# Count this script's calls against this project's own quota, not the shared one gcloud uses by default (which is
# sometimes used up: "Quota exceeded ... for consumer 'project_number:618104708054'"). Only for this script.
export CLOUDSDK_BILLING_QUOTA_PROJECT="$PROJECT_ID"

say "Image repository $AR_REPO"
if gcloud artifacts repositories describe "$AR_REPO" --location="$REGION" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud artifacts repositories create "$AR_REPO" --location="$REGION" --repository-format=docker \
    --description="Paperwing film runs (Cloud Run job images)"
fi
POLICY=$(mktemp)
cat > "$POLICY" <<'EOF'
[{"name": "keep-newest", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 3}},
 {"name": "drop-old", "action": {"type": "Delete"}, "condition": {"tagState": "ANY", "olderThan": "604800s"}}]
EOF
gcloud artifacts repositories set-cleanup-policies "$AR_REPO" --location="$REGION" --policy="$POLICY" --no-dry-run \
  >/dev/null
rm -f "$POLICY"
echo "keeps the 3 newest images; older ones go after 7 days"

say "Secret $SECRET (the deploy workflow fills it from GitHub's GEMINI_API_KEY)"
if gcloud secrets describe "$SECRET" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud secrets create "$SECRET" --replication-policy=user-managed --locations="$REGION"
fi

say "Secret $FAL_SECRET (the deploy workflow fills it from GitHub's FAL_KEY, when the repository has it)"
if gcloud secrets describe "$FAL_SECRET" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud secrets create "$FAL_SECRET" --replication-policy=user-managed --locations="$REGION"
fi

say "Service accounts"
make_sa() {
  if gcloud iam service-accounts describe "$2" --format='value(email)' >/dev/null 2>&1; then
    echo "$2 already there"
  else
    gcloud iam service-accounts create "$1" --display-name="$3"
    sleep 5  # a new account takes a moment to be usable in role bindings
  fi
}
make_sa "$RUN_SA_NAME" "$RUN_SA" "Paperwing film runs (Cloud Run job)"
make_sa "$DEPLOY_SA_NAME" "$DEPLOY_SA" "Paperwing deploys (GitHub Actions)"

say "What a run can do ($RUN_SA): the bucket as the storage account has it, the Gemini key, read Cloud Run"
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$RUN_SA" \
  --role=roles/storage.objectViewer --condition=None >/dev/null
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$RUN_SA" \
  --role=roles/storage.objectCreator --condition=None >/dev/null
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$RUN_SA" \
  --role=roles/storage.objectUser \
  --condition="expression=resource.name.startsWith('projects/_/buckets/$BUCKET/objects/renders/'),title=renders-only,description=Replace the latest film render" \
  >/dev/null
gcloud secrets add-iam-policy-binding "$SECRET" --member="serviceAccount:$RUN_SA" \
  --role=roles/secretmanager.secretAccessor >/dev/null
gcloud secrets add-iam-policy-binding "$FAL_SECRET" --member="serviceAccount:$RUN_SA" \
  --role=roles/secretmanager.secretAccessor >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$RUN_SA" --role=roles/run.viewer \
  --condition=None >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" --member="serviceAccount:$RUN_SA" \
  --role=roles/iam.serviceAccountTokenCreator >/dev/null
echo "and sign links to the films' files as itself (the Gemini service hands them to the studio's pages)"

say "What a deploy can do ($DEPLOY_SA): push images, update the Cloud Run job and service, add versions of the Gemini key"
gcloud artifacts repositories add-iam-policy-binding "$AR_REPO" --location="$REGION" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/artifactregistry.writer >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$DEPLOY_SA" --role=roles/run.developer \
  --condition=None >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" --member="serviceAccount:$DEPLOY_SA" \
  --role=roles/iam.serviceAccountUser >/dev/null
gcloud secrets add-iam-policy-binding "$SECRET" --member="serviceAccount:$DEPLOY_SA" \
  --role=roles/secretmanager.secretVersionAdder >/dev/null
gcloud secrets add-iam-policy-binding "$FAL_SECRET" --member="serviceAccount:$DEPLOY_SA" \
  --role=roles/secretmanager.secretVersionAdder >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL_PATH/attribute.repository_id/$REPO_ID" >/dev/null
echo "only GitHub Actions runs of the repository can act as $DEPLOY_SA"

say "The job $JOB"
if gcloud run jobs describe "$JOB" --region="$REGION" --format='value(metadata.name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud run jobs create "$JOB" --region="$REGION" --image="$PLACEHOLDER_IMAGE" --service-account="$RUN_SA" \
    --tasks=1 --max-retries=0 --task-timeout=10m
  echo "a placeholder: the first deploy (GitHub Actions, Cloud Run workflow) puts the pipeline in it"
fi

say "The Gemini service $SERVICE (the studio's Generate buttons)"
if gcloud run services describe "$SERVICE" --region="$REGION" --format='value(metadata.name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud run deploy "$SERVICE" --region="$REGION" --image="$PLACEHOLDER_SERVICE_IMAGE" --service-account="$RUN_SA" \
    --no-allow-unauthenticated --min-instances=0 --max-instances=1 --quiet
  echo "a placeholder: the next deploy (GitHub Actions, Cloud Run workflow) puts the pipeline in it"
fi
# The studio's pages call it from the browser, which cannot sign in to Cloud Run: the site's ticket is the check.
if gcloud run services update "$SERVICE" --region="$REGION" --no-invoker-iam-check --quiet >/dev/null 2>"${TMPDIR:-/tmp}/invoker.txt"; then
  echo "Cloud Run's sign-in check is off for $SERVICE (calls without the site's ticket are refused by the service)"
else
  cat "${TMPDIR:-/tmp}/invoker.txt"
  echo "turning off the check is not allowed here; letting anyone call it instead (the ticket is still the check)"
  gcloud run services add-iam-policy-binding "$SERVICE" --region="$REGION" --member=allUsers \
    --role=roles/run.invoker >/dev/null
fi

say "What the studio and GitHub Actions can do ($STORE_SA): start $JOB with a run's inputs, follow runs"
gcloud run jobs add-iam-policy-binding "$JOB" --region="$REGION" --member="serviceAccount:$STORE_SA" \
  --role=roles/run.jobsExecutorWithOverrides >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$STORE_SA" --role=roles/run.viewer \
  --condition=None >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$STORE_SA" --role=roles/logging.viewer \
  --condition=None >/dev/null

say "Budget alert on Cloud Run (\$5/month)"
BILLING=$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingAccountName)' 2>/dev/null | sed 's|^billingAccounts/||' || true)
if [ -z "$BILLING" ]; then
  echo "WARNING: the project has no billing account; Cloud Run needs one."
elif gcloud billing budgets list --billing-account="$BILLING" --format='value(displayName)' 2>/dev/null \
     | grep -qx "Paperwing Cloud Run"; then
  echo "already there"
else
  gcloud billing budgets create --billing-account="$BILLING" --display-name="Paperwing Cloud Run" \
    --budget-amount=5USD --filter-projects="projects/$PROJECT_ID" --filter-services=services/152E-C115-5142 \
    --threshold-rule=percent=0.5 --threshold-rule=percent=0.9 --threshold-rule=percent=1.0 \
    || echo "WARNING: could not create the budget alert (it needs Billing Account Administrator); add it later in Billing > Budgets & alerts."
fi

say "Done. Nothing to paste back. These are the settings (already in paperwing/store.json):"
echo "\"cloudRun\": {\"region\": \"$REGION\", \"job\": \"$JOB\", \"service\": \"$SERVICE\", \"registry\": \"$REGION-docker.pkg.dev/$PROJECT_ID/$AR_REPO\", \"secret\": \"$SECRET\", \"runServiceAccount\": \"$RUN_SA\", \"deployServiceAccount\": \"$DEPLOY_SA\"}"
echo
echo "Next: tell Claude it ran. The next deploy (GitHub Actions) builds the image, copies the Gemini key in and"
echo "updates the job and the service; from then on a run starts in a few seconds, and the site's Generate buttons work."
