<?php
declare(strict_types=1);
$bufferLevel = ob_get_level();
ob_start();
try {
    if ($argc !== 3 || !in_array($argv[1], ['all', 'invalid'], true)) {
        throw new RuntimeException('invalid index observation');
    }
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
        if ($argv[1] === 'all' || !$indexer->isValid()) {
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
