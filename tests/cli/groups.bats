#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  source "$M2T_SCRIPTS/lib/batch_manifest.sh"
  source "$M2T_SCRIPTS/lib/cmd_batch.sh"
  M2T_WORKTREE=$BATS_TEST_TMPDIR/project
  make_initialized_worktree "$M2T_WORKTREE"
  M2T_WORKTREE_ARG=$M2T_WORKTREE
  m2t_select_worktree required
  mkdir -p "$M2T_WORKTREE/src/tests"
  touch "$M2T_WORKTREE/src/tests/A Test.php" "$M2T_WORKTREE/src/tests/BTest.php"
  manifest=$BATS_TEST_TMPDIR/manifest.json
  printf '%s\n' '{"schema":"m2t.test-manifest","schema_version":1,"selection":["tests/*.php"],"groups":[{"id":"first","files":["tests/A Test.php"]},{"id":"second","files":["tests/BTest.php"]}]}' >"$manifest"
}

teardown() {
  if [[ -n ${lost_parent:-} && -n ${lost_parent_ticks:-} && $(m2t_run_pid_ticks "$lost_parent" 2>/dev/null || true) == "$lost_parent_ticks" ]]; then kill -KILL "$lost_parent" 2>/dev/null || true; fi
  if [[ -n ${lost_child:-} && -n ${lost_child_ticks:-} && $(m2t_run_pid_ticks "$lost_child" 2>/dev/null || true) == "$lost_child_ticks" ]]; then kill -KILL "$lost_child" 2>/dev/null || true; fi
}

@test "manifest and resume reject missing auth before image, batch state or Docker effects" {
  rm "$HOME/.composer/auth.json"
  for args in initial resume; do
    if [[ $args == resume ]]; then
      run --separate-stderr "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest" --resume batch-20261113T000000Z-12345678
    else
      run --separate-stderr "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest"
    fi
    [ "$status" -eq 70 ]
    [[ "$stderr" == *'$HOME/.composer/auth.json'* ]]
    [ ! -e "$DOCKER_LOG" ]
    [ ! -e "$XDG_STATE_HOME/m2t/batches" ]
  done
}

@test "manifest and resume reject test memory before executing groups" {
  run -64 "$M2T_BIN" --worktree "$M2T_WORKTREE" test --test-memory --manifest "$manifest"
  [[ $output == *'--test-memory is only supported by direct m2t test runs'* ]]
  run -64 "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest" --resume batch-20261113T000000Z-12345678 --test-memory
  [[ $output == *'--test-memory is only supported by direct m2t test runs'* ]]
  [[ ! -e $DOCKER_LOG && ! -e $XDG_STATE_HOME/m2t/batches && ! -e $XDG_STATE_HOME/m2t/runs ]]
}

@test "manifest resolves independent sorted selection and ordered partition with literal spaces" {
  m2t_batch_manifest "$manifest"
  [ "${B_SELECTED[0]}" = 'tests/A Test.php' ]
  [ "${B_IDS[*]}" = 'first second' ]
  [ "$B_CONFIG" = phpunit.xml.dist ]
  [ "${#B_SELECTION_DIGEST}" = 64 ]
  printf '%s\n' "$B_SELECTION" >"$BATS_TEST_TMPDIR/selection.json"
  m2t_json_read "$BATS_TEST_TMPDIR/selection.json"
  [ "${M2T_JSON[/selected_files]}" = 2 ]
}

@test "manifest rejects duplicate JSON keys unknown fields types and unsupported version" {
  for document in \
    '{"schema":"m2t.test-manifest","schema":"m2t.test-manifest"}' \
    '{"schema":"m2t.test-manifest","schema_version":2}' \
    '{"schema":"m2t.test-manifest","schema_version":1,"password":"sentinel"}' \
    '{"schema":"m2t.test-manifest","schema_version":1,"selection":null}' \
    '[]'; do
    printf '%s\n' "$document" >"$manifest"
    run m2t_batch_manifest "$manifest"
    [ "$status" = 64 ]
  done
}

@test "partition rejects omitted duplicate extra and nonexistent files before execution" {
  for replacement in 'tests/BTest.php' 'tests/Missing.php' 'tests/*.php'; do
    sed "s@tests/A Test.php@$replacement@g" "$manifest" >"$manifest.bad"
    run m2t_batch_manifest "$manifest.bad"
    [ "$status" = 64 ]
  done
  touch "$M2T_WORKTREE/src/tests/Extra.php"
  run m2t_batch_manifest "$manifest"
  [ "$status" = 64 ]
  [[ "$output" == *'omitted file'* ]]
}

@test "unsafe selection directory traversal runtime and symlink cannot reach runner" {
  ln -s /etc/passwd "$M2T_WORKTREE/src/tests/Link.php"
  for pattern in tests/Link.php '../secret.php' /etc/passwd tests var/secret.php; do
    sed "s@tests/A Test.php@$pattern@g" "$manifest" >"$manifest.bad"
    run m2t_batch_manifest "$manifest.bad"
    [ "$status" = 64 ]
  done
}

@test "symlinked src and configuration roots are rejected before content capture" {
  mv "$M2T_WORKTREE/src" "$BATS_TEST_TMPDIR/outside-src"
  ln -s "$BATS_TEST_TMPDIR/outside-src" "$M2T_WORKTREE/src"
  run m2t_batch_manifest "$manifest"
  [ "$status" = 64 ]
  rm "$M2T_WORKTREE/src"
  mv "$BATS_TEST_TMPDIR/outside-src" "$M2T_WORKTREE/src"
  mv "$M2T_WORKTREE/src/dev/tests/integration" "$BATS_TEST_TMPDIR/outside-config"
  ln -s "$BATS_TEST_TMPDIR/outside-config" "$M2T_WORKTREE/src/dev/tests/integration"
  run m2t_batch_manifest "$manifest"
  [ "$status" = 64 ]
}

