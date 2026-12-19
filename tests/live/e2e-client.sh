#!/usr/bin/env bash
# Standalone CI consumer. The owning job finalizes even on nonzero client exit.
set -euo pipefail
project=$1 id=$2 adapter=$3
api() {
  m2t --worktree "$project" e2e "$@" --sandbox-id "$id" --json |
    jq -er --arg id "$id" --arg adapter "$adapter" --arg action "$1" '
      select(.version==1 and .action==$action and .sandbox_id==$id and .adapter==$adapter
        and .state=="ready" and .result=="ok" and .exit_code==0
        and .base_url!=null and .graphql_url==(.base_url+"graphql")) | .graphql_url'
}
url=$(api up --adapter "$adapter")
[[ $url == "$(api seed --scenario catalog)" ]]
[[ $url == "$(api status)" ]]
sku=$adapter-70
[[ ${FAIL_CLIENT:-false} != true ]] || sku=deliberate-mismatch
curl --noproxy '*' -fsS --max-time 30 -H 'Content-Type: application/json' \
  --data "$(jq -nc --arg sku "$adapter-70" '{query:"{products(filter:{sku:{eq:\"\($sku)\"}}){items{sku}}}"}')" "$url" |
  jq -e --arg sku "$sku" 'has("errors")==false and .data.products.items[0].sku==$sku'
[[ $url == "$(api reset)" ]]
