#!/usr/bin/env python3
"""Explicit single replacement fixture for terminal durability, never old recovery."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
import database_operation as operation
import database_provision as db
import environment
import integration_operation as adapter
import shared_database as shared

BASE = Path("/tmp/opencode/m2t-issue45-magento-u3vstrdq")
MANIFEST = BASE / "terminal-fix-fixture.json"
UNIT = "app/code/Rancho/AppLink/Test/Unit/EmailTemplateConfigTest.php"
INTEGRATION = "app/code/Rancho/ClubGraphQl/Test/Integration/GraphQl/GraphQlAuthenticationTest.php"
GRAPHQL = ["graphql", "--adapter", "rancho", "--sandbox-id", "terminal-fix", "--",
           "dev/tests/api-functional/testsuite/Magento/GraphQl/Quote/Guest/CreateEmptyCartTest.php",
           "--filter", "::testCreateEmptyCart$"]


def create(image):
    old = json.loads((BASE / "hygiene-fix-fixture.json").read_text())
    assert old["run_id"] == "wf-20261125T031400Z-033e2c3d"
    root = BASE / "project-terminal-fix"
    assert not root.exists() and not MANIFEST.exists(), "one replacement only; reuse existing manifest"
    old_root = Path(old["root"])
    expected = environment.identity(old_root, "integration", "", "src")
    journal = BASE / "state/m2t/environments-v2" / expected["name"] / "database-operation.json"
    value = json.loads(db.read_private(journal))
    assert value["invocation"] == "run-20261125T195354Z-8cfedd32" and value["state"] == "authorized"
    frozen = hashlib.sha256(journal.read_bytes()).hexdigest()
    for identifier in shared.docker("ps", "-aq", "--filter", "label=m2t.worktree=" + str(old_root)).splitlines():
        assert not json.loads(shared.docker("inspect", identifier))[0]["State"]["Running"]
    data = {**old, "root": str(root), "image": image, "fixture_kind": "terminal-replacement-v1",
            "old_journal_path": str(journal), "old_journal_sha256": frozen,
            "phase": "creating-terminal-replacement"}
    with MANIFEST.open("x") as stream:
        os.chmod(MANIFEST, 0o600)
        json.dump(data, stream)
    root.mkdir(mode=0o755)
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    for command in (
        ["git", "-c", "core.hooksPath=/dev/null", "init", "-q", str(root)],
        ["git", "-C", str(root), "-c", "core.hooksPath=/dev/null", "fetch", "--quiet",
         "--depth=1", "--no-tags", str(old_root), old["source_revision"]],
        ["git", "-C", str(root), "-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach", "FETCH_HEAD"],
        ["git", "-C", str(root), "remote", "add", "origin",
         "https://github.com/rocker-code/rancho-das-figueiras-magento2.git"],
    ):
        subprocess.run(command, env=env, check=True)
    # Carry only the historical ordinary-body test assertion into this new
    # isolated fixture; never modify the original consumer or quarantined clone.
    (root / "src" / UNIT).write_bytes((old_root / "src" / UNIT).read_bytes())
    data["phase"] = "replacement-source-ready"
    MANIFEST.write_text(json.dumps(data, sort_keys=True) + "\n")
    print(json.dumps({"result": "PASS", "created": str(root), "image": image,
                      "old_journal_preserved": True}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("create", "prepare", "prove", "recreate", "stop"))
    parser.add_argument("--image")
    args = parser.parse_args()
    if args.action == "create":
        create(args.image)
        return
    manifest = json.loads(MANIFEST.read_text())
    assert manifest["fixture_kind"] == "terminal-replacement-v1"
    root = Path(manifest["root"])
    assert root == BASE / "project-terminal-fix"
    state = BASE / "state/m2t"
    image = manifest["image"]
    env = dict(os.environ, XDG_STATE_HOME=str(state.parent), TMPDIR=str(BASE / "scratch"),
               M2T_RUNNER_IMAGE=image, PYTHONDONTWRITEBYTECODE="1")
    expected = environment.identity(root, "integration", "", "src")
    path = state / "environments-v2" / expected["name"]
    old_path = Path(manifest["old_journal_path"])
    old_bytes = old_path.read_bytes()
    assert hashlib.sha256(old_bytes).hexdigest() == manifest["old_journal_sha256"]
    old = json.loads(old_bytes)
    assert old["invocation"] == "run-20261125T195354Z-8cfedd32" and old["state"] == "authorized"
    infra = shared.existing(state, require_running=False)
    database = json.loads(shared.docker("inspect", shared.verify_resources(infra)["container"][0]))[0]["Id"]
    rows = []

    def budget():
        active = shared.docker("ps", "-q", "--no-trunc").splitlines()
        assert len(active) <= 7, "reserve three helper slots below absolute cap ten"
        for identifier in active:
            found = json.loads(shared.docker("inspect", identifier))[0]
            labels = found["Config"].get("Labels", {})
            assert labels.get("m2t.worktree") == str(root) or (
                identifier == database and labels.get("m2t.infrastructure") == infra["namespace"])

    def stop():
        for scope, job in (("integration", ""), ("graphql", "terminal-fix"), ("tool", ""), ("unit", "")):
            selected = environment.identity(root, scope, job, "src")
            for identifier in shared.docker("ps", "-q", "--no-trunc", "--filter",
                                           "label=m2t.environment=" + selected["digest"]).splitlines():
                found = json.loads(shared.docker("inspect", identifier))[0]
                assert found["Id"] == identifier and found["Config"]["Labels"]["m2t.worktree"] == str(root)
                if found["Config"]["Labels"].get("com.docker.compose.service") == "runner":
                    adapter.runtime(selected, identifier, image)
                elif scope in ("tool", "unit"):
                    probe = subprocess.run(["docker", "exec", "-u", "root", identifier,
                                            "php", "-r", adapter.QUIET], capture_output=True, timeout=10)
                    assert probe.returncode == 0, "PHP runtime not quiet; preserve"
                shared.docker("stop", "--time", "15", identifier)
        owned = [json.loads(shared.docker("inspect", identifier))[0]["Id"]
                 for identifier in shared.verify_resources(infra)["container"]]
        assert owned == [database]
        if json.loads(shared.docker("inspect", database))[0]["State"]["Running"]:
            shared.docker("stop", "--time", "15", database)
        budget()

    def invoke(arguments, wanted=0, extra=None):
        budget()
        registry = state / ("runs" if arguments[0] in ("test", "graphql") else "executions")
        before = set(registry.glob("*/output.log"))
        start = time.monotonic()
        result = subprocess.run([str(ROOT / "bin/m2t"), "--worktree", str(root), *arguments],
                                env={**env, **(extra or {})}, capture_output=True, text=True, timeout=900)
        added = set(registry.glob("*/output.log")) - before
        assert len(added) == 1
        log = added.pop()
        assert result.returncode == wanted, (arguments[0], result.returncode, str(log))
        row = {"command": arguments[0], "execution": log.parent.name, "status": result.returncode,
               "seconds": round(time.monotonic()-start, 3)}
        rows.append(row)
        print(json.dumps(row), flush=True)
        budget()
        return log

    def locked():
        descriptors = []
        for name, mode in (("v2-admission-" + expected["worktree_id"], fcntl.LOCK_SH),
                           (expected["name"], fcntl.LOCK_EX)):
            fd = os.open(state / "locks" / (name + ".lock"), os.O_RDWR | os.O_NOFOLLOW)
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
            descriptors.append(fd)
        return descriptors

    try:
        if args.action == "prepare":
            for arguments in (
                ["exec", "--composer-dir", "src", "--", "vendor/bin/phpcs", "--standard=Magento2",
                 "--extensions=php,phtml", UNIT],
                ["exec", "--composer-dir", "src", "--git", "--", "vendor/bin/grumphp",
                 "run", "--tasks=composer", "--no-interaction"],
                ["unit", UNIT], ["test", INTEGRATION], GRAPHQL,
            ):
                log = invoke(arguments)
                text = log.read_text()
                if arguments[0] == "unit": assert "OK (10 tests, 120 assertions)" in text
                if arguments[0] == "test":
                    assert "OK (3 tests" in text and "published after host ownership attestation" in text
                if arguments[0] == "graphql": assert "OK (1 test, 6 assertions)" in text
                stop()
            manifest["phase"] = "replacement-prepared"
            MANIFEST.write_text(json.dumps(manifest, sort_keys=True) + "\n")
        elif args.action == "recreate":
            # Only a terminal successful replacement runtime may be recreated.
            # Pending/unknown authorization is deliberately not a deletion grant.
            host = json.loads(db.read_private(path / "database-operation.json"))
            assert host["state"] == "published" and host["status"] == 0
            descriptors = locked()
            try:
                container = adapter.selected_runtime(expected, image, allow_missing=True)
                found = json.loads(shared.docker("inspect", container))[0]
                mounts = {(item["Destination"], item.get("Name")) for item in found["Mounts"]
                          if item["Type"] == "volume"}
                if found["State"]["Running"]:
                    adapter.runtime(expected, container, image)
                    shared.docker("stop", container)
                shared.docker("rm", container)  # no force, no -v, never another scope
            finally:
                for fd in reversed(descriptors): os.close(fd)
            log = invoke(["test", INTEGRATION])
            text = log.read_text()
            assert "integration installation reused:" in text
            assert "dependencies: prepared installed revision " not in text
            assert "dependencies: reused installed revision " in text and "OK (3 tests" in text
            replacement = adapter.selected_runtime(expected, image)
            assert replacement != container
            found = json.loads(shared.docker("inspect", replacement))[0]
            assert mounts == {(item["Destination"], item.get("Name")) for item in found["Mounts"]
                              if item["Type"] == "volume"}
            print(json.dumps({"check": "replacement-runtime-recreation-same-owned-volumes-no-reinstall",
                              "result": "PASS", "previous_runtime": container,
                              "runtime": replacement}), flush=True)
        elif args.action == "prove":
            # Fail ONLY host quiescence immediately after the actual runner
            # returns. The durable terminal exists, but no admin attestation ran.
            shim = BASE / "terminal-docker-shim"
            shim.mkdir(mode=0o700, exist_ok=True)
            marker = shim / "completed"
            assert not marker.exists()
            executable = shim / "docker"
            executable.write_text("""#!/usr/bin/env python3
