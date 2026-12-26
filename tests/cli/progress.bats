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
  m2t_main --worktree "$M2T_WORKTREE" test Test.php "$@" || result=$?
  exit "$result"
}

@test "direct test memory enables one runner launch without consuming forwarded arguments or changing run memory" {
  m2t_compose() {
    case "$*" in
      *'m2t-run '*) printf '%s\n' "$@" >>"$BATS_TEST_TMPDIR/launch" ;;
    esac
  }
  m2t_run_runner_exec() { return 1; }
  run -0 integration_registry_cli
  [[ $(grep -cF 'M2T_TEST_MEMORY_REQUEST=' "$BATS_TEST_TMPDIR/launch") == 0 ]]
  grep -Fx 'M2T_OBSERVE_PHP_MEMORY=1' "$BATS_TEST_TMPDIR/launch"
  [[ $output != *'test memory'* ]]
  : >"$BATS_TEST_TMPDIR/launch"
  run -0 integration_registry_cli -- --filter 'two words' --test-memory
  [[ $(grep -cF 'M2T_TEST_MEMORY_REQUEST=' "$BATS_TEST_TMPDIR/launch") == 0 ]]
  grep -Fx -- '--test-memory' "$BATS_TEST_TMPDIR/launch"
  grep -Fx 'two words' "$BATS_TEST_TMPDIR/launch"
  : >"$BATS_TEST_TMPDIR/launch"
  run -0 integration_registry_cli --test-memory -- --filter 'two words'
  id=$(sed -n 's/^m2t: run //p' <<<"$output")
  grep -Fx "M2T_TEST_MEMORY_REQUEST=$id" "$BATS_TEST_TMPDIR/launch"
  grep -Fx 'M2T_OBSERVE_PHP_MEMORY=1' "$BATS_TEST_TMPDIR/launch"
  grep -Fx 'two words' "$BATS_TEST_TMPDIR/launch"
  [[ $(grep -c '^m2t-run$' "$BATS_TEST_TMPDIR/launch") == 1 ]]
  [[ $(grep -cFx -- '--test-memory' "$BATS_TEST_TMPDIR/launch") == 0 ]]
  [[ $output == *'test memory unavailable'*'M2T: passed'* ]]
}

memory_frame() {
  printf '\nM2T_TEST_MEMORY_V1\t%s\t%s\n' "$1" "$2" >&2
}

@test "private test memory ranking validates sample pairs and bounds positive growth in stable order" {
  m2t_compose() {
    if [[ " $* " == *' m2t-run '* ]]; then
      local n delta
      printf 'native unterminated progress' >&2
      memory_frame run-20260101T000000Z-deadbeef '["start",1,"stale",1]'
      memory_frame run-20260101T000000Z-deadbeef '["sample",1,1,999999,999998]'
      for n in {1..8}; do
        delta=$((n * 10))
        case $n in 1) delta=-10 ;; 2) delta=0 ;; 8) delta=70 ;; esac
        memory_frame "$M2T_RUN_ID" "[\"start\",$n,\"PrivateTest::testRepeated\",100]"
        memory_frame "$M2T_RUN_ID" "[\"sample\",$n,100,$((100 + delta)),$delta]"
      done
      memory_frame "$M2T_RUN_ID" '["start",9,"incomplete child",null]'
      memory_frame "$M2T_RUN_ID" '["unavailable",9]'
      memory_frame "$M2T_RUN_ID" '["start",10,"bad delta",1]'
      memory_frame "$M2T_RUN_ID" '["sample",10,1,999,9999]'
      memory_frame "$M2T_RUN_ID" '["start",11,"torn",5]'
      printf 'M2T_TEST_MEMORY_V1\t%s\t["sample",11,5,99999\n' "$M2T_RUN_ID" >&2
      memory_frame "$M2T_RUN_ID" '["done",11]'
    fi
  }
  m2t_run_runner_exec() { return 1; }
  run -0 integration_registry_cli --test-memory
  id=$(sed -n 's/^m2t: run //p' <<<"$output")
  [[ $output == *'test memory partial'* && $output != *'PrivateTest'* ]]
  dir=$(m2t_run_root)/$id
  run -0 "$M2T_BIN" logs "$id" --tail 100
  [[ $output == *'"sample",1,100,90,-10'* && $output == *'"sample",2,100,100,0'* ]]
  [[ $output == *'M2T test memory: partial | measured 8'* ]]
  [[ $(sed -n 's/^M2T test memory rank: .* | occurrence \([0-9]*\) | .*/\1/p' <<<"$output") == $'7\n8\n6\n5\n4' ]]
  [[ $(stat -c '%a' "$dir/output.log") == 600 ]]
  [[ $(grep -c 'PrivateTest' "$dir/run.json") == 0 ]]
}

