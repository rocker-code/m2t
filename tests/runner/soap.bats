#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  cd "$BATS_TEST_TMPDIR"
  mkdir -m 700 private
  export M2T_API_JOB=soap-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
}

teardown() {
  rm -f /m2t/out/soap-{failure,complete,exchange,bootstrap}
}

render() {
  echo "$1" >source.xml
  php /m2t/bin/m2t-effective-phpunit.php source.xml private/config.xml "${2:-soap}"
}

@test "SOAP preserves native listeners and subscribers but enforces adapter, cache and endpoint" {
  cache='<ini name="soap.wsdl_cache_enabled" value="0"/>'
  xml="<phpunit bootstrap=\"framework/bootstrap.php\"><php>$cache<const name=\"TESTS_WEB_API_ADAPTER\" value=\"soap\"/><const name=\"TESTS_WEBSERVICE_APIKEY\" value=\"SENTINEL\"/></php><listeners><listener class=\"Listener\"/></listeners><extensions><bootstrap class=\"Subscriber\"/></extensions></phpunit>"
  run -0 render "$xml"
  grep -q 'http://m2t.test:8080/' private/config.xml
  grep -q 'class="Listener"' private/config.xml
  grep -q 'class="Subscriber"' private/config.xml
  ! grep -q SENTINEL private/config.xml
  run -78 render "${xml/$cache/}"
  run -78 render "${xml/$cache/$cache$cache}"
  run -78 render "${xml/value=\"0\"/value=\"1\"}"
  run -78 render "${xml/value=\"soap\"/value=\"rest\"}" rest
  run -78 render "${xml/value=\"soap\"/value=\"rest\"}"
  run -78 render "${xml/<php>/<php><env name=\"HTTP_PROXY\" value=\"bad\"\/>}"
  run -78 render "<!DOCTYPE phpunit>$xml"
}

@test "SOAP refuses inherited credentials, adapter overrides and external endpoints before access" {
  php -d soap.wsdl_cache_enabled=0 <<'PHP'
<?php
namespace Laminas\Soap { class Client {} }
namespace Magento\Framework\App {
    class ResourceConnection {
        public string $existing = '';
        public function getConnection() { return $this; }
        public function getTableName($name) { return $name; }
        public function select() { return $this; }
        public function from($name) { return $name; }
        public function fetchOne($name) { return (int)($name === $this->existing); }
    }
}
namespace {
    require '/m2t/bin/m2t-soap.php';
    $fault = '<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"><Body>'
        . '<Fault><Reason>denied shopV1</Reason></Fault></Body></Envelope>';
    M2tSoap::verifyDenial($fault, 'shopV1');
    foreach (['<error/>', str_replace('shopV1', 'other', $fault)] as $invalid) {
        try { M2tSoap::verifyDenial($invalid, 'shopV1'); exit(1); } catch (RuntimeException $e) {}
    }
    $tenant = new Magento\Framework\App\ResourceConnection();
    M2tSoap::checkTenant($tenant);
    foreach (['integration', 'oauth_token'] as $name) {
        $tenant->existing = $name;
        try { M2tSoap::checkTenant($tenant); exit(1); } catch (RuntimeException $e) {}
    }
    foreach ([['rest', [], null], ['soap', ['soap'=>['token'=>'SENTINEL']], null],
              ['soap', [], new stdClass()]] as [$adapter, $info, $identity]) {
        try { M2tSoap::call(new stdClass(), $adapter, $info, [], null, $identity); exit(1); }
        catch (RuntimeException $e) {}
    }
    try { M2tSoap::request('http://m2t.test:8080@outside.invalid/soap/default?wsdl=1&services=A'); exit(1); }
    catch (RuntimeException $e) {}
}
PHP
  [[ $(cat /m2t/out/soap-failure) == "$M2T_API_JOB:authorization" ]]
}

