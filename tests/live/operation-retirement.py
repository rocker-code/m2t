#!/usr/bin/env python3
"""Real SQL journal-retirement faults with a modeled completion producer.

This does not execute Magento/PHPUnit or prove runtime attribution. The real
adapter/runner proofs are separate; this isolates exact deletion/pruning gaps.
"""
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/m2t-integration-tests/scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))
import database_lifecycle as lifecycle
import database_operation as operation
import database_provision as db
import environment
import shared_database as shared


class Interrupted(Exception):
    pass


def main():
    state = Path(tempfile.mkdtemp(prefix="m2t-retirement-test-", dir="/tmp/opencode"))
    print(json.dumps({"fixture_state": str(state)}), flush=True)
    request = os.environ.get("M2T_DB_IMAGE", "mariadb:11.4")
    image = shared.resolve_image(request)
    record = shared.expected_record(state, shared.docker("info", "--format", "{{.ID}}"), image)
    succeeded = False
    try:
        infra = shared.prepare(state, SCRIPTS / "compose/shared-database.yaml", request, 180)
        admin = db.Admin(infra)
        checks = []

        def owner(name):
            root = state / name
            root.mkdir()
            (root / "composer.json").write_text("{}")
            expected = environment.identity(root, "integration", "")
            path = environment.ensure(state, expected)
            db.provision(state, expected, infra)
            return expected, path

        sentinel, _ = owner("sentinel")
        admin.query("CREATE TABLE " + db.identifier(sentinel["database"]) + ".sentinel (value INT);"
                    " INSERT INTO " + db.identifier(sentinel["database"]) + ".sentinel VALUES (42);")
        for stage in ("deletion-complete", "operation-server-retirement", "operation-host-retirement"):
            expected, path = owner(stage)
            # Explicit modeled producer; these are test journal inputs, not a
            # claim that the synthetic runtime executed a test.
            value = operation.authorize(admin, path, expected, infra,
                                        "run-20261125T000000Z-11111111", "1"*64,
                                        "sha256:"+"2"*64, "3"*64)
            terminal = operation.attest(admin, path, expected, infra, {**value, "status": 19})
            assert terminal["state"] == "attested" and terminal["status"] == 19

            def interrupt(current):
                if current == stage:
                    raise Interrupted()
            try:
                lifecycle.remove(state, expected, infra, interrupt)
            except Interrupted:
                pass
            else:
                raise AssertionError("requested deletion/retirement fault not reached")
            assert db.schema_comment(admin, expected["database"]) is None
            assert not db.account_evidence(admin, expected["account"])
            receipt = json.loads(db.read_private(path / "database-deletion.json"))
            assert receipt["state"] == "complete" and receipt["server_verified"]
            assert lifecycle.remove(state, expected, infra)["state"] == "complete"
            assert lifecycle.remove(state, expected, infra)["state"] == "complete"
            assert not (path / "database-operation.json").exists()
            assert operation.server(admin, expected) is None
            checks.append("retry-" + stage)

        expected, path = owner("pending-authorization")
        operation.authorize(admin, path, expected, infra,
                            "run-20261125T000000Z-22222222", "1"*64, "sha256:"+"2"*64, "4"*64)
        marker = db.schema_comment(admin, expected["database"])
        try:
            lifecycle.remove(state, expected, infra)
        except (ValueError, BlockingIOError):
            pass
        else:
            raise AssertionError("pending authorization became deletion permission")
        assert db.schema_comment(admin, expected["database"]) == marker
        assert db.account_evidence(admin, expected["account"])
        assert operation.server(admin, expected)["state"] == "authorized"
        assert admin.query("SELECT value FROM " + db.identifier(sentinel["database"]) + ".sentinel;") == "42"
        checks.append("pending-authorization-refused-other-database-preserved")
        succeeded = True
        print(json.dumps({"result": "PASS", "checks": checks,
                          "producer": "modeled", "not_magento_acceptance": True}, sort_keys=True))
    finally:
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
