<?php
declare(strict_types=1);

use PHPUnit\Event\Code\Phpt;
use PHPUnit\Event\Code\Test;
use PHPUnit\Event\Event;
use PHPUnit\Event\Facade;
use PHPUnit\Event\Test\Errored;
use PHPUnit\Event\Test\Finished;
use PHPUnit\Event\Test\MarkedIncomplete;
use PHPUnit\Event\Test\PreparationFailed;
use PHPUnit\Event\Test\PreparationStarted;
use PHPUnit\Event\Test\Prepared;
use PHPUnit\Event\Test\Skipped;
use PHPUnit\Event\Telemetry\Info;
use PHPUnit\Event\Telemetry\MemoryUsage;
use PHPUnit\Event\TestRunner\ExecutionFinished;
use PHPUnit\Event\TestSuite\Finished as SuiteFinished;
use PHPUnit\Event\TestSuite\Started as SuiteStarted;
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
    !class_exists(Phpt::class) ||
    !class_exists(Prepared::class) ||
    !class_exists(PreparationFailed::class) ||
    !class_exists(SuiteStarted::class) ||
    !class_exists(SuiteFinished::class) ||
    !class_exists(ExecutionFinished::class)) {
    return;
}

Facade::instance()->registerTracer(new class($runId) implements Tracer {
    private int $occurrence = 0;
    private ?string $test = null;
    private ?int $before = null;
    private ?Test $preparation = null;
    private bool $canFinish = false;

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

            if ($event instanceof SuiteStarted || $event instanceof SuiteFinished) {
                $this->close(null);
            } elseif ($event instanceof PreparationStarted) {
                $this->close(null);
                $test = $event->test();
                if ($test instanceof Phpt) {
                    // PHPT publishes fresh parent-side objects for each event.
                    // Track its ID once, without treating them as test samples.
                    $this->open($test->id(), null);
                } else {
                    $this->open($test->id(), $this->bytes($event));
                    $this->preparation = $test;
                }
            } elseif ($event instanceof Prepared || $event instanceof PreparationFailed) {
                // PHPUnit 10.5 only emits the ordinary Finish if preparation
                // reached one of these events in this occurrence.
                $this->canFinish = $this->preparation === $event->test();
            } elseif ($event instanceof Finished) {
                $this->recognize($event->test()->id());
                $this->close($this->canFinish && $this->before !== null ? $this->bytes($event) : null);
            } elseif ($event instanceof Errored || $event instanceof Skipped || $event instanceof MarkedIncomplete) {
                $test = $event->test();
                // Outcomes from runBare share its test object. A synthetic
                // parent error after an aborted child has a different object,
                // even when its display ID repeats the preceding occurrence.
                if ($this->preparation !== null && $this->preparation !== $test) {
                    $this->close(null);
                }
                $this->recognize($test->id());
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
        $this->preparation = null;
        $this->canFinish = false;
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
