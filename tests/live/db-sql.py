#!/usr/bin/env python3
"""Real public v2 SQL boundary, exclusively in a new private executor namespace."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_provision as db
import environment
import shared_database as shared
import database_sql as adapter
import diagnostics_v2 as diagnostics


def snapshot(path, *, ownership_only=False):
    return {str(p.relative_to(path)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mode,
                                      p.stat().st_mtime_ns)
            for p in path.rglob("*") if p.is_file() and not p.is_symlink()
            and not (ownership_only and "sql-invocations" in p.relative_to(path).parts)}


def main():
    fixture = Path(tempfile.mkdtemp(prefix="m2t-sql-v2-", dir="/tmp/opencode"))
    os.umask(0o077)
    state = fixture / "state/m2t"
    state.mkdir(parents=True)
    env = {**os.environ, "XDG_STATE_HOME": str(state.parent), "HOME": str(fixture / "home")}
    Path(env["HOME"]).mkdir()
    infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", "mariadb:11.4", 180)
    admin = db.Admin(infra)
    owners = []
    clients = []
    checks = []
    success = False
    try:
        for index, scope, job in ((1, "integration", ""), (2, "integration", ""),
                                  (1, "graphql", ""), (1, "graphql", "job")):
            root = fixture / ("project-" + str(index))
            suite = root / "src/dev/tests/integration"
            (suite / "etc").mkdir(parents=True, exist_ok=True)
            (root / "src/composer.json").write_text('{"name":"magento/magento2ce","version":"2.4.8-p5"}')
            if scope == "integration":
                (root / "src/bin").mkdir()
                (root / "src/app").mkdir()
                (root / "src/bin/magento").touch()
                (root / "src/app/bootstrap.php").touch()
                (suite / "phpunit.xml.dist").write_text("<phpunit/>")
                (suite / "etc/install-config-mysql.php.dist").write_text("<?php return [];")
                subprocess.run([ROOT / "bin/m2t", "--worktree", root, "init", "--json"],
                               env=env, check=True, capture_output=True)
            expected = environment.identity(root, scope, job, "src")
            path = environment.ensure(state, expected)
            db.provision(state, expected, infra)
            admin.query("CREATE TABLE " + db.identifier(expected["database"]) + ".probe (value INT);"
                        "INSERT INTO " + db.identifier(expected["database"]) + f".probe VALUES ({index});")
            owners.append((root, expected, path))
        selected, expected, path = owners[0]
        environment.ensure(state, environment.identity(selected, "tool", "", "src"))
        secrets = [(infra["path"], "root-password"), (infra["path"], "catalog.json")]
        forbidden = [db.read_private(Path(base) / name).strip() for base, name in secrets]
        forbidden += [json.loads(db.read_private(p / "database.json"))["token"] for _, _, p in owners]

        def call(sql, index=0, status=0):
            root, owner, _ = owners[index]
            command = [str(ROOT / "bin/m2t"), "--worktree", str(root), "db:sql",
                       "--scope", owner["identity"]["scope"]]
            if owner["identity"]["job"]:
                command += ["--sandbox-id", owner["identity"]["job"]]
            # SQL never enters command arguments, logs or evidence.
            result = subprocess.run(command, input=sql, capture_output=True, text=True, env=env)
            assert result.returncode == status, (result.returncode, result.stderr)
            assert all(value not in result.stdout + result.stderr for value in forbidden)
            assert "sentinel-secret" not in result.stderr
            return result

        before = snapshot(state / "environments-v2", ownership_only=True)
        assert ">1<" in call("SELECT value FROM probe").stdout
        assert ">2<" in call("SELECT value FROM probe", 1).stdout
        assert before == snapshot(state / "environments-v2", ownership_only=True), "verification changed persistent ownership"
        invocations = list(path.glob("sql-invocations/*.json"))
        assert invocations, "scoped client did not retain invocation attribution"
        for receipt in invocations:
            invocation = json.loads(db.read_private(receipt))
            assert invocation["environment"] == expected and invocation["state"] == "finished"
            assert invocation["status"] == 0
        checks.append("read-only-verification-two-worktrees")
        output = call("SELECT NULL AS n, 'NULL' AS text, 'á<&' AS utf8;"
                      "SELECT 'second' AS result;").stdout
        assert output.index("á&lt;&amp;") < output.index("second")
        assert 'xsi:nil="true"' in output
        field = ET.fromstring(call("SELECT CONCAT('a', CHAR(9), 'b', CHAR(10), 'c') AS value").stdout).find("./row/field")
        assert field.text == "a\tb\nc"
        call('CREATE TABLE added (value VARCHAR(255)); INSERT INTO added VALUES ("O\'Reilly<&");')
        assert "O'Reilly&lt;&amp;" in call("SELECT value FROM added").stdout
        result = call("UPDATE probe SET value=3; SELECT value FROM probe; NOT_SQL sentinel-secret;", status=1)
        assert ">3<" in result.stdout and "prior DML/DDL effects may persist" in result.stderr
        checks.append("xml-utf8-null-order-native-status-partial-effects")
        for _, other, _ in owners[1:]:
            for sql in ("UPDATE {db}.probe SET value=0", "CREATE TABLE {db}.exploit (value INT)",
                        "USE {db}; UPDATE probe SET value=0", "USE {db}; CREATE TABLE exploit (value INT)"):
                call(sql.format(db=db.identifier(other["database"])), status=1)
            assert admin.query("SELECT value FROM " + db.identifier(other["database"]) + ".probe;") in ("1", "2")
        for database in (db.CATALOG, "mysql"):
            call("SELECT * FROM " + db.identifier(database) + "." + (
                 "environments" if database == db.CATALOG else "user"), status=1)
        call("\\! touch /tmp/m2t-client-command-sentinel\n", status=1)
        call("\\. /run/client.cnf\n", status=1)
        call('DELIMITER $$\nSELECT "delimited" AS value$$\nDELIMITER ;\n\\C utf8mb4\nSELECT "á" AS value;')
        checks.append("cross-worktree-scope-job-catalog-mysql-and-client-command-denial")
        # Account auth/grant changes are fixture-only faults; adapter must refuse
        # without repairing them or running caller SQL. Restore only as fixture.
        account = db.literal(expected["account"]) + "@'%'"
        grant = "`" + expected["database"].replace("_", "\\_") + "`"
        for extra in ("SELECT ON *.*", "ALL ON " + db.identifier(owners[1][1]["database"]) + ".*",
                      "ALL ON " + db.identifier(expected["database"]) + ".*"):
            admin.query("GRANT " + extra + " TO " + account + ";")
            call("SELECT 1", status=78)
            admin.query("REVOKE ALL PRIVILEGES, GRANT OPTION FROM " + account + ";"
                        "GRANT ALL ON " + grant + ".* TO " + account + ";")
        checks.append("global-extra-and-wildcard-grants-refused")
        for name in ("database-deletion.json", "lifecycle-deletion.json"):
            db.atomic_json(path / name, {"state": "pending"})
            before = snapshot(path)
            call("SELECT 1", status=78)
            assert before == snapshot(path)
            (path / name).unlink()
        host = json.loads(db.read_private(path / "database.json"))
        for fault in ("marker", "account", "catalog"):
            if fault == "marker":
                admin.query("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT '';")
            elif fault == "account":
                admin.query("ALTER USER " + account + " IDENTIFIED BY 'fixture-changed';")
            else:
                admin.query(f"UPDATE {db.TABLE} SET state='pending' WHERE environment_id="
                            + db.literal(expected["digest"]) + ";")
            call("SELECT 1", status=78)
            if fault == "marker":
                assert db.schema_comment(admin, expected["database"]) == ""
                admin.query("ALTER DATABASE " + db.identifier(expected["database"]) + " COMMENT "
                            + db.literal("m2t-v2:" + expected["digest"] + ":" + host["token"]) + ";")
            elif fault == "account":
                admin.query("ALTER USER " + account + " IDENTIFIED BY " + db.literal(host["password"]) + ";")
            else:
                admin.query(f"UPDATE {db.TABLE} SET state='ready' WHERE environment_id="
                            + db.literal(expected["digest"]) + ";")
        checks.append("missing-conflicting-and-pending-evidence-no-repair")
        # Keep caller SQL running to prove public lock contention during execution.
        process = subprocess.Popen([str(ROOT / "bin/m2t"), "--worktree", str(selected), "db:sql"],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   text=True, env=env)
        process.stdin.write("SELECT SLEEP(4);")
        process.stdin.close()
        for _ in range(200):
            if admin.query(adapter.Verifier.activity_query(expected)) != "0":
                break
            time.sleep(.05)
        else:
            raise AssertionError("scoped SQL was not observed running")
        for args in (["db:sql", "--no-wait", "SELECT 1"], ["down", "--yes"]):
            result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(selected), *args],
                                    env=env, capture_output=True, text=True)
            assert result.returncode == 73, result.stderr
        assert process.wait(timeout=20) == 0
        checks.append("continuous-admission-and-scope-locks-through-execution")
        # Host process-group loss releases flock but does not kill Docker's
        # workload. The durable invocation and actual server session must block
        # preparation and the entire worktree selection, without any deletion.
        process = subprocess.Popen(
            [str(ROOT / "bin/m2t"), "--worktree", str(selected), "db:sql"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=True, env=env, start_new_session=True,
        )
        process.stdin.write("SELECT SLEEP(20);")
        process.stdin.close()
        for _ in range(200):
            if admin.query(adapter.activity_query(expected)) != "0":
                break
            time.sleep(.05)
        else:
            raise AssertionError("SIGKILL fixture SQL session never started")
        active = shared.docker("ps", "-q", "--no-trunc", "--filter",
                               "label=m2t.kind=database-sql-client", "--filter",
                               "label=m2t.environment=" + expected["digest"])
        assert len(active.splitlines()) == 1
        found = json.loads(shared.docker("inspect", active))[0]
        token = found["Config"]["Labels"]["m2t.invocation"]
        receipt = path / "sql-invocations" / (token + ".json")
        invocation = json.loads(db.read_private(receipt))
        assert invocation["state"] == "prepared" and invocation["environment"] == expected
        assert found["Id"] == db.read_private(receipt.with_suffix(".cid")).strip()
        assert all(found["Config"]["Labels"][key] == value
                   for key, value in adapter.client_labels(invocation).items())
        os.killpg(process.pid, signal.SIGKILL)
        assert process.wait(timeout=10) != 0
        assert admin.query(adapter.activity_query(expected)) != "0", "Docker session did not survive host loss"
        original = snapshot(state / "environments-v2")
        # Public test validates adapter files/credentials before admission.
        (Path(env["HOME"]) / ".composer").mkdir()
        (Path(env["HOME"]) / ".composer/auth.json").write_text("{}")
        env["M2T_RUNNER_IMAGE"] = shared.docker(
            "image", "inspect", "--format", "{{.Id}}", os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:dev"))
        (selected / "src/composer.lock").write_text('{"packages":[],"packages-dev":[]}')
        for args in (["test", "--no-wait", "--", "Test.php"],
                     ["down", "--yes"], ["reset", "--scope", "integration"]):
            result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(selected), *args],
                                    env=env, capture_output=True, text=True, timeout=15)
            assert result.returncode == 73, (args, result.returncode, result.stderr)
            assert snapshot(state / "environments-v2") == original, "busy selection mutated owned state"
        assert admin.query("SELECT value FROM " + db.identifier(owners[1][1]["database"]) + ".probe;") == "2"
        assert admin.query("SELECT value FROM " + db.identifier(owners[2][1]["database"]) + ".probe;") == "1"
        for _ in range(400):
            if (admin.query(adapter.activity_query(expected)) == "0"
                    and not shared.docker("ps", "-aq", "--no-trunc", "--filter", "id=" + active)):
                break
            time.sleep(.1)
        else:
            raise AssertionError("attributed fixture SQL did not finish naturally")
        adapter.check_activity(state, expected)
        assert json.loads(db.read_private(receipt))["state"] == "prepared", "unknown exit misreported as success"
        checks.append("SIGKILL-attributed-orphan-blocks-preparation-and-all-selected-deletion")
        # A scoped connection can exist without M2T invocation labels. Server
        # activity admission must protect the whole selection independently.
        config = fixture / "external-scoped-client.cnf"
        with config.open("x") as stream:
            stream.write("[client]\nuser=" + expected["account"] + "\npassword=" + host["password"]
                         + "\nhost=db\nprotocol=tcp\n")
        config.chmod(0o600)
        external = subprocess.Popen(
            ["docker", "run", "--rm", "--name", infra["name"] + "-fixture-session",
             "--network", infra["name"] + "-network", "--log-driver", "none",
             "--mount", f"type=bind,src={config},dst=/run/client.cnf,readonly",
             "--entrypoint", "mariadb", infra["configuration"]["image"],
             "--defaults-extra-file=/run/client.cnf", "--skip-ssl", expected["database"],
             "--execute", "SELECT SLEEP(15);"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(200):
            if admin.query(adapter.activity_query(expected)) != "0":
                break
            time.sleep(.05)
        else:
            raise AssertionError("unattributed scoped session did not start")
        assert not shared.docker("ps", "-aq", "--filter", "label=m2t.kind=database-sql-client",
                                 "--filter", "label=m2t.environment=" + expected["digest"])
        original = snapshot(state / "environments-v2")
        for args in (["test", "--no-wait", "--", "Test.php"], ["down", "--yes"]):
            result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(selected), *args],
                                    env=env, capture_output=True, text=True, timeout=10)
            assert result.returncode == 73, (args, result.returncode, result.stderr)
            assert snapshot(state / "environments-v2") == original, "unknown session allowed partial teardown"
        assert external.wait(timeout=25) == 0
        config.unlink()
        checks.append("unattributed-scoped-session-blocks-preparation-and-all-selected-deletion")
        # A minimal owned PHP runner models only baseline storage/liveness;
        # actual Magento hygiene is independently covered by its real loop.
        root, functional, functional_path = owners[3]
        functional_host = json.loads(db.read_private(functional_path / "database.json"))
        admin.query("CREATE TABLE " + db.identifier(functional["database"]) + ".setup_module (name VARCHAR(20));"
                    "INSERT INTO " + db.identifier(functional["database"]) + ".setup_module VALUES ('fixture');")
        image = env["M2T_RUNNER_IMAGE"]
        # Runtime admission requires an owned, writable named state mount.
        state_volume = functional["name"] + "_state"
        shared.docker("volume", "create", "--label", "m2t.environment=" + functional["digest"],
                      "--label", "m2t.instance=" + functional["name"], "--label", "m2t.worktree=" + str(root),
                      "--label", "com.docker.compose.project=" + functional["name"],
                      "--label", "com.docker.compose.volume=state", state_volume)
        runner = shared.docker(
            "run", "-d", "--name", functional["name"] + "-runner-1",
            "--label", "m2t.environment=" + functional["digest"],
            "--label", "m2t.instance=" + functional["name"],
            "--label", "m2t.worktree=" + str(root),
            "--label", "com.docker.compose.project=" + functional["name"],
            "--label", "com.docker.compose.service=runner",
            "--mount", f"type=bind,src={root},dst=/src,readonly",
            "--mount", f"type=volume,src={state_volume},dst=/m2t/state",
            "-e", "M2T_DB_HOST=m2t-database", "-e", "M2T_DB_NAME=" + functional["database"],
            "-e", "M2T_DB_USER=" + functional["account"], image,
        )
        clients.append((runner, functional["digest"]))

        def ready():
            shared.docker("exec", runner, "bash", "-c",
                          "mkdir -p /m2t/state; cd /m2t/state; printf 'READY\\n' >phase; "
                          "echo fixture >inputs; echo fixture >baseline.sql; sha256sum baseline.sql >baseline.sha256; "
                          "printf '%064d\\n' 0 >search.sha256")

        ready()
        call("SELECT 1", 3)
        assert shared.docker("exec", runner, "cat", "/m2t/state/phase") == "DIRTY"
        ready()
        call("UPDATE probe SET value=4; NOT_SQL sentinel-secret", 3, status=1)
        assert shared.docker("exec", runner, "cat", "/m2t/state/phase") == "DIRTY"
        ready()
        call("SELECT 1", 3)
        call("SELECT 1", 3, status=78)
        # Reset fixture READY, interrupt only our new CLI process group.
        ready()
        command = [str(ROOT / "bin/m2t"), "--worktree", str(root), "db:sql",
                   "--scope", "graphql", "--sandbox-id", "job"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, env=env, text=True, start_new_session=True)
        process.stdin.write("SELECT SLEEP(30);")
        process.stdin.close()
        for _ in range(200):
            if diagnostics.state_file(runner, "phase", 128).strip() == "DIRTY":
                break
            time.sleep(.05)
        else:
            raise AssertionError("GraphQL never invalidated READY; CLI status " + str(process.poll()))
        os.killpg(process.pid, signal.SIGTERM)
        assert process.wait(timeout=30) != 0
        assert shared.docker("exec", runner, "cat", "/m2t/state/phase") == "DIRTY"
        checks.append("graphql-ready-invalidated-success-failure-interruption")
        shared.docker("stop", infra["container"])
        call("SELECT 1", status=78)
        assert json.loads(shared.docker("inspect", infra["container"]))[0]["State"]["Status"] == "exited"
        checks.append("stopped-service-not-started")
        # Native SQL fragments and root/ownership values never persist in state.
        assert not any(b"sentinel-secret" in p.read_bytes() for p in state.rglob("*") if p.is_file())
        success = True
        print(json.dumps({"result": "PASS", "checks": checks, "database_image": infra["configuration"]["image"]}))
    finally:
        print("private SQL fixture: " + str(fixture), file=sys.stderr)
        if success:
            for container, owner in clients:
                found = json.loads(shared.docker("inspect", container))[0]
                assert found["Config"]["Labels"]["m2t.environment"] == owner
                shared.docker("rm", "-f", container)
            shared.docker("volume", "rm", state_volume)
            resources = shared.verify_resources(infra)
            for container in resources["container"]:
                shared.docker("rm", "-f", container)
            for network in resources["network"]:
                shared.docker("network", "rm", network)
            for volume in resources["volume"]:
                shared.docker("volume", "rm", volume)


if __name__ == "__main__":
    main()
