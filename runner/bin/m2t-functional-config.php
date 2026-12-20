<?php
declare(strict_types=1);
try {
    if ($argc !== 3) {
        throw new RuntimeException('functional template/destination required');
    }
    $destination = $argv[2];
    $parent = dirname($destination);
    if (!is_dir($parent) || is_link($parent) || is_link($destination)
        || fileowner($parent) !== posix_geteuid() || (fileperms($parent) & 0077) !== 0) {
        throw new RuntimeException('functional configuration destination not private');
    }
    $options = require $argv[1];
    if (!is_array($options)) {
        throw new RuntimeException('functional installation template is not an array');
    }
    foreach (['db-host' => 'M2T_DB_HOST', 'db-name' => 'M2T_DB_NAME',
        'db-user' => 'M2T_DB_USER', 'db-password' => 'M2T_DB_PASSWORD'] as $option => $environment) {
        $value = getenv($environment);
        if (!is_string($value) || $value === '') {
            throw new RuntimeException('functional scoped database setting missing');
        }
        $options[$option] = $value;
    }
    $options['opensearch-host'] = 'search';
    $options['base-url'] = 'http://m2t.test:8080/';
    foreach ($options as $name => $value) {
        if (is_string($value) && (str_contains($value, '${')
            || (preg_match('/(?:^|-)host$/', $name) && !in_array($value, [getenv('M2T_DB_HOST'), 'search', 'amqp', 'valkey'], true))
            || (str_ends_with($name, 'url') && $value !== 'http://m2t.test:8080/'))) {
            throw new RuntimeException('unsafe functional service');
        }
    }
    $temporary = tempnam($parent, '.install-functional-');
    try {
        chmod($temporary, 0600);
        $bytes = "<?php return " . var_export($options, true) . ";\n";
        if (file_put_contents($temporary, $bytes) !== strlen($bytes) || !rename($temporary, $destination)) {
            throw new RuntimeException('functional configuration publication failed');
        }
    } finally {
        if (file_exists($temporary)) {
            unlink($temporary);
        }
    }
} catch (Throwable $error) {
    fwrite(STDERR, "m2t: cannot generate private scoped functional installation configuration; template preserved\n");
    exit(78);
}
