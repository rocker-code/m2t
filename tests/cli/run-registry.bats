#!/usr/bin/env bats
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  export M2T_WORKTREE=$BATS_TEST_TMPDIR/project
  make_worktree "$M2T_WORKTREE"
  git -C "$M2T_WORKTREE" init -q
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid add src
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm initial
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  R=([kind]=integration)
}

@test "JSON escaping includes all controls and preserves non-ASCII bytes" {
  value=$'quote" slash\\ tab\t cr\r nl\n back\b form\f \001 café'
  m2t_run_json_string "$value" >"$BATS_TEST_TMPDIR/value.json"
  php -r '$s=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR); if ($s!==$argv[2]) exit(1);' "$BATS_TEST_TMPDIR/value.json" "$value"
}

@test "private record round-trips arbitrary bytes without evaluating shell" {
  dir=$BATS_TEST_TMPDIR/record
  mkdir "$dir"
  R=([run_id]=run-20261107T040000Z-1234abcd [terminal]=false [selection]=$'$(touch /never-run)\n"\\')
  m2t_run_record_write "$dir"
  expected=${R[selection]}
  R=()
  m2t_run_record_read "$dir"
  [[ ${R[selection]} == "$expected" ]]
  [[ $(stat -c %a "$dir/record") == 600 ]]
}

@test "clean fingerprint is reproducible without changing the Git index" {
  index=$(sha256sum "$M2T_WORKTREE/.git/index")
  index_time=$(stat -c '%y %z' "$M2T_WORKTREE/.git/index")
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == clean ]]
  first=$F_FINGERPRINT
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_FINGERPRINT == "$first" ]]
  [[ $(sha256sum "$M2T_WORKTREE/.git/index") == "$index" ]]
  [[ $(stat -c '%y %z' "$M2T_WORKTREE/.git/index") == "$index_time" ]]
}

@test "tracked, staged-only, deletion, symlink and newline filenames affect identity" {
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  first=$F_FINGERPRINT
  printf 'changed\n' >>"$M2T_WORKTREE/src/composer.json"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$first" ]]
  second=$F_FINGERPRINT
  git -C "$M2T_WORKTREE" add src/composer.json
  printf '{}\n' >"$M2T_WORKTREE/src/composer.json"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$second" ]]
  second=$F_FINGERPRINT
  rm "$M2T_WORKTREE/src/composer.lock"
  ln -s target "$M2T_WORKTREE/src/link"
  printf content >"$M2T_WORKTREE/src/"$'line\nbreak.php'
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$second" ]]
}

@test "runtime catalog is excluded but versioned templates and config remain inputs" {
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  first=$F_FINGERPRINT
  mkdir -p "$M2T_WORKTREE/src/app/etc"
  printf runtime >"$M2T_WORKTREE/src/app/etc/env.php"
  printf credential >"$M2T_WORKTREE/src/auth.json"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == clean && $F_FINGERPRINT == "$first" ]]
  printf template >"$M2T_WORKTREE/src/app/etc/env.php.template"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$first" ]]
}

