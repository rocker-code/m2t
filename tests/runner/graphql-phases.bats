#!/usr/bin/env bats
# Real PHP inventory/receipts/generated-file validation; explicit fake Magento,
# SQL and search boundaries. This is not real Magento positive-test evidence.

@test "GraphQL accepts applied patches only when setup_module was read and is empty" {
  dbsql() {
    case "${*: -1}" in
      'SELECT COUNT(*) FROM setup_module') printf '%s\n' "$mock_modules"; return "$module_status" ;;
      'SELECT COUNT(patch_name) FROM patch_list') printf '%s\n' "$mock_patches"; return "$patch_status" ;;
      *) return 1 ;;
    esac
  }
  local mock_modules=222 mock_patches=0 module_status=0 patch_status=1
  source /m2t/bin/m2t-integration-phases.sh
  m2t_phase_sql() { dbsql "$@"; }
  m2t_integration_setup_present
  m2t_graphql_setup_present
  mock_modules=0 mock_patches=190 patch_status=0
  m2t_integration_setup_present
  m2t_graphql_setup_present
  mock_patches=0
  run m2t_integration_setup_present
  [ "$status" -eq 1 ]
  run m2t_graphql_setup_present
  [ "$status" -eq 1 ]
  mock_patches=190 patch_status=1
  run m2t_graphql_setup_present
  [ "$status" -eq 1 ]
  module_status=1 patch_status=0
  run m2t_integration_setup_present
  [ "$status" -eq 1 ]
  run m2t_graphql_setup_present
  [ "$status" -eq 1 ]
  module_status=0 mock_modules=''
  run m2t_graphql_setup_present
  [ "$status" -eq 1 ]
}

setup() {
  source /m2t/bin/m2t-lib.sh
  source /m2t/bin/m2t-phase-lib.sh
  source /m2t/bin/m2t-graphql-baseline.sh
  source /m2t/bin/m2t-graphql-phases.sh
  state=$BATS_TEST_TMPDIR/functional-state
  src=/app/src
  mkdir -p "$state" /m2t/state/phases-v2 /m2t/etc /app/src/generated /app/.m2t-project \
    /src/{fixtures,.m2t/templates} /app/src/app/code/M2tPhase/Probe/Model /src/src/app/code/M2tPhase/Probe/Model
  chmod 700 /m2t/state/phases-v2 /m2t/etc
  export M2T_DB_ID=$(printf '%064d' 1) M2T_VENDOR_KEY=$(printf '%064d' 2)
  export M2T_TIMING_FILE=''
  export M2T_SCOPE=graphql
  echo '{"version":1,"graphql":{"dump":"fixtures/store.sql","install_config":"config/demo.php.dist"}}' >/src/.m2t/config.json
  cp /src/.m2t/config.json /app/.m2t-project/config.json
  echo 'source fixture' >/src/fixtures/store.sql
  cp /src/fixtures/store.sql /app/.m2t-project/dump.sql
  echo 'template fixture' >/src/.m2t/templates/env.php.template
  cp /src/.m2t/templates/env.php.template /app/.m2t-project/env.php.template
  for base in /app/src /src/src; do
    mkdir -p "$base/dev/tests/api-functional/config"
    echo '<?php return [];' >"$base/dev/tests/api-functional/config/demo.php.dist"
  done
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
      case $2 in
        all) printf 'catalog_a\ncatalog_b\ncatalogsearch_fulltext\ncatalog_product_price\nsales_order_data_exporter\n' ;;
        invalid) if [[ -e $state/invalid ]]; then cat "$state/invalid"; fi ;;
        scheduled)
          [[ -f $state/env-rendered && ! -e $state/fail-observation ]] || return 78
          shift 3
          [[ $* == 'cataloginventory_stock catalog_category_product catalog_product_category catalog_product_attribute inventory catalog_product_price catalogsearch_fulltext' ]] || return 78
          if [[ -e $state/scheduled ]]; then cat "$state/scheduled"; fi ;;
      esac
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
  clean_state() { cmp -s "$state/database" "$state/baseline.sql"; }
  mark() {
    if [[ $1 == READY && -f $state/interrupt-before-ready ]]; then
      kill -KILL "$BASHPID"
    fi
    printf '%s\n' "$1" >"$state/phase"
    if [[ $1 == PREPARING && -f $state/interrupt-restore && -f $state/search-empty ]]; then
      kill -KILL "$BASHPID"
    fi
  }
  render_env() { touch "$state/env-rendered"; }
  flush() { :; }
  reset_search() { printf 'reset-search\n' >>"$state/calls"; }
  m2t-clear-database() { printf 'source-import\n' >>"$state/calls"; rm -f "$state/database"; }
  m2t-search-digest() {
    if [[ -f $state/search-empty ]]; then printf '%064d\n' 0; else printf '%064d\n' 3; fi
  }
  mv() {
    if [[ -f $state/interrupt-publication && ${*: -1} == "$state/baseline.sha256" ]]; then
      kill -KILL "$BASHPID"
    fi
    command mv "$@"
  }
  restore() {
    printf 'hygiene-restore\n' >>"$state/calls"
    [[ -d $state/restore.attempt ]] || return 78
    cp "$state/baseline.sql" "$state/database"
    rm -f "$state/scheduled"
    rm -f "$state/invalid" # Imported SQL says all indexes are valid.
    touch "$state/search-empty"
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
      indexer:set-mode)
        [[ -s $state/mode.attempt && -s /app/src/generated/probe.php ]] || return 1
        [[ ! -e $state/fail-mode ]] || return 1
        printf schema3 >"$state/schema" # Unsubscribe drops a changelog.
        [[ ! -e $state/interrupt-mode ]] || kill -KILL "$BASHPID"
        rm -f "$state/scheduled" ;;
      indexer:reindex)
        [[ ! -e $state/fail-reindex ]] || return 1
        rm -f "$state/invalid" "$state/search-empty" ;;
    esac
  }
}

