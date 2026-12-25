#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  make_initialized_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_RUNNER_IMAGE_ID=sha256:$(printf '%064d' 1)
  m2t_require_docker() { :; }
  docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_prepare_persistent_database() { :; }
  # This fixture proves ownership publication/lock order, not SQL liveness.
  # Real orphan and unlabeled session admission live in tests/live/db-sql.py.
  m2t_sql_activity() { :; }
  m2t_services_ready() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-run '*)
        [[ $* == *M2T_DB_OPERATION=* ]] || return 78
        printf 'runner-stage\n' >>"$BATS_TEST_TMPDIR/events"
        return "${fixture_status:-0}" ;;
      *'cat /m2t/out/phase') printf 'phpunit\n' ;;
    esac
  }
  m2t_integration_operation() {
    # Probe using distinct open descriptions: neither lock may be released
    # between execution and administrative/phase finalization.
    local root name worktree
    root=$(m2t_state_dir)
    name=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])' <<<"$M2T_ENVIRONMENT")
    worktree=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["worktree_id"])' <<<"$M2T_ENVIRONMENT")
    if flock -n "$root/locks/$name.lock" -c true ||
      flock -n "$root/locks/v2-admission-$worktree.lock" -c true; then
      return 73
    fi
    case $1 in
      begin)
        printf 'authorize\n' >>"$BATS_TEST_TMPDIR/events"
        printf '%064d\n' 2 ;;
      finish)
        [[ $2 == --status && $3 == "${fixture_status:-0}" ]] || return 78
        printf 'attest\n' >>"$BATS_TEST_TMPDIR/events"
        [[ ${fixture_attest_status:-0} == 0 ]] || return "$fixture_attest_status"
        if [[ $3 == 0 ]]; then printf 'publish\n' >>"$BATS_TEST_TMPDIR/events"; fi ;;
    esac
  }
}

@test "integration holds admission/scope through authorize stage attest then publish" {
  run m2t_cmd_test Test.php
  [ "$status" = 0 ]
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'authorize\nrunner-stage\nattest\npublish' ]
}

@test "failed SQL admission has already revoked earlier search use under lock" {
  m2t_search_service() {
    if [[ $1 == invalidate ]]; then
      [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} == 2 && $M2T_SEARCH_RUN == run-* ]] || return 1
      echo invalidate >>"$BATS_TEST_TMPDIR/events"
    fi
  }
  m2t_sql_activity() { echo sql >>"$BATS_TEST_TMPDIR/events"; return 73; }
  run -73 m2t_cmd_test Test.php
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'invalidate\nsql' ]
}

@test "known PHPUnit failure attests ownership without publishing phase success" {
  fixture_status=19
  run m2t_cmd_test Test.php
  [ "$status" = 19 ]
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'authorize\nrunner-stage\nattest' ]
}

@test "attestation failure cannot turn passing tests into success or mask failed PHPUnit" {
  fixture_attest_status=78
  run m2t_cmd_test Test.php
  [ "$status" = 78 ]
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'authorize\nrunner-stage\nattest' ]
  rm "$BATS_TEST_TMPDIR/events"
  fixture_status=19
  run m2t_cmd_test Test.php
  [ "$status" = 19 ]
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'authorize\nrunner-stage\nattest' ]
}
