#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  stub_search_coordinator
  stub_integration_ownership
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_INSTANCE=m2t-readiness-smoke
  M2T_WORKTREE=$BATS_TEST_TMPDIR/wt
  export M2T_VENDOR_KEY=k M2T_VENDOR_VOLUME=vendor-k M2T_RUNNER_IMAGE=r
  export SCENARIO=cookie
  m2t_select_worktree() { M2T_INTEGRATION_XML=phpunit-m2t.xml.dist; }
  m2t_require_docker() { :; }
  m2t_ensure_runner_image() { :; }
  m2t_ensure_vendor() { :; }
  m2t_lock_instance() { :; }
  # Isolate application service recovery from the separately live-tested shared DB.
  m2t_select_persistent_environment() { :; }
  m2t_prepare_persistent_database() { :; }
  m2t_record_last_run() { printf 'recorded\n' >"$BATS_TEST_TMPDIR/recorded"; }
  stub_readiness
}

stub_readiness() {
  stub_docker '
    case "$*" in
      "version --format "*) [[ $SCENARIO != lost && ! -e $BATS_TEST_TMPDIR/daemon-lost ]] ;;
      *" config --services") printf "runner\ndb\nsearch\namqp\n" ;;
      *" ps -a --format "*)
        case $SCENARIO in
          db) printf "runner\trunning\thealthy\ndb\trunning\tunhealthy\nsearch\trunning\thealthy\namqp\trunning\tunhealthy\n" ;;
          search) printf "runner\trunning\thealthy\ndb\trunning\thealthy\nsearch\texited\nhttp\texited\namqp\trunning\thealthy\n" ;;
          *) printf "runner\trunning\thealthy\ndb\trunning\thealthy\nsearch\trunning\tstarting\namqp\texited\tunhealthy\nhttp\texited\n" ;;
        esac ;;
      *" up -d --quiet-pull runner")
        if [[ $SCENARIO == runner-start ]]; then echo "runner start failed" >&2; exit 1; fi ;;
      *" up -d --wait "*)
        if [[ $* != *" --quiet-pull amqp" && $* != *" --quiet-pull amqp valkey" ]]; then
          echo "unexpected wait targets: $*" >&2
          exit 1
        fi
        printf "attempt\n" >>"$BATS_TEST_TMPDIR/attempts"
        if [[ $SCENARIO == proof-lost && $(wc -l <"$BATS_TEST_TMPDIR/attempts") -gt 1 ]]; then
          touch "$BATS_TEST_TMPDIR/daemon-lost"
        fi
        if [[ $SCENARIO == cookie && $(wc -l <"$BATS_TEST_TMPDIR/attempts") -gt 1 ]]; then exit 0; fi
        echo "service unhealthy" >&2; exit 1 ;;
      *" logs --tail 100 amqp")
        if [[ $SCENARIO != other ]]; then echo "Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces"; fi ;;
      *" logs --tail 40 "*) echo "MARIADB_ROOT_PASSWORD=hidden-secret and https://log-token@host" ;;
      *" ps -a -q "*) echo container-id ;;
      "inspect --format "*) echo "M2T_DB_PASSWORD=very-secret" ;;
      *" restart amqp")
        printf "restart\n" >>"$BATS_TEST_TMPDIR/restarts"
        if [[ $SCENARIO == restart-lost ]]; then
          touch "$BATS_TEST_TMPDIR/daemon-lost"
          echo "Docker daemon gone" >&2
          exit 1
        fi ;;
      *"cat /m2t/out/phase") echo phpunit ;;
      *) exit 0 ;;
    esac'
}

@test "cookie recovery is scoped, retried once, then test proceeds without an error line" {
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 0 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" -eq 2 ]
  [ "$(cat "$BATS_TEST_TMPDIR/restarts")" = restart ]
  [[ $stderr != *'services ready after recovery'* ]]
  grep -q 'services ready after recovery' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [[ $stderr != *'error:'* ]]
  grep -q -- 'compose -p m2t-readiness-smoke -f /code/skills/m2t-integration-tests/scripts/compose/instance.yaml restart amqp' "$DOCKER_LOG"
  [ "$(grep -c ' up -d --quiet-pull runner$' "$DOCKER_LOG")" -eq 2 ]
  [ -e "$BATS_TEST_TMPDIR/recorded" ]
}

@test "runner start failure stops before waiting for dependent services" {
  export SCENARIO=runner-start
  run --separate-stderr m2t_instance_up
  [ "$status" -eq 69 ]
  [[ $stderr == *'runner start failed'* ]]
  [ ! -e "$BATS_TEST_TMPDIR/attempts" ]
}

@test "a second cookie failure exits 69 and reports cause, one action and time" {
  export SCENARIO=persistent
  run --separate-stderr m2t_cmd_test --timings "$BATS_TEST_TMPDIR/phases.tsv" \
    --junit "$BATS_TEST_TMPDIR/junit.xml" app/code/Test
  [ "$status" -eq 69 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" -eq 2 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/restarts")" -eq 1 ]
  [[ $stderr != *'AMQP Erlang cookie unreadable (eacces)'* ]]
  grep -q 'AMQP Erlang cookie unreadable (eacces)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'recovery attempted: amqp restart x1' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -Eq 'services phase failed after [0-9.]+s;' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'services phase failed (status 69)' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q $'^services\t[0-9.]*\t69$' "$BATS_TEST_TMPDIR/phases.tsv"
  ! grep -q '^snapshot\|^runner_wall' "$BATS_TEST_TMPDIR/phases.tsv"
  ! grep -q '/m2t/out/\|m2t-sync\|m2t-run' "$DOCKER_LOG"
  [ ! -e "$BATS_TEST_TMPDIR/junit.xml" ]
  [ ! -e "$BATS_TEST_TMPDIR/recorded" ]
}

