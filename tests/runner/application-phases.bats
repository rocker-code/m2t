#!/usr/bin/env bats

@test "application input inventory separates ordinary bodies constructor setup baseline and index changes" {
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" /m2t/bin/m2t-phase-state.php <<'PHP'
<?php
require $argv[2];
$root = $argv[1] . '/source';
$module = "$root/src/app/code/Acme/Module";
mkdir("$module/Model", 0700, true);
mkdir("$module/etc", 0700, true);
mkdir("$module/Setup/Patch/Data", 0700, true);
mkdir("$root/src/app/etc", 0700, true);
mkdir("$root/db", 0700, true);
mkdir("$root/.m2t/templates", 0700, true);
file_put_contents("$root/.m2t/templates/env.php.template", 'synthetic template');
$body = '<?php namespace Acme\Module\Model; class Service {'
    . 'public function __construct(private string $value = "first") {}'
    . 'public function run(): string { return "body"; }}';
file_put_contents("$module/Model/Service.php", $body);
file_put_contents("$module/etc/module.xml", '<module name="Acme_Module"/>');
file_put_contents("$module/etc/di.xml", '<config/>');
file_put_contents("$module/etc/indexer.xml", '<config/>');
file_put_contents("$module/Setup/Patch/Data/Add.php",
    '<?php namespace Acme\Module\Setup\Patch\Data; class Add {}');
file_put_contents("$root/db/dump.sql", 'source baseline one');
file_put_contents("$root/src/app/etc/env.php", 'excluded unreadable secret');
chmod("$root/src/app/etc/env.php", 0000);
$inventory = fn () => M2tPhaseState::inventory($root, 'graphql', str_repeat('a', 64), str_repeat('b', 64));
$first = $inventory();
file_put_contents("$module/Model/Service.php", str_replace('"body"', '"changed method body"', $body));
assert($inventory() === $first);
file_put_contents("$module/Model/Service.php", str_replace('"first"', '"changed constructor default"', $body));
$constructor = $inventory();
assert($constructor['di'] !== $first['di']);
foreach (['baseline', 'setup', 'index'] as $phase) {
    assert($constructor[$phase] === $first[$phase]);
}

file_put_contents("$module/Model/Service.php", $body);
file_put_contents("$module/etc/module.xml", '<module name="Acme_Module" setup_version="2.0"/>');
$setup = $inventory();
assert($setup['setup'] !== $first['setup'] && $setup['di'] !== $first['di']);
assert($setup['baseline'] === $first['baseline']);
assert(isset($setup['patches']['Acme\Module\Setup\Patch\Data\Add']));
file_put_contents("$module/etc/module.xml", '<module name="Acme_Module"/>');
file_put_contents("$root/db/dump.sql", 'source baseline two');
$baseline = $inventory();
assert($baseline['baseline'] !== $first['baseline']);
assert($baseline['setup'] === $first['setup'] && $baseline['di'] === $first['di']);
file_put_contents("$module/etc/indexer.xml", '<config><indexer id="changed"/></config>');
assert($inventory()['index'] !== $first['index']);
file_put_contents("$module/Model/Service.php", '<?php class broken never print this body');
try {
    $inventory();
    throw new LogicException('parse failure silently reused old DI');
} catch (RuntimeException $error) {
    assert(str_contains($error->getMessage(), 'src/app/code/Acme/Module/Model/Service.php'));
    assert(!str_contains($error->getMessage(), 'never print this body'));
}
chmod("$root/src/app/etc/env.php", 0600);
PHP
}

@test "integration installation identity follows selected root and template independently of XML" {
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" <<'PHP'
<?php
require '/m2t/bin/m2t-phase-state.php';
$root = $argv[1];
mkdir("$root/.m2t");
$inventory = fn () => M2tPhaseState::inventory($root, 'integration', 'vendor', 'db');
foreach (['src', 'backend/magento', '.'] as $directory) {
    $suite = "$root/$directory/dev/tests/integration";
    mkdir($suite, 0700, true);
    file_put_contents("$suite/custom.php.dist", '<?php return [];');
    file_put_contents("$root/.m2t/config.json", json_encode(['version'=>1, 'magento_root'=>$directory,
        'integration'=>['install_config'=>'custom.php.dist']]));
    $first = $inventory();
    assert($first['setup'] !== ($previous ?? null));
    $previous = $first['setup'];
    file_put_contents("$suite/phpunit.xml.dist", '<phpunit/>');
    assert($inventory() === $first);
    file_put_contents("$suite/custom.php.dist", '<?php return ["changed"];');
    assert($inventory()['setup'] !== $first['setup']);
}
PHP
}

