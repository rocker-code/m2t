# shellcheck shell=bash
# The per-worktree instance: a Compose project named after the worktree (design.md Decision 2).

readonly M2T_INSTANCE_VOLUMES=(app generated testmodules sandbox var)

# Explicit v2 infrastructure preparation; command routing migrates separately.
# Never source emitted JSON as shell code. Root credentials stay in private
# infrastructure state and are mounted only into the database service.
m2t_shared_database_prepare() {
  python3 "$M2T_HOME/lib/shared_database.py" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --compose "$M2T_HOME/compose/shared-database.yaml" \
    --image "${M2T_DB_IMAGE:-mariadb:11.4}" \
    --timeout "$(m2t_startup_timeout)"
}

# Called under scope admission, before dependencies/infrastructure locks. Never
# reinterpret a legacy tmpfs environment as durable v2 application state.
m2t_select_persistent_environment() {
  local scope=$1 job=$2 no_wait=$3 legacy=$M2T_INSTANCE status=0
  m2t_instance_exists "$legacy" || status=$?
  case $status in
    0)
      local preview args=(m2t --worktree "$M2T_WORKTREE" down --scope "$scope")
      [[ -z $job ]] || args+=(--sandbox-id "$job")
      printf -v preview '%q ' "${args[@]}"
      m2t_die "$M2T_EX_CONFIG" \
        "legacy environment $legacy remains; use a fresh selection or preview with ${preview}--dry-run before recreating the owned disposable sandbox"
      ;;
    1) ;;
    *) m2t_die "$M2T_EX_CONFIG" "cannot verify legacy environment $legacy; preserve the selection" ;;
  esac
  if ((${#M2T_ENVIRONMENT_LOCK_FDS[@]})); then
    # A grouped supervisor retains admission/scope descriptors across children.
    # Reuse only the exact inherited open files, never an ambient bypass flag.
    local expected worktree_id name admission=${M2T_ENVIRONMENT_LOCK_FDS[0]} execution=${M2T_ENVIRONMENT_LOCK_FDS[1]:-}
    expected=$(m2t_environment verify "$scope" "$M2T_WORKTREE" "$job" "$M2T_MAGENTO_ROOT") || return "$?"
    IFS=$'\t' read -r worktree_id name < <(
      python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["worktree_id"]+"\t"+d["name"])' <<<"$expected"
    )
    [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} == 2 &&
       /proc/self/fd/$admission -ef $(m2t_state_dir)/locks/v2-admission-$worktree_id.lock &&
       /proc/self/fd/$execution -ef $(m2t_state_dir)/locks/$name.lock ]] \
      || return "$M2T_EX_BUSY"
    flock -n -s "$admission" && flock -n -x "$execution" || return "$M2T_EX_BUSY"
    M2T_ENVIRONMENT=$expected
  else
    m2t_lock_environment "$scope" "$M2T_WORKTREE" "$job" "$no_wait" "$M2T_MAGENTO_ROOT" || return "$?"
  fi
  M2T_INSTANCE=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])' <<<"$M2T_ENVIRONMENT")
  M2T_ENVIRONMENT_DIGEST=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["digest"])' <<<"$M2T_ENVIRONMENT")
  export M2T_INSTANCE M2T_ENVIRONMENT_DIGEST
  if [[ $scope == integration ]]; then
    m2t_search_service invalidate || return "$?"
  fi
  [[ -z ${M2T_RUN_DIR:-} ]] || m2t_run_update runtime_selection
  m2t_sql_activity "$scope" "$job" || return "$?"
}

