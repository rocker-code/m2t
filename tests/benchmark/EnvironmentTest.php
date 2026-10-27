<?php
declare(strict_types=1);

namespace M2tBenchmark;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\App\ResourceConnection;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;

/** Fixed, read-only scenario: bootstrap Magento, resolve services and query its database. */
final class EnvironmentTest extends TestCase
{
    public function testDatabaseIsInstalled(): void
    {
        $resource = Bootstrap::getObjectManager()->get(ResourceConnection::class);
        $connection = $resource->getConnection();
        self::assertGreaterThan(0, (int) $connection->fetchOne(
            'SELECT COUNT(*) FROM ' . $connection->quoteIdentifier($resource->getTableName('setup_module'))
        ));
    }

    public function testApplicationConfigurationIsAvailable(): void
    {
        self::assertInstanceOf(
            ScopeConfigInterface::class,
            Bootstrap::getObjectManager()->get(ScopeConfigInterface::class)
        );
    }
}
