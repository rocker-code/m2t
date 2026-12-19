<?php
declare(strict_types=1);
// The caller supplies only validated declarative settings and the observed origin.
[$script, $action, $url, $locale, $currency, $timezone] = $argv;
$settings = [
    'web/unsecure/base_url' => $url, 'web/secure/base_url' => $url,
    'web/secure/use_in_frontend' => '0', 'web/secure/use_in_adminhtml' => '0',
    'web/url/redirect_to_base' => '0', 'web/seo/use_rewrites' => '1',
    'general/locale/code' => $locale, 'general/locale/timezone' => $timezone,
    'currency/options/base' => $currency, 'currency/options/default' => $currency,
    'currency/options/allow' => $currency, 'catalog/search/engine' => 'opensearch',
    'catalog/search/opensearch_server_hostname' => 'search',
    'catalog/search/opensearch_server_port' => '9200',
    'catalog/search/opensearch_index_prefix' => 'm2t_functional',
    'catalog/search/opensearch_enable_auth' => '0',
];
$file = 'app/etc/env.php';
if ($action === 'configure') {
    $env = require $file;
    foreach ($settings as $path => $value) {
        [$section, $group, $key] = explode('/', $path);
        $env['system']['default'][$section][$group][$key] = $value;
    }
    $env['MAGE_MODE'] = 'developer';
    $env['downloadable_domains'] = ['127.0.0.1'];
    if (!file_put_contents($file, "<?php\nreturn " . var_export($env, true) . ";\n")) {
        exit(78);
    }
    exit;
}
require 'app/bootstrap.php';
$om = \Magento\Framework\App\Bootstrap::create(BP, $_SERVER)->getObjectManager();
$config = $om->get(\Magento\Framework\App\Config\ScopeConfigInterface::class);
foreach ($om->get(\Magento\Store\Model\StoreManagerInterface::class)->getStores() as $store) {
    foreach ($settings as $path => $expected) {
        if ((string)$config->getValue($path, 'store', $store->getCode()) !== $expected) {
            fwrite(STDERR, "Conflicting effective test setting: $path\n");
            exit(78);
        }
    }
}
