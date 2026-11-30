#!/usr/bin/env bats

setup() {
  sql_proof=/m2t/bin/m2t-search-sql-proof.php
  baseline="$BATS_TEST_TMPDIR/baseline.sql"
  observed="$BATS_TEST_TMPDIR/live.sql"
  proof="$BATS_TEST_TMPDIR/proof.json"
  windows="$BATS_TEST_TMPDIR/windows.json"
  cp /code/tests/fixtures/graphql-search-proof.sql "$baseline"
  php "$sql_proof" snapshot "$baseline" '[1]' > "$proof"
  printf '%s\n' '[{"start":"2026-11-30 03:00:00","end":"2026-11-30 03:05:00"},{"start":"2026-11-30 03:10:00","end":"2026-11-30 03:20:00"}]' > "$windows"
}

partial_writes() {
  sed \
    -e "s/'valid','2026-11-30 02:00:00','old-hash'/'working','2026-11-30 03:00:01','old-hash'/" \
    -e "s/5,12,NULL,1,1,1,1,'2026-11-30 02:00:00'/5,12,NULL,1,1,1,0,'2026-11-30 03:00:20'/" \
    "$baseline" > "$observed"
}

compare() {
  php "$sql_proof" "$1" "$baseline" "$observed" "$proof" "$windows"
}

@test "a still-working indexer and a subset of committed query resets permit only partial recovery" {
  partial_writes
  run compare partial
  [ "$status" -eq 0 ]
  run compare complete
  [ "$status" -eq 78 ]
  [[ $output == *'unexpected catalogsearch indexer status'* ]]
}

@test "successful retry validates full SQL against the original proof and both recorded windows" {
  partial_writes
  sed -i \
    -e "s/'working','2026-11-30 03:00:01'/'valid','2026-11-30 03:12:00'/" \
    -e "s/13,NULL,1,1,1,-1,'2026-11-30 01:00:00'/13,NULL,1,1,1,0,'2026-11-30 03:11:40'/" \
    -e "s/),(2,'outro'/);\nINSERT INTO \`search_query\` VALUES (2,'outro'/" "$observed"
  run compare complete
  [ "$status" -eq 0 ]
  # Even valid state cannot be published when the reindex misses a target row.
  sed -i "s/13,NULL,1,1,1,0,'2026-11-30 03:11:40'/13,NULL,1,1,1,-1,'2026-11-30 01:00:00'/" "$observed"
  run compare complete
  [ "$status" -eq 78 ]
  [[ $output == *'did not clear its original processed queries'* ]]
}

@test "unapproved cell, other store, durable row or schema change fails before retry" {
  for mutation in 'protected-sku/changed-sku' 'trigger-body/changed-trigger' \
      'old-hash/changed-hash' '5,12,NULL/5,42,NULL' '0,3,NULL,2,1,1,1/0,3,NULL,2,1,1,0' \
      'AUTO_INCREMENT=48/AUTO_INCREMENT=49'; do
    partial_writes
    sed -i "s/$mutation/" "$observed"
    run compare partial
    [ "$status" -eq 78 ]
    [[ $output == *'unapproved SQL'* ]]
  done
}

@test "timestamp-only moves, timestamps outside an attempt and duplicate rows fail closed" {
  partial_writes
  sed -i "s/2026-11-30 03:00:20/2026-11-30 03:06:00/" "$observed"
  run compare partial
  [ "$status" -eq 78 ]
  [[ $output == *'outside recorded reindex attempt'* ]]
  partial_writes
  sed -i "s/13,NULL,1,1,1,-1,'2026-11-30 01:00:00'/13,NULL,1,1,1,-1,'2026-11-30 03:00:20'/" "$observed"
  run compare partial
  [ "$status" -eq 78 ]
  partial_writes
  sed -i "s/(3,'outra loja'/(2,'outra loja'/" "$observed"
  run compare partial
  [ "$status" -eq 78 ]
  [[ $output == *'duplicate typed row key'* ]]
}

@test "recording a substitute baseline cannot authorize a retry" {
  partial_writes
  sed -i "s/protected-sku/changed-sku/" "$baseline"
  run compare partial
  [ "$status" -eq 78 ]
  [[ $output == *'original SQL proof changed'* ]]
}
