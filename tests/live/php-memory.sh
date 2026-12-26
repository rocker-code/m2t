#!/usr/bin/env bash
# Prove memory observations with the rebuilt runner and the locked PHPUnit.
set -euo pipefail
image=${1:?usage: tests/live/php-memory.sh <runner-image>}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
fixture=$root/tests/fixtures/phpunit10
docker run --rm -i -e COMPOSER_HOME=/tmp/composer \
  -v "$fixture:/fixture:ro" \
  -v "$fixture/memory-integration-phases.sh:/m2t/bin/m2t-integration-phases.sh:ro" \
  "$image" bash -s <<'SH'
set -euo pipefail
php -v | sed -n '1p'
cd /app/src
suite=dev/tests/integration
mkdir -p app "$suite/etc" "$suite/framework" /tmp/services
chmod 700 /m2t/etc /m2t/out /m2t/state
cp /fixture/composer.{json,lock} .
composer install --no-interaction --no-scripts --no-plugins --no-progress
[[ $(vendor/bin/phpunit --version) == "PHPUnit 10.5.66 "* ]]
vendor/bin/phpunit --version
cp /fixture/MemoryObservationTest.php /fixture/memory-child.php "$suite/"
printf '<?php\n' > app/autoload.php
printf '<?php\n' > "$suite/framework/autoload.php"
printf '<?php return [];\n' > "$suite/etc/install-config-mysql.php.dist"
printf '#!/bin/bash\nexit 0\n' >/tmp/services/m2t-provision-db
chmod +x /tmp/services/m2t-provision-db
export PATH=/tmp/services:$PATH
cat > "$suite/selected.xml" <<'XML'
<phpunit bootstrap="memory-bootstrap.php">
    <php><ini name="memory_limit" value="48M"/></php>
</phpunit>
XML
printf '<phpunit bootstrap="memory-bootstrap.php"/>\n' > "$suite/phpunit.xml.dist"
cat > "$suite/memory-bootstrap.php" <<'PHP'
<?php
if (($limit = getenv('BOOTSTRAP_LIMIT')) !== false) {
    ini_set('memory_limit', $limit);
}
PHP
sha256sum "$suite/selected.xml" "$suite/phpunit.xml.dist" > /tmp/templates

export M2T_ENVIRONMENT_DIGEST=$(printf 'a%.0s' {1..64})
export M2T_OPERATION_RUNTIME=$(printf 'b%.0s' {1..64})
export M2T_RUNNER_IMAGE_ID=sha256:$(printf 'c%.0s' {1..64})
export M2T_OBSERVE_PHP_MEMORY=1
sequence=0
run_case() {
  local test=$1 expected=$2 config=$3 status=0
  shift 3
  sequence=$((sequence+1))
  export M2T_RUN_ID M2T_DB_OPERATION
  printf -v M2T_RUN_ID 'run-20260101T000000Z-%08x' "$sequence"
  printf -v M2T_DB_OPERATION '%064x' "$sequence"
  m2t-run --config "$config" --junit --timings -- "$suite/MemoryObservationTest.php" \
    --filter "$test" "$@" >/tmp/test.stdout 2>/tmp/test.stderr || status=$?
  if [[ $status != "$expected" ]]; then
    cat /tmp/test.stdout /tmp/test.stderr >&2
    printf 'Expected %s exit %s, got %s\n' "$test" "$expected" "$status" >&2
    return 1
  fi
  [[ $(cat /m2t/out/phase) == phpunit ]]
  [[ -s /m2t/out/run.tuple && ! -e /m2t/out/run.sid ]]
  grep -Eq "^phpunit[[:space:]].*[[:space:]]$expected$" /m2t/out/timings.tsv
}

expect_observation() {
  local expected_limit=$1 expected_cause=$2
  [[ $(wc -l </m2t/out/php-memory) == 1 ]]
  IFS=$'\t' read -r version limit peak cause </m2t/out/php-memory
  [[ $version == v1 && $limit == "$expected_limit" && $cause == "$expected_cause" && $peak =~ ^[1-9][0-9]*$ ]]
  printf 'case %d: limit %s, PHP allocation peak %s bytes, cause %s\n' "$sequence" "$limit" "$peak" "$cause"
}

EXPECTED_LIMIT=4G run_case testAllocation 0 phpunit.xml.dist
expect_observation 4294967296 0
((peak >= 5 * 1024 * 1024))
grep -Fx 'Test Passed (MemoryObservationTest::testAllocation)' /tmp/test.stderr
grep -q 'tests="1"' /m2t/out/junit.xml
EXPECTED_LIMIT=-1 M2T_PHP_MEMORY_LIMIT=-1 run_case testAllocation 0 phpunit.xml.dist
expect_observation -1 0
EXPECTED_LIMIT=48M M2T_PHP_MEMORY_LIMIT=80M run_case testAllocation 0 selected.xml
expect_observation 50331648 0
EXPECTED_LIMIT=64M run_case testAllocation 0 phpunit.xml.dist -d memory_limit=64M
expect_observation 67108864 0
# The pinned PHPUnit applies XML after the forwarded CLI ini, then bootstrap.
EXPECTED_LIMIT=48M run_case testAllocation 0 selected.xml -d memory_limit=64M
expect_observation 50331648 0
EXPECTED_LIMIT=36M BOOTSTRAP_LIMIT=36M run_case testAllocation 0 selected.xml -d memory_limit=64M
expect_observation 37748736 0
sha256sum -c /tmp/templates

BOOTSTRAP_LIMIT=12M run_case testExhaustion 255 selected.xml
expect_observation 12582912 1
grep -hE 'Allowed memory size of 12582912 bytes exhausted \(tried to allocate [0-9]+ bytes\)' \
  /tmp/test.stdout /tmp/test.stderr >/tmp/observed-fatal
BOOTSTRAP_LIMIT=12M M2T_OBSERVE_PHP_MEMORY=0 run_case testExhaustion 255 selected.xml
[[ ! -e /m2t/out/php-memory ]]
grep -hE 'Allowed memory size of 12582912 bytes exhausted \(tried to allocate [0-9]+ bytes\)' \
  /tmp/test.stdout /tmp/test.stderr | diff /tmp/observed-fatal -

run_case testPrintedLookalike 255 selected.xml
grep -q 'Allowed memory size' /tmp/test.stderr
expect_observation 50331648 0
run_case testChildExhaustion 255 selected.xml
grep -hEq 'Allowed memory size of 8388608 bytes exhausted' /tmp/test.stdout /tmp/test.stderr
expect_observation 50331648 0
run_case testAssertionFailure 1 selected.xml
expect_observation 50331648 0
run_case testUnobservableTermination 137 selected.xml
[[ ! -e /m2t/out/php-memory ]]
[[ -z $(find /m2t/out -maxdepth 1 -name '.php-memory.*' -print -quit) ]]
mkdir /m2t/out/php-memory
EXPECTED_LIMIT=48M run_case testAllocation 0 selected.xml
[[ -d /m2t/out/php-memory ]]
echo 'real PHPUnit memory limit, peak, fatal attribution and report preservation passed'
SH
