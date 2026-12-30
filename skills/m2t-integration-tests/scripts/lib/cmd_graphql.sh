# shellcheck shell=bash
# Compose cannot render until this invocation has prepared its DB env file.
# Under the scope lock, after ownership and idle checks, stop only the exact
# existing HTTP container. Never select another job via a shared DNS alias.
m2t_graphql_quiesce_http() {
  local id
  id=$(docker ps -q --no-trunc --filter "label=m2t.instance=$M2T_INSTANCE" \
    --filter "label=m2t.environment=${M2T_ENVIRONMENT_DIGEST:-}" \
    --filter "label=m2t.worktree=$M2T_WORKTREE" --filter 'label=m2t.scope=graphql' \
    --filter "label=com.docker.compose.project=$M2T_INSTANCE" \
    --filter label=com.docker.compose.service=http) || return "$M2T_EX_SERVICE"
  if [[ -n $id ]]; then
    [[ $id =~ ^[a-f0-9]{64}$ && ${M2T_ENVIRONMENT_DIGEST:-} =~ ^[a-f0-9]{64}$ ]] \
      || return "$M2T_EX_SERVICE"
    docker stop "$id" >/dev/null || return "$M2T_EX_SERVICE"
  fi
  id=$(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" \
    --filter label=com.docker.compose.service=http) || return "$M2T_EX_SERVICE"
  [[ -z $id ]] || return "$M2T_EX_SERVICE"
}

m2t_cmd_graphql() {
  local no_wait=0 sandbox_id='' config='' junit='' timings='' status=0 args=() prefix i reports_ready=0
  local prerequisites_started prerequisites_ms lock_started lock_ms failed_stage='test run' stage_status=0
  M2T_RUN_TAGS=()
  while (($#)); do
    case $1 in
      --tag) (($# >= 2)) || m2t_die "$M2T_EX_USAGE" '--tag needs key=value'; m2t_run_tag "$2"; shift ;;
      --tag=*) m2t_run_tag "${1#*=}" ;;
      --no-wait) no_wait=1 ;;
      --adapter|--adapter=*) m2t_die "$M2T_EX_USAGE" 'remove --adapter; use .m2t/config.json for GraphQL' ;;
      --sandbox-id|--config|--junit|--timings)
        (($# >= 2)) && [[ -n $2 ]] || m2t_die "$M2T_EX_USAGE" "$1 needs a value"
        case $1 in
          --sandbox-id) sandbox_id=$2 ;; --config) config=$2 ;;
          --junit) junit=$2 ;; --timings) timings=$2 ;;
        esac
        shift ;;
      --sandbox-id=*) sandbox_id=${1#*=}; [[ -n $sandbox_id ]] || m2t_die "$M2T_EX_USAGE" '--sandbox-id needs a token' ;;
      --config=) m2t_die "$M2T_EX_USAGE" '--config needs a value' ;;
      --config=*) config=${1#*=} ;;
      --junit=*) junit=${1#*=} ;;
      --timings=*) timings=${1#*=} ;;
      --) shift; args+=("$@"); break ;;
      *) args+=("$1") ;;
    esac
    shift
  done
  [[ -z ${M2T_GRAPHQL_ADAPTER:-} ]] \
    || m2t_die "$M2T_EX_CONFIG" 'unset M2T_GRAPHQL_ADAPTER; use .m2t/config.json for GraphQL'
  for i in "${!args[@]}"; do
    case ${args[i]} in
      --adapter|--adapter=*) m2t_die "$M2T_EX_USAGE" 'remove --adapter; use .m2t/config.json for GraphQL' ;;
      -c|-c?*|--configuration|--configuration=*|--no-configuration|--bootstrap|--bootstrap=*|--log-junit|--log-junit=*|--no-extensions|--list-tests*)
        m2t_die "$M2T_EX_USAGE" 'GraphQL option could bypass project settings or overwrite a report; use --config/--junit instead' ;;
    esac
  done
  ((${#args[@]})) || m2t_die "$M2T_EX_USAGE" 'graphql needs at least one test path'
  m2t_select_graphql_instance "$sandbox_id" required graphql "$config"
  config=$M2T_GRAPHQL_XML
  prefix=${M2T_MAGENTO_ROOT}/
  [[ $M2T_MAGENTO_ROOT != . ]] || prefix=''
  local input
  for input in .m2t/config.json "$M2T_GRAPHQL_DUMP" "$M2T_GRAPHQL_TEMPLATE" \
    "${prefix}dev/tests/api-functional/$config" "${prefix}dev/tests/api-functional/$M2T_GRAPHQL_INSTALL"; do
    git -C "$M2T_WORKTREE" --literal-pathspecs ls-files --error-unmatch -- "$input" >/dev/null 2>&1 \
      || m2t_die "$M2T_EX_CONFIG" "GraphQL input must be tracked: $input"
  done
  local path
  for path in junit timings; do
    local value=${!path}
    if [[ -n $value ]]; then
      value=$(realpath -m -- "$value")
      [[ -d $(dirname -- "$value") ]] || m2t_die "$M2T_EX_USAGE" "--$path needs an existing host directory"
      printf -v "$path" '%s' "$value"
    fi
  done
  [[ -z $junit || $junit != "$timings" ]] || m2t_die "$M2T_EX_USAGE" 'report paths must differ'
  M2T_COMPOSE_FILE=graphql.yaml M2T_SCOPE=graphql
  export M2T_COMPOSE_FILE M2T_SCOPE
  M2T_TIMING_FILE=$timings
  m2t_run_begin graphql "$config" '' "$junit" "$timings" "${args[@]}"
  m2t_log "GraphQL tests (config $config) | selection: $(m2t_selection "${args[@]}")"
  m2t_vendor_preflight
  prerequisites_started=$(m2t_clock_ms) || prerequisites_started=''
  m2t_require_docker
  m2t_search_service preflight || return "$?"
  lock_started=$(m2t_clock_ms) || lock_started=''
  prerequisites_ms=$(m2t_clock_seconds "$prerequisites_started" "$lock_started")
  # Acquire the job's lock before expensive vendor work as well as snapshot/HTTP work:
  # --no-wait must not wait for or build dependencies of an already busy job.
  m2t_stage_start 'instance lock'
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait" || { status=$?; m2t_stage_end "$status"; return "$status"; }
  m2t_stage_end
  local lock_finished
  lock_finished=$(m2t_clock_ms) || lock_finished=''
  lock_ms=$(m2t_clock_seconds "$lock_started" "$lock_finished")
  [[ -z $junit ]] || rm -f -- "$junit"
  if [[ -n $timings ]]; then
    printf 'phase\tseconds\texit_code\n' >"$timings"
    printf 'prerequisites\t%s\t0\nlock_wait\t%s\t0\n' \
      "$prerequisites_ms" "$lock_ms" >>"$timings"
    m2t_run_update exported timings
  fi
  if [[ -n ${M2T_RUN_TIMING_FILE:-} ]]; then
    printf 'prerequisites\t%s\t0\nlock_wait\t%s\t0\n' \
      "$prerequisites_ms" "$lock_ms" >>"$M2T_RUN_TIMING_FILE" || m2t_warn 'run timing mirror unavailable'
  fi
  m2t_timing_start
  m2t_stage_start 'runner image'
  m2t_ensure_runner_image graphql
  m2t_stage_end
  m2t_timing_record image
  m2t_select_persistent_environment graphql "$sandbox_id" "$no_wait" || return "$?"
  m2t_search_prepare || return "$?"
  m2t_graphql_idle || return "$?"
  m2t_stage_start 'vendor cache'
  m2t_ensure_vendor "$M2T_WORKTREE"
  m2t_stage_end
  m2t_timing_record vendor
  m2t_log "GraphQL instance $M2T_INSTANCE for $M2T_WORKTREE"
  # Never let HTTP read a partially synchronized snapshot. An interrupted run has its
  # process stopped before replacing the snapshot, under the same exclusive lock.
  m2t_graphql_quiesce_http \
    || m2t_die "$M2T_EX_SERVICE" 'HTTP quiescence unverified; refusing to synchronize live Magento snapshot'
  m2t_prepare_persistent_database graphql "$sandbox_id" || return "$?"
  m2t_stage_start services
  m2t_services_ready || status=$?
  m2t_stage_end "$status"
  m2t_timing_record services "$status"
  local failed_services=$status
  if ((status != 0)); then failed_stage=services; stage_status=$status; fi
  if ((status == 0)); then
    [[ -z $(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" \
      --filter label=com.docker.compose.service=http) ]] \
      || m2t_die "$M2T_EX_SERVICE" 'HTTP restarted during service readiness; refusing to synchronize live snapshot'
    m2t_stage_start 'snapshot sync'
    m2t_graphql_idle || status=$?
    if ((status == 0)); then
      m2t_compose exec -T -u root -e M2T_MAGENTO_ROOT -e M2T_CONFIG_DIGEST -e M2T_SNAPSHOT_SKIP \
        -e M2T_GRAPHQL_DUMP -e M2T_GRAPHQL_TEMPLATE -e M2T_GRAPHQL_XML -e M2T_GRAPHQL_INSTALL \
        -e M2T_SUITE_DIGEST runner m2t-sync || status=$?
      if ((status == 0)); then
        m2t_compose exec -T -e M2T_SUITE_RUNTIME runner m2t-verify-suite || status=$?
      fi
      m2t_timing_record snapshot "$status"
    fi
    m2t_stage_end "$status"
    if ((status != 0)); then failed_stage='snapshot sync'; stage_status=$status; fi
  fi
  local reset_hint
  printf -v reset_hint 'run m2t --worktree %q reset --scope graphql' "$M2T_WORKTREE"
  if [[ -n $sandbox_id ]]; then
    printf -v reset_hint '%s --sandbox-id %q' "$reset_hint" "$sandbox_id"
  fi
  local run=(m2t-graphql prepare)
  if ((status == 0)); then
    m2t_run_update snapshot
    # Invalidate old reports only after successful sync under the instance lock.
    m2t_compose exec -T runner rm -f /m2t/out/junit.xml /m2t/out/graphql-timings.tsv /m2t/out/run.tuple || status=$?
  fi
  if ((status == 0)); then
    m2t_run_reports_eligible
    reports_ready=1
    m2t_stage_start preparation
    m2t_compose exec -T -e "M2T_RUN_ID=${M2T_RUN_ID:-}" -e "M2T_GRAPHQL_RESET_HINT=$reset_hint" \
      -e M2T_GRAPHQL_XML -e M2T_GRAPHQL_INSTALL runner "${run[@]}" || status=$?
    m2t_stage_end "$status"
    m2t_timing_record preparation "$status"
    if ((status != 0)); then failed_stage=preparation; stage_status=$status; fi
  fi
  if ((status == 0)); then
    m2t_stage_start 'HTTP readiness'
    if ! m2t_compose --profile http up -d --wait --wait-timeout "$(m2t_startup_timeout)" http; then
      status=$M2T_EX_SERVICE
    elif ! m2t_compose exec -T runner m2t-graphql-probe; then
      status=$M2T_EX_SERVICE
    fi
    m2t_stage_end "$status"
    if ((status != 0)); then failed_stage='HTTP readiness'; stage_status=$status; fi
    if ((status == 0)); then
      m2t_timing_record http_readiness
      run=(m2t-graphql test)
      [[ -z $config ]] || run+=(--config "$config")
      run+=(-- "${args[@]}")
      local token marker version marker_token marker_stage marker_status rest expected_marker
      token="$(date +%s%N)-$BASHPID-$RANDOM"
      trap 'm2t_compose exec -T -u root runner m2t-stop >/dev/null 2>&1 || true; exit 130' INT TERM
      m2t_run_update running
       m2t_compose exec -T -e "M2T_RUN_ID=${M2T_RUN_ID:-}" -e "M2T_PROGRESS_TOKEN=$token" \
         -e M2T_DEFER_HYGIENE=1 -e M2T_GRAPHQL_XML -e "M2T_GRAPHQL_RESET_HINT=$reset_hint" runner "${run[@]}" || status=$?
       # Keep the scope lock and interruption trap across HTTP quiescence and
       # baseline recovery. Never restore underneath a live request process.
       local hygiene_status=0
       if ! m2t_compose stop http; then
         hygiene_status=$M2T_EX_SERVICE
       elif [[ -n $(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" \
         --filter label=com.docker.compose.service=http) ]]; then
         hygiene_status=$M2T_EX_SERVICE
       else
         m2t_compose exec -T -e M2T_HTTP_QUIESCED=1 -e "M2T_RUN_ID=${M2T_RUN_ID:-}" -e "M2T_PROGRESS_TOKEN=$token" \
           -e "M2T_GRAPHQL_RESET_HINT=$reset_hint" runner m2t-graphql hygiene "$status" || hygiene_status=$?
       fi
       if ((hygiene_status != 0)); then
         failed_stage='data hygiene'
         stage_status=$hygiene_status
         ((status != 0)) || status=$hygiene_status
       fi
      m2t_run_restore_traps
      m2t_timing_record phpunit "$status"
      if ((status != 0)); then
        marker=$(m2t_compose exec -T runner head -c 256 /m2t/out/test-failure-stage 2>/dev/null) || marker=
        IFS=$'\t' read -r version marker_token marker_stage marker_status rest <<<"$marker"
        printf -v expected_marker 'v1\t%s\t%s\t%s' "$token" "$marker_stage" "$marker_status"
        if [[ $marker == "$expected_marker" && $version == v1 && $marker_token == "$token" && -z $rest &&
              ( $marker_stage == PHPUnit || $marker_stage == 'data hygiene' ) &&
              $marker_status =~ ^[1-9][0-9]{0,2}$ ]]; then
          failed_stage=$marker_stage
          stage_status=$marker_status
        fi
      fi
    fi
  fi
  if ((status != 0)); then
    m2t_run_update phase "$failed_stage"
    if ((stage_status != 0 && stage_status != status)); then
      M2T_RUN_FAILURE_STAGE_STATUS=$stage_status
    fi
    if ((stage_status != 0 && stage_status != status)); then
      m2t_warn "GraphQL $failed_stage failed (stage status $stage_status; run status $status); service diagnostics follow"
    else
      m2t_warn "GraphQL $failed_stage failed (status $status); service diagnostics follow"
    fi
    if ((failed_services == 0)); then
      m2t_compose logs --tail 80 http search valkey amqp 2>&1 | m2t_redact >&2 || true
    fi
    m2t_compose exec -T runner sh -c 'tail -n 50 /app/src/var/log/*.log 2>/dev/null' 2>&1 | m2t_redact >&2 || true
  fi
  if [[ -n $junit && $reports_ready == 1 ]]; then
    if m2t_compose exec -T runner test -f /m2t/out/junit.xml; then
      if m2t_compose exec -T runner cat /m2t/out/junit.xml >"$junit"; then m2t_run_update exported junit
      else m2t_warn "cannot export JUnit to $junit"; fi
    else
      m2t_warn 'no JUnit produced'
    fi
  fi
  if [[ -n $timings && $reports_ready == 1 ]]; then
    m2t_compose exec -T runner cat /m2t/out/graphql-timings.tsv >>"$timings" 2>/dev/null || true
  fi
  m2t_record_last_run
  return "$status"
}