m2t_prepare_persistent_database() {
  local scope=$1 job=$2 infrastructure="$M2T_TMP/shared-infrastructure.json" database="$M2T_TMP/database.json"
  # Orphan Docker SQL clients can outlive a killed host and its locks. Refuse
  # before service preparation or integration-journal reconciliation.
  m2t_sql_activity "$scope" "$job" || return "$?"
  (umask 077; m2t_shared_database_prepare >"$infrastructure") || return "$?"
  if [[ $scope == integration ]]; then
    m2t_integration_operation recover || return "$?"
  fi
  (umask 077; python3 "$M2T_HOME/lib/database_provision.py" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --worktree "$M2T_WORKTREE" --scope "$scope" --job "$job" \
    --composer-dir "$M2T_MAGENTO_ROOT" --infrastructure "$infrastructure" >"$database") || return "$?"
  M2T_DB_ENV_FILE=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["runtime_env_path"])' <"$database")
  M2T_SHARED_DB_NETWORK=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["name"]+"-network")' <"$infrastructure")
  export M2T_DB_ENV_FILE M2T_SHARED_DB_NETWORK
  python3 "$M2T_HOME/lib/runtime_environment.py" --worktree "$M2T_WORKTREE" --scope "$scope" --job "$job" \
    --composer-dir "$M2T_MAGENTO_ROOT"
}

m2t_sql_activity() {
  python3 -I "$M2T_HOME/lib/database_sql.py" --check-idle \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --worktree "$M2T_WORKTREE" --scope "$1" --job "$2" \
    --composer-dir "$M2T_MAGENTO_ROOT" --environment "$M2T_ENVIRONMENT_DIGEST"
}

m2t_integration_operation() {
  local action=$1
  shift
  python3 -I "$M2T_HOME/lib/integration_operation.py" "$action" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --worktree "$M2T_WORKTREE" --infrastructure "$M2T_TMP/shared-infrastructure.json" \
    --composer-dir "$M2T_MAGENTO_ROOT" --invocation "${M2T_RUN_ID:-}" --image "$M2T_RUNNER_IMAGE_ID" "$@"
}

# Caller holds admission/scope locks. Never stop an unknown process or allow
# Compose to replace an old runner before its all-process liveness is checked.
m2t_application_idle() {
  python3 "$M2T_HOME/lib/runtime_environment.py" --idle \
    --worktree "$M2T_WORKTREE" --scope "$1" --job "$2" --composer-dir "$M2T_MAGENTO_ROOT"
}

m2t_graphql_idle() {
  m2t_application_idle graphql "${M2T_SANDBOX_ID:-}"
}

# Runs docker compose for the current instance. Stdin is closed so that no Compose prompt can
# ever block a run. Needs M2T_INSTANCE, M2T_WORKTREE,
# M2T_VENDOR_KEY, M2T_VENDOR_VOLUME and M2T_RUNNER_IMAGE.
m2t_compose() {
  local files=(-f "$M2T_HOME/compose/${M2T_COMPOSE_FILE:-instance.yaml}")
  if [[ ${M2T_API_SUITE:-} == functional ]]; then files+=(-f "$M2T_TMP/functional.yaml"); fi
  docker compose -p "$M2T_INSTANCE" "${files[@]}" "$@" </dev/null
}

# Only persistent application commands resolve search, including batch resume.
m2t_search_service() {
  local source=()
  [[ -z $M2T_SOURCE ]] || source=(--source "$M2T_SOURCE")
  (umask 077; python3 "$M2T_HOME/lib/search_service.py" "$1" --state "$(m2t_state_dir)" \
    --directory "$M2T_TMP" --skill "$M2T_HOME/.." --standalone "${M2T_SEARCH_RUN:-}" \
    "${source[@]}" <<< "${M2T_ENVIRONMENT:-}")
}

m2t_search_prepare() {
  local settings
  settings=$(m2t_search_service prepare) || return "$?"
  IFS=$'\t' read -r M2T_MINIMUM_IMAGE M2T_MINIMUM_HEAP <<<"$settings"
  export M2T_MINIMUM_IMAGE M2T_MINIMUM_HEAP
}

m2t_startup_timeout() {
  local timeout=${M2T_STARTUP_TIMEOUT:-180}
  [[ $timeout =~ ^[1-9][0-9]*$ ]] \
    || m2t_die "$M2T_EX_CONFIG" "M2T_STARTUP_TIMEOUT must be a positive number of seconds, got '$timeout'"
  printf '%s\n' "$timeout"
}

