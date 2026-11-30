#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt
}

fake_adapter() {
  mkdir -p "$M2T_WORKTREE_ARG/docker/db" "$M2T_WORKTREE_ARG/src/app/etc" \
    "$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config"
  for file in docker/db/dump.sql src/app/etc/env.php.template \
    src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist \
    src/dev/tests/api-functional/config/install-config-mysql.php.dist; do
    echo x >"$M2T_WORKTREE_ARG/$file"
  done
  git() { return 0; }
  docker() {
    case "$*" in
      'version --format '*) printf '27\n' ;;
      'inspect --format '*) printf 'password=health-secret\n' ;;
    esac
  }
  M2T_TMP=$BATS_TEST_TMPDIR
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  # Application-stage fixtures substitute infrastructure explicitly. Separate
  # routing and live fixtures exercise real admission, catalog and credentials.
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
  m2t_graphql_idle() { :; }
  m2t_sql_activity() { :; }
  m2t_record_last_run() { :; }
}

@test "unknown GraphQL runner activity refuses before vendor-dependent Compose replacement" {
  fake_adapter
  m2t_graphql_idle() { return 73; }
  m2t_ensure_vendor() { touch "$BATS_TEST_TMPDIR/vendor-or-replacement"; }
  m2t_compose() { touch "$BATS_TEST_TMPDIR/compose-mutation"; }
  run m2t_cmd_graphql --adapter rancho Test.php
  [ "$status" = 73 ]
  [ ! -e "$BATS_TEST_TMPDIR/vendor-or-replacement" ]
  [ ! -e "$BATS_TEST_TMPDIR/compose-mutation" ]
}

@test "GraphQL search refusal preserves HTTP and database before any service mutation" {
  fake_adapter
  m2t_search_prepare() { return 78; }
  m2t_prepare_persistent_database() { touch "$BATS_TEST_TMPDIR/database-mutation"; }
  m2t_compose() { touch "$BATS_TEST_TMPDIR/compose-mutation"; }
  run m2t_cmd_graphql --adapter rancho --sandbox-id selected Test.php
  [ "$status" = 78 ]
  [ ! -e "$BATS_TEST_TMPDIR/database-mutation" ]
  [ ! -e "$BATS_TEST_TMPDIR/compose-mutation" ]
}

@test "GraphQL runner becoming nonquiet during service readiness refuses snapshot mutation" {
  fake_adapter
  m2t_graphql_idle() { [[ ! -e "$BATS_TEST_TMPDIR/detached" ]] || return 73; }
  m2t_services_ready() { touch "$BATS_TEST_TMPDIR/detached"; }
  m2t_compose() {
    [[ $* != *m2t-sync* ]] || touch "$BATS_TEST_TMPDIR/unsafe-sync"
    return 0
  }
  run m2t_cmd_graphql --adapter rancho Test.php
  [ "$status" = 73 ]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe-sync" ]
}

finalized_graphql() {
  local status=0
  m2t_cmd_graphql "$@" || status=$?
  m2t_run_finalize "$status" || return $?
  return "$status"
}

@test "GraphQL holds its instance lock before stopping HTTP and synchronizing source" {
  fake_adapter
  m2t_lock_instance() { printf 'lock\n' >>"$BATS_TEST_TMPDIR/events"; }
  m2t_graphql_idle() { printf 'quiet\n' >>"$BATS_TEST_TMPDIR/events"; }
  m2t_instance_up() { printf 'services\n' >>"$BATS_TEST_TMPDIR/events"; }
  m2t_compose() {
    case "$*" in
      'stop http') printf 'stop\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-stop') printf 'stop-session\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-sync') printf 'sync\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-graphql prepare') printf 'prepare\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-graphql-probe') printf 'probe\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-graphql test '*) printf 'test\n' >>"$BATS_TEST_TMPDIR/events" ;;
      *'m2t-graphql hygiene '*) printf 'hygiene\n' >>"$BATS_TEST_TMPDIR/events" ;;
    esac
  }
  m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$(cat "$BATS_TEST_TMPDIR/events")" = $'lock\nquiet\nstop\nservices\nquiet\nsync\nprepare\nprobe\ntest\nstop\nhygiene' ]
}

