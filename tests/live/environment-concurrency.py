#!/usr/bin/env python3
"""Actual provisioning races and parallel public SQL in a new owned namespace."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_provision as db
import environment
import shared_database as shared


def main():
    os.umask(0o077)
    base = Path(tempfile.mkdtemp(prefix="m2t-concurrency-", dir="/tmp/opencode"))
    state = base / "state/m2t"
    state.mkdir(parents=True)
    infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", "mariadb:11.4", 180)
    succeeded = False
    try:
        owners = []
        for index in (1, 2):
            root = base / ("project-" + str(index))
            (root / "src/dev/tests/integration").mkdir(parents=True)
            (root / "src/composer.json").write_text("{}")
            expected = environment.identity(root, "integration", "", "src")
            environment.ensure(state, expected)
            owners.append((root, expected))
        barrier = threading.Barrier(4)
        def prepare(index):
            barrier.wait(timeout=30)
            return db.provision(state, owners[index][1], infra)
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(prepare, index) for index in (0, 0, 1, 1)]
            results = [future.result(timeout=180) for future in futures]
        assert results[0] == results[1] and results[2] == results[3]
        admin = db.Admin(infra)
        for index, (_, expected) in enumerate(owners, 1):
            assert db.catalog_entry(admin, expected)["state"] == "ready"
            db.verify_grants(admin, expected)
            admin.query("CREATE TABLE " + db.identifier(expected["database"]) + ".probe (value INT);"
                        "INSERT INTO " + db.identifier(expected["database"]) + f".probe VALUES ({index});")
        # Simultaneous public commands have distinct admission/scope locks and
        # actual overlapping MariaDB sessions, not merely elapsed-time inference.
        env = dict(os.environ, XDG_STATE_HOME=str(state.parent))
        def sql(index):
            return subprocess.run(
                [str(ROOT / "bin/m2t"), "--worktree", str(owners[index][0]), "db:sql", "--no-wait"],
                input="SELECT SLEEP(10) AS delay, value FROM probe;",
                capture_output=True, text=True, env=env, timeout=90,
            )
        observed_overlap = False
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(sql, index) for index in (0, 1)]
            for _ in range(60):
                count = admin.query(
                    "SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE DB IN ("
                    + ",".join(db.literal(expected["database"]) for _, expected in owners) + ");"
                )
                if count == "2":
                    observed_overlap = True
                    break
                if all(future.done() for future in futures):
                    break
                time.sleep(.1)
            results = [future.result(timeout=90) for future in futures]
        assert observed_overlap, "independent public SQL sessions never overlapped"
        for index, result in enumerate(results, 1):
            assert result.returncode == 0, result.stderr
            assert f">{index}<" in result.stdout
        assert len(shared.verify_resources(infra)["container"]) == 1
        succeeded = True
        print(json.dumps({"result": "PASS", "checks": [
            "same-owner-provisioning-race-idempotent",
            "different-owner-provisioning-race-one-server",
            "parallel-public-two-worktree-sql-sessions",
            "independent-scoped-results-and-exact-grants",
        ], "database_image": infra["configuration"]["image"]}))
    finally:
        print("private concurrency fixture: " + str(base), file=sys.stderr)
        if succeeded:
            resources = shared.verify_resources(infra)
            for container in resources["container"]:
                shared.docker("rm", "-f", container)
            for network in resources["network"]:
                shared.docker("network", "rm", network)
            for volume in resources["volume"]:
                shared.docker("volume", "rm", volume)


if __name__ == "__main__":
    main()
