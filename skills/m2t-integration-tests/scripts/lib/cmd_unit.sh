# shellcheck shell=bash
# Service-free unit workspace, independent from tool/application mutable state.
m2t_unit_cleanup() {
  [[ -n ${M2T_UNIT_CONTAINER:-} ]] || return 0
  local name=$M2T_UNIT_CONTAINER
  M2T_UNIT_CONTAINER=
  m2t_stage_start 'unit cleanup'
  local status=0
  docker rm -f -v "$name" >/dev/null 2>&1 || status=$M2T_EX_CONFIG
  m2t_stage_end "$status"
  ((status == 0)) || m2t_error "could not remove unit container $name; inspect this exact invocation before retrying cleanup"
  return "$status"
}

m2t_cmd_unit() {
  local config='' junit='' paths=0 arg value status=0 launched=0
  local -a args=()
  while (($#)); do
    arg=$1; shift
    case $arg in
      --config|--junit)
        (($#)) || m2t_die "$M2T_EX_USAGE" "$arg needs a value"
        value=$1; shift
        [[ -n $value && $value != -* ]] || m2t_die "$M2T_EX_USAGE" "$arg needs a value"
        if [[ $arg == --config ]]; then config=$value; else junit=$value; fi ;;
      --config=*|--junit=*)
        value=${arg#*=}
        [[ -n $value ]] || m2t_die "$M2T_EX_USAGE" "$arg needs a value"
        if [[ $arg == --config=* ]]; then config=$value; else junit=$value; fi ;;
      -c|-c?*|--configuration|--configuration=*|--bootstrap|--bootstrap=*|--log-junit|--log-junit=*|--no-configuration|--no-logging)
        m2t_die "$M2T_EX_USAGE" "$arg conflicts with the unit configuration or private JUnit receipt" ;;
      --)
        while (($#)); do
          [[ $1 != -* ]] || m2t_die "$M2T_EX_USAGE" "unit path cannot start with -"
          args+=("$1"); ((paths+=1)); shift
        done ;;
      -*)
        args+=("$arg")
        if m2t_unit_option_takes_value "$arg"; then
          (($#)) || m2t_die "$M2T_EX_USAGE" "$arg needs a value"
          args+=("$1"); shift
        fi ;;
      *) args+=("$arg"); ((paths+=1)) ;;
    esac
  done
  ((paths)) || m2t_die "$M2T_EX_USAGE" 'm2t unit needs a Magento-relative test path'
  [[ -z $junit ]] || {
    junit=$(realpath -m -- "$junit")
    [[ -d $(dirname -- "$junit") ]] || m2t_die "$M2T_EX_USAGE" '--junit needs an existing host directory'
  }
  m2t_select_worktree required unit "$config"
  config=$M2T_UNIT_XML
  m2t_output_begin unit || m2t_die "$M2T_EX_CONFIG" 'execution log unavailable; command not started'
  m2t_output_associate "$M2T_WORKTREE"
  M2T_SCOPE=unit
  export M2T_SCOPE
  m2t_vendor_preflight
  m2t_log "unit worktree: $M2T_WORKTREE | selection: $(m2t_selection "${args[@]}")"
  m2t_require_docker
  m2t_stage_start 'runner image'
  m2t_ensure_runner_image unit
  m2t_log "runner image: $M2T_RUNNER_IMAGE ($M2T_RUNNER_IMAGE_ID)"
  m2t_stage_end
  m2t_lock_environment unit "$M2T_WORKTREE" '' 0 "$M2T_MAGENTO_ROOT" || return "$?"
  m2t_stage_start 'vendor cache'
  m2t_ensure_vendor "$M2T_WORKTREE"
  if [[ $M2T_VENDOR_CACHE_HIT == 1 ]]; then
    m2t_log "vendor cache hit: $M2T_VENDOR_KEY"
  else
    m2t_log "vendor cache built: $M2T_VENDOR_KEY"
  fi
  m2t_stage_end

  m2t_stage_start 'unit container'
  m2t_php_prepare "$M2T_WORKTREE" unit "$M2T_MAGENTO_ROOT" 10001 10001 || return "$?"
  m2t_php_clear || return "$?"
  local container=$M2T_PHP_CONTAINER
  m2t_log "unit container: $container"
  m2t_stage_end
  trap 'exit 130' INT TERM HUP
  m2t_stage_start 'unit snapshot'
  # Source exists only in this short-lived copy helper, not the persistent runner.
  docker run --rm --network none -u root -e M2T_SCOPE=unit -e M2T_MAGENTO_ROOT -e M2T_CONFIG_DIGEST -e M2T_SNAPSHOT_SKIP \
    -e M2T_SUITE_DIGEST -e M2T_UNIT_XML -v "$M2T_WORKTREE:/src:ro" -v "$M2T_PHP_VOLUME:/app" \
    --entrypoint bash "$M2T_RUNNER_IMAGE_ID" -c '
      set -e
      mkdir -p /app/src/generated /app/src/var /app/src/dev/tests/integration/tmp
      m2t-sync
      # Vendor is mounted read-only at /app/src/vendor by the persistent
      # runtime, preserving Composer project-relative autoload resolution.
    ' || status=$?
  if ((status == 0)); then
    python3 -I "$M2T_HOME/lib/dependency_store.py" verify \
      --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
      --root "$M2T_WORKTREE" --directory "$M2T_MAGENTO_ROOT" --scope unit \
      --image "$M2T_RUNNER_IMAGE_ID" --expected-key "$M2T_VENDOR_KEY" >/dev/null || status=$?
  fi
  m2t_stage_end "$status"
  if ((status == 0)); then
    m2t_stage_start 'unit runtime verification'
    m2t_php_command /app env "M2T_SUITE_RUNTIME=$M2T_SUITE_RUNTIME" m2t-verify-suite || status=$?
    m2t_stage_end "$status"
  fi
  if ((status == 0)); then
    m2t_stage_start 'unit PHPUnit'
    launched=1
    local -a command=(m2t-unit --config "$config" -- "${args[@]}")
    m2t_php_command /app "${command[@]}" || status=$?
    m2t_stage_end "$status"
  fi
  if [[ -n $junit && $launched == 1 ]]; then
    if docker exec "$container" test -s /app/unit-junit.xml; then
      local tmp
      tmp=$(mktemp "$(dirname -- "$junit")/.m2t-unit.XXXXXXXX") || m2t_die "$M2T_EX_CONFIG" 'cannot create JUnit destination'
      if docker exec "$container" cat /app/unit-junit.xml >"$tmp" && mv -f -- "$tmp" "$junit"; then
        m2t_log "JUnit report written to $junit"
      else
        rm -f -- "$tmp"
        m2t_error 'JUnit export failed'
        ((status != 0)) || status=$M2T_EX_CONFIG
      fi
    else
      m2t_warn 'PHPUnit did not produce a JUnit report'
      ((status != 0)) || status=$M2T_EX_CONFIG
    fi
  fi
  m2t_stage_start 'unit cleanup'
  local cleanup_status=0
  m2t_php_finish || cleanup_status=$?
  m2t_stage_end "$cleanup_status"
  ((status != 0 || cleanup_status == 0)) || status=$cleanup_status
  trap - INT TERM HUP
  return "$status"
}

# PHPUnit value options must never be mistaken for selection paths.
m2t_unit_option_takes_value() {
  case $1 in
    --filter|--group|--exclude-group|--covers|--uses|--test-suffix|--testsuite|--exclude-testsuite|\
    --cache-directory|--include-path|-d|--order-by|--random-order-seed|--columns|--extension|\
    --generate-baseline|--use-baseline|--log-teamcity|--log-events-text|--log-events-verbose-text|\
    --testdox-html|--testdox-text|--list-tests-xml|--coverage-clover|--coverage-cobertura|\
    --coverage-crap4j|--coverage-html|--coverage-php|--coverage-xml|--coverage-filter) return 0 ;;
  esac
  return 1
}
