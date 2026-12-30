<?php
declare(strict_types=1);

/**
 * Installed application phases, independent of container IDs and test-data hygiene.
 * Project PHP is tokenized, never included. Receipts are published by the phase
 * coordinator only after its backing-state checks succeed.
 */
final class M2tPhaseState
{
    public static function hash(mixed $value): string
    {
        return hash('sha256', json_encode($value, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES));
    }

    public static function declarations(string $source): array
    {
        $tokens = array_values(array_filter(
            token_get_all($source, TOKEN_PARSE),
            static fn ($token) => !is_array($token)
                || !in_array($token[0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT, T_OPEN_TAG, T_CLOSE_TAG], true)
        ));
        $text = static fn ($token): string => is_array($token) ? $token[1] : $token;
        $kind = static fn ($token): ?int => is_array($token) ? $token[0] : null;
        $namespace = '';
        $outerDepth = $namespaceDepth = 0;
        $imports = [];
        $classes = [];
        for ($i = 0, $count = count($tokens); $i < $count; ++$i) {
            if ($kind($tokens[$i]) === T_NAMESPACE) {
                $namespace = '';
                $imports = [];
                while (++$i < $count && !in_array($tokens[$i], [';', '{'], true)) {
                    $namespace .= $text($tokens[$i]);
                }
                if (($tokens[$i] ?? null) === '{') {
                    $namespaceDepth = ++$outerDepth;
                }
            } elseif ($kind($tokens[$i]) === T_USE && $outerDepth === $namespaceDepth) {
                $import = [];
                while (++$i < $count && $tokens[$i] !== ';') {
                    $import[] = $text($tokens[$i]);
                }
                $imports[] = $import;
            } elseif (in_array($kind($tokens[$i]), [T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM], true)
                && isset($tokens[$i + 1]) && $kind($tokens[$i + 1]) === T_STRING) {
                $name = ($namespace === '' ? '' : $namespace . '\\') . $text($tokens[$i + 1]);
                $header = [];
                for ($previous = $i - 1; $previous >= 0 && in_array($kind($tokens[$previous]),
                    [T_FINAL, T_ABSTRACT, T_READONLY], true); --$previous) {
                    array_unshift($header, $text($tokens[$previous]));
                }
                while ($i < $count && $tokens[$i] !== '{') {
                    $header[] = $text($tokens[$i++]);
                }
                $depth = 1;
                $methods = [];
                $traits = [];
                $modifiers = [];
                while (++$i < $count && $depth > 0) {
                    $token = $tokens[$i];
                    if ($token === '{' || in_array($kind($token), [T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES], true)) {
                        ++$depth;
                    } elseif ($token === '}') {
                        --$depth;
                    } elseif ($depth === 1 && in_array($kind($token),
                        [T_PUBLIC, T_PROTECTED, T_PRIVATE, T_STATIC, T_FINAL, T_ABSTRACT, T_READONLY], true)) {
                        $modifiers[] = $text($token);
                    } elseif ($depth === 1 && $kind($token) === T_FUNCTION) {
                        $signature = $modifiers;
                        $modifiers = [];
                        $parentheses = 0;
                        do {
                            $part = $tokens[$i];
                            if ($part === '(') {
                                ++$parentheses;
                            } elseif ($part === ')') {
                                --$parentheses;
                            }
                            if ($parentheses === 0 && in_array($part, ['{', ';'], true)) {
                                break;
                            }
                            $signature[] = $text($part);
                        } while (++$i < $count);
                        $methods[] = $signature;
                        if (($tokens[$i] ?? null) === '{') {
                            ++$depth;
                        }
                    } elseif ($depth === 1 && $kind($token) === T_USE) {
                        $trait = [];
                        while (++$i < $count && !in_array($tokens[$i], [';', '{'], true)) {
                            $trait[] = $text($tokens[$i]);
                        }
                        if (($tokens[$i] ?? null) === '{') {
                            $adaptation = 1;
                            while (++$i < $count && $adaptation > 0) {
                                $part = $tokens[$i];
                                if ($part === '{') {
                                    ++$adaptation;
                                } elseif ($part === '}') {
                                    --$adaptation;
                                }
                                $trait[] = $text($part);
                            }
                            --$i;
                        }
                        $traits[] = $trait;
                    } elseif ($depth === 1 && $token === ';') {
                        $modifiers = [];
                    }
                }
                --$i;
                $classes[$name] = [$header, $imports, $traits, $methods];
            } elseif ($tokens[$i] === '{'
                || in_array($kind($tokens[$i]), [T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES], true)) {
                ++$outerDepth;
            } elseif ($tokens[$i] === '}') {
                --$outerDepth;
                if ($outerDepth < $namespaceDepth) {
                    $namespaceDepth = $outerDepth;
                    $namespace = '';
                    $imports = [];
                }
            }
        }
        ksort($classes, SORT_STRING);
        return $classes;
    }

