#!/usr/bin/env bats
# tasks.md 6.4: m2t status from Docker labels and the state directory.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/alive"
  export ALIVE=$BATS_TEST_TMPDIR/alive GONE=$BATS_TEST_TMPDIR/gone
  # Instance m2t-alive-1 has running containers; m2t-gone-2 only stopped ones and volumes.
  stub_docker '
    case "$*" in
      "compose version"*|"version --format"*) exit 0 ;;
      "ps -a --filter label=m2t.instance --format"*)
        printf "m2t-alive-1\t%s\t\n" "$ALIVE"
        printf "m2t-alive-1\t%s\tkey1\n" "$ALIVE"
        printf "m2t-gone-2\t%s\tkey2\n" "$GONE" ;;
      "volume ls --filter label=m2t.instance --format"*)
        printf "m2t-gone-2\t%s\tkey2\n" "$GONE" ;;
      "network ls --filter label=m2t.instance --format"*) ;;
      "ps -a --filter label=m2t.instance=m2t-alive-1 --format {{.State}}") printf "running\nrunning\n" ;;
      "ps -a --filter label=m2t.instance=m2t-gone-2 --format {{.State}}") printf "exited\nrunning\n" ;;
    esac'
}

@test "lists every instance once with worktree, state, last run and vendor key" {
  printf '%s\n' "$ALIVE" >"$(m2t_state_dir)/instances/m2t-alive-1.last-run"
  touch -d '2026-10-01 12:34:56' "$(m2t_state_dir)/instances/m2t-alive-1.last-run"
  run --separate-stderr "$M2T_BIN" status
  [ "$status" -eq 0 ]
  [ "${#lines[@]}" -eq 3 ]
  [[ "${lines[0]}" == INSTANCE*STATE*"LAST RUN"*"VENDOR KEY"*WORKTREE ]]
  [[ "$output" =~ m2t-alive-1\ +running\ +2026-10-01\ 12:34:56\ +key1\ +$ALIVE ]]
  [[ "$output" =~ m2t-gone-2\ +stopped\ +never\ +key2 ]]
}

@test "marks instances whose worktree no longer exists as orphaned" {
  run "$M2T_BIN" status
  [[ "$output" == *"$GONE (orphaned: worktree missing)"* ]]
  [[ "$output" != *"$ALIVE (orphaned"* ]]
}

@test "an instance whose run lock is held is busy" {
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 30' _ "$(m2t_state_dir)/locks/m2t-alive-1.lock" &
  holder=$!
  sleep 0.5
  run "$M2T_BIN" status
  kill "$holder"
  [[ "$output" =~ m2t-alive-1\ +busy ]]
}

@test "no instances" {
  stub_docker 'exit 0'
  run --separate-stderr "$M2T_BIN" status
  [ "$status" -eq 0 ]
  [[ "$stderr" == *"no instances"* ]]
}

@test "read-only status never creates missing host state or lock files for discovered labels" {
  [ ! -e "$XDG_STATE_HOME/m2t" ]
  run "$M2T_BIN" status
  [ "$status" = 0 ]
  [[ "$output" == *m2t-alive-1* ]]
  [ ! -e "$XDG_STATE_HOME/m2t" ]
}
