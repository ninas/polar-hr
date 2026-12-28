#!/usr/bin/env bash
# Deploys the refresh job as a 2nd gen Cloud Function.
#
#   src/refresh_function/deploy.sh --dry-run   build the package, print the commands
#   src/refresh_function/deploy.sh             build and deploy
#
# This does not change the schedule or the alerts.
set -euo pipefail

PROJECT=workout-368502
REGION=us-central1
NAME=refresh-function
RUNTIME=python314
SERVICE_ACCOUNT=workout-368502@appspot.gserviceaccount.com
SQL_INSTANCE=workout-368502:us-central1:workout-db

DRY_RUN=
case "${1:-}" in
  "") ;;
  --dry-run) DRY_RUN=1 ;;
  *) echo "usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

run() {
  if [[ -n $DRY_RUN ]]; then printf '%q ' "$@"; echo; else "$@"; fi
}

here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d -t refresh-function.XXXXXX)
[[ -n $DRY_RUN ]] || trap 'rm -rf -- "$stage"' EXIT

# Shared code is symlinked into src/, so copy the real files (-L).
# Listed explicitly so that credentials, node_modules etc. are never uploaded.
cp "$here"/{main.py,polar.py,requirements.txt,app_config.json} "$stage/"
rsync -aL --exclude __pycache__ --exclude tests --exclude 'test_*.py' "$here/src" "$stage/"
echo "Package: $stage"

run gcloud functions deploy "$NAME" --gen2 \
  --project="$PROJECT" --region="$REGION" --runtime="$RUNTIME" \
  --source="$stage" --entry-point=http --trigger-http --no-allow-unauthenticated \
  --service-account="$SERVICE_ACCOUNT" \
  --memory=256Mi --timeout=120s --max-instances=1

# Provides the /cloudsql/<instance> socket that db_utils.py connects to
run gcloud run services update "$NAME" \
  --project="$PROJECT" --region="$REGION" --add-cloudsql-instances="$SQL_INSTANCE"
