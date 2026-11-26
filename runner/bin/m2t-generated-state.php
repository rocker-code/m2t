<?php
declare(strict_types=1);
require __DIR__ . '/m2t-phase-state.php';
try {
    if ($argc !== 4 || !in_array($argv[1], ['capture', 'capture-empty', 'verify'], true)) {
        throw new RuntimeException('invalid generated-state operation');
    }
    $root = realpath($argv[2]) ?: throw new RuntimeException('generated root unavailable');
    $path = $argv[3];
    if (is_link($path) || is_link(dirname($path)) || !is_dir(dirname($path))
        || fileowner(dirname($path)) !== posix_geteuid() || (fileperms(dirname($path)) & 0077) !== 0) {
        throw new RuntimeException('unverifiable generated receipt');
    }
    if (file_exists($path) && (!is_file($path) || fileowner($path) !== posix_geteuid()
        || (fileperms($path) & 0077) !== 0)) {
        throw new RuntimeException('generated receipt ownership/permissions changed');
    }
    if ($argv[1] !== 'verify') {
        $files = [];
        $iterator = new RecursiveIteratorIterator(new RecursiveDirectoryIterator(
            $root, FilesystemIterator::SKIP_DOTS
        ));
        foreach ($iterator as $file) {
            if (!$file->isFile() || $file->getBasename() === '.htaccess') {
                continue;
            }
            $real = realpath($file->getPathname());
            if ($real === false || !str_starts_with($real, "$root/")) {
                throw new RuntimeException('generated link escapes state');
            }
            $files[substr($file->getPathname(), strlen($root) + 1)] = hash_file('sha256', $real);
        }
        if (!$files && $argv[1] !== 'capture-empty') {
            throw new RuntimeException('compiled generated state empty');
        }
        ksort($files, SORT_STRING);
        $temporary = tempnam(dirname($path), '.generated-');
        chmod($temporary, 0600);
        if (file_put_contents($temporary, json_encode($files, JSON_THROW_ON_ERROR)) === false
            || !rename($temporary, $path)) {
            throw new RuntimeException('generated receipt publication failed');
        }
    } else {
        if (!is_file($path) || fileowner($path) !== posix_geteuid() || (fileperms($path) & 0077) !== 0) {
            exit(1);
        }
        $files = json_decode(file_get_contents($path), true, flags: JSON_THROW_ON_ERROR);
        if (!is_array($files)) {
            exit(1);
        }
        // Lazily generated additional proxies are allowed. Every recorded
        // compiled file must still exist with the same bytes.
        foreach ($files as $relative => $hash) {
            $real = realpath("$root/$relative");
            if ($real === false || !str_starts_with($real, "$root/") || !is_file($real)
                || hash_file('sha256', $real) !== $hash) {
                exit(1);
            }
        }
    }
    echo M2tPhaseState::hash($files), "\n";
} catch (Throwable $error) {
    fwrite(STDERR, "m2t: generated-state verification failed; DI phase remains invalid\n");
    exit(78);
}
