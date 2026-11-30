<?php
declare(strict_types=1);

use Composer\InstalledVersions;
use Magento\CatalogSearch\Model\Indexer\Fulltext;
use Magento\CatalogSearch\Model\ResourceModel\Fulltext as FulltextResource;
use Magento\Framework\App\Bootstrap;
use Magento\Framework\App\DeploymentConfig;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\App\State;
use Magento\Framework\Indexer\Config\DependencyInfoProviderInterface;
use Magento\Framework\Indexer\ConfigInterface;
use Magento\Framework\Interception\PluginListInterface;
use Magento\Framework\Lock\LockManagerInterface;
use Magento\Framework\ObjectManager\ConfigLoaderInterface;
use Magento\Indexer\Model\Indexer;
use Magento\Indexer\Model\Indexer\CacheCleaner;
use Magento\Indexer\Model\IndexerFactory;
use Magento\Store\Model\StoreDimensionProvider;

function exactClass(object $instance, string $expected): bool
{
    return in_array(get_class($instance), [$expected, $expected . '\\Interceptor'], true);
}

function callbacks(PluginListInterface $plugins, string $type, string $method, ?string $allowed = null): void
{
    $chain = $plugins->getNext($type, $method);
    foreach ($chain ?: [] as $hooks) {
        foreach ((array)$hooks as $code) {
            if ($allowed === null || !exactClass($plugins->getPlugin($type, $code), $allowed)) {
                throw new RuntimeException('unexpected native indexer callback');
            }
        }
    }
}

