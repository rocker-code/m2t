#!/usr/bin/env bats
# Real PHP inventory/receipts/generated-file validation; explicit fake Magento,
# SQL and search boundaries. This is not real Magento positive-test evidence.

setup() {
  source /m2t/bin/m2t-lib.sh
  source /m2t/bin/m2t-phase-lib.sh
  source /m2t/bin/m2t-graphql-phases.sh
  state=$BATS_TEST_TMPDIR/functional-state
  src=/app/src
  mkdir -p "$state" /m2t/state/phases-v2 /m2t/etc /app/src/generated /app/docker/db \
    /src/docker/db /app/src/app/code/M2tPhase/Probe/Model /src/src/app/code/M2tPhase/Probe/Model
  chmod 700 /m2t/state/phases-v2 /m2t/etc
  export M2T_DB_ID=$(printf '%064d' 1) M2T_VENDOR_KEY=$(printf '%064d' 2)
  export M2T_TIMING_FILE=''
  printf 'source fixture\n' >/app/docker/db/dump.sql
  cp /app/docker/db/dump.sql /src/docker/db/dump.sql
  printf '<?php namespace M2tPhase\\Probe\\Model; class Probe { public function __construct(string $x = "first") {} public function run() { return "body"; }}' \
    >/app/src/app/code/M2tPhase/Probe/Model/Probe.php
  cp /app/src/app/code/M2tPhase/Probe/Model/Probe.php /src/src/app/code/M2tPhase/Probe/Model/Probe.php
  mkdir -p /app/src/app/code/M2tPhase/Probe/etc /src/src/app/code/M2tPhase/Probe/etc
  printf '<config><indexer id="catalog_a"/></config>' >/app/src/app/code/M2tPhase/Probe/etc/indexer.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/indexer.xml /src/src/app/code/M2tPhase/Probe/etc/indexer.xml
  printf '<module name="M2tPhase_Probe"/>' >/app/src/app/code/M2tPhase/Probe/etc/module.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/module.xml /src/src/app/code/M2tPhase/Probe/etc/module.xml
  php() {
    if [[ ${1:-} == /m2t/bin/m2t-index-state.php ]]; then
      if [[ $2 == all ]]; then printf 'catalog_a\ncatalog_b\ncatalogsearch_fulltext\n'
      elif [[ -e $state/invalid ]]; then cat "$state/invalid"; fi
      return 0
    fi
    [[ ${1:-} != -r || ${2:-} != *'new Redis()'* ]] || return 0
    command php "$@"
  }
  sql() { :; }
  dbsql() { cat >/dev/null; printf 'installed\n' >"$state/database"; printf schema1 >"$state/schema"; }
  installed() { [[ -s $state/database ]]; }
  m2t_phase_schema() { [[ -s $state/schema ]] && cat "$state/schema" || printf empty; }
  dbdump() { cat "$state/database"; }
  baseline_valid() {
    [[ -s $state/baseline.sql && -s $state/search.sha256 ]] &&
      (cd "$state" && sha256sum -c baseline.sha256 >/dev/null 2>&1)
  }
  clean_state() { cmp -s "$state/database" "$state/baseline.sql"; }
  mark() { printf '%s\n' "$1" >"$state/phase"; }
  render_env() { :; }
  flush() { :; }
  reset_search() { printf 'reset-search\n' >>"$state/calls"; }
  m2t-clear-database() { printf 'source-import\n' >>"$state/calls"; rm -f "$state/database"; }
  m2t-search-digest() { printf '%064d\n' 3; }
  restore() {
    printf 'hygiene-restore\n' >>"$state/calls"
    cp "$state/baseline.sql" "$state/database"
    printf 'catalog_a\ncatalog_b\n' >"$state/invalid"
  }
  magento() {
    printf '%s\n' "$*" >>"$state/calls"
    case $1 in
      setup:upgrade)
        [[ ! -e $state/fail-upgrade ]] || return 1
        printf schema2 >"$state/schema"
        printf 'catalog_a\n' >"$state/invalid" ;;
      setup:di:compile)
        [[ ! -e $state/fail-di ]] || return 1
        printf '<?php // generated %s\n' "$(grep -c '^setup:di:compile$' "$state/calls")" >/app/src/generated/probe.php ;;
      indexer:reindex) rm -f "$state/invalid" ;;
    esac
  }
}

teardown() {
  rm -rf /app/src/app/code/M2tPhase /src/src/app/code/M2tPhase /m2t/state/phases-v2
  rm -f /app/docker/db/dump.sql /src/docker/db/dump.sql /app/src/generated/probe.php \
    /m2t/etc/phase-inputs.json /m2t/etc/phase-inputs.json.tmp /m2t/etc/phase-inputs.json.check
}

