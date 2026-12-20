#!/usr/bin/env bash
# Live test for tasks.md 5.2: concurrent ensure_vendor calls for one new key run exactly one
# build, the waiting call proceeds as soon as the build ends even though the builder keeps using
# the entry (as a long test run does), and a killed build leaves no marker, so the next call
# rebuilds.
# Usage: tests/live/vendor-build.sh <worktree A> <worktree B>
#   A and B must have byte-identical src/composer.json and src/composer.lock whose key has no
#   vendor entry yet. Uses synthetic fixed-HOME auth. Takes two vendor builds.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
a=$(realpath "$1") b=$(realpath "$2")
work=$(mktemp -d)
export XDG_STATE_HOME=$work/state
export HOME=$work/home
mkdir -p "$HOME/.composer"
printf '{"http-basic":{"example.invalid":{"username":"synthetic","password":"SYNTHETIC-ONLY"}}}' \
  >"$HOME/.composer/auth.json"

ensure() { # ensure <worktree> <log> [seconds to keep using the entry afterwards]
  bash -c '
    M2T_SOURCE=$1 M2T_HOME=$1/skills/m2t-integration-tests/scripts
    source "$M2T_HOME/lib/common.sh"; for l in worktree lock image vendor; do source "$M2T_HOME/lib/$l.sh"; done
    m2t_vendor_preflight; m2t_ensure_runner_image; m2t_ensure_vendor "$2"; echo "key=$M2T_VENDOR_KEY volume=$M2T_VENDOR_VOLUME"
    echo "ready=$(date +%s)"; sleep "${3:-0}"
  ' _ "$root" "$1" "${3:-0}" >"$2" 2>&1
}
fail() { echo "FAIL: $*" >&2; exit 1; }

echo "== two concurrent runs, one new key; each keeps using the entry for 120 s"
ensure "$a" "$work/a.log" 120 & pa=$!
ensure "$b" "$work/b.log" 120 & pb=$!
wait "$pa" || fail "run A failed: $(tail -5 "$work/a.log")"
wait "$pb" || fail "run B failed: $(tail -5 "$work/b.log")"
builds=$(cat "$work/a.log" "$work/b.log" | grep -c '^m2t: building vendor cache' || true)
[[ $builds == 1 ]] || fail "expected exactly one build, saw $builds"
grep -q '^m2t: waiting for vendor cache' "$work/a.log" "$work/b.log" || fail "the second run did not wait"
key_a=$(grep -o 'key=[0-9a-f]*' "$work/a.log") key_b=$(grep -o 'key=[0-9a-f]*' "$work/b.log")
[[ $key_a == "$key_b" ]] || fail "runs used different keys: $key_a $key_b"
volume=m2t-vendor-${key_a#key=}
ready_a=$(grep -o 'ready=[0-9]*' "$work/a.log") ready_b=$(grep -o 'ready=[0-9]*' "$work/b.log")
gap=$(( ${ready_a#ready=} - ${ready_b#ready=} ))
(( gap < 0 )) && gap=$(( -gap ))
(( gap < 60 )) || fail "the waiting run became ready ${gap}s after the builder: it waited for the builder's use, not its build"
echo "ok: exactly one build of $volume, both runs used it, ready ${gap}s apart"

echo "== killed build leaves no marker"
docker volume rm "$volume" >/dev/null
ensure "$a" "$work/kill.log" & pk=$!
for _ in $(seq 120); do
  if running=$(docker ps -q --filter "name=m2t-vendor-build-${key_a#key=}") && [[ -n $running ]]; then
    break
  fi
  sleep 1
done
sleep 20
kill -9 "$pk"
docker kill "m2t-vendor-build-${key_a#key=}" >/dev/null 2>&1 || true
docker run --rm -v "$volume:/v:ro" alpine:3 test ! -e /v/.m2t-complete || fail "marker exists after a killed build"
echo "ok: no marker after the killed build"
ensure "$a" "$work/next.log" || fail "rebuild failed: $(tail -5 "$work/next.log")"
grep -q '^m2t: building vendor cache' "$work/next.log" || fail "the next run did not rebuild"
docker run --rm -v "$volume:/v:ro" alpine:3 test -e /v/.m2t-complete || fail "no marker after the rebuild"
echo "ok: the next run rebuilt the entry"
rm -rf "$work"
echo "PASS"
