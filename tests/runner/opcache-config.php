<?php
declare(strict_types=1);

// Exercise the real OPcache rather than mocking config reads. Reproduce an in-place
// write followed by Magento Writer's non-forced invalidation, keeping the same mtime.
if (!(opcache_get_status(false)['opcache_enabled'] ?? false)) {
    throw new RuntimeException('Regression test requires active CLI OPcache');
}

$directory = sys_get_temp_dir() . '/m2t-opcache-' . bin2hex(random_bytes(8));
mkdir($directory . '/etc', 0700, true);
$timestamp = time() - 10; // Stable/old: do not let file_update_protection mask this test.
$files = [];
try {
    $stable = $directory . '/stable.php';
    $files[] = $stable;
    file_put_contents($stable, '<?php return 7;');
    touch($stable, $timestamp);
    clearstatcache(true, $stable);
    if (!opcache_compile_file($stable) || !opcache_is_script_cached($stable)) {
        throw new RuntimeException('Control file was not cached: invalid regression test');
    }

    foreach (['env.php', 'config.php'] as $name) {
        $path = $directory . '/etc/' . $name;
        $files[] = $path;
        file_put_contents($path, "<?php return ['default' => 1];");
        touch($path, $timestamp);
        clearstatcache(true, $path);
        $before = include $path;
        if ($before !== ['default' => 1] || opcache_is_script_cached($path)) {
            throw new RuntimeException($name . ' must be readable but excluded from OPcache');
        }

        file_put_contents($path, "<?php return ['default' => 2];");
        touch($path, $timestamp); // Same timestamp and content size as the first read.
        clearstatcache(true, $path);
        opcache_invalidate($path); // Same non-forced call used by Magento's config writer.
        $after = include $path;
        if ($after !== ['default' => 2] || opcache_is_script_cached($path)) {
            throw new RuntimeException($name . ' returned stale deployment configuration');
        }
    }
    echo "mutable deployment configuration regression test passed\n";
} finally {
    foreach ($files as $file) {
        opcache_invalidate($file, true);
        unlink($file);
    }
    rmdir($directory . '/etc');
    rmdir($directory);
}