    public static function vendorInputs(string $vendor, string $cache): array
    {
        $parent = dirname($cache);
        if (is_link($parent) || !is_dir($parent) || fileowner($parent) !== posix_geteuid()
            || (fileperms($parent) & 0077) !== 0 || is_link($cache)) {
            throw new RuntimeException('vendor input memo storage unverifiable');
        }
        if (file_exists($cache)) {
            if (!is_file($cache) || fileowner($cache) !== posix_geteuid() || (fileperms($cache) & 0077) !== 0) {
                throw new RuntimeException('vendor input memo ownership mismatch');
            }
            $value = json_decode(file_get_contents($cache), true, flags: JSON_THROW_ON_ERROR);
            if (($value['version'] ?? null) !== 3 || ($value['vendor'] ?? null) !== $vendor
                || !is_array($value['patches'] ?? null) || !is_array($value['indexers'] ?? null)
                || !is_array($value['index_views'] ?? null)) {
                throw new RuntimeException('vendor input memo identity mismatch');
            }
            return $value;
        }
        // Always the installed read-only snapshot vendor, NEVER /src host vendor.
        $root = '/app/src/vendor';
        $patches = $indexers = $indexViews = [];
        if (is_dir($root)) {
            $iterator = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($root, FilesystemIterator::SKIP_DOTS));
            foreach ($iterator as $file) {
                $path = $file->getPathname();
                $isPatch = str_contains($path, '/Setup/Patch/') && str_ends_with($path, '.php');
                $isIndex = in_array($file->getBasename(), ['indexer.xml', 'mview.xml', 'config.xml', 'search_request.xml'], true);
                if (!$file->isFile() || (!$isPatch && !$isIndex) || preg_match('~/(?:Test|tests|Fixtures?)/~', $path)) {
                    continue;
                }
                $resolved = realpath($path);
                if ($resolved === false || !str_starts_with($resolved, "$root/")) {
                    throw new RuntimeException('vendor patch link escapes installed revision');
                }
                $bytes = file_get_contents($path);
                if ($isPatch) {
                    try {
                        $declarations = self::declarations($bytes);
                    } catch (ParseError $error) {
                        throw new RuntimeException('application declaration parse failed: src/vendor/'
                            . substr($path, strlen($root) + 1));
                    }
                    foreach (array_keys($declarations) as $class) {
                        $patches[$class] = hash('sha256', $bytes);
                    }
                } else {
                    $xml = new DOMDocument();
                    if (!@$xml->loadXML($bytes, LIBXML_NONET) || $xml->doctype !== null) {
                        throw new RuntimeException('invalid installed index configuration');
                    }
                    $search = in_array($file->getBasename(), ['config.xml', 'search_request.xml'], true);
                    if ($file->getBasename() === 'config.xml' && !(new DOMXPath($xml))->query('//catalog/search')->length) {
                        continue;
                    }
                    $view = $file->getBasename() === 'mview.xml';
                    $ids = $search ? ['catalogsearch_fulltext'] : [];
                    foreach ($xml->getElementsByTagName($view ? 'view' : 'indexer') as $node) {
                        $id = $node->getAttribute('id');
                        if (!preg_match('/^[A-Za-z0-9_]+$/D', $id)) {
                            throw new RuntimeException('invalid installed index identity');
                        }
                        $ids[] = $id;
                        if (!$view && $node->hasAttribute('view_id')) {
                            $indexViews[$node->getAttribute('view_id')][] = $id;
                        }
                    }
                    sort($ids, SORT_STRING);
                    $indexers['src/vendor/' . substr($path, strlen($root) + 1)] = [
                        'hash' => hash('sha256', $bytes), 'ids' => $ids, 'view' => $view,
                    ];
                }
            }
        }
        ksort($patches, SORT_STRING);
        ksort($indexers, SORT_STRING);
        ksort($indexViews, SORT_STRING);
        $value = ['version' => 3, 'vendor' => $vendor, 'patches' => $patches,
            'indexers' => $indexers, 'index_views' => $indexViews];
        $temporary = tempnam($parent, '.vendor-inputs-');
        try {
            chmod($temporary, 0600);
            if (file_put_contents($temporary, json_encode($value, JSON_THROW_ON_ERROR)) === false
                || !rename($temporary, $cache)) {
                throw new RuntimeException('vendor input memo publication failed');
            }
        } finally {
            if (file_exists($temporary)) {
                unlink($temporary);
            }
        }
        return $value;
    }

    public static function inventory(string $root, string $scope, string $vendor, string $database, array $vendorInputs = []): array
    {
        $root = realpath($root) ?: throw new RuntimeException('phase input root unavailable');
        if (!in_array($scope, ['integration', 'graphql'], true)) {
            throw new RuntimeException('invalid application phase scope');
        }
        $snapshot = $root === '/app';
        $settings = $snapshot ? "$root/.m2t-project/config.json" : "$root/.m2t/config.json";
        $config = [];
        if ($snapshot || $root === '/src' || is_file($settings)) {
            if (realpath($settings) !== $settings || !is_file($settings) || filesize($settings) > 65536) {
                throw new RuntimeException('project phase settings unavailable');
            }
            $config = json_decode(file_get_contents($settings), true, flags: JSON_THROW_ON_ERROR);
            if ($root === '/src' && hash_file('sha256', $settings) !== hash_file('sha256', '/app/.m2t-project/config.json')) {
                throw new RuntimeException('project settings changed during preparation');
            }
        }
        $selected = implode('/', array_filter(explode('/', $config['magento_root'] ?? 'src'),
            static fn ($part) => $part !== '' && $part !== '.'));
        if ($selected === '') {
            $selected = '.';
        }
        $directory = $snapshot ? 'src' : $selected;
        $application = $directory === '.' ? $root : "$root/$directory";
        if (realpath($application) !== $application) {
            throw new RuntimeException('unsafe application phase directory');
        }
        $files = [];
        $sourceTree = is_file("$application/app/code/Magento/Store/etc/module.xml");
        $excluded = static fn (string $path): bool => ($scope === 'integration' && !$sourceTree && $path === 'src/app/code/Magento')
            || (bool) preg_match(
            '~(?:^|/)(?:Test|tests|Fixtures?|vendor|generated|var|\.git)(?:/|$)~', $path
        ) || in_array(basename($path), ['env.php', 'auth.json', '.env'], true);
        $visit = function (string $directory, string $logical, array $ancestors) use (&$visit, &$files, $root, $application, $excluded): void {
            $real = realpath($directory);
            $base = str_starts_with($logical, 'src/') ? $application : $root;
            if ($real === false || !str_starts_with($real, "$base/") || in_array($real, $ancestors, true)) {
                throw new RuntimeException("unsafe/cyclic phase input directory: $logical");
            }
            $ancestors[] = $real;
            $children = @scandir($directory);
            if ($children === false) {
                throw new RuntimeException("required phase directory unreadable: $logical");
            }
            foreach ($children as $name) {
                if ($name === '.' || $name === '..') {
                    continue;
                }
                $path = "$logical/$name";
                if ($excluded($path)) {
                    continue;
                }
                $source = "$directory/$name";
                $resolved = realpath($source);
                if ($resolved === false || !str_starts_with($resolved, "$base/")
                    || $excluded('src/' . substr($resolved, strlen($base) + 1))) {
                    throw new RuntimeException("phase input escapes/exposes excluded state: $path");
                }
                if (is_dir($source)) {
                    $visit($source, $path, $ancestors);
                } elseif (is_file($source)) {
                    $files[$path] = $resolved;
                } else {
                    throw new RuntimeException("special application phase input: $path");
                }
            }
        };
        foreach (['src/app/code', 'src/app/etc', 'src/setup'] as $relative) {
            $directory = $application . substr($relative, 3);
            if (!is_dir($directory)) {
                continue;
            }
            $visit($directory, $relative, []);
        }
        $installTemplate = $scope === 'graphql'
            ? 'src/dev/tests/api-functional/' . ($config['graphql']['install_config'] ?? 'config/install-config-mysql.php.dist')
            : 'src/dev/tests/integration/' . ($config['integration']['install_config'] ?? 'etc/install-config-mysql.php.dist');
        $source = $application . substr($installTemplate, 3);
        if ($config || file_exists($source) || is_link($source)) {
            $resolved = realpath($source);
            if ($resolved !== $source || !is_file($resolved)) {
                throw new RuntimeException("phase input escapes snapshot: $installTemplate");
            }
            $files[$installTemplate] = $resolved;
        }
        ksort($files, SORT_STRING);
        $setup = $di = $baseline = [];
        if ($scope === 'graphql') {
            $baseline['endpoint'] = 'http://m2t.test:8080/';
            foreach (['dump' => ['db/dump.sql', 'dump.sql'],
                      'env_template' => ['.m2t/templates/env.php.template', 'env.php.template']] as $field => [$default, $private]) {
                $selectedPath = $config['graphql'][$field] ?? $default;
                $file = $snapshot ? "$root/.m2t-project/$private" : "$root/$selectedPath";
                if (realpath($file) !== $file || !is_file($file) || !filesize($file)
                    || ($hash = hash_file('sha256', $file)) === false) {
                    throw new RuntimeException("invalid GraphQL phase input: $field");
                }
                $baseline[$field] = [$selectedPath, $hash];
            }
        }
        $patches = $vendorInputs['patches'] ?? [];
        $indexers = $vendorInputs['indexers'] ?? [];
        $indexViews = $vendorInputs['index_views'] ?? [];
        $index = array_map(static fn ($entry) => $entry['hash'], $indexers);
        foreach ($files as $path => $file) {
            $name = basename($path);
            $isSetup = in_array($name, ['module.xml', 'registration.php', 'db_schema.xml',
                'db_schema_whitelist.json', 'config.php'], true) || str_contains($path, '/Setup/');
            $isSetup = $isSetup || ($scope === 'integration' && $path === $installTemplate);
            $isDi = $name === 'di.xml';
            $isIndex = in_array($name, ['indexer.xml', 'mview.xml', 'config.xml', 'search_request.xml'], true);
            $isBaseline = $scope === 'graphql' && $path === $installTemplate;
            $isClass = str_starts_with($path, 'src/app/code/') && str_ends_with($path, '.php');
            if (!$isSetup && !$isDi && !$isIndex && !$isBaseline && !$isClass) {
                continue;
            }
            $bytes = @file_get_contents($file);
            if ($bytes === false) {
                throw new RuntimeException("required application phase input unreadable: $path");
            }
            $hash = hash('sha256', $bytes);
            if ($isSetup) {
                $setup[$path] = $hash;
            }
            if ($isDi) {
                $di[$path] = $hash;
            }
            if ($isIndex) {
                $xml = new DOMDocument();
                if (!@$xml->loadXML($bytes, LIBXML_NONET) || $xml->doctype !== null) {
                    throw new RuntimeException("invalid index configuration: $path");
                }
                $search = in_array($name, ['config.xml', 'search_request.xml'], true);
                if ($name === 'config.xml' && !(new DOMXPath($xml))->query('//catalog/search')->length) {
                    continue;
                }
                $index[$path] = $hash;
                $ids = $search ? ['catalogsearch_fulltext'] : [];
                foreach ($xml->getElementsByTagName($name === 'mview.xml' ? 'view' : 'indexer') as $node) {
                    $id = $node->getAttribute('id');
                    if (!preg_match('/^[A-Za-z0-9_]+$/D', $id)) {
                        throw new RuntimeException("invalid index identifier: $path");
                    }
                    $ids[] = $id;
                    if ($name === 'indexer.xml' && $node->hasAttribute('view_id')) {
                        $indexViews[$node->getAttribute('view_id')][] = $id;
                    }
                }
                sort($ids, SORT_STRING);
                $indexers[$path] = ['hash' => $hash, 'ids' => $ids, 'view' => $name === 'mview.xml'];
            }
            if ($isBaseline) {
                $baseline[$path] = $hash;
            }
            if ($isClass) {
                try {
                    $declarations = self::declarations($bytes);
                } catch (ParseError $error) {
                    throw new RuntimeException("application declaration parse failed: $path");
                }
                if ($declarations) {
                    $di[$path] = self::hash($declarations);
                }
                if (str_contains($path, '/Setup/Patch/')) {
                    foreach (array_keys($declarations) as $class) {
                        $patches[$class] = $hash;
                    }
                }
            }
        }
        $identity = ['version' => 2, 'scope' => $scope, 'database' => $database, 'application' => $selected];
        $result = [
            'version' => 2, 'scope' => $scope, 'vendor' => $vendor, 'database' => $database,
            'baseline' => self::hash([$identity, $baseline]),
            'setup' => self::hash([$identity, $vendor, $setup]),
            'di' => self::hash([$identity, $vendor, $setup, $di]),
            'index' => self::hash([$identity, $index]),
            'patches' => $patches,
            'indexers' => $indexers, 'index_views' => $indexViews,
        ];
        $result['readiness'] = self::hash(array_intersect_key($result, array_flip(
            ['version', 'scope', 'vendor', 'database', 'baseline', 'setup', 'di', 'index']
        )));
        return $result;
    }

    private static function path(string $state, string $phase): string
    {
        if (!in_array($phase, ['baseline', 'setup', 'di', 'index', 'integration', 'application'], true)) {
            throw new RuntimeException('unknown application phase');
        }
        if (is_link($state) || !is_dir($state) || fileowner($state) !== posix_geteuid()
            || (fileperms($state) & 0077) !== 0) {
            throw new RuntimeException('application phase storage is not private');
        }
        return "$state/$phase.json";
    }

    public static function read(string $state, string $phase): ?array
    {
        $path = self::path($state, $phase);
        if (!file_exists($path) && !is_link($path)) {
            return null;
        }
        if (is_link($path) || !is_file($path) || fileowner($path) !== posix_geteuid()
            || (fileperms($path) & 0077) !== 0) {
            throw new RuntimeException('unverifiable application phase receipt');
        }
        return json_decode(file_get_contents($path), true, flags: JSON_THROW_ON_ERROR);
    }

    public static function begin(string $state, string $phase): void
    {
        $path = self::path($state, $phase);
        self::read($state, $phase); // Validate before invalidating, never follow links.
        if (file_exists($path) && !unlink($path)) {
            throw new RuntimeException('cannot invalidate application phase');
        }
    }

    public static function expected(string $phase, string $input, string $vendor, string $database, string $backing): array
    {
        return ['version' => 2, 'phase' => $phase, 'input' => $input, 'vendor' => $vendor,
            'database' => $database, 'backing' => $backing, 'success' => true];
    }

    public static function matches(string $state, array $expected): bool
    {
        $record = self::read($state, $expected['phase']);
        if ($record === null) {
            return false;
        }
        unset($record['metadata']);
        return $record === $expected;
    }

    public static function publish(string $state, array $expected, array $metadata = []): void
    {
        $path = self::path($state, $expected['phase']);
        if ($expected['success'] !== true) {
            throw new RuntimeException('only verified phase success may be published');
        }
        $temporary = tempnam($state, '.phase-');
        try {
            chmod($temporary, 0600);
            $stream = fopen($temporary, 'wb');
            $bytes = json_encode($expected + ['metadata' => $metadata], JSON_THROW_ON_ERROR) . "\n";
            if (fwrite($stream, $bytes) !== strlen($bytes) || !fflush($stream) || !fsync($stream)) {
                throw new RuntimeException('application phase receipt write failed');
            }
            fclose($stream);
            if (!rename($temporary, $path)) {
                throw new RuntimeException('application phase publication failed');
            }
        } finally {
            if (file_exists($temporary)) {
                unlink($temporary);
            }
        }
    }
}

