<?php
declare(strict_types=1);

use Magento\Framework\App\ResourceConnection;
use Magento\TestFramework\Authentication\OauthHelper;
use Magento\TestFramework\TestCase\Webapi\Adapter;
use Magento\TestFramework\TestCase\WebapiAbstract;

final class M2tSoapFailure extends RuntimeException {}

/** Only the disposable API bootstrap loads this guard. */
final class M2tSoap
{
    private const BASE = 'http://m2t.test:8080/soap/';
    private const BEARER = 'oauth/consumer/enable_integration_as_bearer';
    private const OUT = '/m2t/out/soap-';

    public static function fail(string $reason, ?Throwable $cause = null): never
    {
        // Outer bootstrap, WSDL and execution handlers must preserve the first diagnosis.
        if ($cause instanceof M2tSoapFailure) {
            throw $cause;
        }
        // A test catching an exception cannot turn a rejected request into evidence.
        $marker = @fopen(self::OUT . 'failure', 'x');
        if ($marker) {
            fwrite($marker, getenv('M2T_API_JOB') . ':' . $reason);
            fclose($marker);
        }
        throw new M2tSoapFailure('SOAP ' . $reason . ' failed', 0, $cause);
    }

    public static function checkTenant(ResourceConnection $storage): void
    {
        if (ini_get('soap.wsdl_cache_enabled') !== '0') {
            throw new RuntimeException('SOAP cache must be disabled');
        }
        $db = $storage->getConnection();
        foreach (['integration', 'oauth_token'] as $table) {
            if ($db->fetchOne($db->select()->from($storage->getTableName($table), ['COUNT(*)']))) {
                throw new RuntimeException('Expected a clean API tenant');
            }
        }
    }

    public static function prepare(object $manager, ResourceConnection $storage, array $credentials, string $resource): void
    {
        $db = $storage->getConnection();
        $integration = $credentials['integration'];
        $tokens = $db->fetchAll($db->select()->from($storage->getTableName('oauth_token'),
            ['consumer_id', 'token', 'revoked']));
        if (count($tokens) !== 1 || $tokens[0]['revoked']
            || (int)$tokens[0]['consumer_id'] !== (int)$integration->getConsumerId()
            || !hash_equals($credentials['key'], $tokens[0]['token'])) {
            throw new RuntimeException('Unexpected SOAP credentials');
        }
        $writer = $manager->get(\Magento\Framework\App\Config\Storage\WriterInterface::class);
        // The sandbox router serves /soap directly. Older dumps otherwise advertise an entry script.
        $writer->save('web/seo/use_rewrites', '1');
        $writer->save(self::BEARER, '1');
        $cache = $manager->get(\Magento\Framework\App\Cache\TypeListInterface::class);
        $cache->cleanType('config');
        $cache->cleanType('config_webservice');
        $manager->get(\Magento\Framework\App\Config\ReinitableConfigInterface::class)->reinit();
        if (!$manager->get(\Magento\Integration\Model\Validator\BearerTokenValidator::class)
            ->isIntegrationAllowedAsBearerToken($integration)) {
            throw new RuntimeException('Integration bearer disabled');
        }
        self::guardDispatch();
        // A wholly inaccessible service returns an authorization fault, not an empty WSDL.
        $denied = $resource === 'Magento_Customer::group' ? 'salesOrderRepositoryV1' : 'customerGroupRepositoryV1';
        $store = $manager->get(\Magento\Store\Model\StoreManagerInterface::class)->getStore()->getCode();
        $xml = self::request(self::BASE . $store . '?wsdl=1&services=' . $denied, null, 401);
        self::verifyDenial($xml, $denied);
        fwrite(STDERR, "m2t: SOAP adapter verified; protected schema denied ($denied, 401)\n");
    }

    public static function verifyDenial(string $xml, string $denied): void
    {
        if (!str_contains(self::fault($xml)?->textContent ?? '', $denied)) {
            throw new RuntimeException('SOAP permission denial unverified');
        }
    }

    private static function fault(string $xml): ?DOMNode
    {
        $dom = new DOMDocument();
        if (!$xml || !@$dom->loadXML($xml, LIBXML_NONET) || $dom->doctype) {
            return null;
        }
        $xpath = new DOMXPath($dom, false);
        $xpath->registerNamespace('e', 'http://www.w3.org/2003/05/soap-envelope');
        $fault = $xpath->query('/e:Envelope/e:Body/e:Fault');
        return $fault->length === 1 ? $fault->item(0) : null;
    }

