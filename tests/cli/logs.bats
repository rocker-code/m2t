#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  rm "$HOME/.composer/auth.json"
  load_libs
  umask 077
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$BATS_TEST_TMPDIR/project
  make_worktree "$M2T_WORKTREE"
  state=$XDG_STATE_HOME/m2t
  unit=unit-20260101T000000Z-00000001
  tool=exec-20260101T000000Z-00000002
  integration=run-20260101T000000Z-00000003
  graphql=run-20260101T000000Z-00000004
  cd "$M2T_WORKTREE"
}

execution() {
  M2T_OUTPUT_ID=$1 M2T_OUTPUT_STARTED=$3
  dir=$state/executions/$1
  M2T_OUTPUT_DIR=$dir
  mkdir -p "$dir"
  m2t_output_associate "$2"
  printf '%s\n' "$1" >"$dir/output.log"
}

provisional_run() {
  dir=$state/runs/$1
  mkdir -p "$dir"
  m2t_run_init_record "$1" "$2" '' '' '' '' Test.php
  R[created_at]=2026-01-01T00:00:00.123Z
  printf '%s\n' "$1" >"$dir/output.log"
  m2t_run_publish "$dir"
}

reject() {
  local code=$1
  shift
  run "-$code" --separate-stderr timeout 4 "$M2T_BIN" "$@"
  [[ -z $output && $stderr == 'm2t logs: '* && $stderr != *SENTINEL* && $stderr != *$'\n'* ]]
}

@test "Functional logs select only the private owning worktree offline" {
  id="functional-${unit#unit-}"
  execution "$id" "$M2T_WORKTREE" 1767225600113
  run -0 "$M2T_BIN" logs --tail 1
  [[ $output == *"$id"* ]]
  run -0 "$M2T_BIN" logs "$id"
  [[ $output == *"$id"* ]]
  make_initialized_worktree "$BATS_TEST_TMPDIR/other-functional"
  reject 1 --worktree "$BATS_TEST_TMPDIR/other-functional" logs "$id"
  [[ ! -e $DOCKER_LOG ]]
}

@test "REST receipt logs belong to the selected worktree" {
  id="rest-${unit#unit-}"
  execution "$id" "$M2T_WORKTREE" 1767225600113
  run -0 "$M2T_BIN" logs "$id"
  [[ $output == *"$id"* ]]
  make_initialized_worktree "$BATS_TEST_TMPDIR/other-rest"
  reject 1 --worktree "$BATS_TEST_TMPDIR/other-rest" logs "$id"
}

@test "SOAP logs remain available offline only in their associated worktree" {
  id="soap-${unit#unit-}"
  execution "$id" "$M2T_WORKTREE" 1767225600113
  run -0 "$M2T_BIN" logs
  [[ $output == *"$id"* ]]
  run -0 "$M2T_BIN" logs "$id"
  [[ $output == *"$id"* ]]
  make_initialized_worktree "$BATS_TEST_TMPDIR/other-soap"
  reject 1 --worktree "$BATS_TEST_TMPDIR/other-soap" logs "$id"
}

@test "static logs cannot cross selected worktree boundaries" {
  id="static-${unit#unit-}"
  execution "$id" "$M2T_WORKTREE" 1767225600113
  echo SENTINEL >"$dir/output.log"
  make_initialized_worktree "$BATS_TEST_TMPDIR/other-static"
  reject 1 --worktree "$BATS_TEST_TMPDIR/other-static" logs "$id"
}

@test "five IDs read provisional private logs offline, preserving bytes and evidence" {
  cd "$BATS_TEST_TMPDIR"
  export TMPDIR=$BATS_TEST_TMPDIR/absent
  for kind in test graphql unit static exec; do
    case $kind in
      test) provisional_run "$integration" integration ;;
      graphql) provisional_run "$graphql" graphql ;;
      unit) execution "$unit" "$M2T_WORKTREE" 1767225600111 ;;
      static) execution "static-${unit#unit-}" "$M2T_WORKTREE" 1767225600113 ;;
      exec) execution "$tool" "$M2T_WORKTREE" 1767225600112 ;;
    esac
    printf '2026-01-01T00:00:01Z \377\000\r\npartial' >expected
    printf 'omit\n' >"$dir/output.log"
    cat expected >>"$dir/output.log"
    before=$(sha256sum "$dir"/*)
    timeout 4 "$M2T_BIN" logs "${dir##*/}" --tail 2 >actual 2>info
    cmp expected actual
    grep -Fx "m2t logs: ${dir##*/} | $kind | $dir/output.log" info
    [ "$before" = "$(sha256sum "$dir"/*)" ]
    [ ! -e "$dir/update.lock" ]
  done
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$state/locks" ]
  [ ! -e "$TMPDIR" ]
}

