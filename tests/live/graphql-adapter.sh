#!/usr/bin/env bash
# Exercise the matching CLI and image with disposable project inputs only.
set -euo pipefail
image=${1:?pass the candidate image}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-render.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/src/app/etc" "$tmp/src/bin"
touch "$tmp/src/bin/magento" "$tmp/src/app/bootstrap.php"
echo '{"name":"magento/magento2ce","version":"2.4.8-p5"}' >"$tmp/src/composer.json"
"$(dirname "$0")/../../bin/m2t" --worktree "$tmp" init --json >/dev/null
template=$tmp/.m2t/templates/env.php.template
render() {
  docker run --rm --network none --user "$(id -u):$(id -g)" -v "$tmp:/app" \
    -e M2T_DB_HOST=m2t-database -e M2T_DB_NAME=test -e M2T_DB_USER=test -e M2T_DB_PASSWORD=test \
    "$image" php /m2t/bin/m2t-render-env.php graphql /app/input.php /app/src/app/etc/env.php
}
cp "$template" "$tmp/input.php"
render
docker run --rm --network none -v "$tmp:/app:ro" --user "$(id -u):$(id -g)" "$image" php -r '
  $source=require "/app/input.php";
  $rendered=require "/app/src/app/etc/env.php";
  if ($source["crypt"]["key"] !== $rendered["crypt"]["key"] ||
      $rendered["db"]["connection"]["default"]["dbname"] !== "test" ||
      $rendered["downloadable_domains"] !== ["m2t.test"] ||
      (fileperms("/app/src/app/etc/env.php") & 0777) !== 0600) exit(1);
'
rm "$tmp/src/app/etc/env.php"
for value in '${UNDECLARED_HOST}' external.invalid; do
  sed "s/\${MAGENTO_DB_HOST}/$value/g" "$template" >"$tmp/input.php"
  status=0
  render >"$tmp/output" 2>&1 || status=$?
  [[ $status == 78 && ! -e $tmp/src/app/etc/env.php ]]
  grep -q 'unsafe or unresolved' "$tmp/output"
  if grep -q 'base64:' "$tmp/output"; then exit 1; fi
done
echo 'GraphQL rendering preserves the project key and refuses unknown placeholders and external hosts'
