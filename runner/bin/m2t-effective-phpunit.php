<?php
declare(strict_types=1);

/** Render an effective config outside source; retain the selected template. */
final class M2tEffectivePhpunit
{
    private static function resolve(string $base, string $value): string
    {
        if ($value === '' || str_starts_with($value, '/') || preg_match('~^[a-z][a-z0-9+.-]*://~i', $value)) {
            return $value;
        }
        $parts = [];
        foreach (explode('/', "$base/$value") as $part) {
            if ($part === '..') {
                array_pop($parts);
            } elseif ($part !== '' && $part !== '.') {
                $parts[] = $part;
            }
        }
        return '/' . implode('/', $parts);
    }

    public static function render(string $source, string $destination, string $scope): void
    {
        if (!in_array($scope, ['unit', 'integration', 'graphql', 'rest'], true)) {
            throw new RuntimeException('invalid PHPUnit scope');
        }
        $source = realpath($source) ?: throw new RuntimeException('selected PHPUnit template unavailable');
        $base = dirname($source);
        $dom = new DOMDocument();
        $dom->preserveWhiteSpace = true;
        if (!@$dom->load($source, LIBXML_NONET) || $dom->documentElement?->tagName !== 'phpunit'
            || $dom->doctype !== null) {
            throw new RuntimeException('invalid selected PHPUnit XML');
        }
        $xpath = new DOMXPath($dom);
        if ($scope === 'rest') {
            $adapter = $xpath->query('/phpunit/php/const[@name="TESTS_WEB_API_ADAPTER"]');
            if ($adapter->length !== 1 || $adapter->item(0)->getAttribute('value') !== 'rest'
                || $xpath->query('/phpunit/php')->length !== 1
                || !in_array($dom->documentElement->getAttribute('bootstrap'),
                    ['./framework/bootstrap.php', 'framework/bootstrap.php'], true)
                || $xpath->query('/phpunit/php/*[not(self::const or self::includePath or self::ini)]')->length
                || $xpath->query('/phpunit/php/ini[@name!="date.timezone"]')->length) {
                throw new UnexpectedValueException('invalid REST template');
            }
            $dom->documentElement->setAttribute('bootstrap', '/m2t/bin/m2t-rest.php');
        }
        foreach ($xpath->query('//@bootstrap | //@cacheDirectory | //@cacheResultFile'
            . ' | //@printerFile | //@testSuiteLoaderFile | //@outputFile | //@outputDirectory') as $attribute) {
            $attribute->ownerElement->setAttribute($attribute->name, self::resolve($base, $attribute->value));
        }
        foreach ($xpath->query('//testsuite/directory | //testsuite/file | //testsuite/exclude'
            . ' | //extensions/extension/arguments/directory | //extensions/extension/arguments/file'
            . ' | //source//directory | //source//file | //filter//directory | //filter//file'
            . ' | //coverage//directory | //coverage//file | //php/includePath') as $node) {
            $resolved = self::resolve($base, trim($node->textContent));
            while ($node->firstChild !== null) {
                $node->removeChild($node->firstChild);
            }
            $node->appendChild($dom->createTextNode($resolved));
        }
        if ($scope !== 'unit') {
            // Magento Settings prepends its original tests directory even to
            // absolute paths. Retain that resolver contract, not PHPUnit's.
            $overrides = [
                'TESTS_INSTALL_CONFIG_FILE' => '../../../../../m2t/etc/'
                    . ($scope === 'integration' ? 'install-config-mysql.php' : 'install-functional.php'),
            ];
            if ($scope === 'graphql' || $scope === 'rest') {
                $overrides += [
                    'TESTS_BASE_URL' => 'http://m2t.test:8080/',
                    'TESTS_MAGENTO_INSTALLATION' => 'disabled',
                    'TESTS_CLEANUP' => 'enabled',
                    'TESTS_GLOBAL_CONFIG_DIR' => '../../../app/etc',
                ];
            }
            if ($scope === 'rest') {
                $overrides += [
                    'GENERATE_REST_DOCUMENTATION' => 'false',
                    'TESTS_WEBSERVICE_USER' => '',
                    'TESTS_WEBSERVICE_APIKEY' => '',
                    'TESTS_XDEBUG_ENABLED' => 'false',
                ];
            }
            $php = $xpath->query('/phpunit/php')->item(0);
            if ($php === null) {
                $php = $dom->documentElement->appendChild($dom->createElement('php'));
            }
            foreach ($overrides as $name => $value) {
                $matching = [];
                foreach ($xpath->query('/phpunit/php/const') as $node) {
                    if ($node->getAttribute('name') === $name) {
                        $matching[] = $node;
                    }
                }
                if (count($matching) > 1) {
                    throw new RuntimeException('duplicate environment PHPUnit constant');
                }
                $node = $matching[0] ?? $php->appendChild($dom->createElement('const'));
                $node->setAttribute('name', $name);
                $node->setAttribute('value', $value);
            }
        }
        $parent = dirname($destination);
        if (!is_dir($parent) || is_link($parent) || is_link($destination)
            || fileowner($parent) !== posix_geteuid() || (fileperms($parent) & 0077) !== 0) {
            throw new RuntimeException('effective PHPUnit destination must be private owned state');
        }
        $temporary = tempnam($parent, '.phpunit-');
        try {
            chmod($temporary, 0600);
            if ($dom->save($temporary) === false || !rename($temporary, $destination)) {
                throw new RuntimeException('effective PHPUnit publication failed');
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
        if ($argc !== 4) {
            throw new RuntimeException('effective PHPUnit needs selected source/destination/scope');
        }
        M2tEffectivePhpunit::render($argv[1], $argv[2], $argv[3]);
    } catch (Throwable $error) {
        fwrite(STDERR, "m2t: cannot generate private effective PHPUnit configuration; preserve selected template\n");
        exit(78);
    }
}
