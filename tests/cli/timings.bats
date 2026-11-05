#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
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

@test "timed test command preserves a PHPUnit failure and streams runner phases" {
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  m2t_select_worktree() { :; }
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
  run m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Test
  [ "$status" -eq 2 ]
  [[ $output == *'phpunit phase failed (status 2)'* ]]
  grep -q $'^runner_wall\t[0-9.]*\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
  grep -q $'^phpunit\t0.010\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
}

test_phase_setup() {
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  m2t_select_worktree() { :; }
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

@test "live stage lines do not change the host TSV phase list" {
  test_phase_setup
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Test
  [ "$status" -eq 0 ]
  [ "$(cut -f1 "$BATS_TEST_TMPDIR/phases.tsv" | paste -sd, -)" = \
    'phase,prerequisites,image,vendor,lock_wait,services,snapshot,runner_wall' ]
  [[ $stderr == *'runner image: started'* ]]
}

@test "failed snapshot records host timings but does not export stale runner artifacts or record a run" {
  test_phase_setup
  export SNAPSHOT_OK=0
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 1 ]
  [[ $stderr == *'snapshot phase failed (status 1)'* ]]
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
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr == *'preparation phase failed (status 69)'* ]]
  grep -q 'rm -f /m2t/out/phase' "$BATS_TEST_TMPDIR/compose-calls"
  [ -e "$BATS_TEST_TMPDIR/recorded" ]
}

@test "missing or stale marker is not attributed to an earlier PHPUnit run" {
  test_phase_setup
  export RUN_STATUS=1
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 1 ]
  [[ $stderr == *'runner phase failed (status 1)'* ]]
  export PHASE=unexpected
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 1 ]
  [[ $stderr == *'runner phase failed (status 1)'* ]]
}

@test "failed runner exec before marker cannot export stale JUnit or timings" {
  test_phase_setup
  printf 'old timings\n' >"$BATS_TEST_TMPDIR/remote-timings"
  printf 'old junit\n' >"$BATS_TEST_TMPDIR/remote-junit"
  export RUN_STATUS=69
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr == *'runner phase failed (status 69)'* ]]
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
  m2t_select_worktree() { :; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { exit 78; }
  run m2t_cmd_test --timings "$BATS_TEST_TMPDIR/partial.tsv" app/code/Test
  [ "$status" -eq 78 ]
  grep -q $'^prerequisites\t' "$BATS_TEST_TMPDIR/partial.tsv"
  ! grep -q $'^phpunit\t' "$BATS_TEST_TMPDIR/partial.tsv"
}
