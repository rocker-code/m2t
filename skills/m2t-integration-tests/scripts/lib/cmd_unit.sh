# shellcheck shell=bash
# One disposable, service-free Magento unit invocation. No persistent run-registry kind.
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
  local config='' junit='' paths=0 arg value status=0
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
  ((paths)) || m2t_die "$M2T_EX_USAGE" 'm2t unit needs a src-relative test path'
  [[ -z $junit ]] || {
    junit=$(realpath -m -- "$junit")
    [[ -d $(dirname -- "$junit") ]] || m2t_die "$M2T_EX_USAGE" '--junit needs an existing host directory'
  }
  m2t_output_begin unit || m2t_die "$M2T_EX_CONFIG" 'execution log unavailable; command not started'
  m2t_select_worktree
  m2t_vendor_preflight
  m2t_log "unit worktree: $M2T_WORKTREE | selection: $(m2t_selection "${args[@]}")"
  m2t_require_docker
  m2t_stage_start 'runner image'
  m2t_ensure_runner_image
  m2t_log "runner image: $M2T_RUNNER_IMAGE ($M2T_RUNNER_IMAGE_ID)"
  m2t_stage_end
  m2t_stage_start 'vendor cache'
  m2t_ensure_vendor "$M2T_WORKTREE"
  if [[ $M2T_VENDOR_CACHE_HIT == 1 ]]; then
    m2t_log "vendor cache hit: $M2T_VENDOR_KEY"
  else
    m2t_log "vendor cache built: $M2T_VENDOR_KEY"
  fi
  m2t_stage_end

  # The only host bind is read-only. Docker's nested vendor mount is read-only
  # even though the anonymous /app volume is writable; no host credential path
  # or Docker socket is exposed to the final runner.
  M2T_UNIT_CONTAINER="m2t-unit-$(date +%s)-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
  m2t_log "unit container: $M2T_UNIT_CONTAINER"
  m2t_stage_start 'unit container'
  docker run -d --rm --name "$M2T_UNIT_CONTAINER" --network none \
    --label m2t.kind=unit --label "m2t.worktree=$M2T_WORKTREE" \
    --label "m2t.vendor-key=$M2T_VENDOR_KEY" \
    -e M2T_SCOPE=unit -v "$M2T_WORKTREE:/src:ro" -v /app \
    -v "$M2T_VENDOR_VOLUME:/app/src/vendor:ro" \
    "$M2T_RUNNER_IMAGE" sleep infinity >/dev/null || m2t_die "$M2T_EX_CONFIG" 'unit container could not start'
  m2t_stage_end
  trap 'exit 130' INT TERM
  m2t_stage_start 'unit snapshot'
  docker exec -u root "$M2T_UNIT_CONTAINER" m2t-sync || status=$?
  m2t_stage_end "$status"
  if ((status == 0)); then
    m2t_stage_start 'unit PHPUnit'
    local -a command=(m2t-unit)
    [[ -z $config ]] || command+=(--config "$config")
    command+=(-- "${args[@]}")
    docker exec -u m2t "$M2T_UNIT_CONTAINER" "${command[@]}" || status=$?
    m2t_stage_end "$status"
  fi
  if [[ -n $junit ]]; then
    if docker exec "$M2T_UNIT_CONTAINER" test -s /app/unit-junit.xml; then
      local tmp
      tmp=$(mktemp "$(dirname -- "$junit")/.m2t-unit.XXXXXXXX") || m2t_die "$M2T_EX_CONFIG" 'cannot create JUnit destination'
      if docker exec "$M2T_UNIT_CONTAINER" cat /app/unit-junit.xml >"$tmp" && mv -f -- "$tmp" "$junit"; then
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
  m2t_unit_cleanup || { ((status != 0)) || status=$M2T_EX_CONFIG; }
  trap - INT TERM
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
