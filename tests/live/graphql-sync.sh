#!/usr/bin/env bash
# Check both snapshot scopes, including host runtime exclusions, stale copies and source integrity.
set -euo pipefail
image=${1:?pass the candidate image}
M2T_HOME=$(cd "$(dirname "$0")/../../skills/m2t-integration-tests/scripts" && pwd)
source "$M2T_HOME/lib/worktree.sh"
tmp=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-graphql-sync.XXXXXX")
cleanup() {
  docker run --rm --network none --user root -v "$tmp:/v" "$image" \
    chown -R "$(id -u):$(id -g)" /v >/dev/null 2>&1 || true
  rm -rf -- "$tmp"
}
trap cleanup EXIT
mkdir -p "$tmp/src/src/app/code/Sample" "$tmp/app/src/app/code/Magento/TestModuleGraphQlQuery" \
  "$tmp/src/src/app/etc" "$tmp/src/src/dev/tests/api-functional/config" \
  "$tmp/src/src/dev/tests/integration/etc" "$tmp/src/src/dev/tests/integration/tmp" \
  "$tmp/src/src/generated" "$tmp/src/src/var" \
  "$tmp/app/src/generated" "$tmp/app/src/var" "$tmp/app/src/dev/tests/integration/tmp"
printf '{"name":"magento/magento2ce","version":"2.4.8-p5"}\n' >"$tmp/src/src/composer.json"
mkdir -p "$tmp/src/src/bin" "$tmp/src/db"
touch "$tmp/src/src/bin/magento" "$tmp/src/src/app/bootstrap.php"
printf 'synthetic\n' >"$tmp/src/db/dump.sql"
M2T_WORKTREE_ARG=$tmp/src
"$M2T_HOME/m2t" --worktree "$tmp/src" init --json >/dev/null
m2t_select_worktree
printf '<?php // source\n' >"$tmp/src/src/app/code/Sample/Source.php"
printf '<?php // interrupted fixture\n' >"$tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php"
runtime=(src/app/etc/env.php src/auth.json src/.env src/nginx.conf
  src/dev/tests/integration/etc/install-config-mysql.php
  src/dev/tests/api-functional/config/install-config-mysql.php .env auth.json)
for path in "${runtime[@]}"; do
  mkdir -p "$(dirname "$tmp/src/$path")"
  printf 'protected-%s\n' "$path" >"$tmp/src/$path"
  chmod 600 "$tmp/src/$path"
done
printf '<?php // template\n' >"$tmp/src/src/app/etc/env.php.template"
printf '<?php // dist\n' >"$tmp/src/src/dev/tests/api-functional/config/install-config-mysql.php.dist"
printf '<?php // config\n' >"$tmp/src/src/app/etc/config.php"
source_state() {
  find "$tmp/src" -type f -print0 | LC_ALL=C sort -z | while IFS= read -r -d '' path; do
    stat -c '%n %a %u %g' "$path"
    sha256sum "$path"
  done
}
before=$(source_state)
seed_stale() {
  # After the first sync /app belongs to uid 10001; seed as container root, not the host user.
  docker run --rm --network none --user root -v "$tmp/app:/app" "$image" \
    bash -c 'for path do mkdir -p "/app/$(dirname "$path")"; printf "stale-%s\n" "$path" >"/app/$path"; done' \
    bash "${runtime[@]}"
}
assert_snapshot() {
  local path
  for path in "${runtime[@]}"; do
    [[ ! -e $tmp/app/$path ]] || { echo "stale runtime copy survived: $path" >&2; exit 1; }
  done
  cmp "$tmp/src/src/app/etc/env.php.template" "$tmp/app/src/app/etc/env.php.template"
  cmp "$tmp/src/src/dev/tests/api-functional/config/install-config-mysql.php.dist" \
    "$tmp/app/src/dev/tests/api-functional/config/install-config-mysql.php.dist"
  cmp "$tmp/src/src/app/etc/config.php" "$tmp/app/src/app/etc/config.php"
  cmp "$tmp/src/src/app/code/Sample/Source.php" "$tmp/app/src/app/code/Sample/Source.php"
  [[ $before == "$(source_state)" ]] || { echo 'source worktree changed' >&2; exit 1; }
}
run_sync() {
  docker run --rm --network none --user root -e M2T_SCOPE="$1" \
    -e M2T_SUITE_DIGEST -e M2T_UNIT_XML -e M2T_INTEGRATION_XML -e M2T_INTEGRATION_INSTALL \
    -e M2T_GRAPHQL_XML -e M2T_GRAPHQL_INSTALL \
    -e M2T_MAGENTO_ROOT -e M2T_CONFIG_DIGEST -e M2T_SNAPSHOT_SKIP -e M2T_GRAPHQL_DUMP -e M2T_GRAPHQL_TEMPLATE \
    -v "$tmp/src:/src:ro" -v "$tmp/app:/app" "$image" m2t-sync
}
seed_stale
run_sync integration
assert_snapshot
[[ -e $tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php ]] \
  || { echo 'integration test-module exclusion changed' >&2; exit 1; }
