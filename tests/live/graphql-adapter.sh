#!/usr/bin/env bash
# Exercise the image's actual Rancho template renderer without starting Magento/services.
set -euo pipefail
image=${1:?pass the candidate image tag or digest}
worktree=${2:?pass the pinned Rancho test worktree}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-adapter.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/src/app/etc"
template="$worktree/src/app/etc/env.php.template"
[[ -s $template ]] || { echo 'missing Rancho template' >&2; exit 1; }

render() {
  docker run --rm --network none --user root -v "$tmp:/app" \
    -e M2T_DB_HOST=m2t-database -e M2T_DB_NAME=test -e M2T_DB_USER=test -e M2T_DB_PASSWORD=test \
    "$image" bash -c '
    source /m2t/bin/m2t-lib.sh
    src=/app/src
    eval "$(sed -n "/^render_env() {$/,/^}$/p" /m2t/bin/m2t-graphql)"
    render_env
  '
}

cp -- "$template" "$tmp/src/app/etc/env.php.template"
render
[[ -s $tmp/src/app/etc/env.php ]] || exit 1
rm -f -- "$tmp/src/app/etc/env.php"

# An input the adapter does not define must not materialize even a partial config.
sed -i 's/${MAGENTO_DB_HOST}/${UNDECLARED_HOST}/' "$tmp/src/app/etc/env.php.template"
if render >"$tmp/unresolved.log" 2>&1; then
  echo 'unresolved placeholder accepted' >&2; exit 1
fi
grep -q 'unsafe/unresolved template placeholder' "$tmp/unresolved.log"
[[ ! -e $tmp/src/app/etc/env.php ]] || exit 1

# A literal external host is forbidden even if the allowed substitutions are present.
cp -- "$template" "$tmp/src/app/etc/env.php.template"
sed -i "s/'\${MAGENTO_DB_HOST}:\${MAGENTO_DB_PORT}'/'external.example:3306'/" "$tmp/src/app/etc/env.php.template"
if render >"$tmp/unsafe.log" 2>&1; then
  echo 'external database host accepted' >&2; exit 1
fi
grep -q 'unsafe adapter service endpoint' "$tmp/unsafe.log"
[[ ! -e $tmp/src/app/etc/env.php ]] || exit 1

cp -- "$template" "$tmp/src/app/etc/env.php.template"
sed -i 's/${MAGENTO_CRYPT_KEY}/literal-production-key/' "$tmp/src/app/etc/env.php.template"
if render >"$tmp/secret.log" 2>&1; then
  echo 'unapproved crypt key accepted' >&2; exit 1
fi
grep -q 'unsafe adapter test-only configuration' "$tmp/secret.log"
[[ ! -e $tmp/src/app/etc/env.php ]] || exit 1
echo 'Rancho adapter template validation passed (valid, unresolved, external endpoint, literal secret)'
