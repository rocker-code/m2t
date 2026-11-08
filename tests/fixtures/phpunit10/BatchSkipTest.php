<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;

abstract class BatchSkipBase extends TestCase
{
    public function testInheritedSkip(): void
    {
        self::markTestSkipped('controlled inherited skip');
    }
}

final class BatchSkipTest extends BatchSkipBase
{
}