@test "excluded resolved config is rejected before hashing readable or unreadable runtime content" {
  local config=etc/install-config-mysql.php mode
  local sentinel=$M2T_WORKTREE/src/dev/tests/integration/$config
  local hash_read=$BATS_TEST_TMPDIR/config-hash-read
  mkdir -p "${sentinel%/*}"
  printf 'synthetic runtime sentinel\n' >"$sentinel"
  sed 's@"groups":@"config":"etc/install-config-mysql.php","groups":@' "$manifest" >"$manifest.config"
  m2t_run_runtime_path "dev/tests/integration/$config"
  sha256sum() {
    if [[ /proc/self/fd/0 -ef $sentinel ]]; then
      touch "$hash_read"
      return 97
    fi
    command sha256sum "$@"
  }
  for mode in 600 000; do
    chmod "$mode" "$sentinel"
    if [[ $mode == 000 ]]; then [ ! -r "$sentinel" ]; fi
    run --separate-stderr m2t_batch_manifest "$manifest.config"
    [ "$status" = 64 ]
    [[ "$stderr" == *'excluded runtime config'* ]]
    [[ "$stderr" != *'Permission denied'* ]]
    [ ! -e "$hash_read" ]
  done
}

@test "non-runtime custom XML config retains its path and content digest" {
  local config=etc/custom-phpunit.xml
  mkdir -p "$M2T_WORKTREE/src/dev/tests/integration/etc"
  printf '<phpunit/>\n' >"$M2T_WORKTREE/src/dev/tests/integration/$config"
  sed 's@"groups":@"config":"etc/custom-phpunit.xml","groups":@' "$manifest" >"$manifest.config"
  m2t_batch_manifest "$manifest.config"
  [ "$B_CONFIG" = "$config" ]
  local expected
  expected=$(sha256sum <"$M2T_WORKTREE/src/dev/tests/integration/$config")
  [ "$B_CONFIG_DIGEST" = "${expected%% *}" ]
}

@test "manifest rejects credential paths even with XML extensions before Docker" {
  touch "$M2T_WORKTREE/src/dev/tests/integration/.env.xml"
  sed 's@"groups":@"config":".env.xml","groups":@' "$manifest" >"$manifest.unsafe"
  run -64 "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest.unsafe"
  [[ "$output" == *invalid_manifest* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "manifest options preserve exact regex and repeatable group order" {
  sed 's@"groups":@"phpunit":{"filter":"testA|testB","group":["slow","db"],"exclude_group":[]},"groups":@' "$manifest" >"$manifest.options"
  m2t_batch_manifest "$manifest.options"
  [ "${B_OPTIONS[*]}" = '--filter testA|testB --group slow --group db' ]
}

@test "existing filenames containing shell substitutions are data and never evaluated" {
  filename='tests/$(printf MANIFEST_EVAL_SENTINEL >&2).php'
  touch "$M2T_WORKTREE/src/$filename"
  printf '%s\n' '{"schema":"m2t.test-manifest","schema_version":1,"selection":["tests/$(printf MANIFEST_EVAL_SENTINEL >&2).php"],"groups":[{"id":"first","files":["tests/$(printf MANIFEST_EVAL_SENTINEL >&2).php"]}]}' >"$manifest"
  run --separate-stderr m2t_batch_manifest "$manifest"
  [ "$status" = 0 ]
  [[ "$stderr" != *MANIFEST_EVAL_SENTINEL* ]]
  supervisor_setup
  run --separate-stderr m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
  [[ "$stderr" != *MANIFEST_EVAL_SENTINEL* ]]
}

@test "group routing rejects positional selections overrides and resume without manifest" {
  for option in --config --junit --timings --filter Test.php; do
    run "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest" "$option" forbidden
    [ "$status" = 64 ]
    [[ "$output" == *'group mode accepts only'* ]]
  done
  run "$M2T_BIN" test --resume batch-20261107T000000Z-1234abcd
  [ "$status" = 64 ]
  [[ "$output" == *'requires --manifest'* ]]
}

@test "group mode retains configuration errors before Docker for invalid effective settings" {
  for setting in 'M2T_PHP_MEMORY_LIMIT=4 G' 'M2T_OPCACHE_CLI=+1' 'M2T_STARTUP_TIMEOUT=bad value'; do
    run env "$setting" "$M2T_BIN" --worktree "$M2T_WORKTREE" test --manifest "$manifest"
    [ "$status" = 78 ]
    [ ! -f "$DOCKER_LOG" ]
  done
}

@test "glob matches cannot split newline names or silently deduplicate patterns" {
  touch "$M2T_WORKTREE/src/tests/"$'bad\nname.php'
  run m2t_batch_manifest "$manifest"
  [ "$status" = 64 ]
  rm "$M2T_WORKTREE/src/tests/"$'bad\nname.php'
  sed 's@"selection":\["tests/\*.php"\]@"selection":["tests/*.php","tests/BTest.php"]@' "$manifest" >"$manifest.bad"
  run m2t_batch_manifest "$manifest.bad"
  [ "$status" = 64 ]
  [[ "$output" == *'duplicate file'* ]]
}

# Pure supervisor tests deliberately replace the already-covered child/registry
# boundary. Actual PHPUnit and runner receipt tests prove that separate boundary.
supervisor_setup() {
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  M2T_WORKTREE_ARG=$M2T_WORKTREE
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { M2T_RUNNER_IMAGE=fixture; M2T_RUNNER_IMAGE_ID=fixture; }
  # Pure supervisor fixtures replace preparation and the child boundary; live
  # dependency-store fixtures prove actual installed generation/marker checks.
  m2t_batch_prepare_vendor() { :; }
  m2t_batch_identity() {
    B_IDENTITY_DIGEST=$(printf '%s' "${FAKE_IDENTITY:-stable}" | sha256sum)
    B_IDENTITY_DIGEST=${B_IDENTITY_DIGEST%% *} B_IDENTITY_AVAILABLE=true
    B_IDENTITY="{\"available\":true,\"digest\":\"$B_IDENTITY_DIGEST\"}"
  }
  stub_docker 'case "$*" in *aggregate*) printf "<testsuites/>\n" ;; esac'
  m2t_test_single() {
    local control=$2
    [[ -d $M2T_TMP && $M2T_TMP != "$BATS_TEST_TMPDIR/scratch" ]]
    printf '%s\n' "$*" >>"$DOCKER_LOG"
    printf 'run-20261107T000000Z-%s\n' "$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')" >"$control"
    printf 'native stdout\n'
    printf 'native stderr\n' >&2
    if [[ ${FAKE_VERBOSE:-0} == 1 ]]; then
      for ((line=0; line<200; line++)); do printf 'verbose child line %s\n' "$line"; done
    fi
    sleep .1
    if [[ -n ${FAKE_FAIL_ON:-} && $(grep -c child- "$DOCKER_LOG") == "$FAKE_FAIL_ON" ]]; then return 76; fi
    return "${FAKE_CHILD_EXIT:-0}"
  }
  m2t_batch_capture() {
    local destination=$B_DIR/${B_EVIDENCE[$1]}
    touch "$destination/record" "$destination/run.json" "$destination/SHA256SUMS" "$destination/output.log" "$destination/timings.tsv"
    printf '{"submitted":%s}\n' "${B_FILES[$1]}" >"$destination/selection.json"
    printf '{"reported":%s,"counts":{"tests":1,"assertions":1,"failures":0,"errors":0,"skipped":0},"unknown":false}\n' "${B_FILES[$1]}" >"$destination/analysis.json"
    printf '<testsuites/>\n' >"$destination/junit.xml"
  }
}

@test "help selections and documented manifest resolve the initialized application and native sources" {
  supervisor_setup
  cd "$M2T_WORKTREE"
  mv src shop
  make_application src
  echo '{"version":1,"magento_root":"shop"}' >.m2t/config.json
  mkdir -p shop/app/code/Vendor/Module/Test/{Unit,Integration}
  sed -n '/^```json$/,/^```$/p' /code/skills/m2t-integration-tests/batches.md | sed '1d;$d' >manifest.json
  "$M2T_BIN" help >"$BATS_TEST_TMPDIR/help"
  for example in 'unit app/code/Vendor/Module/Test/Unit --filter testMethod' \
    'test app/code/Vendor/Module/Test/Integration' 'test --manifest manifest.json'; do
    grep -Fx "  m2t $example" "$BATS_TEST_TMPDIR/help"
  done
  # Exercise the real command paths up to vendor admission without starting services.
  m2t_vendor_preflight() {
    [ "$M2T_MAGENTO_ROOT" = shop ] || exit 1
    case $M2T_SCOPE in
      unit) [ "$M2T_UNIT_XML" = phpunit.xml.dist ] && [ -d shop/app/code/Vendor/Module/Test/Unit ] || exit 1 ;;
      integration) [ "$M2T_INTEGRATION_XML" = phpunit.xml.dist ] && [ -d shop/app/code/Vendor/Module/Test/Integration ] || exit 1 ;;
    esac
    exit 70
  }
  run -70 m2t_cmd_unit app/code/Vendor/Module/Test/Unit --filter testMethod
  unset -f m2t_test_single
  source "$M2T_SCRIPTS/lib/cmd_test.sh"
  run -70 m2t_cmd_test app/code/Vendor/Module/Test/Integration
  m2t_select_worktree required
  m2t_batch_manifest manifest.json
  [ "$B_APPLICATION" = "$M2T_WORKTREE/shop" ]
  [ "$B_CONFIG" = phpunit.xml.dist ]
  [ "${B_OPTIONS[*]}" = '--filter testA|testB' ]
}

@test "resume rejects changed identity before a child and preserves previous attempt bytes" {
  supervisor_setup
  FAKE_CHILD_EXIT=76
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 76 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  original=$(sha256sum "$dir/batch.json" "$dir/attempts/1/batch.json" "$dir/SHA256SUMS")
  count=$(grep -c child- "$DOCKER_LOG")
  FAKE_IDENTITY=changed
  m2t_batch_runner_gone() { return 0; }
  run m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}"
  [ "$status" = 78 ]
  [ "$(grep -c child- "$DOCKER_LOG")" = "$count" ]
  [ "$(sha256sum "$dir/batch.json" "$dir/attempts/1/batch.json" "$dir/SHA256SUMS")" = "$original" ]
}

