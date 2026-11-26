# shellcheck shell=bash
# m2t status: every instance, from Docker labels plus the host state directory.

# m2t_last_run <instance>: "YYYY-MM-DD HH:MM:SS" of the last run, or "never".
m2t_last_run() {
  local file
  file="${XDG_STATE_HOME:-$HOME/.local/state}/m2t/instances/$1.last-run"
  if [[ -f $file ]]; then
    date -r "$file" '+%Y-%m-%d %H:%M:%S'
  else
    echo never
  fi
}

# Aligns tab-separated columns (no dependency on column(1)); the last column is left as is.
m2t_table() {
  awk -F'\t' '
    { rows[NR] = $0; for (i = 1; i < NF; i++) if (length($i) > w[i]) w[i] = length($i) }
    END {
      for (r = 1; r <= NR; r++) {
        n = split(rows[r], f, "\t"); line = ""
        for (i = 1; i < n; i++) line = line sprintf("%-" w[i] "s  ", f[i])
        print line f[n]
      }
    }'
}

m2t_v2_diagnostics() {
  local state=${XDG_STATE_HOME:-$HOME/.local/state}/m2t args=()
  [[ -d $state/environments-v2 || -L $state/environments-v2 ||
     -d $state/shared-infrastructure-v2 || -L $state/shared-infrastructure-v2 ]] || return 0
  [[ -z ${1:-} ]] || args+=(--worktree "$1")
  python3 -I "$M2T_HOME/lib/diagnostics_v2.py" --state "$state" "${args[@]}"
}

m2t_cmd_status() {
  [[ $# -eq 0 ]] || m2t_die "$M2T_EX_USAGE" "m2t status: unexpected argument '$1'"
  m2t_require_docker
  m2t_v2_diagnostics '' || return "$?"
  local instances instance worktree key state note
  instances=$(m2t_list_instances)
  if [[ -z $instances ]]; then
    m2t_log "no instances"
    return 0
  fi
  {
    printf 'INSTANCE\tSTATE\tLAST RUN\tVENDOR KEY\tWORKTREE\n'
    while IFS=$'\t' read -r instance worktree key; do
      if m2t_lock_is_held "$instance"; then
        state=busy
      else
        state=$(m2t_instance_state "$instance")
      fi
      note=
      [[ -n $worktree && -d $worktree ]] || note=' (orphaned: worktree missing)'
      [[ $instance == m2t-v2-* ]] || note+=' (legacy)'
      printf '%s\t%s\t%s\t%s\t%s%s\n' "$instance" "$state" "$(m2t_last_run "$instance")" \
        "${key:--}" "${worktree:--}" "$note"
    done <<<"$instances"
  } | m2t_table
}
