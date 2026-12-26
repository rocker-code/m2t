<?php
declare(strict_types=1);

// This prepend runs in the designated PHPUnit interpreter, before application code.
(static function (): void {
    $launch = getenv('M2T_PHP_MEMORY_OBSERVER');
    if ($launch === false) {
        return;
    }
    putenv('M2T_PHP_MEMORY_OBSERVER');
    unset($_SERVER['M2T_PHP_MEMORY_OBSERVER'], $_ENV['M2T_PHP_MEMORY_OBSERVER']);
    $pid = getmypid();
    if (!preg_match('~^([1-9][0-9]*):(/m2t/out/\.php-memory\.[a-zA-Z0-9]{8})\z~', $launch, $match)
        || $match[1] !== (string) $pid) {
        return;
    }

    $scratch = $match[2];
    $reserve = str_repeat(' ', 65536);
    register_shutdown_function(static function () use ($scratch, $pid, &$reserve): void {
        if (getmypid() !== $pid) {
            return;
        }
        $reserve = null;
        $error = error_get_last();
        $peak = memory_get_peak_usage(true);
        $setting = ini_get('memory_limit');
        $exhausted = ($error['type'] ?? null) === E_ERROR
            && preg_match('/^Allowed memory size of [0-9]+ bytes exhausted \(tried to allocate [0-9]+ bytes\)\z/',
                $error['message']) === 1;

        // Leave the application's error handler and native diagnostics alone.
        set_error_handler(static fn (): bool => true);
        try {
            // Use the same quantity parser as the PHP memory_limit setting.
            $limit = $setting === false ? null : ini_parse_quantity($setting);
            $record = implode("\t", [
                'v1',
                $limit === -1 || $limit > 0 ? $limit : '-',
                $peak > 0 ? $peak : '-',
                $exhausted ? '1' : '0',
            ]) . "\n";
            $temporary = "$scratch/.sample";
            if (file_put_contents($temporary, $record) === strlen($record)) {
                rename($temporary, "$scratch/sample");
            }
        } catch (Throwable) {
            // A missing observation must never replace the test result.
        } finally {
            restore_error_handler();
        }
    });
})();