@test "nested selection preserves filters and overrides; changed project cannot resume or replace evidence" {
  supervisor_setup
  mkdir "$M2T_WORKTREE/backend"
  cp -r "$M2T_WORKTREE/src" "$M2T_WORKTREE/backend/shop"
  suite=$M2T_WORKTREE/backend/shop/dev/tests/integration
  echo '<phpunit/>' >"$suite/review.xml"
  echo '<phpunit/>' >"$suite/override.xml"
  echo '{"version":1,"magento_root":"backend/shop","integration":{"phpunit":"review.xml"}}' >"$M2T_WORKTREE/.m2t/config.json"
  m2t_select_worktree required
  m2t_batch_manifest "$manifest"
  [ "$B_CONFIG" = review.xml ]
  sed 's@"groups":@"config":"override.xml","phpunit":{"filter":"a .* method"},"groups":@' "$manifest" >"$manifest.override"
  run -0 m2t_cmd_batch --manifest "$manifest.override"
  [ "$(grep -c -- '--config override.xml .*--filter a .* method' "$DOCKER_LOG")" = 2 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  original=$(sha256sum "$dir/batch.json" "$dir/attempts/1/batch.json" "$dir/SHA256SUMS")
  for root in src backend/shop; do
    printf '{"version":1,"magento_root":"%s"}\n' "$root" >"$M2T_WORKTREE/.m2t/config.json"
    run -78 m2t_cmd_batch --manifest "$manifest.override" --resume "${dir##*/}"
    [[ $output == *'project settings changed'* ]]
    [ "$(grep -c child- "$DOCKER_LOG")" = 2 ]
    [ "$(sha256sum "$dir/batch.json" "$dir/attempts/1/batch.json" "$dir/SHA256SUMS")" = "$original" ]
  done
}

@test "resume checks native source bytes before launching a child or replacing evidence" {
  supervisor_setup
  run -0 m2t_cmd_batch --manifest "$manifest"
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_runner_gone() { return 0; }
  m2t_batch_verify_retained() { return 0; }
  original=$(sha256sum "$dir/batch.json" "$dir/SHA256SUMS")
  suite=$M2T_WORKTREE/src/dev/tests/integration
  for input in "$suite/phpunit.xml.dist" "$suite/etc/install-config-mysql.php.dist" "$M2T_WORKTREE/.m2t/config.json"; do
    cp "$input" "$BATS_TEST_TMPDIR/before"
    printf '\n' >>"$input"
    run -78 m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}"
    cp "$BATS_TEST_TMPDIR/before" "$input"
  done
  run -0 m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}"
  [ "$(grep -c child- "$DOCKER_LOG")" = 2 ]
  [ ! -e "$dir/attempts/2" ]
  [ "$(sha256sum "$dir/batch.json" "$dir/SHA256SUMS")" = "$original" ]
}