@test "private phase receipts bind inputs vendor database and backing state but never runtime container IDs" {
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" /m2t/bin/m2t-phase-state.php <<'PHP'
<?php
require $argv[2];
$state = $argv[1] . '/phase-state';
mkdir($state, 0700);
$expected = M2tPhaseState::expected('setup', 'inputs', 'vendor', 'database-identity', 'schema-fingerprint');
assert(!M2tPhaseState::matches($state, $expected));
M2tPhaseState::publish($state, $expected, ['patches' => ['Acme\Add' => 'hash']]);
assert(M2tPhaseState::matches($state, $expected));
assert(!array_key_exists('container', M2tPhaseState::read($state, 'setup')));
foreach (['input', 'vendor', 'database', 'backing'] as $field) {
    $changed = $expected;
    $changed[$field] .= '-changed';
    assert(!M2tPhaseState::matches($state, $changed));
}
M2tPhaseState::begin($state, 'setup');
// Interruption/failure after begin has no published success.
assert(!M2tPhaseState::matches($state, $expected));
M2tPhaseState::publish($state, $expected);
assert(M2tPhaseState::matches($state, $expected));
unlink("$state/setup.json");
$foreign = $argv[1] . '/foreign';
file_put_contents($foreign, 'foreign bytes');
symlink($foreign, "$state/setup.json");
try {
    M2tPhaseState::begin($state, 'setup');
    throw new LogicException('symlink receipt adopted');
} catch (RuntimeException $error) {
    assert(file_get_contents($foreign) === 'foreign bytes');
    assert(is_link("$state/setup.json"));
}
PHP
}

