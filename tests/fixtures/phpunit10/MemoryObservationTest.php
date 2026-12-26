<?php
declare(strict_types=1);

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\RunInSeparateProcess;
use PHPUnit\Framework\TestCase;

final class MemoryObservationTest extends TestCase
{
    private static string $retained = '';

    protected function setUp(): void
    {
        if ($this->name() !== 'testRepeatedIsolation') {
            return;
        }
        $path = '/tmp/profile-repeated';
        $firstOccurrence = !is_file($path);
        file_put_contents($path, getmypid() . "\n", FILE_APPEND);
        if ($firstOccurrence) {
            self::markTestSkipped('first occurrence skipped in setUp');
        }
        exit(7);
    }

    public function testAllocation(): void
    {
        self::assertSame(getenv('EXPECTED_LIMIT'), ini_get('memory_limit'));
        self::assertSame('../../../../../m2t/etc/install-config-mysql.php', TESTS_INSTALL_CONFIG_FILE);
        self::assertFileExists(TESTS_INSTALL_CONFIG_FILE);
        self::assertFalse(getenv('M2T_PHP_MEMORY_OBSERVER'));
        // An included prepend must not register a second observer.
        require '/m2t/lib/m2t-php-memory.php';
        $buffer = str_repeat('x', 5 * 1024 * 1024);
        self::assertSame(5 * 1024 * 1024, strlen($buffer));
    }

    public function testExhaustion(): void
    {
        str_repeat('x', 32 * 1024 * 1024);
    }

    public function testPrintedLookalike(): void
    {
        fwrite(STDERR, "PHP Fatal error: Allowed memory size of 12582912 bytes exhausted (tried to allocate 33554464 bytes)\n");
        exit(255);
    }

    public function testChildExhaustion(): void
    {
        passthru(escapeshellarg(PHP_BINARY)
            . ' -d auto_prepend_file=/m2t/etc/prepend.php -d memory_limit=8M'
            . ' ' . escapeshellarg(__DIR__ . '/memory-child.php'), $status);
        self::assertSame(255, $status);
        exit(255);
    }

    public function testAssertionFailure(): void
    {
        self::assertSame('expected', 'actual');
    }

    public function testUnobservableTermination(): void
    {
        posix_kill(getmypid(), SIGKILL);
    }

    public function testProfileParent(): void
    {
        $this->retain('parent', 5);
    }

    public static function profileSizes(): iterable
    {
        yield 'named data set' => [9];
    }

    #[DataProvider('profileSizes')]
    #[RunInSeparateProcess]
    public function testProfileIsolated(int $size): void
    {
        $this->retain('isolated', $size);
    }

    #[RunInSeparateProcess]
    public function testIsolatedAbort(): void
    {
        file_put_contents('/tmp/profile-abort', (string) getmypid());
        exit(7);
    }

    #[RunInSeparateProcess]
    public function testRepeatedIsolation(): void
    {
        self::fail('setUp should skip or abort before running the test body');
    }

    #[RunInSeparateProcess]
    public function testSkipInBody(): void
    {
        $this->retain('body-skip', 7);
        self::markTestSkipped('skipped after preparation');
    }

    private function retain(string $name, int $size): void
    {
        self::assertFalse(getenv('M2T_TEST_MEMORY_REQUEST'));
        self::assertFalse(getenv('M2T_TEST_MEMORY_OBSERVER'));
        $before = memory_get_usage(true);
        self::$retained = str_repeat('x', $size * 1024 * 1024);
        $after = memory_get_usage(true);
        file_put_contents("/tmp/profile-$name", json_encode([getenv('M2T_RUN_ID'), getmypid(), $before, $after]));
        self::assertSame($size * 1024 * 1024, strlen(self::$retained));
    }
}