@test "completed resume verifies and is a no-op without creating another attempt" {
  supervisor_setup
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_runner_gone() { return 0; }
  m2t_batch_verify_retained() { return 0; }
  original=$(sha256sum "$dir/batch.json" "$dir/SHA256SUMS")
  run m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}"
  [ "$status" = 0 ]
  [ "$(grep -c child- "$DOCKER_LOG")" = 2 ]
  [ ! -e "$dir/attempts/2" ]
  [ "$(sha256sum "$dir/batch.json" "$dir/SHA256SUMS")" = "$original" ]
}

@test "resume references successful groups once and appends a new failed-group attempt" {
  supervisor_setup
  FAKE_FAIL_ON=2
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 76 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  first=${M2T_JSON[/groups/0/child_run_id]} second=${M2T_JSON[/groups/1/child_run_id]}
  original=$(sha256sum "$dir/attempts/1/batch.json")
  m2t_batch_runner_gone() { return 0; }
  m2t_batch_verify_retained() { return 0; }
  unset FAKE_FAIL_ON
  run m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}"
  [ "$status" = 0 ]
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/groups/0/child_run_id]}" = "$first" ]
  [ "${M2T_JSON[/groups/1/child_run_id]}" != "$second" ]
  [ "${M2T_JSON[/groups/0/reused]}" = true ]
  [ "${M2T_JSON[/totals/tests]}" = 2 ]
  m2t_cmd_batches show "${dir##*/}" --json >"$BATS_TEST_TMPDIR/resume-view.json"
  m2t_json_read "$BATS_TEST_TMPDIR/resume-view.json"
  [ "${M2T_JSON[/groups/0/reused]}" = true ]
  [ "$(sha256sum "$dir/attempts/1/batch.json")" = "$original" ]
  [ "$(grep -c child- "$DOCKER_LOG")" = 3 ]
}

@test "batch-wide lock rejects competing no-wait callers during each child" {
  supervisor_setup
  m2t_test_single() {
    local control=$2 code=0
    (m2t_lock_instance "$M2T_INSTANCE" 1) >"$M2T_TMP/contention" 2>&1 || code=$?
    [[ $code == 73 ]] || return 98
    printf 'run-20261107T000000Z-1234abcd\n' >"$control"
    sleep .1
  }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
}

@test "controlled cancellation is bounded and leaves later groups pending" {
  supervisor_setup
  m2t_test_single() {
    printf 'run-20261107T000000Z-1234abcd\n' >"$2"
    printf started >"$BATS_TEST_TMPDIR/started"
    sleep 2
  }
  (
    trap - EXIT
    result=0
    m2t_cmd_batch --manifest "$manifest" >"$BATS_TEST_TMPDIR/cancel.out" 2>"$BATS_TEST_TMPDIR/cancel.err" || result=$?
    printf '%s\n' "$result" >"$BATS_TEST_TMPDIR/cancel.status"
  ) & supervisor=$!
  for _ in $(seq 400); do [[ ! -f $BATS_TEST_TMPDIR/started ]] || break; sleep .05; done
  if [[ ! -f $BATS_TEST_TMPDIR/started ]]; then
    cat "$BATS_TEST_TMPDIR/cancel.err" >&3
    kill -KILL "$supervisor" 2>/dev/null || true
    wait "$supervisor" 2>/dev/null || true
    return 1
  fi
  kill -TERM "$supervisor"
  # Watchdog only targets the process this test owns, never a broad PID set.
  # Supervisor grants the existing child up to 20s for bounded finalization;
  # the watchdog permits that contract, not an arbitrary faster cancellation.
  for _ in $(seq 600); do kill -0 "$supervisor" 2>/dev/null || break; sleep .05; done
  if kill -0 "$supervisor" 2>/dev/null; then cat "$BATS_TEST_TMPDIR/cancel.err" >&3; kill -KILL "$supervisor"; wait "$supervisor" || true; return 1; fi
  wait "$supervisor"
  [ "$(cat "$BATS_TEST_TMPDIR/cancel.status")" = 130 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/state]}" = interrupted ]
  [ "${M2T_JSON[/groups/1/state]}" = not_started ]
}

@test "cancellation during the between-group identity check starts no further child" {
  supervisor_setup
  identity_checks=0
  m2t_batch_inputs_equal() {
    identity_checks=$((identity_checks + 1))
    if ((identity_checks == 3)); then B_CANCELLED=true; fi
    return 0
  }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 130 ]
  [ "$(grep -c child- "$DOCKER_LOG")" = 1 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/groups/0/state]}" = passed ]
  [ "${M2T_JSON[/groups/1/state]}" = not_started ]
  [ "${M2T_JSON[/groups/1/child_run_id]}" = null ]
}

@test "SIGKILL frees only parent lifetime ownership while the exact child retains the instance lock" {
  supervisor_setup
  m2t_test_single() {
    printf 'run-20261107T000000Z-1234abcd\n' >"$2"
    printf '%s\n' "$BASHPID" >"$BATS_TEST_TMPDIR/owned-child.pid"
    exec sleep 60
  }
  (
    trap - EXIT
    m2t_cmd_batch --manifest "$manifest" >"$BATS_TEST_TMPDIR/lost.out" 2>"$BATS_TEST_TMPDIR/lost.err"
  ) & lost_parent=$!
  lost_parent_ticks=$(m2t_run_pid_ticks "$lost_parent")
  for _ in $(seq 200); do
    dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | head -1)
    if [[ -n $dir && -f $dir/batch.json ]] && m2t_json_read "$dir/batch.json" && [[ ${M2T_JSON[/groups/0/child_run_id]:-null} != null ]]; then break; fi
    sleep .05
  done
  [ "${M2T_JSON[/groups/0/child_run_id]}" = run-20261107T000000Z-1234abcd ]
  lost_child=$(cat "$BATS_TEST_TMPDIR/owned-child.pid")
  lost_child_ticks=$(m2t_run_pid_ticks "$lost_child")
  kill -KILL "$lost_parent"
  wait "$lost_parent" 2>/dev/null || true
  # Child and forwarders must not inherit the batch's lifetime descriptor.
  acquired=false
  for _ in $(seq 50); do
    if (exec 9>"$dir/lock"; flock -n 9); then acquired=true; break; fi
    sleep .05
  done
  [ "$acquired" = true ]
  M2T_INSTANCE=$(m2t_instance_name "$M2T_WORKTREE")
  m2t_lock_is_held "$M2T_INSTANCE"
  m2t_runs_dir() { printf '%s' "$BATS_TEST_TMPDIR/exact-owned-child"; }
  m2t_run_reconcile() { printf '%s\n' '{"state":"detached","terminal":false,"verification":{"runner":"alive"}}'; }
  run m2t_cmd_batches show "${dir##*/}" --json
  [ "$status" = 0 ]
  [[ "$output" == *'"state":"incomplete"'* && "$output" == *'"reason":"runner-alive"'* ]]
  run m2t_cmd_batch --manifest "$manifest" --resume "${dir##*/}" --no-wait
  [ "$status" = 73 ]
  kill -KILL "$lost_child"
  for _ in $(seq 50); do m2t_run_pid_ticks "$lost_child" >/dev/null 2>&1 || break; sleep .05; done
  ! m2t_lock_is_held "$M2T_INSTANCE"
}

