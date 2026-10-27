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
  m2t_instance_up() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() {
    case "$*" in
      *m2t-run*) return 2 ;;
      *'cat /m2t/out/timings.tsv') printf 'phpunit\t0.010\t2\n' ;;
    esac
  }
  run m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Test
  [ "$status" -eq 2 ]
  grep -q $'^runner_wall\t[0-9.]*\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
  grep -q $'^phpunit\t0.010\t2$' "$BATS_TEST_TMPDIR/phases.tsv"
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