@test "effective PHPUnit config preserves selected bootstrap suites filters and original relative paths outside source" {
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" /m2t/bin/m2t-effective-phpunit.php <<'PHP'
<?php
require $argv[2];
$base = $argv[1] . '/templates & spaces';
$state = $argv[1] . '/private-config';
mkdir($base, 0700);
mkdir($state, 0700);
$source = "$base/custom.xml.dist";
$xml = '<phpunit bootstrap="framework/custom &amp; safe.php" executionOrder="random" cacheDirectory="../cache">'
    . '<testsuites><testsuite name="selected"><directory suffix="Test.php">../../tests &amp; selected</directory>'
    . '<file>specific.php</file><exclude>ignored</exclude></testsuite></testsuites>'
    . '<source><include><directory>../../app/code</directory></include></source>'
    . '<filter><whitelist><file>../relative.php</file></whitelist></filter>'
    . '<extensions><bootstrap class="Example"/><extension class="Legacy"><arguments>'
    . '<directory>allure/allure.config.php</directory><string>literal</string>'
    . '</arguments></extension></extensions>'
    . '<php><const name="CUSTOM" value="preserved"/><const name="TESTS_BASE_URL" value="http://magento.url"/>'
    . '<includePath>../../lib</includePath></php></phpunit>';
file_put_contents($source, $xml);
chmod($source, 0444);
$before = hash_file('sha256', $source);
M2tEffectivePhpunit::render($source, "$state/unit.xml", 'unit');
M2tEffectivePhpunit::render($source, "$state/integration.xml", 'integration');
M2tEffectivePhpunit::render($source, "$state/functional.xml", 'graphql');
assert(hash_file('sha256', $source) === $before && (fileperms($source) & 0777) === 0444);
$unit = simplexml_load_file("$state/unit.xml");
assert((string)$unit['bootstrap'] === "$base/framework/custom & safe.php");
assert((string)$unit['executionOrder'] === 'random');
assert((string)$unit->extensions->extension->arguments->directory === "$base/allure/allure.config.php");
assert((string)$unit->extensions->extension->arguments->string === 'literal');
assert((string)$unit->testsuites->testsuite['name'] === 'selected');
assert((string)$unit->testsuites->testsuite->directory['suffix'] === 'Test.php');
assert((string)$unit->testsuites->testsuite->file === "$base/specific.php");
assert((string)$unit->testsuites->testsuite->directory === dirname($argv[1]) . '/tests & selected');
$integration = simplexml_load_file("$state/integration.xml");
assert((string)$integration['bootstrap'] === (string)$unit['bootstrap']);
assert((string)$integration->testsuites->testsuite->file === "$base/specific.php");
assert((string)$integration->xpath('php/const[@name="TESTS_INSTALL_CONFIG_FILE"]')[0]['value']
    === '../../../../../m2t/etc/install-config-mysql.php');
$functional = simplexml_load_file("$state/functional.xml");
assert((string)$functional['bootstrap'] === (string)$unit['bootstrap']);
assert((string)$functional->testsuites->testsuite->file === "$base/specific.php");
assert((string)$functional->extensions->bootstrap['class'] === 'Example');
assert((string)$functional->filter->whitelist->file === $argv[1] . '/relative.php');
$constants = [];
foreach ($functional->php->const as $constant) {
    assert(!isset($constants[(string)$constant['name']]));
    $constants[(string)$constant['name']] = (string)$constant['value'];
}
assert($constants['CUSTOM'] === 'preserved');
assert($constants['TESTS_BASE_URL'] === 'http://m2t.test:8080/');
assert($constants['TESTS_INSTALL_CONFIG_FILE'] === '../../../../../m2t/etc/install-functional.php');
assert($constants['TESTS_CLEANUP'] === 'enabled');
assert($constants['TESTS_MAGENTO_INSTALLATION'] === 'disabled');
assert($constants['TESTS_GLOBAL_CONFIG_DIR'] === '../../../app/etc');
assert((fileperms("$state/functional.xml") & 0777) === 0600);
assert(count(glob("$base/*")) === 1);
PHP
}

@test "GraphQL refuses unsafe rendered values before application preparation" {
  export M2T_DB_NAME=fixture M2T_DB_USER=fixture M2T_DB_PASSWORD=fixture M2T_DB_HOST=db
  export M2T_GRAPHQL_XML=phpunit_graphql.xml.dist M2T_GRAPHQL_INSTALL=config/install-config-mysql.php.dist
  suite=/app/src/dev/tests/api-functional
  mkdir -p "$suite/config"
  chmod 700 /m2t/etc
  trap 'rm -f "$suite/$M2T_GRAPHQL_INSTALL" "$suite/$M2T_GRAPHQL_XML" /m2t/etc/{install-functional.php,phpunit-functional.xml}' EXIT
  echo '<?php return [];' >"$suite/$M2T_GRAPHQL_INSTALL"
  echo '<phpunit/>' >"$suite/$M2T_GRAPHQL_XML"
  # Corrupt only the private output after the real renderer returns.
  cat >"$BATS_TEST_TMPDIR/php" <<'SH'
#!/bin/bash
set -e
if [[ $1 == /m2t/bin/m2t-effective-phpunit.php ]]; then
  /usr/local/bin/php "$@"
  case $corrupt in
    duplicate) sed -i '/name="TESTS_BASE_URL"/s@</php>@<const name="TESTS_BASE_URL" value="http://m2t.test:8080/"/></php>@' "$3" ;;
    *) sed -i "s@name=\"$corrupt\" value=\"[^\"]*\"@name=\"$corrupt\" value=\"unsafe\"@" "$3" ;;
  esac
else
  exec /usr/local/bin/php "$@"
fi
SH
  chmod +x "$BATS_TEST_TMPDIR/php"
  export PATH="$BATS_TEST_TMPDIR:$PATH" corrupt
  for corrupt in TESTS_BASE_URL TESTS_CLEANUP TESTS_MAGENTO_INSTALLATION TESTS_GLOBAL_CONFIG_DIR TESTS_INSTALL_CONFIG_FILE duplicate; do
    run m2t-graphql prepare
    [ "$status" = 78 ]
    [[ $output == *'unsafe functional PHPUnit setting:'* && $output != *'application phase inputs: started'* ]]
    [ "$(cat "$suite/$M2T_GRAPHQL_XML")" = '<phpunit/>' ]
  done
}