@test "supervisor runs sequential children with isolated scratch and retains a verifiable ledger" {
  supervisor_setup
  FAKE_VERBOSE=1
  run --separate-stderr m2t_cmd_batch --manifest "$manifest"
  if [[ $status != 0 ]]; then printf 'status=%s\nstdout=%s\nstderr=%s\n' "$status" "$output" "$stderr" >&3; fi
  [ "$status" = 0 ]
  [[ "$output$stderr" != *'native stdout'* && "$output$stderr" != *'native stderr'* ]]
  [[ "$output$stderr" != *'verbose child line'* ]]
  [ "${#output}" -lt 1000 ]
  [ "$(grep -c 'child-' "$DOCKER_LOG")" = 2 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/state]}" = passed ]
  [ "${M2T_JSON[/totals/tests]}" = 2 ]
  [ "${M2T_JSON[/coverage/complete]}" = true ]
  [ "$(find "$dir/attempts/1/groups" -name return.log | wc -l)" = 2 ]
  [ "$(grep -lFx 'native stdout' "$dir"/attempts/1/groups/*/return.log | wc -l)" = 2 ]
  [ "$(grep -lFx 'native stderr' "$dir"/attempts/1/groups/*/return.log | wc -l)" = 2 ]
  [ "$(grep -l 'verbose child line 199' "$dir"/attempts/1/groups/*/return.log | wc -l)" = 2 ]
  [ -d "$M2T_TMP" ]
  [ "$(stat -c %a "$dir")" = 700 ]
  [ "$(stat -c %a "$dir/batch.json")" = 600 ]
  printf tampered >>"$dir/selection.json"
  ! m2t_batch_verify "$dir"
}

@test "batch admission invalidates standalone search authority before preparation" {
  supervisor_setup
  m2t_search_service() {
    if [[ $1 == invalidate ]]; then
      [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} == 2 && -z ${M2T_SEARCH_RUN:-} ]] || return 1
      touch "$BATS_TEST_TMPDIR/invalidated"
      return 78
    fi
  }
  run -78 m2t_cmd_batch --manifest "$manifest"
  [ -f "$BATS_TEST_TMPDIR/invalidated" ]
  ! grep -q 'child-' "$DOCKER_LOG"
}

@test "supervisor fail-fast preserves original child exit and marks later files not started" {
  supervisor_setup
  FAKE_CHILD_EXIT=76
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 76 ]
  [ "$(grep -c 'child-' "$DOCKER_LOG")" = 1 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/groups/0/child_exit_code]}" = 76 ]
  [ "${M2T_JSON[/groups/1/state]}" = not_started ]
  [ "${M2T_JSON[/totals/partial]}" = true ]
  grep -Fx 'native stdout' "$dir/attempts/1/groups/"*/return.log
  grep -Fx 'native stderr' "$dir/attempts/1/groups/"*/return.log
  [[ "$output" != *'native stdout'* && "$output" != *'native stderr'* ]]
}

@test "zero child with unavailable evidence is incomplete not passed" {
  supervisor_setup
  m2t_batch_capture() { return 1; }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 69 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/groups/0/child_exit_code]}" = 0 ]
  [ "${M2T_JSON[/groups/0/counts]}" = null ]
  [ "${M2T_JSON[/state]}" = incomplete ]
}

@test "abrupt-loss observations retain exact child attribution and never promote JUnit to success" {
  supervisor_setup
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_runs_dir() { printf '%s' "$BATS_TEST_TMPDIR/exact-child"; }
  m2t_run_reconcile() {
    [[ $1 == "$BATS_TEST_TMPDIR/exact-child" ]] || return 1
    printf '{"state":"incomplete","verification":{"runner":"%s"}}\n' "$OBSERVED_RUNNER"
  }
  for OBSERVED_RUNNER in alive gone unverified; do
    m2t_batch_load "$dir"
    B_TERMINAL=false B_PID=999999 B_TICKS=0 B_STATE[first]=running
    m2t_batch_observe
    [ "$B_STATUS" = incomplete ]
    [ "$B_TERMINAL" = false ]
    [ "${B_STATE[first]}" = incomplete ]
    [ "$B_VERIFY_REASON" = "runner-$OBSERVED_RUNNER" ]
    [ "${B_COUNTS[first]}" = null ]
  done
  m2t_batch_load "$dir"
  B_TERMINAL=false B_PID=999999 B_TICKS=0 B_STATE[first]=running
  m2t_run_reconcile() { printf '%s\n' '{"state":"passed","terminal":true,"verification":{"runner":null}}'; }
  m2t_batch_runner_gone() { return 0; }
  m2t_batch_observe
  [ "$B_VERIFY_REASON" = runner-gone ]
  [ "${B_CHILD_STATE[first]}" = passed ]
  [ "${B_STATE[first]}" = incomplete ]
  [ "${B_COUNTS[first]}" = null ]
}

