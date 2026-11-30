#!/usr/bin/env bats
# Real hygiene orchestration, with explicit database/search/cache boundary models.
setup() {
  source /m2t/bin/m2t-lib.sh
  source /m2t/bin/m2t-graphql-hygiene.sh
  state=$BATS_TEST_TMPDIR/state
  mkdir "$state"
  printf 'clean database\n' >"$state/database"
  cp "$state/database" "$state/baseline.sql"
  printf 'search digest\n' >"$state/search.sha256"
  dbdump() { cat "$state/database"; }
  m2t-search-digest() { cat "$state/search.sha256"; }
  m2t_graphql_mode_pending() { [[ -e $state/mode.attempt ]]; }
  m2t_graphql_restore_pending() { [[ -e $state/restore.attempt ]]; }
  baseline_valid() { [[ -s $state/baseline.sql && ! -e $state/fail-policy ]]; }
  m2t_graphql_verify_application() { [[ ! -e $state/fail-modes ]]; }
  flush() { [[ ! -e $state/fail-flush ]]; }
  mark() { printf '%s\n' "$1" >"$state/phase"; }
  progress_failure() { printf '%s:%s\n' "$1" "$2" >"$state/failure"; }
  restore() {
    printf 'restore\n' >>"$state/calls"
    [[ ! -e $state/fail-restore ]] || return 69
    cp "$state/baseline.sql" "$state/database"
    rm -f "$state/fail-modes"
    mark READY
  }
}

@test "repeat HTTP mutation hygiene restores data independently of installation markers" {
  for attempt in 1 2; do
    printf 'mutation %s\n' "$attempt" >"$state/database"
    mark RUNNING
    run m2t_graphql_hygiene 0
    [ "$status" = 0 ]
    cmp "$state/database" "$state/baseline.sql"
    [ "$(cat "$state/phase")" = READY ]
  done
  [ "$(grep -c '^restore$' "$state/calls")" = 2 ]
}

@test "hygiene preserves the real runner readonly state binding" {
  printf 'HTTP mutation\n' >"$state/database"
  readonly_hygiene() (
    readonly state
    m2t_graphql_hygiene 0
  )
  run readonly_hygiene
  [ "$status" = 0 ]
  [ "$(cat "$state/phase")" = READY ]
  cmp "$state/database" "$state/baseline.sql"
}

@test "hygiene failure quarantines state and reports separate status after PHPUnit failure" {
  touch "$state/fail-restore"
  run m2t_graphql_hygiene 1
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = DIRTY ]
  [ "$(cat "$state/failure")" = 'data hygiene:69' ]
}

@test "empty database or interrupted RUNNING state cannot establish clean reuse alone" {
  : >"$state/database"
  mark RUNNING
  run m2t_graphql_hygiene 0
  [ "$status" = 0 ]
  cmp "$state/database" "$state/baseline.sql"
  [ "$(cat "$state/phase")" = READY ]
  rm "$state/baseline.sql"
  run m2t_graphql_hygiene 0
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = DIRTY ]
}

@test "unchanged database, search and modes use the no-restore hygiene fast path" {
  mark DIRTY
  run m2t_graphql_hygiene 0
  [ "$status" = 0 ]
  [ "$(cat "$state/phase")" = READY ]
  [ ! -e "$state/calls" ]
}

@test "matching database and search without verified live modes do not permit fast READY" {
  touch "$state/fail-modes"
  run m2t_graphql_hygiene 0
  [ "$status" = 0 ]
  grep -Fx restore "$state/calls"
  [ "$(cat "$state/phase")" = READY ]
}

@test "incompatible baseline cannot bless current database and search or attempt restore" {
  touch "$state/fail-policy"
  run m2t_graphql_hygiene 0
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = DIRTY ]
  [ ! -e "$state/calls" ]
}

@test "pending deferred restore quarantines hygiene without republishing readiness" {
  mkdir "$state/restore.attempt"
  mark PREPARING
  run m2t_graphql_hygiene 0
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = DIRTY ]
  [ -d "$state/restore.attempt" ]
  [ ! -e "$state/calls" ]
}
