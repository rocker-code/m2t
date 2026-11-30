<?php
declare(strict_types=1);

/**
 * Compare complete mariadb-dump evidence without executing SQL. Only rows
 * within the two identified data sections are tokenized. Their field tokens,
 * order and multiplicity are retained; all other bytes (including DDL) must
 * match. Dump-client batching within those two sections can vary with row size.
 */
final class M2tSearchSqlProof
{
    private const Columns = [
        'indexer_state' => [
            'state_id' => 'int(10) unsigned',
            'indexer_id' => 'varchar(255)',
            'status' => 'varchar(16)',
            'updated' => 'datetime',
            'hash_config' => 'varchar(32)',
        ],
        'search_query' => [
            'query_id' => 'int(10) unsigned',
            'query_text' => 'varchar(255)',
            'num_results' => 'int(10) unsigned',
            'popularity' => 'int(10) unsigned',
            'redirect' => 'varchar(255)',
            'store_id' => 'smallint(5) unsigned',
            'display_in_terms' => 'smallint(6)',
            'is_active' => 'smallint(6)',
            'is_processed' => 'smallint(6)',
            'updated_at' => 'timestamp',
        ],
    ];

    private static function tuples($stream, string $line, int $position, int $width): Generator
    {
        $separator = $line[$position++] ?? null;
        if ($separator !== ' ' && $separator !== "\n") {
            throw new RuntimeException('invalid data statement prefix');
        }
        do {
            // MariaDB clients emit both inline and newline-wrapped extended
            // INSERTs. The newline is structural only between row tuples.
            if (substr($line, $position) === "\n" || $separator === "\n") {
                $line = fgets($stream);
                $position = 0;
                if ($line === false) {
                    throw new RuntimeException('incomplete multiline data statement');
                }
            }
            if (($line[$position++] ?? null) !== '(') {
                throw new RuntimeException('expected dump row');
            }
            $row = [];
            for ($i = 0; $i < $width; $i++) {
                if (!preg_match('/\G(?:\'(?:[^\'\\\\]|\\\\.)*\'|NULL|-?[0-9]+)/s', $line, $match, 0, $position)) {
                    throw new RuntimeException('unrecognized typed dump cell');
                }
                $token = $match[0];
                $row[] = $token;
                $position += strlen($token);
                if (($line[$position++] ?? null) !== ($i + 1 === $width ? ')' : ',')) {
                    throw new RuntimeException('dump row column count mismatch');
                }
            }
            yield $row;
            $separator = $line[$position++] ?? null;
        } while ($separator === ',');
        if ($separator !== ';' || substr($line, $position) !== "\n") {
            throw new RuntimeException('invalid data statement terminator');
        }
    }

