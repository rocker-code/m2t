"""Retryable exact database removal. Caller holds admission and scope locks.

This module never starts/provisions infrastructure. Completed deletion receipts
remain until the environment coordinator also removes verified runtime resources.
"""
import json
import re

import database_provision as db
from environment import checked_record


def intent(environment_path, expected, infrastructure):
    checked_record(environment_path / "ownership.json", expected)
    host = json.loads(db.read_private(environment_path / "database.json"))
    if (
        expected["identity"]["scope"] not in ("integration", "graphql", "e2e")
        or host.get("version") != 2 or host.get("environment") != expected
        or host.get("infrastructure") != infrastructure["namespace"]
        or host.get("state") not in ("pending", "ready")
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("token", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("password", ""))
    ):
        raise ValueError("database removal host ownership mismatch")
    plan = {
        "version": 2, "environment": expected, "infrastructure": infrastructure["namespace"],
        "token": host["token"],
    }
    path = environment_path / "database-deletion.json"
    if path.exists() or path.is_symlink():
        record = json.loads(db.read_private(path))
        if (
            {key: record.get(key) for key in plan} != plan
            or record.get("state") not in ("pending", "complete")
            or type(record.get("server_verified")) is not bool
        ):
            raise ValueError("database removal intent conflicts")
    else:
        # Persist before attempting a connection, so unavailable infrastructure
        # cannot make the coordinator forget this selected database/account.
        record = {**plan, "state": "pending", "server_verified": False}
        db.atomic_json(path, record)
    return path, plan, host, record


def preflight(admin, private, environment_path, expected, infrastructure, deletion=None):
    """Read-only validation before any member of a teardown set is removed."""
    checked_record(environment_path / "ownership.json", expected)
    host = json.loads(db.read_private(environment_path / "database.json"))
    if (
        host.get("version") != 2 or host.get("environment") != expected
        or host.get("infrastructure") != infrastructure["namespace"]
        or host.get("state") not in ("pending", "ready")
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("token", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("password", ""))
    ):
        raise ValueError("database removal host ownership mismatch")
    from database_sql import assert_clients_quiet, assert_sessions_quiet
    assert_clients_quiet(environment_path, expected)
    assert_sessions_quiet(admin, expected)
    catalog = json.loads(db.read_private(private / "catalog.json"))
    if (
        catalog.get("version") != 2 or catalog.get("state") != "ready"
        or catalog.get("namespace") != infrastructure["namespace"]
        or not re.fullmatch(r"[a-f0-9]{64}", catalog.get("token", ""))
        or db.schema_comment(admin, db.CATALOG) !=
            "m2t-v2:" + infrastructure["namespace"] + ":" + catalog["token"]
    ):
        raise ValueError("database removal catalog ownership mismatch")
    row = db.catalog_entry(admin, expected)
    comment = db.schema_comment(admin, expected["database"])
    authentication = db.account_evidence(admin, expected["account"])
    from database_operation import assert_idle, retirement_state
    if deletion is not None and deletion["state"] == "complete" and row is None and comment is None and not authentication:
        retirement_state(admin, environment_path, expected, host, deletion)
        return host, row, comment, authentication
    assert_idle(admin, environment_path, expected)
    if row is None:
        reserved_empty_intent = host["state"] == "pending" and comment is None and not authentication
        verified_removal = deletion is not None and deletion["server_verified"] and comment is None and not authentication
        if not (reserved_empty_intent or verified_removal):
            raise ValueError("database removal lost server provenance")
    else:
        evidence = {
            "environment_id": expected["digest"], "token": host["token"],
            "identity": json.dumps(expected["identity"], sort_keys=True, separators=(",", ":")),
            "database": expected["database"], "account": expected["account"],
        }
        if {key: row.get(key) for key in evidence} != evidence or row.get("state") not in ("pending", "ready"):
            raise ValueError("database removal server ownership conflicts")
        if comment is not None and comment != "m2t-v2:" + expected["digest"] + ":" + host["token"]:
            raise ValueError("database removal name belongs to another owner")
        if authentication:
            if authentication != "%:mysql_native_password:" + db.password_hash(host["password"]):
                raise ValueError("database removal account belongs to another owner")
            db.verify_grants(admin, expected, allow_pending=row["state"] == "pending")
    return host, row, comment, authentication