# An edit in the checkout must reach the next run even with the same size and mtime.
source_file=$tmp/src/src/app/code/Sample/Source.php
touch -r "$source_file" "$tmp/original-time"
printf '<?php // edited\n' >"$source_file"
touch -r "$tmp/original-time" "$source_file"
before=$(source_state)
seed_stale
run_sync graphql
assert_snapshot
[[ ! -e $tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php ]] \
  || { echo 'interrupted GraphQL test module survived synchronization' >&2; exit 1; }

# Change one selected input after validation. Only a fresh selection may use it.
suites=$tmp/src/src/dev/tests
mkdir -p "$suites/unit"
echo '<phpunit/>' >"$suites/unit/phpunit.xml.dist"
echo '<phpunit/>' >"$suites/integration/phpunit.xml.dist"
echo '<?php return [];' >"$suites/integration/etc/install-config-mysql.php.dist"
check_selection() {
  local scope=$1 file=$2 status=0 output
  m2t_select_worktree required "$scope" ''
  printf '\n' >>"$tmp/src/$file"
  output=$(run_sync "$scope" 2>&1) || status=$?
  [[ $status == 78 && $output == *changed* ]] || { echo "unexpected $scope sync: $status $output"; exit 1; }
  m2t_select_worktree required "$scope" ''
  run_sync "$scope"
  if [[ $file != .m2t/config.json ]]; then
    cmp "$tmp/src/$file" "$tmp/app/$file"
  fi
}
check_selection unit src/dev/tests/unit/phpunit.xml.dist
check_selection integration src/dev/tests/integration/phpunit.xml.dist
check_selection integration src/dev/tests/integration/etc/install-config-mysql.php.dist
check_selection integration .m2t/config.json
echo '<phpunit/>' >"$suites/api-functional/phpunit_graphql.xml.dist"
check_selection graphql src/dev/tests/api-functional/phpunit_graphql.xml.dist
check_selection graphql src/dev/tests/api-functional/config/install-config-mysql.php.dist
check_selection graphql .m2t/config.json

# Root normally bypasses DAC restrictions, so remove both capabilities to exercise preflight.
assert_unreadable_input() {
  local scope=$1 path=$2 expected_state=$3 phase="integration snapshot" output status
  [[ $scope == graphql ]] && phase="GraphQL snapshot"
  if output=$(docker run --rm --network none --user root \
    --cap-drop DAC_OVERRIDE --cap-drop DAC_READ_SEARCH -e M2T_SCOPE="$scope" -e M2T_MAGENTO_ROOT \
    -v "$tmp/src:/src:ro" -v "$tmp/app:/app" "$image" m2t-sync 2>&1); then
    echo "$scope unexpectedly synchronized unreadable $path" >&2
    exit 1
  else
    status=$?
  fi
  [[ $status -eq 78 && $output == *"$phase: cannot read required input $path;"* ]] \
    || { printf 'unexpected %s failure (%s): %s\n' "$scope" "$status" "$output" >&2; exit 1; }
  [[ $expected_state == "$(source_state)" ]] || { echo 'source changed on failure' >&2; exit 1; }
}
printf 'required input\n' >"$tmp/src/src/app/code/Sample/Locked.php"
chmod 600 "$tmp/src/src/app/code/Sample/Locked.php"
locked_state=$(source_state)
for scope in integration graphql; do
  assert_unreadable_input "$scope" src/app/code/Sample/Locked.php "$locked_state"
