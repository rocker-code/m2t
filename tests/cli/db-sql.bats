#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  make_worktree "$BATS_TEST_TMPDIR/wt"
  export WT="$BATS_TEST_TMPDIR/wt"
  export INSTANCE
  INSTANCE=$(source "$M2T_SCRIPTS/lib/worktree.sh"; m2t_instance_name "$WT")
  export GQL_INSTANCE
  GQL_INSTANCE=$(source "$M2T_SCRIPTS/lib/worktree.sh"; m2t_graphql_instance_name "$WT" job-1)
  cat >"$STUB_BIN/docker" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$DOCKER_LOG"
case $1 in
  compose|version) exit 0 ;;
  ps)
    if [[ ${STUB_STATE:-} == missing ]]; then exit 0; fi
    if [[ ${STUB_STATE:-} == duplicate ]]; then printf 'abc\nxyz\n'
    elif [[ $* == *'service=runner'* ]]; then echo def
    else echo abc; fi ;;
  inspect)
    service=db scope='<no value>' token='<no value>' instance=$INSTANCE
    if [[ ${@: -1} == def ]]; then service=runner; fi
    if [[ ${STUB_SCOPE:-} == graphql ]]; then
      scope=graphql; token=${STUB_TOKEN:-job-1}; instance=$GQL_INSTANCE
    fi
    [[ ${STUB_BAD_LABEL:-} != 1 ]] || instance=another-project
    printf '/%s|%s|%s|%s|%s|%s|%s|%s|%s\n' \
      "$service" "$instance" "$WT" "$instance" "$service" "$scope" "$token" \
      "${STUB_STATE:-running}" "${STUB_HEALTH:-healthy}" ;;
  exec)
    if [[ $* == *'SHOW GRANTS'* ]]; then
      [[ ${STUB_DB:-} != absent ]] || exit 1
      db=magento_integration_tests
      [[ ${STUB_SCOPE:-} != graphql ]] || db=magento_functional_tests
      printf "GRANT USAGE ON *.* TO \`magento\`@\`%%\`\nGRANT ALL PRIVILEGES ON \`%s\`.* TO \`magento\`@\`%%\`\n" "$db"
      [[ ${STUB_GRANT:-} != extra ]] || printf "GRANT ALL PRIVILEGES ON *.* TO \`magento\`@\`%%\`\n"
      [[ ${STUB_GRANT:-} != schema ]] || printf "GRANT ALL PRIVILEGES ON \`other\`.* TO \`magento\`@\`%%\`\n"
      [[ ${STUB_GRANT:-} != role ]] || printf "GRANT \`writer\`@\`%%\` TO \`magento\`@\`%%\`\n"
    elif [[ $* == *'SELECT COUNT(*) FROM setup_module'* ]]; then
      echo 123
    elif [[ $* == *phase.tmp* ]]; then
      [[ ${STUB_PHASE:-READY} == READY ]] || exit 1
      printf 'DIRTY\n' >"$STUB_PHASE_FILE"
    else
      [[ ${STUB_EXEC:-} != sleep ]] || sleep 10
      cat
      [[ ${STUB_EXEC:-} != fail ]]
    fi ;;
esac
STUB
  chmod +x "$STUB_BIN/docker"
}

@test "GraphQL token selects only its runner and database, marks DIRTY before SQL" {
  export STUB_SCOPE=graphql STUB_PHASE_FILE="$BATS_TEST_TMPDIR/phase"
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
  [ "$status" -eq 0 ]
  [ "$(cat "$STUB_PHASE_FILE")" = DIRTY ]
  [[ "$stderr" == *"$GQL_INSTANCE"* ]]
  [[ "$output" == 'SELECT 1' ]]
  grep -q 'def bash -c' "$DOCKER_LOG"
}

@test "GraphQL not READY refuses SQL before sending it" {
  export STUB_SCOPE=graphql STUB_PHASE=DIRTY STUB_PHASE_FILE="$BATS_TEST_TMPDIR/phase"
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
  [ "$status" -eq 78 ]
  [ ! -e "$STUB_PHASE_FILE" ]
  ! grep -q -- '--xml' "$DOCKER_LOG"
}