import os,subprocess,sys
from pathlib import Path
a=sys.argv[1:]; mark=Path(os.environ["M2T_TERMINAL_SHIM_MARKER"])
if mark.exists() and a and a[0]=="exec" and "-r" in a:
    mark.unlink(); sys.exit(73)
p=subprocess.run(["/usr/bin/docker",*a])
if "m2t-run" in a: mark.write_text("runner returned")
sys.exit(p.returncode)
""")
            executable.chmod(0o700)
            log = invoke(["test", INTEGRATION], 73,
                         {"PATH": str(shim) + ":" + os.environ["PATH"],
                          "M2T_TERMINAL_SHIM_MARKER": str(marker)})
            assert "OK (3 tests" in log.read_text()
            value = json.loads(db.read_private(path / "database-operation.json"))
            assert value["state"] == "authorized"
            descriptors = locked()
            try:
                container = value["runtime"]
                adapter.runtime(expected, container, image)
                terminal = adapter.completion(expected, value)
                assert terminal["status"] == 0
                inspected = json.loads(shared.docker("inspect", container))[0]
                assert inspected["Config"]["Healthcheck"]["Test"] == ["NONE"]
                # Controlled missing-artifact fault only in this replacement,
                # under its real locks. Restore original bytes, never fabricate.
                move = ('$d="/m2t/state/operations-v1/";'
                        'if(file_exists($d.".proof-held-terminal.json") || '
                        '!rename($d."terminal.json",$d.".proof-held-terminal.json")) exit(78);')
                restore = ('$d="/m2t/state/operations-v1/";'
                           'if(file_exists($d."terminal.json") || '
                           '!rename($d.".proof-held-terminal.json",$d."terminal.json")) exit(78);')
                shared.docker("exec", container, "php", "-r", move)
                try:
                    try:
                        adapter.completion(expected, value)
                    except adapter.TerminalReceiptError:
                        pass
                    else:
                        raise AssertionError("missing terminal became success")
                    assert json.loads(db.read_private(path / "database-operation.json")) == value
                    assert operation.server(db.Admin(infra), expected) == value
                finally:
                    shared.docker("exec", container, "php", "-r", restore)
                assert adapter.completion(expected, value) == terminal
                shared.docker("stop", container)
                shared.docker("start", container)
                assert adapter.completion(expected, value) == terminal
                # Verify-only/backing runs, then fail publication after actual
                # administrative attestation. No PHPUnit replay is permitted.
                original_run = adapter.subprocess.run
                def gap(argv, **kwargs):
                    assert "m2t-run" not in argv
                    if argv[-1] == "m2t-integration-publish":
                        raise subprocess.CalledProcessError(78, ["publication-gap"])
                    return original_run(argv, **kwargs)
                adapter.subprocess.run = gap
                try:
                    adapter.finish(state, expected, infra, value, 0)
                except subprocess.CalledProcessError:
                    pass
                else:
                    raise AssertionError("publication gap not exercised")
                finally:
                    adapter.subprocess.run = original_run
                host = json.loads(db.read_private(path / "database-operation.json"))
                assert host["state"] == "attested" and host == operation.server(db.Admin(infra), expected)
                before = set((state / "runs").iterdir())
                adapter.finish(state, expected, infra, host)
                assert set((state / "runs").iterdir()) == before
                host = json.loads(db.read_private(path / "database-operation.json"))
                assert host["state"] == "published" and host == operation.server(db.Admin(infra), expected)
                print(json.dumps({"check": "durable-stop-start-attestation-publication-gap-no-replay",
                                  "result": "PASS", "runtime": container, "execution": value["invocation"]}), flush=True)
            finally:
                for fd in reversed(descriptors): os.close(fd)
            stop()
            source = root / "src" / INTEGRATION
            original = source.read_bytes()
            needle = b"    public function testClubSummaryRequiresCustomerAuthentication(): void\n    {\n"
            assert original.count(needle) == 1
            changed = original.replace(needle, needle + b"        $this->fail('owned terminal negative fixture');\n", 1)
            source.write_bytes(changed)
            try:
                log = invoke(["test", INTEGRATION], 1)
                host = json.loads(db.read_private(path / "database-operation.json"))
                assert host["state"] == "attested" and host["status"] == 1
                assert host == operation.server(db.Admin(infra), expected)
                assert "FAILURES!" in log.read_text() and "published after host ownership attestation" not in log.read_text()
            finally:
                assert source.read_bytes() == changed
                source.write_bytes(original)
            stop()
            log = invoke(["test", INTEGRATION])
            assert "OK (3 tests" in log.read_text()
            print(json.dumps({"check": "real-PHPUnit-failure-original-status-attested-not-published-then-pass",
                              "result": "PASS"}), flush=True)
        assert old_path.read_bytes() == old_bytes, "quarantined journal changed"
        if args.action != "stop" and json.loads(shared.docker("inspect", database))[0]["State"]["Running"]:
            old_expected = json.loads(db.read_private(old_path.parent / "ownership.json"))
            assert operation.server(db.Admin(infra), old_expected) == old
        print(json.dumps({"result": "PASS", "action": args.action, "rows": rows,
                          "manifest": str(MANIFEST), "image": image,
                          "old_journal_still_authorized_unknown": True,
                          "ram_policy": "operator-override-serial"}), flush=True)
    finally:
        stop()


if __name__ == "__main__":
    try:
        main()
    except subprocess.SubprocessError:
        # A failing publication subprocess can carry a private nonce in argv.
        # Do not render that exception/command into even the private test log.
        raise RuntimeError("fixed fixture subprocess failed; preserve its private evidence") from None
