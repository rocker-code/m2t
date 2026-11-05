#!/usr/bin/env bash
# Real, isolated PHPUnit 10.5 verification, including an unreadable payload image.
set -euo pipefail
image=${1:?usage: tests/live/live-progress.sh <runner-image>}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-progress.XXXXXX")
missing_image="m2t-live-progress-missing:$$"
trap 'docker image rm "$missing_image" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT

# Lint the exact generated prepend block without needing a Magento checkout.
sed -n '/^<?php$/,/^PHP$/p' "$root/runner/bin/m2t-install-config" | sed '$d' >"$tmp/prepend.php"
docker run --rm -v "$tmp/prepend.php:/tmp/prepend.php:ro" "$image" php -l /tmp/prepend.php >/dev/null

run_fixture() {
  local tag=$1 name=$2 expected=$3 filter=${4:-} status=0 pid attempts
  docker run --rm -u "$(id -u):$(id -g)" -e COMPOSER_HOME=/tmp/composer -e "FILTER=$filter" \
    -v "$root/tests/fixtures/phpunit10:/fixture:ro" -v "$tmp:/results" "$tag" bash -c '
    set -e
    mkdir -p /tmp/live
    cp /fixture/composer.json /fixture/composer.lock /fixture/LiveProgressTest.php /tmp/live/
    cd /tmp/live
    composer install --no-interaction --no-scripts --no-plugins --no-progress >/dev/null 2>&1
    args=()
    if test -r /m2t/lib/m2t-live-progress.php; then
      args=(-d auto_prepend_file=/m2t/lib/m2t-live-progress.php)
    else
      echo "m2t: warning: per-test progress disabled (payload unavailable)" >&2
    fi
    status=0
    php "${args[@]}" vendor/bin/phpunit --no-configuration \
      --log-junit /tmp/live/junit.xml ${FILTER:+--filter "$FILTER"} LiveProgressTest.php || status=$?
    cp /tmp/live/junit.xml "/results/'"$name"'-junit.xml"
    exit "$status"
    ' >"$tmp/$name.stdout" 2>"$tmp/$name.stderr" &
  pid=$!
  if [[ $name == normal ]]; then
    for ((attempts=0; attempts<120; attempts++)); do
      if grep -q 'Test Started (LiveProgressTest::testSleeping)' "$tmp/$name.stderr" 2>/dev/null; then
        kill -0 "$pid" || { echo 'sleep test start did not arrive before process exit' >&2; return 1; }
        if grep -q 'Test Passed (LiveProgressTest::testSleeping)' "$tmp/$name.stderr"; then
          echo 'sleep test start was not observed before its result' >&2
          return 1
        fi
        break
      fi
      kill -0 "$pid" || break
      sleep 1
    done
    ((attempts < 120)) || { echo 'timed out waiting for live event' >&2; return 1; }
  fi
  wait "$pid" || status=$?
  [[ $status == "$expected" ]] || { cat "$tmp/$name.stderr" >&2; echo "expected PHPUnit status $expected, got $status" >&2; return 1; }
  grep -q 'Tests: ' "$tmp/$name.stdout"
  grep -q 'Time: ' "$tmp/$name.stdout"
  grep -q 'fixture diff message' "$tmp/$name.stdout"
  grep -q 'right' "$tmp/$name.stdout"
  test -s "$tmp/$name-junit.xml"
}

run_fixture "$image" normal 2
[[ $(grep -c '^Test Started (' "$tmp/normal.stderr") == 9 ]]
[[ $(grep -c '^Test Passed (' "$tmp/normal.stderr") == 6 ]]
for event in 'Test Started (LiveProgressTest::testPassing)' \
  'Test Passed (LiveProgressTest::testPassing)' \
  'Test Started (LiveProgressTest::testDataSet#named data set)' \
  'Test Failed (LiveProgressTest::testFailed)' \
  'Test Skipped (LiveProgressTest::testSkipped)' \
  'Test Errored (LiveProgressTest::testErrored)' \
  'Test Considered Risky (LiveProgressTest::testRisky)' \
  'Test Started (LiveProgressTest::testSeparateProcess)'; do
  grep -Fqx "$event" "$tmp/normal.stderr" || { echo "missing event: $event" >&2; exit 1; }
  [[ $(grep -Fxc "$event" "$tmp/normal.stderr") == 1 ]]
done
if grep -E 'SECRET_SENTINEL_27384|fixture diff message|fixture error' "$tmp/normal.stderr"; then
  echo 'sensitive test diagnostic leaked to stderr' >&2
  exit 1
fi
run_fixture "$image" assertion 1 'testFailed'
grep -Fqx 'Test Failed (LiveProgressTest::testFailed)' "$tmp/assertion.stderr"

# The runner's missing-payload guard must be exercised at the actual command site.
printf 'FROM %s\nUSER root\nRUN rm /m2t/lib/m2t-live-progress.php\nUSER m2t\n' "$image" | docker build -q -t "$missing_image" -f - "$root" >/dev/null
docker run --rm "$missing_image" bash -c 'test ! -e /m2t/lib/m2t-live-progress.php'
run_fixture "$missing_image" missing 2
[[ $(grep -c '^m2t: warning: per-test progress disabled (payload unavailable)$' "$tmp/missing.stderr") == 1 ]]
[[ $(grep -c '^m2t: warning:' "$tmp/missing.stderr") == 1 ]]
if grep -q '^Test Started (' "$tmp/missing.stderr"; then
  echo 'per-test events emitted without a payload' >&2
  exit 1
fi
grep -q 'fixture diff message' "$tmp/missing.stdout"
[ "$(grep '^Tests: ' "$tmp/normal.stdout" | tail -1)" = "$(grep '^Tests: ' "$tmp/missing.stdout" | tail -1)" ]
echo 'real PHPUnit live progress and missing-payload fail-open passed'
