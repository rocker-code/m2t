#!/usr/bin/env bash
# Run with the matching candidate runner and a pinned Magento root. No store or vendor tree required.
set -euo pipefail
api=$(realpath "$1/dev/tests/api-functional")
cases=framework/Magento/TestFramework/TestCase
consumer=testsuite/Magento/Webapi/CustomAttributeTypeWsdlGenerationTest.php
docker run --rm -i --network none \
  -v "$api/$cases:/app/src/dev/tests/api-functional/$cases:ro" \
  -v "$api/$consumer:/consumer.php:ro" \
  "${VALIDATED_RUNNER:?select the matching runner}" php -d allow_url_fopen=0 <<'PHP'
<?php
namespace PHPUnit\Framework { class TestCase {} }
namespace Magento\TestFramework { trait SkippableTrait {} }
namespace Magento\TestFramework\Authentication {
    class OauthHelper {
        public static function getApiAccessCredentials() { exit(10); }
    }
}
namespace Laminas\Soap {
    class Client {
        public function __construct(...$args) { exit(11); }
    }
}
namespace Magento\TestFramework\Helper {
    class Bootstrap {
        public static function getObjectManager() { return new self(); }
        public function get($class) {
            if (str_contains($class, 'Webapi\Adapter')) exit(12);
            return new \stdClass();
        }
    }
}
namespace {
    use Magento\TestFramework\TestCase\Webapi\Adapter;
    const TESTS_BASE_URL = 'http://outside.invalid';
    const TESTS_WEB_API_ADAPTER = 'soap';
    putenv('M2T_API_JOB=soap-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa');
    require '/m2t/bin/m2t-soap.php';
    require '/app/src/dev/tests/api-functional/framework/Magento/TestFramework/TestCase/Webapi/AdapterInterface.php';
    (new ReflectionMethod(M2tSoap::class, 'guardDispatch'))->invoke(null);
    require '/consumer.php';
    $test = new class extends Magento\Webapi\CustomAttributeTypeWsdlGenerationTest {
        public function direct() {
            $this->_soapUrl = TESTS_BASE_URL . '/soap/default?wsdl=1&services=shopV1';
            $this->testCustomAttributeTypesInWsdl();
        }
        public function alternate() { $this->_getWebApiAdapter(self::ADAPTER_REST); }
    };
    foreach ([fn() => $test->direct(), fn() => $test->alternate(), fn() => new Adapter\Rest(),
              fn() => (new Adapter\Soap())->instantiateSoapClient(TESTS_BASE_URL),
              fn() => (new Adapter\Soap())->instantiateSoapClient(TESTS_BASE_URL, 'SENTINEL')] as $attempt) {
        try { $attempt(); exit(1); }
        catch (M2tSoapFailure $error) {
            if ($error->getMessage() !== 'SOAP authorization failed'
                || file_get_contents('/m2t/out/soap-failure') !== getenv('M2T_API_JOB') . ':authorization'
                || file_exists('/m2t/out/soap-exchange')) exit(2);
            unlink('/m2t/out/soap-failure');
        }
    }
    echo "Native SOAP consumer and direct adapters refused before credentials or client creation\n";
}
PHP
