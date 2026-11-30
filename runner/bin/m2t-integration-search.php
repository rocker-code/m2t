<?php
declare(strict_types=1);

use Magento\Framework\App\Bootstrap;
use Magento\Framework\App\DeploymentConfig;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\App\State;
use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Autoload\AutoloaderRegistry;
use Magento\Framework\Indexer\ConfigInterface;
use Magento\Framework\Lock\LockManagerInterface;
use Magento\Framework\ObjectManager\ConfigLoaderInterface;
use Magento\Framework\Shell;
use Magento\Framework\Shell\CommandRenderer;
use Magento\Indexer\Model\IndexerFactory;
use Magento\Store\Model\StoreManagerInterface;
use Magento\TestFramework\Application;

try {
    if ($argc !== 2 || !in_array($argv[1], ['observe', 'reindex', 'verify'], true)) {
        throw new RuntimeException('invalid integration search operation');
    }
    $root = '/app/src';
    $tests = "$root/dev/tests/integration";
    require "$root/app/bootstrap.php";
    require "$tests/framework/autoload.php";
    $install = '/m2t/etc/install-config-mysql.php';
    $hash = hash('sha256', sha1_file($install));
    $candidates = glob("$tests/tmp/sandbox-*-$hash/etc/env.php");
    if (count($candidates) !== 1 || is_link($candidates[0]) || realpath($candidates[0]) !== $candidates[0]) {
        throw new RuntimeException('ambiguous generated integration configuration');
    }
    $sandbox = dirname($candidates[0], 2);
    $application = new Application(new Shell(new CommandRenderer()), $sandbox, $install,
        "$tests/etc/config-global.php", "$root/app/etc", State::MODE_DEVELOPER,
        AutoloaderRegistry::getAutoloader(), true);
    if (!$application->isInstalled()) {
        throw new RuntimeException('generated integration installation is unavailable');
    }
    $params = $application->getInitParams();
    $objects = Bootstrap::create(BP, $params + $_SERVER)->getObjectManager();
    $objects->get(State::class)->setAreaCode('adminhtml');
    $objects->configure($objects->get(ConfigLoaderInterface::class)->load('adminhtml'));
    $deployment = $objects->get(DeploymentConfig::class);
    foreach (['host' => 'M2T_DB_HOST', 'dbname' => 'M2T_DB_NAME', 'username' => 'M2T_DB_USER',
              'password' => 'M2T_DB_PASSWORD'] as $field => $environment) {
        if ($deployment->get("db/connection/default/$field") !== getenv($environment)) {
            throw new RuntimeException('integration configuration points outside the owned database');
        }
    }
    $db = $objects->get(ResourceConnection::class)->getConnection();
    if ($db->fetchOne('SELECT DATABASE()') !== getenv('M2T_DB_NAME')) {
        throw new RuntimeException('integration connection did not select the owned schema');
    }
    $scoped = $objects->get(ScopeConfigInterface::class);
    $search = 'catalog/search/opensearch_';
    $prefix = $scoped->getValue($search . 'index_prefix');
    if ($scoped->getValue('catalog/search/engine') !== 'opensearch'
        || $scoped->getValue($search . 'server_hostname') !== getenv('M2T_SEARCH_HOST')
        || (string)$scoped->getValue($search . 'server_port') !== getenv('M2T_SEARCH_PORT')
        || !is_string($prefix) || !preg_match('/\A[a-z0-9_-]+\z/', $prefix)) {
        throw new RuntimeException('integration configuration points outside the owned search node');
    }
    $target = 'catalogsearch_fulltext';
    $indexer = $objects->get(IndexerFactory::class)->create()->load($target);
    $config = $objects->get(ConfigInterface::class);
    $shared = $config->getIndexer($target)['shared_index'];
    foreach ($config->getIndexers() as $id => $item) {
        if ($id !== $target && $shared !== null && $shared === $item['shared_index']) {
            throw new RuntimeException('catalogsearch index has a shared sibling');
        }
    }
    if ($indexer->getId() !== $target || $indexer->isScheduled() || !$indexer->getView()->isIdle()) {
        throw new RuntimeException('integration catalogsearch index is not in the verified realtime mode');
    }
    if ($deployment->get('indexer/use_application_lock')
        && $objects->get(LockManagerInterface::class)->isLocked('INDEXER' . $target)) {
        throw new RuntimeException('integration search application lock is active');
    }
    if ($argv[1] === 'reindex') {
        // Only the selected DB-operation owner invokes this step; the host
        // has just replaced the exact proved storage, with tests still gated.
        if ($indexer->getState()->getData('status') === 'working') {
            $indexer->invalidate();
        }
        $indexer->reindexAll();
    }
    if ($argv[1] !== 'observe') {
        if (!$indexer->isValid()) {
            throw new RuntimeException('native catalogsearch did not finish');
        }
        $handle = curl_init("http://search:9200/_cat/aliases/{$prefix}_*?format=json&h=alias,index");
        curl_setopt_array($handle, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 10]);
        $aliases = json_decode(curl_exec($handle), true, 512, JSON_THROW_ON_ERROR);
        if (curl_getinfo($handle, CURLINFO_RESPONSE_CODE) !== 200) {
            throw new RuntimeException('integration search aliases unavailable');
        }
        $stores = $objects->get(StoreManagerInterface::class)->getStores();
        foreach (array_keys($stores) as $store) {
            $wanted = $prefix . '_product_' . $store;
            $matching = array_values(array_filter($aliases, static fn ($alias) => ($alias['alias'] ?? '') === $wanted));
            if (count($matching) !== 1 || !str_starts_with($matching[0]['index'] ?? '', $wanted . '_v')) {
                throw new RuntimeException('integration search index was not materialized');
            }
        }
        if (!$stores) {
            throw new RuntimeException('integration store dimensions unavailable');
        }
    }
} catch (Throwable $error) {
    fwrite(STDERR, "m2t: selected integration search configuration or index could not be verified\n");
    exit(78);
}