if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    try {
        $operation = $argv[1] ?? '';
        if ($operation === 'inventory' && in_array($argc, [6, 7], true)) {
            $vendorInputs = $argc === 7 ? M2tPhaseState::vendorInputs($argv[4], $argv[6]) : [];
            echo json_encode(M2tPhaseState::inventory($argv[2], $argv[3], $argv[4], $argv[5], $vendorInputs), JSON_THROW_ON_ERROR), "\n";
        } elseif ($operation === 'begin' && $argc === 4) {
            M2tPhaseState::begin($argv[2], $argv[3]);
        } elseif (in_array($operation, ['matches', 'publish'], true) && in_array($argc, [8, 9], true)) {
            $expected = M2tPhaseState::expected($argv[3], $argv[4], $argv[5], $argv[6], $argv[7]);
            if ($operation === 'matches') {
                exit(M2tPhaseState::matches($argv[2], $expected) ? 0 : 1);
            }
            $metadata = $argc === 9
                ? json_decode(file_get_contents($argv[8]), true, flags: JSON_THROW_ON_ERROR) : [];
            M2tPhaseState::publish($argv[2], $expected, $metadata);
        } elseif ($operation === 'patch-check' && $argc === 4) {
            $prior = M2tPhaseState::read($argv[2], 'setup');
            $current = json_decode(file_get_contents($argv[3]), true, flags: JSON_THROW_ON_ERROR);
            $changed = array_diff_assoc($prior['metadata']['patches'] ?? [], $current['patches']);
            if ($changed) {
                $pdo = new PDO('mysql:host=' . getenv('M2T_DB_HOST') . ';dbname=' . getenv('M2T_DB_NAME'),
                    getenv('M2T_DB_USER'), getenv('M2T_DB_PASSWORD'), [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
                $applied = $pdo->query('SELECT patch_name FROM patch_list')->fetchAll(PDO::FETCH_COLUMN);
                if (array_intersect(array_keys($changed), $applied)) {
                    fwrite(STDERR, "m2t: already-applied patch input changed; explicit reset --scope "
                        . $current['scope'] . " required\n");
                    exit(78);
                }
            }
        } elseif ($operation === 'changed-indexes' && $argc === 4) {
            $prior = M2tPhaseState::read($argv[2], 'index');
            $current = json_decode(file_get_contents($argv[3]), true, flags: JSON_THROW_ON_ERROR);
            $old = $prior['metadata']['indexers'] ?? [];
            $new = $current['indexers'];
            $affected = [];
            foreach (array_unique(array_merge(array_keys($old), array_keys($new))) as $path) {
                if (($old[$path] ?? null) === ($new[$path] ?? null)) {
                    continue;
                }
                foreach ([$old[$path] ?? null, $new[$path] ?? null] as $entry) {
                    foreach ($entry['ids'] ?? [] as $id) {
                        $affected = array_merge($affected, $entry['view']
                            ? ($current['index_views'][$id] ?? [$id]) : [$id]);
                    }
                }
            }
            $affected = array_unique($affected);
            sort($affected, SORT_STRING);
            foreach ($affected as $id) {
                echo $id, "\n";
            }
        } else {
            throw new RuntimeException('invalid application phase operation');
        }
    } catch (Throwable $error) {
        $detail = $error instanceof RuntimeException && preg_match(
            '/^(required |application declaration parse failed:|unsafe\/cyclic phase input|phase input escapes|invalid index configuration:)/',
            $error->getMessage()
        ) ? ': ' . json_encode($error->getMessage(), JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE) : '';
        fwrite(STDERR, "m2t: application phase verification failed$detail; preserve state and inspect phase inputs/receipts\n");
        exit(78);
    }
}
