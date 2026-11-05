<?php
// Only the parent PHPUnit CLI owns events. Isolated test children must stay silent.
if (basename($_SERVER['argv'][0] ?? '') !== 'phpunit') {
    return;
}

try {
    $autoload = dirname($_SERVER['argv'][0]) . '/../autoload.php';
    if (!is_readable($autoload)) {
        throw new RuntimeException('project autoloader unavailable');
    }
    require_once $autoload;
    if (!class_exists(\PHPUnit\Event\Facade::class) ||
        !interface_exists(\PHPUnit\Event\Tracer\Tracer::class) ||
        !class_exists(\PHPUnit\Event\Test\PreparationStarted::class) ||
        !class_exists(\PHPUnit\Event\Test\Passed::class) ||
        !method_exists(\PHPUnit\Event\Facade::class, 'registerTracer')) {
        throw new RuntimeException('PHPUnit 10+ event API unavailable');
    }

    \PHPUnit\Event\Facade::instance()->registerTracer(new class implements \PHPUnit\Event\Tracer\Tracer {
        public function trace(\PHPUnit\Event\Event $event): void
        {
            try {
                $name = match (true) {
                    $event instanceof \PHPUnit\Event\Test\PreparationStarted => 'Started',
                    $event instanceof \PHPUnit\Event\Test\Passed => 'Passed',
                    $event instanceof \PHPUnit\Event\Test\Failed => 'Failed',
                    $event instanceof \PHPUnit\Event\Test\Errored => 'Errored',
                    $event instanceof \PHPUnit\Event\Test\Skipped => 'Skipped',
                    $event instanceof \PHPUnit\Event\Test\MarkedIncomplete => 'Marked Incomplete',
                    $event instanceof \PHPUnit\Event\Test\ConsideredRisky => 'Considered Risky',
                    $event instanceof \PHPUnit\Event\Test\PreparationFailed => 'Preparation Failed',
                    default => null,
                };
                if ($name !== null) {
                    fwrite(STDERR, 'Test ' . $name . ' (' . $event->test()->id() . ")\n");
                }
            } catch (\Throwable $ignored) {
                // Observability must never change the test outcome.
            }
        }
    });
} catch (\Throwable $error) {
    // Do not disclose exception messages: they can contain user configuration.
    fwrite(STDERR, "m2t: warning: per-test progress disabled (activation failed)\n");
}