# Only the active Compose profile belongs to the readiness set. In particular, an
# intentionally stopped GraphQL HTTP container may still appear in `ps -a`.
m2t_service_states() {
  local services states
  services=$(m2t_compose config --services 2>/dev/null) || return 1
  states=$(m2t_compose ps -a --format '{{.Service}}	{{.State}}	{{.Health}}' 2>/dev/null) || return 1
  awk -F '\t' 'NR == FNR { if ($1 != "") { wanted[$1] = 1; order[++n] = $1 }; next }
    $1 in wanted || n == 0 { state[$1] = $2; health[$1] = $3; seen[$1] = 1;
      if (n == 0) raw[++r] = $0 }
    END { if (n == 0) { for (i = 1; i <= r; i++) print raw[i] }
      else for (i = 1; i <= n; i++) {
        s = order[i]; printf "%s\t%s\t%s\n", s, (s in seen ? state[s] : "missing"), health[s]
      } }' <(printf '%s\n' "$services") <(printf '%s\n' "$states")
}

# Redact config values and URL userinfo without masking the Erlang cookie path.
m2t_redact() {
  sed -E \
    -e 's@([[:alpha:]][[:alnum:].+-]*://)[^/@[:space:]]+\@@\1[REDACTED]\@@g' \
    -e "s@(^|[^[:alnum:]_./])([\"']?)(([[:alnum:]_]+_)*authorization)\\2([[:space:]]*[:=][[:space:]]*[\"']?)(Bearer|Basic)[[:space:]]+[^\"',[:space:]]+@\\1\\2\\3\\2\\5[REDACTED]@Ig" \
    -e "s@(^|[^[:alnum:]_./])([\"']?)(([[:alnum:]_]+_)*(password|passwd|pwd|secret|token|cookie|authorization|api[_-]?key))\\2([[:space:]]*[:=][[:space:]]*[\"']?)[^\"',[:space:]]+@\\1\\2\\3\\2\\6[REDACTED]@Ig"
}

# Print only services which failed or are still starting. Never read the cookie file.
m2t_service_diagnostics() {
  local states=$1 service state health id output logs
  while IFS=$'\t' read -r service state health; do
    [[ -n $service ]] || continue
    if [[ $state == running && $health != unhealthy && $health != starting ]]; then
      continue
    fi
    id=$(m2t_compose ps -a -q "$service" 2>/dev/null) || id=
    output='no healthcheck'
    if [[ -n $id ]]; then
      output=$(docker inspect --format '{{if .State.Health}}{{range .State.Health.Log}}{{.Output}}{{end}}{{else}}no healthcheck{{end}}' "$id" 2>/dev/null) || output='healthcheck unavailable'
    fi
    logs=$(m2t_compose logs --tail 40 "$service" 2>/dev/null) || logs='logs unavailable'
    {
      printf '  %s: state=%s health=%s\n' "$service" "$state" "${health:-none}"
      printf '  last healthcheck output:\n%s\n' "$output" | tail -n 12
      printf '  last 40 log lines:\n%s\n' "$logs"
    } | m2t_redact >&2
  done <<<"$states"
}

