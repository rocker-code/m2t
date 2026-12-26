<?php
declare(strict_types=1);

use PHPUnit\Event\Event;
use PHPUnit\Event\Facade;
use PHPUnit\Event\Test\Errored;
use PHPUnit\Event\Test\Finished;
use PHPUnit\Event\Test\MarkedIncomplete;
use PHPUnit\Event\Test\PreparationStarted;
use PHPUnit\Event\Test\Skipped;
use PHPUnit\Event\Telemetry\Info;
use PHPUnit\Event\Telemetry\MemoryUsage;
use PHPUnit\Event\TestRunner\ExecutionFinished;
use PHPUnit\Event\Tracer\Tracer;
use PHPUnit\Runner\Version;

// Do not infer child event provenance from API shape alone. 10.5 forwards the
// child's captured lifecycle events in order, or emits a parent error when
// those events could not be recovered.
if (!str_starts_with(Version::id(), '10.5.') ||
    !interface_exists(Tracer::class) ||
    !method_exists(PreparationStarted::class, 'telemetryInfo') ||
    !method_exists(Finished::class, 'telemetryInfo') ||
    !method_exists(Info::class, 'memoryUsage') ||
    !method_exists(MemoryUsage::class, 'bytes') ||
    !class_exists(ExecutionFinished::class)) {
    return;
}

Facade::instance()->registerTracer(new class($runId) implements Tracer {
    private int $occurrence = 0;
    private ?string $test = null;
    private ?int $before = null;

    public function __construct(private readonly string $runId)
    {
    }

    public function trace(Event $event): void
    {
        try {
            if ($event instanceof ExecutionFinished) {
                $this->close(null);
                $this->write(['done', $this->occurrence]);
                return;
            }

            if ($event instanceof PreparationStarted) {
                $this->close(null);
                $this->open($event->test()->id(), $this->bytes($event));
            } elseif ($event instanceof Finished) {
                $this->recognize($event->test()->id());
                $this->close($this->before === null ? null : $this->bytes($event));
            } elseif ($event instanceof Errored || $event instanceof Skipped || $event instanceof MarkedIncomplete) {
                // An outcome can identify a test without proving it prepared
                // (for example, the parent reports an aborted isolated child).
                $this->recognize($event->test()->id());
            }
        } catch (\Throwable $ignored) {
            // Never mix endpoints after an observation error.
            $this->before = null;
        }
    }

    private function bytes(PreparationStarted|Finished $event): ?int
    {
        try {
            $bytes = $event->telemetryInfo()->memoryUsage()->bytes();
            return $bytes >= 0 ? $bytes : null;
        } catch (\Throwable $ignored) {
            return null;
        }
    }

    private function recognize(string $test): void
    {
        if ($this->test !== $test) {
            $this->close(null);
            $this->open($test, null);
        }
    }

    private function open(string $test, ?int $before): void
    {
        $this->test = $test;
        $this->before = $before;
        $this->write(['start', ++$this->occurrence, $test, $before]);
    }

    private function close(?int $after): void
    {
        if ($this->test === null) {
            return;
        }
        $before = $this->before;
        $this->test = null;
        $this->before = null;
        if ($before !== null && $after !== null) {
            $this->write(['sample', $this->occurrence, $before, $after, $after - $before]);
        } else {
            $this->write(['unavailable', $this->occurrence]);
        }
    }

    private function write(array $record): void
    {
        $json = json_encode($record);
        if ($json !== false && strlen($json) <= 4000) {
            // Native PHPUnit output can end mid-line in the combined host log.
            @fwrite(STDERR, "\nM2T_TEST_MEMORY_V1\t{$this->runId}\t{$json}\n");
        }
    }
});
