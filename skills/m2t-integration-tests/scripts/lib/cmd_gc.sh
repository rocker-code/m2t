# shellcheck shell=bash
# m2t gc: remove orphaned (and, with --idle, idle) instances, then unused vendor caches.

# m2t_parse_duration <30s|15m|12h|2d>: prints seconds.
m2t_parse_duration() {
  local value=$1
  [[ $value =~ ^([0-9]+)([smhd])$ ]] \
    || m2t_die "$M2T_EX_USAGE" "invalid duration '$value' (expected e.g. 0s, 30m, 12h, 2d)"
  local n=${BASH_REMATCH[1]}
  case ${BASH_REMATCH[2]} in
    s) echo "$n" ;;
    m) echo $((n * 60)) ;;
    h) echo $((n * 3600)) ;;
    d) echo $((n * 86400)) ;;
  esac
}

# m2t_last_activity <instance>: epoch seconds of the last run, else of the newest container.
m2t_last_activity() {
  local file created
  file=$(m2t_last_run_file "$1")
  if [[ -f $file ]]; then
    stat -c %Y "$file"
    return
  fi
  created=$(docker ps -aq --filter "label=m2t.instance=$1" | xargs -r docker inspect -f '{{.Created}}' \
    | sort | tail -n1)
  if [[ -n $created ]]; then
    date -d "$created" +%s
  else
    echo 0
  fi
}

m2t_cmd_gc() {
  local idle=
  while [[ $# -gt 0 ]]; do
    case $1 in
      --idle)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--idle needs a duration"
        idle=$(m2t_parse_duration "$2") || exit
        shift
        ;;
      --idle=*) idle=$(m2t_parse_duration "${1#--idle=}") || exit ;;
      *) m2t_die "$M2T_EX_USAGE" "m2t gc: unexpected argument '$1'" ;;
    esac
    shift
  done
  m2t_require_docker

  local now instance worktree key reason fd build_fd size freed=0 instances_removed=0 vendors_removed=0
  local state_dir
  state_dir=$(m2t_state_dir)
  now=$(date +%s)
  while IFS=$'\t' read -r instance worktree key; do
    [[ -n $instance ]] || continue
    reason=
    if [[ -z $worktree || ! -d $worktree ]]; then
      reason="worktree ${worktree:-?} no longer exists"
    elif [[ -n $idle ]] && ((now - $(m2t_last_activity "$instance") >= idle)); then
      reason="no run in the last ${idle}s"
    fi
    [[ -n $reason ]] || continue
    # Hold the instance lock while removing, so that no run can start meanwhile.
    exec {fd}>>"$state_dir/locks/$instance.lock"
    if ! flock -n -x "$fd"; then
      exec {fd}>&-
      m2t_log "kept $instance: a run is in progress"
      continue
    fi
    size=$(m2t_instance_size "$instance")
    m2t_instance_remove "$instance"
    exec {fd}>&-
    freed=$((freed + size))
    instances_removed=$((instances_removed + 1))
    m2t_log "removed $instance ($reason), freed $(m2t_human_bytes "$size")"
  done < <(m2t_list_instances)

  local volume
  while read -r volume; do
    [[ -n $volume ]] || continue
    key=${volume#m2t-vendor-}
    # In use by any instance container (running or not)?
    [[ -z $(docker ps -aq --filter "volume=$volume") ]] || continue
    # Pruned only while no run uses it (use lock) and no build writes it (build lock).
    exec {fd}>>"$state_dir/locks/vendor-$key.lock"
    exec {build_fd}>>"$state_dir/locks/vendor-$key.build.lock"
    if ! flock -n -x "$fd" || ! flock -n -x "$build_fd"; then
      exec {fd}>&- {build_fd}>&-
      m2t_log "kept vendor cache $key: a build or run holds it"
      continue
    fi
    size=$(m2t_volumes_size "$volume")
    if docker volume rm "$volume" >/dev/null 2>&1; then
      freed=$((freed + size))
      vendors_removed=$((vendors_removed + 1))
      m2t_log "removed vendor cache $key (unused), freed $(m2t_human_bytes "$size")"
    fi
    exec {fd}>&- {build_fd}>&-
  done < <(docker volume ls -q --filter label=m2t.kind=vendor)

  m2t_log "gc: removed $instances_removed instance(s) and $vendors_removed vendor cache(s)," \
    "freed $(m2t_human_bytes "$freed")"
}
