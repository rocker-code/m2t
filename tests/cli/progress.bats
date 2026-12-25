#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  stub_integration_ownership
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  M2T_INSTANCE=m2t-test
  make_initialized_worktree "$M2T_WORKTREE"
  M2T_WORKTREE_ARG=$M2T_WORKTREE
  m2t_require_docker() { printf 'docker checked\n' >&2; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  # This suite isolates run-stage/output behavior; real v2 admission and
  # provisioning are covered by environment-lock/persistent-routing fixtures.
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
  m2t_services_ready() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() { :; }
}

@test "nested integration uses configured inputs and explicit override with correct reports" {
  git init -q "$M2T_WORKTREE"
  mkdir "$M2T_WORKTREE/backend"
  mv "$M2T_WORKTREE/src" "$M2T_WORKTREE/backend/magento"
  suite=$M2T_WORKTREE/backend/magento/dev/tests/integration
  printf '%s\n' '{"version":1,"magento_root":"backend/magento","integration":{"phpunit":"project.xml","install_config":"etc/custom.php.dist"}}' >"$M2T_WORKTREE/.m2t/config.json"
  unset M2T_WORKTREE_ARG
  cd "$M2T_WORKTREE/backend/magento/app/code"
  run -78 m2t_cmd_test app/code
  [[ $output == *project.xml* ]]
  echo '<phpunit/>' >"$suite/project.xml"
  run -78 m2t_cmd_test app/code
  [[ $output == *etc/custom.php.dist* ]]
  mv "$suite/etc/install-config-mysql.php.dist" "$suite/etc/custom.php.dist"
  run -78 m2t_cmd_test --config ../project.xml app/code
  [ ! -e "$XDG_STATE_HOME/m2t/runs" ]
  m2t_compose() {
    case "$*" in
      *'m2t-run '*)
        printf '%s\n' "$M2T_MAGENTO_ROOT" "$M2T_INTEGRATION_INSTALL" "$@" >"$BATS_TEST_TMPDIR/args"
        return 2 ;;
      *'cat /m2t/out/timings.tsv') printf 'phpunit\t1\t2\n' ;;
      *'cat /m2t/out/junit.xml') echo '<testsuite tests="1"/>' ;;
    esac
  }
  run -2 m2t_cmd_test 'app/code/*/Test' --filter 'two words'
  for arg in backend/magento etc/custom.php.dist project.xml 'app/code/*/Test' 'two words'; do
    grep -Fx "$arg" "$BATS_TEST_TMPDIR/args"
  done
  run -2 m2t_cmd_test --config phpunit.xml.dist --junit "$BATS_TEST_TMPDIR/report.xml" \
    --timings "$BATS_TEST_TMPDIR/report.tsv" app/code
  grep -Fx phpunit.xml.dist "$BATS_TEST_TMPDIR/args"
  grep -Fq 'integration tests (config project.xml)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -Fq 'integration tests (config phpunit.xml.dist)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep 'tests="1"' "$BATS_TEST_TMPDIR/report.xml"
  grep -F $'phpunit\t1\t2' "$BATS_TEST_TMPDIR/report.tsv"
}

@test "integration selection precedes Docker and stages are ordered" {
  run --separate-stderr m2t_cmd_test 'app/code/My Test' --filter Example
  [ "$status" -eq 0 ]
  [[ $stderr == m2t:\ run\ run-* ]]
  [[ $stderr != *'app/code/My\ Test --filter Example'* ]]
  local log
  log=$(echo "$XDG_STATE_HOME"/m2t/runs/run-*/output.log)
  grep -Fq 'integration tests (config phpunit.xml.dist) | selection:' "$log"
  awk '/integration tests .*selection:/ {seen=1} /docker checked/ {exit !seen}' "$log"
  [[ $stderr != *phpunit.xml.dist* && ${#stderr} -lt 1024 ]]
  grep -Fq 'app/code/My\ Test --filter Example' "$log"
  grep -q 'docker checked' "$log"
  for label in 'runner image' 'environment lock' 'vendor cache' services 'snapshot sync' 'ownership attestation'; do
    [[ $stderr != *"m2t: $label: started"* ]]
    grep -q "m2t: $label: started" "$log"
    grep -q "m2t: $label: done in " "$log"
  done
  grep -Eq 'm2t: snapshot sync: done in [0-9]+\.[0-9]s' "$log"
}

@test "usage failure has no selection or Docker work" {
  run --separate-stderr m2t_cmd_test
  [ "$status" -eq 64 ]
  [[ $stderr != *'selection:'* ]]
  [[ $stderr != *'docker checked'* ]]
}

@test "unavailable clock retains integration command streams status phases and ownership" {
  date() { case "${*: -1}" in +%s%N) printf secret-clock-output; return 1 ;; *) command date "$@" ;; esac; }
  for code in 0 2 69 130; do
    m2t_compose() { case "$*" in *m2t-run*) printf 'native stdout\n'; printf 'native stderr\n' >&2; return "$code" ;; esac; }
    run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" Test.php
    [ "$status" = "$code" ]
    [[ "$output$stderr" != *'native stdout'* && "$output$stderr" != *'native stderr'* && $stderr != *secret-clock-output* ]]
    local log
    log=$(find "$XDG_STATE_HOME/m2t/runs" -name output.log -printf '%T@ %p\n' | sort -nr | head -1 | cut -d' ' -f2-)
    grep -q 'native stdout' "$log"
    grep -q 'native stderr' "$log"
    grep -q 'duration unavailable' "$log"
    grep -q $'^runner_wall\tinvalid\t'"$code"'$' "$BATS_TEST_TMPDIR/phases.tsv"
    [ "$(grep -c 'services: done (duration unavailable)' "$log")" = 1 ]
  done
}

integration_registry_cli() {
  local result=0
  m2t_main --worktree "$M2T_WORKTREE" test Test.php || result=$?
  exit "$result"
}

@test "invalid duration clock does not invent a verified duration or change final run status" {
  date() { case "${*: -1}" in +%s%N) return 1 ;; *) command date "$@" ;; esac; }
  run --separate-stderr integration_registry_cli
  if [[ $status != 0 ]]; then printf 'status=%s stdout=%s stderr=%s\n' "$status" "$output" "$stderr" >&3; fi
  [ "$status" -eq 0 ]
  [[ $stderr == *'duration unavailable'* ]]
  local id
  id=$(sed -n 's/^m2t: run //p' <<<"$stderr" | head -n1)
  m2t_run_record_read "$(m2t_run_root)/$id"
  [[ ${R[state]} == passed && ${R[duration_ms]} == null && ${R[identity]} == unavailable ]]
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
m2t_instance_exists() { return 1; }
m2t_application_idle() { :; }
m2t_search_service() {
  case $1 in
    preflight|invalidate) : ;;
    prepare) printf 'fixture-search:dev\t128m\n' ;;
    *) return 64 ;;
  esac
}
m2t_sql_activity() { :; }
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
  [[ $stderr != *'services: failed after '*' (status 69)'* ]]
  local log
  log=$(echo "$XDG_STATE_HOME"/m2t/runs/run-*/output.log)
  grep -q 'failed services: db' "$log"
  [ "$(grep -c 'services: failed after' "$log")" -eq 1 ]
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
  [[ $stderr != *'snapshot sync: failed after '*' (status 78)'* ]]
  grep -q 'snapshot sync: failed after' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'snapshot source unreadable: src/app/code/Example.php' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  grep -q $'^snapshot\t[0-9.]*\t78$' "$BATS_TEST_TMPDIR/phases.tsv"
}
