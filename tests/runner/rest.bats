#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  cd "$BATS_TEST_TMPDIR"
  mkdir -m 700 private
  xml='<phpunit bootstrap="./framework/bootstrap.php"><php><const name="TESTS_WEB_API_ADAPTER" value="rest"/><const name="TESTS_BASE_URL" value="https://sentinel.invalid"/><const name="TESTS_WEBSERVICE_APIKEY" value="SENTINEL"/></php><extensions><bootstrap class="Extension"/></extensions></phpunit>'
}

render() {
  echo "$1" >source.xml
  php /m2t/bin/m2t-effective-phpunit.php source.xml private/config.xml rest
}

@test "REST forces the private endpoint and wrapper, discards credentials and keeps extensions" {
  run -0 render "$xml"
  grep -q 'http://m2t.test:8080/' private/config.xml
  grep -q 'bootstrap="/m2t/bin/m2t-rest.php"' private/config.xml
  grep -q 'bootstrap class="Extension"' private/config.xml
  ! grep -i sentinel private/config.xml
  run -78 render "${xml/rest/wrong}"
  run -78 render "${xml/bootstrap.php/other.php}"
  run -78 render "${xml/<php>/<php><const name=\"TESTS_WEB_API_ADAPTER\" value=\"rest\"\/>}"
  run -78 render "${xml/<php>/<php><env name=\"HTTP_PROXY\" value=\"bad\"\/>}"
  run -78 render "<!DOCTYPE phpunit>$xml"
}

@test "REST readiness requires successful country data and ACL accepts only installed leaves" {
  php -r '
    require_once "/m2t/bin/m2t-rest.php";
    $countries = [["id"=>"BR", "two_letter_abbreviation"=>"BR"]];
    if (!M2tRest::ready(200, $countries) || M2tRest::ready(302, $countries)
        || M2tRest::ready(200, [["id"=>"US"]]) || M2tRest::ready(200, ["errors"=>[]])
        || M2tRest::ready(200, null)) exit(1);
    $acl = [["id"=>"Shop::all","children"=>[["id"=>"Shop::read"]]]];
    if (!M2tRest::leaf($acl, "Shop::read") || M2tRest::leaf($acl, "Shop::all")
        || M2tRest::leaf($acl, "Shop::unknown") || M2tRest::leaf($acl, "")) exit(1);
  '
}

@test "REST refuses a second helper load and integration replacement" {
  local helper=/app/src/dev/tests/api-functional/framework/Magento/TestFramework/Authentication/OauthHelper.php
  [[ ! -e $helper && ! -e /m2t/etc/rest-oauth.php ]]
  mkdir -p "${helper%/*}"
  cat >"$helper" <<'PHP'
<?php
namespace Magento\TestFramework\Authentication;
class OauthHelper {
    private static $_apiCredentials;
    protected static function _createIntegration($resources) {
        $params['resource'] = $resources;
        return $params;
    }
    public static function getApiAccessCredentials($resources = null, $integrationModel = null) {
        if (!self::$_apiCredentials) {
            self::$_apiCredentials = self::_createIntegration($resources);
        }
        return self::$_apiCredentials;
    }
}
PHP
  run php -r '
    use Magento\TestFramework\Authentication\OauthHelper;
    require_once "/m2t/bin/m2t-rest.php";
    $load = new ReflectionMethod(M2tRest::class, "loadHelper");
    $load->invoke(null);
    if (OauthHelper::getApiAccessCredentials([]) !== ["resource"=>[]]) exit(1);
    try { $load->invoke(null); exit(1); } catch (M2tRestException $e) {
        if ($e->getMessage() !== "Unsupported REST OAuth helper") exit(1);
    }
    try { OauthHelper::getApiAccessCredentials(null, new stdClass); exit(1); } catch (M2tRestException $e) {
        if ($e->getMessage() !== "REST identity override") exit(1);
    }
  '
  rm -f "$helper" /m2t/etc/rest-oauth.php
  [ "$status" = 0 ]
}

@test "REST starts empty, writes at most the requested leaf and rejects extra effective grants" {
  cat >grant.php <<'PHP'
<?php
namespace Magento\Authorization\Model {
    interface UserContextInterface { public const USER_TYPE_INTEGRATION = 1; }
}
namespace Magento\Framework\App {
    class ResourceConnection {
        public array $rows = [];
        public array $rules = [];
        public array $allowed = [];
        public function getConnection() {return $this;}
        public function getTableName($name) {return $name;}
        public function select() {return $this;}
        public function from($table) {$this->rows = $table === 'authorization_role' ? [7] : $this->rules; return $this;}
        public function where() {return $this;}
        public function fetchCol() {return $this->rows;}
        public function insert($table, $data) {$this->rules[] = $data;}
        public function get() {return $this;}
        public function resetRuntimeAcl() {}
        public function getSelectedResources() {return $this->allowed;}
    }
}
namespace {
    require_once '/m2t/bin/m2t-rest.php';
    $grant = new ReflectionMethod(M2tRest::class, 'grant');
    $db = new Magento\Framework\App\ResourceConnection();
    $grant->invoke(null, $db, $db, 4, '');
    if ($db->rules !== []) exit(1);
    $db->allowed = ['Shop::read'];
    $grant->invoke(null, $db, $db, 4, 'Shop::read');
    if ($db->rules !== [['role_id'=>7,'resource_id'=>'Shop::read','privileges'=>'','permission'=>'allow']]) exit(1);
    try {
        $grant->invoke(null, $db, $db, 4, 'Shop::read');
        exit(1);
    } catch (M2tRestException $e) {
        if (!str_contains($e->getMessage(), 'not empty')) exit(1);
    }
    $db->rules = [];
    $db->allowed[] = 'Magento_Backend::admin';
    try {
        $grant->invoke(null, $db, $db, 4, 'Shop::read');
        exit(1);
    } catch (M2tRestException $e) {
        if (!str_contains($e->getMessage(), 'Unexpected REST grants')) exit(1);
    }
}
PHP
  run -0 php grant.php
}

@test "REST report binds fresh bootstrap and completion to this job and native status" {
  job=rest-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  mkdir -p /m2t/out
  printf %s "$job" >/m2t/out/rest-bootstrap
  printf %s "$job:1" >/m2t/out/rest-complete
  echo '<testsuites/>' >/m2t/out/junit.xml
  run -0 php /m2t/bin/m2t-rest.php report "$job" 1
  run -78 php /m2t/bin/m2t-rest.php report "$job" 0
  run -78 php /m2t/bin/m2t-rest.php report "${job%a}b" 1
  touch -t 202001010000 /m2t/out/junit.xml
  run -78 php /m2t/bin/m2t-rest.php report "$job" 1
  rm /m2t/out/{rest-bootstrap,rest-complete,junit.xml}
}