@test "root and nested layouts fingerprint only delivered inputs for each scope" {
  for root in . shop/web; do
    wt=$BATS_TEST_TMPDIR/layout-${root##*/}
    app=$wt/$root
    make_application "$app"
    mkdir -p "$app/app/etc" "$app/app/code/Magento" "$wt/.m2t/templates" "$wt/fixtures"
    printf '{"version":1,"magento_root":"%s","graphql":{"dump":"fixtures/demo.sql"}}' "$root" >"$wt/.m2t/config.json"
    echo dump >"$wt/fixtures/demo.sql"
    echo template >"$wt/.m2t/templates/env.php.template"
    git init -q "$wt"
    git -C "$wt" add .
    git -C "$wt" -c user.name=Test -c user.email=test@example.invalid commit -qm layout
    M2T_WORKTREE_ARG=$wt
    m2t_select_worktree required
    R[kind]=integration
    m2t_run_fingerprint_capture "$wt"
    first=$F_FINGERPRINT
    echo change >>"$wt/fixtures/demo.sql"
    echo change >>"$wt/.m2t/templates/env.php.template"
    echo module >"$app/app/code/Magento/Test.php"
    echo runtime >"$app/app/etc/env.php"
    chmod 000 "$app/app/etc/env.php"
    m2t_run_fingerprint_capture "$wt"
    [[ $F_IDENTITY == clean && $F_FINGERPRINT == "$first" ]]
    R[kind]=graphql
    m2t_run_fingerprint_capture "$wt"
    [[ $F_IDENTITY == dirty ]]
    for input in "$app/app/code/Magento/Test.php" "$wt/.m2t/config.json" "$wt/fixtures/demo.sql" \
        "$wt/.m2t/templates/env.php.template" "$app/app/etc/config.php"; do
      first=$F_FINGERPRINT
      echo ' ' >>"$input"
      m2t_run_fingerprint_capture "$wt"
      [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$first" ]]
    done
  done
}

@test "integration resume fingerprint includes source modules and excludes nested checkouts" {
  core="$M2T_WORKTREE/src/app/code/Magento/Store"
  mkdir -p "$core/etc" "$core/Nested"
  touch "$core/etc/module.xml" "$core/Model.php"
  git -C "$M2T_WORKTREE" add src
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm core
  M2T_SNAPSHOT_SKIP=app/code/Magento/Store/Nested
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  first=$F_FINGERPRINT
  [[ $F_IDENTITY == clean && -n $first ]]
  ! m2t_run_runtime_path app/code/Magento/Store/Model.php
  echo ignored >"$core/Nested/Inner.php"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_FINGERPRINT == "$first" ]]
  echo changed >"$core/Model.php"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$first" ]]
}

@test "ignored copied input yields unavailable without revealing its name" {
  printf 'private-input\nsrc/auth.json\n' >"$M2T_WORKTREE/.git/info/exclude"
  printf runtime >"$M2T_WORKTREE/src/auth.json"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == clean ]]
  printf sensitive >"$M2T_WORKTREE/src/private-input"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == unavailable && $F_REASON == ignored-copied-input && -z $F_FINGERPRINT ]]
}

@test "only exact new declared output is excluded and existing inputs remain monitored" {
  R[worktree]=$M2T_WORKTREE
  m2t_run_output_scope "$M2T_WORKTREE/src/report.tsv" "$M2T_WORKTREE/src/composer.json"
  m2t_run_identity_update before
  first=${R[fingerprint]}
  printf result >"$M2T_WORKTREE/src/report.tsv"
  m2t_run_identity_update snapshot
  [[ ${R[identity]} == clean && ${R[fingerprint_after_snapshot]} == "$first" ]]
  printf changed >"$M2T_WORKTREE/src/composer.json"
  m2t_run_identity_update after
  [[ ${R[identity]} == ambiguous ]]
}

