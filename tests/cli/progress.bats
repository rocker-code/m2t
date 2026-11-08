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
  [[ $stderr == m2t:\ run\ run-* ]]
  [[ $stderr == *$'\nm2t: integration tests | selection:'* ]]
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

@test "unavailable clock retains integration command streams status phases and ownership" {
  date() { case "${*: -1}" in +%s%N|+%Y-%m-%dT%H:%M:%S.%NZ) printf secret-clock-output; return 1 ;; *) command date "$@" ;; esac; }
  for code in 0 2 69 130; do
    m2t_compose() { case "$*" in *m2t-run*) printf 'native stdout\n'; printf 'native stderr\n' >&2; return "$code" ;; esac; }
    run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" Test.php
    [ "$status" = "$code" ]
    [ "$output" = 'native stdout' ]
    [[ $stderr == *'native stderr'* && $stderr == *'duration unavailable'* && $stderr != *secret-clock-output* ]]
    grep -q $'^runner_wall\tinvalid\t'"$code"'$' "$BATS_TEST_TMPDIR/phases.tsv"
    [ "$(grep -c 'services: done (duration unavailable)' <<<"$stderr")" = 1 ]
  done
}

integration_registry_cli() {
  local result=0
  m2t_main test Test.php || result=$?
  exit "$result"
}

@test "registry detects a real command snapshot mutation without changing its success status" {
  make_worktree "$M2T_WORKTREE"
  git -C "$M2T_WORKTREE" init -q
  git -C "$M2T_WORKTREE" add src
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm initial
  m2t_compose() {
    case "$*" in
      *'m2t-sync') printf snapshot-change >>"$M2T_WORKTREE/src/composer.json" ;;
      *'m2t-run '*) printf execution-change >>"$M2T_WORKTREE/src/composer.lock" ;;
    esac
    return 0
  }
  m2t_run_runner_exec() { return 1; }
  run integration_registry_cli
  [[ $status == 0 ]]
  id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
  m2t_run_record_read "$(m2t_run_root)/$id"
  [[ ${R[state]} == passed && ${R[identity]} == ambiguous && ${R[fingerprint]} != "${R[fingerprint_after_snapshot]}" ]]
}

@test "registry captures services failure without inspecting any prior runner report" {
  m2t_services_ready() { return 69; }
  m2t_run_runner_exec() { printf unsafe >"$BATS_TEST_TMPDIR/unsafe-report-read"; return 0; }
  run integration_registry_cli
  [[ $status == 69 ]]
  id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
  dir=$(m2t_run_root)/$id
  m2t_run_record_read "$dir"
  [[ ${R[state]} == failed && ${R[exit_code]} == 69 && ${R[counts]} == null && ! -e $dir/junit.xml && ! -e $BATS_TEST_TMPDIR/unsafe-report-read ]]
}

@test "bare image and vendor failures finalize the registry with the original status and no reports" {
  make_worktree "$M2T_WORKTREE"
  cat >"$BATS_TEST_TMPDIR/bare-failure.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
M2T_HOME=/code/skills/m2t-integration-tests/scripts
M2T_SOURCE=/code
for lib in common cli worktree lock image vendor instance run_registry cmd_runs cmd_test cmd_graphql cmd_down cmd_reset cmd_status cmd_gc; do source "$M2T_HOME/lib/$lib.sh"; done
failure=$2
m2t_require_docker() { :; }
m2t_ensure_runner_image() { if [[ $failure == image ]]; then return 78; fi; }
m2t_ensure_vendor() { return 70; }
m2t_main --worktree "$1" test Test.php
SH
  for phase in image vendor; do
    expected=78; [[ $phase != vendor ]] || expected=70
    run bash "$BATS_TEST_TMPDIR/bare-failure.sh" "$M2T_WORKTREE" "$phase"
    [[ $status == "$expected" ]]
    id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
    dir=$(m2t_run_root)/$id
    m2t_run_record_read "$dir"
    [[ ${R[state]} == failed && ${R[exit_code]} == "$expected" && ${R[counts]} == null && ! -e $dir/junit.xml ]]
    [[ ! -e $DOCKER_LOG ]]
  done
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
