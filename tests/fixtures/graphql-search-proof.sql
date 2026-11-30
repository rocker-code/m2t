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