@test "remote userinfo is stripped and query credentials suppressed" {
  [[ $(m2t_run_remote 'https://token@github.com/org/repo.git') == https://github.com/org/repo.git ]]
  [[ -z $(m2t_run_remote 'https://github.com/org/repo?token=secret') ]]
  [[ -z $(m2t_run_remote 'https://github.com:nonstandard-secret/org/repo') ]]
  [[ $(m2t_run_remote 'git@github.com:org/repo.git') == ssh://github.com/org/repo.git ]]
}

@test "published schema has typed v1 fields and private metadata" {
  dir=$BATS_TEST_TMPDIR/published
  (umask 077; mkdir "$dir")
  m2t_run_init_record run-20261107T040000Z-1234abcd integration '' '' '' '' Test.php --filter Test
  R[artifacts]=$(m2t_run_artifacts "$dir")
  m2t_run_publish "$dir"
  php -r '$r=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR); if($r["schema"]!=="m2t.run"||$r["schema_version"]!==1||$r["terminal"]!==false||$r["exit_code"]!==null||!is_int($r["process"]["pid"])||$r["counts"]!==null||count($r["artifacts"])!==3)exit(1);' "$dir/run.json"
  [[ $(stat -c %a "$dir/run.json") == 600 && $(stat -c %a "$dir/SHA256SUMS") == 600 ]]
  (cd "$dir" && sha256sum -c SHA256SUMS)
  printf tampered >>"$dir/run.json"
  ! (cd "$dir" && sha256sum -c SHA256SUMS)
}

registry_invocation() {
  local code=$1
  M2T_TMP=$(mktemp -d "$BATS_TEST_TMPDIR/cli.XXXXXX")
  # This shell is the CLI owner. Its EXIT path must see the original status,
  # close stage ownership once, drain forwarding and persist a terminal record.
  trap 'm2t_cli_exit "$?"' EXIT
  m2t_run_begin integration '' '' '' '' Test.php
  m2t_timing_start
  printf 'native stdout\n'
  printf 'native stderr\n' >&2
  m2t_timing_record services "$code"
  exit "$code"
}

@test "observed exit 0 1 69 and 130 preserve streams status phase and terminal truth" {
  for code in 0 1 69 130; do
    run registry_invocation "$code"
    [[ $status == "$code" && $output != *'native stdout'* && $output != *'native stderr'* ]]
    [[ $output == *'M2T: '* ]]
    id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
    dir=$(m2t_run_root)/$id
    m2t_run_record_read "$dir"
    [[ ${R[terminal]} == true && ${R[exit_code]} == "$code" && ${R[source]} == final-record && ${R[phase]} == services ]]
    case $code in 0) [[ ${R[state]} == passed ]] ;; 130) [[ ${R[state]} == interrupted ]] ;; *) [[ ${R[state]} == failed ]] ;; esac
    grep -q 'native stdout' "$dir/output.log"
    grep -q 'native stderr' "$dir/output.log"
    grep -q '^services' "$dir/timings.tsv"
    [[ ! -e $dir/junit.xml && ${R[counts]} == null ]]
    [[ $(stat -c %a "$dir") == 700 ]]
    m2t_runs_verify_dir "$dir"
  done
}

@test "unavailable registry fails before execution without an unlogged program stream" {
  export XDG_STATE_HOME=$BATS_TEST_TMPDIR/not-a-directory
  printf file >"$XDG_STATE_HOME"
  run registry_invocation 69
  [[ $status == 78 && $output == *'run log unavailable'* && $output != *'native stdout'* && $output != *'m2t: run run-'* ]]
}

@test "unsafe duplicate and secret-looking tags are rejected before run creation" {
  for tag in 'unknown=x' 'issue=bad value' 'stage=ghp_sensitive'; do
    run m2t_run_tag "$tag"
    [[ $status == 64 ]]
  done
  m2t_run_tag issue=12
  run m2t_run_tag issue=13
  [[ $status == 64 && ! -d $(m2t_run_root) ]]
}

@test "tracked unreadable runtime secrets are excluded inside Git as well as byte hashing" {
  mkdir -p "$M2T_WORKTREE/src/app/etc"
  printf runtime >"$M2T_WORKTREE/src/app/etc/env.php"
  git -C "$M2T_WORKTREE" add src/app/etc/env.php
  git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm runtime-fixture
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  first=$F_FINGERPRINT
  printf changed >"$M2T_WORKTREE/src/app/etc/env.php"
  chmod 000 "$M2T_WORKTREE/src/app/etc/env.php"
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == clean && $F_FINGERPRINT == "$first" ]]
  chmod 600 "$M2T_WORKTREE/src/app/etc/env.php"
}

@test "current attributed nested JUnit counts leaf suites without double counting" {
  dir=$BATS_TEST_TMPDIR/reports
  mkdir "$dir"
  id=run-20261107T040000Z-1234abcd
  R=([run_id]=$id [kind]=integration [reports_eligible]=false)
  m2t_run_runner_exec() {
    case "$*" in
      'cat /m2t/out/run.tuple') printf 'v1\t%s\t123\t999' "$id" ;;
      *) command "$@" ;;
    esac
  }
  cat >/m2t/out/junit.xml <<'XML'
<testsuites><testsuite tests="3" assertions="4" failures="1" errors="0" skipped="1"><testsuite tests="2" assertions="3" failures="1" errors="0" skipped="0"/><testsuite tests="1" assertions="1" failures="0" errors="0" skipped="1"/></testsuite></testsuites>
XML
  printf 'phpunit\t0.1\t1\n' >/m2t/out/timings.tsv
  m2t_run_collect "$dir"
  [[ ! -e $dir/junit.xml ]]
  R[reports_eligible]=true
  m2t_run_collect "$dir"
  [[ ${R[counts]} == '{"tests":3,"assertions":4,"failures":1,"errors":0,"skipped":1}' ]]
  grep -q '^phpunit' "$dir/timings.tsv"
  [[ -s $dir/junit.xml ]]
  rm -f /m2t/out/junit.xml /m2t/out/timings.tsv
}