function checkCatalogsearch(array $args): array
{
    [$operation, $root, $expectedState] = $args;
    if (!in_array($operation, ['observe', 'reindex'], true)
        || !in_array($expectedState, ['valid', 'partial'], true)
        || !chdir($root)) {
        throw new RuntimeException('invalid catalogsearch operation');
    }
    require "$root/app/bootstrap.php";
    if (InstalledVersions::getPrettyVersion('magento/module-indexer') !== '100.4.8'
        || InstalledVersions::getPrettyVersion('magento/module-catalog-search') !== '102.0.8') {
        throw new RuntimeException('unsupported catalogsearch SQL write contract');
    }

    $objects = Bootstrap::create(BP, $_SERVER)->getObjectManager();
    $objects->get(State::class)->setAreaCode('adminhtml');
    $objects->configure($objects->get(ConfigLoaderInterface::class)->load('adminhtml'));
    $target = 'catalogsearch_fulltext';
    $factory = $objects->get(IndexerFactory::class);
    $indexer = $factory->create()->load($target);
    if (!exactClass($indexer, Indexer::class) || $indexer->getId() !== $target
        || ltrim($indexer->getActionClass(), '\\') !== Fulltext::class || $indexer->getViewId() !== $target) {
        throw new RuntimeException('catalogsearch indexer or action is not the inspected native implementation');
    }
    $configuration = $objects->get(ConfigInterface::class);
    $shared = $configuration->getIndexer($target)['shared_index'];
    foreach ($configuration->getIndexers() as $id => $item) {
        if ($id !== $target && $shared !== null && $item['shared_index'] === $shared) {
            throw new RuntimeException('catalogsearch has a shared-index sibling');
        }
    }
    $dependencies = $objects->get(DependencyInfoProviderInterface::class)->getIndexerIdsToRunBefore($target);
    foreach ($dependencies as $id) {
        if ($id === $target || !$factory->create()->load($id)->isValid()) {
            throw new RuntimeException('catalogsearch prerequisite index is not valid');
        }
    }
    $view = $indexer->getView();
    if ($view->isEnabled() || !$view->isIdle() || $indexer->isScheduled()) {
        throw new RuntimeException('catalogsearch realtime view is not disabled and idle');
    }

    // Inspect the action instance and actual dimension iterator selected by
    // the same native factory reindexAll uses, including area-specific DI.
    $action = (new ReflectionMethod(Indexer::class, 'getActionInstance'))->invoke($indexer);
    if (!exactClass($action, Fulltext::class)) {
        throw new RuntimeException('catalogsearch callback differs from the verified fixture');
    }
    $provider = (new ReflectionProperty(Fulltext::class, 'dimensionProvider'))->getValue($action);
    $resource = (new ReflectionProperty(Fulltext::class, 'fulltextResource'))->getValue($action);
    if (!exactClass($provider, StoreDimensionProvider::class) || !exactClass($resource, FulltextResource::class)) {
        throw new RuntimeException('catalogsearch resource or dimensions differ from the verified fixture');
    }
    $plugins = $objects->get(PluginListInterface::class);
    callbacks($plugins, Indexer::class, 'reindexAll');
    callbacks($plugins, Indexer::class, 'invalidate');
    callbacks($plugins, Fulltext::class, 'executeFull', CacheCleaner::class);
    callbacks($plugins, Fulltext::class, 'executeByDimensions');
    callbacks($plugins, FulltextResource::class, 'resetSearchResultsByStore');

    $stores = [];
    foreach ($provider->getIterator() as $dimensions) {
        $dimension = $dimensions[StoreDimensionProvider::DIMENSION_NAME] ?? null;
        $value = $dimension?->getValue();
        if (count($dimensions) !== 1 || !is_string($value) || !preg_match('/\A(?:0|[1-9][0-9]{0,4})\z/', $value)
            || (int)$value > 65535 || in_array((int)$value, $stores, true)) {
            throw new RuntimeException('unsupported catalogsearch store dimensions');
        }
        $stores[] = (int)$value;
    }
    if (!$stores) {
        throw new RuntimeException('no catalogsearch store dimensions were found');
    }
    sort($stores, SORT_NUMERIC);

    $db = $objects->get(ResourceConnection::class);
    $connection = $db->getConnection();
    $table = $db->getTableName('indexer_state');
    $rows = $connection->fetchAll($connection->select()->from($table, ['state_id', 'status'])
        ->where('indexer_id = ?', $target));
    if (count($rows) !== 1 || (string)$indexer->getState()->getId() !== (string)$rows[0]['state_id']) {
        throw new RuntimeException('expected one exact native catalogsearch state row');
    }
    $status = $rows[0]['status'];
    $allowed = $expectedState === 'valid' ? ['valid'] : ['valid', 'invalid', 'working'];
    if (!in_array($status, $allowed, true)) {
        throw new RuntimeException('catalogsearch state is not valid for the recorded attempt');
    }
    if ($objects->get(DeploymentConfig::class)->get('indexer/use_application_lock')
        && $objects->get(LockManagerInterface::class)->isLocked('INDEXER' . $target)) {
        throw new RuntimeException('catalogsearch application lock is still active');
    }

    if ($operation === 'reindex') {
        // The caller has already proved the original SQL inputs, the partial
        // write set and quiescence, and recorded this attempt's DB clock.
        if ($status === 'working') {
            $indexer->invalidate();
        }
        $indexer->reindexAll();
        if ($connection->fetchOne($connection->select()->from($table, 'status')
                ->where('state_id = ?', $rows[0]['state_id'])) !== 'valid') {
            throw new RuntimeException('native catalogsearch did not complete');
        }
    }
    return ['stores' => $stores, 'state_id' => (int)$rows[0]['state_id'], 'status' => $status];
}

$level = ob_get_level();
ob_start();
try {
    if ($argc !== 4) {
        throw new RuntimeException('missing selected catalogsearch operation');
    }
    $result = checkCatalogsearch(array_slice($argv, 1));
    while (ob_get_level() > $level) {
        ob_end_clean();
    }
    echo json_encode($result, JSON_THROW_ON_ERROR), "\n";
} catch (Throwable $error) {
    while (ob_get_level() > $level) {
        ob_end_clean();
    }
    // Native Magento exceptions can include DB/auth details.
    fwrite(STDERR, "m2t: cannot prove the scoped native catalogsearch operation; search transition remains pending\n");
    exit(78);
}
