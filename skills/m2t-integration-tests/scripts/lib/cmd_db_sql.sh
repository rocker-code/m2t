# shellcheck shell=bash
# SQL never enters a command argument or persistent diagnostic. The input file is private,
# removed by the CLI EXIT trap; the client receives its bytes over docker exec -i.

m2t_db_sql_container() {
  local service=$1 ids id record name project label_worktree label_scope label_token state health
  ids=$(docker ps -a --filter "label=m2t.instance=$M2T_INSTANCE" \
    --filter "label=com.docker.compose.service=$service" --format '{{.ID}}' 2>/dev/null) \
    || m2t_die "$M2T_EX_SERVICE" "db:sql: cannot inspect $service in $M2T_INSTANCE"
  [[ $ids != *$'\n'* && -n $ids ]] \
    || m2t_die "$M2T_EX_SERVICE" "db:sql: missing or ambiguous $service in $M2T_INSTANCE"
  id=$ids
  record=$(docker inspect --format '{{.Name}}{{printf "|"}}{{index .Config.Labels "m2t.instance"}}{{printf "|"}}{{index .Config.Labels "m2t.worktree"}}{{printf "|"}}{{index .Config.Labels "com.docker.compose.project"}}{{printf "|"}}{{index .Config.Labels "com.docker.compose.service"}}{{printf "|"}}{{index .Config.Labels "m2t.scope"}}{{printf "|"}}{{index .Config.Labels "m2t.sandbox-id"}}{{printf "|"}}{{.State.Status}}{{printf "|"}}{{if .State.Health}}{{.State.Health.Status}}{{else}}missing{{end}}' "$id" 2>/dev/null) \
    || m2t_die "$M2T_EX_SERVICE" "db:sql: cannot verify $service in $M2T_INSTANCE"
  local instance service_label
  IFS='|' read -r name instance label_worktree project service_label label_scope label_token state health <<<"$record"
  [[ $name == /* && $instance == "$M2T_INSTANCE" && $label_worktree == "$M2T_WORKTREE" &&
     $project == "$M2T_INSTANCE" && $service_label == "$service" &&
     $state == running && $health == healthy ]] \
    || m2t_die "$M2T_EX_SERVICE" "db:sql: $service identity or health mismatch in $M2T_INSTANCE"
  if [[ $M2T_DB_SQL_SCOPE == graphql ]]; then
    [[ $label_scope == graphql && $label_token == "${M2T_SANDBOX_ID:-local}" ]] \
      || m2t_die "$M2T_EX_SERVICE" "db:sql: $service functional identity mismatch in $M2T_INSTANCE"
  else
    [[ $label_scope == '<no value>' || -z $label_scope ]] \
      || m2t_die "$M2T_EX_SERVICE" "db:sql: $service integration identity mismatch in $M2T_INSTANCE"
  fi
  printf '%s\n' "$id"
}

m2t_db_sql_grants() {
  local id=$1 db=$2 grants line count=0 valid=1
  grants=$(docker exec -e MYSQL_PWD=magento "$id" mariadb --skip-ssl -umagento \
    --batch --skip-column-names "$db" -e 'SHOW GRANTS FOR CURRENT_USER()' 2>/dev/null) \
    || m2t_die "$M2T_EX_SERVICE" "db:sql: selected database is unavailable in $M2T_INSTANCE"
  # An allowlist, not a denylist: roles, table grants, global privileges and
  # grant options all fail closed. The account is provisioned by M2T itself.
  while IFS= read -r line; do
    if [[ $line =~ ^GRANT\ USAGE\ ON\ \*\.\*\ TO\  ]]; then
      [[ $line != *' WITH GRANT OPTION'* ]] || { valid=0; break; }
    elif [[ $line == "GRANT ALL PRIVILEGES ON \`$db\`.* TO "* &&
            $line != *' WITH GRANT OPTION'* ]]; then
      count=$((count + 1))
    else
      valid=0; break
    fi
  done <<<"$grants"
  if ((valid == 0 || count != 1)); then
    m2t_die "$M2T_EX_CONFIG" "db:sql: unexpected effective grants in $M2T_INSTANCE; refusing SQL"
  fi
}

m2t_db_sql_dirty_graphql() {
  local runner=$1
  # Fixed script, no caller SQL. Operates on the same state volume used by
  # m2t-graphql and refuses to overwrite an unverifiable baseline.
  docker exec "$runner" bash -c '
    set -e
    cd /m2t/state
    test "$(cat phase 2>/dev/null)" = READY
    test -s inputs && test -s baseline.sql && test -s baseline.sha256 && test -s search.sha256
    sha256sum -c baseline.sha256 >/dev/null 2>&1
    grep -Eq "^[a-f0-9]{64}$" search.sha256
    printf "DIRTY\n" >phase.tmp
    mv -f phase.tmp phase
  ' >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" "db:sql: functional baseline is not READY or cannot be invalidated in $M2T_INSTANCE"
}

m2t_cmd_db_sql() {
  local scope=integration sandbox_id='' no_wait=0 sql_arg='' has_arg=0 scope_given=0 token_given=0
  local input db id runner='' status=0
  while (($#)); do
    case $1 in
      --scope|--sandbox-id)
        (($# >= 2)) && [[ -n $2 ]] || m2t_die "$M2T_EX_USAGE" "db:sql: $1 needs a value"
        if [[ $1 == --scope ]]; then
          ((scope_given == 0)) || m2t_die "$M2T_EX_USAGE" "db:sql: duplicate --scope"
          scope=$2; scope_given=1
        else
          ((token_given == 0)) || m2t_die "$M2T_EX_USAGE" "db:sql: duplicate --sandbox-id"
          sandbox_id=$2; token_given=1
        fi
        shift 2 ;;
      --scope=*)
        ((scope_given == 0)) || m2t_die "$M2T_EX_USAGE" "db:sql: duplicate --scope"
        scope=${1#*=}; scope_given=1; shift ;;
      --sandbox-id=*)
        ((token_given == 0)) || m2t_die "$M2T_EX_USAGE" "db:sql: duplicate --sandbox-id"
        sandbox_id=${1#*=}; token_given=1; shift ;;
      --no-wait) no_wait=1; shift ;;
      --) shift; break ;;
      -*) m2t_die "$M2T_EX_USAGE" "db:sql: unsupported option" ;;
      *) break ;;
    esac
  done
  [[ $scope == integration || $scope == graphql ]] \
    || m2t_die "$M2T_EX_USAGE" "db:sql: --scope must be integration or graphql"
  [[ $token_given == 0 || -n $sandbox_id ]] \
    || m2t_die "$M2T_EX_USAGE" "db:sql: --sandbox-id needs a token"
  [[ $scope == graphql || -z $sandbox_id ]] \
    || m2t_die "$M2T_EX_USAGE" "db:sql: --sandbox-id requires --scope graphql"
  (($# <= 1)) || m2t_die "$M2T_EX_USAGE" "db:sql: supply exactly one SQL argument or stdin"
  if (($#)); then sql_arg=$1; has_arg=1; fi
  [[ $has_arg == 0 || -n $sql_arg ]] \
    || m2t_die "$M2T_EX_USAGE" "db:sql: empty SQL"
  [[ $has_arg == 1 || ! -t 0 ]] \
    || m2t_die "$M2T_EX_USAGE" "db:sql: supply one SQL argument or non-interactive stdin"
  input="$M2T_TMP/sql"
  (umask 077; if ((has_arg)); then
    if [[ ! -t 0 ]]; then
      cat >"$M2T_TMP/stdin"
      [[ ! -s $M2T_TMP/stdin ]] || exit "$M2T_EX_USAGE"
    fi
    printf '%s' "$sql_arg" >"$input"
  else cat >"$input"; fi) \
    || m2t_die "$M2T_EX_USAGE" "db:sql: SQL argument conflicts with stdin"
  [[ -s $input ]] || m2t_die "$M2T_EX_USAGE" "db:sql: SQL input is empty"
  M2T_DB_SQL_SCOPE=$scope
  if [[ $scope == graphql ]]; then
    m2t_select_graphql_instance "$sandbox_id"
    db=magento_functional_tests
  else
    m2t_select_worktree
    db=magento_integration_tests
  fi
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait"
  m2t_require_docker
  id=$(m2t_db_sql_container db)
  if [[ $scope == graphql ]]; then runner=$(m2t_db_sql_container runner); fi
  m2t_db_sql_grants "$id" "$db"
  if [[ $scope == graphql ]]; then
    local installed
    installed=$(docker exec -e MYSQL_PWD=magento "$id" mariadb --skip-ssl -umagento \
      --batch --skip-column-names "$db" \
      -e 'SELECT COUNT(*) FROM setup_module' 2>/dev/null) \
      || m2t_die "$M2T_EX_CONFIG" "db:sql: functional installation is unavailable in $M2T_INSTANCE"
    [[ $installed =~ ^[1-9][0-9]*$ ]] \
      || m2t_die "$M2T_EX_CONFIG" "db:sql: functional installation is not valid in $M2T_INSTANCE"
    m2t_db_sql_dirty_graphql "$runner"
  fi
  m2t_log "db:sql: $scope database in $M2T_INSTANCE ($M2T_WORKTREE); no SQL log retained"
  # Piped SQL must not invoke client-side \! (shell) or \. (source).
  # MariaDB 11.4 binary mode disables those in non-interactive input while
  # retaining DELIMITER and \C for scripts that need them.
  docker exec -i -e MYSQL_PWD=magento "$id" mariadb --skip-ssl --binary-mode -umagento \
    --xml --default-character-set=utf8mb4 "$db" <"$input" 2>/dev/null || status=$?
  if ((status)); then
    m2t_error "db:sql: client failed (status $status) in $M2T_INSTANCE; prior DML/DDL effects may persist; no SQL log retained"
  else
    m2t_log "db:sql: completed (status 0) in $M2T_INSTANCE; DML/DDL effects persist"
  fi
  return "$status"
}