@test "complete test memory with only a zero delta reports no positive growth" {
  m2t_compose() {
    if [[ " $* " == *' m2t-run '* ]]; then
      memory_frame "$M2T_RUN_ID" '["start",1,"no allocation growth",100]'
      memory_frame "$M2T_RUN_ID" '["sample",1,100,100,0]'
      memory_frame "$M2T_RUN_ID" '["done",1]'
    fi
  }
  m2t_run_runner_exec() { return 1; }
  run -0 integration_registry_cli --test-memory
  id=$(sed -n 's/^m2t: run //p' <<<"$output")
  run -0 "$M2T_BIN" logs "$id" --tail 30
  [[ $output == *'M2T test memory: complete | measured 1'*'M2T test memory: no positive growth'* ]]
  [[ $output != *'M2T test memory rank:'* ]]
}

@test "a signalled integration exits 130 and retains previously captured host samples without the runner" {
  local sample='["sample",1,100,130,30]'
  m2t_run_runner_exec() { return 1; }
  m2t_compose() {
    case " $* " in
      *' m2t-run '*)
        memory_frame "$M2T_RUN_ID" '["start",1,"finished test",100]'
        memory_frame "$M2T_RUN_ID" "$sample"
        memory_frame "$M2T_RUN_ID" '["start",2,"unfinished test",130]'
        local cli_pid=$BASHPID log="$M2T_RUN_DIR/output.log" expected_frame
        printf -v expected_frame 'M2T_TEST_MEMORY_V1\t%s\t%s' "$M2T_RUN_ID" "$sample"
        # Keep the runner call in flight until the real host tee writes the
        # complete frame. Only then may the mock subprocess signal the CLI.
        (
          deadline=$((SECONDS + 20))
          until grep -Fxq -- "$expected_frame" "$log"; do
            if ((SECONDS >= deadline)); then
              printf 'Timed out waiting for the current sample in %s\n' "$log" >"$BATS_TEST_TMPDIR/signal-error"
              exit 98
            fi
            sleep .02
          done
          printf '%s\n' "$M2T_RUN_DIR" >"$BATS_TEST_TMPDIR/observed-run"
          if ! kill -TERM "$cli_pid"; then
            printf 'Could not send SIGTERM to CLI PID %s\n' "$cli_pid" >"$BATS_TEST_TMPDIR/signal-error"
            exit 97
          fi
          exit 99
        )
        ;;
      *' m2t-stop '*) touch "$BATS_TEST_TMPDIR/stop" ;;
    esac
  }
  run integration_registry_cli --test-memory
  if [[ -f $BATS_TEST_TMPDIR/signal-error ]]; then
    cat "$BATS_TEST_TMPDIR/signal-error" >&2
    return 1
  fi
  local dir
  if [[ ! -s $BATS_TEST_TMPDIR/observed-run ]] || ! IFS= read -r dir <"$BATS_TEST_TMPDIR/observed-run"; then
    printf 'No host sample was observed before SIGTERM (CLI status %s)\n%s\n' "$status" "$output" >&2
    return 1
  fi
  if [[ $status != 130 ]]; then
    printf 'Expected CLI status 130 after SIGTERM, got %s\n%s\n' "$status" "$output" >&2
    return 1
  fi
  if [[ ! -f $BATS_TEST_TMPDIR/stop ]]; then
    printf 'CLI exited 130 without calling m2t-stop\n%s\n' "$output" >&2
    return 1
  fi
  m2t_run_record_read "$dir"
  [[ ${R[state]} == interrupted && ${R[exit_code]} == 130 ]]
  run -0 "$M2T_BIN" logs "${dir##*/}" --tail 30
  [[ $output == *'unfinished test'*'M2T test memory: partial | measured 1'* ]]
  [[ $output == *'rank: +30 bytes | before 100 | after 130 | occurrence 1 | "finished test"'* ]]
  [[ $(grep -c 'M2T test memory rank:' <<<"$output") == 1 ]]
}