@test "GraphQL refuses baseline recovery if HTTP remains live and retains PHPUnit failure" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-graphql test '*)
        touch "$BATS_TEST_TMPDIR/after-test"
        return "${test_status:-0}" ;;
      *'m2t-graphql hygiene '*)
        touch "$BATS_TEST_TMPDIR/unsafe-recovery" ;;
    esac
  }
  docker() {
    if [[ $* == 'ps -q '* && -e $BATS_TEST_TMPDIR/after-test ]]; then
      printf 'still-live-http\n'
    fi
  }
  run m2t_cmd_graphql --adapter rancho Test.php
  [ "$status" = 69 ]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe-recovery" ]
  rm "$BATS_TEST_TMPDIR/after-test"
  test_status=1
  run m2t_cmd_graphql --adapter rancho Test.php
  [ "$status" = 1 ]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe-recovery" ]
}

@test "GraphQL inline clocks preserve leading zeros phase order and matching mirrors" {
  fake_adapter
  m2t_run_begin() { M2T_RUN_TIMING_FILE=$BATS_TEST_TMPDIR/mirror.tsv; printf 'phase\tseconds\texit_code\n' >"$M2T_RUN_TIMING_FILE"; }
  m2t_run_update() { :; }
  m2t_lock_instance() { :; }
  m2t_ensure_runner_image() { exit 78; }
  clock_sequence 1794168367070000000 1794168367426000000 1794168367426000000 1794168367426000000 1794168367427000000
  run m2t_cmd_graphql --adapter rancho --timings "$BATS_TEST_TMPDIR/explicit.tsv" Test.php
  [ "$status" = 78 ]
  printf 'phase\tseconds\texit_code\nprerequisites\t0.356\t0\nlock_wait\t0.001\t0\n' >"$BATS_TEST_TMPDIR/expected"
  cmp "$BATS_TEST_TMPDIR/explicit.tsv" "$BATS_TEST_TMPDIR/expected"
  cmp "$BATS_TEST_TMPDIR/explicit.tsv" "$BATS_TEST_TMPDIR/mirror.tsv"
}

@test "GraphQL inline malformed clock evidence is invalid without changing preparation status" {
  fake_adapter
  m2t_run_begin() { :; }
  m2t_lock_instance() { :; }
  m2t_ensure_runner_image() { exit 78; }
  clock_sequence FAIL 1794168367426000000 1794168367426000000 1794168367426000000 secret-clock-output
  run --separate-stderr m2t_cmd_graphql --adapter rancho --timings "$BATS_TEST_TMPDIR/invalid.tsv" Test.php
  [ "$status" = 78 ]
  grep -q $'^prerequisites\tinvalid\t0$' "$BATS_TEST_TMPDIR/invalid.tsv"
  grep -q $'^lock_wait\tinvalid\t0$' "$BATS_TEST_TMPDIR/invalid.tsv"
  [[ $stderr == *'clock measurement unavailable'* && $stderr != *secret-clock-output* ]]
}

@test "GraphQL never starts HTTP or PHPUnit after a failed snapshot" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-sync') return 78 ;;
      *'up -d --wait'*|*'m2t-graphql prepare'*|*'m2t-graphql test '*)
        printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe" ;;
    esac
  }
  run m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 78 ]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
}

@test "GraphQL refuses snapshot sync when previous runner liveness cannot be verified" {
  fake_adapter
  m2t_graphql_idle() { m2t_error 'runner liveness unverifiable'; return 73; }
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-stop') return 69 ;;
      *'m2t-sync'|*'m2t-graphql prepare'*|*'m2t-graphql test '*)
        printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe" ;;
    esac
  }
  run --separate-stderr m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 73 ]
  [[ $stderr != *'runner liveness unverifiable'* ]]
  grep -q 'runner liveness unverifiable' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
}

@test "a busy GraphQL job with --no-wait does not prepare vendor or start services" {
  fake_adapter
  printf 'active junit\n' >"$BATS_TEST_TMPDIR/junit.xml"
  printf 'active timings\n' >"$BATS_TEST_TMPDIR/phases.tsv"
  m2t_lock_instance() { return 73; }
  m2t_ensure_runner_image() { printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe"; }
  m2t_ensure_vendor() { printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe"; }
  m2t_instance_up() { printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe"; }
  run m2t_cmd_graphql --adapter rancho --no-wait --junit "$BATS_TEST_TMPDIR/junit.xml" \
    --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Rancho/Test.php
  [ "$status" -eq 73 ]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
  [ "$(cat "$BATS_TEST_TMPDIR/junit.xml")" = 'active junit' ]
  [ "$(cat "$BATS_TEST_TMPDIR/phases.tsv")" = 'active timings' ]
}

@test "a first-boot RabbitMQ cookie failure gets exactly one scoped service restart" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() {
    printf 'attempt\n' >>"$BATS_TEST_TMPDIR/up-attempts"
    if [ "$(wc -l <"$BATS_TEST_TMPDIR/up-attempts")" -eq 1 ]; then return 69; fi
  }
  m2t_compose() {
    case "$*" in
      'config --services') printf 'runner\ndb\nsearch\namqp\n' ;;
      'ps -a --format '*) printf 'runner\trunning\thealthy\ndb\trunning\thealthy\nsearch\trunning\tstarting\namqp\texited\tunhealthy\nhttp\texited\n' ;;
      'ps -a -q amqp') printf 'amqp-container\n' ;;
      'logs --tail 100 amqp') echo 'Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces' ;;
      'restart amqp') printf 'restart\n' >>"$BATS_TEST_TMPDIR/restarts" ;;
    esac
  }
  [ "$(m2t_service_states | cut -f1 | tr '\n' ' ')" = 'runner db search amqp ' ]
  m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$(wc -l <"$BATS_TEST_TMPDIR/up-attempts")" -eq 2 ]
  [ "$(cat "$BATS_TEST_TMPDIR/restarts")" = restart ]
}

