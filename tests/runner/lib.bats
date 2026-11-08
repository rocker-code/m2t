#!/usr/bin/env bats
# Runs inside the runner image (tests/run.sh): the in-container shared library at /m2t/bin.

bats_require_minimum_version 1.5.0

setup() {
  # shellcheck source=/dev/null
  source /m2t/bin/m2t-lib.sh
}

@test "exit codes follow design Decision 10" {
  [ "$M2T_EX_USAGE" -eq 64 ]
  [ "$M2T_EX_NOWORKTREE" -eq 65 ]
  [ "$M2T_EX_SERVICE" -eq 69 ]
  [ "$M2T_EX_VENDOR" -eq 70 ]
  [ "$M2T_EX_BUSY" -eq 73 ]
  [ "$M2T_EX_PLATFORM" -eq 76 ]
  [ "$M2T_EX_CONFIG" -eq 78 ]
}

@test "CLI exit codes never collide with PHPUnit's 0, 1 and 2" {
  for code in "$M2T_EX_USAGE" "$M2T_EX_NOWORKTREE" "$M2T_EX_SERVICE" "$M2T_EX_VENDOR" \
    "$M2T_EX_BUSY" "$M2T_EX_PLATFORM" "$M2T_EX_CONFIG"; do
    [ "$code" -gt 2 ]
  done
}

@test "logging goes to stderr with the m2t prefix" {
  run --separate-stderr m2t_log "hello"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  [ "$stderr" = "m2t: hello" ]
}

@test "m2t_die prints an error and exits with the given code" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_die 76 "platform mismatch"'
  [ "$status" -eq 76 ]
  [ "$stderr" = "m2t: error: platform mismatch" ]
}

@test "exit-code table lists every code" {
  run m2t_exit_code_table
  for code in 0 1 2 64 65 69 70 73 76 78; do
    [[ "$output" == *"  $code "* ]]
  done
}

# --- Live stage progress (test-run-live-progress task 1.1) -------------------

@test "stage start and done lines are exact and on stderr" {
  run --separate-stderr bash -c 'set -e; source /m2t/bin/m2t-lib.sh; m2t_stage_start "runner image"; m2t_stage_end 0'
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  [[ $stderr =~ ^m2t:\ runner\ image:\ started$'\n'm2t:\ runner\ image:\ done\ in\ [0-9]+\.[0-9]s$ ]]
}

@test "stage failure line carries the status" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_stage_start "vendor cache"; m2t_stage_end 69'
  [ "$status" -eq 0 ]
  [[ $stderr =~ m2t:\ vendor\ cache:\ failed\ after\ [0-9]+\.[0-9]s\ \(status\ 69\) ]]
}

@test "stage end with no active stage is a silent no-op" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_stage_end 3'
  [ "$status" -eq 0 ]
  [ -z "$stderr" ]
}

@test "stage helpers return 0 under errexit" {
  run bash -c 'set -e; source /m2t/bin/m2t-lib.sh; m2t_stage_start x; m2t_stage_end 0; m2t_stage_end 9'
  [ "$status" -eq 0 ]
}

@test "m2t_die 69 with an active stage prints one failure result and keeps its code" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_stage_start services; m2t_die 69 boom'
  [ "$status" -eq 69 ]
  [[ $stderr == *$'m2t: error: boom\n'm2t:\ services:\ failed\ after\ *' (status 69)'* ]]
  [ "$(grep -c 'failed after' <<<"$stderr")" -eq 1 ]
}

@test "a bare errexit failure with an active stage prints one failure result and keeps its code" {
  run --separate-stderr bash -c 'set -e; trap "m2t_stage_fail \$?; true" EXIT; source /m2t/bin/m2t-lib.sh; m2t_stage_start "snapshot sync"; false'
  [ "$status" -eq 1 ]
  [[ $stderr =~ m2t:\ snapshot\ sync:\ failed\ after\ [0-9]+\.[0-9]s\ \(status\ 1\) ]]
  [ "$(grep -c 'failed after' <<<"$stderr")" -eq 1 ]
}