    private static function rows(string $path): Generator
    {
        $stream = fopen($path, 'rb');
        if (!$stream) {
            throw new RuntimeException('missing SQL dump');
        }
        $schema = [];
        $seenData = [];
        $seenIds = [];
        $table = null;
        try {
            while (($line = fgets($stream)) !== false) {
                foreach (self::Columns as $name => $columns) {
                    if ($line === "CREATE TABLE `$name` (\n") {
                        if (isset($schema[$name]) || $table !== null) {
                            throw new RuntimeException('ambiguous allowed table schema');
                        }
                        yield ['bytes', $line];
                        foreach ($columns as $column => $type) {
                            $definition = fgets($stream);
                            if ($definition === false || !str_starts_with($definition, "  `$column` $type ")) {
                                throw new RuntimeException('unexpected allowed table column schema');
                            }
                            yield ['bytes', $definition];
                        }
                        $primary = array_key_first($columns);
                        $definition = fgets($stream);
                        if ($definition === false || !preg_match('/\A  PRIMARY KEY \(`' . $primary . '`\),?\n\z/', $definition)) {
                            throw new RuntimeException('missing expected allowed table primary key');
                        }
                        yield ['bytes', $definition];
                        $schema[$name] = true;
                        continue 2;
                    }
                    if ($line === "-- Dumping data for table `$name`\n") {
                        if (!isset($schema[$name]) || isset($seenData[$name]) || $table !== null) {
                            throw new RuntimeException('ambiguous allowed table data section');
                        }
                        $seenData[$name] = true;
                        $table = $name;
                        yield ['bytes', $line];
                        continue 2;
                    }
                }
                if ($table !== null) {
                    $prefix = "INSERT INTO `$table` VALUES";
                    if (str_starts_with($line, $prefix)) {
                        foreach (self::tuples($stream, $line, strlen($prefix), count(self::Columns[$table])) as $row) {
                            $id = self::unsigned($row[0], 4294967295);
                            if (isset($seenIds[$table][$id])) {
                                throw new RuntimeException('duplicate typed row key');
                            }
                            $seenIds[$table][$id] = true;
                            yield [$table, $row];
                        }
                        continue;
                    }
                    if ($line === "UNLOCK TABLES;\n") {
                        $table = null;
                    } elseif (!in_array($line, [
                        "--\n", "\n", "LOCK TABLES `$table` WRITE;\n",
                        "/*!40000 ALTER TABLE `$table` DISABLE KEYS */;\n",
                        "/*!40000 ALTER TABLE `$table` ENABLE KEYS */;\n",
                    ], true)) {
                        throw new RuntimeException('unrecognized allowed table data framing');
                    }
                }
                yield ['bytes', $line];
            }
            if (!feof($stream) || $table !== null || count($seenData) !== count(self::Columns)) {
                throw new RuntimeException('incomplete deterministic SQL dump');
            }
        } finally {
            fclose($stream);
        }
    }

    private static function unsigned(string $token, int $max): int
    {
        if (!preg_match('/\A(?:0|[1-9][0-9]{0,9})\z/', $token) || (int)$token > $max) {
            throw new RuntimeException('unsupported unsigned SQL key');
        }
        return (int)$token;
    }