    private static function guardDispatch(): void
    {
        // Only the guarded subclass below may create a client. Native tests can also
        // request adapters directly or construct them without calling _webApiCall.
        $root = '/app/src/dev/tests/api-functional/framework/Magento/TestFramework/TestCase/';
        $blocked = [
            WebapiAbstract::class => ['WebapiAbstract', 'protected function _getWebApiAdapter($webApiAdapterCode)'],
            Adapter\Soap::class => ['Webapi/Adapter/Soap', 'public function instantiateSoapClient($wsdlUrl, $token = null)'],
            Adapter\Rest::class => ['Webapi/Adapter/Rest', 'public function __construct()'],
        ];
        $call = '$this->_getWebApiAdapter($webApiAdapterCode)->call(';
        foreach ($blocked as $class => [$file, $signature]) {
            $source = file_get_contents($root . $file . '.php');
            if ($class === WebapiAbstract::class) {
                $source = str_replace($call, '\M2tSoap::call($this, $webApiAdapterCode, ', $source, $calls);
                if ($calls !== 1) {
                    throw new RuntimeException('Unsupported SOAP dispatch');
                }
            }
            $source = preg_replace_callback('/' . preg_quote($signature, '/') . '\s*\{/',
                static fn($match) => $match[0] . "\n        \\M2tSoap::fail('authorization');", $source, -1, $count);
            $copy = '/m2t/etc/soap-' . basename($file) . '.php';
            if ($count !== 1 || class_exists($class, false)
                || file_put_contents($copy, $source) !== strlen($source)) {
                throw new RuntimeException('Unsupported SOAP adapter');
            }
            require_once $copy;
            if (!class_exists($class, false)) {
                throw new RuntimeException('SOAP adapter guard unavailable');
            }
        }
    }

    public static function call(object $test, mixed $adapter, array $info, array $args, mixed $store, mixed $identity): mixed
    {
        if ($adapter !== 'soap' || $identity !== null || array_key_exists('token', $info['soap'] ?? [])) {
            self::fail('authorization');
        }
        // Retain native discovery, argument conversion, serialization and result unwrapping.
        $native = new class extends Adapter\Soap {
            public ?M2tSoapTransport $transport = null;

            protected function _getSoapClient($serviceInfo, $storeCode = null)
            {
                $service = $this->_getSoapServiceName($serviceInfo) . $this->_getSoapServiceVersion($serviceInfo);
                $url = $this->generateWsdlUrl([$service], $storeCode);
                return $this->transport = M2tSoap::client($url, $this->_getSoapOperation($serviceInfo));
            }
        };
        try {
            $result = $native->call($info, $args, $store);
            $proof = $native->transport->observation();
        } catch (Throwable $e) {
            self::fail('execution', $e);
        }
        $proof['job'] = getenv('M2T_API_JOB');
        $proof['class'] = $test::class;
        $case = method_exists($test, 'nameWithDataSet') ? $test->nameWithDataSet() : $test->getName();
        $proof['case'] = hash('sha256', $case);
        $line = json_encode($proof, JSON_THROW_ON_ERROR) . "\n";
        if (file_put_contents(self::OUT . 'exchange', $line, FILE_APPEND | LOCK_EX) !== strlen($line)) {
            self::fail('execution');
        }
        return $result;
    }

    public static function client(string $url, string $operation): M2tSoapTransport
    {
        try {
            if (!preg_match('~^http://m2t\.test:8080/soap/([a-zA-Z0-9_]+)\?wsdl=1&services=([a-zA-Z0-9_]+)$~D',
                $url, $parts) || !preg_match('/^[a-zA-Z][a-zA-Z0-9_]*$/D', $operation)) {
                throw new RuntimeException('Invalid WSDL selection');
            }
            [, $store, $service] = $parts;
            $address = self::BASE . ($store === 'admin' ? 'all' : $store) . '?services=' . $service;
            $xml = self::request($url);
            self::validate($xml, $address, $service, $operation);
            return new M2tSoapTransport($xml, $address, $service, $operation);
        } catch (Throwable $e) {
            self::fail('wsdl', $e);
        }
    }

