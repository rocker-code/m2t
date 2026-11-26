#!/usr/bin/env python3
"""Issue-45 opt-in review proof using retained resources, never a new stack.

No consumer edits or destructive teardown. Negative lifecycle calls must refuse
before any mutation. Positive tests reuse one existing application scope at a
time. Runtime recreation is covered separately by magento-continuation.py.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import database_provision as db
import database_sql as sql
import environment
import integration_operation
import runtime_environment
import shared_database as shared


def main():
    manifest_path = Path(os.environ["M2T_MAGENTO_FIXTURE"]).resolve(strict=True)
    base = manifest_path.parent
    manifest = json.loads(manifest_path.read_text())
    assert base.parent == Path("/tmp/opencode") and base.name.startswith("m2t-issue45-magento-")
    assert manifest["run_id"] == "wf-20261125T031400Z-033e2c3d"
    root = Path(manifest["root"]).resolve(strict=True)
    replacement = manifest.get("fixture_kind") == "terminal-replacement-v1"
    assert root == base / ("project-terminal-fix" if replacement else "project-hygiene-fix")
    job = "terminal-fix" if replacement else "hygiene-fix"
    image = manifest["image"]
    state = base / "state/m2t"
    infra = shared.existing(state, require_running=False)
    owned = shared.verify_resources(infra)
    database = json.loads(shared.docker("inspect", owned["container"][0]))[0]["Id"]
    env = dict(os.environ, XDG_STATE_HOME=str(state.parent), TMPDIR=str(base / "scratch"),
               M2T_RUNNER_IMAGE=image)
    scopes = [environment.identity(root, scope, job, "src")
              for scope, job in (("integration", ""), ("graphql", job))]
    containers = {}
    for expected in scopes:
        db.checked_record(state / "environments-v2" / expected["name"] / "ownership.json", expected)
        runtime_environment.verify(expected)
        for identifier in shared.docker("ps", "-aq", "--no-trunc", "--filter",
                                       "label=m2t.environment=" + expected["digest"]).splitlines():
            found = json.loads(shared.docker("inspect", identifier))[0]
            assert found["Image"] == image or found["Config"]["Labels"]["com.docker.compose.service"] in (
                "search", "amqp", "valkey")
            containers[identifier] = expected
    # Exact current fixture PHP generations only, not old worktrees/generations.
    php = {}
    for expected in (environment.identity(root, scope, "", "src") for scope in ("tool", "unit")):
        path = state / "environments-v2" / expected["name"]
        db.checked_record(path / "ownership.json", expected)
        for receipt in path.glob("php-runtimes/*.json"):
            if receipt.name.endswith(".invocation.json"):
                continue
            record = json.loads(db.read_private(receipt))
            found = json.loads(shared.docker("inspect", record["container_id"]))[0]
            assert found["Image"] == image and found["Config"]["Labels"]["m2t.ownership"] == record["token"]
            php[found["Id"]] = record
    allowed = {*containers, *php, database}
    checks = []
    rows = []
    invocations = set()
    children = []
    order = os.environ.get("M2T_BOUNDED_POSITIVES_FIRST", "0")
    assert order in ("0", "1"), "invalid proving order"
    ram_policy = os.environ.get("M2T_BOUNDED_RAM_POLICY", "guarded")
    assert ram_policy in ("guarded", "operator-override-serial"), "invalid operator RAM policy"

    def budget():
        active = set(shared.docker("ps", "-q", "--no-trunc").splitlines())
        # Dedicated host preflight: foreign activity is never a stop target.
        assert active <= allowed | invocations, "unplanned/foreign active resources; pause rather than expand"
        assert len(active) <= 7, "reserve three slots below the ten-container helper cap"
        mem = {line.split(":")[0]: int(line.split()[1])
               for line in Path("/proc/meminfo").read_text().splitlines()}
        if ram_policy == "guarded":
            assert mem["MemAvailable"] >= 2 * 1024 * 1024, (
                "insufficient RAM; preserve state and stop own idle scope",
                {"available_kib": mem["MemAvailable"], "swap_used_kib": mem["SwapTotal"] - mem["SwapFree"],
                 "running": len(active)},
            )
        return len(active), mem["MemAvailable"]

    def inspect(identifier):
        found = json.loads(shared.docker("inspect", identifier))[0]
        assert found["Id"] == identifier
        if identifier in containers:
            expected = containers[identifier]
            assert found["Config"]["Labels"]["m2t.environment"] == expected["digest"]
            assert found["Config"]["Labels"]["m2t.worktree"] == str(root)
        elif identifier in php:
            assert found["Config"]["Labels"]["m2t.ownership"] == php[identifier]["token"]
        else:
            assert identifier == database and found["Config"]["Labels"]["m2t.infrastructure"] == infra["namespace"]
        return found

    def phase(label, application=False):
        count, available = budget()
        mem = {line.split(":")[0]: int(line.split()[1])
               for line in Path("/proc/meminfo").read_text().splitlines()}
        active = shared.docker("ps", "-q", "--no-trunc").splitlines()
        stats = shared.docker("stats", "--no-stream", "--format",
                              "{{.ID}} {{.CPUPerc}} {{.MemUsage}}", *active) if active else ""
        print(json.dumps({"phase": label, "running": count, "available_kib": available,
                          "swap_used_kib": mem["SwapTotal"] - mem["SwapFree"],
                          "ram_policy": ram_policy,
                          "docker_stats": stats}), flush=True)
        if application and ram_policy == "guarded":
            # Existing scopes have 512-MiB search heaps plus native/search,
            # queue and test-process memory. Do not start them against a bare
            # two-GiB floor and discover pressure only after executing tests.
            reserve = 1024 * 1024
            assert available >= 2 * 1024 * 1024 + reserve, (
                "insufficient RAM for application startup while retaining two-GiB floor",
                {"available_kib": available, "startup_reserve_kib": reserve,
                 "swap_used_kib": mem["SwapTotal"] - mem["SwapFree"], "running": count},
            )

    def stop():
        for identifier in sorted(allowed - {database}):
            found = inspect(identifier)
            if not found["State"]["Running"]:
                continue
            service = found["Config"].get("Labels", {}).get("com.docker.compose.service")
            if identifier in containers and service == "runner":
                # Reuse actual immutable-runtime/all-process admission, not a
                # process-name heuristic after an attributed child has ended.
                try:
                    quiet = runtime_environment.assert_quiet(containers[identifier])
                except BlockingIOError:
                    print(json.dumps({"cleanup": "busy-preserved; one deferred strict probe",
                                      "container": identifier,
                                      "processes": shared.docker("top", identifier, "-eo", "pid,ppid,stat,comm")}),
                          flush=True)
                    time.sleep(.25)
                    quiet = runtime_environment.assert_quiet(containers[identifier])
                assert quiet == identifier
            elif identifier in php:
                command = ["docker", "exec", "-u", "root", identifier, "php", "-r", integration_operation.QUIET]
                probe = subprocess.run(command, capture_output=True, check=False, timeout=10)
                if probe.returncode == 73:
                    print(json.dumps({"cleanup": "busy-preserved; one deferred strict probe",
                                      "container": identifier,
                                      "processes": shared.docker("top", identifier, "-eo", "pid,ppid,stat,comm")}),
                          flush=True)
                    time.sleep(.25)
                    probe = subprocess.run(command, capture_output=True, check=False, timeout=10)
                assert probe.returncode == 0, ("PHP runtime not quiet", identifier,
                                              shared.docker("top", identifier, "-eo", "pid,ppid,stat,comm"))
            else:
                processes = shared.docker("top", identifier, "-eo", "pid,ppid,stat,comm")
                names = [line.split(None, 3)[3] for line in processes.splitlines()[1:]]
                assert not any(name in ("php", "phpunit", "composer", "rsync", "bash") for name in names), processes
            shared.docker("stop", "--time", "15", identifier)

    def start(identifier):
        budget()
        if not inspect(identifier)["State"]["Running"]:
            shared.docker("start", identifier)
        budget()

    def call(arguments, wanted=0, label=None, extra_env=None):
        budget()
        logs = state / ("runs" if arguments[0] in ("test", "graphql") else "executions")
        before = set(logs.glob("*/output.log"))
        started = time.monotonic()
        result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(root), *arguments],
                                env={**env, **(extra_env or {})}, capture_output=True, text=True,
                                check=False, timeout=600 if wanted == 0 else 20)
        assert result.returncode == wanted, (arguments[0], result.returncode, result.stderr)
        budget()
        if label:
            added = set(logs.glob("*/output.log")) - before
            assert len(added) == 1
            log = added.pop()
            text = log.read_text()
            assert "dependencies: prepared installed revision " not in text
            assert "dependencies: reused installed revision " in text
            if arguments[0] == "test":
                assert "OK (3 tests" in text and "published after host ownership attestation" in text
            elif arguments[0] == "graphql":
                assert "OK (1 test, 6 assertions)" in text
                assert all(value in text for value in ("setup reused:", "DI reused:", "indexes reused:"))
                assert "baseline cold:" not in text and "setup:upgrade" not in text
            elif arguments[0] == "unit":
                assert "OK (10 tests, 120 assertions)" in text
            rows.append({"label": label, "execution": log.parent.name, "exit": 0,
                          "wall_seconds": round(time.monotonic() - started, 3), "installs": 0})
            print(json.dumps(rows[-1]), flush=True)
        return result

    def proved(check):
        checks.append(check)
        print(json.dumps({"check": check, "result": "PASS"}), flush=True)

    def state_snapshot():
        return {str(p.relative_to(state)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (state / "environments-v2").rglob("*") if p.is_file()}

    def application_positives():
        # Same proving set in either order; never substitute a partial phase
        # result for the complete matrix or omit the remaining negatives.
        for expected, args in (
            (scopes[0], ["test", "app/code/Rancho/ClubGraphQl/Test/Integration/GraphQl/GraphQlAuthenticationTest.php"]),
            (scopes[1], ["graphql", "--adapter", "rancho", "--sandbox-id", job, "--",
                        "dev/tests/api-functional/testsuite/Magento/GraphQl/Quote/Guest/CreateEmptyCartTest.php",
                        "--filter", "::testCreateEmptyCart$"]),
        ):
            phase(expected["identity"]["scope"] + "-warm", application=True)
            call(args, label=expected["identity"]["scope"] + "-warm")
            stop()
            phase(expected["identity"]["scope"] + "-stop-start", application=True)
            call(args, label=expected["identity"]["scope"] + "-stop-start")
            stop()

    before_source = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1"])
    try:
        stop()
        if order == "1":
            application_positives()
        # Prove the remaining negatives before any tool or heavy scope startup.
        phase("SQL interruption and session admission")
        start(database)
        for _ in range(120):
            if inspect(database)["State"].get("Health", {}).get("Status") == "healthy":
                break
            time.sleep(.5)
        else:
            raise AssertionError("retained database did not become healthy")
        admin = db.Admin(infra)
        selected = scopes[0]
        path = state / "environments-v2" / selected["name"]
        other_count = admin.query("SELECT COUNT(*) FROM " + db.identifier(scopes[1]["database"]) + ".setup_module;")
        process = subprocess.Popen([str(ROOT / "bin/m2t"), "--worktree", str(root), "db:sql"],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   text=True, env=env, start_new_session=True)
        children.append(process)
        process.stdin.write("SELECT SLEEP(20);")
        process.stdin.close()
        for _ in range(150):
            if admin.query(sql.activity_query(selected)) != "0":
                break
            if process.poll() is not None:
                raise AssertionError("scoped SQL exited before interruption")
            time.sleep(.1)
        else:
            raise AssertionError("scoped SQL session never started")
        client = shared.docker("ps", "-q", "--no-trunc", "--filter", "label=m2t.kind=database-sql-client",
                               "--filter", "label=m2t.environment=" + selected["digest"])
        found = json.loads(shared.docker("inspect", client))[0]
        token = found["Config"]["Labels"]["m2t.invocation"]
        receipt = path / "sql-invocations" / (token + ".json")
        record = json.loads(db.read_private(receipt))
        assert record["environment"] == selected and record["state"] == "prepared"
        assert all(found["Config"]["Labels"][key] == value for key, value in sql.client_labels(record).items())
        assert db.read_private(receipt.with_suffix(".cid")).strip() == client
        invocations.add(client)
        os.killpg(process.pid, signal.SIGKILL)
        assert process.wait(timeout=10) != 0 and admin.query(sql.activity_query(selected)) != "0"
        before = state_snapshot()
        # These destructive-interface negatives must refuse, never delete.
        call(["test", "--no-wait", "--", "Test.php"], wanted=73)
        call(["down", "--yes"], wanted=73)
        assert state_snapshot() == before
        assert admin.query("SELECT COUNT(*) FROM " + db.identifier(scopes[1]["database"]) + ".setup_module;") == other_count
        for _ in range(250):
            if admin.query(sql.activity_query(selected)) == "0":
                break
            time.sleep(.1)
        else:
            raise AssertionError("own SQL did not finish naturally")
        sql.assert_clients_quiet(path, selected)
        invocations.discard(client)
        assert json.loads(db.read_private(receipt))["state"] == "prepared"
        proved("SIGKILL-exact-receipt-and-session-preserves-all-selected-resources")
        # Deliberately omit environment/client labels: only server-side session
        # admission can identify this separately attributed fixture connection.
        with tempfile.TemporaryDirectory(prefix="bounded-sql-", dir=base) as scratch:
            config = Path(scratch) / "client.cnf"
            host = json.loads(db.read_private(path / "database.json"))
            config.write_text("[client]\nuser=" + selected["account"] + "\npassword=" + host["password"]
                              + "\nhost=db\nprotocol=tcp\n")
            config.chmod(0o600)
            cidfile = Path(scratch) / "client.cid"
            external = subprocess.Popen(
                ["docker", "run", "--rm", "--cidfile", str(cidfile),
                 "--label", "m2t.kind=issue45-bounded-session-probe",
                 "--label", "m2t.invocation=" + Path(scratch).name,
                 "--network", infra["name"] + "-network", "--log-driver", "none",
                 "--mount", f"type=bind,src={config},dst=/run/client.cnf,readonly",
                 "--entrypoint", "mariadb", infra["configuration"]["image"],
                 "--defaults-extra-file=/run/client.cnf", "--skip-ssl", selected["database"],
                 "--execute", "SELECT SLEEP(30);"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, umask=0o077)
            children.append(external)
            for _ in range(100):
                if admin.query(sql.activity_query(selected)) != "0" and cidfile.exists():
                    break
                if external.poll() is not None:
                    raise AssertionError("unlabeled scoped session did not start")
                time.sleep(.1)
            else:
                raise AssertionError("unlabeled scoped session unavailable")
            invocations.add(db.read_private(cidfile).strip())
            before = state_snapshot()
            call(["test", "--no-wait", "--", "Test.php"], wanted=73)
            call(["down", "--yes"], wanted=73)
            assert state_snapshot() == before
            assert external.wait(timeout=45) == 0
            invocations.clear()
        proved("unlabeled-scoped-session-refuses-preparation-and-all-selected-teardown")
        # Only the existing GraphQL runner is needed for the detached negative.
        functional = scopes[1]
        phase("detached GraphQL admission")
        runner = next(cid for cid, expected in containers.items() if expected == functional
                      and inspect(cid)["Config"]["Labels"]["com.docker.compose.service"] == "runner")
        start(runner)
        integration_operation.selected_runtime(functional, image)
        shared.docker("exec", runner, "test", "!", "-e", "/m2t/out/run.sid")
        selected_file = "/app/src/dev/tests/api-functional/testsuite/Magento/GraphQl/Quote/Guest/CreateEmptyCartTest.php"
        before_file = shared.docker("exec", runner, "sha256sum", selected_file, "/app/src/composer.lock")
        detached = subprocess.Popen(["docker", "exec", runner, "setsid", "--wait", "php", "-r",
                                     'echo "READY\\n"; fflush(STDOUT); sleep(15);'],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        children.append(detached)
        assert detached.stdout.readline().strip() == "READY"
        for requested_image in (image, os.environ["M2T_REPLACEMENT_TEST_IMAGE"]):
            call(["graphql", "--adapter", "rancho", "--sandbox-id", job, "--", "Test.php"],
                 wanted=73, extra_env={"M2T_RUNNER_IMAGE": requested_image})
            assert shared.docker("exec", runner, "sha256sum", selected_file, "/app/src/composer.lock") == before_file
            assert inspect(runner)["State"]["Running"]
        detached.communicate(timeout=25)
        assert detached.returncode == 0
        proved("detached-GraphQL-refuses-current-and-replacement-image-before-refresh")
        stop()
        # No app service runs for tools/unit. Dependencies remain installed.
        # The DB is unnecessary here; stop it before the service-free proofs.
        if inspect(database)["State"]["Running"]:
            shared.docker("stop", "--time", "15", database)
        for label, args in (
            ("phpcs", ["exec", "--composer-dir", "src", "--", "vendor/bin/phpcs", "--standard=Magento2",
                       "--extensions=php,phtml", "app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"]),
            ("grumphp", ["exec", "--composer-dir", "src", "--git", "--", "vendor/bin/grumphp",
                         "run", "--tasks=composer", "--no-interaction"]),
            ("unit", ["unit", "app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"]),
        ):
            phase(label)
            call(args, label=label)
            stop()
        # Required positive tests, serialized by scope. No recreation/deletion.
        if order == "0":
            application_positives()
        assert before_source == subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1"])
        print(json.dumps({"result": "PASS", "checks": checks, "rows": rows, "image": image,
                          "order": "application-positives-first" if order == "1" else "negatives-first",
                          "ram_policy": ram_policy,
                          "source_revision": manifest["source_revision"],
                          "runtime_recreation": "separate existing continuation proof; not repeated by bounded run"}))
    finally:
        # No destructive cleanup. Unexpected processes deliberately refuse stop.
        for child in children:
            if child.poll() is None:
                child.wait(timeout=40)
        stop()
        if inspect(database)["State"]["Running"]:
            shared.docker("stop", "--time", "15", database)
        print(json.dumps({"resources_after": budget(), "fixture": str(manifest_path)}), file=sys.stderr)


if __name__ == "__main__":
    main()
