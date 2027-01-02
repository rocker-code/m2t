# shellcheck shell=bash
# flock-based locks under the state directory. A lock is held through an open file
# descriptor, so the kernel releases it when the holder dies: a crash needs no cleanup.

# m2t_lock_instance <instance> <no_wait 0|1>: take the exclusive run lock for the rest of
# this process. Sets M2T_INSTANCE_LOCK_FD.
m2t_lock_instance() {
  local instance=$1 no_wait=$2
  exec {M2T_INSTANCE_LOCK_FD}>>"$(m2t_state_dir)/locks/$instance.lock"
  flock -n "$M2T_INSTANCE_LOCK_FD" && return 0
  if [[ $no_wait == 1 ]]; then
    m2t_die "$M2T_EX_BUSY" "instance $instance is busy: another run holds it (--no-wait given)"
  fi
  m2t_log "waiting for instance $instance: another run holds it"
  flock "$M2T_INSTANCE_LOCK_FD"
}

m2t_unlock_instance() {
  if [[ -n ${M2T_INSTANCE_LOCK_FD:-} ]]; then
    exec {M2T_INSTANCE_LOCK_FD}>&-
    M2T_INSTANCE_LOCK_FD=
  fi
}

# m2t_lock_is_held <lock name>: true when another process holds the lock (shared or exclusive).
m2t_lock_is_held() {
  local file fd
  local root=${XDG_STATE_HOME:-$HOME/.local/state}/m2t
  file="$root/locks/$1.lock"
  [[ ! -L $root && ! -L $root/locks && ! -L $file && -f $file ]] || return 1
  { exec {fd}<"$file"; } 2>/dev/null || return 1
  if flock -n -x "$fd"; then
    exec {fd}<&-
    return 1
  fi
  exec {fd}<&-
  return 0
}

# Versioned coordinator locks. Callers must not acquire these after dependency
# or shared-infrastructure locks. FD arrays are process-owned, never exported.
# Admission is shared for execution and exclusive/nonblocking for teardown.
m2t_unlock_environment() {
  local fd
  for fd in "${M2T_ENVIRONMENT_LOCK_FDS[@]}"; do
    exec {fd}>&-
  done
  M2T_ENVIRONMENT_LOCK_FDS=()
}

