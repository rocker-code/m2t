# shellcheck shell=bash
# Functional project is independent of integration, including its lock and tmpfs database.
m2t_cmd_graphql() {
  local no_wait=0 adapter=${M2T_GRAPHQL_ADAPTER:-} sandbox_id='' config='' junit='' timings='' status=0 args=() prefix i
  local prerequisites_started prerequisites_ms lock_started lock_ms
  while (($#)); do
    case $1 in
      --no-wait) no_wait=1 ;;
      --sandbox-id|--adapter|--config|--junit|--timings)
        (($# >= 2)) && [[ -n $2 ]] || m2t_die "$M2T_EX_USAGE" "$1 needs a value"
        case $1 in
          --sandbox-id) sandbox_id=$2 ;; --adapter) adapter=$2 ;; --config) config=$2 ;;
          --junit) junit=$2 ;; --timings) timings=$2 ;;
        esac
        shift ;;
      --sandbox-id=*) sandbox_id=${1#*=}; [[ -n $sandbox_id ]] || m2t_die "$M2T_EX_USAGE" '--sandbox-id needs a token' ;;
      --adapter=*) adapter=${1#*=}; [[ -n $adapter ]] || m2t_die "$M2T_EX_USAGE" '--adapter needs a value' ;;
      --config=*) config=${1#*=} ;;
      --junit=*) junit=${1#*=} ;;
      --timings=*) timings=${1#*=} ;;
      --) shift; args+=("$@"); break ;;
      *) args+=("$1") ;;
    esac
    shift
  done
  [[ $adapter == rancho ]] || m2t_die "$M2T_EX_CONFIG" "GraphQL requires explicit --adapter rancho (or M2T_GRAPHQL_ADAPTER=rancho); unsupported adapter '$adapter'"
  m2t_select_graphql_instance "$sandbox_id"
  prefix=$M2T_WORKTREE/src/
  for i in "${!args[@]}"; do
    [[ ${args[i]} != "$prefix"* ]] || args[i]=${args[i]#"$prefix"}
    case ${args[i]} in
      -c|--configuration|--configuration=*|--bootstrap|--bootstrap=*|--log-junit|--log-junit=*|--no-extensions|--list-tests*)
        m2t_die "$M2T_EX_USAGE" "GraphQL option ${args[i]} could bypass the adapter or overwrite a report; use --config/--junit instead" ;;
    esac
  done
  ((${#args[@]})) || m2t_die "$M2T_EX_USAGE" 'graphql needs at least one test path'
  [[ -z $config || $config == phpunit-rancho-graphql.xml.dist ]] \
    || m2t_die "$M2T_EX_USAGE" 'Rancho adapter supports only phpunit-rancho-graphql.xml.dist (sandbox endpoint and installation policy)'
  [[ -s $M2T_WORKTREE/docker/db/dump.sql && -s $M2T_WORKTREE/src/app/etc/env.php.template &&
     -s $M2T_WORKTREE/src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist &&
     -s $M2T_WORKTREE/src/dev/tests/api-functional/config/install-config-mysql.php.dist ]] \
    || m2t_die "$M2T_EX_CONFIG" 'Rancho adapter requires committed dump.sql, env.php.template, api-functional PHPUnit XML and install-config-mysql.php.dist'
  local input
  for input in docker/db/dump.sql src/app/etc/env.php.template src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist \
    src/dev/tests/api-functional/config/install-config-mysql.php.dist; do
    git -C "$M2T_WORKTREE" ls-files --error-unmatch -- "$input" >/dev/null 2>&1 \
      || m2t_die "$M2T_EX_CONFIG" "Rancho adapter input $input must be committed in the worktree"
    [[ ! -L $M2T_WORKTREE/$input && $(realpath -e -- "$M2T_WORKTREE/$input") == "$M2T_WORKTREE/"* ]] \
      || m2t_die "$M2T_EX_CONFIG" "Rancho adapter input $input must be a regular file inside the worktree"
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
  prerequisites_started=$(date +%s%3N)
  m2t_require_docker
  lock_started=$(date +%s%3N)
  prerequisites_ms=$((lock_started - prerequisites_started))
  # Acquire the job's lock before expensive vendor work as well as snapshot/HTTP work:
  # --no-wait must not wait for or build dependencies of an already busy job.
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait" || return $?
  lock_ms=$(($(date +%s%3N) - lock_started))
  [[ -z $junit ]] || rm -f -- "$junit"
  if [[ -n $timings ]]; then
    printf 'phase\tseconds\texit_code\n' >"$timings"
    printf 'prerequisites\t%d.%03d\t0\nlock_wait\t%d.%03d\t0\n' \
      "$((prerequisites_ms / 1000))" "$((prerequisites_ms % 1000))" \
      "$((lock_ms / 1000))" "$((lock_ms % 1000))" >>"$timings"
  fi
  m2t_timing_start
  m2t_ensure_runner_image
  m2t_timing_record image
  m2t_ensure_vendor "$M2T_WORKTREE"
  m2t_timing_record vendor
  m2t_log "GraphQL instance $M2T_INSTANCE for $M2T_WORKTREE (adapter rancho)"
  # Never let HTTP read a partially synchronized snapshot. An interrupted run has its
  # process stopped before replacing the snapshot, under the same exclusive lock.
  m2t_compose stop http >/dev/null 2>&1 || true
  [[ -z $(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" \
    --filter label=com.docker.compose.service=http) ]] \
    || m2t_die "$M2T_EX_SERVICE" 'HTTP process remained running; refusing to synchronize live Magento snapshot'
  (m2t_instance_up) || status=$?
  # On a fresh Docker host the RabbitMQ image can race while creating its Erlang cookie.
  # Give only that identified AMQP failure one scoped recovery attempt; a second
  # failure remains a service error with diagnostics, not an unbounded retry loop.
  local amqp_log=
  if ((status == M2T_EX_SERVICE)); then
    amqp_log=$(m2t_compose logs --tail 100 amqp 2>/dev/null) || true
  fi
  if ((status == M2T_EX_SERVICE)) &&
    grep -Fq 'Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces' <<<"$amqp_log"; then
    m2t_warn 'RabbitMQ first boot left an unreadable test cookie; restarting only this job AMQP once'
    if m2t_compose restart amqp >/dev/null && (m2t_instance_up); then
      status=0
    else
      status=$M2T_EX_SERVICE
    fi
  fi
  m2t_timing_record services "$status"
  if ((status == 0)); then
    [[ -z $(docker ps -q --filter "label=m2t.instance=$M2T_INSTANCE" \
      --filter label=com.docker.compose.service=http) ]] \
      || m2t_die "$M2T_EX_SERVICE" 'HTTP restarted during service readiness; refusing to synchronize live snapshot'
    if ! m2t_compose exec -T -u root runner m2t-stop >/dev/null 2>&1; then
      m2t_error 'cannot stop an interrupted GraphQL preparation/test session; refusing to synchronize live snapshot'
      status=$M2T_EX_SERVICE
    else
      m2t_compose exec -T -u root runner m2t-sync || status=$?
      m2t_timing_record snapshot "$status"
    fi
  fi
  local run=(m2t-graphql prepare)
  if ((status == 0)); then
    m2t_compose exec -T runner "${run[@]}" || status=$?
    m2t_timing_record preparation "$status"
  fi
  if ((status == 0)); then
    if ! m2t_compose --profile http up -d --wait --wait-timeout "$(m2t_startup_timeout)" http; then
      status=$M2T_EX_SERVICE
    elif ! m2t_compose exec -T runner m2t-graphql-probe; then
      status=$M2T_EX_SERVICE
    fi
    if ((status == 0)); then
      m2t_timing_record http_readiness
      run=(m2t-graphql test)
      [[ -z $config ]] || run+=(--config "$config")
      run+=(-- "${args[@]}")
      trap 'm2t_compose exec -T -u root runner m2t-stop >/dev/null 2>&1 || true; exit 130' INT TERM
      m2t_compose exec -T runner "${run[@]}" || status=$?
      trap - INT TERM
      m2t_timing_record phpunit "$status"
    fi
  fi
  if ((status != 0)); then
    m2t_warn "GraphQL phase failed (status $status); service diagnostics follow"
    m2t_compose logs --tail 80 http db search valkey amqp >&2 || true
    m2t_compose exec -T runner sh -c 'tail -n 50 /app/src/var/log/*.log 2>/dev/null' >&2 || true
  fi
  if [[ -n $junit ]]; then
    if m2t_compose exec -T runner test -f /m2t/out/junit.xml; then
      m2t_compose exec -T runner cat /m2t/out/junit.xml >"$junit" || m2t_warn "cannot export JUnit to $junit"
    else
      m2t_warn 'no JUnit produced'
    fi
  fi
  if [[ -n $timings ]]; then
    m2t_compose exec -T runner cat /m2t/out/graphql-timings.tsv >>"$timings" 2>/dev/null || true
  fi
  m2t_record_last_run
  return "$status"
}
