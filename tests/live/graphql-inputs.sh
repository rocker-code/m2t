#!/usr/bin/env bash
# Classify edits against the actual phase inventory, using only disposable files.
set -euo pipefail
image=${1:?pass the candidate image}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-inputs.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
module=$tmp/shop/app/code/Sample/Example
mkdir -p "$module"/{etc,Test,Setup/Patch/Data} "$tmp/shop/bin" "$tmp/db" "$tmp/shop/dev/tests/api-functional/config"
touch "$tmp/shop/bin/magento" "$tmp/shop/app/bootstrap.php"
echo '{"name":"magento/magento2ce","version":"2.4.8-p5"}' >"$tmp/shop/composer.json"
echo '<?php return [];' >"$tmp/shop/dev/tests/api-functional/config/install-config-mysql.php.dist"
echo '<phpunit/>' >"$tmp/shop/dev/tests/api-functional/phpunit_graphql.xml.dist"
echo 'synthetic' >"$tmp/db/dump.sql"
"$(dirname "$0")/../../bin/m2t" --worktree "$tmp" init --json >/dev/null
echo '<?php class Business { public function run() {} }' >"$module/Business.php"
echo '<?php class ExampleTest {}' >"$module/Test/ExampleTest.php"
echo '<config/>' >"$module/etc/di.xml"
echo '<?php class Patch {}' >"$module/Setup/Patch/Data/Patch.php"
fingerprint() {
  docker run --rm --network none --user "$(id -u):$(id -g)" -v "$tmp:/fixture:ro" "$image" php -r '
    require "/m2t/bin/m2t-phase-state.php";
    echo M2tPhaseState::inventory("/fixture", "graphql", "vendor", "database")["readiness"];
  '
}
baseline=$(fingerprint)
[[ $baseline =~ ^[a-f0-9]{64}$ && $baseline == "$(fingerprint)" ]]
for file in Business.php Test/ExampleTest.php; do
  echo '// body edit' >>"$module/$file"
  [[ $baseline == "$(fingerprint)" ]]
done
for file in etc/di.xml Setup/Patch/Data/Patch.php; do
  echo ' ' >>"$module/$file"
  changed=$(fingerprint)
  [[ $baseline != "$changed" ]]
  baseline=$changed
done
echo 'GraphQL fingerprint classification passed (unchanged, business/test, DI, patch)'
