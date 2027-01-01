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
  local config='' junit='' paths=0 arg value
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
  m2t_service_free unit "$junit" --config "$M2T_UNIT_XML" -- "${args[@]}"
}

m2t_cmd_static() {
  local suite='' target='' junit='' arg=${1:-} value
  if [[ $# == 1 && ( $arg == --help || $arg == -h ) ]]; then
    cat <<'EOF'
Usage: m2t [--worktree <root>] static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>

Check one file as added with Magento\Test\Php\LiveCodeTest::testStrictTypes only.
Requires m2t init, dev/tests/static/phpunit.xml.dist and locked development
dependencies including PHPUnit, PHPCS autoload and configured extensions.
Default: PHP Coding Standard Verification. Name one exact compatible suite.
Use a new JUnit file outside the worktree. Raw output stays in a private log.

m2t static --testsuite "PHP Coding Standard Verification" app/code/Magento/Store/Model/StoreDimensionProvider.php
EOF
    return
  fi
  while (($#)); do
    arg=$1; shift
    case $arg in
      --testsuite|--junit)
        value=${1:-}
        [[ -n $value && $value != -* ]] || m2t_die 64 "$arg needs a value"
        if [[ $arg == --testsuite && -z $suite ]]; then suite=$value
        elif [[ $arg == --junit && -z $junit ]]; then junit=$value
        else m2t_die 64 "Use $arg only once."; fi
        shift ;;
      -*) m2t_die 64 'Unsupported static option. See m2t static --help.' ;;
      *) [[ -z $target && -n $arg ]] || m2t_die 64 'Select exactly one PHP file.'
         target=$arg ;;
    esac
  done
  [[ -n $target ]] || m2t_die 64 'Select one Magento-relative PHP file.'
  suite=${suite:-PHP Coding Standard Verification}
  m2t_select_worktree required static "$suite" "$target"
  if [[ -n $junit ]]; then
    python3 -IB "$M2T_HOME/lib/project.py" static-export "$M2T_WORKTREE" "$junit" || return "$?"
  fi
  m2t_service_free static "$junit" "$suite" "$target" "$M2T_SUITE_DIGEST" </dev/null
}

# Unit and Static serialize on the same runner generation and vendor lease.
# The snapshot scope and execution receipts remain command-specific.
m2t_service_free() {
  local kind=$1 junit=$2 status=0 launched=0
  shift 2
  m2t_output_begin "$kind" || m2t_die "$M2T_EX_CONFIG" 'execution log unavailable; command not started'
  m2t_output_associate "$M2T_WORKTREE"
  [[ $kind != static || -f $M2T_OUTPUT_DIR/selection ]] || return "$M2T_EX_CONFIG"
  M2T_SCOPE=unit
  export M2T_SCOPE
  m2t_vendor_preflight
  m2t_log "$kind worktree: $M2T_WORKTREE | selection: $(m2t_selection "$@")"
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

  m2t_stage_start "$kind container"
  m2t_php_prepare "$M2T_WORKTREE" unit "$M2T_MAGENTO_ROOT" 10001 10001 || return "$?"
  m2t_php_clear || return "$?"
  local container=$M2T_PHP_CONTAINER
  m2t_log "$kind container: $container"
  m2t_stage_end
  trap 'exit 130' INT TERM HUP
  m2t_stage_start "$kind snapshot"
  # Source exists only in this short-lived copy helper, not the persistent runner.
  docker run --rm --network none -u root -e "M2T_SCOPE=$kind" -e M2T_MAGENTO_ROOT -e M2T_CONFIG_DIGEST -e M2T_SNAPSHOT_SKIP \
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
    m2t_stage_start "$kind runtime verification"
    m2t_php_command /app m2t-verify-suite || status=$?
    m2t_stage_end "$status"
  fi
  if ((status == 0)); then
    m2t_stage_start "$kind PHPUnit"
    launched=1
    m2t_php_command /app "m2t-$kind" "$@" || status=$?
    m2t_stage_end "$status"
  fi
  if [[ $kind == static && $launched == 1 && $status -le 1 ]]; then
    local evidence_status=0
    m2t_stage_start 'static evidence'
    m2t_static_evidence "$status" "$junit" "$@" || evidence_status=$?
    m2t_stage_end "$evidence_status"
    ((status != 0)) || status=$evidence_status
  elif [[ $kind == unit && -n $junit && $launched == 1 ]]; then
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
  m2t_stage_start "$kind cleanup"
  local cleanup_status=0
  m2t_php_finish || cleanup_status=$?
  m2t_stage_end "$cleanup_status"
  ((status != 0 || cleanup_status == 0)) || status=$cleanup_status
  trap - INT TERM HUP
  return "$status"
}

m2t_static_evidence() {
  local status=$1 junit=$2 suite=$3 target=$4 hashes=$5 report=$M2T_OUTPUT_DIR/static.xml
  (umask 077
    docker exec -u 10001:10001 "$M2T_PHP_CONTAINER" m2t-static --report "$M2T_PHP_TOKEN" "$status" >"$report"
  ) || return "$M2T_EX_CONFIG"
  local result rc=0
  result=$(python3 -IB "$M2T_HOME/lib/project.py" static-report "$M2T_WORKTREE" \
    "$junit" "$report" "$status" "$suite" "$target" "$hashes") || rc=$?
  if [[ $result == export_failed ]]; then
    M2T_STATIC_EXPORT_FAILED=1
  elif ((rc != 0)); then
    return "$rc"
  fi
  if ((status == 1)); then M2T_STATIC_FAILURE=$target; fi
  return "$rc"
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
