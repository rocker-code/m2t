#!/usr/bin/env bats
# Functional identity is deliberately distinct from integration and from other CI jobs.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt
}

@test "same canonical checkout and token select the same functional instance" {
  m2t_select_graphql_instance run-123-attempt-1
  first=$M2T_INSTANCE
  [[ $first == m2t-gql-* ]]
  [ "$first" != "$(m2t_instance_name "$M2T_WORKTREE")" ]
  m2t_select_graphql_instance run-123-attempt-1
  [ "$first" = "$M2T_INSTANCE" ]
}

@test "the same checkout with different jobs has different mutable instance names" {
  m2t_select_graphql_instance run-123-attempt-1
  first=$M2T_INSTANCE
  m2t_select_graphql_instance run-123-attempt-2
  [ "$first" != "$M2T_INSTANCE" ]
  [ "${#M2T_INSTANCE}" -le 63 ]
}

@test "invalid identity is rejected before docker is touched" {
  for token in '../other' '/root' '*bad' 'a b' '=bad'; do
    run --separate-stderr m2t_select_graphql_instance "$token"
    [ "$status" -eq 64 ]
    [[ "$stderr" == *"--sandbox-id"* ]]
  done
  long=$(printf '%0129d' 1)
  run m2t_select_graphql_instance "$long"
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "functional instance lock reports busy with no-wait" {
  m2t_select_graphql_instance job-1
  exec {fd}>>"$(m2t_state_dir)/locks/$M2T_INSTANCE.lock"
  flock -x "$fd"
  run --separate-stderr bash -c '
    source /code/skills/m2t-integration-tests/scripts/lib/common.sh
    source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh
    source /code/skills/m2t-integration-tests/scripts/lib/lock.sh
    m2t_lock_instance "$1" 1
  ' _ "$M2T_INSTANCE"
  [ "$status" -eq 73 ]
  [[ "$stderr" == *"busy"* ]]
  exec {fd}>&-
}

@test "reset defaults to integration, but graphql reset removes only selected functional instance" {
  m2t_require_docker() { :; }
  m2t_instance_exists() { return 0; }
  m2t_instance_remove() { printf '%s\n' "$1" >"$BATS_TEST_TMPDIR/removed"; }
  m2t_cmd_reset --scope graphql --sandbox-id job-1
  expected=$(m2t_graphql_instance_name "$BATS_TEST_TMPDIR/wt" job-1)
  [ "$(cat "$BATS_TEST_TMPDIR/removed")" = "$expected" ]
  [ "$expected" != "$(m2t_instance_name "$BATS_TEST_TMPDIR/wt")" ]
}

@test "down selects exact functional job and rejects job token without functional scope" {
  m2t_require_docker() { :; }
  m2t_instance_exists() { return 0; }
  m2t_instance_remove() { printf '%s\n' "$1" >"$BATS_TEST_TMPDIR/removed"; }
  m2t_cmd_down --scope graphql --sandbox-id job-2
  [ "$(cat "$BATS_TEST_TMPDIR/removed")" = "$(m2t_graphql_instance_name "$BATS_TEST_TMPDIR/wt" job-2)" ]
  run --separate-stderr m2t_cmd_down --sandbox-id job-1
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"requires --scope graphql"* ]]
  run --separate-stderr m2t_cmd_down --scope graphql --sandbox-id=
  [ "$status" -eq 64 ]
}

@test "gc skips a locked GraphQL job without touching the other job at the same path" {
  local busy other_job
  busy=$(m2t_graphql_instance_name "$M2T_WORKTREE_ARG" job-busy)
  other_job=$(m2t_graphql_instance_name "$M2T_WORKTREE_ARG" job-idle)
  m2t_require_docker() { :; }
  m2t_list_instances() {
    printf '%s\t%s\tkey\n%s\t%s\tkey\n' "$busy" "$M2T_WORKTREE_ARG" "$other_job" "$M2T_WORKTREE_ARG"
  }
  m2t_last_activity() { echo 0; }
  m2t_instance_size() { echo 0; }
  m2t_instance_remove() { printf '%s\n' "$1" >>"$BATS_TEST_TMPDIR/removed"; }
  m2t_volumes_size() { echo 0; }
  docker() { :; }
  exec {fd}>>"$(m2t_state_dir)/locks/$busy.lock"
  flock -x "$fd"
  m2t_cmd_gc --idle 0s
  [ "$(cat "$BATS_TEST_TMPDIR/removed")" = "$other_job" ]
  exec {fd}>&-
}