    private static function schema(string $xml): DOMXPath
    {
        $dom = new DOMDocument();
        if (!$xml || str_contains($xml, '<!DOCTYPE') || !@$dom->loadXML($xml, LIBXML_NONET) || $dom->doctype) {
            throw new RuntimeException('Invalid WSDL');
        }
        // Never let document-supplied prefixes replace the namespaces we verify.
        $xpath = new DOMXPath($dom, false);
        $xpath->registerNamespace('w', 'http://schemas.xmlsoap.org/wsdl/');
        $xpath->registerNamespace('s', 'http://schemas.xmlsoap.org/wsdl/soap12/');
        if (!$xpath->query('/w:definitions')->length
            || $xpath->query('//*[local-name()="import" or local-name()="include" or local-name()="redefine"
                or local-name()="Fault"] | //@*[local-name()="schemaLocation" or local-name()="base"
                or local-name()="href"]')->length) {
            throw new RuntimeException('Unsafe WSDL');
        }
        return $xpath;
    }

    public static function validate(string $xml, string $address, string $service, string $operation): void
    {
        $xpath = self::schema($xml);
        $binding = '/w:definitions/w:binding';
        $port = '/w:definitions/w:service/w:port';
        $type = '/w:definitions/w:portType';
        foreach ([$binding, $port, $type, '//*[local-name()="address"]', "$binding/*[local-name()='binding']",
            "$binding/w:operation[@name='$operation']", "$binding/w:operation[@name='$operation']/*[local-name()='operation']",
            "$port/s:address[@location='$address']", "$binding/s:binding[@transport='http://schemas.xmlsoap.org/soap/http']",
            "$binding/w:operation[@name='$operation']/s:operation[@soapAction='$operation']",
            "$type/w:operation[@name='$operation']"] as $query) {
            if ($xpath->query($query)->length !== 1) {
                throw new RuntimeException('Unverified WSDL binding: ' . $query);
            }
        }
        foreach ([[$port, 'binding', $binding, 'Binding'], [$binding, 'type', $type, 'PortType']] as $edge) {
            [$from, $attribute, $to, $suffix] = $edge;
            $node = $xpath->query($from)->item(0);
            $name = $node->getAttribute($attribute);
            $target = $service . $suffix;
            if (!preg_match('/^(\w+):(\w+)$/D', $name, $parts) || $parts[2] !== $target
                || $node->lookupNamespaceURI($parts[1]) !== $xpath->document->documentElement->getAttribute('targetNamespace')
                || $xpath->query($to)->item(0)->getAttribute('name') !== $target) {
                throw new RuntimeException('Mismatched SOAP binding');
            }
        }
    }

    public static function request(string $url, ?string $body = null, int $expected = 200): string
    {
        $query = $body === null ? 'wsdl=1&services=' : 'services=';
        if (!preg_match("~^http://m2t\\.test:8080/soap/[a-zA-Z0-9_]+\\?{$query}[a-zA-Z0-9_]+$~D", $url)) {
            self::fail('wsdl');
        }
        $key = OauthHelper::getApiAccessCredentials()['key'];
        $headers = ['Authorization: Bearer ' . $key];
        $curl = curl_init($url);
        if ($body !== null) {
            $headers[] = 'Content-Type: application/soap+xml; charset=utf-8';
            curl_setopt($curl, CURLOPT_POSTFIELDS, $body);
        }
        $response = '';
        curl_setopt_array($curl, [
            CURLOPT_HTTPHEADER => $headers, CURLOPT_FOLLOWLOCATION => false, CURLOPT_PROXY => '',
            CURLOPT_CONNECTTIMEOUT => 3, CURLOPT_TIMEOUT => 30, CURLOPT_MAXFILESIZE => 2097152,
            CURLOPT_WRITEFUNCTION => static function ($curl, string $chunk) use (&$response): int {
                if (strlen($response) + strlen($chunk) > 2097152) {
                    return 0;
                }
                $response .= $chunk;
                return strlen($chunk);
            },
        ]);
        $complete = curl_exec($curl);
        $status = curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
        // A missing connection or unavailable service cannot prove an ACL decision.
        if ($expected === 401 && (!$complete || !$status || $status >= 500 || ($status >= 300 && $status < 400))) {
            self::fail('transport');
        }
        if (!$complete || !$response || $status !== $expected) {
            // Let the native client interpret a SOAP fault. Never count the fault as a response.
            if ($complete && $body !== null && in_array($status, [400, 401, 403, 500], true)
                && self::fault($response)) {
                return $response;
            }
            throw new RuntimeException('SOAP HTTP request failed: ' . $status);
        }
        return $response;
    }

}

final class M2tSoapTransport extends \Laminas\Soap\Client
{
    private string $digest;
    private bool $received = false;

    public function __construct(string $xml, private string $address, private string $service, private string $operation)
    {
        $this->digest = hash('sha256', $xml);
        $document = tempnam('/m2t/etc', 'wsdl-');
        try {
            if (file_put_contents($document, $xml) !== strlen($xml)) {
                throw new RuntimeException('Private WSDL unavailable');
            }
            parent::__construct($document, ['soap_version' => SOAP_1_2, 'cache_wsdl' => WSDL_CACHE_NONE]);
            $this->getSoapClient();
        } finally {
            unlink($document);
        }
    }

    public function _doRequest($client, $request, $location, $action, $version, $oneWay = null)
    {
        if ($location !== $this->address || $action !== $this->operation || $version !== SOAP_1_2 || $oneWay) {
            M2tSoap::fail('wsdl');
        }
        try {
            $response = M2tSoap::request($this->address, $request);
        } catch (Throwable $error) {
            M2tSoap::fail('transport', $error);
        }
        $this->received = true;
        return $response;
    }

    public function observation(): array
    {
        if (!$this->received) {
            throw new RuntimeException('Missing SOAP response');
        }
        return ['wsdl' => $this->digest, 'service' => $this->service, 'operation' => $this->operation,
            'outcome' => 'response'];
    }
}