@test "SOAP accepts a bound 1.2 operation and rejects external, missing and ambiguous definitions" {
  php <<'PHP'
<?php
namespace Laminas\Soap { class Client {} }
namespace {
    require '/m2t/bin/m2t-soap.php';
    $address = 'http://m2t.test:8080/soap/default?services=shopV1';
    $xml = <<<XML
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/" xmlns:s="http://schemas.xmlsoap.org/wsdl/soap12/"
 xmlns:t="urn:shop" targetNamespace="urn:shop">
 <portType name="shopV1PortType"><operation name="shopV1Get"/></portType>
 <binding name="shopV1Binding" type="t:shopV1PortType">
  <s:binding transport="http://schemas.xmlsoap.org/soap/http"/>
  <operation name="shopV1Get"><s:operation soapAction="shopV1Get"/></operation>
 </binding>
 <service name="Shop"><port binding="t:shopV1Binding"><s:address location="$address"/></port></service>
</definitions>
XML;
    M2tSoap::validate($xml, $address, 'shopV1', 'shopV1Get');
    foreach (['<import location="file:///tmp/other"/>', '<include/>', '<redefine/>', '<Fault/>',
              '<schema schemaLocation="https://outside.invalid/"/>', '<s:address/>', '<binding/>'] as $extra) {
        $invalid[] = str_replace('</definitions>', $extra . '</definitions>', $xml);
    }
    foreach (['shopV1Get', 't:shopV1Binding', 't:shopV1PortType', 'soap12', $address] as $part) {
        $invalid[] = str_replace($part, 'other', $xml);
    }
    $invalid[] = str_replace('</binding>', '<operation name="shopV1Get"/></binding>', $xml);
    $invalid[] = str_replace('</binding>', '<s:binding/></binding>', $xml);
    $invalid[] = str_replace('/soap/default', '/index.php/soap/default', $xml);
    $invalid[] = '<!DOCTYPE definitions [<!ENTITY x "bad">]>' . $xml;
    foreach ($invalid as $doc) {
        try { M2tSoap::validate($doc, $address, 'shopV1', 'shopV1Get'); exit(1); }
        catch (RuntimeException $e) {}
    }
}
PHP
}

@test "SOAP failure markers require matching job and process completion" {
  printf %s "$M2T_API_JOB:2" >/m2t/out/soap-complete
  for marker in wsdl:81 transport:82 authorization:83 unknown:78; do
    printf %s "$M2T_API_JOB:${marker%:*}" >/m2t/out/soap-failure
    run "-${marker#*:}" php /m2t/bin/m2t-rest.php report "$M2T_API_JOB" 2
    run -78 php /m2t/bin/m2t-rest.php report "$M2T_API_JOB" 0
  done
  printf %s "${M2T_API_JOB%a}b:wsdl" >/m2t/out/soap-failure
  run -78 php /m2t/bin/m2t-rest.php report "$M2T_API_JOB" 2
}

@test "SOAP preserves transport failure during the protected schema denial check" {
  php -d disable_functions=curl_init,curl_setopt_array,curl_exec,curl_getinfo <<'PHP'
<?php
namespace Laminas\Soap { class Client {} }
namespace Magento\TestFramework\Authentication {
    class OauthHelper {
        public static function getApiAccessCredentials() { return ['key'=>'SENTINEL']; }
    }
}
namespace {
    require '/m2t/bin/m2t-soap.php';
    function curl_init($url) { return new stdClass(); }
    function curl_setopt_array($curl, $options) { return true; }
    function curl_exec($curl) { return $GLOBALS['code'] !== 0; }
    function curl_getinfo($curl, $field) { return $GLOBALS['code']; }
    $url = 'http://m2t.test:8080/soap/default?wsdl=1&services=salesOrderRepositoryV1';
    foreach ([0, 503, 302] as $code) {
        try {
            try { M2tSoap::request($url, null, 401); exit(1); }
            catch (Throwable $error) { M2tSoap::fail('authorization', $error); }
        } catch (RuntimeException $error) {
            if ($error->getMessage() !== 'SOAP transport failed') exit(1);
        }
    }
}
PHP
  printf %s "$M2T_API_JOB:2" >/m2t/out/soap-complete
  run -82 php /m2t/bin/m2t-rest.php report "$M2T_API_JOB" 2
  [[ -z $output ]]
}

