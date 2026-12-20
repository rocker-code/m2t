#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  export M2T_WORKTREE=$BATS_TEST_TMPDIR/project
  make_worktree "$M2T_WORKTREE"
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE_ARG=$M2T_WORKTREE
}

fixture_run() {
  local id=${1:-run-20261107T040000Z-1234abcd}
  dir=$(m2t_run_root)/$id
  (umask 077; mkdir -p "$dir"; : >"$dir/lock"; : >"$dir/update.lock")
  m2t_run_init_record "$id" integration '' '' '' '' Test.php
  R[state]=passed R[terminal]=true R[exit_code]=0 R[source]=final-record R[finished_at]=$(m2t_run_now) R[duration_ms]=3
  printf 'stdout\n' >"$dir/output.log"
  printf '<testsuites/>\n' >"$dir/junit.xml"
  printf 'phase\tseconds\texit_code\n' >"$dir/timings.tsv"
  chmod 600 "$dir/"*
  R[artifacts]=$(m2t_run_artifacts "$dir")
  m2t_run_publish "$dir"
}

@test "historical v1 adapter evidence remains readable and exportable without project settings" {
  fixture_run
  R[kind]=graphql
  R[selection]='{"args":["Test.php"],"config":"[redacted]","adapter":"rancho"}'
  m2t_run_publish "$dir"
  original=$(sha256sum "$dir/run.json")
  [[ ! -e $M2T_WORKTREE/.m2t/config.json ]]
  run -0 m2t_cmd_runs show "${R[run_id]}" --json
  [[ $output == *'"adapter":"rancho"'* ]]
  m2t_runs_verify_dir "$dir"
  m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/export"
  m2t_runs_verify_dir "$BATS_TEST_TMPDIR/export"
  grep -q '"adapter":"rancho"' "$BATS_TEST_TMPDIR/export/run.json"
  [[ $(sha256sum "$dir/run.json") == "$original" ]]
}

@test "offline verifier checks metadata first then all artifacts" {
  fixture_run
  m2t_runs_verify_dir "$dir"
  printf tampered >>"$dir/run.json"
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 && $output == *'run.json checksum mismatch'* ]]
}

@test "verifier rejects duplicates unsafe entries missing manifest entries and invalid JSON" {
  fixture_run
  cat "$dir/SHA256SUMS" >>"$dir/SHA256SUMS.duplicate"
  cat "$dir/SHA256SUMS.duplicate" >>"$dir/SHA256SUMS"
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 && $output == *duplicate* ]]
  m2t_run_publish "$dir"
  printf '%064d  ../secret\n' 0 >>"$dir/SHA256SUMS"
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 && $output == *unsafe* ]]
  m2t_run_publish "$dir"
  sed -i '/junit.xml$/d' "$dir/SHA256SUMS"
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 && $output == *'junit.xml not covered'* ]]
  printf '{invalid json' >"$dir/run.json"
  (cd "$dir"; sha256sum run.json output.log junit.xml timings.tsv >SHA256SUMS)
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 && $output == *'run.json invalid'* ]]
}

@test "portable export redacts paths excludes sensitive artifacts and verifies after moving" {
  fixture_run
  destination=$BATS_TEST_TMPDIR/export
  m2t_runs_export "${R[run_id]}" "$destination"
  [[ $(stat -c %a "$destination") == 700 ]]
  [[ ! -e $destination/output.log && ! -e $destination/junit.xml ]]
  php -r '$r=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR); if($r["code"]["worktree"]!==null||$r["process"]["host"]!==null||$r["artifacts"][0]["status"]!=="excluded"||$r["artifacts"][1]["status"]!=="excluded")exit(1);' "$destination/run.json"
  mv "$destination" "$BATS_TEST_TMPDIR/moved"
  m2t_runs_verify_dir "$BATS_TEST_TMPDIR/moved"
  printf tampered >>"$BATS_TEST_TMPDIR/moved/timings.tsv"
  run m2t_runs_verify_dir "$BATS_TEST_TMPDIR/moved"
  [[ $status == 1 && $output == *timings.tsv* ]]
}

@test "opt-in export warns and includes logs and reports" {
  fixture_run
  run m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/full" --include-logs --include-reports
  [[ $status == 0 && $output == *'logs are unredacted'* && $output == *'JUnit is unredacted'* ]]
  [[ -f $BATS_TEST_TMPDIR/full/output.log && -f $BATS_TEST_TMPDIR/full/junit.xml ]]
  m2t_runs_verify_dir "$BATS_TEST_TMPDIR/full"
}

