<?php

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\RunInSeparateProcess;
use PHPUnit\Framework\TestCase;

final class LiveProgressTest extends TestCase
{
    public function testPassing(): void { self::assertTrue(true); }

    public static function values(): iterable { yield 'named data set' => [1]; }

    #[DataProvider('values')]
    public function testDataSet(int $value): void { self::assertSame(1, $value); }

    public function testSleeping(): void { sleep(3); self::assertTrue(true); }

    #[RunInSeparateProcess]
    public function testSeparateProcess(): void { self::assertTrue(true); }

    public function testSecretSentinel(): void { self::assertSame('SECRET_SENTINEL_27384', 'SECRET_SENTINEL_27384'); }

    public function testSkipped(): void { self::markTestSkipped('fixture skipped'); }

    public function testErrored(): void { throw new RuntimeException('fixture error'); }

    public function testRisky(): void { /* PHPUnit marks tests with no assertions risky. */ }

    public function testFailed(): void { self::assertSame(['expected' => 'left'], ['expected' => 'right'], 'fixture diff message'); }
}