def remove_locked(admin, private, environment_path, expected, infrastructure,
                  checkpoint=lambda stage: None):
    path, plan, host, record = intent(environment_path, expected, infrastructure)
    checkpoint("deletion-intent")
    host, row, comment, authentication = preflight(
        admin, private, environment_path, expected, infrastructure, record)
    catalog = json.loads(db.read_private(private / "catalog.json"))
    if (
        catalog.get("version") != 2 or catalog.get("state") != "ready"
        or catalog.get("namespace") != infrastructure["namespace"]
        or not re.fullmatch(r"[a-f0-9]{64}", catalog.get("token", ""))
    ):
        raise ValueError("database removal catalog provenance mismatch")
    if db.schema_comment(admin, db.CATALOG) != (
        "m2t-v2:" + infrastructure["namespace"] + ":" + catalog["token"]
    ):
        raise ValueError("database removal catalog ownership mismatch")
    evidence = {
        "environment_id": expected["digest"], "token": host["token"],
        "identity": json.dumps(expected["identity"], sort_keys=True, separators=(",", ":")),
        "database": expected["database"], "account": expected["account"],
    }
    row = db.catalog_entry(admin, expected)
    comment = db.schema_comment(admin, expected["database"])
    authentication = db.account_evidence(admin, expected["account"])
    from database_operation import assert_idle, retire_deleted
    if record["state"] == "complete" and row is None and comment is None and not authentication:
        retire_deleted(admin, environment_path, expected, host, record, checkpoint)
        return {"environment_id": expected["digest"], "state": "complete"}
    assert_idle(admin, environment_path, expected)
    if row is None:
        # Covers a crash after catalog DELETE but before host publication. A
        # replacement name is never removed, even after a prior complete run.
        if not record["server_verified"] and host["state"] != "pending" or comment is not None or authentication:
            raise ValueError("database removal lost server provenance")
    else:
        if (
            {key: row.get(key) for key in evidence} != evidence
            or row.get("state") not in ("pending", "ready")
        ):
            raise ValueError("database removal server ownership conflicts")
        if comment is not None and comment != "m2t-v2:" + expected["digest"] + ":" + host["token"]:
            raise ValueError("database removal name belongs to another owner")
        if authentication and authentication != "%:mysql_native_password:" + db.password_hash(host["password"]):
            raise ValueError("database removal account belongs to another owner")
        # Validate BOTH objects before the first DDL. Absence after a durable
        # deletion intent is retryable; changed identities are not.
        if authentication and row["state"] == "ready":
            db.verify_grants(admin, expected)
        db.atomic_json(path, {**plan, "state": "pending", "server_verified": True})
        if comment is not None:
            admin.query("DROP DATABASE " + db.identifier(expected["database"]) + ";")
        checkpoint("database-removed")
        # Recheck the account immediately before deletion.
        authentication = db.account_evidence(admin, expected["account"])
        if authentication:
            if authentication != "%:mysql_native_password:" + db.password_hash(host["password"]):
                raise ValueError("database removal account changed")
            admin.query("DROP USER " + db.literal(expected["account"]) + "@'%';")
        checkpoint("account-removed")
        admin.query(
            f"DELETE FROM {db.TABLE} WHERE environment_id=" + db.literal(expected["digest"])
            + " AND ownership_token=" + db.literal(host["token"]) + ";"
        )
        checkpoint("catalog-removed")
    # Verify final absence, never trusting a stage flag or DROP exit alone.
    if (
        db.schema_comment(admin, expected["database"]) is not None
        or db.account_evidence(admin, expected["account"])
        or db.catalog_entry(admin, expected) is not None
    ):
        raise ValueError("database removal did not finish")
    complete = {**plan, "state": "complete", "server_verified": True}
    db.atomic_json(path, complete)
    checkpoint("deletion-complete")
    retire_deleted(admin, environment_path, expected, host, complete, checkpoint)
    return {"environment_id": expected["digest"], "state": "complete"}


def remove(state, expected, infrastructure, checkpoint=lambda stage: None):
    environment_path = state / "environments-v2" / expected["name"]
    with db.infrastructure_lock(state, infrastructure) as private:
        return remove_locked(db.Admin(infrastructure), private, environment_path,
                             expected, infrastructure, checkpoint)
