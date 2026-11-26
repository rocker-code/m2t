#!/usr/bin/env python3
"""Public teardown proof against a newly owned private MariaDB fixture only."""
import json
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_provision as db
import environment
import lifecycle_gc
import shared_database as shared


def main():
    base = Path(tempfile.mkdtemp(prefix="m2t-lifecycle-test-", dir="/tmp/opencode"))
    print(json.dumps({"fixture": str(base)}), flush=True)
    state = base / "state/m2t"
    state.mkdir(parents=True, mode=0o700)
    root = base / "project"
    (root / "src").mkdir(parents=True)
    (root / "src/composer.json").write_text("{}\n")
    (root / "kept-source").write_text("unchanged\n")
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "--", "kept-source"], check=True)
    registration = subprocess.check_output(["git", "-C", str(root), "worktree", "list", "--porcelain"])
    request = os.environ.get("M2T_DB_IMAGE", "mariadb:11.4")
    image = shared.resolve_image(request)
    record = shared.expected_record(state, shared.docker("info", "--format", "{{.ID}}"), image)
    checks = []
    succeeded = False
    try:
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = db.Admin(infra)
        selected = environment.identity(root, "integration", "")
        other = environment.identity(root, "graphql", "other")
        for expected in (selected, other):
            environment.ensure(state, expected)
            db.provision(state, expected, infra)
            admin.query("CREATE TABLE " + db.identifier(expected["database"]) + ".sentinel (value INT);")
            admin.query("INSERT INTO " + db.identifier(expected["database"]) + ".sentinel VALUES (42);")
        retained = state / "runs/retained-evidence"
        retained.mkdir(parents=True)
        (retained / "output.log").write_text("keep evidence\n")
        env = dict(os.environ, XDG_STATE_HOME=str(base / "state"),
                   M2T_RUNNER_IMAGE=os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:issue45-hygiene-fix"))

        def invoke(*args, wanted=0):
            result = subprocess.run(
                [str(ROOT / "bin/m2t"), "--worktree", str(root), *args],
                env=env, text=True, capture_output=True, check=False,
            )
            if result.returncode != wanted:
                raise AssertionError(
                    f"public lifecycle {args!r}: expected {wanted}, got {result.returncode}: "
                    + result.stdout + result.stderr)
            return result

        def source_snapshot():
            return [(str(p.relative_to(root)), p.lstat().st_mode, p.lstat().st_mtime_ns,
                     p.read_bytes() if p.is_file() else None) for p in sorted(root.rglob("*"))]

        before = source_snapshot()
        invoke("exec", "--", "php", "-r", "echo 'private tool fixture';")
        runtime_paths = [p for p in (state / "environments-v2").glob("*/php-runtimes/*.json")
                         if not p.name.endswith(".invocation.json")]
        assert len(runtime_paths) == 1
        runtime = json.loads(db.read_private(runtime_paths[0]))
        tool_container, tool_volume = runtime["container_id"], runtime["volume"]
        # No consent cannot create deletion intents or issue DDL.
        invoke("down", wanted=64)
        assert not list((state / "environments-v2").glob("*/lifecycle-deletion.json"))
        checks.append("noninteractive-consent-required")
        state_before = [(str(p.relative_to(state)), p.lstat().st_mtime_ns,
                         p.read_bytes() if p.is_file() else None) for p in sorted(state.rglob("*"))]
        # Existing ownership from the provisioning API has no execution locks.
        # Public commands create their locks; preview must not manufacture them.
        # Until lock provenance exists, read-only preview fails busy, not repair.
        invoke("down", "--dry-run", wanted=73)
        assert state_before == [(str(p.relative_to(state)), p.lstat().st_mtime_ns,
                                 p.read_bytes() if p.is_file() else None) for p in sorted(state.rglob("*"))]
        locks = state / "locks"
        locks.mkdir(exist_ok=True, mode=0o700)
        for name in ("v2-admission-" + selected["worktree_id"], selected["name"], other["name"]):
            (locks / (name + ".lock")).touch(mode=0o600)
        preview = invoke("down", "--dry-run")
        assert selected["database"] in preview.stdout and other["database"] in preview.stdout
        assert tool_container in json.dumps(json.loads(shared.docker("inspect", tool_container)))
        assert tool_volume in preview.stdout
        assert not list((state / "environments-v2").glob("*/lifecycle-deletion.json"))
        checks.append("preview-no-provision-no-repair")
        # Detached unknown work in a selected PHP workspace is not orphan
        # permission. No selected database may be dropped before it ends.
        active = subprocess.Popen(
            ["docker", "exec", tool_container, "php", "-r",
             'echo "fixture-active\\n"; fflush(STDOUT); sleep(15);'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            assert active.stdout.readline().strip() == "fixture-active"
            invoke("down", "--yes", wanted=73)
            assert not list((state / "environments-v2").glob("*/lifecycle-deletion.json"))
            assert admin.query("SELECT value FROM " + db.identifier(selected["database"]) + ".sentinel;") == "42"
            assert admin.query("SELECT value FROM " + db.identifier(other["database"]) + ".sentinel;") == "42"
        finally:
            active.communicate(timeout=30)
        assert active.returncode == 0
        checks.append("active-php-blocks-before-any-selected-database-deletion")
        # Keep a durable pending deletion when the independently owned server
        # is stopped; public teardown must not start it itself.
        shared.docker("stop", infra["container"])
        invoke("down", "--scope", "integration", "--yes", wanted=78)
        path = state / "environments-v2" / selected["name"]
        deletion = json.loads(db.read_private(path / "database-deletion.json"))
        assert deletion["state"] == "pending" and not deletion["server_verified"]
        assert shared.existing(state, require_running=False)["observed_state"]["Status"] != "running"
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = db.Admin(infra)
        invoke("down", "--scope", "integration", "--yes")
        assert not path.exists()
        assert db.schema_comment(admin, selected["database"]) is None
        assert not db.account_evidence(admin, selected["account"])
        assert admin.query("SELECT value FROM " + db.identifier(other["database"]) + ".sentinel;") == "42"
        assert (state / "environments-v2" / other["name"]).is_dir()
        assert (retained / "output.log").read_text() == "keep evidence\n"
        assert source_snapshot() == before
        checks.append("stopped-server-pending-exact-retry-other-scope-retained")
        # A completed teardown leaves the same checkout usable lazily.
        environment.ensure(state, selected)
        db.provision(state, selected, infra)
        assert db.schema_comment(admin, selected["database"]) is not None
        invoke("down", "--yes")
        assert db.schema_comment(admin, selected["database"]) is None
        assert db.schema_comment(admin, other["database"]) is None
        assert not db.account_evidence(admin, other["account"])
        assert source_snapshot() == before
        assert (retained / "output.log").read_text() == "keep evidence\n"
        assert not shared.docker("ps", "-aq", "--no-trunc",
                                 "--filter", "id=" + tool_container)
        assert tool_volume not in shared.docker("volume", "ls", "--format", "{{.Name}}").splitlines()
        found = shared.verify_resources(record)
        assert len(found["container"]) == len(found["network"]) == len(found["volume"]) == 1
        checks.append("worktree-wide-exact-removal-shared-service-source-evidence-preserved")
        # Real terminal consent is not an alias for --yes: cancellation must
        # leave the selected environment intact with no deletion intent.
        tool = environment.identity(root, "tool", "")
        tool_path = environment.ensure(state, tool)

        def confirm(answer):
            master, slave = pty.openpty()
            try:
                os.write(master, answer.encode())
                result = subprocess.run(
                    [str(ROOT / "bin/m2t"), "--worktree", str(root), "down"],
                    env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, check=False, timeout=30,
                )
                assert result.returncode == 0, result.stdout + result.stderr
                assert "[y/N]" in result.stderr, "real terminal confirmation was not requested"
                return result
            finally:
                os.close(slave)
                os.close(master)

        confirm("n\n")
        assert tool_path.is_dir() and not (tool_path / "lifecycle-deletion.json").exists()
        confirm("yes\n")
        assert not tool_path.exists()
        assert source_snapshot() == before
        checks.append("real-terminal-preview-cancel-and-confirm-preserve-git-source")
        # Invoke only the private v2 GC API: the public legacy sweep observes
        # the whole Docker context and is not authorized by this live fixture.
        orphan_root = base / "synthetic-orphan"
        orphan_root.mkdir()
        orphan_manifest = orphan_root / "composer.json"
        orphan_manifest.write_text("{}")
        orphan = environment.identity(orphan_root, "integration", "")
        orphan_path = environment.ensure(state, orphan)
        db.provision(state, orphan, infra)
        environment.ensure(state, selected)
        db.provision(state, selected, infra)
        admin.query("CREATE TABLE " + db.identifier(selected["database"]) + ".sentinel (value INT);"
                    " INSERT INTO " + db.identifier(selected["database"]) + ".sentinel VALUES (42);")
        # Deliberately remove only the newly generated synthetic source to
        # model a pre-existing orphan; GC itself must never remove source.
        orphan_manifest.unlink()
        orphan_root.rmdir()
        shared.docker("stop", infra["container"])
        result = lifecycle_gc.collect(state)
        assert result["failed_worktrees"] == 1 and result["removed_environments"] == 0
        pending = json.loads(db.read_private(orphan_path / "database-deletion.json"))
        assert pending["state"] == "pending"
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = db.Admin(infra)
        result = lifecycle_gc.collect(state)
        assert result["removed_environments"] == 1 and result["kept_worktrees"] == 1
        assert not orphan_path.exists() and db.schema_comment(admin, orphan["database"]) is None
        assert admin.query("SELECT value FROM " + db.identifier(selected["database"]) + ".sentinel;") == "42"
        assert source_snapshot() == before and (retained / "output.log").read_text() == "keep evidence\n"
        assert subprocess.check_output(["git", "-C", str(root), "worktree", "list", "--porcelain"]) == registration
        checks.append("private-gc-orphan-without-containers-stopped-server-retry-other-owner-preserved")
        succeeded = True
        print(json.dumps({"result": "PASS", "checks": checks,
                          "fixture_state": str(state), "image": image}, sort_keys=True))
    finally:
        # Never touch installed executor resources, other fixtures or source.
        # Failed fixtures remain intact for diagnosis.
        if succeeded:
            found = shared.verify_resources(record)
            for container in found["container"]:
                shared.docker("rm", "-f", container)
            for network in found["network"]:
                shared.docker("network", "rm", network)
            for volume in found["volume"]:
                shared.docker("volume", "rm", volume)


if __name__ == "__main__":
    main()
