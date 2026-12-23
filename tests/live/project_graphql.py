#!/usr/bin/env python3
"""GraphQL transport acceptance. Synthetic Magento commands, indexer and HTTP application."""
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
from project_initialization import clean, fixture, install, shared, snapshot


def functional(root, layout):
    fixture(root, layout)
    app = root / layout
    (app / "app/etc").mkdir()
    (app / "app/etc/config.php").write_text("<?php return [];")
    (app / "app/bootstrap.php").write_text(r"""<?php
namespace Magento\Framework\App;
define('BP', dirname(__DIR__));
class Bootstrap {
    static function create(...$args) { return new self; }
    function getObjectManager() { return $this; }
    function get($type) { return $this; }
    function setAreaCode($area) {}
    function load($area) { return []; }
    function configure($config) {}
    function getItems() { return [$this]; }
    function getId() { return 'catalogsearch_fulltext'; }
    function isScheduled() { return false; }
    function isValid() { return true; }
}
""")
    (app / "bin/magento").write_text("""<?php
if ($argv[1] === 'setup:di:compile') file_put_contents('generated/example.php', '<?php');
if ($argv[1] === 'config:set' && $argv[3] !== 'http://m2t.test:8080/') exit(1);
""")
    (root / "db").mkdir()
    (root / "db/dump.sql").write_text(
        "CREATE TABLE setup_module (id INT); INSERT INTO setup_module VALUES (1);\n"
        + "".join(f"CREATE TABLE example_{i} (id INT);\n" for i in range(100)))
    suite = app / "dev/tests/api-functional"
    (suite / "config").mkdir(parents=True)
    (suite / "config/install-config-mysql.php.dist").write_text("<?php return [];")
    (suite / "phpunit_graphql.xml.dist").write_text(
        '<phpunit><php><const name="TESTS_BASE_URL" value="http://magento.url"/></php></phpunit>')
    (suite / "custom.xml").write_text("<phpunit/>")
    (app / "pub").mkdir()
    (app / "pub/index.php").write_text("""<?php
$c = (require __DIR__.'/../app/etc/env.php')['db']['connection']['default'];
$db = new PDO('mysql:host='.explode(':',$c['host'])[0].';dbname='.$c['dbname'], $c['username'], $c['password']);
$name = $db->query('SELECT DATABASE() FROM setup_module WHERE id=1')->fetchColumn();
echo json_encode(['data'=>['storeConfig'=>['store_code'=>$name]]]);
""")
    (app / "EndpointTest.php").write_text(r"""<?php
final class EndpointTest extends PHPUnit\Framework\TestCase {
    function testScopedEndpoint(): void {
        self::assertSame('http://m2t.test:8080/', TESTS_BASE_URL);
        self::assertSame('/m2t/etc/install-functional.php', realpath(__DIR__.'/dev/tests/api-functional/'.TESTS_INSTALL_CONFIG_FILE));
        $key = (require __DIR__.'/app/etc/env.php')['crypt']['key'];
        self::assertTrue($key !== '' && str_contains(file_get_contents('/app/.m2t-project/env.php.template'), $key));
        $curl = curl_init(TESTS_BASE_URL.'graphql');
        curl_setopt_array($curl, [CURLOPT_RETURNTRANSFER=>true, CURLOPT_POST=>true,
            CURLOPT_POSTFIELDS=>'{"query":"{ storeConfig { store_code } }"}', CURLOPT_TIMEOUT=>5]);
        $response = json_decode(curl_exec($curl), true);
        self::assertSame(getenv('M2T_DB_NAME'), $response['data']['storeConfig']['store_code']);
    }
}
""")


def initialize(package, base, env, root, layout):
    functional(root, layout)
    cli = [package.cli, "--worktree", root]
    result = subprocess.run([*cli, "init", "--json"], cwd=base, env=env, check=True, capture_output=True)
    init = json.loads(result.stdout)
    assert init["magento_root"] == layout
    assert init["created"] == [".m2t/templates/env.php.template", ".m2t/config.json"]
    git = ["git", "-C", root, "-c", "core.hooksPath=/dev/null"]
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "-c", "user.email=test@example.invalid", "-c", "user.name=test",
                    "commit", "-qm", "disposable GraphQL project"], check=True)
    return cli


def exercise(package, base, state, env, root, layout):
    cli = initialize(package, base, env, root, layout)
    before = snapshot(root)
    try:
        selected = "phpunit_graphql.xml.dist"
        for phase in ("cold", "warm", "custom"):
            if phase == "custom":
                selected = "custom.xml"
                config = root / ".m2t/config.json"
                settings = json.loads(config.read_text())
                settings["graphql"]["phpunit"] = selected
                config.write_text(json.dumps(settings))
                before = snapshot(root)
            previous = set((state / "runs").glob("*/output.log"))
            report = base / f"{root.name}-{phase}.xml"
            result = subprocess.run([*cli, "graphql", "--sandbox-id", "one", "--junit", report, "EndpointTest.php"],
                                    cwd=base, env=env, capture_output=True, text=True, timeout=420)
            assert result.returncode == 0, (result.returncode, result.stderr[-1000:])
            log, = set((state / "runs").glob("*/output.log")) - previous
            text = log.read_text()
            assert ("baseline invalidated:" if phase == "cold" else "baseline reused:") in text
            assert ("source dump import: started" in text) == (phase == "cold")
            assert f"GraphQL tests (config {selected})" in text
            assert f"running functional PHPUnit ({selected})" in text
            record = json.loads((log.parent / "run.json").read_text())
            assert not shared.docker("port", record["process"]["instance"] + "-http-1")
            assert record["selection"] == {"adapter": None, "config": selected,
                                           "args": ["EndpointTest.php"]}
            cases = ET.parse(report).findall(".//testcase")
            assert len(cases) == 1 and not list(cases[0])
            assert snapshot(root) == before
            print(layout, "GraphQL", phase, "1 passed", flush=True)
    finally:
        subprocess.run([*cli, "down", "--scope", "graphql", "--sandbox-id", "one", "--yes"],
                       cwd=base, env=env, check=True, stdout=subprocess.DEVNULL)


def main():
    package, base, state, env, store = install()
    for index, layout in enumerate(("src", ".", "shop/web")):
        exercise(package, base, state, env, base / f"project-{index}", layout)
    clean(state, store)
    package.doCleanups()
    shutil.rmtree(base)


if __name__ == "__main__":
    main()
