#!/usr/bin/env bash
# One-time Google Cloud setup for the pipeline's long-term storage (docs/STORAGE.md). Run it in Google Cloud Shell
# (https://shell.cloud.google.com), signed in as the owner of the "Paperwing Animation Production" project:
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/storyvid/claude/stoic-cerf-qloxr6/scripts/setup_storage.sh)
#
# It is safe to run again: every step checks what is already there. It creates, in that project:
#   - a private bucket in us-east1 (near the studio's Vercel region): uniform access, public access blocked, Autoclass
#     down to Archive (nothing is ever deleted for inactivity), deleted files recoverable for 30 days, one deletion rule
#     (experiment film renders after 30 days), and CORS so the studio pages can load media from signed links;
#   - a service account that can read and add files but never delete or overwrite them, except the latest film renders
#     under renders/;
#   - keyless access for that account: GitHub Actions runs of zwangab91/storyvid, and the production deployment of the
#     paperwing-studio Vercel project (both through Workload Identity Federation; no key is created or stored anywhere);
#   - a $5/month budget alert on Cloud Storage spending (emails the billing admins).
# At the end it prints one line of settings (no secrets) to paste back to Claude.
set -euo pipefail

PROJECT_NAME="Paperwing Animation Production"
LOCATION=us-east1
REPO=zwangab91/storyvid
REPO_ID=1471463555
VERCEL_TEAM=ztw
VERCEL_PROJECT=paperwing-studio
SA_NAME=paperwing-store
POOL=paperwing
STUDIO_ORIGIN=https://paperwing-studio.vercel.app

say() { printf '\n== %s\n' "$*"; }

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
SA_EMAIL="$SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
POOL_PATH="projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL"
echo "project $PROJECT_ID (number $PROJECT_NUMBER), bucket gs://$BUCKET"

say "Turning on the APIs (Storage, IAM, token exchange, budgets)"
gcloud services enable storage.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com \
  cloudresourcemanager.googleapis.com cloudbilling.googleapis.com billingbudgets.googleapis.com

say "Bucket gs://$BUCKET"
if gcloud storage buckets describe "gs://$BUCKET" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud storage buckets create "gs://$BUCKET" --location="$LOCATION" --uniform-bucket-level-access \
    --public-access-prevention --enable-autoclass --autoclass-terminal-storage-class=ARCHIVE \
    --soft-delete-duration=30d
fi
tmp=$(mktemp -d)
cat > "$tmp/lifecycle.json" <<'EOF'
{"rule": [{"action": {"type": "Delete"}, "condition": {"age": 30, "matchesPrefix": ["renders/experiments/"]}}]}
EOF
cat > "$tmp/cors.json" <<EOF
[{"origin": ["$STUDIO_ORIGIN", "http://127.0.0.1:8765", "http://localhost:5173", "http://localhost:4173"],
  "method": ["GET", "HEAD"],
  "responseHeader": ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"],
  "maxAgeSeconds": 3600}]
EOF
gcloud storage buckets update "gs://$BUCKET" --enable-autoclass --autoclass-terminal-storage-class=ARCHIVE \
  --soft-delete-duration=30d --lifecycle-file="$tmp/lifecycle.json" --cors-file="$tmp/cors.json"

say "Service account $SA_EMAIL"
if gcloud iam service-accounts describe "$SA_EMAIL" --format='value(email)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud iam service-accounts create "$SA_NAME" --display-name="Paperwing storage (pipeline and studio)" \
    --description="Reads and adds files in gs://$BUCKET; overwrites only renders/. Used keylessly by GitHub Actions and Vercel."
  sleep 10  # a new service account takes a moment to be usable in policies
fi
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA_EMAIL" \
  --role=roles/storage.objectViewer >/dev/null
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA_EMAIL" \
  --role=roles/storage.objectCreator >/dev/null
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA_EMAIL" \
  --role=roles/storage.objectUser \
  --condition="expression=resource.name.startsWith('projects/_/buckets/$BUCKET/objects/renders/'),title=renders-only,description=Replace the latest film render" \
  >/dev/null
# The account signs the studio's short-lived media links with its own Google-held key (no key file).
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --member="serviceAccount:$SA_EMAIL" \
  --role=roles/iam.serviceAccountTokenCreator >/dev/null
echo "bucket roles: read, add (no delete or overwrite), replace renders/ only; signs its own links"

say "Keyless access (Workload Identity Federation pool \"$POOL\")"
if ! gcloud iam workload-identity-pools describe "$POOL" --location=global --format='value(name)' >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$POOL" --location=global --display-name="Paperwing" \
    --description="GitHub Actions (zwangab91/storyvid) and Vercel (paperwing-studio production)"
fi
if ! gcloud iam workload-identity-pools providers describe github --location=global --workload-identity-pool="$POOL" \
     --format='value(name)' >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc github --location=global --workload-identity-pool="$POOL" \
    --display-name="GitHub Actions" --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.repository_id=assertion.repository_id" \
    --attribute-condition="assertion.repository_id == '$REPO_ID'"
fi
if ! gcloud iam workload-identity-pools providers describe vercel --location=global --workload-identity-pool="$POOL" \
     --format='value(name)' >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc vercel --location=global --workload-identity-pool="$POOL" \
    --display-name="Vercel paperwing-studio" --issuer-uri="https://oidc.vercel.com/$VERCEL_TEAM" \
    --allowed-audiences="https://vercel.com/$VERCEL_TEAM" \
    --attribute-mapping="google.subject=assertion.sub,attribute.project=assertion.project,attribute.environment=assertion.environment" \
    --attribute-condition="assertion.sub == 'owner:$VERCEL_TEAM:project:$VERCEL_PROJECT:environment:production'"
fi
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL_PATH/attribute.repository_id/$REPO_ID" >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --role=roles/iam.workloadIdentityUser \
  --member="principal://iam.googleapis.com/$POOL_PATH/subject/owner:$VERCEL_TEAM:project:$VERCEL_PROJECT:environment:production" \
  >/dev/null
echo "GitHub Actions runs of $REPO and the production deployment of $VERCEL_PROJECT can act as $SA_EMAIL"

say "Budget alert on Cloud Storage (\$5/month)"
BILLING=$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingAccountName)' 2>/dev/null | sed 's|^billingAccounts/||' || true)
if [ -z "$BILLING" ]; then
  echo "WARNING: the project has no billing account, so the bucket may not work until one is linked."
elif gcloud billing budgets list --billing-account="$BILLING" --format='value(displayName)' 2>/dev/null \
     | grep -qx "Paperwing storage"; then
  echo "already there"
else
  gcloud billing budgets create --billing-account="$BILLING" --display-name="Paperwing storage" \
    --budget-amount=5USD --filter-projects="projects/$PROJECT_ID" --filter-services=services/95FF-2EF5-5EA1 \
    --threshold-rule=percent=0.5 --threshold-rule=percent=0.9 --threshold-rule=percent=1.0 \
    || echo "WARNING: could not create the budget alert (it needs Billing Account Administrator); add it later in Billing > Budgets & alerts."
fi

say "Done. Paste this line back to Claude (it holds no secrets):"
echo "PAPERWING_STORE {\"project\": \"$PROJECT_ID\", \"projectNumber\": \"$PROJECT_NUMBER\", \"bucket\": \"$BUCKET\", \"location\": \"$LOCATION\", \"serviceAccount\": \"$SA_EMAIL\", \"pool\": \"$POOL\", \"githubProvider\": \"github\", \"vercelProvider\": \"vercel\"}"
