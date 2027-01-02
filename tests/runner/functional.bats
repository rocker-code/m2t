#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  cd "$BATS_TEST_TMPDIR"
}

teardown() {
  if [[ -n ${server:-} ]]; then kill "$server" 2>/dev/null || true; fi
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

@test "a matching product image without visible link text cannot supply the shopper click" {
  M2T_API_TARGET=M2tStorefrontProductTest php <<'PHP'
<?php
namespace Codeception;
class Events {
    const TEST_START=1, STEP_BEFORE=2, STEP_AFTER=3, TEST_SUCCESS=4, TEST_FAIL=5, TEST_END=6;
}
class Extension {
    public function getModule($name) { return $this; }
    public $webDriver = null;
    public function _findClickable($driver, $label) {
        return new class {
            public function isDisplayed() { return true; }
            public function getTagName() { return 'a'; }
            public function getText() { return ''; } // Only <img alt="Joust Duffle Bag"> remains.
            public function getDomProperty($key) { return 'http://m2t.test:8080/joust-duffle-bag.html'; }
        };
    }
}
require_once '/m2t/bin/m2t-functional-events.php';
$event = new class {
    public function getStep() { return $this; }
    public function getAction() { return 'click'; }
    public function getArguments() { return ['Joust Duffle Bag']; }
};
try {
    (new \M2tObservation())->before($event);
    exit(1);
} catch (\RuntimeException $e) {
    exit($e->getMessage() === 'Expected the visible product link' ? 0 : 1);
}
PHP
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
  export M2T_BACKEND_ROUTES='["staff_42","private-console"]'
  for request in /../app/etc/env.php /static/%2e%2e/test.css /media/example.php /static/.env \
    /backend /BACKEND/login /staff_42/ /private-console /en/private-console/login /admin \
    /media/private.xml /admin/ /rest/V1/test /graphql /index.php/product /soap/; do
    run -0 php -r '
      $_SERVER = ["REQUEST_METHOD"=>"GET","HTTP_HOST"=>"m2t.test:8080","REQUEST_URI"=>$argv[1]];
      register_shutdown_function(function () { echo http_response_code(); });
      require "/m2t/bin/m2t-functional-router.php";
    ' "$request"
    [[ $output == 404 ]]
  done
}

@test "a storefront redirect cannot dispatch the configured backend" {
  mkdir pub
  sed "s|'/app/src/pub'|'$PWD/pub'|" /m2t/bin/m2t-functional-router.php >router.php
  cat >pub/index.php <<'PHP'
<?php
if ($_SERVER['REQUEST_URI'] === '/product') {
    header('Location: /custom_admin/dashboard');
} else {
    touch(__DIR__.'/dispatched');
}
PHP
  M2T_BACKEND_ROUTES='["backend","custom_admin"]' php -S 127.0.0.1:18081 -t pub "$PWD/router.php" >server.log 2>&1 &
  server=$!
  run -0 curl --retry 3 --retry-connrefused --max-time 3 -sL -o /dev/null -w '%{num_redirects}:%{http_code}' \
    -H 'Host: m2t.test:8080' http://127.0.0.1:18081/product
  [[ $output == 1:404 && ! -e pub/dispatched ]]
}

@test "browser status requires a bounded JSON boolean and successful transport" {
  run -0 php /m2t/bin/m2t-functional.php status <<<'{"value":{"ready":true}}'
  for bad in '{"ready":true}' '{"value":{"ready":"true"}}' '{"value":{"ready":true}}trailing'; do
    run -69 php /m2t/bin/m2t-functional.php status <<<"$bad"
  done
  run -69 php /m2t/bin/m2t-functional.php status < <(printf '{"value":{"ready":true}}%65536s' '')
  run -7 bash -o pipefail -c '(echo "{\"value\":{\"ready\":true}}"; exit 7) | php /m2t/bin/m2t-functional.php status'
}
