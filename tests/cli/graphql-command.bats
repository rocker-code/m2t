#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt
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
