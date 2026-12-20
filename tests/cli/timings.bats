#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  stub_integration_ownership
  # Isolate timing/report behavior; persistent-routing/live cover real provisioning.
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
}

@test "timing report records elapsed seconds and original failure status" {
  M2T_TIMING_FILE=$BATS_TEST_TMPDIR/timings.tsv
  m2t_timing_start
  m2t_timing_record phpunit 2
  IFS=$'\t' read -r phase seconds code <"$M2T_TIMING_FILE"
  [ "$phase" = phpunit ]
  [[ "$seconds" =~ ^[0-9]+\.[0-9]{3}$ ]]
  [ "$code" = 2 ]
}

@test "timing is a no-op when disabled" {
  unset M2T_TIMING_FILE
  m2t_timing_start
  m2t_timing_record phpunit
  [ -z "${M2T_TIMING_STARTED:-}" ]
}

@test "full clock preserves uutils leading zeros and truncates real GNU observations" {
  for fraction in 070 007 001; do
    clock_sequence "1794168367${fraction}999999"
    [ "$(m2t_clock_ms)" = "1794168367${fraction}" ]
    # Exercise actual GNU date parsing/formatting, not only canned output.
    date() { command date -d "@1794168367.${fraction}999999" "$@"; }
    [ "$(m2t_clock_ms)" = "1794168367${fraction}" ]
    [ "$(m2t_clock_utc)" = "2026-11-08T20:06:07.${fraction}Z" ]
  done
}

@test "TSV endpoints cover reproduced advance rollover zero and signed backwards deltas" {
  M2T_TIMING_FILE=$BATS_TEST_TMPDIR/explicit.tsv
  M2T_RUN_TIMING_FILE=$BATS_TEST_TMPDIR/mirror.tsv
  m2t_run_update() { :; }
  clock_sequence 1794168367070000000 1794168367426000000 1794168367426000000 \
    1794168367070000000 1794168366068000000 1794168367999999999 1794168368001999999
  m2t_timing_start
  m2t_timing_record prerequisites 0
  m2t_timing_record equal 2
  m2t_timing_record backwards 69
  m2t_timing_record backwards_second 130
  m2t_timing_start
  m2t_timing_record rollover 0
  printf 'prerequisites\t0.356\t0\nequal\t0.000\t2\nbackwards\t-0.356\t69\nbackwards_second\t-1.002\t130\nrollover\t0.002\t0\n' >"$BATS_TEST_TMPDIR/expected"
  cmp "$M2T_TIMING_FILE" "$BATS_TEST_TMPDIR/expected"
  cmp "$M2T_TIMING_FILE" "$M2T_RUN_TIMING_FILE"
}

@test "clock rejects failed partial literal multiline oversized and nonnumeric reads without raw leaks" {
  for value in FAIL N 1794168367N 179416836 0000000000000000000 \
    9999999999999999999999 $'1794168367070000000\nsecret-clock-output' $'1794168367070000000\n' secret-clock-output; do
    date() { [[ $value != FAIL ]] || return 1; printf '%s\n' "$value"; }
    run --separate-stderr m2t_clock_ms
    [ "$status" = 1 ]; [ -z "$output" ]
    [ "$stderr" = 'm2t: warning: clock measurement unavailable' ]
    run --separate-stderr m2t_clock_utc
    [ "$status" = 1 ]; [ -z "$output" ]
    [ "$stderr" = 'm2t: warning: clock measurement unavailable' ]
  done
}

@test "failed sequential endpoints stay invalid until a complete recovered interval" {
  M2T_TIMING_FILE=$BATS_TEST_TMPDIR/invalid.tsv
  clock_sequence 1794168367070000000 FAIL 1794168367426000000 1794168367427000000
  m2t_timing_start
  m2t_timing_record failed_read 2
  m2t_timing_record invalid_start 69
  m2t_timing_record recovered 0
  printf 'failed_read\tinvalid\t2\ninvalid_start\tinvalid\t69\nrecovered\t0.001\t0\n' >"$BATS_TEST_TMPDIR/expected"
  cmp "$M2T_TIMING_FILE" "$BATS_TEST_TMPDIR/expected"
}

@test "timed test command preserves a PHPUnit failure and retains runner diagnostics" {
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  m2t_select_worktree() { M2T_INTEGRATION_XML=phpunit-m2t.xml.dist; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  m2t_services_ready() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() {
    case "$*" in
      *m2t-run*) return 2 ;;
      *'cat /m2t/out/phase') echo phpunit ;;
      *'cat /m2t/out/timings.tsv') printf 'phpunit\t0.010\t2\n' ;;
    esac
  }
  run finalized_test --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Test
  [ "$status" -eq 2 ]
  [[ $output != *'phpunit phase failed (status 2)'* ]]
  [[ $output == *'| stage phpunit | exit 2 |'* ]]
  grep -q 'phpunit phase failed (status 2)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q $'^runner_wall\t[0-9.]*\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
  grep -q $'^phpunit\t0.010\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
}

finalized_test() {
  local status=0
  m2t_cmd_test "$@" || status=$?
  m2t_run_finalize "$status" || return $?
  return "$status"
}

