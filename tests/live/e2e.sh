#!/usr/bin/env bash
# Opt-in only. Use clean, disposable, pinned Git roots in private executor state.
set -euo pipefail
: "${M2T_RUNNER_IMAGE:?candidate}" "${XDG_STATE_HOME:?isolated state}"
project=$(realpath -e "$1")
adapter=$2 revision=$3 id=$4
[[ $adapter == demo || $adapter == rancho ]]
[[ $(git -C "$project" rev-parse HEAD) == "$revision" && -f $project/.m2t/e2e/$adapter/adapter.json ]]
[[ $id =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$ ]]
checkout() {
  local changes
  changes=$(git --no-optional-locks -C "$project" status --porcelain --ignored --untracked-files=all) || return 1
  [[ -z $changes && $(git -C "$project" rev-parse HEAD) == "$revision" ]] || return 1
  # Git verifies contents against the pin; also compare every path's mode and owner.
  find "$project" -path "$project/.git" -prune -o -printf '%y:%m:%U:%G:%p\0' |
    LC_ALL=C sort -z | sha256sum
}
api() {
  m2t --worktree "$project" e2e "$@" --sandbox-id "$id" --json </dev/null
}
ready() {
  api "$@" | jq -er --arg id "$id" --arg a "$adapter" --arg op "$1" '
    select(.version==1 and .action==$op and .sandbox_id==$id and .adapter==$a and
      .result=="ok" and .exit_code==0 and .state=="ready" and
      (.base_url|test("^http://127\\.0\\.0\\.1:[0-9]+/$")) and .graphql_url==(.base_url+"graphql")) | .graphql_url'
}
query() {
  curl --noproxy '*' -fsS --max-time 30 -H 'Content-Type: application/json' \
    --data "$(jq -nc --arg query "$1" '{query:$query}')" "$url"
}
product() {
  query "{products(filter:{sku:{eq:\"$adapter-70\"}}){items{sku}}}" |
    jq -e --argjson count "$1" 'has("errors")==false and (.data.products.items|length)==$count'
}
expect_error() {
  local reason=$1 reply rc=0
  shift
  reply=$(api "$@") || rc=$?
  ((rc>0))
  jq -e --arg reason "$reason" --argjson rc "$rc" '
    .error_code==$reason and .exit_code==$rc and .result=="error" and
    .base_url==null and .graphql_url==null and .guidance!=null' <<<"$reply"
}
finish() {
  local status=$? cleanup=0 after
  api down --yes || cleanup=$?
  if ((cleanup)); then
    echo "E2E cleanup failed for $id: $cleanup" >&2
    ((status)) || status=$cleanup
  fi
  if ! after=$(checkout) || [[ $after != "$before" ]]; then
    echo "E2E checkout contents, permissions or ownership changed" >&2
    ((status)) || status=1
  fi
  exit "$status"
}
before=$(checkout)
api status | jq -e '.state=="stopped"'
trap finish EXIT
url=$(ready up --adapter "$adapter")
echo "prepared $adapter $revision $id $url"
product 0
expect_error unknown_scenario seed --scenario missing
[[ $(ready seed --scenario catalog) == "$url" ]]
product 1
cart=$(query 'mutation {createEmptyCart}' | jq -er '.data.createEmptyCart | select(length>0)')
[[ $(ready up --adapter "$adapter") == "$url" ]]
[[ $(ready status) == "$url" ]]
product 1
query "{cart(cart_id:\"$cart\"){id}}" | jq -e --arg id "$cart" '.data.cart.id==$id'
[[ $(ready reset) == "$url" ]]
product 0
query "{cart(cart_id:\"$cart\"){id}}" | jq -e '.data.cart==null and (.errors|length)>0'
if [[ $adapter == demo ]]; then
  expect_error seed_failed seed --scenario partial
  expect_error recovery_required status
  expect_error recovery_required up --adapter "$adapter"
  if query '{storeConfig{store_code}}' >/dev/null 2>&1; then exit 1; fi
  [[ $(ready reset) == "$url" ]]
fi
[[ $(ready seed --scenario catalog) == "$url" ]]
product 1
api down --dry-run | jq -e '.preview.database and .state=="ready"'
api down --yes | jq -e '.state=="stopped"'
if query '{storeConfig{store_code}}' >/dev/null 2>&1; then exit 1; fi
api status | jq -e '.state=="stopped"'
echo "E2E $adapter repeat and recovery passed; finalizer checks idempotence"
