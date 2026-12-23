#!/usr/bin/env bash
# Real, isolated PHPUnit 10.5 verification, including an unreadable payload image.
set -euo pipefail
image=${1:?usage: tests/live/live-progress.sh <runner-image>}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
tmp=${M2T_PROGRESS_EVIDENCE_DIR:-$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-progress.XXXXXX")}
mkdir -p "$tmp"
chmod 0777 "$tmp" # The image user writes reports into this disposable directory.
missing_image="m2t-live-progress-missing:$$"
trap 'docker image rm "$missing_image" >/dev/null 2>&1 || true; if [[ -n ${M2T_PROGRESS_EVIDENCE_DIR:-} ]]; then chmod 700 "$tmp"; else rm -rf "$tmp"; fi' EXIT

run_fixture() {
  local tag=$1 name=$2 expected=$3 filter=${4:-} entry=${5:-integration} status=0 pid attempts
  docker run --rm -e COMPOSER_HOME=/tmp/composer -e "FILTER=$filter" -e "ENTRY=$entry" \
    -v "$root/tests/fixtures/phpunit10:/fixture:ro" -v "$tmp:/results" "$tag" bash -c '
    set -e
    mkdir -p /app/src/app /app/src/dev/tests/integration/{etc,framework}
    cp /fixture/composer.json /fixture/composer.lock /fixture/LiveProgressTest.php /app/src/
    cd /app/src
    composer install --no-interaction --no-scripts --no-plugins --no-progress >/dev/null 2>&1
    # Generate the real integration prepend, not a copy of its payload guard.
    printf "<?php\n" > app/autoload.php
    printf "<?php\n" > dev/tests/integration/framework/autoload.php
    chmod 700 /m2t/etc
    printf "<?php return [];\n" > dev/tests/integration/etc/install-config-mysql.php.dist
    m2t-install-config
    php -l /m2t/etc/prepend.php >/dev/null
    status=0
    if [[ $ENTRY == integration ]]; then
      php -d auto_prepend_file=/m2t/etc/prepend.php vendor/bin/phpunit --no-configuration \
        --log-junit /m2t/out/junit.xml ${FILTER:+--filter "$FILTER"} LiveProgressTest.php || status=$?
    else
      # Stub application/service observations only in this isolated progress fixture.
      # Real Magento restore/guard coverage is a separate consumer sandbox gate.
      mkdir -p /tmp/services /app/src/bin /app/src/dev/tests/api-functional
      export M2T_GRAPHQL_XML=phpunit_graphql.xml.dist M2T_SCOPE=graphql M2T_DEFER_HYGIENE=1
      printf "<?php return [];\n" > /m2t/etc/install-functional.php
      printf "<phpunit/>\n" > "dev/tests/api-functional/$M2T_GRAPHQL_XML"
      php /m2t/bin/m2t-effective-phpunit.php "dev/tests/api-functional/$M2T_GRAPHQL_XML" /m2t/etc/phpunit-functional.xml graphql
      printf "<?php\n" > bin/magento
      printf "fixture baseline\n" > /m2t/state/baseline.sql
      (cd /m2t/state && sha256sum baseline.sql > baseline.sha256)
      printf "%064d\n" 0 > /m2t/state/search.sha256
      source /m2t/bin/m2t-graphql-baseline.sh
      m2t_graphql_baseline_manifest "$(cut -d" " -f1 /m2t/state/baseline.sha256)" /m2t/state/search.sha256 >/m2t/state/baseline.attestation
      echo fixture > /m2t/state/inputs
      echo READY > /m2t/state/phase
      printf "#!/bin/bash\ncase \"\$*\" in *information_schema.tables*) echo 101;; *setup_module*) echo 1;; esac\ncat >/dev/null\n" > /tmp/services/mariadb
      printf "#!/bin/bash\ncat /m2t/state/baseline.sql\n" > /tmp/services/mariadb-dump
      printf "#!/bin/bash\ncat /m2t/state/search.sha256\n" > /tmp/services/m2t-search-digest
      printf "#!/bin/bash\necho 200\n" > /tmp/services/curl
      printf "#!/bin/bash\nif [[ \$* == *flushAll* ]]; then exit 0; fi\nexec /usr/local/bin/php \"\$@\"\n" > /tmp/services/php
      chmod +x /tmp/services/*
      sed "/^source .*m2t-graphql-phases.sh/a m2t_graphql_verify_application() { return 0; }" \
        /m2t/bin/m2t-graphql >/tmp/services/progress-graphql
      chmod +x /tmp/services/progress-graphql
      PATH=/tmp/services:$PATH M2T_DB_HOST=fixture M2T_DB_NAME=fixture M2T_DB_PASSWORD=fixture M2T_DB_USER=fixture \
        progress-graphql test -- LiveProgressTest.php ${FILTER:+--filter "$FILTER"} || status=$?
    fi
    cp /m2t/out/junit.xml "/results/'"$name"'-junit.xml"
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
for entry in integration graphql; do
  run_fixture "$missing_image" "missing-$entry" 2 '' "$entry"
  [[ $(grep -c '^m2t: warning: per-test progress disabled (payload unavailable)$' "$tmp/missing-$entry.stderr") == 1 ]]
  [[ $(grep -c '^m2t: warning:' "$tmp/missing-$entry.stderr") == 1 ]]
  if grep -q '^Test Started (' "$tmp/missing-$entry.stderr"; then
    echo 'per-test events emitted without a payload' >&2
    exit 1
  fi
  [ "$(grep '^Tests: ' "$tmp/normal.stdout" | tail -1)" = "$(grep '^Tests: ' "$tmp/missing-$entry.stdout" | tail -1)" ]
  diff <(grep -o 'name="test[^"]*"' "$tmp/normal-junit.xml") \
    <(grep -o 'name="test[^"]*"' "$tmp/missing-$entry-junit.xml")
  grep -q 'fixture diff message' "$tmp/missing-$entry-junit.xml"
  grep -q 'fixture error' "$tmp/missing-$entry-junit.xml"
done
echo 'real PHPUnit live progress and missing-payload fail-open passed'
