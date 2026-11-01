#!/usr/bin/env bash
# Fresh, isolated AMQP startup smoke. No host ports or Magento dependencies are used.
set -euo pipefail
image=${1:?pass the candidate image}
root=$(cd "$(dirname "$0")/../.." && pwd)
instance="m2t-gql-amqp-smoke-$$"
vendor="${instance}-vendor"
cleanup() {
  docker compose -p "$instance" -f "$root/skills/m2t-integration-tests/scripts/compose/graphql.yaml" down -v --remove-orphans >/dev/null 2>&1 || true
  docker volume rm "$vendor" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker volume create "$vendor" >/dev/null
export M2T_INSTANCE=$instance M2T_WORKTREE=$root M2T_SANDBOX_ID=smoke
export M2T_VENDOR_VOLUME=$vendor M2T_VENDOR_KEY=smoke M2T_RUNNER_IMAGE=$image
M2T_RUNNER_IMAGE_ID=$(docker image inspect -f '{{.Id}}' "$image")
export M2T_RUNNER_IMAGE_ID
docker compose -p "$instance" -f "$root/skills/m2t-integration-tests/scripts/compose/graphql.yaml" \
  up -d --wait --wait-timeout 90 amqp
docker compose -p "$instance" -f "$root/skills/m2t-integration-tests/scripts/compose/graphql.yaml" \
  exec -T amqp sh -c 'test "$(stat -c %u:%g /var/lib/rabbitmq/.erlang.cookie)" = 100:101'
echo 'GraphQL AMQP fresh-boot cookie/health smoke passed'
