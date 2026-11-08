<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;

final class BatchPassTest extends TestCase
{
    public function testPass(): void
    {
        self::assertSame(2, 1 + 1);
    }
}