teardown() {
  rm -rf /app/src/app/code/M2tPhase /src/src/app/code/M2tPhase /m2t/state/phases-v2
  rm -f /app/.m2t-project/{config.json,dump.sql,env.php.template} /src/fixtures/store.sql \
    /src/.m2t/{config.json,templates/env.php.template} /{app,src}/src/dev/tests/api-functional/config/demo.php.dist \
    /app/src/generated/probe.php \
    /m2t/etc/phase-inputs.json /m2t/etc/phase-inputs.json.tmp /m2t/etc/phase-inputs.json.check
}

prepare_phases() {
  run m2t_graphql_prepare_phases
  [ "$status" = 0 ] || { printf '%s\n' "$output"; false; }
  [ "$(cat "$state/phase")" = READY ]
}

@test "GraphQL project settings bind baseline to dump, template, install, root and endpoint, independently of selection" {
  prepare_phases
  sed -i 's/"graphql":{/"graphql":{"phpunit":"other.xml",/' /src/.m2t/config.json
  cp /src/.m2t/config.json /app/.m2t-project/config.json
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  echo changed >>/src/fixtures/store.sql
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  cp /src/fixtures/store.sql /app/.m2t-project/dump.sql
  prepare_phases
  echo changed >>/src/.m2t/templates/env.php.template
  cp /src/.m2t/templates/env.php.template /app/.m2t-project/env.php.template
  prepare_phases
  for base in /app/src /src/src; do
    echo changed >>"$base/dev/tests/api-functional/config/demo.php.dist"
  done
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 4 ]
  sed -i 's/"version":1/"version":1,"magento_root":"nested"/' /src/.m2t/config.json
  cp /src/.m2t/config.json /app/.m2t-project/config.json
  cp -r /src/src /src/nested
  prepare_phases
  rm -rf /src/nested
  [ "$(grep -c '^source-import$' "$state/calls")" = 5 ]
  M2T_SCOPE=e2e run baseline_valid
  [ "$status" != 0 ]
}

