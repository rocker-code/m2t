#!/usr/bin/env python3
"""Owned MariaDB/runtime proof of the bounded journal; not Magento acceptance."""
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_operation as operation
import database_provision as db
import environment
import integration_operation as adapter
import shared_database as shared


def refused(action):
    try:
        action()
    except (ValueError, RuntimeError, BlockingIOError):
        return
    raise AssertionError("unproven operation accepted")


def main():
    state = Path(tempfile.mkdtemp(prefix="m2t-operation-test-", dir="/tmp/opencode"))
    image = shared.resolve_image(os.environ["M2T_TEST_RUNNER_IMAGE"])
    request = os.environ.get("M2T_DB_IMAGE", "mariadb:11.4")
    db_image = shared.resolve_image(request)
    record = shared.expected_record(state, shared.docker("info", "--format", "{{.ID}}"), db_image)
    runtime_id = None
    state_volume = None
    runtime_token = secrets.token_hex(32)
    failed = True
    try:
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        root = state / "project"
        (root / "src").mkdir(parents=True)
        (root / "src/composer.json").write_text("{}")
        root.chmod(0o755)
        (root / "src").chmod(0o755)
        expected = environment.identity(root, "integration", "", "src")
        path = environment.ensure(state, expected)
        db.provision(state, expected, infra)
        other = environment.identity(root, "graphql", "other-scope", "src")
        environment.ensure(state, other)
        db.provision(state, other, infra)
        admin = db.Admin(infra)
        admin.query("CREATE TABLE " + db.identifier(other["database"]) + ".sentinel (value INT);"
                    " INSERT INTO " + db.identifier(other["database"]) + ".sentinel VALUES (42);")
        labels = {
            "m2t.environment": expected["digest"], "m2t.instance": expected["name"],
            "m2t.worktree": str(root), "m2t.scope": "integration",
            "com.docker.compose.project": expected["name"],
            "com.docker.compose.service": "runner", "m2t.ownership": runtime_token,
        }
        flags = [value for key, value in labels.items() for value in ("--label", key + "=" + value)]
        state_volume = expected["name"] + "_state"
        assert state_volume not in shared.docker("volume", "ls", "--format", "{{.Name}}").splitlines()
        shared.docker("volume", "create", "--label", "m2t.ownership=" + runtime_token, state_volume)
        runtime_id = shared.docker(
            "run", "-d", "--name", expected["name"] + "-operation-runner",
            "--network", infra["name"] + "-network", "--log-driver", "none",
            "--env-file", str(path / "database.env"),
            "--mount", f"type=bind,src={root},dst=/src,readonly",
            "--mount", f"type=volume,src={state_volume},dst=/m2t/state",
            "--tmpfs", "/m2t/out:rw,uid=10001,gid=10001,mode=0700",
            *flags, image, "sleep", "infinity",
        )
        adapter.runtime(expected, runtime_id, image)
        host = json.loads(db.read_private(path / "database.json"))
        marker = "m2t-v2:" + expected["digest"] + ":" + host["token"]
        def scoped(sql):
            program = r'''
            $pdo=new PDO("mysql:host=".getenv("M2T_DB_HOST").";dbname=".getenv("M2T_DB_NAME"),
                getenv("M2T_DB_USER"),getenv("M2T_DB_PASSWORD"),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
            $pdo->exec(stream_get_contents(STDIN));
            '''
            result = subprocess.run(["docker", "exec", "-i", runtime_id, "php", "-r", program],
                                    input=sql, text=True, capture_output=True, check=False)
            if result.returncode:
                raise RuntimeError("fixture scoped SQL failed")
        scoped("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT '';")
        refused(lambda: operation.authorize(admin, path, expected, infra,
                "run-20261125T000000Z-11111111", runtime_id, image, "1" * 64))
        assert db.schema_comment(admin, expected["database"]) == ""
        scoped("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT " + db.literal(marker) + ";")
        value = operation.authorize(admin, path, expected, infra,
                                    "run-20261125T000000Z-11111111", runtime_id, image, "1" * 64)
        scoped("DROP DATABASE " + db.identifier(expected["database"]) + "; CREATE DATABASE "
               + db.identifier(expected["database"]) + ";")
        assert db.schema_comment(admin, expected["database"]) == ""
        refused(lambda: adapter.completion(expected, value))  # intent is not completion
        shared.docker("exec", "-e", "M2T_DB_OPERATION=" + value["nonce"],
                      "-e", "M2T_RUN_ID=" + value["invocation"],
                      "-e", "M2T_ENVIRONMENT_DIGEST=" + expected["digest"],
                      "-e", "M2T_OPERATION_RUNTIME=" + runtime_id,
                      "-e", "M2T_RUNNER_IMAGE_ID=" + image,
                      runtime_id, "php", "/m2t/bin/m2t-operation-receipt.php", "write", "0")
        completion = adapter.completion(expected, value)
        for key, changed in (("nonce", "2" * 64), ("runtime", "3" * 64),
                             ("invocation", "run-20261125T000000Z-22222222")):
            refused(lambda: operation.attest(admin, path, expected, infra, {**completion, key: changed}))
            assert db.schema_comment(admin, expected["database"]) == ""
        scoped("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT 'foreign-fixture';")
        refused(lambda: operation.attest(admin, path, expected, infra, completion))
        assert db.schema_comment(admin, expected["database"]) == "foreign-fixture"
        scoped("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT '';")
        class Interrupted(Exception):
            pass
        def interrupt(stage):
            if stage == "operation-marker-restored":
                raise Interrupted()
        try:
            operation.attest(admin, path, expected, infra, completion, interrupt)
        except Interrupted:
            pass
        else:
            raise AssertionError("marker boundary not interrupted")
        assert db.schema_comment(admin, expected["database"]) == marker
        refused(lambda: operation.assert_idle(admin, path, expected))
        attested = operation.attest(admin, path, expected, infra, completion)
        operation.published(admin, path, expected, infra, attested)
        assert db.provision(state, expected, infra)["state"] == "ready"
        refused(lambda: operation.authorize(admin, path, expected, infra,
                value["invocation"], runtime_id, image, value["nonce"]))
        # Pending auth plus a detached process cannot establish completion.
        value = operation.authorize(admin, path, expected, infra,
                                    "run-20261125T000000Z-22222222", runtime_id, image, "2" * 64)
        refused(lambda: adapter.completion(expected, value))  # old nonce result
        shared.docker("exec", "-d", runtime_id, "sleep", "60")
        refused(lambda: adapter.completion(expected, value))
        refused(lambda: operation.assert_idle(admin, path, expected))
        assert admin.query("SELECT value FROM " + db.identifier(other["database"]) + ".sentinel;") == "42"
        inspected = json.loads(shared.docker("inspect", runtime_id))[0]
        secret = db.read_private(Path(infra["path"]) / "root-password").strip()
        assert secret not in json.dumps(inspected["Config"]["Env"])
        assert not shared.docker("ps", "-aq", "--filter", "label=m2t.kind=database-admin-helper",
                                 "--filter", "name=^/" + infra["name"] + "-admin-")
        print(json.dumps({"result": "PASS", "image": image, "checks": [
            "unexpected-empty-refused", "scoped-drop-create-authorized-attestation",
            "intent-without-completion-refused", "wrong-nonce-runtime-invocation-refused",
            "nonempty-foreign-marker-preserved", "marker-gap-idempotent-retry",
            "strict-provision-after-publication", "stale-authorization-refused",
            "stale-completion-and-detached-liveness-refused", "other-scope-sentinel",
            "no-admin-secret-in-runtime", "no-surviving-admin-helper",
        ], "not_magento_acceptance": True}, sort_keys=True))
        failed = False
    finally:
        if runtime_id:
            found = json.loads(shared.docker("inspect", runtime_id))[0]
            assert found["Config"]["Labels"]["m2t.ownership"] == runtime_token
            shared.docker("rm", "-f", runtime_id)
        if state_volume:
            found = json.loads(shared.docker("volume", "inspect", state_volume))[0]
            assert found["Labels"]["m2t.ownership"] == runtime_token
            shared.docker("volume", "rm", state_volume)
        found = shared.verify_resources(record)
        for container in found["container"]:
            shared.docker("rm", "-f", container)
        for network in found["network"]:
            shared.docker("network", "rm", network)
        for volume in found["volume"]:
            shared.docker("volume", "rm", volume)
        if not failed:
            shutil.rmtree(state)
        else:
            print("Failed owned operation fixture retained at " + str(state), file=sys.stderr)


if __name__ == "__main__":
    main()