@test "EXIT stage finalization preserves a pre-existing cleanup and exit status" {
  run --separate-stderr bash -c '
    set -e
    source /m2t/bin/m2t-lib.sh
    trap '\''m2t_stage_fail "$?"; printf "cleanup ran\n" >"$1"'\'' EXIT
    m2t_stage_start preparation
    exit 69
  ' _ "$BATS_TEST_TMPDIR/cleaned"
  [ "$status" -eq 69 ]
  [ "$(cat "$BATS_TEST_TMPDIR/cleaned")" = 'cleanup ran' ]
  [ "$(grep -c 'preparation: failed after' <<<"$stderr")" -eq 1 ]
}

@test "a child subshell m2t_die does not print the parent stage result" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_stage_start services; (m2t_die 69 inner) 2>/dev/null || true; m2t_stage_end 0'
  [ "$status" -eq 0 ]
  [[ $stderr != *'failed after'* ]]
  [[ $stderr == *'m2t: services: done in '* ]]
  [ "$(grep -c 'services:' <<<"$stderr")" -eq 2 ]
}

@test "nested stages close innermost first, then the outer stage" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_stage_start "data hygiene"; m2t_stage_start "baseline restore"; m2t_stage_end 0; m2t_stage_end 0'
  [ "$status" -eq 0 ]
  [[ $stderr =~ m2t:\ data\ hygiene:\ started$'\n'm2t:\ baseline\ restore:\ started$'\n'm2t:\ baseline\ restore:\ done\ in ]]
  [[ $stderr == *'m2t: data hygiene: done in '* ]]
}

@test "stage helpers leave M2T_TIMING_FILE and M2T_TIMING_STARTED unchanged" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; M2T_TIMING_FILE=$1; M2T_TIMING_STARTED=12345; m2t_stage_start "vendor cache"; m2t_stage_end 0; echo "timing_started=$M2T_TIMING_STARTED"; m2t_timing_record foo 1; cat "$M2T_TIMING_FILE"' _ "$BATS_TEST_TMPDIR/timings.tsv"
  [ "$status" -eq 0 ]
  [[ $output == *'timing_started=12345'* ]]
  [[ $output == *$'foo\t'* ]]
}

@test "invalid clock never owns EXIT status streams cleanup or exactly-once stage finalization" {
  for code in 0 2 69 130; do
    run --separate-stderr bash -c '
      set -euo pipefail
      source /m2t/bin/m2t-lib.sh
      date() { printf secret-clock-output; return 1; }
      trap '\''m2t_stage_fail "$?"; printf cleanup >"$1"'\'' EXIT
      M2T_TIMING_STARTED=12345
      m2t_stage_start preparation
      printf "native stdout\n"
      printf "native stderr\n" >&2
      if [[ $2 == 0 ]]; then m2t_stage_end 0; fi
      [[ $M2T_TIMING_STARTED == 12345 ]]
      exit "$2"
    ' _ "$BATS_TEST_TMPDIR/cleaned" "$code"
    [ "$status" = "$code" ]
    [ "$output" = 'native stdout' ]
    [[ $stderr == *'native stderr'* && $stderr == *'duration unavailable'* && $stderr != *secret-clock-output* ]]
    [ "$(grep -c 'preparation: .*duration unavailable' <<<"$stderr")" = 1 ]
    [ "$(cat "$BATS_TEST_TMPDIR/cleaned")" = cleanup ]
  done
}

@test "backwards stage clock is unavailable and nested owners restore independent starts" {
  run --separate-stderr bash -c '
    set -euo pipefail
    source /m2t/bin/m2t-lib.sh
    m2t_clock_ms() { printf 1794168367426; }
    m2t_stage_start outer
    m2t_clock_ms() { printf 1794168367070; }
    m2t_stage_start inner
    (m2t_stage_fail 69)
    m2t_stage_end 0
    [[ $M2T_STAGE == outer && $M2T_STAGE_STARTED == 1794168367426 ]]
    m2t_stage_end 2
  '
  [ "$status" = 0 ]
  [[ $stderr == *'inner: done in 0.0s'* && $stderr == *'outer: failed (duration unavailable; status 2)'* ]]
  [ "$(grep -c 'inner: done' <<<"$stderr")" = 1 ]
}
