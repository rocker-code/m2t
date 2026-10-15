#!/usr/bin/env bats
# tasks.md 6.1: create-or-reuse and startup failure handling.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_INSTANCE=m2t-wt-12345678 M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  export M2T_VENDOR_KEY=k M2T_VENDOR_VOLUME=m2t-vendor-k M2T_RUNNER_IMAGE=r
}

@test "up waits for health with M2T_STARTUP_TIMEOUT" {
  stub_docker 'exit 0'
  M2T_STARTUP_TIMEOUT=42 m2t_instance_up
  grep -q -- "compose -p m2t-wt-12345678 -f /code/skills/m2t-integration-tests/scripts/compose/instance.yaml up -d --wait --wait-timeout 42" "$DOCKER_LOG"
}

@test "an unhealthy service exits 69 and is named" {
  stub_docker '
    [[ "$*" == *" up "* ]] && { echo "container m2t-wt-12345678-db-1 is unhealthy" >&2; exit 1; }
    [[ "$*" == *" ps "* ]] && printf "%s\t%s\t%s\n" amqp running healthy db running unhealthy runner running healthy search running starting
    exit 0'
  run --separate-stderr m2t_instance_up
  [ "$status" -eq 69 ]
  [[ "$stderr" == *"failed: db (running, unhealthy); still starting: search"* ]]
  [[ "$stderr" != *amqp* ]]
}

@test "an invalid M2T_STARTUP_TIMEOUT is a configuration error (78)" {
  stub_docker 'exit 0'
  M2T_STARTUP_TIMEOUT=soon run --separate-stderr m2t_instance_up
  [ "$status" -eq 78 ]
}

@test "last run is recorded in the state directory, not the worktree" {
  m2t_record_last_run
  [ "$(cat "$XDG_STATE_HOME/m2t/instances/m2t-wt-12345678.last-run")" = "$M2T_WORKTREE" ]
}
