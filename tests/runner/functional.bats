#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  cd "$BATS_TEST_TMPDIR"
}

@test "guest generation requires the exact native test, ordered actions and cleanup hooks" {
  php -r '
    require "/m2t/bin/m2t-functional.php";
    $xml = file_get_contents("/m2t/bin/M2tStorefrontProductTest.xml");
    $name = "M2tStorefrontProductTest";
    $case = stream_get_contents(STDIN);
    if (verifyCase($name, $xml, $case)[2] !== "24-MB01") exit(1);
    foreach (["click"=>"skip", "24-MB01"=>"wrong", "Cest"=>"OtherCest",
              "unlink"=>"unexpected", "amOnPage"=>"click", "->see"=>"->click(\"extra\");\$I->see"] as $from=>$to) {
        try {
            verifyCase($name, $xml, str_replace($from, $to, $case));
            exit(1);
        } catch (RuntimeException $e) {}
    }
  ' library <<'PHP'
<?php
namespace Magento\AcceptanceTest\_default\Backend;
use Magento\FunctionalTestingFramework\AcceptanceTester;
class M2tStorefrontProductTestCest {
    private $isSuccess = false;
    public function _after(AcceptanceTester $I) { if ($this->isSuccess) { unlink(__FILE__); } }
    public function M2tStorefrontProductTest(AcceptanceTester $I) {
        $I->amOnPage("/catalogsearch/result/?q=Joust");
        $I->click("Joust Duffle Bag");
        $I->see("24-MB01",".product.attribute.sku .value");
    }
    public function _passed(AcceptanceTester $I) { $this->isSuccess = true; }
}
PHP
}

@test "guest evidence rejects stale, linked or oversized files" {
  echo native >case
  echo stale >old
  touch -d yesterday old
  ln -s case link
  truncate -s 2097153 large
  php -r '
    require "/m2t/bin/m2t-functional.php";
    if (trim(fresh("case", time()-60)) !== "native") exit(1);
    foreach (["old", "link", "large"] as $file) {
        try { fresh($file, time()-60); exit(1); } catch (RuntimeException $e) {}
    }
  ' library
}

@test "empty guest report reaches classification without events but still requires completion" {
  mkdir -p dev/tests/acceptance/tests/_output
  echo '{"name":"BagTest"}' >generation.json
  touch started
  echo '<testsuites/>' >dev/tests/acceptance/tests/_output/functional.xml
  run ! php /m2t/bin/m2t-functional.php report 0
  echo 0 >completed
  run -0 php /m2t/bin/m2t-functional.php report 0
  [[ $output == $'{"name":"BagTest"}\n\n<testsuites/>' ]]
  run ! php /m2t/bin/m2t-functional.php report 1
}

@test "guest router rejects traversal, private sources, scripts and service paths" {
  for request in /../app/etc/env.php /static/%2e%2e/test.css /media/example.php /static/.env \
    /media/private.xml /admin/ /rest/V1/test /graphql /index.php/product /soap/; do
    run -0 php -r '
      $_SERVER = ["REQUEST_METHOD"=>"GET","HTTP_HOST"=>"m2t.test:8080","REQUEST_URI"=>$argv[1]];
      register_shutdown_function(function () { echo http_response_code(); });
      require "/m2t/bin/m2t-functional-router.php";
    ' "$request"
    [[ $output == 404 ]]
  done
}
