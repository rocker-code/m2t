#!/usr/bin/env bash
# Live test for tasks.md 5.3: no credential value from the given auth.json appears in m2t's
# instance containers, images, vendor and Composer cache volumes, or the given log files.
# Usage: tests/live/no-credentials.sh <isolated-HOME/.composer/auth.json> [log file...]
# Secret values are read into memory only and never printed.
set -euo pipefail
auth=$1
shift
mapfile -t secrets < <(python3 -c '
import json, sys
def leaves(v):
    if isinstance(v, dict):
        for x in v.values(): yield from leaves(x)
    elif isinstance(v, list):
        for x in v: yield from leaves(x)
    elif isinstance(v, str) and len(v) >= 8: yield v
for s in sorted(set(leaves(json.load(open(sys.argv[1]))))): print(s)
' "$auth")
[[ ${#secrets[@]} -gt 0 ]] || { echo "no secret values found in $auth" >&2; exit 2; }
patterns=$(printf '%s\n' "${secrets[@]}")
found=0
check() { # check <what> ; stdin = text to search
  if grep -qF -f <(printf '%s\n' "$patterns"); then
    echo "FAIL: credential value found in $1"
    found=1
  else
    echo "ok: $1"
  fi
}
for c in $(docker ps -aq --filter label=m2t.instance); do
  docker inspect "$c" | check "container $(docker inspect -f '{{.Name}}' "$c")"
done
for image in $(docker image ls -q --filter label=m2t.kind=runner | sort -u); do
  { docker image inspect "$image"; docker history --no-trunc "$image"; } | check "image $image"
done
for volume in $(docker volume ls -q --filter label=m2t.kind=vendor) m2t-composer-cache; do
  if printf '%s\n' "$patterns" | docker run --rm -i -v "$volume:/v:ro" alpine:3 \
    sh -c 'grep -rqF -f /dev/stdin /v'; then
    echo "FAIL: credential value found in volume $volume"
    found=1
  else
    echo "ok: volume $volume"
  fi
done
for log in "$@"; do
  check "log $log" <"$log"
done
exit "$found"
