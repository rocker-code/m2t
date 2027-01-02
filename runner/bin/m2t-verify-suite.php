<?php
declare(strict_types=1);

function readMetadata(string $file): array
{
    return json_decode(file_get_contents($file), true, flags: JSON_THROW_ON_ERROR);
}

function matchesVersion(string $actual, string $expected): bool
{
    return $actual === $expected || str_starts_with($actual, $expected . '.');
}

try {
    $runtime = json_decode(getenv('M2T_SUITE_RUNTIME'), true, flags: JSON_THROW_ON_ERROR);
    foreach ($runtime['inputs'] as $name => $hash) {
        $path = str_starts_with($name, 'composer.') ? $name : '/app/.m2t-project/' . $name;
        if (hash_file('sha256', $path) !== $hash) {
            exit(1);
        }
    }
    $versions = $runtime['versions'];
    $composer = shell_exec('composer --no-plugins --no-scripts --version --no-ansi 2>/dev/null');
    if (!matchesVersion(PHP_VERSION, $versions['runner'])
        || !preg_match('/Composer version ([0-9.]+)/', $composer, $match)
        || !matchesVersion($match[1], $versions['composer'])) {
        exit(1);
    }
    $manifest = readMetadata('composer.json');
    $lock = readMetadata('composer.lock');
    $installed = array_column(readMetadata('vendor/composer/installed.json')['packages'], 'version', 'name');
    foreach (array_merge($lock['packages'], $lock['packages-dev']) as $package) {
        if (($installed[$package['name']] ?? null) !== $package['version']) {
            exit(1);
        }
    }
    $magento = $installed['magento/product-community-edition'] ?? $installed['magento/product-enterprise-edition']
        ?? (($manifest['name'] ?? '') === 'magento/magento2ce' ? $manifest['version'] : null);
    if (isset($runtime['functional'])) {
        foreach (['mftf', 'codecept'] as $tool) {
            if (!is_executable("vendor/bin/$tool") || is_link("vendor/bin/$tool")) {
                exit(1);
            }
        }
        foreach ($runtime['functional'] as $name => $version) {
            if (($installed[$name] ?? null) !== $version
                || !is_file("vendor/$name/composer.json")
                || readMetadata("vendor/$name/composer.json")['name'] !== $name) {
                exit(1);
            }
            printf("m2t: %s %s\n", $name, $version);
        }
    }
    $phpunit = $installed['phpunit/phpunit'] ?? null;
    if ($magento !== $runtime['selection']['magento'] || !$phpunit || !is_executable('vendor/bin/phpunit')
        || !str_starts_with((string)shell_exec('vendor/bin/phpunit --version 2>/dev/null'), "PHPUnit $phpunit ")) {
        exit(1);
    }
    printf("m2t: PHP %s Composer %s Magento %s PHPUnit %s\n", PHP_VERSION, $match[1], $magento, $phpunit);
} catch (Throwable) {
    exit(1);
}
