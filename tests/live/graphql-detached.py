#!/usr/bin/env python3
"""Public GraphQL admission refuses an escaped child before replacement/sync.

This is a real Docker negative boundary fixture, not a Magento test success.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_provision as db
import diagnostics_v2
import environment
import shared_database as shared
import runtime_environment
import search_ownership
import search_runtime

SNAPSHOT = r'''
$v=[];
foreach(new RecursiveIteratorIterator(new RecursiveDirectoryIterator("/app",
FilesystemIterator::SKIP_DOTS),RecursiveIteratorIterator::SELF_FIRST) as $p) {
 $s=lstat($p->getPathname());
 $v[$p->getPathname()]=[$s["mode"],$s["uid"],$s["gid"],$s["mtime"],
 $p->isLink()?readlink($p->getPathname()):($p->isFile()?hash_file("sha256",$p->getPathname()):null)];
}
ksort($v); echo hash("sha256",json_encode($v,JSON_THROW_ON_ERROR));
'''


def main():
    os.umask(0o077)
    base = Path(tempfile.mkdtemp(prefix="m2t-graphql-detached-", dir="/tmp/opencode"))
    root = base / "project"
    for name in ("src/dev/tests/integration", "src/app/etc", "src/dev/tests/api-functional/config",
                 "src/bin", "db"):
        (root / name).mkdir(parents=True, exist_ok=True)
    files = {
        "src/composer.json": '{"name":"magento/magento2ce","version":"2.4.8-p5","require":{}}',
        "src/composer.lock": '{"packages":[],"packages-dev":[]}',
        "db/dump.sql": "fixture baseline",
        "src/app/bootstrap.php": "<?php",
        "src/bin/magento": "<?php",
        "src/dev/tests/api-functional/phpunit_graphql.xml.dist": "<phpunit/>",
        "src/dev/tests/api-functional/config/install-config-mysql.php.dist": "<?php return [];",
    }
    for name, value in files.items():
        (root / name).write_text(value)
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "init", "-q", str(root)], check=True)
    subprocess.run([ROOT / "bin/m2t", "--worktree", root, "init", "--json"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    home = base / "home"
    (home / ".composer").mkdir(parents=True)
    (home / ".composer/auth.json").write_text("{}")
    state = base / "state/m2t"
    state.mkdir(parents=True)
    expected = environment.identity(root, "graphql", "detached", "src")
    path = environment.ensure(state, expected)
    infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", "mariadb:11.4", 180)
    db.provision(state, expected, infra)
    image = shared.docker("image", "inspect", "--format", "{{.Id}}",
                          os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:dev"))
    labels = search_ownership.labels_for(expected)
    volume = expected["name"] + "_app"
    flags = [item for key, value in labels.items() for item in ("--label", key + "=" + value)]
    # Admission validates existing search ownership before checking runner activity.
    desired = search_runtime.resolve(SCRIPTS.parent, ROOT)
    network = expected["name"] + "_default"
    backing = expected["name"] + "_search"
    shared.docker("network", "create", "--internal", *flags, "--label", "com.docker.compose.network=default", network)
    shared.docker("volume", "create", *flags, "--label", "com.docker.compose.volume=search",
                  "--label", "m2t.search.storage=minimum-v1", backing)
    search = shared.docker(
        "create", "--name", expected["name"] + "-search-1", *flags,
        "--label", "com.docker.compose.service=search", "--network", network, "--cpus", "2",
        "--env", "OPENSEARCH_JAVA_OPTS=" + search_runtime.jvm_options(desired["heap"]),
        "--volume", backing + ":/usr/share/opensearch/data", desired["reference"],
    )
    shared.docker("volume", "create", *flags, "--label", "com.docker.compose.volume=app", volume)
    state_volume = expected["name"] + "_state"
    shared.docker("volume", "create", *flags, "--label", "com.docker.compose.volume=state", state_volume)
    runner = shared.docker(
        "run", "-d", "--name", expected["name"] + "-runner-1", *flags,
        "--label", "com.docker.compose.service=runner", "--network", infra["name"] + "-network",
        "--env-file", str(path / "database.env"),
        "--mount", f"type=bind,src={root},dst=/src,readonly",
        "--mount", f"type=volume,src={state_volume},dst=/m2t/state",
        "--mount", f"type=volume,src={volume},dst=/app", image,
    )
    success = False
    try:
        shared.docker("exec", runner, "php", "-r", 'file_put_contents("/app/snapshot-owned","unchanged");')
        assert shared.docker("exec", runner, "php", "-r", SNAPSHOT)
        before = shared.docker("exec", runner, "php", "-r", SNAPSHOT)
        shared.docker("exec", runner, "test", "!", "-e", "/m2t/out/run.sid")
        shared.docker("exec", "-d", runner, "setsid", "php", "-r",
                      'file_put_contents("/m2t/out/detached.pid",(string)getmypid()); sleep(30);')
        # Process-free observation cannot perturb the all-process guard.
        for _ in range(100):
            raw = subprocess.run(["docker", "cp", runner + ":/m2t/out/detached.pid", str(base / "pid")],
                                 capture_output=True, check=False)
            if raw.returncode == 0:
                break
            time.sleep(.05)
        else:
            raise AssertionError("detached fixture child never started")
        pid = (base / "pid").read_text()
        assert pid.isdigit()
        env = dict(os.environ, XDG_STATE_HOME=str(state.parent), HOME=str(home), M2T_RUNNER_IMAGE=image)
        for changed in (False, True):
            if changed:
                (root / "src/composer.lock").write_text('{"packages":[],"packages-dev":[],"fixture-revision":2}')
            result = subprocess.run(
                [str(ROOT / "bin/m2t"), "--worktree", str(root), "graphql",
                 "--sandbox-id", "detached", "--no-wait", "--", "Test.php"],
                env=env, capture_output=True, text=True, check=False, timeout=30,
            )
            assert result.returncode == 73, (changed, result.returncode, result.stderr)
            assert shared.docker("exec", runner, "php", "-r", SNAPSHOT) == before
            shared.docker("exec", runner, "kill", "-0", pid)
            assert shared.docker("ps", "-aq", "--no-trunc", "--filter",
                                 "name=^/" + expected["name"] + "-runner-1$") == runner
        # No unknown process was signalled to make the check pass.
        for _ in range(400):
            try:
                runtime_environment.assert_quiet(expected)
                break
            except BlockingIOError:
                time.sleep(.1)
        else:
            raise AssertionError("fixture child did not finish naturally")
        assert shared.docker("exec", runner, "php", "-r", SNAPSHOT) == before
        success = True
        print(json.dumps({"result": "PASS", "runner_image": image, "checks": [
            "escaped-GraphQL-child-without-run-sid-refused",
            "dependency-change-refused-before-vendor-or-Compose-replacement",
            "snapshot-bytes-modes-and-runtime-identity-preserved",
            "unknown-process-not-signalled",
        ]}))
    finally:
        print("private GraphQL detached fixture: " + str(base), file=sys.stderr)
        if success:
            runtime_environment.assert_quiet(expected)
            observed = search_ownership.observe(expected, desired, search_runtime.inspect_image(desired["reference"]))
            assert observed["container_id"] == search
            shared.docker("rm", search)
            shared.docker("volume", "rm", backing)
            shared.docker("network", "rm", observed["network_id"])
            shared.docker("rm", "-f", runner)
            found = json.loads(shared.docker("volume", "inspect", volume))[0]
            assert all(found["Labels"].get(key) == value for key, value in labels.items())
            shared.docker("volume", "rm", volume)
            shared.docker("volume", "rm", state_volume)
            resources = shared.verify_resources(infra)
            for container in resources["container"]:
                shared.docker("rm", "-f", container)
            for network in resources["network"]:
                shared.docker("network", "rm", network)
            for item in resources["volume"]:
                shared.docker("volume", "rm", item)


if __name__ == "__main__":
    main()