@test "an unrelated service failure never triggers a blind restart" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() { printf 'attempt\n' >>"$BATS_TEST_TMPDIR/up-attempts"; return 69; }
  m2t_compose() {
    case "$*" in
      'config --services') printf 'runner\ndb\nsearch\namqp\n' ;;
      'ps -a --format '*) printf 'runner\trunning\thealthy\ndb\trunning\tunhealthy\nsearch\trunning\thealthy\namqp\trunning\thealthy\nhttp\texited\n' ;;
      'ps -a -q db') printf 'db-container\n' ;;
      'logs --tail 100 amqp') echo 'unrelated error' ;;
      'logs --tail 40 db') echo 'token: log-secret' ;;
      'logs --tail 80 http db search valkey amqp') printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe" ;;
      'restart amqp') printf 'unexpected\n' >>"$BATS_TEST_TMPDIR/unsafe" ;;
    esac
  }
  run --separate-stderr m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 69 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/up-attempts")" -eq 1 ]
  [[ $stderr != *'db: state=running health=unhealthy'* ]]
  grep -q 'db: state=running health=unhealthy' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [[ $stderr != *'health-secret'* && $stderr != *'log-secret'* ]]
  [ ! -e "$BATS_TEST_TMPDIR/unsafe" ]
}

@test "GraphQL requires an explicit supported adapter before Docker" {
  run --separate-stderr m2t_cmd_graphql app/code/Rancho/Test.php
  [ "$status" -eq 78 ]
  [[ $stderr == *"--adapter rancho"* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "GraphQL refuses missing committed preparation inputs" {
  run --separate-stderr m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 78 ]
  [[ $stderr == *"requires committed"* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "GraphQL rejects a symlinked adapter dump before using Docker" {
  fake_adapter
  mv "$M2T_WORKTREE_ARG/docker/db/dump.sql" "$BATS_TEST_TMPDIR/outside.sql"
  ln -s "$BATS_TEST_TMPDIR/outside.sql" "$M2T_WORKTREE_ARG/docker/db/dump.sql"
  run --separate-stderr m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 78 ]
  [[ $stderr == *'regular file inside the worktree'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "GraphQL refuses an alternate PHPUnit XML that could bypass the sandbox endpoint" {
  mkdir -p "$M2T_WORKTREE_ARG/docker/db" "$M2T_WORKTREE_ARG/src/app/etc" \
    "$M2T_WORKTREE_ARG/src/dev/tests/api-functional"
  echo x >"$M2T_WORKTREE_ARG/docker/db/dump.sql"
  echo x >"$M2T_WORKTREE_ARG/src/app/etc/env.php.template"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist"
  mkdir -p "$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config/install-config-mysql.php.dist"
  run --separate-stderr m2t_cmd_graphql --adapter rancho --config other.xml app/code/Rancho/Test.php
  [ "$status" -eq 64 ]
  [[ $stderr == *"only phpunit-rancho-graphql.xml.dist"* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "GraphQL rejects empty job identity and unsafe PHPUnit overrides" {
  run --separate-stderr m2t_cmd_graphql --adapter rancho --sandbox-id= app/code/Rancho/Test.php
  [ "$status" -eq 64 ]
  [[ $stderr == *"--sandbox-id needs a token"* ]]
  run --separate-stderr m2t_cmd_graphql --adapter rancho --bootstrap=/tmp/other.php app/code/Rancho/Test.php
  [ "$status" -eq 64 ]
  [[ $stderr == *"could bypass the adapter"* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "a failing functional PHPUnit preserves status and exports reports before cleanup" {
  m2t_graphql_idle() { :; }
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
  mkdir -p "$M2T_WORKTREE_ARG/docker/db" "$M2T_WORKTREE_ARG/src/app/etc" \
    "$M2T_WORKTREE_ARG/src/dev/tests/api-functional"
  echo x >"$M2T_WORKTREE_ARG/docker/db/dump.sql"
  echo x >"$M2T_WORKTREE_ARG/src/app/etc/env.php.template"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist"
  mkdir -p "$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config/install-config-mysql.php.dist"
  git() { return 0; }
  docker() { :; }
  M2T_TMP=$BATS_TEST_TMPDIR
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-graphql test '*) return 1 ;;
      *'cat /m2t/out/junit.xml') echo '<testsuites tests="1" failures="1"/>' ;;
      *'cat /m2t/out/graphql-timings.tsv') printf 'phpunit_process\t0.010\t1\n' ;;
    esac
  }
  run m2t_cmd_graphql --adapter rancho --junit "$BATS_TEST_TMPDIR/junit.xml" \
    --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Rancho/Test.php
  [ "$status" -eq 1 ]
  grep -q 'tests="1"' "$BATS_TEST_TMPDIR/junit.xml"
  grep -q $'^phpunit_process\t0.010\t1$' "$BATS_TEST_TMPDIR/phases.tsv"
}

@test "a preparation failure remains distinct from PHPUnit with partial timings" {
  m2t_graphql_idle() { :; }
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
  mkdir -p "$M2T_WORKTREE_ARG/docker/db" "$M2T_WORKTREE_ARG/src/app/etc" \
    "$M2T_WORKTREE_ARG/src/dev/tests/api-functional"
  echo x >"$M2T_WORKTREE_ARG/docker/db/dump.sql"
  echo x >"$M2T_WORKTREE_ARG/src/app/etc/env.php.template"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist"
  mkdir -p "$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config"
  echo x >"$M2T_WORKTREE_ARG/src/dev/tests/api-functional/config/install-config-mysql.php.dist"
  git() { return 0; }
  docker() { :; }
  M2T_TMP=$BATS_TEST_TMPDIR
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_record_last_run() { :; }
  m2t_compose() {
    case "$*" in
      *'m2t-graphql prepare'*) return 69 ;;
      *'test -f /m2t/out/junit.xml'*) return 1 ;;
    esac
  }
  run m2t_cmd_graphql --adapter rancho --junit "$BATS_TEST_TMPDIR/junit.xml" \
    --timings "$BATS_TEST_TMPDIR/phases.tsv" app/code/Rancho/Test.php
  [ "$status" -eq 69 ]
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  grep -q $'^preparation\t[0-9.]*\t69$' "$BATS_TEST_TMPDIR/phases.tsv"
  ! grep -q '^phpunit' "$BATS_TEST_TMPDIR/phases.tsv"
}

@test "GraphQL selection and ordered stages stay in the private log without a TTY" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_compose() { :; }
  run --separate-stderr m2t_cmd_graphql --adapter rancho app/code/Rancho/Test.php --filter MyCase
  [ "$status" -eq 0 ]
  [[ $stderr == m2t:\ run\ run-* ]]
  [[ $stderr != *'selection: app/code/Rancho/Test.php --filter MyCase'* ]]
  local log
  log=$(echo "$XDG_STATE_HOME"/m2t/runs/run-*/output.log)
  grep -q 'adapter rancho, config phpunit-rancho-graphql.xml.dist' "$log"
  grep -q 'selection: app/code/Rancho/Test.php --filter MyCase' "$log"
  for label in 'instance lock' 'runner image' 'vendor cache' services 'snapshot sync' preparation 'HTTP readiness'; do
    [[ $stderr != *"m2t: $label: started"* ]]
    grep -q "m2t: $label: started" "$log"
    grep -q "m2t: $label: done in " "$log"
  done
}

graphql_registry_cli() {
  local result=0
  m2t_main --worktree "$BATS_TEST_TMPDIR/wt" graphql --adapter rancho \
    --junit "$BATS_TEST_TMPDIR/current.xml" --timings "$BATS_TEST_TMPDIR/current.tsv" \
    app/code/Rancho/Test.php || result=$?
  exit "$result"
}

@test "GraphQL registry keeps guard and restore verdicts independent of passing JUnit and combines current timings" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_services_ready() { :; }
  m2t_compose() {
    case "$*" in
      *'rm -f /m2t/out/junit.xml'*) rm -f /m2t/out/junit.xml /m2t/out/graphql-timings.tsv ;;
      *'m2t-graphql prepare') printf 'current-prepare\t0.01\t0\n' >/m2t/out/graphql-timings.tsv ;;
      *'m2t-graphql test '*)
        printf 'native GraphQL stdout\n'
        printf 'native GraphQL stderr\n' >&2
        printf '<testsuites><testsuite tests="1" assertions="1" failures="0" errors="0" skipped="0"/></testsuites>\n' >/m2t/out/junit.xml
        printf 'current-test\t0.02\t%s\n' "$mock_status" >>/m2t/out/graphql-timings.tsv
        return "$mock_status" ;;
      *'test -f /m2t/out/junit.xml') test -f /m2t/out/junit.xml ;;
      *'cat /m2t/out/junit.xml') cat /m2t/out/junit.xml ;;
      *'cat /m2t/out/graphql-timings.tsv') cat /m2t/out/graphql-timings.tsv ;;
    esac
    return 0
  }
  m2t_run_runner_exec() {
    case "$*" in 'cat /m2t/out/run.tuple') printf 'v1\t%s\t123\t999' "${R[run_id]}" ;; *) command "$@" ;; esac
  }
  for mock_status in 64 69 1; do
    printf old-junit >/m2t/out/junit.xml
    printf old-timings >/m2t/out/graphql-timings.tsv
    run graphql_registry_cli
    [[ $status == "$mock_status" ]]
    [[ $output != *'native GraphQL stdout'* && $output != *'native GraphQL stderr'* ]]
    id=$(sed -n 's/^m2t: run //p' <<<"$output" | head -n1)
    dir=$(m2t_run_root)/$id
    m2t_run_record_read "$dir"
    [[ ${R[state]} == failed && ${R[terminal]} == true && ${R[exit_code]} == "$mock_status" ]]
    [[ ${R[counts]} == '{"tests":1,"assertions":1,"failures":0,"errors":0,"skipped":0}' ]]
    [[ ${R[exports]} == *'"written":true'* ]]
    grep -Fx 'native GraphQL stdout' "$dir/output.log"
    grep -Fx 'native GraphQL stderr' "$dir/output.log"
    grep -q '^current-prepare' "$dir/timings.tsv"
    grep -q '^current-test' "$dir/timings.tsv"
    ! grep -q old-timings "$dir/timings.tsv"
    m2t_runs_verify_dir "$dir"
  done
}

