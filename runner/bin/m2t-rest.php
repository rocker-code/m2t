<?php
declare(strict_types=1);

use Magento\Framework\Acl\AclResource\ProviderInterface;
use Magento\Framework\App\ResourceConnection;
use Magento\Authorization\Model\UserContextInterface;
use Magento\Integration\Api\IntegrationServiceInterface;
use Magento\TestFramework\Authentication\OauthHelper;
use Magento\TestFramework\Helper\Bootstrap;

final class M2tRestException extends RuntimeException
{
}

final class M2tRest
{
    private const BASE = 'http://m2t.test:8080/';
    private const API = '/app/src/dev/tests/api-functional/';

    private static function request(string $url, array $headers = []): array
    {
        $curl = curl_init($url);
        curl_setopt_array($curl, [
            CURLOPT_RETURNTRANSFER => true, CURLOPT_HTTPHEADER => $headers,
            CURLOPT_CONNECTTIMEOUT => 2, CURLOPT_TIMEOUT => 10, CURLOPT_MAXREDIRS => 0,
            CURLOPT_PROXY => '', CURLOPT_MAXFILESIZE => 2097152,
        ]);
        $body = curl_exec($curl);
        return [curl_getinfo($curl, CURLINFO_RESPONSE_CODE), is_string($body) ? json_decode($body, true) : null];
    }

    public static function ready(int $code, mixed $countries): bool
    {
        if ($code !== 200 || !is_array($countries) || !$countries || !array_is_list($countries)) {
            return false;
        }
        foreach ($countries as $country) {
            if (!is_string($country['id'] ?? null) || !preg_match('/^[A-Z]{2}$/D', $country['id'])
                || $country['id'] !== ($country['two_letter_abbreviation'] ?? null)) {
                return false;
            }
        }
        return true;
    }

    public static function probe(): bool
    {
        return self::ready(...self::request(self::BASE . 'rest/V1/directory/countries'));
    }

    public static function leaf(array $nodes, string $id): bool
    {
        foreach ($nodes as $node) {
            if ($node['id'] === $id) {
                return $id !== 'Magento_Backend::admin' && empty($node['children']);
            }
            if (self::leaf($node['children'] ?? [], $id)) {
                return true;
            }
        }
        return false;
    }

    // Preload a private copy of the native helper with its all-access fallback disabled.
    // Even a test clearing the cache cannot create a second identity.
    private static function loadHelper(): void
    {
        $file = self::API . 'framework/Magento/TestFramework/Authentication/OauthHelper.php';
        $source = file_get_contents($file);
        $factory = 'protected static function _createIntegration($resources)';
        $guard = <<<'PHP'
        static $used = false;
        if ($used || $resources !== []) {
            throw new \M2tRestException('REST identity replacement refused');
        }
        $used = true;
PHP;
        $source = preg_replace_callback('/' . preg_quote($factory, '/') . '\s*\{/',
            static fn($m) => $m[0] . "\n" . $guard, $source, -1, $count);
        if ($count !== 1 || class_exists(OauthHelper::class, false)
            || !str_contains($source, 'if (!self::$_apiCredentials) {')
            || !str_contains($source, 'self::_createIntegration($resources)')
            || !str_contains($source, '$params[\'resource\'] = $resources;')) {
            throw new M2tRestException('Unsupported REST OAuth helper');
        }
        $source = str_replace('if (!self::$_apiCredentials) {',
            'if ($integrationModel !== null) { throw new \M2tRestException("REST identity override"); }'
            . ' if (!self::$_apiCredentials) {', $source);
        $copy = '/m2t/etc/rest-oauth.php';
        if (file_put_contents($copy, $source) !== strlen($source)) {
            throw new M2tRestException('REST helper unavailable');
        }
        require_once $copy;
        if (!class_exists(OauthHelper::class, false)) {
            throw new M2tRestException('REST helper did not load');
        }
    }

