#!/usr/bin/env bash
# Semantic readiness without Magento: valid GraphQL, error envelope and unavailable endpoint.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
image=${1:-m2t-runner:dev}
docker run --rm --network none "$image" bash -c '
  set -e
  status=0
  M2T_GRAPHQL_PROBE_TIMEOUT=1 m2t-graphql-probe http://127.0.0.1:8080/graphql && status=0 || status=$?
  [ "$status" -eq 69 ]
'
for response in valid invalid; do
  docker run --rm --network none \
    -e "PROBE_RESPONSE=$response" \
    -v "$root/tests/runner/graphql-probe-router.php:/tmp/router.php:ro" \
    "$image" bash -c '
      set -e
      php -S 127.0.0.1:8080 /tmp/router.php >/tmp/http.log 2>&1 &
      server=$!
      trap "kill $server 2>/dev/null || true" EXIT
      sleep 1
      status=0
      M2T_GRAPHQL_PROBE_TIMEOUT=1 m2t-graphql-probe http://127.0.0.1:8080/graphql || status=$?
      if [ "$PROBE_RESPONSE" = valid ]; then [ "$status" -eq 0 ]; else [ "$status" -eq 69 ]; fi
    '
done
echo 'GraphQL probe smoke passed (valid, error envelope, unreachable)'
