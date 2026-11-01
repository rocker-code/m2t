#!/usr/bin/env bash
# Interrupted PHPUnit test modules are removed only in the functional snapshot.
set -euo pipefail
image=${1:?pass the candidate image}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-sync.XXXXXX)
cleanup() {
  docker run --rm --network none --user root -v "$tmp:/v" "$image" \
    chown -R "$(id -u):$(id -g)" /v >/dev/null 2>&1 || true
  rm -rf -- "$tmp"
}
trap cleanup EXIT
mkdir -p "$tmp/src/src/app/code/Rancho" "$tmp/app/src/app/code/Magento/TestModuleGraphQlQuery" \
  "$tmp/src/src/dev/tests/integration/tmp" "$tmp/src/src/generated" "$tmp/src/src/var" \
  "$tmp/app/src/generated" "$tmp/app/src/var" "$tmp/app/src/dev/tests/integration/tmp"
printf '{}\n' >"$tmp/src/src/composer.json"
printf '<?php // source\n' >"$tmp/src/src/app/code/Rancho/Source.php"
printf '<?php // interrupted fixture\n' >"$tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php"
source_hash=$(sha256sum "$tmp/src/src/app/code/Rancho/Source.php")
run_sync() {
  docker run --rm --network none --user root -e M2T_SCOPE="$1" \
    -v "$tmp/src:/src:ro" -v "$tmp/app:/app" "$image" m2t-sync
}
run_sync integration
[[ -e $tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php ]] \
  || { echo 'integration test-module exclusion changed' >&2; exit 1; }
run_sync graphql
[[ ! -e $tmp/app/src/app/code/Magento/TestModuleGraphQlQuery/registration.php ]] \
  || { echo 'interrupted GraphQL test module survived synchronization' >&2; exit 1; }
[[ -e $tmp/app/src/app/code/Rancho/Source.php ]] || exit 1
[[ $source_hash == "$(sha256sum "$tmp/src/src/app/code/Rancho/Source.php")" ]] || exit 1
echo 'GraphQL sync removed interrupted test modules; integration and source unchanged'