@test "equivalence captures stable code config effective defaults immutable images and excludes runtime secrets" {
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  git -C "$M2T_WORKTREE" init -q
  git -C "$M2T_WORKTREE" add src
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm initial
  export FAKE_IMAGE_ID=sha256:1111111111111111111111111111111111111111111111111111111111111111
  M2T_RUNNER_IMAGE=fixture M2T_RUNNER_IMAGE_ID=$FAKE_IMAGE_ID
  m2t_dependency_observed_identity() { printf '%064d\n' 1; }
  stub_docker 'case "$*" in
    "image inspect"*) printf "%s\n" "$FAKE_IMAGE_ID" ;;
    "run "*)
      if [[ ${FAKE_TOOLCHAIN_BAD:-} == 1 ]]; then printf "startup warning, not JSON\n"
      else printf '\''{"php":"8.4.27","memory_limit":"4G","opcache_cli":"1","composer":"1111111111111111111111111111111111111111111111111111111111111111"}\n'\''; fi ;;
    *) exit 1 ;;
  esac'
  m2t_batch_manifest "$manifest"
  m2t_batch_identity
  [ "$B_IDENTITY_AVAILABLE" = true ]
  stable=$B_IDENTITY_DIGEST
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" = "$stable" ]
  export M2T_SEARCH_HEAP=192m
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$stable" ]
  unset M2T_SEARCH_HEAP
  export FAKE_SEARCH_IMAGE_ID=sha256:7777777777777777777777777777777777777777777777777777777777777777
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$stable" ]
  unset FAKE_SEARCH_IMAGE_ID
  original_home=$M2T_HOME
  M2T_HOME=$BATS_TEST_TMPDIR/copied-cli
  mkdir -p "$M2T_HOME/compose"
  mkdir "$M2T_HOME/lib"
  find "$original_home/lib" -maxdepth 1 -type f \( -name '*.sh' -o -name '*.py' -o -name '*.php' \) \
    -exec cp -- {} "$M2T_HOME/lib/" \;
  cp "$original_home/m2t" "$M2T_HOME/m2t"
  cp "$original_home/compose/instance.yaml" "$M2T_HOME/compose/instance.yaml"
  cp "$original_home/compose/shared-database.yaml" "$M2T_HOME/compose/shared-database.yaml"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" = "$stable" ]
  printf '\n# changed installed-revision helper\n' >>"$M2T_HOME/lib/dependency_store.py"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$stable" ]
  cp "$original_home/lib/dependency_store.py" "$M2T_HOME/lib/dependency_store.py"
  printf '\n# changed entry point\n' >>"$M2T_HOME/m2t"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$stable" ]
  M2T_HOME=$original_home
  printf credential >"$M2T_WORKTREE/src/auth.json"
  chmod 000 "$M2T_WORKTREE/src/auth.json"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" = "$stable" ]
  printf changed >>"$M2T_WORKTREE/src/tests/BTest.php"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$stable" ]
  dirty=$B_IDENTITY_DIGEST
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" = "$dirty" ]
  printf '<phpunit bootstrap="changed.php"/>\n' >"$M2T_WORKTREE/src/dev/tests/integration/phpunit.xml.dist"
  m2t_batch_manifest "$manifest"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$dirty" ]
  config_identity=$B_IDENTITY_DIGEST
  sed 's@"groups":@"phpunit":{"filter":"testChanged"},"groups":@' "$manifest" >"$manifest.filter"
  m2t_batch_manifest "$manifest.filter"
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$config_identity" ]
  m2t_batch_manifest "$manifest"
  m2t_batch_identity
  dirty=$B_IDENTITY_DIGEST
  M2T_PHP_MEMORY_LIMIT=8G
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$dirty" ]
  unset M2T_PHP_MEMORY_LIMIT
  export FAKE_IMAGE_ID=sha256:2222222222222222222222222222222222222222222222222222222222222222
  m2t_batch_identity
  [ "$B_IDENTITY_DIGEST" != "$dirty" ]
  export FAKE_IMAGE_ID=unavailable
  m2t_batch_identity
  [ "$B_IDENTITY_AVAILABLE" = false ]
  export FAKE_IMAGE_ID=sha256:1111111111111111111111111111111111111111111111111111111111111111 FAKE_TOOLCHAIN_BAD=1
  m2t_batch_identity
  [ "$B_IDENTITY_AVAILABLE" = false ]
  printf '%s\n' "$B_IDENTITY" >"$M2T_TMP/identity.json"
  m2t_json_read "$M2T_TMP/identity.json"
  [ "${M2T_JSON[/reason]}" = toolchain-unavailable ]
  chmod 600 "$M2T_WORKTREE/src/auth.json"
}

@test "batch dependency preparation keeps native output private and is not a test receipt" {
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  m2t_ensure_vendor() { printf 'native preparation stdout\n'; printf 'native preparation stderr\n' >&2; }
  run --separate-stderr m2t_batch_prepare_vendor
  [ "$status" = 0 ]
  [ -z "$output" ]
  [[ $stderr == *'execution dependency-preparation-'* ]]
  [[ $stderr != *'native preparation'* ]]
  log=$(find "$XDG_STATE_HOME/m2t/executions" -name output.log -print -quit)
  grep -Fx 'native preparation stdout' "$log"
  grep -Fx 'native preparation stderr' "$log"
  grep -Fx 'phase=dependencies' "${log%/*}/result"
  [ ! -e "${log%/*}/selection" ]
  [ ! -e "$XDG_STATE_HOME/m2t/runs" ]
}

@test "missing report preserves first child failures and null counts instead of zero success" {
  supervisor_setup
  m2t_batch_capture() { return 1; }
  for FAKE_CHILD_EXIT in 1 76; do
    run m2t_cmd_batch --manifest "$manifest"
    [ "$status" = "$FAKE_CHILD_EXIT" ]
    # Identify this attempt from its announced private ID, not newest run state.
    id=$(sed -n 's/^m2t: batch \(batch-[^ ]*\) |.*/\1/p' <<<"$output")
    dir=$(m2t_batch_root)/$id
    m2t_batch_verify "$dir"
    [ "${M2T_JSON[/groups/0/child_exit_code]}" = "$FAKE_CHILD_EXIT" ]
    [ "${M2T_JSON[/groups/0/counts]}" = null ]
    [ "${M2T_JSON[/groups/1/state]}" = not_started ]
  done
}

@test "filtered-out submitted file remains not-observed with known partial counts" {
  supervisor_setup
  printf '%s\n' '{"schema":"m2t.test-manifest","schema_version":1,"selection":["tests/*.php"],"groups":[{"id":"first","files":["tests/*.php"]}]}' >"$manifest"
  m2t_batch_capture() {
    local destination=$B_DIR/${B_EVIDENCE[$1]}
    printf '{"submitted":%s}\n' "${B_FILES[$1]}" >"$destination/selection.json"
    printf '%s\n' '{"reported":["tests/A Test.php"],"counts":{"tests":1,"assertions":1,"failures":0,"errors":0,"skipped":0},"unknown":false}' >"$destination/analysis.json"
    printf '<testsuites/>\n' >"$destination/junit.xml"
    return 1
  }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 69 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/coverage/submitted]}" = 2 ]
  [ "${M2T_JSON[/coverage/not_observed/0]}" = tests/BTest.php ]
  [ "${M2T_JSON[/totals/tests]}" = 1 ]
  [ "${M2T_JSON[/totals/partial]}" = true ]
}