# Internal primitive: all selected workspace IDs are sorted before acquisition.
# It returns (rather than exits) so a failed multi-scope admission releases every
# earlier descriptor. No destructive callback may run until this succeeds.
m2t_lock_environment_set() {
  local worktree_id=$1 mode=$2 no_wait=$3
  shift 3
  [[ $worktree_id =~ ^[a-f0-9]{64}$ && ( $mode == execute || $mode == teardown || $mode == admission ) &&
     ( $no_wait == 0 || $no_wait == 1 ) && ( $# -gt 0 || $mode == admission ) ]] || return "$M2T_EX_CONFIG"
  local name fd state kind status
  [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} -eq 0 ]] || return "$M2T_EX_CONFIG"
  for name in "$@"; do
    [[ $name =~ ^m2t-v2-[a-f0-9]{24}$ ]] || return "$M2T_EX_CONFIG"
  done
  state=$(m2t_state_dir)
  exec {fd}>>"$state/locks/v2-admission-$worktree_id.lock"
  M2T_ENVIRONMENT_LOCK_FDS+=("$fd")
  kind=-s
  [[ $mode == execute ]] || kind=-x
  status=0
  flock -n "$kind" "$fd" || status=$?
  if ((status)); then
    if [[ $mode != execute || $no_wait == 1 ]]; then
      m2t_unlock_environment
      return "$M2T_EX_BUSY"
    fi
    m2t_log "waiting for worktree admission"
    flock "$kind" "$fd" || { status=$?; m2t_unlock_environment; return "$status"; }
  fi
  [[ $mode != admission ]] || return 0
  local names
  names=$(printf '%s\n' "$@" | LC_ALL=C sort -u)
  while IFS= read -r name; do
    exec {fd}>>"$state/locks/$name.lock"
    M2T_ENVIRONMENT_LOCK_FDS+=("$fd")
    status=0
    flock -n -x "$fd" || status=$?
    if ((status)); then
      if [[ $mode == teardown || $no_wait == 1 ]]; then
        m2t_unlock_environment
        return "$M2T_EX_BUSY"
      fi
      m2t_log "waiting for environment $name"
      flock -x "$fd" || { status=$?; m2t_unlock_environment; return "$status"; }
    fi
  done <<<"$names"
}

# Finish a destructive selection only after exclusive admission allowed a stable
# read-only catalog enumeration. Every scope is still acquired in sorted order.
m2t_lock_admitted_scopes() {
  local worktree_id=$1 fd name names state
  shift
  [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} == 1 && $# -gt 0 ]] || return "$M2T_EX_CONFIG"
  state=$(m2t_state_dir)
  fd=${M2T_ENVIRONMENT_LOCK_FDS[0]}
  [[ /proc/self/fd/$fd -ef $state/locks/v2-admission-$worktree_id.lock ]] || return "$M2T_EX_CONFIG"
  flock -n -x "$fd" || return "$M2T_EX_BUSY"
  for name in "$@"; do
    [[ $name =~ ^m2t-v2-[a-f0-9]{24}$ ]] || return "$M2T_EX_CONFIG"
  done
  names=$(printf '%s\n' "$@" | LC_ALL=C sort -u)
  while IFS= read -r name; do
    exec {fd}>>"$state/locks/$name.lock"
    M2T_ENVIRONMENT_LOCK_FDS+=("$fd")
    if ! flock -n -x "$fd"; then
      m2t_unlock_environment
      return "$M2T_EX_BUSY"
    fi
  done <<<"$names"
}

# m2t_lock_environment <scope> <canonical root> <job> <no-wait> [Composer directory]
# Identity discovery precedes locks; private ownership is created/checked only
# under admission and workspace locks. Docker preparation is a later operation.
m2t_lock_environment() {
  local scope=$1 worktree=$2 job=$3 no_wait=$4 identity worktree_id name status
  local composer_args=()
  [[ $# -lt 5 ]] || composer_args=("$5")
  identity=$(m2t_environment identity "$scope" "$worktree" "$job" "${composer_args[@]}") || return "$?"
  IFS=$'\t' read -r worktree_id name < <(
    python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["worktree_id"]+"\t"+d["name"])' <<<"$identity"
  )
  m2t_lock_environment_set "$worktree_id" execute "$no_wait" "$name" || return "$?"
  if [[ -n ${M2T_API_JOB:-} && $job == "$M2T_API_JOB" && $scope == graphql ]]; then
    local path
    path=$(m2t_state_dir)/environments-v2/$name
    [[ ! -e $path && ! -L $path ]] || return "$M2T_EX_CONFIG"
    python3 -I "$M2T_HOME/lib/runtime_environment.py" --fresh --scope graphql \
      --job "$job" --worktree "$worktree" --composer-dir "$M2T_MAGENTO_ROOT" || return "$?"
  fi
  status=0
  M2T_ENVIRONMENT=$(m2t_environment ensure "$scope" "$worktree" "$job" "${composer_args[@]}") || status=$?
  if ((status)); then
    m2t_unlock_environment
    return "$status"
  fi
  if [[ -n ${M2T_API_JOB:-} && $job == "$M2T_API_JOB" && $scope == graphql ]]; then
    # Bind cancellation recovery to this generation before provisioning any service.
    M2T_API_OWNED=$name
    (umask 077
      local binding=''
      if [[ $M2T_API_SUITE == functional ]]; then
        [[ $M2T_OUTPUT_ID =~ ^functional-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}$ ]] || exit 78
        printf -v binding ',"execution":"%s","channels":"%s_channels"' "$M2T_OUTPUT_ID" "$name"
      fi
      printf '{"environment":%s,"runtime":%s%s}\n' "$M2T_ENVIRONMENT" "$M2T_SUITE_RUNTIME" "$binding" \
        >"$M2T_OUTPUT_DIR/$M2T_API_SUITE-owner.tmp" &&
        mv -T -- "$M2T_OUTPUT_DIR/$M2T_API_SUITE-owner.tmp" "$M2T_OUTPUT_DIR/$M2T_API_SUITE-owner.json")
  fi
}

declare -a M2T_ENVIRONMENT_LOCK_FDS=()