@test "log disk-full never forwards native streams and retains original failure with partial evidence" {
  cat >"$STUB_BIN/tee" <<'SH'
#!/usr/bin/env bash
exec /usr/bin/tee --output-error=warn /dev/full
SH
  chmod +x "$STUB_BIN/tee"
  run registry_invocation 1
  [[ $status == 1 && $output != *'native stdout'* && $output != *'native stderr'* && $output == *'run log capture incomplete'* ]]
  id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
  m2t_run_record_read "$(m2t_run_root)/$id"
  [[ ${R[state]} == failed && ${R[exit_code]} == 1 && ${R[artifacts]} == *'"partial":true'* ]]
}

@test "failed lifetime lock and initial JSON publication stop before execution" {
  printf '#!/usr/bin/env bash\nexit 1\n' >"$STUB_BIN/flock"
  chmod +x "$STUB_BIN/flock"
  run registry_invocation 69
  [[ $status == 78 && $output == *'run log unavailable'* && $output != *'m2t: run run-'* && $output != *'native stdout'* ]]
  rm "$STUB_BIN/flock"
  cat >"$STUB_BIN/mv" <<'SH'
#!/usr/bin/env bash
case "${*: -1}" in */run.json) exit 1 ;; esac
exec /usr/bin/mv "$@"
SH
  chmod +x "$STUB_BIN/mv"
  run registry_invocation 1
  [[ $status == 78 && $output == *'run log unavailable'* && $output != *'m2t: run run-'* && $output != *'native stderr'* ]]
}

@test "rename and preexisting nonignored output remain fingerprinted inputs" {
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  first=$F_FINGERPRINT
  git -C "$M2T_WORKTREE" mv src/composer.lock src/renamed.lock
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [[ $F_IDENTITY == dirty && $F_FINGERPRINT != "$first" ]]
  printf original >"$M2T_WORKTREE/src/existing.tsv"
  R[worktree]=$M2T_WORKTREE
  m2t_run_output_scope "$M2T_WORKTREE/src/existing.tsv"
  [[ -z ${R[output_hex]} ]]
  m2t_run_identity_update before
  printf modified >"$M2T_WORKTREE/src/existing.tsv"
  m2t_run_identity_update after
  [[ ${R[identity]} == ambiguous ]]
}

@test "existing ignored output remains unavailable and missing Git does not fail the command" {
  printf existing.tsv >"$M2T_WORKTREE/.git/info/exclude"
  printf private >"$M2T_WORKTREE/src/existing.tsv"
  R[worktree]=$M2T_WORKTREE
  m2t_run_output_scope "$M2T_WORKTREE/src/existing.tsv"
  [[ -z ${R[output_hex]} ]]
  m2t_run_identity_update before
  printf modified >"$M2T_WORKTREE/src/existing.tsv"
  m2t_run_identity_update after
  [[ ${R[identity]} == unavailable && -z ${R[fingerprint]} ]]
  mkdir "$BATS_TEST_TMPDIR/not-git"
  m2t_run_fingerprint_capture "$BATS_TEST_TMPDIR/not-git"
  [[ $F_IDENTITY == unavailable && -z $F_FINGERPRINT ]]
}

@test "metadata excludes credential paths env values unsafe selectors and arbitrary config paths" {
  export M2T_COMPOSER_AUTH_FILE=/credential-private/auth.json COMPOSER_AUTH=credential-private M2T_UNKNOWN_SECRET=credential-private
  m2t_run_init_record run-20261107T040000Z-1234abcd integration /credential-private/config '' '' '' \
    Test.php --filter 'customer@email.invalid password=credential-private' --parameters credential-private
  dir=$BATS_TEST_TMPDIR/private-record; mkdir "$dir"
  R[artifacts]=$(m2t_run_artifacts "$dir")
  json=$(m2t_run_render)
  [[ $json != *credential-private* && $json != *customer@email* && $json == *'[redacted]'* ]]
}

