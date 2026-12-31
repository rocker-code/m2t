#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  chmod 700 /m2t/etc
  mkdir -p /app/src/dev/tests/unit /app/src/vendor/bin
  cat >/app/src/dev/tests/unit/phpunit.xml.dist <<'XML'
<?xml version="1.0"?><phpunit bootstrap="bootstrap.php" />
XML
  touch /app/src/dev/tests/unit/bootstrap.php
  # Override only the platform check in this fixture: runner behavior uses
  # synthetic PHPUnit to isolate argv/status/JUnit receipt tests from Composer.
  cat >/app/src/vendor/bin/phpunit <<'SH'
#!/usr/bin/env bash
printf '%s\0' "$@" >"$BATS_TEST_TMPDIR/unit-argv"
printf 'native output before exit\n'
printf 'native stderr before exit\n' >&2
if [[ $* == *DELAY* ]]; then sleep 2; exit 1; fi
if [[ $* == *FAIL* ]]; then exit 1; fi
if [[ $* == *MISSING* ]]; then exit 0; fi
count=1
if [[ $* == *EMPTY* || $* == *SKIP* ]]; then count=0; fi
if [[ $* == *SKIP* ]]; then
  echo '<testsuite tests="1"><testcase name="skipped"><skipped/></testcase></testsuite>' >/app/unit-junit.xml
else
  printf '<testsuite tests="%s">' "$count" >/app/unit-junit.xml
  if ((count)); then echo '<testcase name="ok" />' >>/app/unit-junit.xml; fi
  echo '</testsuite>' >>/app/unit-junit.xml
fi
SH
  chmod +x /app/src/vendor/bin/phpunit
  # check-platform-reqs can run against a tiny project with lock metadata.
  printf '{"name":"unit/fixture","require":{}}\n' >/app/src/composer.json
  printf '{"packages":[],"packages-dev":[],"content-hash":"", "platform":{}}\n' >/app/src/composer.lock
}

@test "suite proof checks actual PHP, Composer, Magento and installed PHPUnit before execution" {
  mkdir -p /app/src/vendor/composer
  echo '{"name":"magento/magento2ce","version":"2.4.8-p5"}' >/app/src/composer.json
  echo '{"packages":[],"packages-dev":[{"name":"phpunit/phpunit","version":"10.5.45"}]}' >/app/src/composer.lock
  echo '{"packages":[{"name":"phpunit/phpunit","version":"10.5.45"}]}' >/app/src/vendor/composer/installed.json
  printf '#!/bin/sh\necho "PHPUnit 10.5.45 by test"\n' >/app/src/vendor/bin/phpunit
  export M2T_SUITE_RUNTIME='{"inputs":{},"versions":{"runner":"8.4","composer":"2.10"},"selection":{"magento":"2.4.8-p5"}}'
  run -0 bash -c 'cd /app/src && php /m2t/bin/m2t-verify-suite.php'
  [[ $output == *"Magento 2.4.8-p5 PHPUnit 10.5.45"* ]]
  for change in '8.4 8.5' '2.10 2.9' '2.4.8-p5 2.4.9' '2.4.8-p5 2.4.8-p4'; do
    read -r expected mismatch <<<"$change"
    run -1 env M2T_SUITE_RUNTIME="${M2T_SUITE_RUNTIME/$expected/$mismatch}" bash -c 'cd /app/src && php /m2t/bin/m2t-verify-suite.php'
  done
  echo '{"packages":[]}' >/app/src/vendor/composer/installed.json
  run -1 bash -c 'cd /app/src && php /m2t/bin/m2t-verify-suite.php'
  rm /app/src/vendor/composer/installed.json
}

@test "non-TTY PHPUnit output is visible before a delayed failure" {
  touch /app/src/test.php
  m2t-unit -- test.php --filter DELAY >"$BATS_TEST_TMPDIR/stdout" 2>"$BATS_TEST_TMPDIR/stderr" &
  pid=$!
  for _ in {1..100}; do
    grep -q 'native output before exit' "$BATS_TEST_TMPDIR/stdout" 2>/dev/null && break
    sleep 0.05
  done
  kill -0 "$pid"
  grep -q 'native output before exit' "$BATS_TEST_TMPDIR/stdout"
  grep -q 'native stderr before exit' "$BATS_TEST_TMPDIR/stderr"
  grep -q 'PHPUnit: started' "$BATS_TEST_TMPDIR/stderr"
  status=0
  wait "$pid" || status=$?
  [ "$status" -eq 1 ]
  grep -q 'PHPUnit: failed' "$BATS_TEST_TMPDIR/stderr"
  rm /app/src/test.php
}

teardown() {
  rm -f /m2t/etc/phpunit-unit.xml
  rm -f /app/unit-junit.xml
  rm -rf /app/src/dev/tests/unit /app/src/vendor/bin
  rm -f /app/src/composer.json /app/src/composer.lock
}

@test "runner rejects absent config and path escapes" {
  run -64 m2t-unit -- '../src/composer.json'
  run -64 m2t-unit -- 'absent/*.php'
  run m2t-unit --config missing.xml -- app/code
  [ "$status" -eq 64 ]
  run m2t-unit --config ../../../../etc/passwd -- app/code
  [ "$status" -eq 64 ]
  ln -s /etc/passwd /app/src/escaped
  run m2t-unit -- escaped
  [ "$status" -eq 64 ]
  rm /app/src/escaped
  mv /app/src/dev/tests/unit /app/src/dev/tests/unit-real
  ln -s /etc /app/src/dev/tests/unit
  run m2t-unit -- app/code
  [ "$status" -eq 64 ]
  [[ $output == *'resolves outside the isolated source'* ]]
  rm /app/src/dev/tests/unit
  mv /app/src/dev/tests/unit-real /app/src/dev/tests/unit
}

@test "runner streams output and requires an executable receipt" {
  touch /app/src/test.php
  run --separate-stderr m2t-unit -- test.php --filter 'a method'
  [ "$status" -eq 0 ]
  [[ $stderr == *'phpunit.xml.dist'* ]]
  mapfile -d '' -t argv <"$BATS_TEST_TMPDIR/unit-argv"
  [ "${argv[-1]}" = 'a method' ]
  [[ $output == *'native output before exit'* ]]
  [[ $stderr == *'PHPUnit: done'* ]]
  cp /app/src/dev/tests/unit/phpunit.xml.dist /app/src/dev/tests/unit/custom.xml
  run m2t-unit --config custom.xml -- test.php --filter 'a method'
  [ "$status" -eq 0 ]
  [[ $output == *custom.xml* ]]
  run m2t-unit -- test.php --filter FAIL
  [ "$status" -eq 1 ]
  run m2t-unit -- test.php --filter EMPTY
  [ "$status" -eq 64 ]
  run m2t-unit -- test.php --filter SKIP
  [ "$status" -eq 64 ]
  run m2t-unit -- test.php --filter MISSING
  [ "$status" -eq 64 ]
  rm /app/src/test.php
}