@test "export rejects existing contents and symlink ancestors" {
  fixture_run
  mkdir "$BATS_TEST_TMPDIR/existing"; touch "$BATS_TEST_TMPDIR/existing/file"
  run m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/existing"
  [[ $status == 64 ]]
  ln -s "$BATS_TEST_TMPDIR/existing" "$BATS_TEST_TMPDIR/link"
  run m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/link/output"
  [[ $status == 64 && $output == *symlink* ]]
}

@test "query lists newest first limits and filters tags and rejects unknown IDs" {
  M2T_RUN_TAGS=([issue]=12)
  fixture_run run-20261107T040000Z-1234abcd
  M2T_RUN_TAGS=()
  fixture_run run-20261107T050000Z-1234abcd
  run m2t_cmd_runs --json --limit 1
  [[ $status == 0 ]]
  printf '%s' "$output" >"$BATS_TEST_TMPDIR/list.json"
  php -r '$r=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR);if(count($r["runs"])!==1||$r["runs"][0]["run_id"]!=="run-20261107T050000Z-1234abcd")exit(1);' "$BATS_TEST_TMPDIR/list.json"
  run m2t_cmd_runs --json --tag issue=12
  [[ $status == 0 && $output == *run-20261107T040000Z-1234abcd* && $output != *run-20261107T050000Z-1234abcd* ]]
  run m2t_cmd_runs show run-20261107T060000Z-1234abcd --json
  [[ $status == 64 ]]
}

@test "free stale run is provisional incomplete and can later observe an attributed runner" {
  fixture_run
  R[terminal]=false R[state]=running R[finished_at]='' R[exit_code]=null
  m2t_run_publish "$dir"
  m2t_run_runner_exec() { return 1; }
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/reconciled.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == incomplete && ${R[terminal]} == false && ${R[runner]} == unverified ]]
  m2t_run_tuple() { printf 'v1\t%s\t123\t999' "${R[run_id]}"; }
  m2t_run_runner_exec() { printf alive; }
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/reconciled.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == detached && ${R[runner]} == alive && ${R[exit_code]} == null ]]
  run m2t_runs_verify_dir "$dir"
  [[ $status == 1 ]]
}

@test "strict JSON reader rejects duplicate keys and trailing or truncated input" {
  for text in '{"terminal":true,"terminal":false}' '{"a":01}' '{"a":true}trailing' '{"a":[1,]}' '{"a":"bad\q"}'; do
    printf '%s' "$text" >"$BATS_TEST_TMPDIR/bad.json"
    ! m2t_json_read "$BATS_TEST_TMPDIR/bad.json"
  done
}

@test "held lifetime lock needs the original live PID and start identity" {
  fixture_run
  R[terminal]=false R[state]=running R[finished_at]='' R[exit_code]=null
  (
    exec 9>"$dir/lock"; flock 9
    printf '%s' "$BASHPID" >"$BATS_TEST_TMPDIR/holder"
    exec sleep 30
  ) &
  holder=$!
  for ((attempt=0; attempt<100; attempt++)); do [[ ! -s $BATS_TEST_TMPDIR/holder ]] || break; sleep .02; done
  R[pid]=$(cat "$BATS_TEST_TMPDIR/holder")
  R[ticks]=$(m2t_run_pid_ticks "${R[pid]}")
  m2t_run_publish "$dir"
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/active.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == running && ${R[source]} == host-process ]]
  # Same lock and live unrelated PID, but not the original start identity.
  R[ticks]=0
  m2t_run_publish "$dir"
  m2t_run_runner_exec() { return 1; }
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/orphan.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == incomplete && ${R[source]} == orphaned-client && ${R[exit_code]} == null ]]
  m2t_run_tuple() { printf 'v1\t%s\t123\t999' "${R[run_id]}"; }
  m2t_run_runner_exec() { printf alive; }
  m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/held-detached.json"
  m2t_run_record_read "$dir"
  [[ ${R[state]} == detached && ${R[source]} == runner-session && ${R[runner]} == alive && ${R[exit_code]} == null ]]
  kill "$holder" 2>/dev/null || true
  wait "$holder" 2>/dev/null || true
}

@test "run pruning removes only old terminal unlocked records and never calls Docker" {
  fixture_run run-20261107T040000Z-1234abcd
  R[finished_at]=2020-01-01T00:00:00.000Z
  m2t_run_publish "$dir"
  old=$dir
  fixture_run run-20261107T050000Z-1234abcd
  R[terminal]=false R[state]=detached R[finished_at]=''
  m2t_run_publish "$dir"
  nonterminal=$dir
  fixture_run run-20261107T060000Z-1234abcd
  R[finished_at]=2020-01-01T00:00:00.000Z
  m2t_run_publish "$dir"
  held=$dir
  exec {held_fd}>"$held/lock"
  flock "$held_fd"
  stub_docker 'exit 99'
  run m2t_cmd_gc --runs-older-than 30d
  exec {held_fd}>&-
  [[ $status == 0 && $output == *'removed 1 run(s)'* && ! -d $old && -d $nonterminal && -d $held && ! -e $DOCKER_LOG ]]
}