@test "default 100, zero, empty and multi-block lines are finite even after producer failure" {
  execution "$unit" "$PWD" 1767225600123
  printf 'status=19\n' >"$dir/result"
  seq 103 >"$dir/output.log"
  timeout 4 "$M2T_BIN" logs >actual
  seq 4 103 | cmp - actual
  timeout 4 "$M2T_BIN" logs --tail 0 >actual
  [ ! -s actual ]
  : >"$dir/output.log"
  timeout 4 "$M2T_BIN" logs >actual
  [ ! -s actual ]
  printf '%0132000d\n' 0 >expected
  printf 'omit\n' >"$dir/output.log"
  cat expected >>"$dir/output.log"
  timeout 4 "$M2T_BIN" logs --tail 1 "$unit" >actual
  cmp expected actual
}

@test "rank reliable starts across stores, ignoring mtime, legacy and dependency preparation" {
  other=$M2T_WORKTREE-other
  mkdir -p "$other/packages/custom"
  echo '{}' >"$other/packages/custom/composer.json"
  execution "$unit" "$PWD" 1767225600122
  touch -d 2035-01-01 "$dir/output.log"
  provisional_run "$integration" integration
  execution "$tool" "$other" 1767225600124
  execution dependency-preparation-20260101T000000Z-00000000 "$PWD" 1767225600125
  cd src/app/code
  run -0 --separate-stderr "$M2T_BIN" logs
  [ "$output" = "$integration" ]
  [[ $stderr == *"worktree $M2T_WORKTREE" ]]
  run -0 --separate-stderr "$M2T_BIN" --worktree "$other" logs
  [ "$output" = "$tool" ]
  reject 1 --worktree "$other" logs "$integration"
  execution "$unit" "$M2T_WORKTREE" 1767225600123
  run -0 --separate-stderr "$M2T_BIN" logs
  [ "$output" = "$unit" ] # Same millisecond, lexically higher ID.
  rm "$dir/selection"
  run -0 --separate-stderr "$M2T_BIN" logs "$unit"
  [[ $output == "$unit" && $stderr != *worktree* ]]
  run -0 --separate-stderr "$M2T_BIN" logs
  [ "$output" = "$integration" ]
  execution "$unit" "$M2T_WORKTREE" ''
  reject 1 --worktree "$other" logs "$unit"
  run -0 --separate-stderr "$M2T_BIN" logs
  [ "$output" = "$integration" ]
  rm "$state/runs/$integration/output.log"
  reject 1 logs
  [ ! -e "$state/runs/$integration/output.log" ]
}

@test "physical roots respect nearest config and stop at linked checkout boundaries" {
  execution "$unit" "$PWD" 1767225600123
  mkdir -p src/app/.m2t
  touch .git src/app/.m2t/config.json
  execution "$tool" "$PWD/src/app" 1767225600122
  ln -s "$PWD/src/app/code" "$BATS_TEST_TMPDIR/link"
  run -0 --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/link" logs
  [ "$output" = "$tool" ]
  touch src/app/code/.git
  reject 1 --worktree src/app/code logs
}

@test "a published custom root takes precedence over an enclosing standalone Composer project" {
  custom=$PWD/custom
  mkdir -p "$custom/packages/tool"
  echo '{}' >"$custom/packages/tool/composer.json"
  execution "$unit" "$PWD" 1767225600125
  execution "$tool" "$custom" 1767225600123
  run -0 --separate-stderr "$M2T_BIN" --worktree "$custom" logs
  [ "$output" = "$tool" ]
  reject 1 --worktree "$custom" logs "$unit"
  execution "$tool" "$custom" ''
  cd "$custom"
  reject 1 logs
  run -0 --separate-stderr "$M2T_BIN" --worktree . logs "$tool"
  [ "$output" = "$tool" ]
}

