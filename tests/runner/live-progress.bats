#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  mkdir -p "$BATS_TEST_TMPDIR/vendor/bin"
  printf '<?php exit(13);\n' >"$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  printf '<?php exit(13);\n' >"$BATS_TEST_TMPDIR/other.php"
}

@test "the live progress prologue lints and ignores other PHP scripts" {
  run php -l /m2t/lib/m2t-live-progress.php
  [ "$status" -eq 0 ]
  run --separate-stderr php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php "$BATS_TEST_TMPDIR/other.php"
  [ "$status" -eq 13 ]
  [ -z "$stderr" ]
}

@test "missing autoloader warns once and preserves the script status" {
  run --separate-stderr php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php "$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  [ "$status" -eq 13 ]
  [ "$stderr" = 'm2t: warning: per-test progress disabled (activation failed)' ]
}

@test "a PHPUnit 9 autoloader without the event API preserves native output and exit" {
  printf '<?php namespace PHPUnit\\Runner; final class Version {}\n' >"$BATS_TEST_TMPDIR/vendor/autoload.php"
  printf '<?php echo "native result"; exit(1);\n' >"$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  run --separate-stderr php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php "$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  [ "$status" -eq 1 ]
  [ "$output" = 'native result' ]
  [ "$stderr" = 'm2t: warning: per-test progress disabled (activation failed)' ]
}

@test "the stub event API emits native identities and no diagnostic messages" {
  cat >"$BATS_TEST_TMPDIR/vendor/autoload.php" <<'PHP'
<?php
namespace PHPUnit\Event {
  interface Event {}
  final class FakeTest { public function id(): string { return 'Fixture::testCase#named data set'; } }
  final class Facade {
    public static function instance(): self { return new self; }
    public function registerTracer(\PHPUnit\Event\Tracer\Tracer $tracer): void {
      foreach ([new \PHPUnit\Event\Test\PreparationStarted, new \PHPUnit\Event\Test\Passed,
        new \PHPUnit\Event\Test\Failed, new \PHPUnit\Event\Test\Errored,
        new \PHPUnit\Event\Test\Skipped, new \PHPUnit\Event\Test\MarkedIncomplete,
        new \PHPUnit\Event\Test\ConsideredRisky, new \PHPUnit\Event\Test\PreparationFailed] as $event) {
        $tracer->trace($event);
      }
    }
  }
}
namespace PHPUnit\Event\Tracer { interface Tracer { public function trace(\PHPUnit\Event\Event $event): void; } }
namespace PHPUnit\Event\Test {
  class Base implements \PHPUnit\Event\Event {
    public function test(): \PHPUnit\Event\FakeTest { return new \PHPUnit\Event\FakeTest; }
    public function message(): string { return 'SECRET_DIAGNOSTIC'; }
  }
  class PreparationStarted extends Base {} class Passed extends Base {}
  class Failed extends Base {} class Errored extends Base {}
  class Skipped extends Base {} class MarkedIncomplete extends Base {}
  class ConsideredRisky extends Base {} class PreparationFailed extends Base {}
}
PHP
  run --separate-stderr php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php "$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  [ "$status" -eq 13 ]
  [ -z "$output" ]
  [ "$(wc -l <<<"$stderr")" -eq 8 ]
  for name in Started Passed Failed Errored Skipped 'Marked Incomplete' 'Considered Risky' 'Preparation Failed'; do
    [[ $stderr == *"Test $name (Fixture::testCase#named data set)"* ]]
  done
  [[ $stderr != *'SECRET_DIAGNOSTIC'* ]]
}

@test "tracer registration error prints a single warning and preserves status" {
  cat >"$BATS_TEST_TMPDIR/vendor/autoload.php" <<'PHP'
<?php
namespace PHPUnit\Event { interface Event {} final class Facade {
  public static function instance(): self { return new self; }
  public function registerTracer(\PHPUnit\Event\Tracer\Tracer $tracer): void { throw new \RuntimeException('SECRET_DIAGNOSTIC'); }
}}
namespace PHPUnit\Event\Tracer { interface Tracer { public function trace(\PHPUnit\Event\Event $event): void; } }
namespace PHPUnit\Event\Test { class PreparationStarted {} class Passed {} }
PHP
  run --separate-stderr php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php "$BATS_TEST_TMPDIR/vendor/bin/phpunit"
  [ "$status" -eq 13 ]
  [ "$stderr" = 'm2t: warning: per-test progress disabled (activation failed)' ]
}
