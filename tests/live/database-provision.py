#!/usr/bin/env python3
"""Owned-fixture crash recovery and least-privilege checks, no consumer state."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_provision as provisioning  # noqa: E402
import environment  # noqa: E402
import shared_database as shared  # noqa: E402
import runtime_environment  # noqa: E402
import database_lifecycle as lifecycle  # noqa: E402


class Interrupted(Exception):
    pass


def interrupted(operation):
    try:
        operation()
    except Interrupted:
        return
    raise AssertionError("requested interruption boundary was not reached")


def refused(operation):
    try:
        operation()
    except (ValueError, RuntimeError, FileNotFoundError):
        return
    raise AssertionError("unsafe operation accepted")


def main():
    state = Path(tempfile.mkdtemp(prefix="m2t-provision-test-", dir="/tmp/opencode"))
    request = os.environ.get("M2T_DB_IMAGE", "mariadb:11.4")
    image = shared.resolve_image(request)
    record = shared.expected_record(state, shared.docker("info", "--format", "{{.ID}}"), image)
    failed = True
    checks = []
    try:
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = provisioning.Admin(infra)

        def selection(index, scope="integration", job=""):
            root = state / ("project-" + str(index))
            root.mkdir(exist_ok=True)
            (root / "composer.json").write_text("{}")
            expected = environment.identity(root, scope, job)
            path = environment.ensure(state, expected)
            return expected, path

        # Every durable boundary is interrupted, including gaps after atomic DDL
        # but before its receipt. No special test bypass exists in the CLI.
        for stage in ("host-intent", "server-intent", "database-created",
                      "account-created", "granted", "server-ready", "host-ready"):
            expected, path = selection(stage)

            def interrupt(current):
                if current == stage:
                    raise Interrupted()

            interrupted(lambda: provisioning.provision(state, expected, infra, interrupt))
            pending = json.loads(provisioning.read_private(path / "database.json"))
            result = provisioning.provision(state, expected, infra)
            assert result["state"] == "ready"
            ready = json.loads(provisioning.read_private(path / "database.json"))
            assert pending["token"] == ready["token"]
            assert pending["password"] == ready["password"]
            assert provisioning.provision(state, expected, infra) == result
            checks.append("recover-" + stage)

        expected, path = selection("foreign-database")
        admin.query("CREATE DATABASE " + provisioning.identifier(expected["database"]) + ";")
        refused(lambda: provisioning.provision(state, expected, infra))
        assert not (path / "database.json").exists(), "foreign database wrote host intent"
        checks.append("foreign-database-refused")

        expected, path = selection("foreign-account")
        admin.query("CREATE USER " + provisioning.literal(expected["account"]) + "@'%' IDENTIFIED BY 'fixture-only';")
        refused(lambda: provisioning.provision(state, expected, infra))
        assert not (path / "database.json").exists(), "foreign account wrote host intent"
        checks.append("foreign-account-refused")

        # A server intent alone is not sufficient: foreign resources inserted
        # after interruption have to match intrinsic DDL ownership evidence.
        for resource in ("database", "account"):
            expected, path = selection("foreign-after-intent-" + resource)
            def stop_after_intent(stage):
                if stage == "server-intent":
                    raise Interrupted()
            interrupted(lambda: provisioning.provision(state, expected, infra, stop_after_intent))
            if resource == "database":
                admin.query("CREATE DATABASE " + provisioning.identifier(expected["database"]) + " COMMENT 'foreign';")
            else:
                admin.query("CREATE USER " + provisioning.literal(expected["account"]) + "@'%' IDENTIFIED BY 'foreign';")
            refused(lambda: provisioning.provision(state, expected, infra))
            checks.append("foreign-after-intent-" + resource)

        owners = [selection("one"), selection("two"), selection("one", "graphql"),
                  selection("two", "graphql"), selection("one", "graphql", "job")]
        for expected, path in owners:
            provisioning.provision(state, expected, infra)
            admin.query("CREATE TABLE " + provisioning.identifier(expected["database"]) + ".sentinel (value INT);")
            admin.query("INSERT INTO " + provisioning.identifier(expected["database"]) + ".sentinel VALUES (42);")

        # Connect as actual scoped users through separate ephemeral clients.
        for expected, path in owners:
            host = json.loads(provisioning.read_private(path / "database.json"))
            with tempfile.TemporaryDirectory(prefix=".runtime-", dir=state) as scratch:
                config = Path(scratch) / "client.cnf"
                config.write_text("[client]\nuser=" + expected["account"] + "\npassword=" + host["password"] + "\nhost=db\n")
                config.chmod(0o600)

                def runtime_query(sql):
                    return subprocess.run(
                        ["docker", "run", "--rm", "-i", "--log-driver", "none",
                         "--network", infra["name"] + "-network",
                         "--mount", f"type=bind,src={config},dst=/run/client.cnf,readonly",
                         "--entrypoint", "mariadb", image,
                         "--defaults-extra-file=/run/client.cnf", "--batch", "--skip-column-names"],
                        input=sql, text=True, capture_output=True, check=False,
                    )

                own = runtime_query("SELECT value FROM " + provisioning.identifier(expected["database"]) + ".sentinel;")
                assert own.returncode == 0 and own.stdout.strip() == "42"
                for other, _ in owners:
                    if other == expected:
                        continue
                    result = runtime_query("SELECT value FROM " + provisioning.identifier(other["database"]) + ".sentinel;")
                    assert result.returncode != 0, "cross-database access succeeded"
                assert runtime_query(f"SELECT * FROM {provisioning.TABLE};").returncode != 0
                # Replace an underscore by a character matched by an unsafe
                # wildcard grant. The actual grant must deny that neighbor.
                neighbor = expected["database"].replace("m2t_", "m2tx", 1)
                admin.query("CREATE DATABASE " + provisioning.identifier(neighbor) + ";")
                assert runtime_query("USE " + provisioning.identifier(neighbor) + ";").returncode != 0
                admin.query("DROP DATABASE " + provisioning.identifier(neighbor) + ";")
        checks.extend(("own-access", "cross-worktree-denial", "cross-scope-job-denial",
                       "wildcard-neighbor-denial", "catalog-denial"))
        passwords = [json.loads(provisioning.read_private(path / "database.json"))["password"]
                     for _, path in owners]
        assert len(set(passwords)) == len(owners), "scope/job credentials are shared"
        assert all(len(expected["database"]) <= 64 and len(expected["account"]) <= 32
                   for expected, _ in owners)
        checks.extend(("distinct-random-credentials", "bounded-names"))

        for expected, path in owners[:4]:
            scope = expected["identity"]["scope"]
            runner_image = shared.resolve_image(os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:dev"))
            vendor = infra["name"] + "-fixture-vendor"
            existing = shared.docker("volume", "ls", "--format", "{{.Name}}").splitlines()
            if vendor not in existing:
                shared.docker("volume", "create", "--label", "m2t.fixture=" + record["namespace"], vendor)
            vendor_info = json.loads(shared.docker("volume", "inspect", vendor))[0]
            assert vendor_info["Labels"].get("m2t.fixture") == record["namespace"]
            env = dict(os.environ)
            env.update({
                "M2T_INSTANCE": expected["name"], "M2T_WORKTREE": expected["identity"]["worktree"],
                "M2T_ENVIRONMENT_DIGEST": expected["digest"], "M2T_RUNNER_IMAGE": runner_image,
                "M2T_MINIMUM_IMAGE": "m2t-opensearch:fixture-unused", "M2T_MINIMUM_HEAP": "128m",
                "M2T_RUNNER_IMAGE_ID": runner_image, "M2T_VENDOR_KEY": "1" * 64,
                "M2T_VENDOR_VOLUME": vendor, "M2T_DB_ENV_FILE": str(path / "database.env"),
                "M2T_SHARED_DB_NETWORK": infra["name"] + "-network",
            })
            template = SCRIPTS / ("compose/instance.yaml" if scope == "integration" else "compose/graphql.yaml")
            override = state / "runner-override.json"
            override.write_text(json.dumps({"services": {"runner": {"volumes": [
                {"type": "bind", "source": str(ROOT / "runner/bin"),
                 "target": "/m2t/bin", "read_only": True},
            ]}}}))
            compose = ["docker", "compose", "-p", expected["name"], "-f", str(template), "-f", str(override)]

            def compose_run(*args):
                result = subprocess.run([*compose, *args], env=env, capture_output=True, text=True, check=False)
                if result.returncode:
                    raise RuntimeError("owned runtime Compose fixture failed")
                return result.stdout

            runtime_environment.verify(expected)
            rendered = json.loads(compose_run("config", "--format", "json"))
            assert "db" not in rendered["services"], "scope starts a private MariaDB"
            scoped_env = rendered["services"]["runner"]["environment"]
            assert scoped_env["M2T_DB_NAME"] == expected["database"]
            assert scoped_env["M2T_DB_USER"] == expected["account"]
            assert len(scoped_env["M2T_DB_ID"]) == 64
            assert "M2T_DB_ROOT_PASSWORD" not in scoped_env
            assert not any(service.get("ports") for service in rendered["services"].values())
            try:
                compose_run("up", "-d", "--no-deps", "--wait", "runner")
                runtime_environment.verify(expected)
                compose_run("exec", "-T", "runner", "m2t-provision-db")
                compose_run("exec", "-T", "runner", "m2t-clear-database")
                assert admin.query("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA="
                                   + provisioning.literal(expected["database"]) + ";") == "0"
                assert provisioning.provision(state, expected, infra)["state"] == "ready"
                admin.query("CREATE TABLE " + provisioning.identifier(expected["database"]) + ".sentinel (value INT);")
                admin.query("INSERT INTO " + provisioning.identifier(expected["database"]) + ".sentinel VALUES (42);")
                inspected = json.loads(shared.docker("inspect", compose_run("ps", "-q", "runner").strip()))[0]
                assert not any("ROOT_PASSWORD" in item for item in inspected["Config"]["Env"])
                # Receipt storage/identity proof only: the sentinel is not a
                # Magento installation and this never claims real test success.
                compose_run("exec", "-T", "runner", "bash", "-c",
                            "mkdir -p /m2t/state/phases-v2; chmod 700 /m2t/state/phases-v2")
                schema = compose_run("exec", "-T", "runner", "bash", "-c",
                                     "source /m2t/bin/m2t-phase-lib.sh; m2t_phase_schema").strip()
                phase_args = ["/m2t/state/phases-v2", "setup", "2" * 64, "1" * 64,
                              scoped_env["M2T_DB_ID"], schema]
                compose_run("exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                            "publish", *phase_args)
                first_runtime = compose_run("ps", "-q", "runner").strip()
                compose_run("stop", "runner")
                compose_run("up", "-d", "--no-deps", "--wait", "runner")
                compose_run("exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                            "matches", *phase_args)
                runtime_environment.verify(expected)
                compose_run("rm", "--stop", "-f", "runner")
                compose_run("up", "-d", "--no-deps", "--wait", "runner")
                assert compose_run("ps", "-q", "runner").strip() != first_runtime
                compose_run("exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                            "matches", *phase_args)
                assert compose_run("exec", "-T", "runner", "bash", "-c",
                                   "source /m2t/bin/m2t-phase-lib.sh; m2t_phase_schema").strip() == schema
                admin.query("CREATE TABLE " + provisioning.identifier(expected["database"])
                            + ".patch_list (patch_name VARCHAR(255) PRIMARY KEY);")
                admin.query("INSERT INTO " + provisioning.identifier(expected["database"])
                            + ".patch_list VALUES (" + provisioning.literal("M2tFixture\\Applied") + ");")
                before_patches = {"scope": scope, "patches": {"M2tFixture\\Applied": "a" * 64}}
                changed_patches = {"scope": scope, "patches": {"M2tFixture\\Applied": "b" * 64}}
                new_patches = {"scope": scope, "patches": {
                    "M2tFixture\\Applied": "a" * 64, "M2tFixture\\New": "c" * 64,
                }}
                for kind, value in (("before", before_patches), ("changed", changed_patches), ("new", new_patches)):
                    compose_run("exec", "-T", "runner", "php", "-r",
                                'file_put_contents($argv[1],$argv[2]);chmod($argv[1],0600);',
                                "/m2t/etc/fixture-patches-" + kind + ".json", json.dumps(value))
                phase_args[-1] = compose_run("exec", "-T", "runner", "bash", "-c",
                                            "source /m2t/bin/m2t-phase-lib.sh; m2t_phase_schema").strip()
                compose_run("exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                            "publish", *phase_args, "/m2t/etc/fixture-patches-before.json")
                changed = subprocess.run(
                    [*compose, "exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                     "patch-check", "/m2t/state/phases-v2", "/m2t/etc/fixture-patches-changed.json"],
                    env=env, capture_output=True, text=True, check=False,
                )
                assert changed.returncode == 78 and "reset --scope " + scope in changed.stderr
                assert not changed.stdout and scoped_env["M2T_DB_PASSWORD"] not in changed.stderr
                compose_run("exec", "-T", "runner", "php", "/m2t/bin/m2t-phase-state.php",
                            "patch-check", "/m2t/state/phases-v2", "/m2t/etc/fixture-patches-new.json")
            finally:
                runtime_environment.verify(expected)
                compose_run("down", "--volumes")
        shared.docker("volume", "rm", vendor)
        checks.extend(("two-worktree-two-scope-compose", "scoped-runtime-connectivity",
                       "runtime-no-admin-secret", "content-reset-preserves-ownership",
                       "phase-receipt-survives-runtime-stop-start-recreation",
                       "scoped-applied-patch-change-refused-new-patch-accepted"))

        # A container identity is not the durable database identity.
        identities = {
            expected["digest"]: next(line for line in (path / "database.env").read_text().splitlines()
                                     if line.startswith("M2T_DB_ID="))
            for expected, path in owners
        }
        shared.docker("stop", infra["container"])
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = provisioning.Admin(infra)
        for expected, path in owners:
            assert admin.query("SELECT value FROM " + provisioning.identifier(expected["database"]) + ".sentinel;") == "42"
        checks.append("stop-start-retains-sentinels")
        old_container = infra["container"]
        shared.docker("rm", "-f", old_container)
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        assert infra["container"] != old_container
        admin = provisioning.Admin(infra)
        for expected, path in owners:
            assert admin.query("SELECT value FROM " + provisioning.identifier(expected["database"]) + ".sentinel;") == "42"
            assert provisioning.provision(state, expected, infra)["state"] == "ready"
            assert identities[expected["digest"]] in (path / "database.env").read_text().splitlines()
        checks.append("container-recreation-retains-sentinels")
        checks.append("phase-database-identity-stable-across-server-recreation")

        # Exact database/account deletion survives every nontransactional gap.
        # No public lifecycle command is used until its own migration is done.
        for stage in ("deletion-intent", "database-removed", "account-removed", "catalog-removed"):
            selected, selected_path = selection("remove-" + stage)
            provisioning.provision(state, selected, infra)
            def interrupt_removal(current):
                if current == stage:
                    raise Interrupted()
            interrupted(lambda: lifecycle.remove(state, selected, infra, interrupt_removal))
            pending = json.loads(provisioning.read_private(selected_path / "database-deletion.json"))
            assert pending["state"] == "pending"
            refused(lambda: provisioning.provision(state, selected, infra))
            assert lifecycle.remove(state, selected, infra)["state"] == "complete"
            assert lifecycle.remove(state, selected, infra)["state"] == "complete"
            assert provisioning.schema_comment(admin, selected["database"]) is None
            assert not provisioning.account_evidence(admin, selected["account"])
            checks.append("retry-exact-removal-" + stage)

        selected, selected_path = selection("remove-unavailable")
        provisioning.provision(state, selected, infra)
        shared.docker("stop", infra["container"])
        refused(lambda: lifecycle.remove(state, selected, infra))
        pending = json.loads(provisioning.read_private(selected_path / "database-deletion.json"))
        assert pending["state"] == "pending"
        assert pending["server_verified"] is False
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = provisioning.Admin(infra)
        assert lifecycle.remove(state, selected, infra)["state"] == "complete"
        checks.append("stopped-server-removal-retains-intent-and-retries")

        selected, selected_path = selection("remove-replaced")
        provisioning.provision(state, selected, infra)
        def interrupt_before_removal(current):
            if current == "deletion-intent":
                raise Interrupted()
        interrupted(lambda: lifecycle.remove(state, selected, infra, interrupt_before_removal))
        # The fixture deliberately replaces only its own database. A pending
        # intent is not permission to delete that new, differently marked owner.
        admin.query("ALTER DATABASE " + provisioning.identifier(selected["database"]) + " COMMENT 'foreign-fixture';")
        refused(lambda: lifecycle.remove(state, selected, infra))
        assert provisioning.schema_comment(admin, selected["database"]) == "foreign-fixture"
        assert provisioning.account_evidence(admin, selected["account"])
        checks.append("removal-preserves-replaced-database-and-account")
        for other, _ in owners:
            assert admin.query("SELECT value FROM " + provisioning.identifier(other["database"]) + ".sentinel;") == "42"
        checks.append("removal-preserves-other-scopes-and-shared-server")

        expected, path = owners[0]
        receipt = path / "database.json"
        original = receipt.read_bytes()
        receipt.unlink()
        refused(lambda: provisioning.provision(state, expected, infra))
        assert not receipt.exists(), "missing host receipt was recreated"
        receipt.write_bytes(original)
        receipt.chmod(0o600)
        admin.query(f"DELETE FROM {provisioning.TABLE} WHERE environment_id=" + provisioning.literal(expected["digest"]) + ";")
        refused(lambda: provisioning.provision(state, expected, infra))
        checks.extend(("missing-host-refused", "missing-catalog-entry-refused"))

        expected, _ = owners[1]
        admin.query("GRANT SELECT ON *.* TO " + provisioning.literal(expected["account"]) + "@'%';")
        refused(lambda: provisioning.provision(state, expected, infra))
        checks.append("unexpected-global-grant-refused")

        # No root secret or administrative config is left in persistent runtime
        # environments. The only persistent container is the database service.
        found = shared.verify_resources(record)
        assert len(found["container"]) == 1
        root_secret = provisioning.read_private(Path(infra["path"]) / "root-password").strip()
        fixture_helpers = shared.docker(
            "ps", "-aq", "--filter", "label=m2t.kind=database-admin-helper",
            "--filter", "name=^/" + record["name"] + "-admin-",
        )
        assert not fixture_helpers, "owned administrative helper survived"
        inspected = json.loads(shared.docker("inspect", infra["container"]))[0]
        assert root_secret not in json.dumps(inspected["Config"]["Env"])
        assert not list(Path(infra["path"]).glob(".admin-*"))
        checks.append("ephemeral-admin-secret-boundary")

        admin.query(f"DROP DATABASE `{provisioning.CATALOG}`;")
        refused(lambda: provisioning.provision(state, owners[1][0], infra))
        checks.append("missing-server-catalog-refused")
        print(json.dumps({"result": "PASS", "image": image, "checks": checks}, sort_keys=True))
        failed = False
    finally:
        # Only these fixture resources, after full ownership verification.
        try:
            found = shared.verify_resources(record)
            for container in found["container"]:
                shared.docker("rm", "-f", container)
            for network in found["network"]:
                shared.docker("network", "rm", network)
            for volume in found["volume"]:
                shared.docker("volume", "rm", volume)
            if not failed:
                shutil.rmtree(state)
        except Exception:
            print("fixture cleanup could not be verified; private test state retained", file=sys.stderr)
            if not failed:
                raise


if __name__ == "__main__":
    main()