publication_race() {
  local reader dir
  m2t_run_begin integration '' '' '' '' Test.php
  dir=$M2T_RUN_DIR
  m2t_run_update running
  (
    for ((i=0; i<12; i++)); do m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/query-$i.json" || exit 1; done
  ) >/dev/null 2>&1 &
  reader=$!
  m2t_run_finalize 1
  wait "$reader"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == failed && ${R[terminal]} == true && ${R[exit_code]} == 1 ]]
  m2t_runs_verify_dir "$dir"
  php -r 'foreach(glob($argv[1]."/query-*.json") as $p) json_decode(file_get_contents($p),true,512,JSON_THROW_ON_ERROR);' "$BATS_TEST_TMPDIR"
}

@test "query and finalizer serialize publication without overwriting the witnessed result" {
  run publication_race
  [[ $status == 0 ]]
}

@test "fingerprint command replays only that run's eligible output exclusions" {
  id=run-20261107T040000Z-1234abcd
  dir=$(m2t_run_root)/$id
  mkdir -p "$dir"
  m2t_run_init_record "$id" integration '' '' '' "$M2T_WORKTREE/src/report.tsv" Test.php
  expected=${R[fingerprint]}
  R[artifacts]=$(m2t_run_artifacts "$dir")
  m2t_run_publish "$dir"
  printf report >"$M2T_WORKTREE/src/report.tsv"
  M2T_WORKTREE_ARG=$M2T_WORKTREE
  run m2t_cmd_runs fingerprint --run "$id"
  [[ $status == 0 && $output == "$expected" ]]
  run m2t_cmd_runs fingerprint
  [[ $status == 0 && $output != "$expected" ]]
}

late_finalizer() {
  m2t_run_begin integration '' '' '' '' Test.php
  local dir=$M2T_RUN_DIR
  m2t_run_record_read "$dir"
  R[ticks]=0
  m2t_run_publish "$dir"
  m2t_run_runner_exec() { return 1; }
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/provisional.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == incomplete && ${R[terminal]} == false ]]
  m2t_run_finalize 0
  m2t_run_record_read "$dir"
  [[ ${R[state]} == passed && ${R[terminal]} == true && ${R[exit_code]} == 0 ]]
  m2t_runs_verify_dir "$dir"
}

@test "a late observed finalizer supersedes provisional incomplete truthfully" {
  run late_finalizer
  [[ $status == 0 ]]
}

killed_forwarder() {
  trap 'm2t_cli_exit "$?"' EXIT
  M2T_TMP=$(mktemp -d "$BATS_TEST_TMPDIR/cli.XXXXXX")
  m2t_run_begin integration '' '' '' '' Test.php
  kill -KILL "$M2T_RUN_TEE_OUT"
  wait "$M2T_RUN_TEE_OUT" 2>/dev/null || true
  # Do not pretend stdout sent to a dead process can be recovered. The still
  # live stderr channel carries the diagnostic; final evidence must be partial.
  printf 'forwarder externally killed; stdout integrity unavailable\n' >&2
  exit 1
}

@test "an externally killed forwarding process is diagnosed as partial not an intact log" {
  run killed_forwarder
  [[ $status == 1 && $output != *'stdout integrity unavailable'* && $output == *'run log capture incomplete'* ]]
  id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
  m2t_run_record_read "$(m2t_run_root)/$id"
  [[ ${R[exit_code]} == 1 && ${R[artifacts]} == *'"partial":true'* ]]
}

@test "HEAD or index mutation during Git capture is explicitly ambiguous" {
  git() {
    if [[ " $* " == *' status --porcelain=v1 '* && ! -e $BATS_TEST_TMPDIR/mutated ]]; then
      printf concurrent >>"$M2T_WORKTREE/src/composer.lock"
      command git -C "$M2T_WORKTREE" add src/composer.lock
      if [[ $mutation == head ]]; then
        command git -C "$M2T_WORKTREE" -c user.name=Test -c user.email=test@example.invalid commit -qm concurrent
      fi
      touch "$BATS_TEST_TMPDIR/mutated"
    fi
    command git "$@"
  }
  for mutation in index head; do
    rm -f "$BATS_TEST_TMPDIR/mutated"
    m2t_run_fingerprint_capture "$M2T_WORKTREE"
    [[ $F_IDENTITY == ambiguous && $F_REASON == git-changed-during-capture ]]
  done
}