integration_memory_fixture() {
  local report_dir=$BATS_TEST_TMPDIR
  m2t_compose() {
    case "$*" in
      *'rm -f /m2t/out/php-memory')
        [[ ${blocked_invalidation:-0} == 0 ]] || return 78
        rm -f "$BATS_TEST_TMPDIR/runner-memory"
        ;;
      *'m2t-run '*)
        if [[ ${blocked_invalidation:-0} == 1 ]]; then
          [[ " $* " != *' -e M2T_OBSERVE_PHP_MEMORY=1 '* ]] || return 78
        else
          [[ " $* " == *' -e M2T_OBSERVE_PHP_MEMORY=1 '* ]] || return 78
        fi
        printf 'native stdout\n'
        printf 'PHP Fatal error: Allowed memory size of 12582912 bytes exhausted (tried to allocate 33554464 bytes)\n' >&2
        if [[ -f $BATS_TEST_TMPDIR/next-memory ]]; then
          cp "$BATS_TEST_TMPDIR/next-memory" "$BATS_TEST_TMPDIR/runner-memory"
        fi
        return "$runner_code"
        ;;
      *'cat /m2t/out/phase') printf '%s\n' "$runner_phase" ;;
      *'cat /m2t/out/timings.tsv') printf 'phpunit\t0.8\t%s\n' "$runner_code" ;;
      *'cat /m2t/out/junit.xml') printf '<testsuite tests="1"/>\n' ;;
    esac
  }
  m2t_run_runner_exec() {
    case "$*" in
      'cat /m2t/out/run.tuple')
        local ticks=100
        [[ ! -e $BATS_TEST_TMPDIR/tuple-changed ]] || ticks=101
        printf 'v1\t%s\t12\t%s\n' "${tuple_run:-$M2T_RUN_ID}" "$ticks"
        ;;
      'head -c 16 /m2t/out/phase') printf '%s\n' "$runner_phase" ;;
      'head -c 128 /m2t/out/php-memory')
        if [[ ${change_tuple:-0} == 1 ]]; then touch "$BATS_TEST_TMPDIR/tuple-changed"; fi
        head -c 128 "$BATS_TEST_TMPDIR/runner-memory"
        ;;
      'cat /m2t/out/timings.tsv'|'cat /m2t/out/junit.xml') m2t_compose "$@" ;;
      'php -r '*)
        printf '%s\n' '{"tests":1,"assertions":1,"failures":0,"errors":0,"skipped":0}'
        ;;
      *) return 1 ;;
    esac
  }
  runner_code=255
  runner_phase=phpunit
  # An attestation failure must not replace the observed PHPUnit failure.
  m2t_integration_operation() {
    case $1 in
      begin) printf '%064d\n' 1 ;;
      finish) return "${attestation_status:-0}" ;;
      idle) : ;;
      *) return 64 ;;
    esac
  }
  printf 'v1\t12582912\t8388608\t1\n' >"$report_dir/runner-memory"
}

