#!/usr/bin/env bash
# Fresh, isolated AMQP startup and cookie repair for both Compose scopes.
set -euo pipefail
image=${1:?pass the candidate image}
root=$(cd "$(dirname "$0")/../.." && pwd)
compose_dir="$root/skills/m2t-integration-tests/scripts/compose"
instance="m2t-amqp-smoke-$$"
other="${instance}-other"
vendor="${instance}-vendor"
cleanup() {
  for file in graphql.yaml instance.yaml; do
    M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" down -v --remove-orphans >/dev/null 2>&1 || true
    M2T_INSTANCE=$other docker compose -p "$other" -f "$compose_dir/$file" down -v --remove-orphans >/dev/null 2>&1 || true
  done
  docker volume rm "$vendor" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker volume create "$vendor" >/dev/null
export M2T_INSTANCE=$instance M2T_WORKTREE=$root M2T_SANDBOX_ID=smoke
export M2T_VENDOR_VOLUME=$vendor M2T_VENDOR_KEY=smoke M2T_RUNNER_IMAGE=$image
export M2T_MINIMUM_IMAGE=m2t-opensearch:fixture-unused M2T_MINIMUM_HEAP=128m
export M2T_ENVIRONMENT_DIGEST=smoke M2T_DB_ENV_FILE=/dev/null M2T_SHARED_DB_NETWORK="$instance-unused-db"
M2T_RUNNER_IMAGE_ID=$(docker image inspect -f '{{.Id}}' "$image")
export M2T_RUNNER_IMAGE_ID
for file in graphql.yaml instance.yaml; do
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" up -d --wait --wait-timeout 90 amqp
  M2T_INSTANCE=$other docker compose -p "$other" -f "$compose_dir/$file" up -d --wait --wait-timeout 90 amqp
  other_id=$(M2T_INSTANCE=$other docker compose -p "$other" -f "$compose_dir/$file" ps -q amqp)
  [[ -n $other_id ]]
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" \
    exec -T amqp sh -c 'test "$(stat -c %u:%g:%a /var/lib/rabbitmq/.erlang.cookie)" = 100:101:400'
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" \
    exec -T -u root amqp chown root:root /var/lib/rabbitmq/.erlang.cookie
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" restart amqp
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" up -d --wait --wait-timeout 90 amqp
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" \
    exec -T amqp sh -c 'test "$(stat -c %u:%g:%a /var/lib/rabbitmq/.erlang.cookie)" = 100:101:400'
  [[ $(M2T_INSTANCE=$other docker compose -p "$other" -f "$compose_dir/$file" ps -q amqp) == "$other_id" ]]
  [[ $(docker inspect --format '{{.State.Running}} {{.State.Health.Status}}' "$other_id") == 'true healthy' ]]
  M2T_INSTANCE=$instance docker compose -p "$instance" -f "$compose_dir/$file" down -v --remove-orphans >/dev/null
  M2T_INSTANCE=$other docker compose -p "$other" -f "$compose_dir/$file" down -v --remove-orphans >/dev/null
  echo "$file AMQP fresh-boot/repair/isolation passed"
done
