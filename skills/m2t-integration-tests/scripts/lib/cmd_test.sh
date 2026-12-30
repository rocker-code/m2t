# shellcheck shell=bash
# m2t test (design.md Decision 9).

m2t_cmd_test() {
  local arg
  for arg in "$@"; do
    [[ $arg != -- ]] || break
    case $arg in --manifest|--manifest=*|--resume|--resume=*) m2t_cmd_batch "$@"; return ;; esac
  done
  m2t_test_single '' '' "$@"
}

# Internal call contract: only the batch supervisor supplies a held descriptor
# and a private regular-file control channel. No public lock-bypass switch.
m2t_test_single() {
  local held_lock=$1 control=$2
  shift 2
  local no_wait=0 config='' junit='' timings='' args=() status=0 test_memory=0
  M2T_RUN_TAGS=()
  while [[ $# -gt 0 ]]; do
    case $1 in
      --tag) [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" '--tag needs key=value'; m2t_run_tag "$2"; shift ;;
      --tag=*) m2t_run_tag "${1#*=}" ;;
      --no-wait) no_wait=1 ;;
      --test-memory) test_memory=1 ;;
      --config)
        [[ $# -ge 2 && -n $2 && $2 != -* ]] || m2t_die "$M2T_EX_USAGE" "--config needs a file"
        config=$2
        shift
        ;;
      --config=) m2t_die "$M2T_EX_USAGE" "--config needs a file" ;;
      --config=*) config=${1#--config=} ;;
      -c|-c?*|--configuration|--configuration=*|--no-configuration|--bootstrap|--bootstrap=*)
        m2t_die "$M2T_EX_USAGE" 'use --config for a suite-relative PHPUnit file' ;;
      --junit)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--junit needs a host path"
        junit=$2
        shift
        ;;
      --junit=*) junit=${1#--junit=} ;;
      --timings)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--timings needs a host path"
        timings=$2
        shift
        ;;
      --timings=*) timings=${1#--timings=} ;;
      --) shift; args+=("$@"); break ;;
      *) args+=("$1") ;;
    esac
    shift
  done

  [[ ${#args[@]} -gt 0 ]] || m2t_die "$M2T_EX_USAGE" "m2t test needs at least one test path (see m2t --help)"
  local parent_digest=${M2T_CONFIG_DIGEST:-} parent_worktree=${M2T_WORKTREE:-}
  m2t_select_worktree required integration "$config"
  if [[ -n $control ]]; then
    [[ $M2T_CONFIG_DIGEST == "$parent_digest" && $M2T_WORKTREE == "$parent_worktree" &&
       $M2T_SUITE_DIGEST == "$B_CONFIG_DIGEST:$B_INSTALL_DIGEST" ]] \
      || m2t_die "$M2T_EX_CONFIG" 'batch project or suite changed before child execution'
  fi
  config=$M2T_INTEGRATION_XML
  M2T_SCOPE=integration
  export M2T_SCOPE
  if [[ -n $junit ]]; then
    junit=$(realpath -m -- "$junit")
    [[ -d $(dirname -- "$junit") ]] || m2t_die "$M2T_EX_USAGE" "--junit: directory $(dirname -- "$junit") does not exist"
  fi

  if [[ -n ${M2T_PHP_MEMORY_LIMIT:-} && ! $M2T_PHP_MEMORY_LIMIT =~ ^(-1|[1-9][0-9]*[KMG]?)$ ]]; then
    m2t_die "$M2T_EX_CONFIG" "M2T_PHP_MEMORY_LIMIT must be -1 or a size such as 4G, got '$M2T_PHP_MEMORY_LIMIT'"
  fi

  if [[ ! ${M2T_OPCACHE_CLI:-1} =~ ^[01]$ ]]; then
    m2t_die "$M2T_EX_CONFIG" "M2T_OPCACHE_CLI must be 0 or 1, got '$M2T_OPCACHE_CLI'"
  fi

  M2T_TIMING_FILE=
  if [[ -n $timings ]]; then
    timings=$(realpath -m -- "$timings")
    [[ -d $(dirname -- "$timings") && $timings != "$junit" ]] \
      || m2t_die "$M2T_EX_USAGE" "--timings needs an existing directory and a path different from --junit"
    M2T_TIMING_FILE=$timings
  fi
  local legacy_selection=$M2T_INSTANCE
  if [[ -n $held_lock && -n ${M2T_ENVIRONMENT:-} ]]; then
    # The internal batch supervisor already pinned this v2 environment. Record
    # that target even if credentials fail before the child's runtime selection;
    # restore the legacy selector for its separate migration/held-FD checks.
    M2T_INSTANCE=$(python3 -c '
import json,sys
d=json.load(sys.stdin)
assert d["identity"]["worktree"]==sys.argv[1] and d["identity"]["scope"]=="integration"
print(d["name"])
' "$M2T_WORKTREE" <<<"$M2T_ENVIRONMENT") || return "$M2T_EX_CONFIG"
  fi
  m2t_run_begin integration "$config" '' "$junit" "$timings" "${args[@]}"
  if ((test_memory)); then M2T_RUN_TEST_MEMORY_ID=$M2T_RUN_ID; fi
  m2t_log "integration tests (config $config) | selection: $(m2t_selection "${args[@]}")"
  M2T_INSTANCE=$legacy_selection
  m2t_vendor_preflight
  if [[ -n $control && -n ${M2T_RUN_ID:-} ]]; then
    (umask 077; printf '%s\n' "$M2T_RUN_ID" >"$control.tmp" && mv -- "$control.tmp" "$control")
  fi
  if [[ -n $M2T_TIMING_FILE ]]; then
    printf 'phase\tseconds\texit_code\n' >"$M2T_TIMING_FILE"
    m2t_run_update exported timings
  fi
  m2t_timing_start
  m2t_require_docker
  m2t_search_service preflight || return "$?"
  m2t_timing_record prerequisites
  m2t_stage_start 'runner image'
  m2t_ensure_runner_image integration
  m2t_stage_end
  m2t_timing_record image
  if [[ -n $held_lock ]]; then
    if [[ ! $held_lock =~ ^[0-9]+$ || ! /proc/self/fd/$held_lock -ef $(m2t_state_dir)/locks/$M2T_INSTANCE.lock ]] ||
      ! flock -n "$held_lock"; then m2t_die "$M2T_EX_BUSY" 'invalid internal batch lock'; fi
  fi
  m2t_stage_start 'environment lock'
  local M2T_SEARCH_RUN=''
  if [[ -z $control && -z $held_lock ]]; then M2T_SEARCH_RUN=${M2T_RUN_ID:-}; fi
  m2t_select_persistent_environment integration '' "$no_wait" || return "$?"
  m2t_stage_end
  m2t_timing_record lock_wait
  m2t_search_prepare || return "$?"
  m2t_application_idle integration '' || return "$?"
  m2t_stage_start 'vendor cache'
  m2t_ensure_vendor "$M2T_WORKTREE"
  m2t_stage_end
  m2t_timing_record vendor
  m2t_log "instance $M2T_INSTANCE for $M2T_WORKTREE"
  m2t_prepare_persistent_database integration '' || return "$?"
  m2t_stage_start services
  m2t_services_ready || status=$?
  m2t_stage_end "$status"
  m2t_timing_record services "$status"
  if ((status != 0)); then
    m2t_error "services phase failed (status $status)"
    return "$status"
  fi
  m2t_integration_operation idle || return "$?"

  m2t_stage_start 'snapshot sync'
  m2t_compose exec -T -u root -e M2T_MAGENTO_ROOT -e M2T_CONFIG_DIGEST -e M2T_SNAPSHOT_SKIP \
    -e M2T_SUITE_DIGEST -e M2T_INTEGRATION_XML -e M2T_INTEGRATION_INSTALL runner m2t-sync || status=$?
  if ((status == 0)); then
    m2t_compose exec -T -e M2T_SUITE_RUNTIME runner m2t-verify-suite || status=$?
  fi
  m2t_stage_end "$status"
  m2t_timing_record snapshot "$status"
  if ((status != 0)); then
    m2t_error "snapshot phase failed (status $status)"
    return "$status"
  fi
  m2t_run_update snapshot

  # /m2t/out persists across runs. Invalidate all reports before m2t-run so a
  # failed Compose exec cannot export a previous run's JUnit or timing rows.
  m2t_compose exec -T runner rm -f /m2t/out/phase /m2t/out/timings.tsv /m2t/out/junit.xml || status=$?
  if ((status != 0)); then
    m2t_error "runner phase failed (status $status)"
    return "$status"
  fi

  local run=(m2t-run) memory_env=() observe_memory=0
  if [[ -z $control && -z $held_lock ]] &&
    m2t_compose exec -T runner rm -f /m2t/out/php-memory 2>/dev/null; then
    memory_env=(-e M2T_OBSERVE_PHP_MEMORY=1)
    observe_memory=1
  fi
  if ((test_memory)); then memory_env+=(-e "M2T_TEST_MEMORY_REQUEST=$M2T_RUN_ID"); fi
  [[ -z $control ]] || run+=(--selection-receipt)
  [[ -z $config ]] || run+=(--config "$config")
  run+=(--junit --timings)
  run+=(-- "${args[@]}")
  # No TTY: Ctrl-C must reach this process, whose trap stops the run inside the instance.
  trap 'm2t_compose exec -T -u root runner m2t-stop >/dev/null 2>&1 || true; exit 130' INT TERM
  m2t_run_reports_eligible
  m2t_run_update running
  local operation_nonce operation_runtime operation_status=0 runner_status
  operation_nonce=$(m2t_integration_operation begin) || return "$?"
  [[ $operation_nonce =~ ^[a-f0-9]{64}$ ]] || return "$M2T_EX_CONFIG"
  # Read the already authorized immutable producer, never authorize twice.
  operation_runtime=$(m2t_compose ps -q runner) || return "$M2T_EX_CONFIG"
  m2t_compose exec -T -e "M2T_RUN_ID=${M2T_RUN_ID:-}" -e "M2T_DB_OPERATION=$operation_nonce" \
    -e "M2T_OPERATION_RUNTIME=$operation_runtime" -e M2T_INTEGRATION_INSTALL \
    -e "M2T_PHP_MEMORY_LIMIT=${M2T_PHP_MEMORY_LIMIT:-}" "${memory_env[@]}" runner "${run[@]}" || status=$?
  runner_status=$status
  m2t_stage_start 'ownership attestation'
  m2t_integration_operation finish --status "$status" || operation_status=$?
  m2t_stage_end "$operation_status"
  if ((operation_status != 0)); then
    m2t_warn 'integration ownership/phase finalization incomplete; original PHPUnit failure remains authoritative'
    ((status != 0)) || status=$operation_status
  fi
  m2t_run_restore_traps
  m2t_timing_record runner_wall "$status"
  if ((status != 0)); then
    local phase
    phase=$(m2t_compose exec -T runner cat /m2t/out/phase 2>/dev/null) || phase=
    [[ $phase == preparation || $phase == phpunit ]] || phase=runner
    m2t_run_update phase "$phase"
    m2t_error "$phase phase failed (status $status)"
  fi
  if [[ -z $control && -z $held_lock ]]; then
    m2t_run_integration_memory "$runner_status" "$observe_memory"
  fi
  if [[ -n $timings ]]; then
    # The runner clears this file before each timed run. Stream from tmpfs.
    if m2t_compose exec -T runner cat /m2t/out/timings.tsv >"$M2T_TMP/runner-timings.tsv"; then
      cat "$M2T_TMP/runner-timings.tsv" >>"$timings"
    else
      m2t_warn "runner timing report unavailable; host report is partial"
    fi
    m2t_log "phase timings written to $timings"
  fi

  if [[ -n $junit ]]; then
    # /m2t/out is a tmpfs, which `docker cp` cannot read: stream the report out instead.
    if m2t_compose exec -T runner test -f /m2t/out/junit.xml; then
      if m2t_compose exec -T runner cat /m2t/out/junit.xml >"$junit"; then
        m2t_run_update exported junit
        m2t_log "JUnit report written to $junit"
      else
        m2t_warn "could not write the JUnit report to $junit"
      fi
    else
      m2t_warn "PHPUnit produced no JUnit report, so $junit was not written"
    fi
  fi
  m2t_record_last_run
  return "$status"
}