prepare_phases() {
  run m2t_graphql_prepare_phases
  [ "$status" = 0 ] || { printf '%s\n' "$output"; false; }
  [ "$(cat "$state/phase")" = READY ]
}

@test "GraphQL phase warm reuse body edit restart and constructor change do not reinstall or upgrade unnecessarily" {
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 1 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 1 ]
  cp "$state/calls" "$state/cold-calls"
  prepare_phases  # New subshell, same durable state; no container-ID identity.
  cmp "$state/calls" "$state/cold-calls"
  sed -i 's/return "body"/return "edited ordinary body"/' /app/src/app/code/M2tPhase/Probe/Model/Probe.php
  cp /app/src/app/code/M2tPhase/Probe/Model/Probe.php /src/src/app/code/M2tPhase/Probe/Model/Probe.php
  prepare_phases
  cmp "$state/calls" "$state/cold-calls"
  sed -i 's/string $x = "first"/string $x = "constructor changed"/' /app/src/app/code/M2tPhase/Probe/Model/Probe.php
  cp /app/src/app/code/M2tPhase/Probe/Model/Probe.php /src/src/app/code/M2tPhase/Probe/Model/Probe.php
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 2 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 1 ]
  printf '<config><default><catalog><search><engine>opensearch</engine></search></catalog></default></config>' \
    >/app/src/app/code/M2tPhase/Probe/etc/config.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/config.xml /src/src/app/code/M2tPhase/Probe/etc/config.xml
  prepare_phases
  [ "$(tail -n1 "$state/calls")" = 'indexer:reindex catalogsearch_fulltext' ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 2 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 2 ]
}

@test "module change upgrades only application phases and invalid indexes receive targeted recovery" {
  prepare_phases
  sed -i 's@/>@ setup_version="2"/>@' /app/src/app/code/M2tPhase/Probe/etc/module.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/module.xml /src/src/app/code/M2tPhase/Probe/etc/module.xml
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 2 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 2 ]
  [ "$(tail -n1 "$state/calls")" = 'indexer:reindex catalog_a' ]
  printf 'catalog_b\n' >"$state/invalid"
  prepare_phases
  [ "$(tail -n1 "$state/calls")" = 'indexer:reindex catalog_b' ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 2 ]
  sed -i 's@id="catalog_a"@id="catalog_a" title="changed"@' /app/src/app/code/M2tPhase/Probe/etc/indexer.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/indexer.xml /src/src/app/code/M2tPhase/Probe/etc/indexer.xml
  prepare_phases
  [ "$(tail -n1 "$state/calls")" = 'indexer:reindex catalog_a' ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 2 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 2 ]
}

@test "failed DI never publishes success and resumes without reimporting or repeating successful upgrade" {
  prepare_phases
  sed -i 's@/>@ setup_version="2"/>@' /app/src/app/code/M2tPhase/Probe/etc/module.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/module.xml /src/src/app/code/M2tPhase/Probe/etc/module.xml
  touch "$state/fail-di"
  run m2t_graphql_prepare_phases
  [ "$status" = 69 ]
  [ ! -e /m2t/state/phases-v2/di.json ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  [ -e /m2t/state/phases-v2/setup.json ]
  [ "$(cat "$state/phase")" = PREPARING ]
  rm "$state/fail-di"
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 2 ]
}

@test "failed upgrade remains invalid and requires scoped recovery instead of blind retry" {
  prepare_phases
  sed -i 's@/>@ setup_version="2"/>@' /app/src/app/code/M2tPhase/Probe/etc/module.xml
  cp /app/src/app/code/M2tPhase/Probe/etc/module.xml /src/src/app/code/M2tPhase/Probe/etc/module.xml
  touch "$state/fail-upgrade"
  run m2t_graphql_prepare_phases
  [ "$status" = 69 ]
  [ ! -e /m2t/state/phases-v2/setup.json ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  [ -e "$state/setup.attempt" ]
  cp "$state/calls" "$state/failed-calls"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'reset --scope graphql required'* ]]
  cmp "$state/calls" "$state/failed-calls"
}

@test "DIRTY hygiene restores installed baseline without source import or setup upgrade" {
  prepare_phases
  printf dirty >"$state/database"
  printf DIRTY >"$state/phase"
  prepare_phases
  grep -Fx hygiene-restore "$state/calls"
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 1 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 2 ]
}

@test "lost required generated files rebuild only DI and never reuse a success marker alone" {
  prepare_phases
  rm /app/src/generated/probe.php
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 2 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 1 ]
}