done
chmod 644 "$tmp/src/src/app/code/Sample/Locked.php"
chmod 600 "$tmp/src/src/composer.json"
locked_state=$(source_state)
for scope in integration graphql; do
  assert_unreadable_input "$scope" src/composer.json "$locked_state"
done
echo 'Both scopes exclude runtime files, remove stale copies and report unreadable required inputs'

# Reuse the same receiver; src remains a different, valid but unselected installation.
for root in backend/magento .; do
  app="$tmp/src/$root"
  mkdir -p "$app/app/etc" "$app/bin"
  mkdir -p "$app/dev/tests/api-functional/config"
  echo '<?php return [];' >"$app/dev/tests/api-functional/config/install-config-mysql.php.dist"
  echo '{}' >"$app/composer.json"
  touch "$app/bin/magento" "$app/app/bootstrap.php"
  echo "$root" >"$app/app/etc/config.php"
  echo private >"$app/app/etc/env.php"
  chmod 000 "$app/app/etc/env.php"
  mkdir -p "$tmp/src/fixtures"
  echo 'custom fixture' >"$tmp/src/fixtures/shop.sql"
  printf '{"version":1,"magento_root":"%s","graphql":{"dump":"fixtures/shop.sql"}}\n' "$root" >"$tmp/src/.m2t/config.json"
  m2t_select_worktree
  for scope in graphql unit integration; do
    run_sync "$scope"
    if [[ $scope == graphql ]]; then
      docker run --rm --network none -v "$tmp/src:/src:ro" -v "$tmp/app:/app:ro" "$image" php -r '
        require "/m2t/bin/m2t-phase-state.php";
        $inventory = fn($root) => M2tPhaseState::inventory($root, "graphql", "vendor", "database");
        if ($inventory("/app") !== $inventory("/src")) exit(1);
      '
    fi
    docker run --rm --network none --user root -v "$tmp/app:/app:ro" "$image" bash -ec '
      [[ $(cat /app/src/app/etc/config.php) == "$1" ]]
      [[ ! -e /app/src/app/etc/env.php && ! -e /app/src/src && ! -e /app/src/backend/magento ]]
      [[ ! -e /app/src/app/code/Sample/Source.php && ! -e /app/src/fixtures/shop.sql && ! -e /app/src/.m2t ]]
      [[ -f /app/.m2t-project/config.json ]]
      if [[ $2 == graphql ]]; then
        [[ -s /app/.m2t-project/env.php.template && $(cat /app/.m2t-project/dump.sql) == "custom fixture" ]]
      else
        [[ ! -e /app/.m2t-project/env.php.template && ! -e /app/.m2t-project/dump.sql ]]
      fi
    ' bash "$root" "$scope"
  done
done
echo 'Root and nested layouts isolate application, template and dump across receiver reuse'

core=$tmp/src/app/code/Magento/Store
mkdir -p "$core/etc" "$core/Nested/.git"
touch "$core/etc/module.xml" "$core/Nested/private.php" "$core/private.sql"
printf '{"version":1,"magento_root":".","graphql":{"dump":"app/code/Magento/Store/private.sql"}}\n' >"$tmp/src/.m2t/config.json"
m2t_select_worktree
run_sync integration
copied=$tmp/app/src/app/code/Magento/Store
[[ -f $copied/etc/module.xml && ! -e $copied/Nested && ! -e $copied/private.sql ]]
echo 'Integration copies source modules without nested checkouts or private inputs'