test_phase_setup() {
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  m2t_select_worktree() { M2T_INTEGRATION_XML=phpunit-m2t.xml.dist; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  m2t_services_ready() { :; }
  m2t_record_last_run() { printf 'recorded\n' >"$BATS_TEST_TMPDIR/recorded"; }
  m2t_compose() {
    printf '%s\n' "$*" >>"$BATS_TEST_TMPDIR/compose-calls"
    case "$*" in
      *'m2t-sync') [[ ${SNAPSHOT_OK:-1} == 1 ]] ;;
      *'rm -f /m2t/out/phase /m2t/out/timings.tsv /m2t/out/junit.xml')
        [[ ${CLEAR_OK:-1} == 1 ]] || return 1
        rm -f "$BATS_TEST_TMPDIR/remote-timings" "$BATS_TEST_TMPDIR/remote-junit" ;;
      *m2t-run*) return "${RUN_STATUS:-0}" ;;
      *'cat /m2t/out/phase') [[ -n ${PHASE:-} ]] && printf '%s\n' "$PHASE" ;;
      *'cat /m2t/out/timings.tsv') [[ -f $BATS_TEST_TMPDIR/remote-timings ]] && cat "$BATS_TEST_TMPDIR/remote-timings" ;;
      *'test -f /m2t/out/junit.xml') [[ -f $BATS_TEST_TMPDIR/remote-junit ]] ;;
      *'cat /m2t/out/junit.xml') cat "$BATS_TEST_TMPDIR/remote-junit" ;;
    esac
  }
}

@test "captured stage lines do not change the host TSV phase list" {
  test_phase_setup
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Test
  [ "$status" -eq 0 ]
  [ "$(cut -f1 "$BATS_TEST_TMPDIR/phases.tsv" | paste -sd, -)" = \
    'phase,prerequisites,image,lock_wait,vendor,services,snapshot,runner_wall' ]
  [[ $stderr != *'runner image: started'* ]]
  grep -q 'runner image: started' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
}

@test "failed snapshot records host timings but does not export stale runner artifacts or record a run" {
  test_phase_setup
  export SNAPSHOT_OK=0
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 1 ]
  [[ $stderr != *'snapshot phase failed (status 1)'* ]]
  grep -q 'snapshot phase failed (status 1)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q $'^services\t[0-9.]*\t0$' "$BATS_TEST_TMPDIR/phases.tsv"
  grep -q $'^snapshot\t[0-9.]*\t1$' "$BATS_TEST_TMPDIR/phases.tsv"
  ! grep -q 'runner_wall\|platform' "$BATS_TEST_TMPDIR/phases.tsv"
  ! grep -q '/m2t/out/\|m2t-run' "$BATS_TEST_TMPDIR/compose-calls"
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  [ ! -e "$BATS_TEST_TMPDIR/recorded" ]
}

@test "preparation failure reads the current marker and retains the runner status" {
  test_phase_setup
  export PHASE=preparation RUN_STATUS=69
  run --separate-stderr finalized_test app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr != *'preparation phase failed (status 69)'* ]]
  [[ $stderr == *'| stage preparation | exit 69 |'* ]]
  grep -q 'preparation phase failed (status 69)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'rm -f /m2t/out/phase' "$BATS_TEST_TMPDIR/compose-calls"
  [ -e "$BATS_TEST_TMPDIR/recorded" ]
}

@test "missing or stale marker is not attributed to an earlier PHPUnit run" {
  test_phase_setup
  export RUN_STATUS=1
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 1 ]
  [[ $stderr != *'runner phase failed (status 1)'* ]]
  export PHASE=unexpected
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 1 ]
  grep -q 'runner phase failed (status 1)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
}

@test "failed runner exec before marker cannot export stale JUnit or timings" {
  test_phase_setup
  printf 'old timings\n' >"$BATS_TEST_TMPDIR/remote-timings"
  printf 'old junit\n' >"$BATS_TEST_TMPDIR/remote-junit"
  export RUN_STATUS=69
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr != *'runner phase failed (status 69)'* ]]
  grep -q 'runner phase failed (status 69)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'rm -f /m2t/out/phase /m2t/out/timings.tsv /m2t/out/junit.xml' "$BATS_TEST_TMPDIR/compose-calls"
  [ ! -e "$BATS_TEST_TMPDIR/remote-timings" ]
  [ ! -e "$BATS_TEST_TMPDIR/remote-junit" ]
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  ! grep -q 'old timings\|old junit' "$BATS_TEST_TMPDIR/phases.tsv"
  grep -q $'^runner_wall\t[0-9.]*\t69$' "$BATS_TEST_TMPDIR/phases.tsv"
}

@test "marker writes in m2t-run precede session re-exec and PHPUnit respectively" {
  local script=/code/runner/bin/m2t-run
  [ "$(grep -n "printf 'preparation" "$script" | cut -d: -f1)" -lt "$(grep -n 'exec setsid' "$script" | cut -d: -f1)" ]
  [ "$(grep -n "printf 'phpunit" "$script" | cut -d: -f1)" -lt "$(grep -n 'php "\${php_args' "$script" | cut -d: -f1)" ]
}

@test "a failed preparation leaves a partial report and retains its exit code" {
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  m2t_select_worktree() { M2T_INTEGRATION_XML=phpunit-m2t.xml.dist; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { exit 78; }
  run m2t_cmd_test --timings "$BATS_TEST_TMPDIR/partial.tsv" app/code/Test
  [ "$status" -eq 78 ]
  grep -q $'^prerequisites\t' "$BATS_TEST_TMPDIR/partial.tsv"
  ! grep -q $'^phpunit\t' "$BATS_TEST_TMPDIR/partial.tsv"
}