# Returns instead of exiting, allowing callers to record a failed services phase.
# Both callers hold their instance lock before invoking this helper.
m2t_services_ready() {
  local started status=0 states='' failed='' amqp_log='' cause=unknown actions=none first_err
  started=$(m2t_clock_ms) || started=''
  first_err="$M2T_TMP/readiness-first.err"
  (m2t_instance_up) 2>"$first_err" || status=$?
  if ((status == M2T_EX_SERVICE)); then
    if ! docker version --format '{{.Server.Version}}' >/dev/null 2>&1; then
      cause='Docker daemon became unreachable during readiness'
    else
      states=$(m2t_service_states) || states=
      failed=$(awk -F '\t' '$2 != "running" || $3 == "unhealthy" { print $1 }' <<<"$states")
      if [[ $failed == amqp ]]; then
        amqp_log=$(m2t_compose logs --tail 100 amqp 2>/dev/null) || amqp_log=
        if grep -Fq 'Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces' <<<"$amqp_log"; then
          cause='AMQP Erlang cookie unreadable (eacces)'
          actions='amqp restart x1'
          m2t_warn "services: $cause; restarting only AMQP of instance $M2T_INSTANCE (1/1)"
          if m2t_compose restart amqp >/dev/null 2>"$M2T_TMP/readiness-restart.err"; then
            status=0
            (m2t_instance_up) 2>"$M2T_TMP/readiness-second.err" || status=$?
          fi
          if ((status != 0)); then
            # The daemon may disappear during restart or the second readiness proof.
            # Retain the one attempted action; never turn this into another retry.
            if ! docker version --format '{{.Server.Version}}' >/dev/null 2>&1; then
              cause='Docker daemon became unreachable during readiness'
            fi
            status=$M2T_EX_SERVICE
          fi
        fi
      fi
    fi
  fi
  local finished elapsed duration='duration unavailable'
  finished=$(m2t_clock_ms) || finished=''
  if elapsed=$(m2t_clock_elapsed "$started" "$finished") && ((elapsed >= 0)); then
    duration="$(m2t_clock_seconds "$started" "$finished")s"
  fi
  if ((status != 0)); then
    { cat "$first_err"; [[ ! -f $M2T_TMP/readiness-second.err ]] || cat "$M2T_TMP/readiness-second.err";
      [[ ! -f $M2T_TMP/readiness-restart.err ]] || cat "$M2T_TMP/readiness-restart.err"; } | m2t_redact >&2
    if ((status == M2T_EX_SERVICE)); then
      if [[ $cause != 'Docker daemon became unreachable during readiness' ]]; then
        states=$(m2t_service_states) || states=
        m2t_service_diagnostics "$states"
      fi
      m2t_error "services phase failed after $duration; cause: $cause; recovery attempted: $actions"
    fi
  else
    if [[ -n ${M2T_SUITE_RUNTIME:-} ]]; then
      python3 -B "$M2T_HOME/lib/runtime_environment.py" --worktree "$M2T_WORKTREE" --scope "$M2T_SCOPE" \
        --job "${M2T_SANDBOX_ID:-}" --composer-dir "$M2T_MAGENTO_ROOT" \
        --verify-services <"$M2T_TMP/shared-infrastructure.json" || return "$?"
    fi
    if [[ -n ${M2T_MINIMUM_IMAGE:-} ]]; then
      M2T_SEARCH_EVIDENCE=$(m2t_search_service check) || return "$?"
      [[ -z ${M2T_RUN_DIR:-} ]] || m2t_run_update search
    fi
    if [[ $actions != none ]]; then
      m2t_log "services ready after recovery in $duration"
    fi
  fi
  return "$status"
}

# Creates or reuses the instance and waits for its healthchecked services.
# The callers explicitly probe the runner's PHP/helpers and quiescence.
m2t_instance_up() {
  local timeout states failed starting started=$SECONDS
  timeout=$(m2t_startup_timeout) || exit
  local services=(amqp)
  [[ ${M2T_SCOPE:-} != graphql ]] || services+=(valkey)
  if [[ -n ${M2T_MINIMUM_IMAGE:-} ]]; then
    m2t_search_service start || return "$?"
    # Never let Compose recreate an existing search container. The other
    # services retain their normal Compose refresh and AMQP recovery.
    if ! m2t_compose up -d --no-recreate --wait --wait-timeout "$timeout" search >/dev/null; then
      return "$M2T_EX_SERVICE"
    fi
  fi
  # Compose v2 can reject --wait when the selected runner has healthchecks disabled.
  # Start it before waiting for AMQP so recovery still sees the runner in the inventory.
  if m2t_compose up -d --quiet-pull runner >/dev/null 2>"$M2T_TMP/up.log"; then
    local remaining=$((timeout - (SECONDS - started)))
    if ((remaining < 1)); then
      m2t_error "instance $M2T_INSTANCE exhausted its startup timeout before service readiness"
      return "$M2T_EX_SERVICE"
    fi
    if m2t_compose up -d --wait --wait-timeout "$remaining" --quiet-pull "${services[@]}" >/dev/null 2>>"$M2T_TMP/up.log"; then
      return 0
    fi
  fi
  states=$(m2t_service_states || true)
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
  local resources
  resources=$(
    docker ps -aq --filter "label=m2t.instance=$1" &&
      docker volume ls -q --filter "label=m2t.instance=$1" &&
      docker network ls -q --filter "label=m2t.instance=$1"
  ) || return 2
  [[ -n $resources ]]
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
