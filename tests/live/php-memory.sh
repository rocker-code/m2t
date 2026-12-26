#!/usr/bin/env bash
# Prove memory observations with the rebuilt runner and the locked PHPUnit.
set -euo pipefail
image=${1:?usage: tests/live/php-memory.sh <runner-image>}
mode=${2:-normal}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
fixture=$root/tests/fixtures/phpunit10
mount=()
if [[ $mode == missing ]]; then
  mount=(-v /dev/null:/m2t/lib/m2t-test-memory.php:ro)
fi
docker run --rm -i -e COMPOSER_HOME=/tmp/composer -e "PROFILE_MODE=$mode" "${mount[@]}" \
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
cp /fixture/MemoryObservationTest.php /fixture/memory-child.php /fixture/memory-body.phpt "$suite/"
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
  unset M2T_TEST_MEMORY_REQUEST
  if [[ ${observe_tests:-0} == 1 ]]; then export M2T_TEST_MEMORY_REQUEST=$M2T_RUN_ID; fi
  m2t-run --config "$config" --junit --timings -- "${profile_file:-$suite/MemoryObservationTest.php}" \
    --filter "$test" "$@" >/tmp/test.stdout 2>/tmp/test.stderr || status=$?
  if [[ $status != "$expected" ]]; then
    cat /tmp/test.stdout /tmp/test.stderr >&2
    printf 'Expected %s exit %s, got %s\n' "$test" "$expected" "$status" >&2
    return 1
  fi
  [[ $(cat /m2t/out/phase) == phpunit ]]
  [[ -s /m2t/out/run.tuple && ! -e /m2t/out/run.sid ]]
  grep -Eq $'^phpunit\t[0-9]+\\.[0-9]{3}\t'"$expected"'$' /m2t/out/timings.tsv ||
    { cat /m2t/out/timings.tsv >&2; return 1; }
  printf '%s: exit %s, PHPUnit timings row verified\n' "$test" "$status"
}

expect_observation() {
  local expected_limit=$1 expected_cause=$2
  [[ $(wc -l </m2t/out/php-memory) == 1 ]]
  IFS=$'\t' read -r version limit peak cause </m2t/out/php-memory
  [[ $version == v1 && $limit == "$expected_limit" && $cause == "$expected_cause" && $peak =~ ^[1-9][0-9]*$ ]]
  printf 'case %d: limit %s, PHP allocation peak %s bytes, cause %s\n' "$sequence" "$limit" "$peak" "$cause"
}

vendor/bin/phpunit --no-configuration --list-tests "$suite/MemoryObservationTest.php" >/tmp/tests
grep -F 'MemoryObservationTest::testProfileParent' /tmp/tests
grep -E 'MemoryObservationTest::testProfileIsolated.*named data set' /tmp/tests
grep -F 'MemoryObservationTest::testIsolatedAbort' /tmp/tests
if [[ $PROFILE_MODE == missing ]]; then
  observe_tests=1 EXPECTED_LIMIT=48M run_case testAllocation 0 selected.xml
  grep -Fx 'Test Passed (MemoryObservationTest::testAllocation)' /tmp/test.stderr
  grep -q 'tests="1"' /m2t/out/junit.xml
  if grep -q '^M2T_TEST_MEMORY_V1' /tmp/test.stderr; then exit 1; fi
  expect_observation 50331648 0
  echo 'unavailable per-test payload preserves the passing run and run-level observation'
  exit 0
fi

EXPECTED_LIMIT=4G run_case testAllocation 0 phpunit.xml.dist
expect_observation 4294967296 0
((peak >= 5 * 1024 * 1024))
grep -Fx 'Test Passed (MemoryObservationTest::testAllocation)' /tmp/test.stderr
grep -q 'tests="1"' /m2t/out/junit.xml
if grep -q '^M2T_TEST_MEMORY_V1' /tmp/test.stderr; then exit 1; fi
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
observe_tests=1 BOOTSTRAP_LIMIT=12M run_case testExhaustion 255 selected.xml
expect_observation 12582912 1
grep -F '["start",1,"MemoryObservationTest::testExhaustion",' /tmp/test.stderr
if grep -Eq '\["(sample|done)",' /tmp/test.stderr; then exit 1; fi
grep -hE 'Allowed memory size of 12582912 bytes exhausted \(tried to allocate [0-9]+ bytes\)' \
  /tmp/test.stdout /tmp/test.stderr | diff /tmp/observed-fatal -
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
rmdir /m2t/out/php-memory

