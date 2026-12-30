#!/usr/bin/env bash
# Verify the image's baseline marker rejects partial/corrupt state before reuse.
set -euo pipefail
image=${1:?pass the candidate image}
tmp=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-graphql-state.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
chmod 0755 "$tmp"
printf 'test baseline\n' >"$tmp/baseline.sql"
(cd "$tmp" && sha256sum baseline.sql >baseline.sha256)
printf '%064d\n' 0 >"$tmp/search.sha256"

valid() {
  docker run --rm --network none -v "$tmp:/m2t/state:ro" "$image" bash -euc '
    source /m2t/bin/m2t-graphql-baseline.sh
    state=/m2t/state
    baseline_valid
  '
}
reject() {
  if valid; then echo "$1 accepted" >&2; exit 1; fi
}
reject 'legacy baseline without policy'
(
  cd "$tmp"
  docker run --rm --network none "$image" bash -ec '
    source /m2t/bin/m2t-graphql-baseline.sh
    m2t_graphql_baseline_manifest "$1" <(printf "%064d\n" 0)
  ' bash "$(sha256sum baseline.sql | cut -d' ' -f1)" >baseline.attestation
)
valid || { echo 'valid baseline rejected' >&2; exit 1; }
cp "$tmp/baseline.attestation" "$tmp/original.attestation"
sed -i 's/realtime-v1/realtime-v0/' "$tmp/baseline.attestation"
reject 'incompatible policy'
cp "$tmp/original.attestation" "$tmp/baseline.attestation"
printf 'corrupted\n' >>"$tmp/baseline.sql"
reject 'corrupt SQL baseline'
(cd "$tmp" && sha256sum baseline.sql >baseline.sha256)
reject 'SQL/checksum from a different publication'
printf 'test baseline\n' >"$tmp/baseline.sql"
(cd "$tmp" && sha256sum baseline.sql >baseline.sha256)
printf '%064d\n' 1 >"$tmp/search.sha256"
reject 'well-formed digest from a different publication'
printf 'invalid\n' >"$tmp/search.sha256"
reject 'invalid search digest'
printf '%064d\n' 0 >"$tmp/search.sha256"
rm -- "$tmp/baseline.sha256"
reject 'partial marker'
# A valid marker does not attest to the current database or search contents.
chmod 0777 "$tmp"
printf 'test baseline\n' >"$tmp/baseline.sql"
printf '%064d\n' 0 >"$tmp/search.sha256"
for case_name in clean db-drift search-drift dump-failed; do
  if docker run --rm --network none -e CASE_NAME="$case_name" -v "$tmp:/m2t/state" "$image" bash -c '
    state=/m2t/state
    eval "$(sed -n "/^clean_state() {$/,/^}$/p" /m2t/bin/m2t-graphql)"
    dbdump() {
      [[ $CASE_NAME != dump-failed ]] || return 1
      if [[ $CASE_NAME == db-drift ]]; then printf "dirty database\n"; else printf "test baseline\n"; fi
    }
    m2t-search-digest() {
      if [[ $CASE_NAME == search-drift ]]; then printf "%064d\n" 1; else printf "%064d\n" 0; fi
    }
    clean_state; result=$?
    [[ ! -e $state/reuse-db.tmp && ! -e $state/reuse-search.tmp ]]
    exit "$result"
  '; then
    [[ $case_name == clean ]] || { echo "accepted $case_name" >&2; exit 1; }
  else
    [[ $case_name != clean ]] || { echo 'rejected clean live state' >&2; exit 1; }
    [[ ! -e $tmp/reuse-db.tmp && ! -e $tmp/reuse-search.tmp ]]
  fi
done
echo 'GraphQL baseline marker and live-state validation passed'
