# shellcheck shell=bash
# SQL never enters a command argument or persistent diagnostic. The input file is private,
# removed by the CLI EXIT trap; the client receives its bytes over docker exec -i.

m2t_cmd_db_sql() {
  local scope=integration sandbox_id='' no_wait=0 sql_arg='' has_arg=0 scope_given=0 token_given=0
  local input identity worktree_id name environment_digest status=0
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
  if [[ $scope == graphql ]]; then
    m2t_select_graphql_instance "$sandbox_id" roots
  else
    m2t_select_worktree roots
  fi
  # Identity is read-only; unlike m2t_lock_environment, this must never ensure
  # missing ownership. Keep both descriptors open through adapter accounting.
  identity=$(m2t_environment identity "$scope" "$M2T_WORKTREE" "$sandbox_id" "$M2T_MAGENTO_ROOT") || return "$?"
  IFS=$'\t' read -r worktree_id name environment_digest < <(
    python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["worktree_id"]+"\t"+d["name"]+"\t"+d["digest"])' <<<"$identity"
  )
  m2t_lock_environment_set "$worktree_id" execute "$no_wait" "$name" || return "$?"
  M2T_INSTANCE=$name
  m2t_require_docker
  m2t_log "db:sql: $scope database in $name ($M2T_WORKTREE); no SQL log retained"
  python3 -I "$M2T_HOME/lib/database_sql.py" --state "$(m2t_state_dir)" \
    --worktree "$M2T_WORKTREE" --scope "$scope" --job "$sandbox_id" \
    --composer-dir "$M2T_MAGENTO_ROOT" --environment "$environment_digest" <"$input" || status=$?
  if ((status)); then
    m2t_error "db:sql: client failed (status $status) in $M2T_INSTANCE; prior DML/DDL effects may persist; no SQL log retained"
  else
    m2t_log "db:sql: completed (status 0) in $M2T_INSTANCE; DML/DDL effects persist"
  fi
  return "$status"
}
