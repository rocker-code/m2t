<?php
declare(strict_types=1);

// Only the isolated runner evaluates the reviewed PHP test template.
function renderEnvironment(string $scope, string $template, string $target): void
{
    if (!in_array($scope, ['e2e', 'graphql'], true)) {
        throw new RuntimeException('unknown scope');
    }
    $domain = $scope === 'e2e' ? 'magento.test' : 'm2t.test';
    $values = [
        'MAGENTO_BACKEND_FRONTNAME'=>'backend',
        'MAGENTO_DB_HOST'=>getenv('M2T_DB_HOST'), 'MAGENTO_DB_PORT'=>'3306',
        'MAGENTO_DB_NAME'=>getenv('M2T_DB_NAME'), 'MAGENTO_DB_USER'=>getenv('M2T_DB_USER'),
        'MAGENTO_DB_PASSWORD'=>getenv('M2T_DB_PASSWORD'), 'MAGENTO_REDIS_HOST'=>'valkey',
        'MAGENTO_REDIS_PORT'=>'6379', 'MAGENTO_REDIS_PASSWORD'=>'', 'MAGENTO_CACHE_REDIS_DATABASE'=>'0',
        'MAGENTO_PAGE_CACHE_REDIS_DATABASE'=>'1', 'MAGENTO_SESSION_REDIS_DATABASE'=>'2',
        'MAGENTO_MODE'=>'developer', 'MAGENTO_DOWNLOADABLE_DOMAIN'=>$domain,
        'OPENSEARCH_HOST'=>'search', 'OPENSEARCH_PORT'=>'9200', 'OPENSEARCH_INDEX_PREFIX'=>'m2t_functional',
        'MAGENTO_RABBITMQ_HOST'=>'amqp', 'MAGENTO_RABBITMQ_PORT'=>'5672',
        'MAGENTO_RABBITMQ_USER'=>'guest', 'MAGENTO_RABBITMQ_PASSWORD'=>'guest', 'MAGENTO_RABBITMQ_VHOST'=>'/',
    ];
    if ($scope === 'e2e') {
        // The original E2E dump adapter has its own fixed fixture contract.
        $values['MAGENTO_CRYPT_KEY'] = 'base64:sseBIlgE4k2ojvkjVmEkdu0PuEDu+2JKE8FIxpTBkSQ=';
    }
    $replace = [];
    foreach ($values as $name => $value) {
        if (!is_string($value)) {
            throw new RuntimeException('missing scoped service value');
        }
        $replace['${' . $name . '}'] = $value;
    }
    if (is_link($template) || !is_file($template) || filesize($template) > 2097152
        || is_link($target) || is_link(dirname($target))) {
        throw new RuntimeException('unsafe template or destination');
    }
    $source = file_get_contents($template);
    if ($scope === 'graphql') {
        if (preg_match_all('~[\'"]key[\'"]\s*=>\s*[\'"](base64:[A-Za-z0-9+/]{43}=|[A-Za-z0-9]{32})[\'"]~', $source, $keys) !== 1) {
            throw new RuntimeException('invalid fixture key');
        }
        $key = $keys[1][0];
    } else {
        $key = $values['MAGENTO_CRYPT_KEY'];
    }
    $output = strtr($source, $replace);
    if (str_contains($output, '${')) {
        throw new RuntimeException('unresolved setting');
    }
    $temporary = tempnam(dirname($target), '.m2t-env-');
    try {
        if (file_put_contents($temporary, $output) !== strlen($output)) {
            throw new RuntimeException('incomplete write');
        }
        $env = require $temporary;
        $db = $env['db']['connection']['default'];
        $amqp = $env['queue']['amqp'];
        $cache = $env['cache']['frontend']['default']['backend_options'];
        $page = $env['cache']['frontend']['page_cache']['backend_options'];
        $session = $env['session']['redis'];
        $search = $env['system']['default']['catalog']['search'];
        $host = getenv('M2T_DB_HOST') . ':3306';
        if ($env['crypt']['key'] !== $key || $env['downloadable_domains'] !== [$domain]
            || $env['MAGE_MODE'] !== 'developer' || $env['remote_storage']['driver'] !== 'file'
            || $db['host'] !== $host || $db['dbname'] !== getenv('M2T_DB_NAME')
            || $db['username'] !== getenv('M2T_DB_USER') || $db['password'] !== getenv('M2T_DB_PASSWORD')
            || $amqp['host'] !== 'amqp' || $amqp['user'] !== 'guest' || $amqp['password'] !== 'guest'
            || $cache['server'] !== 'valkey' || $page['server'] !== 'valkey' || $session['host'] !== 'valkey'
            || $cache['password'] !== '' || $page['password'] !== '' || $session['password'] !== ''
            || $search['opensearch_server_hostname'] !== 'search' || $search['opensearch_enable_auth'] !== '0'
            || $search['opensearch_index_prefix'] !== 'm2t_functional') {
            throw new RuntimeException('unsafe service configuration');
        }
        array_walk_recursive($env, static function ($value, $name) use ($host, $domain) {
            if (!is_string($name) || !is_string($value) || $value === '') {
                return;
            }
            if ((preg_match('/(?:^|[_-])(?:password|secret|token|api_key|private_key)$/i', $name)
                    && !in_array($value, [getenv('M2T_DB_PASSWORD'), 'guest'], true))
                || (preg_match('/(?:^|[_-])(?:host|server|servers|hostname|endpoint)$/i', $name)
                    && !in_array($value, [$host, 'amqp', 'valkey', 'search', $domain], true))
                || (preg_match('/(?:url|uri)$/i', $name) && preg_match('~^https?://~i', $value)
                    && !str_starts_with("$value/", "http://$domain:8080/"))) {
                throw new RuntimeException('unsafe endpoint or credential');
            }
        });
        if (!rename($temporary, $target)) {
            throw new RuntimeException('publication failed');
        }
    } finally {
        if (is_file($temporary)) {
            unlink($temporary);
        }
    }
}

umask(0077);
set_error_handler(static function () { throw new RuntimeException('invalid template'); });
try {
    renderEnvironment($argv[1], $argv[2], $argv[3]);
} catch (Throwable $error) {
    fwrite(STDERR, "m2t: unsafe or unresolved test environment template\n");
    exit(78);
}
