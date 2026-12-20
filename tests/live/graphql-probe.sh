#!/usr/bin/env bash
# Exercise the real private DNS alias, listener and semantic HTTP probe.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
image=${1:-m2t-runner:dev}
network=$(docker network create --internal "m2t-probe-$$-$RANDOM")
server=''
cleanup() {
  if [[ -n $server ]]; then docker rm -f "$server" >/dev/null; fi
  docker network rm "$network" >/dev/null
}
trap cleanup EXIT
before=$(sha256sum /etc/hosts)
for response in unreachable valid invalid redirect missing; do
  if [[ $response != unreachable ]]; then
    server=$(docker run -d --network "$network" --network-alias m2t.test \
      -e "PROBE_RESPONSE=$response" -v "$root/tests/runner/graphql-probe-router.php:/tmp/router.php:ro" \
      "$image" php -S m2t.test:8080 /tmp/router.php)
    [[ -z $(docker port "$server") ]]
  fi
  status=0
  docker run --rm --network "$network" -e M2T_GRAPHQL_PROBE_TIMEOUT=2 "$image" m2t-graphql-probe || status=$?
  if [[ $response == valid ]]; then [[ $status == 0 ]]; else [[ $status == 69 ]]; fi
  if [[ -n $server ]]; then
    docker rm -f "$server" >/dev/null
    server=''
  fi
done
[[ $(sha256sum /etc/hosts) == "$before" ]]
echo 'Private m2t.test GraphQL probe passed; no published ports or host-file changes'