@test "functional generated installation configs keep distinct scoped accounts and preserve selected template" {
  template="$BATS_TEST_TMPDIR/install-template.php.dist"
  printf '<?php return ["db-name"=>"source-name","db-user"=>"source-user","db-password"=>"source-unused","custom"=>"preserved"];\n' >"$template"
  chmod 444 "$template"
  before=$(sha256sum "$template")
  mkdir -m 700 "$BATS_TEST_TMPDIR/one" "$BATS_TEST_TMPDIR/two"
  for scope in one two; do
    M2T_DB_HOST=m2t-database M2T_DB_NAME="owned_$scope" M2T_DB_USER="user_$scope" \
      M2T_DB_PASSWORD="fixture-password-$scope" php /m2t/bin/m2t-functional-config.php \
      "$template" "$BATS_TEST_TMPDIR/$scope/install.php"
  done
  [ "$(sha256sum "$template")" = "$before" ]
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" <<'PHP'
<?php
foreach (['one', 'two'] as $scope) {
    $path = $argv[1] . "/$scope/install.php";
    $value = require $path;
    assert($value['db-name'] === "owned_$scope" && $value['db-user'] === "user_$scope");
    assert($value['db-password'] === "fixture-password-$scope");
    assert($value['db-host'] === 'm2t-database');
    assert($value['base-url'] === 'http://m2t.test:8080/');
    assert($value['opensearch-host'] === 'search' && $value['custom'] === 'preserved');
    assert((fileperms($path) & 0777) === 0600);
}
PHP
}

@test "integration configuration uses scoped settings outside source without changing its template" {
  export M2T_INTEGRATION_INSTALL=etc/custom-install.php.dist
  template=/app/src/dev/tests/integration/$M2T_INTEGRATION_INSTALL
  first=/app/src/app/autoload.php
  second=/app/src/dev/tests/integration/framework/autoload.php
  [ ! -e "$template" ] && [ ! -e "$first" ] && [ ! -e "$second" ]
  trap 'rm -f "$template" "$first" "$second" /m2t/etc/install-config-mysql.php /m2t/etc/prepend.php' EXIT
  mkdir -p "$(dirname "$template")" "$(dirname "$first")" "$(dirname "$second")"
  chmod 700 /m2t/etc
  printf '<?php\n' >"$first"
  printf '<?php\n' >"$second"
  printf '<?php return ["db-name"=>"source-unused","amqp-host"=>"source-unused","custom"=>"preserved"];\n' >"$template"
  chmod 444 "$template"
  before=$(sha256sum "$template")
  M2T_DB_HOST=m2t-database M2T_DB_NAME=owned_integration M2T_DB_USER=restricted \
    M2T_DB_PASSWORD=fixture-scoped-secret M2T_SEARCH_HOST=search M2T_SEARCH_PORT=9200 \
    M2T_AMQP_HOST=amqp M2T_AMQP_PORT=5672 M2T_AMQP_USER=guest M2T_AMQP_PASSWORD=guest \
    M2T_INSTANCE=fixture m2t-install-config
  [ "$(sha256sum "$template")" = "$before" ]
  php -d zend.assertions=1 -d assert.exception=1 -r '
    $value = require "/m2t/etc/install-config-mysql.php";
    assert($value["db-name"] === "owned_integration" && $value["db-user"] === "restricted");
    assert($value["db-password"] === "fixture-scoped-secret" && $value["db-host"] === "m2t-database");
    assert($value["opensearch-host"] === "search" && $value["custom"] === "preserved");
    assert($value["amqp-host"] === "amqp");
    assert((fileperms("/m2t/etc/install-config-mysql.php") & 0777) === 0600);
    assert((fileperms("/m2t/etc/prepend.php") & 0777) === 0600);
  '
}