@test "run history alone keeps a nested Magento root after its config is removed" {
  execution "$unit" "$PWD" 1767225600125
  M2T_WORKTREE=$PWD/shop
  make_application "$M2T_WORKTREE/backend/magento"
  mkdir "$M2T_WORKTREE/.m2t"
  echo '{"version":1,"magento_root":"backend/magento"}' >"$M2T_WORKTREE/.m2t/config.json"
  provisional_run "$integration" integration
  rm "$M2T_WORKTREE/.m2t/config.json"

  run -0 --separate-stderr "$M2T_BIN" --worktree "$M2T_WORKTREE" logs
  [ "$output" = "$integration" ]
  [[ $stderr == *"worktree $M2T_WORKTREE" ]]
  reject 1 --worktree "$M2T_WORKTREE" logs "$unit"
  run -0 --separate-stderr "$M2T_BIN" --worktree "$M2T_WORKTREE" logs "$integration"
  [ "$output" = "$integration" ]
  cd "$M2T_WORKTREE"
  run -0 --separate-stderr "$M2T_BIN" logs
  [ "$output" = "$integration" ]
}

@test "null historical run association permits ID access alone" {
  provisional_run "$integration" integration
  R[code]='{"worktree":null}'
  m2t_run_publish "$dir"
  reject 1 logs
  run -0 --separate-stderr "$M2T_BIN" logs "$integration"
  [[ $output == "$integration" && $stderr != *worktree* ]]
}

@test "invalid input, unknown IDs and absent evidence do not create state" {
  reject 1 logs
  reject 65 --worktree '' logs
  reject 65 --worktree missing logs
  reject 64 logs "$unit"
  reject 64 logs "$unit" "$tool"
  reject 64 logs "../SENTINEL/$unit"
  reject 64 logs "${unit}x"
  reject 64 logs --tail
  reject 64 logs --tail -1
  reject 64 logs --tail 1.2
  reject 64 logs --tail 0 --tail 1
  reject 64 logs --fol
  reject 64 logs -f --follow
  [ ! -e "$state" ]
}

@test "unsafe files, metadata, directory modes and ancestor links never expose content" {
  execution "$unit" "$PWD" 1767225600123
  printf SENTINEL >outside
  rm "$dir/output.log"
  reject 1 logs "$unit"
  mkfifo "$dir/output.log"
  reject 1 logs "$unit"
  rm "$dir/output.log"
  ln -s "$PWD/outside" "$dir/output.log"
  reject 1 logs "$unit"
  rm "$dir/output.log"
  ln outside "$dir/output.log"
  reject 1 logs "$unit"
  rm outside
  chmod 644 "$dir/output.log"
  reject 1 logs "$unit"
  chmod 600 "$dir/output.log"
  chmod 755 "$dir"
  reject 1 logs "$unit"
  chmod 700 "$dir"
  chmod 644 "$dir/selection"
  reject 1 logs "$unit"
  rm "$dir/selection"
  ln -s missing "$dir/selection"
  reject 1 logs "$unit"
  rm "$dir/selection"
  printf '%s\0' "$tool" "$PWD" 1767225600123 >"$dir/selection"
  reject 1 --worktree "$PWD" logs "$unit"
  reject 1 logs
  rm "$dir/selection"
  mv "$XDG_STATE_HOME" "$XDG_STATE_HOME.real"
  ln -s "$XDG_STATE_HOME.real" "$XDG_STATE_HOME"
  reject 1 logs "$unit"
}

@test "malformed run metadata and missing newest files never fall back" {
  execution "$unit" "$PWD" 1767225600122
  provisional_run "$graphql" graphql
  rm "$dir/output.log"
  reject 1 logs
  printf SENTINEL >"$dir/output.log"
  R[run_id]=$integration
  m2t_run_publish "$dir"
  reject 1 logs "$graphql"
  reject 1 logs
  printf '{' >"$dir/run.json"
  reject 1 logs "$graphql"
}

@test "bounded synthetic follow: pinned bytes, Ctrl+C, concurrent appends and target loss" {
  execution "$unit" "$PWD" 1767225600123
  timeout -k 2 40 python3 -IB "$BATS_TEST_DIRNAME/logs_follow.py" \
    "$M2T_BIN" "$dir" "$tool" "$M2T_SCRIPTS/lib/logs.py"
}