@test "bounded finalization survives ignored TERM and an inherited pipe writer" {
  cat >"$STUB_BIN/tee" <<'SH'
#!/usr/bin/env bash
trap '' TERM
exec /usr/bin/tee "$@"
SH
  chmod +x "$STUB_BIN/tee"
  cat >"$BATS_TEST_TMPDIR/ignored-term.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
trap '' TERM
source /code/skills/m2t-integration-tests/scripts/lib/common.sh
source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh
source "${M2T_REGISTRY_LIBRARY:-/code/skills/m2t-integration-tests/scripts/lib/run_registry.sh}"
M2T_TMP=$1/scratch; mkdir -p "$M2T_TMP"
M2T_WORKTREE=$1/project
m2t_run_begin integration '' '' '' '' Test.php
dir=$M2T_RUN_DIR
sleep 30 &
writer=$!
m2t_run_finalize 1
kill -KILL "$writer" 2>/dev/null || true
wait "$writer" 2>/dev/null || true
m2t_run_record_read "$dir"
[[ ${R[exit_code]} == 1 && ${R[terminal]} == true && ${R[artifacts]} == *'"partial":true'* ]]
SH
  # This is a deadlock guard, not a performance target. KILL bounds the test
  # even when the environment deliberately ignores TERM throughout its tree.
  run timeout --signal=KILL 10 bash "$BATS_TEST_TMPDIR/ignored-term.sh" "$BATS_TEST_TMPDIR"
  [[ $status == 0 ]]
}

@test "fingerprint clock endpoints retain 356 integer ms and genuine signed delta" {
  clock_sequence 1794168367070000000 1794168367426000000
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [ "$F_MS" = 356 ]; [ "$F_IDENTITY" = clean ]
  clock_sequence 1794168367426000000 1794168367070000000
  m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [ "$F_MS" = -356 ]; [ "$F_IDENTITY" = clean ]
  clock_sequence 1794168367070000000 secret-clock-output
  run m2t_run_fingerprint_capture "$M2T_WORKTREE"
  [ "$status" = 1 ]; [[ $output != *secret-clock-output* ]]
}

registry_fixed_interval() {
  m2t_clock_ms() { printf 1794168367070; }
  m2t_run_begin integration '' '' '' '' Test.php
  local dir=$M2T_RUN_DIR
  m2t_clock_ms() { printf '%s' "$end"; }
  m2t_run_finalize 2
  m2t_run_record_read "$dir"
  [ "${R[duration_ms]}" = "$expected" ]
  [ "${R[exit_code]}" = 2 ]
  m2t_runs_verify_dir "$dir"
}

@test "run duration remains signed integer milliseconds without changing witnessed failure" {
  end=1794168367426 expected=356
  run registry_fixed_interval
  [ "$status" = 0 ]
  end=1794168366714 expected=-356
  run registry_fixed_interval
  [ "$status" = 0 ]
}

@test "malformed registry reads warn without publication or owning the functional status" {
  date() { case "${*: -1}" in +%Y-%m-%dT%H:%M:%S.%NZ) printf secret-clock-output ;; *) command date "$@" ;; esac; }
  run registry_invocation 2
  [ "$status" = 78 ]
  [[ $output == *'run log unavailable'* && $output != *'native stdout'* && $output != *'native stderr'* && $output != *secret-clock-output* ]]
  [ -z "$(find "$(m2t_run_root)" -name run.json -print)" ]
}

registry_failed_final_clock() {
  m2t_run_begin integration '' '' '' '' Test.php
  local dir=$M2T_RUN_DIR before
  before=$(sha256sum "$dir/run.json" "$dir/record")
  date() { case "${*: -1}" in +%s%N|+%Y-%m-%dT%H:%M:%S.%NZ) printf secret-clock-output ;; *) command date "$@" ;; esac; }
  m2t_run_update running
  m2t_run_finalize 2
  [ "$(sha256sum "$dir/run.json" "$dir/record")" = "$before" ]
  exit 2
}

@test "failed update and final clocks retain prior evidence and original failure" {
  run registry_failed_final_clock
  [ "$status" = 2 ]
  [[ $output == *'run finalization unavailable'* && $output != *secret-clock-output* ]]
  id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
  grep -F 'run registry update unavailable' "$(m2t_run_root)/$id/output.log"
}
