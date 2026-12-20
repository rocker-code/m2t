# shellcheck shell=bash
# m2t reset: discard the integration database, sandbox, generated code and deployed test
# modules, so that the next run starts from a clean installation.

m2t_cmd_reset() {
  local no_wait=0 scope=integration sandbox_id=
  while [[ $# -gt 0 ]]; do
    case $1 in
      --no-wait) no_wait=1 ;;
      --scope)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--scope needs integration, graphql or vendor"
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
  [[ $scope == integration || $scope == graphql || $scope == vendor ]] \
    || m2t_die "$M2T_EX_USAGE" "--scope must be integration, graphql or vendor"
  [[ $scope == graphql || -z $sandbox_id ]] \
    || m2t_die "$M2T_EX_USAGE" "--sandbox-id requires --scope graphql"
  if [[ $scope == vendor ]]; then
    m2t_reset_vendor
    return "$?"
  fi
  m2t_select_worktree roots
  local M2T_WORKTREE_ARG=$M2T_WORKTREE reset_args=(--yes --scope "$scope")
  [[ -z $sandbox_id ]] || reset_args+=(--sandbox-id "$sandbox_id")
  ((no_wait == 0)) || reset_args+=(--no-wait)
  # Explicit scoped reset is itself the requested destructive action, but uses
  # the same exact provenance/activity/partial-failure path as confirmed down.
  m2t_cmd_down "${reset_args[@]}"
}

m2t_reset_vendor() (
  local root selected worktree_id refreshed names=()
  root=$(m2t_lifecycle_root) || return "$?"
  selected=$(python3 "$M2T_HOME/lib/environment.py" list \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --worktree "$root") || return "$?"
  worktree_id=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["selected"]["worktree_id"])' <<<"$selected")
  m2t_lock_environment_set "$worktree_id" admission 1 || return "$?"
  # Re-read only after admission is exclusive: no new scope/job can race into
  # the selection, including a job absent from the first catalog observation.
  refreshed=$(python3 "$M2T_HOME/lib/environment.py" list \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --worktree "$root") || return "$?"
  [[ $(python3 -c 'import json,sys;print(json.load(sys.stdin)["selected"]["worktree_id"])' <<<"$refreshed") == "$worktree_id" ]] \
    || return "$M2T_EX_CONFIG"
  mapfile -t names < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print("\n".join(sorted({d["selected"]["name"],*(r["name"] for r in d["records"])})))' <<<"$refreshed"
  )
  m2t_lock_admitted_scopes "$worktree_id" "${names[@]}" || return "$?"
  python3 -I "$M2T_HOME/lib/dependency_store.py" reset \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --root "$root" --scope tool >/dev/null || return "$?"
  m2t_log 'vendor reset: next dependency use requires a new installed generation; application compatibility pending; databases and shared revisions retained'
)