@test "direct integration publishes one bounded memory diagnosis and preserves failed exit, private log and reports" {
  integration_memory_fixture
  attestation_status=78
  cp "$BATS_TEST_TMPDIR/runner-memory" "$BATS_TEST_TMPDIR/next-memory"
  run --separate-stderr -255 integration_registry_cli --junit "$BATS_TEST_TMPDIR/report.xml" \
    --timings "$BATS_TEST_TMPDIR/report.tsv"
  [[ -z $output && ${#stderr} -lt 1024 ]]
  [[ $(grep -c '^M2T: ' <<<"$stderr") == 1 ]]
  [[ $stderr == *'stage phpunit'*'exit 255'*'PHP memory limit 12582912 bytes | PHP allocation peak 8388608 bytes | confirmed PHP memory-limit exhaustion'* ]]
  [[ $stderr != *'Allowed memory size'* && $stderr != *'native stdout'* ]]
  local log=${stderr##*' | log '}
  [[ -f $log ]]
  grep -Fx 'native stdout' "$log"
  grep -F 'Allowed memory size of 12582912 bytes exhausted' "$log"
  grep -F 'integration ownership/phase finalization incomplete' "$log"
  grep -q 'tests="1"' "$BATS_TEST_TMPDIR/report.xml"
  grep -Fx $'phpunit\t0.8\t255' "$BATS_TEST_TMPDIR/report.tsv"
  m2t_run_record_read "${log%/*}"
  [[ ${R[phase]} == phpunit && ${R[exit_code]} == 255 && ${R[state]} == failed && ${R[counts]} == *'"tests":1'* ]]
  ! grep -q 'PHP memory' "${log%/*}/run.json"
}

@test "direct integration rejects stale or malformed memory evidence and keeps independently available fields" {
  integration_memory_fixture
  run --separate-stderr -255 integration_registry_cli
  [[ $stderr == *'PHP memory limit unavailable | PHP allocation peak unavailable'* && $stderr != *'confirmed PHP'* ]]
  printf 'v1\t12582912\t8388608\t1\n' >"$BATS_TEST_TMPDIR/runner-memory"
  blocked_invalidation=1
  run --separate-stderr -255 integration_registry_cli
  [[ $stderr == *'PHP memory limit unavailable | PHP allocation peak unavailable'* && $stderr != *'confirmed PHP'* ]]
  blocked_invalidation=0
  local sample
  for sample in $'v1\t12582912\t8388608\t1' $'v1\t12582912\t8388608\t1\nextra\n' $'v1\t1wrong\t8388608\t1\n'; do
    printf '%s' "$sample" >"$BATS_TEST_TMPDIR/next-memory"
    run --separate-stderr -255 integration_registry_cli
    [[ $stderr == *'PHP memory limit unavailable | PHP allocation peak unavailable'* && $stderr != *'confirmed PHP'* ]]
  done
  printf 'v1\t12582912\t8388608\t1\n' >"$BATS_TEST_TMPDIR/next-memory"
  change_tuple=1
  run --separate-stderr -255 integration_registry_cli
  [[ $stderr == *'PHP memory limit unavailable | PHP allocation peak unavailable'* && $stderr != *'confirmed PHP'* ]]
  rm "$BATS_TEST_TMPDIR/tuple-changed"
  change_tuple=0
  printf 'v1\t-\t8388608\t0\n' >"$BATS_TEST_TMPDIR/next-memory"
  run --separate-stderr -255 integration_registry_cli
  [[ $stderr == *'PHP memory limit unavailable | PHP allocation peak 8388608 bytes'* && $stderr != *'confirmed PHP'* ]]
  printf 'v1\t-1\t-\t1\n' >"$BATS_TEST_TMPDIR/next-memory"
  runner_code=0
  run --separate-stderr -0 integration_registry_cli
  [[ -z $output && $stderr == *'M2T: passed'*'PHP memory limit unlimited | PHP allocation peak unavailable'* ]]
  [[ $stderr != *'confirmed PHP'* ]]
}

@test "integration preparation or an unattributed runner failure does not reuse previous launch evidence" {
  integration_memory_fixture
  cp "$BATS_TEST_TMPDIR/runner-memory" "$BATS_TEST_TMPDIR/next-memory"
  runner_code=78
  runner_phase=preparation
  run --separate-stderr -78 integration_registry_cli
  [[ $stderr == *'stage preparation'* && $stderr != *'PHP memory'* ]]
  runner_phase=phpunit
  tuple_run=run-20260101T000000Z-deadbeef
  run --separate-stderr -78 integration_registry_cli
  [[ $stderr == *'exit 78'* && $stderr != *'PHP memory'* ]]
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
