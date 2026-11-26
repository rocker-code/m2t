# shellcheck shell=bash
# Explicit consent, exclusive worktree admission, exact all-scope ownership.
m2t_cmd_down() (
  local scope='' job='' yes=0 dry_run=0 root selection refreshed worktree_id response plan_file fd
  local names=() legacy=() selectors=()
  while (($#)); do
    case $1 in
      --yes) yes=1 ;;
      --dry-run) dry_run=1 ;;
      --no-wait) : ;; # Teardown admission is always nonblocking.
      --scope|--sandbox-id)
        (($# >= 2)) && [[ -n $2 ]] || m2t_die "$M2T_EX_USAGE" "$1 needs a value"
        if [[ $1 == --scope ]]; then scope=$2; else job=$2; fi
        shift ;;
      --scope=*) scope=${1#*=} ;;
      --sandbox-id=*) job=${1#*=}; [[ -n $job ]] || m2t_die "$M2T_EX_USAGE" '--sandbox-id needs a token' ;;
      *) m2t_die "$M2T_EX_USAGE" "m2t down: unexpected argument '$1'" ;;
    esac
    shift
  done
  [[ -z $scope || $scope == integration || $scope == graphql ]] \
    || m2t_die "$M2T_EX_USAGE" '--scope must be integration or graphql'
  [[ -z $job || ( $scope == graphql && ${#job} -le 128 && $job =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ) ]] \
    || m2t_die "$M2T_EX_USAGE" '--sandbox-id requires GraphQL and a valid token'
  if ((dry_run == 0 && yes == 0)) && [[ ! -t 0 ]]; then
    m2t_die "$M2T_EX_USAGE" 'down requires explicit --yes without a TTY; use --dry-run to preview'
  fi
  root=$(m2t_lifecycle_root) || return "$?"
  [[ -z $scope ]] || selectors+=(--scope "$scope")
  [[ -z $job ]] || selectors+=(--job "$job")
  m2t_require_docker
  local state=${XDG_STATE_HOME:-$HOME/.local/state}/m2t
  if ((dry_run)); then
    python3 -I "$M2T_HOME/lib/lifecycle_cli.py" plan --preview \
      --state "$state" --worktree "$root" "${selectors[@]}"
    return "$?"
  fi
  selection=$(python3 -I "$M2T_HOME/lib/environment.py" list --state "$state" --worktree "$root") || return "$?"
  worktree_id=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["selected"]["worktree_id"])' <<<"$selection")
  m2t_lock_environment_set "$worktree_id" admission 1 || return "$?"
  refreshed=$(python3 -I "$M2T_HOME/lib/environment.py" list --state "$state" --worktree "$root") || return "$?"
  mapfile -t names < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print("\n".join(sorted(r["name"] for r in d["records"] if not sys.argv[1] or (r["identity"]["scope"]==sys.argv[1] and r["identity"]["job"]==sys.argv[2]))))' \
      "$scope" "$job" <<<"$refreshed"
  )
  # An empty mapfile result has no selected workspace lock to acquire.
  if [[ ${names[0]:-} ]]; then m2t_lock_admitted_scopes "$worktree_id" "${names[@]}" || return "$?"; fi
  plan_file=$M2T_TMP/lifecycle-plan.json
  python3 -I "$M2T_HOME/lib/lifecycle_cli.py" plan --state "$state" --worktree "$root" \
    --plan-file "$plan_file" "${selectors[@]}" || return "$?"
  mapfile -t legacy < <(python3 -c 'import json,sys;print("\n".join(g["project"] for g in json.load(open(sys.argv[1]))["legacy"]))' "$plan_file")
  for response in "${legacy[@]}"; do
    [[ -n $response ]] || continue
    exec {fd}>>"$state/locks/$response.lock"
    M2T_ENVIRONMENT_LOCK_FDS+=("$fd")
    flock -n -x "$fd" || return "$M2T_EX_BUSY"
  done
  if ((yes == 0)); then
    read -r -p 'Remove only the selected M2T environment resources/databases? [y/N] ' response
    [[ $response == y || $response == Y || $response == yes ]] || {
      m2t_log 'down cancelled; nothing removed'
      return 0
    }
  fi
  python3 -I "$M2T_HOME/lib/lifecycle_cli.py" remove --state "$state" --worktree "$root" \
    --plan-file "$plan_file" "${selectors[@]}"
)