@test "GraphQL default identity and client failure leave DIRTY" {
  export STUB_SCOPE=graphql STUB_TOKEN=local STUB_EXEC=fail STUB_PHASE_FILE="$BATS_TEST_TMPDIR/phase"
  GQL_INSTANCE=$(source "$M2T_SCRIPTS/lib/worktree.sh"; m2t_graphql_instance_name "$WT")
  export GQL_INSTANCE
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql --scope graphql \
    'CREATE TABLE foo (id INT); BOGUS sentinel-secret'
  [ "$status" -eq 1 ]
  [ "$(cat "$STUB_PHASE_FILE")" = DIRTY ]
  [[ "$stderr" != *'sentinel-secret'* ]]
}

@test "interruption during GraphQL client leaves DIRTY" {
  export STUB_SCOPE=graphql STUB_EXEC=sleep STUB_PHASE_FILE="$BATS_TEST_TMPDIR/phase"
  run timeout --signal=TERM 1 "$M2T_BIN" --worktree "$WT" db:sql \
    --scope graphql --sandbox-id job-1 'SELECT 1'
  [ "$status" -ne 0 ]
  [ "$(cat "$STUB_PHASE_FILE")" = DIRTY ]
}

@test "mismatched instance labels fail before grant or SQL" {
  STUB_BAD_LABEL=1 run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1'
  [ "$status" -eq 69 ]
  ! grep -q 'SHOW GRANTS' "$DOCKER_LOG"
  ! grep -q -- '--xml' "$DOCKER_LOG"
}

@test "literal argument and stdin route to selected worktree without shell evaluation" {
  cd "$WT/src"
  run --separate-stderr "$M2T_BIN" db:sql 'SELECT 1'
  [ "$status" -eq 0 ]
  [ "$output" = 'SELECT 1' ]
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql -- 'SELECT "x;y";'
  [ "$status" -eq 0 ]
  [ "$output" = 'SELECT "x;y";' ]
  [[ "$stderr" == *"$INSTANCE"* ]]
  run --separate-stderr bash -c 'printf "SELECT 2;\nSELECT 3;\n" | "$1" --worktree "$2" db:sql' _ "$M2T_BIN" "$WT"
  [ "$status" -eq 0 ]
  [ "$output" = $'SELECT 2;\nSELECT 3;' ]
  ! grep -q 'SELECT' "$DOCKER_LOG"
  grep -q -- 'mariadb --skip-ssl --binary-mode -umagento --xml' "$DOCKER_LOG"
}

@test "missing, empty, conflicting, invalid sources fail before Docker" {
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql </dev/null
  [ "$status" -eq 64 ]
  run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql '' </dev/null
  [ "$status" -eq 64 ]
  run --separate-stderr bash -c 'printf "SELECT 2" | "$1" --worktree "$2" db:sql "SELECT 1"' _ "$M2T_BIN" "$WT"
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
}

@test "absence, duplicate, wrong health and unexpected grants fail closed" {
  for state in missing duplicate stopped; do
    STUB_STATE=$state run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1'
    [ "$status" -eq 69 ]
  done
  STUB_HEALTH=unhealthy run "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1'
  [ "$status" -eq 69 ]
  for grant in extra schema role; do
    STUB_GRANT=$grant run "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1'
    [ "$status" -eq 78 ]
  done
  STUB_DB=absent run "$M2T_BIN" --worktree "$WT" db:sql 'SELECT 1'
  [ "$status" -eq 69 ]
  ! grep -q 'SELECT 1' "$DOCKER_LOG"
  ! grep -Eq ' (up|reset|run) ' "$DOCKER_LOG"
}

@test "client failure retains status and does not echo SQL on stderr" {
  STUB_EXEC=fail run --separate-stderr "$M2T_BIN" --worktree "$WT" db:sql 'SELECT sentinel-secret'
  [ "$status" -eq 1 ]
  [ "$output" = 'SELECT sentinel-secret' ]
  [[ "$stderr" != *'sentinel-secret'* ]]
  [[ "$stderr" == *'prior DML/DDL effects may persist'* ]]
  ! grep -q 'sentinel-secret' "$DOCKER_LOG"
}

@test "busy selected instance returns 73 before Docker" {
  local lock
  lock="$(source "$M2T_SCRIPTS/lib/worktree.sh"; M2T_INSTANCE="$INSTANCE"; XDG_STATE_HOME="$XDG_STATE_HOME"; source "$M2T_SCRIPTS/lib/worktree.sh"; m2t_state_dir)/locks/$INSTANCE.lock"
  exec {fd}>>"$lock"
  flock -x "$fd"
  run "$M2T_BIN" --worktree "$WT" db:sql --no-wait 'SELECT 1'
  [ "$status" -eq 73 ]
  [ ! -e "$DOCKER_LOG" ]
  exec {fd}>&-
}