@test "runner probe rejects a stale SID and a reused live PID with the wrong start ticks" {
  fixture_run
  R[terminal]=false R[state]=running R[finished_at]='' R[exit_code]=null
  m2t_run_publish "$dir"
  m2t_run_runner_exec() { command "$@"; }
  for sid in 99999999 1; do
    printf 'v1\t%s\t%s\t0\n' "${R[run_id]}" "$sid" >/m2t/out/run.tuple
    m2t_run_reconcile "$dir" >"$BATS_TEST_TMPDIR/stale-runner.json"
    m2t_run_record_read "$dir"
    [[ ${R[state]} == incomplete && ${R[runner]} == gone && ${R[exit_code]} == null ]]
  done
  rm -f /m2t/out/run.tuple
}

@test "export refuses a private source record inconsistent with verified public metadata" {
  fixture_run
  R[state]=failed R[exit_code]=1
  m2t_run_record_write "$dir"
  run m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/inconsistent"
  [[ $status == 1 && $output == *'private record does not match'* ]]
}

@test "export preserves partial captured evidence instead of upgrading it to complete" {
  fixture_run
  R[state]=interrupted R[exit_code]=130 R[artifacts]=$(m2t_run_artifacts "$dir" true)
  m2t_run_publish "$dir"
  m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/partial" --include-logs --include-reports
  php -r '$r=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR);foreach($r["artifacts"] as $a)if(!$a["partial"])exit(1);' "$BATS_TEST_TMPDIR/partial/run.json"
  m2t_runs_verify_dir "$BATS_TEST_TMPDIR/partial"
}

@test "record update lock never traverses a symlink into unrelated data" {
  fixture_run
  printf preserved >"$BATS_TEST_TMPDIR/unrelated"
  rm "$dir/update.lock"
  ln -s "$BATS_TEST_TMPDIR/unrelated" "$dir/update.lock"
  run m2t_run_reconcile "$dir"
  [[ $status == 1 && $(cat "$BATS_TEST_TMPDIR/unrelated") == preserved ]]
}

@test "UTC leading zeros remain v1 compatible through query verify and export" {
  date() { case "${*: -1}" in +%Y-%m-%dT%H:%M:%S.%NZ) printf '2026-11-08T20:06:07.070999999Z\n' ;; *) command date "$@" ;; esac; }
  fixture_run
  [ "${R[created_at]}" = 2026-11-08T20:06:07.070Z ]
  run m2t_cmd_runs --json
  [ "$status" = 0 ]; [[ $output == *'"verified_at":"2026-11-08T20:06:07.070Z"'* ]]
  m2t_runs_verify_dir "$dir"
  m2t_runs_export "${R[run_id]}" "$BATS_TEST_TMPDIR/clock-export"
  m2t_runs_verify_dir "$BATS_TEST_TMPDIR/clock-export"
}

@test "queries explicitly reject failed UTC before verification printing even in conditional callers" {
  fixture_run
  local id=${R[run_id]} before
  before=$(sha256sum "$dir/run.json" "$dir/record")
  for fault in failed malformed; do
    date() { if [[ $fault == failed ]]; then return 1; else printf secret-clock-output; fi; }
    for mode in list show show_json; do
      guarded_query() {
        local result=0
        case $mode in
          list) m2t_cmd_runs --json || result=$? ;;
          show) m2t_cmd_runs show "$id" || result=$? ;;
          show_json) m2t_cmd_runs show "$id" --json || result=$? ;;
        esac
        return "$result"
      }
      run --separate-stderr guarded_query
      [ "$status" = 1 ]; [ -z "$output" ]
      [[ $stderr != *secret-clock-output* ]]
    done
    [ "$(sha256sum "$dir/run.json" "$dir/record")" = "$before" ]
  done
}

@test "human show guards its own UTC read after successful reconciliation" {
  fixture_run
  local id=${R[run_id]}
  # Isolate the second reader from reconciliation: printf cannot hide failure.
  m2t_run_reconcile() { printf '{}\n'; }
  m2t_run_now() { return 1; }
  run m2t_cmd_runs show "$id"
  [ "$status" = 1 ]; [ -z "$output" ]
}
