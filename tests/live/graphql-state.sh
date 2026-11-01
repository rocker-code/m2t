#!/usr/bin/env bash
# Verify the image's baseline marker rejects partial/corrupt state before reuse.
set -euo pipefail
image=${1:?pass the candidate image}
tmp=$(mktemp -d /tmp/opencode/m2t-graphql-state.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
chmod 0755 "$tmp"
printf 'test baseline\n' >"$tmp/baseline.sql"
(cd "$tmp" && sha256sum baseline.sql >baseline.sha256)
printf '%064d\n' 0 >"$tmp/search.sha256"

valid() {
  docker run --rm --network none -v "$tmp:/m2t/state:ro" "$image" bash -c '
    state=/m2t/state
    eval "$(sed -n "/^baseline_valid() {$/,/^}$/p" /m2t/bin/m2t-graphql)"
    baseline_valid
  '
}
valid || { echo 'valid baseline rejected' >&2; exit 1; }
printf 'corrupted\n' >>"$tmp/baseline.sql"
if valid; then echo 'corrupt baseline accepted' >&2; exit 1; fi
printf 'test baseline\n' >"$tmp/baseline.sql"
printf 'invalid\n' >"$tmp/search.sha256"
if valid; then echo 'invalid search digest accepted' >&2; exit 1; fi
rm -- "$tmp/baseline.sha256"
if valid; then echo 'partial marker accepted' >&2; exit 1; fi
echo 'GraphQL baseline marker validation passed (valid, corrupt, partial)'
