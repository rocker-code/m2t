#!/usr/bin/env bats

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/project"
  wt=$BATS_TEST_TMPDIR/project
}

teardown() {
  m2t_unlock_environment
  if [[ -n ${holder:-} ]]; then
    touch "$BATS_TEST_TMPDIR/release"
    wait "$holder"
  fi
}

hold_environment() {
  local scope=$1 root=$2
  (
    m2t_lock_environment "$scope" "$root" '' 0
    touch "$BATS_TEST_TMPDIR/ready"
    # Bounded handshake, not a timing assumption about acquiring the lock.
    for ((i=0; i<200; i++)); do
      [[ ! -e $BATS_TEST_TMPDIR/release ]] || exit 0
      sleep .05
    done
    exit 1
  ) &
  holder=$!
  for ((i=0; i<200; i++)); do
    [[ ! -e $BATS_TEST_TMPDIR/ready ]] || return 0
    sleep .05
  done
  return 1
}

@test "same environment no-wait is busy and releases partial descriptors" {
  hold_environment integration "$wt"
  run m2t_lock_environment integration "$wt" '' 1
  [ "$status" -eq 73 ]
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" -eq 0 ]
}

@test "selected requires existing lifetime and update locks and never waits on admission" {
  hold_environment integration "$wt"
  id=run-20261225T120000Z-1234abcd
  dir=$XDG_STATE_HOME/m2t/runs/$id
  (umask 077; mkdir -p "$dir"; touch "$dir/lock")
  run -78 "$M2T_BIN" --worktree "$wt" gc selected --stop-search "$id" --yes
  [ ! -e "$dir/update.lock" ]
  (umask 077; touch "$dir/update.lock")
  run -73 "$M2T_BIN" --worktree "$wt" gc selected --stop-search "$id" --yes
  [[ $output == *'preserved busy' ]]
  flock -n "$dir/lock" -c true
}

@test "different worktrees and independent scopes execute concurrently" {
  hold_environment integration "$wt"
  m2t_lock_environment graphql "$wt" '' 1
  m2t_unlock_environment
  make_worktree "$BATS_TEST_TMPDIR/second"
  m2t_lock_environment integration "$BATS_TEST_TMPDIR/second" '' 1
  m2t_unlock_environment
}

@test "exclusive worktree teardown refuses admission before taking scope locks" {
  hold_environment integration "$wt"
  identity=$(m2t_environment identity graphql "$wt")
  id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["worktree_id"])' <<<"$identity")
  name=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])' <<<"$identity")
  status=0
  m2t_lock_environment_set "$id" teardown 0 "$name" || status=$?
  [ "$status" -eq 73 ]
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" -eq 0 ]
  m2t_lock_environment graphql "$wt" '' 1
}

@test "multi-scope teardown rolls back every acquired lock on busy workspace" {
  identity=$(m2t_environment identity graphql "$wt")
  id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["worktree_id"])' <<<"$identity")
  first=m2t-v2-000000000000000000000000
  second=m2t-v2-ffffffffffffffffffffffff
  dir=$(m2t_state_dir)
  (
    exec {scope_fd}>>"$dir/locks/$second.lock"
    flock -x "$scope_fd"
    touch "$BATS_TEST_TMPDIR/ready"
    for ((i=0; i<200; i++)); do
      [[ ! -e $BATS_TEST_TMPDIR/release ]] || exit 0
      sleep .05
    done
    exit 1
  ) &
  holder=$!
  for ((i=0; i<200; i++)); do
    [[ ! -e $BATS_TEST_TMPDIR/ready ]] || break
    sleep .05
  done
  [ -e "$BATS_TEST_TMPDIR/ready" ]
  status=0
  m2t_lock_environment_set "$id" teardown 1 "$second" "$first" || status=$?
  [ "$status" -eq 73 ]
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" -eq 0 ]
  ! m2t_lock_is_held "$first"
  ! m2t_lock_is_held "v2-admission-$id"
}

@test "ownership conflicts release admission and workspace locks" {
  m2t_lock_environment integration "$wt" '' 1
  path=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["path"])' <<<"$M2T_ENVIRONMENT")
  m2t_unlock_environment
  printf '{}\n' >"$path/ownership.json"
  status=0
  m2t_lock_environment integration "$wt" '' 1 || status=$?
  [ "$status" -eq 78 ]
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" -eq 0 ]
}

@test "custom Composer directory is forwarded through admission and ownership" {
  root=$BATS_TEST_TMPDIR/custom-project
  mkdir -p "$root/packages/tool"
  printf '{}' >"$root/packages/tool/composer.json"
  m2t_lock_environment tool "$root" '' 1 packages/tool
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" -eq 2 ]
  expected=$(m2t_environment verify tool "$root" '' packages/tool)
  [ "$M2T_ENVIRONMENT" = "$expected" ]
}