@test "SOAP client refuses a changed location, action or version before requesting credentials" {
  php <<'PHP'
<?php
namespace Laminas\Soap {
    class Client {
        public function __construct($file, $options) {
            if (file_get_contents($file) !== 'checked bytes'
                || $options !== ['soap_version'=>SOAP_1_2, 'cache_wsdl'=>WSDL_CACHE_NONE]) exit(1);
            $this->file = $file;
        }
        public string $file;
        public function getSoapClient() { if (!is_file($this->file)) exit(1); }
    }
}
namespace {
    require '/m2t/bin/m2t-soap.php';
    $url = 'http://m2t.test:8080/soap/default?services=shopV1';
    $client = new M2tSoapTransport('checked bytes', $url, 'shopV1', 'shopV1Get');
    if (file_exists($client->file)) exit(1);
    foreach ([['https://outside.invalid', 'shopV1Get', SOAP_1_2], [$url, 'other', SOAP_1_2],
              [$url, 'shopV1Get', SOAP_1_1]] as [$location, $action, $version]) {
        try { $client->_doRequest(null, 'SENTINEL', $location, $action, $version); exit(1); }
        catch (RuntimeException $e) {}
    }
    try { $client->observation(); exit(1); } catch (RuntimeException $e) {}
}
PHP
  [[ $(cat /m2t/out/soap-failure) == "$M2T_API_JOB:wsdl" ]]
}

@test "SOAP rejects redirects, timed out requests and oversized transfers without a second request" {
  php -d disable_functions=curl_init,curl_setopt_array,curl_setopt,curl_exec,curl_getinfo <<'PHP'
<?php
namespace Laminas\Soap { class Client {} }
namespace Magento\TestFramework\Authentication {
    class OauthHelper {
        public static function getApiAccessCredentials() { return ['key'=>'SENTINEL']; }
    }
}
namespace {
    require '/m2t/bin/m2t-soap.php';
    function curl_init($url) { $GLOBALS['requests'][] = $url; return new stdClass(); }
    function curl_setopt($curl, $name, $value) { $curl->body = $value; return true; }
    function curl_setopt_array($curl, $opts) {
        if ($opts[CURLOPT_FOLLOWLOCATION] || $opts[CURLOPT_PROXY] !== '' || $opts[CURLOPT_TIMEOUT] !== 30
            || $opts[CURLOPT_CONNECTTIMEOUT] !== 3 || $opts[CURLOPT_HTTPHEADER][0] !== 'Authorization: Bearer SENTINEL') {
            exit(1);
        }
        $curl->write = $opts[CURLOPT_WRITEFUNCTION];
        return true;
    }
    function curl_getinfo($curl, $field) { return $GLOBALS['code']; }
    function curl_exec($curl) {
        if ($GLOBALS['code'] === 0) return false;
        $chunk = $GLOBALS['code'] === 200 ? str_repeat('x', 2097153) : ($GLOBALS['payload'] ?? 'redirect');
        return ($curl->write)($curl, $chunk) === strlen($chunk);
    }
    $url = 'http://m2t.test:8080/soap/default?services=shopV1';
    foreach ([302, 0, 200] as $code) {
        $requests = [];
        try { M2tSoap::request($url, 'test'); exit(1); } catch (RuntimeException $error) {}
        if ($requests !== [$url]) exit(1);
    }
    $code = 500;
    $payload = '<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"><Body><Fault/></Body></Envelope>';
    if (M2tSoap::request($url, 'test') !== $payload) exit(1);
    $payload = '<error/>';
    try { M2tSoap::request($url, 'test'); exit(1); } catch (RuntimeException $error) {}
}
PHP
}