    private static function grant(object $manager, ResourceConnection $storage, int $id, string $resource): void
    {
        // Rules::saveRel adds Magento_Backend::admin to every nonempty list.
        // Only touch this newly created parentless integration role, starting empty.
        $db = $storage->getConnection();
        $roles = $storage->getTableName('authorization_role');
        $rules = $storage->getTableName('authorization_rule');
        $role = $db->fetchCol($db->select()->from($roles, ['role_id'])
            ->where('user_type = ?', UserContextInterface::USER_TYPE_INTEGRATION)
            ->where('user_id = ?', $id)->where('parent_id = ?', 0));
        if ($id < 1 || count($role) !== 1 || (int)$role[0] < 1
            || $db->fetchCol($db->select()->from($rules, ['rule_id'])->where('role_id = ?', $role[0]))) {
            throw new M2tRestException('REST integration role is not empty');
        }
        if ($resource !== '') {
            $db->insert($rules, ['role_id' => $role[0], 'resource_id' => $resource,
                'privileges' => '', 'permission' => 'allow']);
        }
        $manager->get(\Magento\Framework\Acl\Builder::class)->resetRuntimeAcl();
        $grants = $manager->get(IntegrationServiceInterface::class)->getSelectedResources($id);
        if (array_values($grants) !== ($resource === '' ? [] : [$resource])) {
            throw new M2tRestException('Unexpected REST grants');
        }
    }

    public static function authorize(): void
    {
        if (TESTS_WEB_API_ADAPTER !== 'rest' || TESTS_BASE_URL !== self::BASE
            || TESTS_MAGENTO_INSTALLATION !== 'disabled' || TESTS_CLEANUP !== 'enabled'
            || GENERATE_REST_DOCUMENTATION || TESTS_WEBSERVICE_USER || TESTS_WEBSERVICE_APIKEY
            || realpath(self::API . TESTS_INSTALL_CONFIG_FILE) !== '/m2t/etc/install-functional.php') {
            throw new M2tRestException('Unsafe effective REST configuration');
        }
        $resource = (string)getenv('M2T_REST_RESOURCE');
        $manager = Bootstrap::getObjectManager();
        $storage = $manager->get(ResourceConnection::class);
        $db = $storage->getConnection();
        if (!preg_match('/^rest-[0-9a-f]{32}$/D', (string)getenv('M2T_REST_JOB'))
            || !$db->fetchOne('SELECT DATABASE() = ? AND SUBSTRING_INDEX(CURRENT_USER(), "@", 1) = ?',
                [getenv('M2T_DB_NAME'), getenv('M2T_DB_USER')])) {
            throw new M2tRestException('Unverified REST tenant');
        }
        if ($resource !== '' && !self::leaf($manager->get(ProviderInterface::class)->getAclResources(), $resource)) {
            throw new M2tRestException('Select an installed leaf ACL resource');
        }
        self::loadHelper();
        $credentials = OauthHelper::getApiAccessCredentials([]);
        self::grant($manager, $storage, (int)$credentials['integration']->getId(), $resource);
        if (OauthHelper::getApiAccessCredentials() !== $credentials) {
            throw new M2tRestException('Unexpected REST identity');
        }
        $group = $resource === 'Magento_Customer::group';
        $url = self::BASE . 'rest/V1/' . ($group ? 'customers/1' : 'customerGroups/1');
        $headers = $credentials['oauth_client']->buildOauthAuthorizationHeader(
            $url, $credentials['key'], $credentials['secret'], [], 'GET'
        );
        [$code, $json] = self::request($url, $headers);
        if ($code !== 401 || !isset($json['message'])) {
            throw new M2tRestException('REST permission denial unverified');
        }
        $job = getenv('M2T_REST_JOB');
        if (!$job || file_put_contents('/m2t/out/rest-bootstrap', $job) !== strlen($job)) {
            throw new M2tRestException('REST bootstrap evidence unavailable');
        }
        fwrite(STDERR, "m2t: REST adapter verified; protected control denied (401)\n");
    }

    public static function report(string $job, string $status): void
    {
        $file = '/m2t/out/junit.xml';
        if (!preg_match('/^rest-[a-f0-9]{32}$/D', $job)
            || file_get_contents('/m2t/out/rest-bootstrap') !== $job
            || file_get_contents('/m2t/out/rest-complete') !== "$job:$status"
            || !is_file($file) || is_link($file) || stat($file)['nlink'] !== 1
            || fileowner($file) !== posix_geteuid() || filesize($file) > 2097152
            || filemtime($file) < filemtime('/m2t/out/rest-bootstrap')) {
            exit(78);
        }
        if (readfile($file) !== filesize($file)) {
            exit(78);
        }
    }
}

if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    if (($argv[1] ?? '') === 'probe') {
        exit(M2tRest::probe() ? 0 : 69);
    }
    if (($argv[1] ?? '') === 'report') {
        M2tRest::report($argv[2], $argv[3]);
        exit;
    }
    exit(64);
}
if (defined('TESTS_WEB_API_ADAPTER')) {
    require_once '/app/src/dev/tests/api-functional/framework/bootstrap.php';
    M2tRest::authorize();
}
