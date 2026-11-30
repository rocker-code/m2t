#!/usr/bin/env bats

setup() {
  export M2T_HTTP_QUIESCED=1 M2T_ENVIRONMENT_DIGEST=$(printf '%064d' 1) M2T_DB_ID=$(printf '%064d' 2)
  export M2T_SEARCH_SOURCE_FINGERPRINT=sha256:$(printf '%064d' 3)
  scratch=$BATS_TEST_TMPDIR
  export state="$scratch/state" src=/fixture M2T_PHASE_INPUTS="$scratch/inputs"
  mkdir -p "$state"
  cat > "$scratch/probe-helpers.sh" <<'SH'
source /m2t/bin/m2t-graphql-baseline.sh
source /m2t/bin/m2t-graphql-search-transition.sh
dbdump() { cat "$state/live"; }
m2t_error() { printf '%s\n' "$*" >&2; }
m2t_phase_init() { printf 'exact-snapshot\n' > "$M2T_PHASE_INPUTS"; }
m2t_phase_recheck() { :; }
m2t_graphql_modes_valid() { :; }
m2t_graphql_verify_application() { :; }
m2t_graphql_search_observe() { printf '{"stores":[1],"state_id":1,"status":"valid"}\n'; }
render_env() { :; }
mark() { printf '%s\n' "$1" > "$state/phase"; }
sql() {
    if [[ $* == *information_schema.EVENTS* ]]; then
        if [[ -f $state/events ]]; then cat "$state/events"; else printf '0\n'; fi
    else
        cat "$state/clock"
    fi
}
clean_state() { cmp -s "$state/baseline.sql" "$state/live"; }
m2t-search-digest() { printf '%064d\n' 3; }
curl() { printf '[{"alias":"m2t_functional_product_1","index":"m2t_functional_product_1_v1"}]\n'; }
php() {
    if [[ ${3:-} == /m2t/bin/m2t-catalogsearch-reindex.php ]]; then
        sed -i -e "s/'working','2026-11-30 03:00:01'/'valid','2026-11-30 03:11:00'/" \
               -e "s/13,NULL,1,1,1,-1,'2026-11-30 01:00:00'/13,NULL,1,1,1,0,'2026-11-30 03:11:00'/" "$state/live"
        printf '2026-11-30 03:12:00\n' > "$state/clock"
        if [[ ${ADD_EVENT_DURING_REINDEX:-0} == 1 ]]; then printf '1\n' > "$state/events"; fi
    else
        command php "$@"
    fi
}
SH
  cp /code/tests/fixtures/graphql-search-proof.sql "$state/live"
  source "$scratch/probe-helpers.sh"
  m2t_graphql_capture_baseline
  mark READY
  printf '2026-11-30 03:00:00\n' > "$state/clock"
  id=$(printf '%032d' 1)
}
step() {
  bash -euc 'source "$1"; m2t_graphql_search_transition "$2" "$3"' - "$scratch/probe-helpers.sh" "$1" "$id"
}

@test "GraphQL proof survives interrupted writes, rejects drift and republishes the observed SQL" {
  step search-prove
  original=$(sha256sum "$state/search-transition/original.sql")
  m2t_graphql_search_window open "$state/search-transition"
  sed -i -e "s/'valid','2026-11-30 02:00:00','old-hash'/'working','2026-11-30 03:00:01','old-hash'/" \
         -e "s/5,12,NULL,1,1,1,1,'2026-11-30 02:00:00'/5,12,NULL,1,1,1,0,'2026-11-30 03:00:20'/" "$state/live"
  printf '2026-11-30 03:05:00\n' > "$state/clock"
  step search-prove
  if M2T_SEARCH_SOURCE_FINGERPRINT=sha256:$(printf '%064d' 4) step search-prove; then
    echo 'unexpectedly authorized a different source snapshot' >&2
    exit 1
  fi
  [[ $(sha256sum "$state/search-transition/original.sql") == "$original" ]]
  [[ $(cat "$state/search-transition/windows.json") == '[{"start":"2026-11-30 03:00:00","end":"2026-11-30 03:05:00"}]' ]]
  cp "$state/live" "$state/allowed"
  sed -i s/protected-sku/changed-sku/ "$state/live"
  if step search-prove; then echo 'unexpectedly authorized drift' >&2; exit 1; fi
  [[ $(cat "$state/phase") == PREPARING ]]
  mv "$state/allowed" "$state/live"
  printf '2026-11-30 03:10:00\n' > "$state/clock"
  step search-reindex
  [[ $(cat "$state/phase") == PREPARING ]]
  cmp "$state/baseline.sql" "$state/live"
  m2t_graphql_search_commit "$id"
  [[ $(cat "$state/phase") == READY ]]
  [[ $(cut -d' ' -f1 <<< "$original") == "$(sha256sum "$state/search-transition-$id/original.sql" | cut -d' ' -f1)" ]]
  step search-prove
  [[ $(cat "$state/phase") == PREPARING ]]
  [[ $(sha256sum "$state/search-transition/original.sql") == "$original" ]]
}

@test "reservation cancellation requires quiescence and no active, staged or completed runner proof" {
  m2t_graphql_search_cancel_check "$id"
  M2T_HTTP_QUIESCED=0 run m2t_graphql_search_cancel_check "$id"
  [ "$status" -eq 78 ]
  mkdir "$state/.search-proof.partial"
  run m2t_graphql_search_cancel_check "$id"
  [ "$status" -ne 0 ]
  rmdir "$state/.search-proof.partial"
  step search-prove
  run m2t_graphql_search_cancel_check "$id"
  [ "$status" -eq 78 ]
  mv "$state/search-transition" "$state/search-transition-$id"
  run m2t_graphql_search_cancel_check "$id"
  [ "$status" -eq 78 ]
}

@test "legacy dump with live omitted events cannot authorize search mutation or reindex retry" {
  printf '1\n' > "$state/events"
  run step search-prove
  [ "$status" -eq 78 ]
  [[ $output == *"cannot attest database events"* ]]
  [[ $(cat "$state/phase") == READY ]]
  [[ ! -e $state/search-transition ]]
  rm "$state/events"
  step search-prove
  printf '1\n' > "$state/events"
  run step search-reindex
  [ "$status" -eq 78 ]
  [[ $(cat "$state/phase") == PREPARING ]]
  [[ ! -e $state/search-transition/complete ]]
}

@test "event appearing during native reindex prevents publication of the observed dump" {
  step search-prove
  printf '2026-11-30 03:10:00\n' > "$state/clock"
  before=$(sha256sum "$state/baseline.sql")
  ADD_EVENT_DURING_REINDEX=1 run step search-reindex
  [ "$status" -eq 78 ]
  [[ $output == *"cannot attest database events"* ]]
  [[ $(sha256sum "$state/baseline.sql") == "$before" ]]
  [[ $(cat "$state/phase") == PREPARING ]]
  [[ ! -e $state/search-transition/complete ]]
}
