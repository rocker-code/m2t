#!/usr/bin/env bats
# tasks.md 7.1: the pre-run platform check inside the runner.

bats_require_minimum_version 1.5.0

setup() {
  source /m2t/bin/m2t-lib.sh
  # Composer needs a writable copy of the fixture.
  cp -r /code/tests/fixtures/php85 /code/tests/fixtures/php84 /code/tests/fixtures/php85-lock-only "$BATS_TEST_TMPDIR/"
}

@test "a lock requiring PHP 8.5 exits 76 naming required and actual versions" {
  run --separate-stderr m2t_check_platform "$BATS_TEST_TMPDIR/php85"
  [ "$status" -eq 76 ]
  [[ "$stderr" == *"platform mismatch"* ]]
  [[ "$stderr" == *">=8.5"* ]]
  [[ "$stderr" == *"$(php -r 'echo PHP_VERSION;')"* ]]
}

@test "a lock the runner satisfies passes" {
  run m2t_check_platform "$BATS_TEST_TMPDIR/php84"
  [ "$status" -eq 0 ]
}

@test "a lock whose recorded root platform requires PHP 8.5 exits 76 even if composer.json does not" {
  run --separate-stderr m2t_check_platform "$BATS_TEST_TMPDIR/php85-lock-only"
  [ "$status" -eq 76 ]
  [[ "$stderr" == *"php $(php -r 'echo PHP_VERSION;') composer.lock platform requires php (>=8.5) failed"* ]]
}
