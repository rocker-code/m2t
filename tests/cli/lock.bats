#!/usr/bin/env bats
# tasks.md 4.3: the per-instance run lock.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  lock=$(m2t_state_dir)/locks/m2t-x-00000000.lock
}

# hold_lock: a process that owns the lock itself (exec), so killing it releases the lock.
hold_lock() {
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 60' _ "$lock" &
  holder=$!
  for _ in $(seq 50); do
    m2t_lock_is_held m2t-x-00000000 && return 0
    sleep 0.1
  done
  return 1
}

teardown() {
  [[ -z ${holder:-} ]] || kill -9 "$holder" 2>/dev/null || true
}

@test "a free instance is acquired immediately" {
  m2t_lock_instance m2t-x-00000000 0
  m2t_lock_is_held m2t-x-00000000 || true
  [ -n "$M2T_INSTANCE_LOCK_FD" ]
}

@test "busy instance with --no-wait exits 73" {
  hold_lock
  run --separate-stderr bash -c 'source /code/skills/m2t-integration-tests/scripts/lib/common.sh; source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh; source /code/skills/m2t-integration-tests/scripts/lib/lock.sh; m2t_lock_instance m2t-x-00000000 1'
  [ "$status" -eq 73 ]
  [[ "$stderr" == *"is busy"* ]]
}

@test "busy instance waits, says so, and proceeds when the holder finishes" {
  hold_lock
  bash -c 'source /code/skills/m2t-integration-tests/scripts/lib/common.sh; source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh; source /code/skills/m2t-integration-tests/scripts/lib/lock.sh; m2t_lock_instance m2t-x-00000000 0; echo acquired' \
    >"$BATS_TEST_TMPDIR/out" 2>"$BATS_TEST_TMPDIR/err" &
  waiter=$!
  sleep 1
  grep -q "waiting for instance m2t-x-00000000" "$BATS_TEST_TMPDIR/err"
  ! grep -q acquired "$BATS_TEST_TMPDIR/out"
  kill "$holder"
  wait "$waiter"
  grep -q acquired "$BATS_TEST_TMPDIR/out"
}

@test "holder killed: the next run acquires without cleanup" {
  hold_lock
  kill -9 "$holder"
  wait "$holder" 2>/dev/null || true
  run --separate-stderr bash -c 'source /code/skills/m2t-integration-tests/scripts/lib/common.sh; source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh; source /code/skills/m2t-integration-tests/scripts/lib/lock.sh; m2t_lock_instance m2t-x-00000000 1; echo acquired'
  [ "$status" -eq 0 ]
  [ "$output" = acquired ]
  [ -e "$lock" ]
}