@test "unavailable initial batch publication starts no child" {
  supervisor_setup
  m2t_batch_publish() { return 1; }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 69 ]
  ! grep -q child- "$DOCKER_LOG"
}

# Only the clock is injected; the real renderer, publication and supervisor run.
batch_clock_fault() {
  date() {
    if [[ ${*: -1} == +%Y-%m-%dT%H:%M:%S.%NZ ]]; then
      local fail=false
      case $fault in
        created) [[ -n ${B_ID:-} ]] || fail=true ;;
        initial) [[ ${B_STATUS:-} != preparing ]] || fail=true ;;
        finish)
          if [[ -n ${B_ID:-} && ${FUNCNAME[*]} != *m2t_batch_render* && ! -e $BATS_TEST_TMPDIR/clock-failed ]]; then fail=true; fi ;;
        final_render|final_publish)
          if [[ ${B_TERMINAL:-false} == true ]]; then
            printf 'terminal\n' >>"$BATS_TEST_TMPDIR/terminal-reads"
            local ordinal
            ordinal=$(wc -l <"$BATS_TEST_TMPDIR/terminal-reads")
            if [[ ( $fault == final_render && $ordinal == 1 ) || ( $fault == final_publish && $ordinal == 2 ) ]]; then fail=true; fi
          fi ;;
      esac
      if [[ $fail == true ]]; then
        touch "$BATS_TEST_TMPDIR/clock-failed"
        printf secret-clock-output
        return 1
      fi
      printf '2026-11-08T20:06:07.070999999Z\n'
    else command date "$@"; fi
  }
}

@test "batch creation and real initial renderer clock failures start no child" {
  supervisor_setup
  for fault in created initial; do
    batch_clock_fault
    run --separate-stderr m2t_cmd_batch --manifest "$manifest"
    [ "$status" = 69 ]
    ! grep -q child- "$DOCKER_LOG"
    [[ $stderr != *secret-clock-output* ]]
    [ -z "$(find "$(m2t_batch_root)" -name batch.json -size +0c -print 2>/dev/null)" ]
  done
}

@test "batch final UTC failures never publish newly passed completion even after later recovery" {
  supervisor_setup
  for fault in finish final_render final_publish; do
    rm -f "$BATS_TEST_TMPDIR/clock-failed" "$BATS_TEST_TMPDIR/terminal-reads"
    batch_clock_fault
    run --separate-stderr m2t_cmd_batch --manifest "$manifest"
    [ "$status" = 69 ]
    [[ $stderr != *secret-clock-output* ]]
    id=$(sed -n 's/^m2t: batch \(batch-[^ ]*\) |.*/\1/p' <<<"$stderr")
    dir=$(m2t_batch_root)/$id
    m2t_json_read "$dir/batch.json"
    [ "${M2T_JSON[/terminal]}" = false ]
    [ "${M2T_JSON[/state]}" != passed ]
    if [[ -s $dir/attempts/1/batch.json ]]; then
      m2t_json_read "$dir/attempts/1/batch.json"
      [ "${M2T_JSON[/state]}" != passed ]
    fi
    [ -f "$BATS_TEST_TMPDIR/clock-failed" ]
    [ "$(m2t_run_now)" = 2026-11-08T20:06:07.070Z ]
    [ -s "$dir/attempts/1/groups/first/junit.xml" ]
  done
}

@test "batch finish clock failure preserves prior child 76 and applicable cancellation 130" {
  supervisor_setup
  fault=finish
  batch_clock_fault
  FAKE_CHILD_EXIT=76
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 76 ]
  [ -f "$BATS_TEST_TMPDIR/clock-failed" ]
  rm "$BATS_TEST_TMPDIR/clock-failed"
  FAKE_CHILD_EXIT=0
  identity_checks=0
  m2t_batch_inputs_equal() {
    identity_checks=$((identity_checks + 1))
    if ((identity_checks == 3)); then B_CANCELLED=true; fi
    return 0
  }
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 130 ]
  [ -f "$BATS_TEST_TMPDIR/clock-failed" ]
}

@test "batch UTC .070 remains compatible and query clock failures explicitly return one" {
  supervisor_setup
  fault=none
  batch_clock_fault
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  m2t_batch_verify "$dir"
  [ "${M2T_JSON[/times/created_at]}" = 2026-11-08T20:06:07.070Z ]
  [ "${M2T_JSON[/verification/verified_at]}" = 2026-11-08T20:06:07.070Z ]
  for malformed in false true; do
    date() { if [[ $malformed == true ]]; then printf secret-clock-output; else return 1; fi; }
    guarded_batch_query() { m2t_cmd_batches show "${dir##*/}" "$@" || return $?; }
    for mode in human json; do
      if [[ $mode == json ]]; then run --separate-stderr guarded_batch_query --json
      else run --separate-stderr guarded_batch_query; fi
      [ "$status" = 1 ]; [ -z "$output" ]
      [[ $stderr != *secret-clock-output* ]]
    done
  done
}

@test "renderer rejects UTC failure before JSON under errexit and conditional invocation" {
  run --separate-stderr bash -c '
    set -euo pipefail
    source /code/skills/m2t-integration-tests/scripts/lib/common.sh
    source /code/skills/m2t-integration-tests/scripts/lib/run_registry.sh
    source /code/skills/m2t-integration-tests/scripts/lib/cmd_batch.sh
    date() { return 1; }
    result=0
    m2t_batch_render || result=$?
    exit "$result"
  '
  [ "$status" = 1 ]; [ -z "$output" ]
}