    private static function timestamp(string $cell): string
    {
        if (!preg_match("/\\A'([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2})'\\z/", $cell, $match)) {
            throw new RuntimeException('unsupported SQL timestamp');
        }
        $date = DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $match[1], new DateTimeZone('UTC'));
        if (!$date || $date->format('Y-m-d H:i:s') !== $match[1]) {
            throw new RuntimeException('invalid SQL timestamp');
        }
        return $match[1];
    }

    private static function inWindow(string $token, array $windows): bool
    {
        $stamp = self::timestamp($token);
        foreach ($windows as $attempt) {
            if ($stamp >= $attempt['start'] && $stamp <= $attempt['end']) {
                return true;
            }
        }
        return false;
    }

    public static function snapshot(string $baseline, array $stores): array
    {
        if ($stores !== array_values(array_unique($stores, SORT_REGULAR)) || !$stores) {
            throw new RuntimeException('missing or ambiguous processed store dimensions');
        }
        foreach ($stores as $store) {
            if (!is_int($store) || $store < 0 || $store > 65535) {
                throw new RuntimeException('unsupported processed store key');
            }
        }
        $indexer = null;
        $queries = [];
        foreach (self::rows($baseline) as [$table, $row]) {
            if ($table === 'indexer_state' && $row[1] === "'catalogsearch_fulltext'") {
                if ($indexer !== null || $row[2] !== "'valid'") {
                    throw new RuntimeException('expected exactly one valid catalogsearch indexer row');
                }
                $indexer = [(int)$row[0], $row[2], self::timestamp($row[3])];
            }
            if ($table === 'search_query' && in_array(self::unsigned($row[5], 65535), $stores, true)
                && !in_array($row[8], ['0', 'NULL'], true)) {
                if (!preg_match('/\A-?[1-9][0-9]*\z/', $row[8])
                    || (int)$row[8] < -32768 || (int)$row[8] > 32767) {
                    throw new RuntimeException('unsupported original query processing flag');
                }
                $queries[] = [(int)$row[0], (int)$row[5], (int)$row[8], self::timestamp($row[9])];
            }
        }
        if ($indexer === null) {
            throw new RuntimeException('missing valid catalogsearch index state');
        }
        return ['sha256' => hash_file('sha256', $baseline), 'stores' => $stores, 'indexer' => $indexer, 'queries' => $queries];
    }

    public static function verify(string $baseline, string $live, array $proof, array $windows, bool $complete): void
    {
        if (self::snapshot($baseline, $proof['stores']) !== $proof) {
            throw new RuntimeException('original SQL proof changed');
        }
        foreach ($windows as $attempt) {
            if (self::timestamp("'" . $attempt['start'] . "'") > self::timestamp("'" . $attempt['end'] . "'")) {
                throw new RuntimeException('invalid DB clock window');
            }
        }
        if ($complete && !$windows) {
            throw new RuntimeException('publication requires a recorded reindex attempt');
        }
        $queries = array_column($proof['queries'], null, 0);
        $original = self::rows($baseline);
        $current = self::rows($live);
        while ($original->valid() && $current->valid()) {
            [$table, $old] = $original->current();
            [$sameTable, $new] = $current->current();
            if ($table !== $sameTable) {
                throw new RuntimeException('SQL row or object order changed');
            }
            if ($table === 'indexer_state' && (int)$old[0] === $proof['indexer'][0] && $old[0] === $new[0]) {
                $expected = $complete ? ["'valid'"] : ["'valid'", "'working'", "'invalid'"];
                if (!in_array($new[2], $expected, true)) {
                    throw new RuntimeException('unexpected catalogsearch indexer status');
                }
                if (($old[2] !== $new[2] || $old[3] !== $new[3]) && !self::inWindow($new[3], $windows)) {
                    throw new RuntimeException('catalogsearch update outside recorded reindex attempt');
                }
                [$new[2], $new[3]] = [$old[2], $old[3]];
            }
            if ($table === 'search_query' && isset($queries[(int)$old[0]]) && $old[0] === $new[0]) {
                if ($new[8] === '0') {
                    if (!self::inWindow($new[9], $windows)) {
                        throw new RuntimeException('query reset outside recorded reindex attempt');
                    }
                    [$new[8], $new[9]] = [$old[8], $old[9]];
                } elseif ($complete) {
                    throw new RuntimeException('catalogsearch did not clear its original processed queries');
                }
            }
            if ($old !== $new) {
                throw new RuntimeException('unapproved SQL data or schema change');
            }
            $original->next();
            $current->next();
        }
        if ($original->valid() || $current->valid()) {
            throw new RuntimeException('SQL rows or objects added or removed');
        }
    }
}

function m2tSearchSqlMain(array $args): void
{
    $action = array_shift($args);
    if ($action === 'snapshot' && count($args) === 2) {
        [$baseline, $stores] = $args;
        echo json_encode(M2tSearchSqlProof::snapshot($baseline, json_decode($stores, true, 512, JSON_THROW_ON_ERROR)),
            JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES), "\n";
        return;
    }
    if (in_array($action, ['partial', 'complete'], true) && count($args) === 4) {
        [$baseline, $live, $proofFile, $windowsFile] = $args;
        $proof = json_decode(file_get_contents($proofFile), true, 512, JSON_THROW_ON_ERROR);
        $windows = json_decode(file_get_contents($windowsFile), true, 512, JSON_THROW_ON_ERROR);
        M2tSearchSqlProof::verify($baseline, $live, $proof, $windows, $action === 'complete');
        return;
    }
    throw new RuntimeException('invalid search SQL proof operation');
}

try {
    // File errors may contain private runtime paths; report the bounded
    // diagnostic below rather than the underlying PHP warning or SQL.
    set_error_handler(static function (): never {
        throw new RuntimeException('unable to read complete SQL evidence');
    });
    m2tSearchSqlMain(array_slice($argv, 1));
} catch (Throwable $error) {
    $reason = $error instanceof RuntimeException ? $error->getMessage() : 'invalid SQL proof inputs';
    fwrite(STDERR, "m2t: search transition SQL proof failed ($reason); preserve the selected DB\n");
    exit(78);
}