@test "GraphQL host trusts only a fresh marker and distinguishes hygiene status from run status" {
  fake_adapter
  m2t_lock_instance() { :; }
  m2t_instance_up() { :; }
  m2t_compose() {
    case "$*" in
      *'M2T_PROGRESS_TOKEN='*'m2t-graphql test '*)
        local joined="$*" suffix
        suffix=${joined#*M2T_PROGRESS_TOKEN=}
        printf '%s\n' "${suffix%% *}" >"$BATS_TEST_TMPDIR/token"
        return 1 ;;
      *'head -c 256 /m2t/out/test-failure-stage')
        printf 'v1\t%s\tdata hygiene\t69\n' "$(cat "$BATS_TEST_TMPDIR/token")" ;;
    esac
  }
  run --separate-stderr finalized_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 1 ]
  [[ $stderr != *'GraphQL data hygiene failed (stage status 69; run status 1)'* ]]
  [[ $stderr == *'| stage data hygiene (stage exit 69) | exit 1 |'* ]]
  grep -q 'GraphQL data hygiene failed (stage status 69; run status 1)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  m2t_compose() {
    case "$*" in
      *'m2t-graphql test '*) return 1 ;;
      *'head -c 256 /m2t/out/test-failure-stage') printf 'v1\tstale\tPHPUnit\t1\n' ;;
    esac
  }
  run --separate-stderr finalized_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 1 ]
  [[ $stderr != *'GraphQL test run failed (status 1)'* ]]
  [[ $stderr == *'| stage test run | exit 1 |'* ]]
  grep -q 'GraphQL test run failed (status 1)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  m2t_compose() {
    case "$*" in
      *'M2T_PROGRESS_TOKEN='*'m2t-graphql test '*)
        local joined="$*" suffix
        suffix=${joined#*M2T_PROGRESS_TOKEN=}
        printf '%s\n' "${suffix%% *}" >"$BATS_TEST_TMPDIR/token"
        return 1 ;;
      *'head -c 256 /m2t/out/test-failure-stage')
        printf 'v1\t%s\tdata hygiene\t69\t\n' "$(cat "$BATS_TEST_TMPDIR/token")" ;;
    esac
  }
  run --separate-stderr finalized_graphql --adapter rancho app/code/Rancho/Test.php
  [ "$status" -eq 1 ]
  [[ $stderr != *'GraphQL test run failed (status 1)'* ]]
  grep -q 'GraphQL test run failed (status 1)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
}
