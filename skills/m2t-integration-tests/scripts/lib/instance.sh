# shellcheck shell=bash
# The per-worktree instance: a Compose project named after the worktree (design.md Decision 2).

readonly M2T_INSTANCE_VOLUMES=(app generated testmodules sandbox var)

# Runs docker compose for the current instance. Stdin is closed so that no Compose prompt can
# ever block a run. Needs M2T_INSTANCE, M2T_WORKTREE,
# M2T_VENDOR_KEY, M2T_VENDOR_VOLUME and M2T_RUNNER_IMAGE.
m2t_compose() {
  docker compose -p "$M2T_INSTANCE" -f "$M2T_HOME/compose/${M2T_COMPOSE_FILE:-instance.yaml}" "$@" </dev/null
}

m2t_startup_timeout() {
  local timeout=${M2T_STARTUP_TIMEOUT:-180}
  [[ $timeout =~ ^[1-9][0-9]*$ ]] \
    || m2t_die "$M2T_EX_CONFIG" "M2T_STARTUP_TIMEOUT must be a positive number of seconds, got '$timeout'"
  printf '%s\n' "$timeout"
}

# Creates the instance or reuses it (Compose leaves unchanged running services alone), and
# waits until every service is healthy. Exits 69 naming the services that are not.
m2t_instance_up() {
  local timeout states failed starting
  timeout=$(m2t_startup_timeout) || exit
  if m2t_compose up -d --wait --wait-timeout "$timeout" --quiet-pull >/dev/null 2>"$M2T_TMP/up.log"; then
    return 0
  fi
  states=$(m2t_compose ps -a --format '{{.Service}}	{{.State}}	{{.Health}}' 2>/dev/null || true)
  failed=$(awk -F'\t' '$2 != "running" || $3 == "unhealthy" { printf "%s%s (%s%s)", sep, $1, $2, ($3 == "" ? "" : ", " $3); sep = ", " }' <<<"$states")
  starting=$(awk -F'\t' '$2 == "running" && $3 == "starting" { printf "%s%s", sep, $1; sep = ", " }' <<<"$states")
  sed 's/^/  /' "$M2T_TMP/up.log" >&2
  m2t_die "$M2T_EX_SERVICE" "instance $M2T_INSTANCE did not become healthy within ${timeout}s;" \
    "failed: ${failed:-none}${starting:+; still starting: $starting}" \
    "(see 'docker compose -p $M2T_INSTANCE logs <service>')"
}

m2t_last_run_file() { printf '%s/instances/%s.last-run\n' "$(m2t_state_dir)" "$1"; }

m2t_record_last_run() {
  printf '%s\n' "$M2T_WORKTREE" >"$(m2t_last_run_file "$M2T_INSTANCE")"
}

# Prints "<instance>\t<worktree>\t<vendor key>" for every instance that still has a container,
# network or volume, from Docker labels only. Only the runner container carries the vendor key.
m2t_list_instances() {
  {
    docker ps -a --filter label=m2t.instance \
      --format '{{.Label "m2t.instance"}}	{{.Label "m2t.worktree"}}	{{.Label "m2t.vendor-key"}}'
    docker volume ls --filter label=m2t.instance \
      --format '{{.Label "m2t.instance"}}	{{.Label "m2t.worktree"}}	{{.Label "m2t.vendor-key"}}'
    docker network ls --filter label=m2t.instance \
      --format '{{.Label "m2t.instance"}}	{{.Label "m2t.worktree"}}	{{.Label "m2t.vendor-key"}}'
  } | awk -F'\t' '
    $1 == "" { next }
    !($1 in worktree) { order[++n] = $1; worktree[$1] = $2 }
    $3 != "" { key[$1] = $3 }
    END { for (i = 1; i <= n; i++) printf "%s\t%s\t%s\n", order[i], worktree[order[i]], key[order[i]] }'
}

m2t_instance_exists() {
  [[ -n $(docker ps -aq --filter "label=m2t.instance=$1") ||
    -n $(docker volume ls -q --filter "label=m2t.instance=$1") ||
    -n $(docker network ls -q --filter "label=m2t.instance=$1") ]]
}

# m2t_instance_state <instance>: running when every container runs, stopped otherwise.
m2t_instance_state() {
  local states
  states=$(docker ps -a --filter "label=m2t.instance=$1" --format '{{.State}}')
  if [[ -n $states ]] && ! grep -qv '^running$' <<<"$states"; then
    echo running
  else
    echo stopped
  fi
}

# m2t_instance_size <instance>: bytes held by the instance's volumes.
m2t_instance_size() {
  local volumes
  mapfile -t volumes < <(docker volume ls -q --filter "label=m2t.instance=$1")
  m2t_volumes_size "${volumes[@]}"
}

# m2t_volumes_size <volume>...: total bytes, measured in a throwaway container.
m2t_volumes_size() {
  [[ $# -gt 0 ]] || {
    echo 0
    return
  }
  local args=() i=0 volume
  for volume in "$@"; do
    args+=(-v "$volume:/v/$i:ro")
    i=$((i + 1))
  done
  docker run --rm --network none "${args[@]}" alpine:3 du -sb /v 2>/dev/null | cut -f1 || echo 0
}

# m2t_instance_remove <instance>: containers, network and every per-instance volume, found by
# label. The vendor cache carries no m2t.instance label, so it is never matched.
m2t_instance_remove() {
  local instance=$1 ids
  mapfile -t ids < <(docker ps -aq --filter "label=m2t.instance=$instance")
  [[ ${#ids[@]} -eq 0 ]] || docker rm -f -v "${ids[@]}" >/dev/null
  mapfile -t ids < <(docker network ls -q --filter "label=m2t.instance=$instance")
  [[ ${#ids[@]} -eq 0 ]] || docker network rm "${ids[@]}" >/dev/null
  mapfile -t ids < <(docker volume ls -q --filter "label=m2t.instance=$instance")
  [[ ${#ids[@]} -eq 0 ]] || docker volume rm "${ids[@]}" >/dev/null
  rm -f "$(m2t_last_run_file "$instance")"
}

m2t_human_bytes() {
  numfmt --to=iec --suffix=B "${1:-0}" 2>/dev/null || printf '%sB\n' "${1:-0}"
}
