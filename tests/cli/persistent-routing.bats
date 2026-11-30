#!/usr/bin/env bats

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  export PYTHONDONTWRITEBYTECODE=1
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=$(m2t_instance_name "$M2T_WORKTREE")
  M2T_TMP=$BATS_TEST_TMPDIR
}

@test "v2 selection refuses a legacy environment before creating private ownership" {
  m2t_instance_exists() { return 0; }
  run m2t_select_persistent_environment integration '' 1
  [ "$status" = 78 ]
  [[ $output == *'legacy environment'*'down --scope integration --dry-run'* ]]
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
}

@test "inconclusive legacy Docker inventory cannot authorize an empty environment" {
  stub_docker 'case $1 in ps) exit 0 ;; volume) exit 42 ;; *) exit 0 ;; esac'
  run m2t_select_persistent_environment integration '' 1
  [ "$status" = 78 ]
  [[ $output == *'cannot verify legacy environment'* ]]
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
}

@test "v2 selection holds full environment admission and replaces only runtime identity" {
  stub_docker 'exit 0'
  m2t_instance_exists() { return 1; }
  m2t_select_persistent_environment integration '' 1
  [[ $M2T_INSTANCE == m2t-v2-* ]]
  [[ $M2T_ENVIRONMENT_DIGEST =~ ^[a-f0-9]{64}$ ]]
  [ "${#M2T_ENVIRONMENT_LOCK_FDS[@]}" = 2 ]
  [ -d "$M2T_WORKTREE/src" ]
  [ -f "$XDG_STATE_HOME/m2t/environments-v2/$M2T_INSTANCE/ownership.json" ]
  m2t_unlock_environment
}

@test "application resource verification refuses same-name foreign storage" {
  python3 - "$M2T_HOME/lib" "$M2T_WORKTREE" <<'PY'
import json
import sys
sys.path.insert(0, sys.argv[1])
import environment
import runtime_environment as runtime
expected = environment.identity(sys.argv[2], "integration", "")
def docker(*args):
    if args[:2] == ("ps", "-aq"):
        return ""
    if args[:2] == ("volume", "ls"):
        return expected["name"] + "_app"
    if args[:2] == ("network", "ls"):
        return ""
    if args[:2] == ("volume", "inspect"):
        return json.dumps([{"Labels": {}}])
    raise AssertionError("unexpected operation")
runtime.docker = docker
try:
    runtime.verify(expected)
except ValueError:
    pass
else:
    raise AssertionError("Compose could adopt foreign application storage")
PY
}

@test "integration routes admission vendor database services and current source in order" {
  events=$BATS_TEST_TMPDIR/events
  m2t_select_worktree() { :; }
  m2t_run_begin() { :; }
  m2t_run_update() { :; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_select_persistent_environment() { printf 'admission\n' >>"$events"; }
  m2t_ensure_vendor() { printf 'vendor\n' >>"$events"; }
  m2t_prepare_persistent_database() { printf 'database\n' >>"$events"; }
  m2t_integration_operation() {
    case $1 in
      begin) printf 'authorize\n' >>"$events"; printf '%064d\n' 1 ;;
      idle) printf 'quiescence\n' >>"$events" ;;
      finish) printf 'attest-publish\n' >>"$events" ;;
    esac
  }
  m2t_services_ready() { printf 'services\n' >>"$events"; }
  m2t_compose() {
    case "$*" in
      *m2t-sync) printf 'source\n' >>"$events" ;;
      *m2t-run*) printf 'test\n' >>"$events" ;;
    esac
  }
  m2t_record_last_run() { :; }
  m2t_cmd_test Test.php
  [ "$(cat "$events")" = $'admission\nvendor\ndatabase\nservices\nquiescence\nsource\nauthorize\ntest\nattest-publish' ]
}

@test "group child credential failure retains the supervisor's exact v2 target" {
  stub_docker 'exit 0'
  M2T_WORKTREE_ARG=$M2T_WORKTREE
  legacy=$M2T_INSTANCE
  m2t_select_persistent_environment integration '' 1
  expected=$M2T_INSTANCE
  m2t_lock_instance "$legacy" 1
  rm "$HOME/.composer/auth.json"
  failed_child() {
    M2T_TMP=$(mktemp -d "$BATS_TEST_TMPDIR/child.XXXXXX")
    trap 'm2t_cli_exit "$?"' EXIT
    m2t_test_single "$M2T_INSTANCE_LOCK_FD" '' Test.php
  }
  run failed_child
  [ "$status" = 70 ]
  record=$(find "$XDG_STATE_HOME/m2t/runs" -name run.json -print -quit)
  python3 - "$record" "$expected" <<'PY'
import json
import sys
value = json.load(open(sys.argv[1]))
assert value["process"]["instance"] == sys.argv[2]
assert value["terminal"] and value["exit_code"] == 70
PY
  ! grep -E '^image |^run |compose .*up' "$DOCKER_LOG"
  m2t_unlock_instance
  m2t_unlock_environment
}

@test "search refusal precedes integration database preparation and service startup" {
  local events="$BATS_TEST_TMPDIR/legacy"
  m2t_select_worktree() { :; }
  m2t_require_docker() { :; }
  m2t_vendor_preflight() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_select_persistent_environment() { printf 'selection\n' >>"$events"; }
  m2t_search_prepare() { printf 'guard\n' >>"$events"; return 78; }
  m2t_ensure_vendor() { touch "$events.mutated"; }
  m2t_prepare_persistent_database() { touch "$events.mutated"; }
  m2t_services_ready() { touch "$events.mutated"; }

  run m2t_cmd_test dev/tests/integration/testsuite/ExampleTest.php
  [ "$status" -eq 78 ]
  [ "$(cat "$events")" = $'selection\nguard' ]
  [ ! -e "$events.mutated" ]
}
