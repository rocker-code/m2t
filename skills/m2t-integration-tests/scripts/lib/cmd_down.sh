# shellcheck shell=bash
# m2t down: remove this worktree's instance, its network and every per-instance volume.

m2t_cmd_down() {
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
      *) m2t_die "$M2T_EX_USAGE" "m2t down: unexpected argument '$1'" ;;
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
  if ! m2t_instance_exists "$M2T_INSTANCE"; then
    rm -f "$(m2t_last_run_file "$M2T_INSTANCE")"
    m2t_log "no instance for $M2T_WORKTREE; nothing to remove"
    return 0
  fi
  m2t_instance_remove "$M2T_INSTANCE"
  m2t_log "removed instance $M2T_INSTANCE (containers, network and volumes)"
}