junit_semantics() {
  php -r '
    $xml = simplexml_load_file("/m2t/out/junit.xml");
    foreach ($xml->xpath("//testsuite|//testcase") as $node) {
      $attributes = (array) $node->attributes();
      unset($attributes["@attributes"]["time"]);
      echo json_encode([$node->getName(), $attributes]), "\n";
    }
    foreach ($xml->xpath("//error|//failure|//skipped") as $node) echo $node->getName(), "\n";
  '
}

compare_memory_case() {
  local label=$1 expected=$2 filter=$3
  shift 3
  if [[ $label == repeated ]]; then rm -f /tmp/profile-repeated; fi
  run_case "$filter" "$expected" selected.xml "$@"
  junit_semantics >/tmp/default.junit
  grep '^Test ' /tmp/test.stderr >/tmp/default.progress
  if grep -q '^M2T_TEST_MEMORY_V1' /tmp/test.stderr; then exit 1; fi
  if [[ $label == repeated ]]; then rm -f /tmp/profile-repeated; fi
  observe_tests=1 run_case "$filter" "$expected" selected.xml "$@"
  junit_semantics | diff /tmp/default.junit -
  grep '^Test ' /tmp/test.stderr | diff /tmp/default.progress -
  expect_observation 50331648 0
  cp /tmp/test.stderr "/tmp/$label.stderr"
  printf '%s' "$M2T_RUN_ID" >"/tmp/$label.run"
}

compare_memory_case testProfile 0 testProfile
# Preserve the measurements before the body-skip selection runs the parent test again.
cp /tmp/profile-parent /tmp/testProfile.parent
cp /tmp/profile-isolated /tmp/testProfile.isolated
compare_memory_case testAssertionFailure 1 testAssertionFailure
compare_memory_case testIsolatedAbort 2 testIsolatedAbort
compare_memory_case repeated 2 testRepeatedIsolation "$suite/MemoryObservationTest.php"
grep -Fx 'Test Skipped (MemoryObservationTest::testRepeatedIsolation)' /tmp/repeated.stderr
grep -Fx 'Test Errored (MemoryObservationTest::testRepeatedIsolation)' /tmp/repeated.stderr
compare_memory_case body-skip 0 'testProfileParent|testSkipInBody'
grep -Fx 'Test Skipped (MemoryObservationTest::testSkipInBody)' /tmp/body-skip.stderr
profile_file="$suite/memory-body.phpt" compare_memory_case phpt 0 'memory-body\.phpt'
PROFILE_SKIP_PHPT=1 profile_file="$suite/memory-body.phpt" compare_memory_case phpt-skip 64 'memory-body\.phpt'
grep -Fx 'Test Skipped (/app/src/dev/tests/integration/memory-body.phpt)' /tmp/phpt-skip.stderr

php <<'PHP'
<?php
function frames(string $selection): array
{
    $run = file_get_contents("/tmp/$selection.run");
    $prefix = "M2T_TEST_MEMORY_V1\t$run\t";
    $rows = [];
    foreach (file("/tmp/$selection.stderr", FILE_IGNORE_NEW_LINES) as $line) {
        if (!str_starts_with($line, "M2T_TEST_MEMORY_V1\t")) {
            continue;
        }
        if (!str_starts_with($line, $prefix)) {
            throw new RuntimeException("wrong observation run ID: $line");
        }
        $rows[] = json_decode(substr($line, strlen($prefix)), true, flags: JSON_THROW_ON_ERROR);
    }
    return $rows;
}

