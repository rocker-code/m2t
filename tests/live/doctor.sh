#!/usr/bin/env bash
# Read-only smoke on uniquely named fixture resources. Never remove anything but this fixture.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
image=${1:-m2t-test:dev}
token=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')
instance=m2t-doctor-$token
container=m2t-doctor-live-$token
volume=m2t-exec-doctor-$token
cache=m2t-vendor-doctor-$token
tmp=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-doctor.XXXXXXXX")
container_created=0 volume_created=0 cache_created=0
cleanup() {
  ((container_created == 0)) || docker rm -f "$container" >/dev/null 2>&1 || true
  ((volume_created == 0)) || docker volume rm "$volume" >/dev/null 2>&1 || true
  ((cache_created == 0)) || docker volume rm "$cache" >/dev/null 2>&1 || true
  rm -rf -- "$tmp"
}
trap cleanup EXIT
docker image inspect "$image" >/dev/null
mkdir -p "$tmp/wt/src/dev/tests/integration"
printf '{}\n' >"$tmp/wt/src/composer.json"
docker volume create --label m2t.kind=exec "$volume" >/dev/null
volume_created=1
docker volume create --label m2t.kind=vendor "$cache" >/dev/null
cache_created=1
docker run -d --name "$container" --label "m2t.instance=$instance" \
  --label "m2t.worktree=$tmp/wt" "$image" sleep 120 >/dev/null
container_created=1
inventory() {
  docker inspect --format '{{json .Config.Labels}} {{.State.Status}}' "$container"
  docker volume inspect --format '{{json .Labels}}' "$volume" "$cache"
  docker ps -aq --filter "name=^/$container$"
}
before=$(inventory)
status=0
XDG_STATE_HOME="$tmp/state" M2T_RUNNER_IMAGE="$image" \
  "$root/bin/m2t" --worktree "$tmp/wt" doctor >"$tmp/stdout" 2>"$tmp/stderr" || status=$?
[[ $status == 0 || $status == 78 ]]
[[ $before == "$(inventory)" ]]
[[ ! -e $tmp/state ]]
grep -q '^\[OK\] daemon:' "$tmp/stdout"
if grep -Fq "$instance" "$tmp/stdout" || grep -Fq "$volume" "$tmp/stdout" \
  || grep -Fq "$tmp" "$tmp/stdout" || [[ -s $tmp/stderr ]]; then
  echo 'doctor leaked fixture metadata or a raw probe error' >&2
  exit 1
fi
echo 'doctor fixture resources unchanged; output contains no fixture identifiers'
