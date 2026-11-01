# shellcheck shell=bash
# m2t reset: discard the integration database, sandbox, generated code and deployed test
# modules, so that the next run starts from a clean installation.

m2t_cmd_reset() {
  local no_wait=0 scope=integration sandbox_id=
  while [[ $# -gt 0 ]]; do
    case $1 in
      --no-wait) no_wait=1 ;;
      --scope)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--scope needs integration or graphql"
        scope=$2; shift ;;
      --scope=*) scope=${1#--scope=} ;;
      --sandbox-id)
        [[ $# -ge 2 && -n $2 ]] || m2t_die "$M2T_EX_USAGE" "--sandbox-id needs a token"
        sandbox_id=$2; shift ;;
      --sandbox-id=*)
        sandbox_id=${1#--sandbox-id=}
        [[ -n $sandbox_id ]] || m2t_die "$M2T_EX_USAGE" "--sandbox-id needs a token" ;;
      *) m2t_die "$M2T_EX_USAGE" "m2t reset: unexpected argument '$1'" ;;
    esac
    shift
  done
  [[ $scope == integration || $scope == graphql ]] \
    || m2t_die "$M2T_EX_USAGE" "--scope must be integration or graphql"
  [[ $scope == graphql || -z $sandbox_id ]] \
    || m2t_die "$M2T_EX_USAGE" "--sandbox-id requires --scope graphql"
  if [[ $scope == graphql ]]; then
    m2t_select_graphql_instance "$sandbox_id"
  else
    m2t_select_worktree
  fi
  m2t_require_docker
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait"
  if [[ $scope == graphql ]]; then
    # Functional state spans DB tmpfs, cache/search, HTTP and its filesystem. Removing the
    # selected labeled project is safer than partially wiping it; shared vendor is unlabeled.
    if m2t_instance_exists "$M2T_INSTANCE"; then
      m2t_instance_remove "$M2T_INSTANCE"
      m2t_log "reset GraphQL instance $M2T_INSTANCE: all mutable resources removed; shared vendor retained"
    else
      m2t_log "no GraphQL instance $M2T_INSTANCE; nothing to reset"
    fi
    return 0
  fi
  if ! m2t_instance_exists "$M2T_INSTANCE"; then
    m2t_log "no instance for $M2T_WORKTREE; nothing to reset"
    return 0
  fi

  local runner db
  runner=$(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" --filter label=com.docker.compose.service=runner)
  db=$(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" --filter label=com.docker.compose.service=db)
  if [[ -n $runner && -n $db ]]; then
    # Running: wipe in place, the services stay up.
    docker exec -u root "$runner" m2t-stop
    docker exec -u root "$runner" m2t-wipe
    docker exec -e MYSQL_PWD=m2t-root "$db" mariadb -uroot \
      -e 'DROP DATABASE IF EXISTS `magento_integration_tests`' \
      || m2t_die "$M2T_EX_SERVICE" "cannot drop the integration database"
    m2t_log "reset instance $M2T_INSTANCE: database, sandbox, generated code and test modules discarded"
    return 0
  fi

  # Not running: drop the containers (the database lives on their tmpfs) and the wiped volumes.
  # The next m2t test recreates them from the template.
  local ids volume
  mapfile -t ids < <(docker ps -aq --filter "label=m2t.instance=$M2T_INSTANCE")
  [[ ${#ids[@]} -eq 0 ]] || docker rm -f -v "${ids[@]}" >/dev/null
  for volume in generated testmodules sandbox; do
    docker volume rm "${M2T_INSTANCE}_$volume" >/dev/null 2>&1 || true
  done
  m2t_log "reset instance $M2T_INSTANCE: it was not running; its containers and test volumes were" \
    "removed and the next m2t test recreates them"
}
