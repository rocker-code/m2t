#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  m2t_select_worktree() { :; }
  m2t_require_docker() { printf 'docker checked\n' >&2; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  m2t_services_ready() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() { :; }
}

@test "integration selection precedes Docker and stages are ordered" {
  run --separate-stderr m2t_cmd_test 'app/code/My Test' --filter Example
  [ "$status" -eq 0 ]
  [[ $stderr == m2t:\ integration\ tests\ \|\ selection:* ]]
  [[ $stderr == *'app/code/My\ Test --filter Example'* ]]
  [[ $stderr == *$'docker checked\nm2t: runner image: started'* ]]
  for label in 'runner image' 'vendor cache' 'instance lock' services 'snapshot sync'; do
    [[ $stderr == *"m2t: $label: started"* ]]
    [[ $stderr == *"m2t: $label: done in "* ]]
  done
  [[ $stderr =~ m2t:\ snapshot\ sync:\ done\ in\ [0-9]+\.[0-9]s ]]
}

@test "usage failure has no selection or Docker work" {
  run --separate-stderr m2t_cmd_test
  [ "$status" -eq 64 ]
  [[ $stderr != *'selection:'* ]]
  [[ $stderr != *'docker checked'* ]]
}

@test "services failure keeps status and announces one failure" {
  m2t_services_ready() { m2t_error 'service readiness failed (failed services: db)'; return 69; }
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr == *'services: failed after '*' (status 69)'* ]]
  [[ $stderr == *'failed services: db'* ]]
  [ "$(grep -c 'services: failed after' <<< "$stderr")" -eq 1 ]
  [[ $stderr != *'snapshot sync: started'* ]]
}

@test "unreadable snapshot keeps 78 and never starts the runner or stale report export" {
  m2t_compose() {
    case "$*" in
      *'m2t-sync') m2t_error 'snapshot source unreadable: src/app/code/Example.php'; return 78 ;;
      *'m2t-run'*|*'cat /m2t/out/'*) printf 'unsafe\n' >"$BATS_TEST_TMPDIR/unsafe" ;;
    esac
  }
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 78 ]
  [[ $stderr == *'snapshot sync: failed after '*' (status 78)'* ]]
  [[ $stderr == *'snapshot source unreadable: src/app/code/Example.php'* ]]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  grep -q $'^snapshot\t[0-9.]*\t78$' "$BATS_TEST_TMPDIR/phases.tsv"
}
