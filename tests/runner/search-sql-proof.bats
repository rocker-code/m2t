#!/usr/bin/env bats

setup() {
  sql_proof=/m2t/bin/m2t-search-sql-proof.php
  baseline="$BATS_TEST_TMPDIR/baseline.sql"
  observed="$BATS_TEST_TMPDIR/live.sql"
  proof="$BATS_TEST_TMPDIR/proof.json"
  windows="$BATS_TEST_TMPDIR/windows.json"
  cat > "$baseline" <<'SQL'
CREATE TABLE `indexer_state` (
  `state_id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `indexer_id` varchar(255) DEFAULT NULL,
  `status` varchar(16) DEFAULT 'invalid',
  `updated` datetime DEFAULT NULL,
  `hash_config` varchar(32) NOT NULL,
  PRIMARY KEY (`state_id`),
  KEY `INDEXER_STATE_INDEXER_ID` (`indexer_id`)
) ENGINE=InnoDB AUTO_INCREMENT=48;
--
-- Dumping data for table `indexer_state`
--
LOCK TABLES `indexer_state` WRITE;
/*!40000 ALTER TABLE `indexer_state` DISABLE KEYS */;
INSERT INTO `indexer_state` VALUES (1,'catalogsearch_fulltext','valid','2026-11-30 02:00:00','old-hash'),(8,'catalog_product_price','valid','2026-11-30 02:00:00','price-hash');
/*!40000 ALTER TABLE `indexer_state` ENABLE KEYS */;
UNLOCK TABLES;
CREATE TABLE `search_query` (
  `query_id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `query_text` varchar(255) DEFAULT NULL,
  `num_results` int(10) unsigned NOT NULL DEFAULT 0,
  `popularity` int(10) unsigned NOT NULL DEFAULT 0,
  `redirect` varchar(255) DEFAULT NULL,
  `store_id` smallint(5) unsigned NOT NULL DEFAULT 0,
  `display_in_terms` smallint(6) NOT NULL DEFAULT 1,
  `is_active` smallint(6) DEFAULT 1,
  `is_processed` smallint(6) DEFAULT 0,
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`query_id`)
) ENGINE=InnoDB AUTO_INCREMENT=11;
--
-- Dumping data for table `search_query`
--
LOCK TABLES `search_query` WRITE;
/*!40000 ALTER TABLE `search_query` DISABLE KEYS */;
INSERT INTO `search_query` VALUES (1,'caixa \'(g)\', gado\\leite',5,12,NULL,1,1,1,1,'2026-11-30 02:00:00'),(2,'outro',3,13,NULL,1,1,1,-1,'2026-11-30 01:00:00'),(3,'outra loja',0,3,NULL,2,1,1,1,'2026-11-30 02:00:00'),(4,'sem flag',2,3,NULL,1,1,1,NULL,'2026-11-30 02:00:00'),(5,'ja limpo',2,3,NULL,1,1,1,0,'2026-11-30 02:00:00');
/*!40000 ALTER TABLE `search_query` ENABLE KEYS */;
UNLOCK TABLES;
INSERT INTO `catalog_product_entity` VALUES (34,'protected-sku');
CREATE TRIGGER `save_catalog` BEFORE UPDATE ON `catalog_product_entity` FOR EACH ROW SET @sentinel = 'trigger-body';
SQL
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
