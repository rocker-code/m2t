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

m2t_cmd_api() {
  M2T_API_SUITE=$1
  shift
  local example=testCreateGroupDuplicateGroupRest extension=''
  if [[ $M2T_API_SUITE == soap ]]; then
    example=testCreateGroupSoap
    extension=' PHP SOAP must be enabled; the client loads an uncached local WSDL.'
  fi
  # Each API invocation owns a fresh private execution. Shared setup and EXIT must never
  # inherit a run registry, timing destination or another command's cleanup.
  unset "${!M2T_RUN_@}" M2T_TIMING_FILE "${!M2T_OUTPUT_@}" M2T_STAGE "${!M2T_STAGE_@}"
  unset M2T_PHP_ACTIVE M2T_UNIT_CONTAINER M2T_EXEC_RECEIPT M2T_EXEC_LOCK_FD
  local target=${1:-} method='' resource='' junit='' token
  if [[ $M2T_API_SUITE == functional ]]; then
    if [[ $# == 1 && ( $target == --help || $target == -h ) ]]; then
      cat <<'HELP'
Usage: m2t [--worktree <root>] functional <target> [--junit <new-host-file>]
Run M2tStorefrontProductTest (search Joust, click the bag, see SKU 24-MB01)
or a literal app/code/<Vendor>/<Module>/Test/Mftf/Test/*Test.xml relative to
the Magento root. Use one matching ASCII name ending in Test, descriptive
annotations and unique step keys: root-relative amOnPage, click, scoped see.
No links, interpolation, helpers, hooks, credentials or endpoint overrides.
Requires Linux amd64 Docker with Compose v2, m2t init, Composer preflight,
locked MFTF and Codeception, tracked graphql install config, dump and template.
Downloads the pinned headless browser on demand. Discards the private store
and browser. Use a new JUnit file outside the worktree; m2t logs <id> --tail 30
reads private diagnostics. Follow scoped cleanup guidance on interruption.
Example:
m2t --worktree "$root" functional M2tStorefrontProductTest --junit "$reports/functional.xml"
HELP
      return
    fi
    [[ -n $target && $target != -* && ( $# == 1 || ( $# == 3 && $2 == --junit ) ) ]] ||
      m2t_die 64 'Select one Functional test. See m2t functional --help.'
    if [[ -n ${!M2T_FUNCTIONAL_@}${!MFTF_@}${!SELENIUM_@}${!WEBDRIVER_@}${!MAGENTO_ADMIN_@}${!BROWSER_@} ||
          -n ${BROWSER:-}${!CHROMEDRIVER_@}${!M2T_BROWSER_@}${!M2T_WEBDRIVER_@}${!M2T_SELENIUM_@} ||
          -n ${MAGENTO_BASE_URL:-}${CHROME_BIN:-}${HTTP_PROXY:-}${HTTPS_PROXY:-}${ALL_PROXY:-}${http_proxy:-}${https_proxy:-}${all_proxy:-} ||
          -n ${M2T_BROWSER_IMAGE:-}${M2T_MAGENTO_VERSION:-}${TESTS_WEBSERVICE_USER:-}${TESTS_WEBSERVICE_APIKEY:-} ]]; then
      m2t_die 78 'Unset Functional overrides, proxies and credentials.'
    fi
  fi
  if [[ $# == 1 && ( $target == --help || $target == -h ) ]]; then
    cat <<HELP
Usage: m2t [--worktree <root>] $M2T_API_SUITE <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
Run one native *Test.php in dev/tests/api-functional/testsuite/ or app/code/<Vendor>/<Module>/Test/Api/.
Requires m2t init, locked development tools, tracked phpunit_$M2T_API_SUITE.xml.dist,
framework/bootstrap.php and the matching graphql install config, synthetic dump and template.$extension
Select a literal method including its datasets. Grant at most one leaf ACL resource
(default: no protected access). The private store is discarded after execution.
Use a fresh JUnit path outside the worktree. Inspect private output with m2t logs <execution-id>.
Example:
m2t $M2T_API_SUITE dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter $example --resource Magento_Customer::group --junit /tmp/groups.xml
HELP
    return
  fi
  [[ -n $target && $target != -* ]] || m2t_die 64 "Select one ${M2T_API_SUITE^^} test. See m2t $M2T_API_SUITE --help."
  if [[ $M2T_API_SUITE == soap && -n ${!M2T_SOAP_@}${TESTS_WEBSERVICE_USER:-}${TESTS_WEBSERVICE_APIKEY:-} ]]; then
    m2t_die 78 'Unset SOAP overrides and credentials.'
  fi
  [[ -z ${M2T_RELEASE_PAIR_RUNNER+x}${M2T_GRAPHQL_ADAPTER:-}${M2T_REST_ADAPTER:-}${M2T_SOAP_ADAPTER:-}${TESTS_BASE_URL:-}${TESTS_WEB_API_ADAPTER:-} &&
     -z ${M2T_RUNNER_IMAGE:-}${M2T_DB_IMAGE:-}${M2T_AMQP_IMAGE:-}${M2T_VALKEY_IMAGE:-}${M2T_SEARCH_IMAGE:-} ]] \
    || m2t_die 78 "Unset runtime, adapter and endpoint overrides for ${M2T_API_SUITE^^}."
  shift
  while (($#)); do
    (($# >= 2)) && [[ -n $2 && $2 != -* ]] || m2t_die 64 "Expected an option and value. See m2t $M2T_API_SUITE --help."
    case $1 in
      --filter)
        [[ -z $method && $2 =~ ^[A-Za-z_][A-Za-z0-9_]{0,254}$ ]] || m2t_die 64 'Select one literal method.'
        method=$2 ;;
      --resource)
        [[ -z $resource && $2 =~ ^[A-Za-z][A-Za-z0-9_]+::[A-Za-z0-9_]+$ && $2 != Magento_Backend::admin && ${#2} -le 255 ]] \
          || m2t_die 64 'Select one leaf ACL resource.'
        resource=$2 ;;
      --junit) [[ -z $junit ]] || m2t_die 64 'Select one fresh JUnit file.'; junit=$2 ;;
      *) m2t_die 64 "Unsupported ${M2T_API_SUITE^^} option. See m2t $M2T_API_SUITE --help." ;;
    esac
    shift 2
  done
  token=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
  [[ $token =~ ^[a-f0-9]{32}$ ]] || return 78
  M2T_API_JOB=$M2T_API_SUITE-$token
  m2t_select_graphql_instance "$M2T_API_JOB" required "$M2T_API_SUITE" "$target"
  if [[ -n $junit ]]; then
    python3 -IB "$M2T_HOME/lib/project.py" static-export "$M2T_WORKTREE" "$junit" || return "$?"
  fi
  local prefix='' input
  [[ $M2T_MAGENTO_ROOT == . ]] || prefix=$M2T_MAGENTO_ROOT/
  local tracked=("${prefix}dev/tests/api-functional/$M2T_GRAPHQL_INSTALL")
  if [[ $M2T_API_SUITE == functional ]]; then
    tracked+=("${prefix}composer.json" "${prefix}composer.lock")
  else
    tracked+=("${prefix}dev/tests/api-functional/"{"$M2T_GRAPHQL_XML",framework/bootstrap.php})
  fi
  for input in .m2t/config.json "$M2T_GRAPHQL_DUMP" "$M2T_GRAPHQL_TEMPLATE" "${tracked[@]}"; do
    git -C "$M2T_WORKTREE" --literal-pathspecs ls-files --error-unmatch -- "$input" >/dev/null 2>&1 \
      || m2t_die 78 "Track the selected ${M2T_API_SUITE^^} configuration, bootstrap and seed inputs."
  done
  export M2T_API_TARGET=$target M2T_COMPOSE_FILE=graphql.yaml M2T_SCOPE=graphql
  m2t_output_begin "$M2T_API_SUITE" || m2t_die 78 "Cannot open private ${M2T_API_SUITE^^} log."
  M2T_STAGE_FAILED="${M2T_API_SUITE^^} setup"
  m2t_output_associate "$M2T_WORKTREE"
  [[ -f $M2T_OUTPUT_DIR/selection ]] || return 78
  (umask 077; printf '%s\n' "$M2T_API_JOB" >"$M2T_OUTPUT_DIR/job")
  trap 'exit "${M2T_API_STATUS:-130}"' INT TERM HUP
  local no_wait=1 sandbox_id=$M2T_API_JOB timings=''
  m2t_functional_execute "$M2T_API_SUITE"
}

# Keep the shared admission and exclusive job locks through preview and removal.
# A worktree-wide down would conflict with active peers. Never include legacy state.
m2t_api_dispose() {
  [[ ${#M2T_ENVIRONMENT_LOCK_FDS[@]} == 2 && $M2T_API_OWNED == "$M2T_INSTANCE" ]] || return 78
  timeout -k 5 120 python3 -I "$M2T_HOME/lib/lifecycle_cli.py" "dispose-$M2T_API_SUITE" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --worktree "$M2T_WORKTREE" \
    --scope graphql --job "$M2T_API_JOB" --execution "$M2T_OUTPUT_ID" \
    --lock-fds "${M2T_ENVIRONMENT_LOCK_FDS[@]}"
}

m2t_api_test() {
  local status=0 result evidence=0 report_status=0 report_file=native.xml
  [[ $M2T_API_SUITE != soap ]] || report_file=soap.report
  m2t_stage_start "${M2T_API_SUITE^^} execution"
  m2t_compose exec -T -e M2T_GRAPHQL_XML -e M2T_API_TARGET -e M2T_SUITE_DIGEST \
    -e "M2T_API_RESOURCE=$resource" -e "M2T_API_METHOD=$method" -e "M2T_API_JOB=$sandbox_id" \
    runner m2t-graphql test -- "$target" || status=$?
  if ((status)); then M2T_API_STATUS=$status; fi
  m2t_stage_end "$status"
  m2t_stage_start "${M2T_API_SUITE^^} evidence"
  if (umask 077; m2t_compose exec -T runner php /m2t/bin/m2t-rest.php report "$sandbox_id" "$status" \
        >"$M2T_OUTPUT_DIR/$report_file"); then
    result=$(python3 -IB "$M2T_HOME/lib/project.py" "$M2T_API_SUITE-report" "$M2T_WORKTREE" \
      "$M2T_OUTPUT_DIR" "$status" "$target" "$method" "$resource" "$junit" "$M2T_SUITE_DIGEST") || evidence=$?
    M2T_API_DETAIL=$result
    # Export runs only after the report and native verdict have been verified.
    if ((status == 1 && (evidence == 0 || evidence == 74))); then
      M2T_API_ERROR="${M2T_API_SUITE^^} assertion failed: ${method:-$target}."
    fi
    if ((evidence == 64)); then M2T_API_ERROR="No matching tests ran. Check the selected $M2T_API_SUITE target."; fi
    if ((evidence == 74)); then
      M2T_API_ERROR="${M2T_API_ERROR:+$M2T_API_ERROR }${M2T_API_SUITE^^} JUnit export failed. Use a fresh file outside the worktree."
    fi
  else
    report_status=$?
    if [[ $M2T_API_SUITE == soap ]]; then
      case $report_status in
        81) M2T_API_ERROR='SOAP WSDL unavailable. Check the sandbox service and permission.' ;;
        82) M2T_API_ERROR='SOAP transport failed. Check the sandbox endpoint.' ;;
        83) M2T_API_ERROR='SOAP authorization failed. Check the selected leaf permission and tenant.' ;;
      esac
    fi
    evidence=78
  fi
  m2t_stage_end "$evidence"
  if ((status && evidence == 78)); then M2T_STAGE_FAILED="${M2T_API_SUITE^^} execution"; fi
  ((status != 0)) || status=$evidence
  return "$status"
}

m2t_cmd_graphql() {
  local no_wait=0 sandbox_id='' config='' junit='' timings='' args=() prefix i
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
  m2t_functional_execute graphql
}

# Compose creates only the selected job's channels. Existing GraphQL projects
# retain their original mounts, HTTP router and service set.
m2t_browser_config() {
  M2T_BROWSER_IMAGE=$(python3 -I -c 'import json,sys;print(json.load(sys.stdin)["images"]["browser"]["ref"])' \
    <<<"$M2T_SUITE_RUNTIME") || return 78
  export M2T_BROWSER_IMAGE
  cat >"$M2T_TMP/functional.yaml" <<'YAML'
x-owner: &owner
  m2t.instance: ${M2T_INSTANCE:?}
  m2t.worktree: ${M2T_WORKTREE:?}
  m2t.scope: graphql
  m2t.sandbox-id: ${M2T_SANDBOX_ID:?}
  m2t.environment: ${M2T_ENVIRONMENT_DIGEST:?}
services:
  runner:
    volumes: [channels:/m2t/channels]
  http:
    command: [php, -d, opcache.enable_cli=0, -S, 'm2t.test:8080', -t, pub, /m2t/bin/m2t-functional-router.php]
  browser:
    image: ${M2T_BROWSER_IMAGE:?}
    pull_policy: never
    profiles: [browser]
    labels: *owner
    network_mode: none
    read_only: true
    init: true
    user: '10001:10001'
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
    mem_limit: 1536m
    cpus: 2
    pids_limit: 256
    shm_size: 512m
    healthcheck:
      disable: true
    volumes: [channels:/etc/chromium/policies/managed]
    tmpfs: ['/tmp:rw,uid=10001,gid=10001,mode=0700,size=256m']
    entrypoint: [sleep]
    command: [infinity]
volumes:
  channels:
    labels: *owner
YAML
}

m2t_browser_inventory() {
  timeout -k 3 40 python3 -IB "$M2T_HOME/lib/runtime_environment.py" --worktree "$M2T_WORKTREE" \
    --scope graphql --job "$M2T_API_JOB" --composer-dir "$M2T_MAGENTO_ROOT" --capture "$M2T_OUTPUT_DIR"
}

m2t_guest_command() {
  local action=$1
  shift
  timeout -k 5 240 docker exec "$runner_id" env -i PATH=/m2t/bin:/usr/local/bin:/usr/bin:/bin HOME=/tmp \
    "M2T_API_TARGET=$target" "M2T_API_JOB=$sandbox_id" "M2T_EXECUTION=$M2T_OUTPUT_ID" \
    "M2T_SUITE_DIGEST=$M2T_SUITE_DIGEST" m2t-functional "$action" "$@"
}

m2t_browser_start() {
  local file
  docker exec -u root "$runner_id" bash -ec '
    cd /m2t/channels
    test -z "$(ls -A)"
    install -d -m700 -o m2t -g m2t io
    install -m644 /m2t/bin/m2t-functional-policy.json policy.json' || return 78
  m2t_compose --profile browser up -d --no-recreate browser || return 69
  browser_id=$(m2t_browser_inventory) || return 78
  [[ $browser_id =~ ^[a-f0-9]{64}$ ]] || return 78
  for file in m2t-functional-browser.py m2t-functional.json; do
    docker exec "$runner_id" cat "/m2t/bin/$file" |
      docker exec -i "$browser_id" sh -ec 'set -C; cat >"/tmp/$1"' sh "$file" || return 69
  done
  docker exec -d "$browser_id" sh -c 'exec env -i PATH=/usr/bin:/bin HOME=/tmp python3 -I /tmp/m2t-functional-browser.py >/tmp/driver.log 2>&1' || return 69
  for file in driver store; do
    docker exec -d "$runner_id" env -i PATH=/usr/local/bin:/usr/bin:/bin php /m2t/bin/m2t-functional-bridge.php "$file" || return 69
  done
  m2t_guest_command ready || return 69
}

m2t_guest_test() {
  local status=0 result evidence=0 name=${target##*/}
  m2t_stage_start 'Functional execution'
  m2t_guest_command run || status=$?
  if ((status)); then M2T_API_STATUS=$status; fi
  m2t_stage_end "$status"
  m2t_stage_start 'Functional evidence'
  if [[ $(m2t_browser_inventory) == "$browser_id" ]] &&
    (umask 077
      m2t_guest_command report "$status" >"$M2T_OUTPUT_DIR/functional.report" &&
      timeout -k 3 10 docker exec "$browser_id" head -c 65537 /tmp/browser.jsonl >"$M2T_OUTPUT_DIR/browser.jsonl"); then
    result=$(python3 -IB "$M2T_HOME/lib/project.py" functional-report "$M2T_WORKTREE" \
      "$M2T_OUTPUT_DIR" "$status" "$target" "$junit" "$M2T_SUITE_DIGEST") || evidence=$?
    M2T_API_DETAIL=$result
    if ((status == 1 && (evidence == 0 || evidence == 74))); then
      M2T_API_ERROR="Functional assertion failed: ${name%.xml}."
    fi
    if ((evidence == 64)); then M2T_API_ERROR='No matching tests ran. Check the selected functional target.'; fi
    if ((evidence == 74)); then
      M2T_API_ERROR="${M2T_API_ERROR:+$M2T_API_ERROR }Functional JUnit export failed. Use a fresh file outside the worktree."
    fi
  else
    evidence=78
  fi
  m2t_stage_end "$evidence"
  ((status)) || status=$evidence
  return "$status"
}

m2t_functional_execute() {
  local suite=$1 status=0 reports_ready=0 probe=m2t-graphql-probe
  local prerequisites_started prerequisites_ms lock_started lock_ms failed_stage='test run' stage_status=0
  [[ $suite == graphql ]] || probe=m2t-rest-probe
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
  [[ $suite != graphql || -z $junit ]] || rm -f -- "$junit"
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
  local runner_id browser_id
  if [[ $suite == functional ]]; then
    m2t_ensure_runner_image functional
    m2t_browser_config
    probe=m2t-functional
  else
    m2t_ensure_runner_image graphql
  fi
  m2t_stage_end
  m2t_timing_record image
  m2t_select_persistent_environment graphql "$sandbox_id" "$no_wait" || return "$?"
  m2t_search_prepare || return "$?"
  m2t_graphql_idle || return "$?"
  m2t_stage_start 'vendor cache'
  m2t_ensure_vendor "$M2T_WORKTREE"
  m2t_stage_end
  m2t_timing_record vendor
  m2t_log "$suite instance $M2T_INSTANCE for $M2T_WORKTREE"
  # Never let HTTP read a partially synchronized snapshot. An interrupted run has its
  # process stopped before replacing the snapshot, under the same exclusive lock.
  if [[ $suite == graphql ]]; then
    m2t_graphql_quiesce_http \
      || m2t_die "$M2T_EX_SERVICE" 'HTTP quiescence unverified; refusing to synchronize live Magento snapshot'
  fi
  m2t_prepare_persistent_database graphql "$sandbox_id" || return "$?"
  m2t_stage_start services
  m2t_services_ready || status=$?
  if [[ $suite == functional && $status == 0 ]]; then
    runner_id=$(m2t_browser_inventory) || status=78
    [[ $runner_id =~ ^[a-f0-9]{64}$ ]] || status=78
  fi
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
        -e M2T_API_TARGET -e M2T_SUITE_DIGEST -e "M2T_FUNCTIONAL_SUITE=$suite" runner m2t-sync || status=$?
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
  if [[ $suite == functional && $status == 0 ]]; then
    m2t_stage_start 'MFTF generation'
    m2t_guest_command generate || status=78
    m2t_stage_end "$status"
    if ((status)); then
      M2T_API_ERROR='MFTF generation failed. Check the selected XML and locked tools.'
      return "$status"
    fi
  fi
  if ((status == 0)); then
    [[ $suite != graphql ]] || m2t_run_update snapshot
    # Invalidate old reports only after successful sync under the instance lock.
    m2t_compose exec -T runner rm -f /m2t/out/junit.xml /m2t/out/graphql-timings.tsv /m2t/out/run.tuple || status=$?
  fi
  if ((status == 0)) && [[ $suite == soap ]]; then
    if ! m2t_compose exec -T runner php -r 'exit(extension_loaded("soap") && class_exists("SoapClient") && class_exists("SoapServer") ? 0 : 78);'; then
      M2T_API_ERROR='SOAP extension unavailable. Check the selected runner.'
      return 78
    fi
  fi
  if ((status == 0)); then
    if [[ $suite == graphql ]]; then
      m2t_run_reports_eligible
      reports_ready=1
    fi
    m2t_stage_start preparation
    m2t_compose exec -T -e "M2T_RUN_ID=${M2T_RUN_ID:-}" -e "M2T_GRAPHQL_RESET_HINT=$reset_hint" \
      -e "M2T_FUNCTIONAL_SUITE=$suite" -e M2T_GRAPHQL_XML -e M2T_GRAPHQL_INSTALL runner "${run[@]}" || status=$?
    m2t_stage_end "$status"
    m2t_timing_record preparation "$status"
    if ((status != 0)); then failed_stage=preparation; stage_status=$status; fi
  fi
  if ((status == 0)); then
    m2t_stage_start 'HTTP readiness'
    if ! m2t_compose --profile http up -d --wait --wait-timeout "$(m2t_startup_timeout)" http; then
      status=$M2T_EX_SERVICE
    elif [[ $suite == functional ]]; then
      m2t_browser_inventory >/dev/null || return 78
      m2t_guest_command storefront || {
        status=69
        M2T_API_ERROR='Functional storefront unavailable. Check the sandbox services.'
      }
    elif ! m2t_compose exec -T runner "$probe"; then
      status=$M2T_EX_SERVICE
    fi
    m2t_stage_end "$status"
    if ((status != 0)); then failed_stage='HTTP readiness'; stage_status=$status; fi
    if [[ $suite != graphql ]]; then
      if ((status)); then return "$status"; fi
      if [[ $suite == functional ]]; then
        m2t_stage_start 'browser readiness'
        m2t_browser_start || status=$?
        m2t_stage_end "$status"
        if ((status)); then
          M2T_API_ERROR='Functional browser unavailable. Check the sandbox services.'
          return "$status"
        fi
        m2t_guest_test
        return
      fi
      m2t_api_test
      return
    fi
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
  if [[ $suite != graphql ]]; then return "$status"; fi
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
