<?php
declare(strict_types=1);
$bufferLevel = ob_get_level();
ob_start();
try {
    $observation = $argv[1] ?? '';
    if ($argc < 3 || !in_array($observation, ['all', 'invalid', 'scheduled'], true)
        || ($observation === 'scheduled' ? $argc < 4 : $argc !== 3)) {
        throw new RuntimeException('invalid index observation');
    }
    $policy = array_slice($argv, 3);
    $root = realpath($argv[2]) ?: throw new RuntimeException('application snapshot missing');
    require "$root/app/bootstrap.php";
    $bootstrap = \Magento\Framework\App\Bootstrap::create(BP, $_SERVER);
    $objects = $bootstrap->getObjectManager();
    // Match Magento's indexer command context, including area-specific plugins.
    $objects->get(\Magento\Framework\App\State::class)->setAreaCode('adminhtml');
    $loader = $objects->get(\Magento\Framework\ObjectManager\ConfigLoaderInterface::class);
    $objects->configure($loader->load('adminhtml'));
    $collection = $objects
        ->get(\Magento\Indexer\Model\Indexer\CollectionFactory::class)->create();
    $ids = [];
    foreach ($collection->getItems() as $indexer) {
        $id = $indexer->getId();
        if (!is_string($id) || !preg_match('/^[A-Za-z0-9_]+$/D', $id)) {
            throw new RuntimeException('invalid index identity');
        }
        if ($observation === 'scheduled') {
            if (!in_array($id, $policy, true)) {
                continue;
            }
            $scheduled = $indexer->isScheduled();
            if (!is_bool($scheduled)) {
                throw new RuntimeException('unknown index mode');
            }
            if ($scheduled) {
                $ids[] = $id;
            }
        } elseif ($observation === 'all' || !$indexer->isValid()) {
            $ids[] = $id;
        }
    }
    sort($ids, SORT_STRING);
    while (ob_get_level() > $bufferLevel) {
        ob_end_clean();
    }
    foreach ($ids as $id) {
        echo $id, "\n";
    }
} catch (Throwable $error) {
    while (ob_get_level() > $bufferLevel) {
        ob_end_clean();
    }
    fwrite(STDERR, "m2t: cannot verify scoped Magento index state; preparation remains invalid\n");
    exit(78);
}
