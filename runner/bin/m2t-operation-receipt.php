<?php
declare(strict_types=1);

/**
 * Durable terminal evidence, not an application-success receipt.
 * The host still verifies immutable runtime, quiescence, private authorization
 * and backing state before attestation/publication. Same-UID test code is trusted.
 */
final class M2tOperationReceipt
{
    public static function privatePath(string $path, bool $directory): array
    {
        clearstatcache(true, $path);
        $stat = lstat($path);
        if ($stat === false || ($stat['mode'] & 0170000) !== ($directory ? 0040000 : 0100000)
            || $stat['uid'] !== posix_geteuid() || ($stat['mode'] & 0077) !== 0
            || (!$directory && ($stat['nlink'] !== 1 || $stat['size'] > 4096))) {
            throw new RuntimeException('private receipt path refused');
        }
        return $stat;
    }

    public static function validate(array $value): array
    {
        $keys = array_keys($value);
        sort($keys);
        if ($keys !== ['environment', 'image', 'invocation', 'nonce', 'runtime', 'status', 'version']
            || $value['version'] !== 1 || !is_int($value['status'])
            || $value['status'] < 0 || $value['status'] > 255) {
            throw new RuntimeException('terminal receipt format refused');
        }
        foreach (['environment', 'nonce', 'runtime'] as $key) {
            if (!is_string($value[$key]) || !preg_match('/^[a-f0-9]{64}$/D', $value[$key])) {
                throw new RuntimeException('terminal receipt identity refused');
            }
        }
        if (!is_string($value['invocation'])
            || !preg_match('/^run-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}$/D', $value['invocation'])
            || !is_string($value['image']) || !preg_match('/^sha256:[a-f0-9]{64}$/D', $value['image'])) {
            throw new RuntimeException('terminal receipt identity refused');
        }
        return $value;
    }

    public static function read(string $directory): array
    {
        self::privatePath($directory, true);
        $path = $directory . '/terminal.json';
        $before = self::privatePath($path, false);
        $stream = fopen($path, 'rb');
        if ($stream === false) {
            throw new RuntimeException('terminal receipt unavailable');
        }
        try {
            $opened = fstat($stream);
            if ($opened === false || $opened['ino'] !== $before['ino'] || $opened['dev'] !== $before['dev']) {
                throw new RuntimeException('terminal receipt changed');
            }
            $raw = stream_get_contents($stream, 4097);
            if ($raw === false || strlen($raw) > 4096) {
                throw new RuntimeException('terminal receipt size refused');
            }
            $value = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
            return self::validate($value);
        } finally {
            fclose($stream);
        }
    }

    public static function write(string $directory, array $value): void
    {
        self::validate($value);
        $parent = dirname($directory);
        // The existing state volume root is image-owned, not necessarily 0700.
        $stat = lstat($parent);
        if ($stat === false || ($stat['mode'] & 0170000) !== 0040000
            || $stat['uid'] !== posix_geteuid() || ($stat['mode'] & 0022) !== 0) {
            throw new RuntimeException('state volume authority refused');
        }
        if (!file_exists($directory) && !is_link($directory) && !mkdir($directory, 0700)) {
            throw new RuntimeException('receipt directory creation failed');
        }
        self::privatePath($directory, true);
        $path = $directory . '/terminal.json';
        if (file_exists($path) || is_link($path)) {
            $old = self::read($directory);
            if ($old['invocation'] === $value['invocation'] || $old['nonce'] === $value['nonce']) {
                if ($old != $value) {
                    throw new RuntimeException('terminal receipt conflicts');
                }
                return;
            }
        }
        $raw = json_encode($value, JSON_THROW_ON_ERROR) . "\n";
        $temporary = $directory . '/.terminal-' . bin2hex(random_bytes(16));
        $stream = fopen($temporary, 'xb');
        if ($stream === false) {
            throw new RuntimeException('terminal receipt creation failed');
        }
        try {
            if (!chmod($temporary, 0600)) {
                throw new RuntimeException('terminal receipt mode failed');
            }
            self::privatePath($temporary, false);
            $offset = 0;
            while ($offset < strlen($raw)) {
                $written = fwrite($stream, substr($raw, $offset));
                if ($written === false || $written === 0) {
                    throw new RuntimeException('terminal receipt partial write');
                }
                $offset += $written;
            }
            if (!fflush($stream) || !fsync($stream)) {
                throw new RuntimeException('terminal receipt sync failed');
            }
            if (!fclose($stream)) {
                throw new RuntimeException('terminal receipt close failed');
            }
            $stream = null;
            self::privatePath($directory, true);
            if (file_exists($path) || is_link($path)) {
                self::privatePath($path, false);
            }
            if (!rename($temporary, $path)) {
                throw new RuntimeException('terminal receipt publication failed');
            }
            // Persist the rename and any newly created receipt directory.
            foreach ([$directory, $parent] as $folder) {
                $handle = fopen($folder, 'r');
                if ($handle === false) {
                    throw new RuntimeException('terminal directory unavailable');
                }
                try {
                    if (!fsync($handle)) {
                        throw new RuntimeException('terminal directory sync failed');
                    }
                } finally {
                    fclose($handle);
                }
            }
        } finally {
            if (is_resource($stream)) {
                fclose($stream);
            }
            if (is_file($temporary)) {
                unlink($temporary);
            }
        }
    }
}

if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    // Native filesystem/JSON errors may contain paths/receipt bytes. Emit only
    // this bounded classification, never the exception text or arbitrary argv.
    set_error_handler(static function (): never { throw new RuntimeException('receipt IO failed'); });
    $action = $argv[1] ?? '';
    try {
        if ($action === 'ready') {
            foreach (['dom', 'pdo_mysql', 'posix'] as $extension) {
                if (!extension_loaded($extension)) {
                    throw new RuntimeException('runtime extension unavailable');
                }
            }
            foreach (['m2t-run', 'm2t-graphql', 'm2t-integration-publish', 'm2t-phase-state.php'] as $helper) {
                if (!is_readable(__DIR__ . '/' . $helper) || !is_executable(__DIR__ . '/' . $helper)) {
                    throw new RuntimeException('runtime helper unavailable');
                }
            }
            if (!function_exists('fsync') || !is_readable('/proc/self/stat')) {
                throw new RuntimeException('runtime capability unavailable');
            }
        } elseif ($action === 'read') {
            echo json_encode(M2tOperationReceipt::read('/m2t/state/operations-v1'), JSON_THROW_ON_ERROR);
        } elseif ($action === 'write') {
            if (!isset($argv[2]) || !preg_match('/^(0|[1-9][0-9]{0,2})$/D', $argv[2])) {
                throw new RuntimeException('terminal status refused');
            }
            M2tOperationReceipt::write('/m2t/state/operations-v1', [
                'version' => 1, 'environment' => getenv('M2T_ENVIRONMENT_DIGEST'),
                'invocation' => getenv('M2T_RUN_ID'), 'nonce' => getenv('M2T_DB_OPERATION'),
                'runtime' => getenv('M2T_OPERATION_RUNTIME'), 'image' => getenv('M2T_RUNNER_IMAGE_ID'),
                'status' => (int) $argv[2],
            ]);
        } else {
            throw new RuntimeException('receipt action refused');
        }
    } catch (Throwable) {
        fwrite(STDERR, $action === 'ready' ? "m2t: runner PHP/helper readiness failed\n"
            : ($action === 'read' ? "m2t: durable terminal receipt missing/invalid\n"
                : "m2t: durable terminal receipt write failed; preserve operation journal\n"));
        exit(78);
    }
}