@test "GraphQL phase warm reuse body edit restart and constructor change do not reinstall or upgrade unnecessarily" {
  prepare_phases
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
  [ "$(grep -c '^setup:di:compile$' "$state/calls")" = 1 ]
  [ "$(grep -c '^indexer:reindex ' "$state/calls")" = 1 ]
  cp "$state/calls" "$state/cold-calls"
  rm "$state/env-rendered"  # Sync removed the rendered configuration.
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

@test "scheduled registered GraphQL targets switch after DI, then reindex while already realtime and unsupported modes stay untouched" {
  printf 'catalogsearch_fulltext\n' >"$state/scheduled"
  prepare_phases
  grep -E '^setup:di:compile$|^indexer:' "$state/calls" >"$state/operations"
  diff -u <(printf '%s\n' 'setup:di:compile' 'indexer:set-mode realtime catalogsearch_fulltext' \
    'indexer:reindex catalog_a catalog_b catalog_product_price catalogsearch_fulltext sales_order_data_exporter') "$state/operations"
  [ ! -e "$state/mode.attempt" ]
  [ "$(cat "$state/schema")" = schema3 ]
  baseline_valid
  prepare_phases
  [ "$(grep -c '^indexer:' "$state/calls")" = 2 ]
  [ "$(grep -c '^setup:upgrade ' "$state/calls")" = 1 ]
}

@test "interrupted mode change after schema mutation is durable with unchanged saved mode and no setup attempt" {
  printf 'catalogsearch_fulltext\n' >"$state/scheduled"
  touch "$state/interrupt-mode"
  run m2t_graphql_prepare_phases
  [ "$status" = 137 ]
  [ -s "$state/mode.attempt" ]
  [ ! -e "$state/setup.attempt" ]
  [ "$(cat "$state/schema")" = schema3 ]
  [ "$(cat "$state/scheduled")" = catalogsearch_fulltext ]
  [ "$(cat "$state/phase")" = PREPARING ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  [ ! -e "$state/baseline.attestation" ]
  cp "$state/calls" "$state/interrupted-calls"
  export M2T_GRAPHQL_RESET_HINT='run m2t --worktree /private/checkout reset --scope graphql --sandbox-id owned'
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'previous GraphQL index mode attempt did not complete'*"$M2T_GRAPHQL_RESET_HINT"* ]]
  cmp "$state/calls" "$state/interrupted-calls"
  run m2t_graphql_verify_application
  [ "$status" = 78 ]
}

@test "failed mode observation or reindex does not publish a clean baseline or admit tests" {
  touch "$state/fail-observation"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'cannot verify scoped GraphQL index modes'* ]]
  [ ! -e "$state/mode.attempt" ]
  rm "$state/fail-observation"
  printf 'catalogsearch_fulltext\n' >"$state/scheduled"
  touch "$state/fail-reindex"
  run m2t_graphql_prepare_phases
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = PREPARING ]
  [ -s "$state/mode.attempt" ]
  [ ! -e "$state/baseline.attestation" ]
  [ ! -e /m2t/state/phases-v2/index.json ]
  run m2t_graphql_verify_application
  [ "$status" = 78 ]
}

@test "missing, incompatible or mixed baseline proof cannot drive import, restore or readiness" {
  prepare_phases
  cp "$state/calls" "$state/ready-calls"
  mv "$state/baseline.attestation" "$state/previous-attestation"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'clean GraphQL baseline policy or backing incompatible'* ]]
  [ "$(cat "$state/phase")" = DIRTY ]
  cp "$state/previous-attestation" "$state/baseline.attestation"
  sed -i 's/realtime-v1/realtime-v0/' "$state/baseline.attestation"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'clean GraphQL baseline policy or backing incompatible'* ]]
  cp "$state/previous-attestation" "$state/baseline.attestation"
  printf '%064d\n' 8 >"$state/search.sha256"
  mark PREPARING
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'clean GraphQL baseline policy or backing incompatible'* ]]
  touch "$state/setup.attempt"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'previous config/upgrade attempt did not complete'* ]]
  cmp "$state/calls" "$state/ready-calls"
  [ ! -e /m2t/state/phases-v2/application.json ]
}

@test "compatible baseline restores scoped live mode or search drift before reuse" {
  prepare_phases
  printf 'catalogsearch_fulltext\n' >"$state/scheduled"
  run m2t_graphql_verify_application
  [ "$status" = 78 ]
  prepare_phases
  grep -Fx hygiene-restore "$state/calls"
  [ "$(grep -c '^source-import$' "$state/calls")" = 1 ]
  run grep -q '^indexer:set-mode' "$state/calls"
  [ "$status" = 1 ]
  run m2t_graphql_verify_application
  [ "$status" = 0 ]
}

