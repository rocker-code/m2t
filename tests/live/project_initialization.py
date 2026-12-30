#!/usr/bin/env python3
"""Installed CLI + local runner + real PHPUnit. Synthetic application, no consumer checkout.

Run with M2T_TEST_RUNNER_IMAGE set to a staged php84 repository@sha256 and
M2T_TEST_SEARCH_DIGEST set to its packaged OpenSearch Minimum repository@sha256.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests/installer"), str(ROOT / "skills/m2t-integration-tests/scripts/lib")]
import distribution_test
import dependency_store
import shared_database as shared

# Model only the integration bootstrap's schema contract in the owned database.
BOOTSTRAP = """<?php
$c = require __DIR__ . '/' . TESTS_INSTALL_CONFIG_FILE;
$db = new PDO('mysql:host='.$c['db-host'].';dbname='.$c['db-name'], $c['db-user'], $c['db-password']);
$db->exec('CREATE TABLE IF NOT EXISTS setup_module (id INT PRIMARY KEY)');
$db->exec('INSERT IGNORE INTO setup_module VALUES (1)');
"""


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mode, p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).digest())
            for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts}


def batch_evidence(batch):
    files = snapshot(batch)
    # Resume takes the lifetime lock even when no attempt is needed.
    del files[Path("lock")]
    return files


def fixture(root, layout):
    app = root / layout
    for name, contents in {
        "app/bootstrap.php": "<?php", "app/autoload.php": "<?php", "bin/magento": "<?php",
        "dev/tests/unit/phpunit.xml.dist": "<phpunit/>",
        "dev/tests/integration/phpunit.xml.dist": '<phpunit bootstrap="bootstrap.php"/>',
        "dev/tests/integration/bootstrap.php": BOOTSTRAP,
        "dev/tests/integration/framework/autoload.php": "<?php",
        "dev/tests/integration/etc/install-config-mysql.php.dist": "<?php return [];",
    }.items():
        path = app / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    for name in ("composer.json", "composer.lock", "BatchPassTest.php"):
        shutil.copyfile(ROOT / "tests/fixtures/phpunit10" / name, app / name)
    manifest = app / "composer.json"
    manifest.write_text(json.dumps(dict(json.loads(manifest.read_bytes()),
                                        name="magento/magento2ce", version="2.4.8-p5")))
    (app / "SecondTest.php").write_text((app / "BatchPassTest.php").read_text().replace("BatchPass", "Second"))
    if layout == "shop/web":
        (root / "src").mkdir()
        (root / "src/BatchPassTest.php").write_text("<?php exit(42);")
    subprocess.run(["git", "init", "-q", root], check=True)


def clean(state, store):
    if (state / "shared-infrastructure-v2").exists():
        engine = shared.resolve_image(distribution_test.dist.UPSTREAM["mariadb118"])
        resources = shared.verify_resources(shared.existing(state, require_running=False, engine=engine))
        for kind, command in (("container", ["rm", "-f"]), ("network", ["network", "rm"]),
                              ("volume", ["volume", "rm"])):
            for name in resources[kind]:
                shared.docker(*command, name)
    for path in (store.path / "intents").glob("*.json"):
        record = json.loads(dependency_store.read_private(path))
        if store.verify_volume(record):
            shared.docker("volume", "rm", record["volume"])
    cache = json.loads(dependency_store.read_private(store.path / "download-cache.json"))
    volume = json.loads(shared.docker("volume", "inspect", cache["volume"]))[0]
    assert volume["Labels"]["m2t.namespace"] == store.namespace
    shared.docker("volume", "rm", cache["volume"])


def install():
    if not __debug__:
        raise RuntimeError("Assertions are required for acceptance")
    image = shared.resolve_image(os.environ["M2T_TEST_RUNNER_IMAGE"])
    search = os.environ["M2T_TEST_SEARCH_DIGEST"]
    # Only install-time API/registry transport is simulated. Remove the stubs
    # from PATH before invoking the installed entry point.
    package = distribution_test.DistributionTest()
    package.setUp()
    labels = json.loads(subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{json .Config.Labels}}", image]))
    package.release(labels["org.opencontainers.image.version"], labels["org.opencontainers.image.revision"],
                    os.environ["M2T_TEST_RUNNER_IMAGE"], search=search)
    package.success(package.invoke())
    base = Path(tempfile.mkdtemp(prefix="m2t-layout-", dir="/tmp/opencode"))
    print("private test directory:", base, flush=True)
    state = base / "state/m2t"
    env = dict(package.env, PATH=os.environ["PATH"], XDG_STATE_HOME=str(state.parent),
               M2T_RUNNER_IMAGE=image, PYTHONDONTWRITEBYTECODE="1")
    (package.home / ".composer").mkdir()
    (package.home / ".composer/auth.json").write_text("{}")
    store = dependency_store.Store(state, reuse_legacy_cache=False)
    store.cache_volume(image)
    return package, base, state, env, store


def main():
    package, base, state, env, store = install()

    def invoke(*args):
        result = subprocess.run([package.cli, "--worktree", root, *args], cwd=base, env=env,
                                capture_output=True, text=True, timeout=420)
        if result.returncode:
            raise RuntimeError((args, result.returncode, result.stderr[-1300:]))
        return result.stdout

    manifest = base / "groups.json"
    manifest.write_text(json.dumps({"schema": "m2t.test-manifest", "schema_version": 1,
                                    "selection": ["*Test.php"], "groups": [
                                        {"id": "one", "files": ["BatchPassTest.php"]},
                                        {"id": "two", "files": ["SecondTest.php"]}]}))
    for index, layout in enumerate(("src", ".", "shop/web")):
        root = base / f"project-{index}"
        fixture(root, layout)
        result = json.loads(invoke("init", "--json"))
        assert result["magento_root"] == layout and not result["capabilities"]["graphql"]["configured"]
        assert result["created"] == [".m2t/templates/env.php.template", ".m2t/config.json"]
        (root / ".m2t/templates/env.php.template").unlink()
        git = ["git", "-C", root, "-c", "core.hooksPath=/dev/null"]
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "-c", "user.email=test@example.invalid", "-c", "user.name=test",
                        "commit", "-qm", "disposable project"], check=True)
        before = snapshot(root)
        try:
            for suite in ("unit", "test"):
                for phase in ("cold", "warm"):
                    report = base / f"{index}-{suite}-{phase}.xml"
                    logs = state / ("executions" if suite == "unit" else "runs")
                    previous = set(logs.glob("*/output.log"))
                    invoke(suite, "--junit", report, "BatchPassTest.php")
                    cases = ET.parse(report).findall(".//testcase")
                    assert len(cases) == 1 and not list(cases[0])
                    log, = set(logs.glob("*/output.log")) - previous
                    text = log.read_text()
                    assert "phpunit.xml.dist" in text
                    assert "Magento 2.4.8-p5 PHPUnit 10." in text
                    if suite == "test":
                        assert f"integration installation {'pending' if phase == 'cold' else 'reused'}:" in text
                    elif phase == "warm":
                        assert "vendor cache hit:" in text
                    print(layout, suite, phase, "1 passed", flush=True)
            batches = state / "batches"
            previous = set(batches.glob("batch-*"))
            invoke("test", "--manifest", manifest)
            batch, = set(batches.glob("batch-*")) - previous
            groups = json.loads((batch / "batch.json").read_text())["groups"]
            assert [group["state"] for group in groups] == ["passed", "passed"]
            for group in groups:
                cases = ET.parse(batch / group["evidence"] / "junit.xml").findall(".//testcase")
                assert len(cases) == 1 and not list(cases[0])
            evidence = batch_evidence(batch)
            invoke("test", "--manifest", manifest, "--resume", batch.name)
            assert batch_evidence(batch) == evidence
            assert snapshot(root) == before
            assert not subprocess.check_output([*git, "--no-optional-locks", "status", "--porcelain"])
            print(layout, "grouped resume and source integrity passed", flush=True)
        finally:
            invoke("down", "--yes")
    clean(state, store)
    package.doCleanups()
    shutil.rmtree(base)


if __name__ == "__main__":
    main()