$rows = frames('testProfile');
$profileRun = file_get_contents('/tmp/testProfile.run');
foreach (['parent' => 'Parent', 'isolated' => 'Isolated#named data set'] as $name => $method) {
    [$run, $pids[$name], $before, $after] = json_decode(file_get_contents("/tmp/testProfile.$name"), true);
    $occurrence = $name === 'parent' ? 1 : 2;
    $start = ['start', $occurrence, "MemoryObservationTest::testProfile$method", $before];
    $sample = ['sample', $occurrence, $before, $after, $after - $before];
    if ($run !== $profileRun || !in_array($start, $rows, true) || !in_array($sample, $rows, true) || $after <= $before) {
        throw new RuntimeException("$name allocation mismatch: " . json_encode([$run, $profileRun, $start, $sample, $rows]));
    }
    printf("%s %s pid %d: %d -> %d (%+d bytes)\n", $profileRun, $name, $pids[$name], $before, $after, $after - $before);
}
if ($pids['parent'] === $pids['isolated'] || count($rows) !== 5 || end($rows) !== ['done', 2]) {
    throw new RuntimeException('unexpected isolation or completed observations');
}
$failure = frames('testAssertionFailure');
if (($failure[1][0] ?? null) !== 'sample' || ($failure[2] ?? null) !== ['done', 1]) {
    throw new RuntimeException('assertion failure did not retain a complete measurement');
}
$abort = frames('testIsolatedAbort');
if (!is_file('/tmp/profile-abort') ||
    $abort !== [['start', 1, 'MemoryObservationTest::testIsolatedAbort', null], ['unavailable', 1], ['done', 1]]) {
    throw new RuntimeException('aborted child should have no usable samples: ' . json_encode($abort));
}
printf("aborted child pid %s: unavailable (no fabricated delta)\n", file_get_contents('/tmp/profile-abort'));

$repeated = frames('repeated');
$sameId = 'MemoryObservationTest::testRepeatedIsolation';
$pids = file('/tmp/profile-repeated', FILE_IGNORE_NEW_LINES);
$validRepeated = count($pids) === 2 && $pids[0] !== $pids[1]
    && ($repeated[0][0] ?? null) === 'start' && ($repeated[0][1] ?? null) === 1
    && ($repeated[0][2] ?? null) === $sameId && is_int($repeated[0][3] ?? null)
    && array_slice($repeated, 1) === [
        ['unavailable', 1], ['start', 2, $sameId, null], ['unavailable', 2], ['done', 2],
    ];
$phpt = frames('phpt');
$phptId = '/app/src/dev/tests/integration/memory-body.phpt';
$phptSkip = frames('phpt-skip');
$expectedPhpt = [['start', 1, $phptId, null], ['unavailable', 1], ['done', 1]];
$validPhpt = is_file('/tmp/profile-phpt') && $phpt === $expectedPhpt && $phptSkip === $expectedPhpt;
if (!$validRepeated || !$validPhpt) {
    throw new RuntimeException('invalid occurrence attribution: ' .
        json_encode(['repeated' => $repeated, 'phpt' => $phpt, 'phpt-skip' => $phptSkip]));
}
printf("repeated isolated test PIDs %s and %s: two unavailable occurrences, no delta\n", ...$pids);
printf("PHPT subprocess PID %s: unavailable, no parent allocation attributed\n", file_get_contents('/tmp/profile-phpt'));
echo "skipped PHPT: one unavailable occurrence, no delta\n";

$bodySkip = frames('body-skip');
[$run, $pid, $before, $after] = json_decode(file_get_contents('/tmp/profile-body-skip'), true);
if ($run !== file_get_contents('/tmp/body-skip.run')
    || !in_array(['start', 2, 'MemoryObservationTest::testSkipInBody', $before], $bodySkip, true)
    || !in_array(['sample', 2, $before, $after, $after - $before], $bodySkip, true)
    || $after <= $before || end($bodySkip) !== ['done', 2]) {
    throw new RuntimeException('skip with a genuine Finish lost a sample: ' . json_encode($bodySkip));
}
printf("%s skip after preparation PID %d: %d -> %d (%+d bytes)\n", $run, $pid, $before, $after, $after - $before);
PHP
echo 'real PHPUnit memory limit, peak, fatal attribution and report preservation passed'
SH