@test "native index mode command failure keeps a pending attempt and blocks test admission" {
  printf 'catalogsearch_fulltext\n' >"$state/scheduled"
  touch "$state/fail-mode"
  run m2t_graphql_prepare_phases
  [ "$status" = 69 ]
  [[ $output == *'GraphQL index mode transition failed'* ]]
  [ -s "$state/mode.attempt" ]
  [ ! -e "$state/baseline.attestation" ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  run m2t_graphql_verify_application
  [ "$status" = 78 ]
}

@test "deferred GraphQL restore interrupted after search reset cannot attest the empty namespace" {
  prepare_phases
  cp /m2t/state/phases-v2/index.json "$state/prior-index"
  cp "$state/baseline.attestation" "$state/prior-attestation"
  mark DIRTY
  touch "$state/interrupt-restore"
  run m2t_graphql_prepare_phases
  [ "$status" = 137 ]
  [ "$(cat "$state/phase")" = PREPARING ]
  [ -f "$state/search-empty" ]
  [ -d "$state/restore.attempt" ]
  [ ! -e "$state/invalid" ]
  [ ! -e "$state/scheduled" ]
  [ ! -e "$state/setup.attempt" ]
  baseline_valid
  cmp "$state/database" "$state/baseline.sql"
  cmp /m2t/state/phases-v2/index.json "$state/prior-index"
  cp "$state/calls" "$state/interrupted-calls"
  rm "$state/interrupt-restore"
  export M2T_GRAPHQL_RESET_HINT='run m2t --worktree /private/checkout reset --scope graphql --sandbox-id owned'
  run m2t_graphql_prepare_phases
  if [[ $status != 78 ]]; then
    printf 'Unexpected restart exit %s, phase %s, live digest %s, attested digest %s\n%s\n' \
      "$status" "$(cat "$state/phase")" "$(m2t-search-digest)" "$(cat "$state/search.sha256")" "$output"
    return 1
  fi
  [[ $output == *'previous deferred GraphQL baseline restore did not complete'*"$M2T_GRAPHQL_RESET_HINT"* ]]
  cmp "$state/calls" "$state/interrupted-calls"
  cmp "$state/baseline.attestation" "$state/prior-attestation"
  [ ! -e /m2t/state/phases-v2/application.json ]
  run m2t_graphql_verify_application
  [ "$status" = 78 ]
}

@test "deferred GraphQL restore keeps its obligation through partial baseline publication after reindex" {
  prepare_phases
  mark DIRTY
  touch "$state/interrupt-publication"
  run m2t_graphql_prepare_phases
  [ "$status" = 69 ]
  [ "$(cat "$state/phase")" = PREPARING ]
  [ ! -e "$state/search-empty" ]
  [ -d "$state/restore.attempt" ]
  [ ! -e "$state/baseline.attestation" ]
  [ ! -e /m2t/state/phases-v2/application.json ]
  cp "$state/calls" "$state/interrupted-calls"
  rm "$state/interrupt-publication"
  run m2t_graphql_prepare_phases
  [ "$status" = 78 ]
  [[ $output == *'previous deferred GraphQL baseline restore did not complete'* ]]
  cmp "$state/calls" "$state/interrupted-calls"
  [ ! -e "$state/baseline.attestation" ]
}

@test "deferred GraphQL restore interrupted just before READY has verified materialized backing" {
  prepare_phases
  mark DIRTY
  touch "$state/interrupt-before-ready"
  run m2t_graphql_prepare_phases
  [ "$status" = 137 ]
  [ "$(cat "$state/phase")" = PREPARING ]
  [ ! -e "$state/search-empty" ]
  [ ! -e "$state/restore.attempt" ]
  baseline_valid
  cmp "$state/search.sha256" <(m2t-search-digest)
  run m2t_graphql_verify_application
  [ "$status" = 0 ]
  cp "$state/calls" "$state/interrupted-calls"
  rm "$state/interrupt-before-ready"
  prepare_phases
  cmp "$state/calls" "$state/interrupted-calls"
}
