#!/usr/bin/env bash
# Render every maintained topology without starting/provisioning any resource.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
: >"$scratch/database.env"
printf 'fixture-only-not-a-real-secret\n' >"$scratch/password"
export M2T_INSTANCE=m2t-ci M2T_WORKTREE="$root" M2T_VENDOR_KEY=ci M2T_VENDOR_VOLUME=m2t-vendor-ci
export M2T_ENVIRONMENT_DIGEST=ci M2T_DB_ENV_FILE="$scratch/database.env"
export M2T_RUNNER_IMAGE="${1:-m2t-runner:dev}"
export M2T_RUNNER_IMAGE_ID=ci M2T_SHARED_DB_NETWORK=m2t-ci-database-network
export M2T_SHARED_DB_ID=ci M2T_SHARED_DB_CONFIG=ci M2T_SHARED_DB_IMAGE=mariadb:11.4
export M2T_SHARED_DB_PROJECT=m2t-ci-database M2T_SHARED_DB_PASSWORD_FILE="$scratch/password"
for template in instance graphql shared-database; do
  docker compose -p m2t-ci -f "$root/skills/m2t-integration-tests/scripts/compose/$template.yaml" \
    config >"$scratch/$template.yaml"
  if grep -q 'ports:' "$scratch/$template.yaml"; then
    echo "template $template publishes a host port" >&2
    exit 1
  fi
done
echo 'Compose instance/GraphQL/shared-database render and no-host-ports: PASS'
