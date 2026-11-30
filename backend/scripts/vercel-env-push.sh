#!/usr/bin/env bash
# Copy every non-empty key from backend/.env into the linked Vercel project's environment
# variables (production and preview). Secrets go straight from your machine to Vercel;
# nothing is written to the repo.
#
# Usage (from backend/, after `vercel link`):
#   ./scripts/vercel-env-push.sh                 # production + preview
#   ./scripts/vercel-env-push.sh production      # one environment
#
# Re-running replaces existing values. PUBLIC_BASE_URL and CORS_ORIGINS are skipped:
# set them to your deployed URLs by hand (see backend/README.md).
set -euo pipefail

cd "$(dirname "$0")/.."
ENV_FILE=".env"
TARGETS=("${@:-production preview}")
read -r -a TARGETS <<< "${TARGETS[*]}"
SKIP="PUBLIC_BASE_URL CORS_ORIGINS LOCAL_STORAGE_DIR WORKER_ENABLED WORKER_POLL_SECONDS"

command -v vercel >/dev/null || { echo "Install the Vercel CLI first: npm i -g vercel"; exit 1; }
[ -f .vercel/project.json ] || { echo "Run 'vercel link' in backend/ first."; exit 1; }
[ -f "$ENV_FILE" ] || { echo "No $ENV_FILE found."; exit 1; }

while IFS= read -r line || [ -n "$line" ]; do
  [[ -z "$line" || "$line" == \#* || "$line" != *=* ]] && continue
  key="${line%%=*}"
  value="${line#*=}"
  [[ -z "$value" ]] && continue
  [[ " $SKIP " == *" $key "* ]] && continue
  for target in "${TARGETS[@]}"; do
    # --value is exact; piping via stdin proved unreliable for some values.
    if vercel env add "$key" --environment "$target" --value "$value" --force --yes >/dev/null 2>&1; then
      echo "set $key ($target)"
    else
      echo "FAILED $key ($target)"
    fi
  done
done < "$ENV_FILE"

echo "Done. Now set PUBLIC_BASE_URL and CORS_ORIGINS for your deployed URLs."
