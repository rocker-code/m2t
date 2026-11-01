#!/usr/bin/env bash
# The search hygiene proof must detect changed documents and fail closed on incomplete reads.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
image=${1:-m2t-runner:dev}
tmp=$(mktemp -d "${TMPDIR:-/tmp}/m2t-search-digest.XXXXXX")
trap 'rm -f "$tmp"/normal "$tmp"/altered "$tmp"/mapping "$tmp"/large "$tmp"/http "$tmp"/refresh-http "$tmp"/refresh-shards; rmdir "$tmp"' EXIT
for variant in normal altered mapping large http refresh-http refresh-shards; do
  case $variant in
    normal) sku=A fault= ;;
    altered) sku=B fault= ;;
    mapping) sku=A fault=mapping ;;
    large) sku=A fault=large ;;
    http) sku=A fault=http ;;
    refresh-http|refresh-shards) sku=A fault=$variant ;;
  esac
  docker run --rm --add-host search:127.0.0.1 -e SKU="$sku" -e SEARCH_FAULT="$fault" \
    -v "$root/runner/bin/m2t-search-digest:/tmp/digest:ro" \
    -v "$root/tests/runner/graphql-search-router.php:/tmp/router.php:ro" "$image" bash -c '
      php -S 0.0.0.0:9200 /tmp/router.php >/tmp/server.log 2>&1 &
      trap "kill $! 2>/dev/null || true" EXIT
      sleep 1
      status=0
      php /tmp/digest >/tmp/digest.out || status=$?
      case $SEARCH_FAULT in
        large|http|refresh-http|refresh-shards) [ "$status" -eq 69 ] ;;
        *) [ "$status" -eq 0 ] && [ -s /tmp/digest.out ] && cat /tmp/digest.out ;;
      esac
    ' >"$tmp/$variant"
done
[[ $(cat "$tmp/normal") != "$(cat "$tmp/altered")" ]]
[[ $(cat "$tmp/normal") != "$(cat "$tmp/mapping")" ]]
echo 'functional search digest smoke passed'