@test "capture verifies private v1 artifacts and stable runner receipt without sanitizing identity" {
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  git -C "$M2T_WORKTREE" init -q
  git -C "$M2T_WORKTREE" add src
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm initial
  m2t_batch_manifest "$manifest"
  run_id=run-20261107T000000Z-1234abcd
  dir=$(m2t_run_root)/$run_id
  mkdir -p "$dir"
  m2t_run_init_record "$run_id" integration "$B_CONFIG" '' '' '' 'tests/A Test.php'
  m2t_run_identity_update snapshot
  printf log >"$dir/output.log"
  printf 'phase\tseconds\texit_code\n' >"$dir/timings.tsv"
  printf '%s\n' '<testsuite file="/app/src/tests/A Test.php" tests="1" assertions="1" failures="0" errors="0" skipped="0"><testcase name="pass" assertions="1"/></testsuite>' >"$dir/junit.xml"
  R[state]=passed R[terminal]=true R[exit_code]=0 R[source]=final-record
  R[artifacts]=$(m2t_run_artifacts "$dir")
  m2t_run_publish "$dir"
  fixture_tuple=$'v1\trun-20261107T000000Z-1234abcd\t123\t456'
  fixture_receipt=$BATS_TEST_TMPDIR/receipt.json
  printf '{"schema":"m2t.selection-receipt","schema_version":1,"tuple":%s,"config":"%s","config_digest":"%s","filter_digest":"%s","submitted":["tests/A Test.php"]}\n' \
    "$(m2t_run_json_string "$fixture_tuple")" "$B_CONFIG" "$B_CONFIG_DIGEST" "$B_FILTER_DIGEST" >"$fixture_receipt"
  m2t_run_runner_exec() {
    case "$*" in
      'cat /m2t/out/run.tuple') printf '%s\n' "$fixture_tuple" ;;
      'cat /m2t/out/selection.json') cat "$fixture_receipt" ;;
      *) return 1 ;;
    esac
  }
  stub_docker 'case "$*" in *analyze*) exec php /m2t/bin/m2t-batch-report.php analyze ;; *) exit 1 ;; esac'
  M2T_RUNNER_IMAGE_ID=fixture
  B_DIR=$BATS_TEST_TMPDIR/batch B_EVIDENCE[first]=attempts/1/groups/first B_CHILD[first]=$run_id B_EXIT[first]=0
  destination=$B_DIR/${B_EVIDENCE[first]}
  mkdir -p "$destination"
  printf '{"code":%s}\n' "${R[code]}" >"$B_DIR/identity.json"
  if ! (m2t_batch_capture first); then
    m2t_run_record_read "$dir"
    m2t_run_render >"$M2T_TMP/rendered.json"
    diff -u "$dir/run.json" "$M2T_TMP/rendered.json" >&3 || true
    return 1
  fi
  [ -f "$destination/record" ]
  m2t_runs_verify_dir "$destination"
  m2t_json_read "$destination/run.json"
  [ "${M2T_JSON[/code/worktree]}" = "$M2T_WORKTREE" ]
  [ "${M2T_JSON[/artifacts]}" = 3 ]
  m2t_run_record_read "$dir"
  snapshot_fingerprint=${R[fingerprint_after_snapshot]}
  R[fingerprint_after_snapshot]=''
  R[code]=$(m2t_run_code_json)
  m2t_run_publish "$dir"
  ! (m2t_batch_capture first)
  R[fingerprint_after_snapshot]=$snapshot_fingerprint
  R[code]=$(m2t_run_code_json)
  R[artifacts]=$(m2t_run_artifacts "$dir" true)
  m2t_run_publish "$dir"
  ! (m2t_batch_capture first)
  [ -f "$destination/selection.json" ]
  m2t_json_read "$destination/run.json"
  [ "${M2T_JSON[/artifacts/0/partial]}" = true ]
  # A trustworthy child exit is separate from report sufficiency: exit0 must
  # not turn a JUnit failure into a successful batch.
  printf '%s\n' '<testsuite file="/app/src/tests/A Test.php" tests="1" assertions="1" failures="1" errors="0" skipped="0"><testcase name="fail" assertions="1"><failure>controlled failure</failure></testcase></testsuite>' >"$dir/junit.xml"
  m2t_run_record_read "$dir"
  R[artifacts]=$(m2t_run_artifacts "$dir")
  m2t_run_publish "$dir"
  ! (m2t_batch_capture first)
  rm "$destination/selection.json"
  sed -i 's/1234abcd/ffffffff/' "$fixture_receipt"
  ! (m2t_batch_capture first)
  [ ! -e "$destination/selection.json" ]
  # Tampered public metadata cannot be substituted for the private v1 record.
  printf tamper >>"$dir/run.json"
  ! (m2t_batch_capture first)
}

@test "batch query rejects unknown IDs unsafe checksum entries and symlink state ancestors" {
  supervisor_setup
  run m2t_cmd_batches show batch-20261107T000000Z-1234abcd --json
  [ "$status" = 64 ]
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 0 ]
  dir=$(find "$(m2t_batch_root)" -mindepth 1 -maxdepth 1 -type d)
  run m2t_cmd_batches show "${dir##*/}"
  [ "$status" = 0 ]
  [[ "$output" == *'selected (2):'* && "$output" == *'not_observed (0):'* ]]
  [[ "$output" == *'TOTALS tests=2 assertions=2'* ]]
  printf '%064d  ../outside\n' 0 >>"$dir/SHA256SUMS"
  ! m2t_batch_verify "$dir"
  alternate=$BATS_TEST_TMPDIR/alternate
  mkdir "$alternate"
  ln -s "$alternate" "$BATS_TEST_TMPDIR/linked-state"
  XDG_STATE_HOME=$BATS_TEST_TMPDIR/linked-state
  run m2t_cmd_batch --manifest "$manifest"
  [ "$status" = 69 ]
  [ ! -d "$alternate/m2t/batches" ]
}

@test "later completed tuples permit terminal history no-op but never prove unwitnessed child death" {
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  B_IDS=(first) B_CHILD[first]=run-20261107T000000Z-1234abcd M2T_INSTANCE=m2t-fixture
  terminal=true observed_runner=gone
  m2t_run_record_read() {
    R=([run_id]=run-20261107T000000Z-1234abcd [terminal]=$terminal [exit_code]=0 [instance]=m2t-fixture)
  }
  stub_docker 'printf "abcdef123456\n"'
  m2t_run_runner_exec() {
    case "$*" in
      'cat /m2t/out/run.tuple') printf 'v1\trun-20261107T000001Z-ffffffff\t123\t456\n' ;;
      'bash -c '*) printf '%s' "$observed_runner" ;;
      *) return 1 ;;
    esac
  }
  m2t_batch_runner_gone
  observed_runner=alive
  run m2t_batch_runner_gone
  [ "$status" = 73 ]
  terminal=false observed_runner=gone
  run m2t_batch_runner_gone
  [ "$status" = 78 ]
}