@test "database failure takes precedence over a cookie log and prints redacted diagnostics" {
  export SCENARIO=db
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 69 ]
  [[ $stderr != *'db: state=running health=unhealthy'* ]]
  grep -q 'db: state=running health=unhealthy' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'last healthcheck output:' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -q 'recovery attempted: none' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [[ $stderr != *'hidden-secret'* && $stderr != *'very-secret'* && $stderr != *'log-token'* ]]
  grep -Fq 'MARIADB_ROOT_PASSWORD=[REDACTED]' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  grep -Fq 'M2T_DB_PASSWORD=[REDACTED]' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  [ ! -e "$BATS_TEST_TMPDIR/restarts" ]
}

@test "exited search and intentionally stopped HTTP do not trigger AMQP recovery" {
  export SCENARIO=search
  run --separate-stderr m2t_services_ready
  [ "$status" -eq 69 ]
  [[ $stderr == *'search: state=exited'* ]]
  [[ $stderr != *'http: state='* ]]
  [ ! -e "$BATS_TEST_TMPDIR/restarts" ]
}

@test "Docker lost during readiness is reported as 69 without restarting" {
  export SCENARIO=lost
  run --separate-stderr m2t_services_ready
  [ "$status" -eq 69 ]
  [[ $stderr == *'Docker daemon became unreachable during readiness'* ]]
  [ ! -e "$BATS_TEST_TMPDIR/restarts" ]
}

@test "Docker lost during AMQP restart replaces the cookie cause without a second attempt" {
  export SCENARIO=restart-lost
  run --separate-stderr m2t_services_ready
  [ "$status" -eq 69 ]
  [[ $stderr == *'cause: Docker daemon became unreachable during readiness; recovery attempted: amqp restart x1'* ]]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" -eq 1 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/restarts")" -eq 1 ]
}

@test "Docker lost on the second readiness proof reports Docker and never retries again" {
  export SCENARIO=proof-lost
  run --separate-stderr m2t_services_ready
  [ "$status" -eq 69 ]
  [[ $stderr == *'cause: Docker daemon became unreachable during readiness; recovery attempted: amqp restart x1'* ]]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" -eq 2 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/restarts")" -eq 1 ]
}

@test "Docker unavailable before the run remains a prerequisite error 78" {
  export SCENARIO=lost
  stub_docker '
    case "$*" in
      "compose version") exit 0 ;;
      "version --format "*) exit 1 ;;
      *) echo unexpected >&2; exit 1 ;;
    esac'
  source "$M2T_SCRIPTS/lib/cli.sh"
  run --separate-stderr m2t_cmd_test app/code/Test
  [ "$status" -eq 78 ]
  [[ $stderr != *'cannot reach the Docker daemon'* ]]
  grep -q 'cannot reach the Docker daemon' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  ! grep -q ' up -d ' "$DOCKER_LOG"
}

@test "redaction masks key/value and URL credentials but preserves the cookie error" {
  run m2t_redact <<< $'password=abc\nM2T_DB_PASSWORD=db-private\nMARIADB_ROOT_PASSWORD=root-private\n"token": "xyz"\napi-key: secret\nauthorization: Bearer private-token\namqp://u:p@host\nhttps://url-token@host/path\nhttps://host:8443/path\nError when reading /var/lib/rabbitmq/.erlang.cookie: eacces'
  [ "$status" -eq 0 ]
  [[ $output != *'abc'* && $output != *'xyz'* && $output != *'u:p'* && $output != *'db-private'* && $output != *'root-private'* && $output != *'url-token'* && $output != *'private-token'* ]]
  [[ $output == *'[REDACTED]'* ]]
  [[ $output == *'M2T_DB_PASSWORD=[REDACTED]'* && $output == *'MARIADB_ROOT_PASSWORD=[REDACTED]'* ]]
  [[ $output == *'https://[REDACTED]@host/path'* && $output == *'https://host:8443/path'* ]]
  [[ $output == *'Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces'* ]]
}

@test "readiness full precision preserves recovery boundary and malformed clock preserves failure" {
  clock_sequence 1794168367070000000 1794168367426000000
  run --separate-stderr m2t_services_ready
  [ "$status" = 0 ]
  [[ $stderr == *'services ready after recovery in 0.356s'* ]]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" = 2 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/restarts")" = 1 ]
  rm "$BATS_TEST_TMPDIR/attempts" "$BATS_TEST_TMPDIR/restarts"
  SCENARIO=persistent
  clock_sequence FAIL secret-clock-output
  run --separate-stderr m2t_services_ready
  [ "$status" = 69 ]
  [[ $stderr == *'services phase failed after duration unavailable;'* && $stderr != *secret-clock-output* ]]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/attempts")" = 2 ]
  [ "$(wc -l <"$BATS_TEST_TMPDIR/restarts")" = 1 ]
}
