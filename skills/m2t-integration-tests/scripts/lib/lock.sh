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
  file="$(m2t_state_dir)/locks/$1.lock"
  [[ -e $file ]] || return 1
  exec {fd}>>"$file"
  if flock -n -x "$fd"; then
    exec {fd}>&-
    return 1
  fi
  exec {fd}>&-
  return 0
}
