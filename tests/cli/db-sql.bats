#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  make_worktree "$BATS_TEST_TMPDIR/wt"
  export WT="$BATS_TEST_TMPDIR/wt"
  # This fixture proves the public transport/locking boundary only. The strict
  # metadata verifier is exercised separately below and with real MariaDB live.
  stub_docker 'exit 0'
  cat >"$STUB_BIN/python3" <<'SH'
#!/usr/bin/env bash
if [[ ${1:-} == -I && ${2:-} == */lib/database_sql.py ]]; then
  printf '%s\n' "$@" >"$BATS_TEST_TMPDIR/adapter-args"
  [[ ${STUB_EXEC:-} != sleep ]] || sleep 10
  cat
  exit "${STUB_STATUS:-0}"
fi
exec /usr/bin/python3 "$@"
SH
  chmod +x "$STUB_BIN/python3"
}

@test "SQL verifier fixed vocabulary, ownership, grants, pending state and confinement" {
  run /usr/bin/python3 -B /code/tests/fixtures/database_sql_test.py
  [ "$status" -eq 0 ]
}

@test "GraphQL job and default identity reach adapter without SQL argv" {
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
  [ "$status" -eq 0 ]
  [ "$output" = 'SELECT 1' ]
  grep -qx job-1 "$BATS_TEST_TMPDIR/adapter-args"
  ! grep -q 'SELECT 1' "$BATS_TEST_TMPDIR/adapter-args"
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql --scope graphql 'SELECT 2'
  [ "$status" -eq 0 ]
  [ "$output" = 'SELECT 2' ]
}

@test "nested initialized SQL selection keeps the configured project and job without suite files" {
  git init -q "$WT"
  make_application "$WT/site/backend/magento"
  # A nested checkout with a name that cannot be encoded in snapshot filters
  # must not prevent querying an existing database.
  mkdir -p "$WT/site/backend/magento/unrelated:checkout/.git"
  mkdir -p "$WT/site/.m2t"
  echo '{"version":1,"magento_root":"backend/magento"}' >"$WT/site/.m2t/config.json"
  cd "$WT/site/backend/magento/app"
  run -0 --separate-stderr "$M2T_BIN" db:sql --scope graphql --sandbox-id review 'SELECT 1'
  grep -Fx "$WT/site" "$BATS_TEST_TMPDIR/adapter-args"
  grep -Fx backend/magento "$BATS_TEST_TMPDIR/adapter-args"
  grep -Fx review "$BATS_TEST_TMPDIR/adapter-args"
  run -0 --separate-stderr "$M2T_BIN" db:sql 'SELECT 1'
  grep -Fx backend/magento "$BATS_TEST_TMPDIR/adapter-args"
}

@test "literal argument and multiline stdin preserve bytes and do not evaluate shell" {
  cd "$WT/src"
  run --separate-stderr "$M2T_BIN" db:sql 'SELECT "$(touch bad)";'
  [ "$status" -eq 0 ]
  [ "$output" = 'SELECT "$(touch bad)";' ]
  [ ! -e bad ]
  run --separate-stderr bash -c 'printf "SELECT 2;\nSELECT 3;\n" | "$1" --worktree "$2" db:sql' _ "$M2T_BIN" "$WT"
  [ "$status" -eq 0 ]
  [ "$output" = $'SELECT 2;\nSELECT 3;' ]
  ! grep -q SELECT "$DOCKER_LOG"
}

@test "missing empty conflicting and invalid sources fail before Docker or adapter" {
  run "$M2T_BIN" --worktree "$WT" db:sql </dev/null
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$WT" db:sql '' </dev/null
  [ "$status" -eq 64 ]
  run bash -c 'printf "SELECT 2" | "$1" --worktree "$2" db:sql "SELECT 1"' _ "$M2T_BIN" "$WT"
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$WT" db:sql --sandbox-id id 'SELECT 1'
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$WT" db:sql --scope nonsense 'SELECT 1'
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$WT" db:sql --scope graphql --sandbox-id= 'SELECT 1'
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$WT" db:sql --scope graphql --scope integration 'SELECT 1'
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$BATS_TEST_TMPDIR/adapter-args" ]
}

@test "native adapter status and partial output survive without SQL diagnostics" {
  STUB_STATUS=17 run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql 'SELECT sentinel-secret'
  [ "$status" -eq 17 ]
  [ "$output" = 'SELECT sentinel-secret' ]
  [[ "$stderr" != *sentinel-secret* ]]
  [[ "$stderr" == *'prior DML/DDL effects may persist'* ]]
}

@test "busy v2 scope returns 73 before Docker and does not create ownership" {
  load_libs
  local identity name worktree_id
  identity=$(m2t_environment identity integration "$WT" '' src)
  read -r worktree_id name < <(python3 -c 'import json,sys; x=json.load(sys.stdin); print(x["worktree_id"],x["name"])' <<<"$identity")
  m2t_lock_environment_set "$worktree_id" execute 1 "$name"
  run "$M2T_BIN" --worktree "$WT" db:sql --no-wait 'SELECT 1'
  [ "$status" -eq 73 ]
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
  m2t_unlock_environment
}

@test "admission and scope stay locked until adapter completes" {
  load_libs
  local identity name worktree_id pid
  identity=$(m2t_environment identity integration "$WT" '' src)
  read -r worktree_id name < <(python3 -c 'import json,sys; x=json.load(sys.stdin); print(x["worktree_id"],x["name"])' <<<"$identity")
  STUB_EXEC=sleep "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1' </dev/null >"$BATS_TEST_TMPDIR/out" 2>&1 &
  pid=$!
  for _ in {1..100}; do
    [[ ! -e "$BATS_TEST_TMPDIR/adapter-args" ]] || break
    sleep .02
  done
  [ -e "$BATS_TEST_TMPDIR/adapter-args" ]
  run m2t_lock_environment_set "$worktree_id" teardown 1 "$name"
  [ "$status" -eq 73 ]
  run "$M2T_BIN" --worktree "$WT" db:sql --no-wait 'SELECT 2'
  [ "$status" -eq 73 ]
  wait "$pid"
  m2t_lock_environment_set "$worktree_id" teardown 1 "$name"
  m2t_unlock_environment
}
