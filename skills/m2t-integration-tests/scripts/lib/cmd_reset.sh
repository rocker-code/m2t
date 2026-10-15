# shellcheck shell=bash
# m2t reset: discard the integration database, sandbox, generated code and deployed test
# modules, so that the next run starts from a clean installation.

m2t_cmd_reset() {
  local no_wait=0
  while [[ $# -gt 0 ]]; do
    case $1 in
      --no-wait) no_wait=1 ;;
      *) m2t_die "$M2T_EX_USAGE" "m2t reset: unexpected argument '$1'" ;;
    esac
    shift
  done
  m2t_select_worktree
  m2t_require_docker
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait"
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
