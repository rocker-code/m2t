"""One bounded host/admin journal for an attributed integration invocation.

Caller holds admission + scope locks through publication; administrative locks
cover transitions only. No operation intent alone attests execution or deletion.
"""
import json
import re
from pathlib import Path

import database_provision as db
from environment import digest

TABLE = f"`{db.CATALOG}`.`operations`"
STATES = ("prepared", "authorized", "completed", "attested", "published")


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def validate(value, expected, host):
    if (
        value.get("version") != 1 or value.get("environment") != expected["digest"]
        or value.get("owner") != host["token"] or value.get("state") not in STATES
        or not re.fullmatch(r"run-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", value.get("invocation", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", value.get("runtime", ""))
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", value.get("image", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", value.get("nonce", ""))
        or (value["state"] in STATES[2:] and
            (type(value.get("status")) is not int or not 0 <= value["status"] <= 255))
    ):
        raise ValueError("database operation identity/format conflicts")
    return value


def binding(value):
    return {key: value[key] for key in
            ("version", "environment", "owner", "invocation", "runtime", "image", "nonce")}


def server(admin, expected):
    exists = admin.query(
        "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA="
        + db.literal(db.CATALOG) + " AND TABLE_NAME='operations';"
    )
    if exists == "0":
        return None
    raw = admin.query(f"SELECT document FROM {TABLE} WHERE environment_id="
                      + db.literal(expected["digest"]) + ";")
    return json.loads(raw) if raw else None


def write_server(admin, value):
    # Only an explicit authorized operation creates this auxiliary table inside
    # the already verified private catalog. Runtime users cannot read/write it.
    admin.query(f"CREATE TABLE IF NOT EXISTS {TABLE} "
                "(environment_id CHAR(64) PRIMARY KEY, document LONGTEXT NOT NULL) ENGINE=InnoDB;")
    admin.query(f"INSERT INTO {TABLE} VALUES (" + db.literal(value["environment"]) + ","
                + db.literal(encoded(value)) + ") ON DUPLICATE KEY UPDATE document=VALUES(document);")


def owner(admin, environment_path, expected, infrastructure, allow_empty=False):
    catalog = json.loads(db.read_private(Path(infrastructure["path"]) / "catalog.json"))
    if (
        catalog.get("version") != 2 or catalog.get("namespace") != infrastructure["namespace"]
        or catalog.get("state") != "ready"
        or not re.fullmatch(r"[a-f0-9]{64}", catalog.get("token", ""))
        or db.schema_comment(admin, db.CATALOG) !=
            "m2t-v2:" + infrastructure["namespace"] + ":" + catalog["token"]
    ):
        raise ValueError("database operation private catalog provenance conflicts")
    db.checked_record(environment_path / "ownership.json", expected)
    host = json.loads(db.read_private(environment_path / "database.json"))
    if (
        host.get("version") != 2 or host.get("environment") != expected
        or host.get("infrastructure") != infrastructure["namespace"] or host.get("state") != "ready"
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("token", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", host.get("password", ""))
        or (environment_path / "database-deletion.json").exists()
        or (environment_path / "lifecycle-deletion.json").exists()
    ):
        raise ValueError("database operation host ownership conflicts")
    row = db.catalog_entry(admin, expected)
    wanted = {
        "environment_id": expected["digest"], "token": host["token"],
        "identity": encoded(expected["identity"]), "database": expected["database"],
        "account": expected["account"], "state": "ready",
    }
    if row != wanted:
        raise ValueError("database operation server ownership conflicts")
    marker = "m2t-v2:" + expected["digest"] + ":" + host["token"]
    comment = db.schema_comment(admin, expected["database"])
    if comment != marker and not (allow_empty and comment == ""):
        raise ValueError("database operation schema ownership conflicts")
    if db.account_evidence(admin, expected["account"]) != "%:mysql_native_password:" + db.password_hash(host["password"]):
        raise ValueError("database operation account changed")
    db.verify_grants(admin, expected)
    return host, marker, comment


def pair(admin, environment_path, expected, host):
    path = environment_path / "database-operation.json"
    local = json.loads(db.read_private(path)) if path.exists() or path.is_symlink() else None
    remote = server(admin, expected)
    for value in (local, remote):
        if value is not None:
            validate(value, expected, host)
    if local is None and remote is None:
        return path, None, None
    if local is None:
        raise ValueError("database operation lacks private host provenance")
    if remote is not None and binding(local) != binding(remote):
        # A new host intent may precede replacement of the previous terminal
        # server row. Its exact digest is the only permitted predecessor gap.
        predecessor = (
            local["state"] == "prepared" and local.get("previous") == digest(remote)
            and (remote["state"] == "published"
                 or remote["state"] == "attested" and remote["status"] != 0)
        )
        if not predecessor:
            raise ValueError("database operation host/catalog binding diverged")
    return path, local, remote


def assert_idle(admin, environment_path, expected):
    """Read-only shared guard for reuse/reset/down; never bless pending work."""
    host = json.loads(db.read_private(environment_path / "database.json"))
    _, local, remote = pair(admin, environment_path, expected, host)
    if local is None and remote is None:
        return
    if local != remote or not (
        local["state"] == "published"
        or (local["state"] == "attested" and local["status"] != 0)
    ):
        raise ValueError("database operation pending; reconcile attributed invocation before reuse/deletion")


def authorize(admin, environment_path, expected, infrastructure, invocation, runtime, image, nonce,
              checkpoint=lambda stage: None):
    host, _, _ = owner(admin, environment_path, expected, infrastructure)
    path, local, remote = pair(admin, environment_path, expected, host)
    operation = validate({
        "version": 1, "environment": expected["digest"], "owner": host["token"],
        "invocation": invocation, "runtime": runtime, "image": image, "nonce": nonce,
        "state": "prepared",
    }, expected, host)
    if local is not None and binding(local) == binding(operation):
        if local["state"] not in ("prepared", "authorized") or (
            remote is not None and remote["state"] != "authorized"
            and not (local["state"] == "prepared" and local.get("previous") == digest(remote))
        ) or (remote is None and local["state"] != "prepared"):
            raise ValueError("completed/stale operation cannot authorize another execution")
    else:
        if local is not None and local["invocation"] == invocation:
            raise ValueError("stale invocation cannot receive another authorization")
        assert_idle(admin, environment_path, expected)
        operation["previous"] = digest(remote) if remote is not None else None
        db.atomic_json(path, operation)
        checkpoint("operation-host-intent")
    operation["state"] = "authorized"
    write_server(admin, operation)
    checkpoint("operation-server-authorization")
    db.atomic_json(path, operation)
    checkpoint("operation-host-authorization")
    return operation


def attest(admin, environment_path, expected, infrastructure, completion,
           checkpoint=lambda stage: None):
    # completion is supplied only by the host runtime adapter after immutable
    # runtime + quiescence + nonce-bound runner result verification. A pending
    # intent is deliberately insufficient; callers cannot omit completion.
    host = json.loads(db.read_private(environment_path / "database.json"))
    path, local, remote = pair(admin, environment_path, expected, host)
    if local is None or remote is None or binding(local) != binding(completion):
        raise ValueError("database operation completion has no matching authorization")
    validate({**completion, "state": "completed"}, expected, host)
    if local["state"] == "prepared" or remote["state"] == "prepared":
        raise ValueError("database operation was not fully authorized")
    for value in (local, remote):
        if value["state"] in STATES[2:] and value["status"] != completion["status"]:
            raise ValueError("database operation completion status changed")
    if local["state"] == "published" or remote["state"] == "published":
        if local != remote:
            raise ValueError("database operation publication needs reconciliation")
        owner(admin, environment_path, expected, infrastructure)
        return local
    # Permit only the bounded publication gaps emitted by this protocol.
    allowed = {
        ("authorized", "authorized"), ("completed", "authorized"),
        ("completed", "completed"), ("attested", "completed"),
        ("attested", "attested"),
    }
    if (local["state"], remote["state"]) not in allowed:
        raise ValueError("database operation transition diverged")
    if local["state"] == "attested":
        owner(admin, environment_path, expected, infrastructure)
        write_server(admin, local)
        checkpoint("operation-server-attestation")
        return local
    host, marker, comment = owner(admin, environment_path, expected, infrastructure, allow_empty=True)
    value = {**binding(local), "status": completion["status"], "state": "completed"}
    db.atomic_json(path, value)
    checkpoint("operation-host-completion")
    write_server(admin, value)
    checkpoint("operation-server-completion")
    # Never overwrite a nonempty foreign comment. Recheck immediately before
    # marker DDL; no privilege or catalog repair occurs here.
    current = db.schema_comment(admin, expected["database"])
    if current not in ("", marker):
        raise ValueError("database operation schema changed during attestation")
    if current == "":
        admin.query("ALTER DATABASE " + db.identifier(expected["database"])
                    + " COMMENT " + db.literal(marker) + ";")
    checkpoint("operation-marker-restored")
    owner(admin, environment_path, expected, infrastructure)
    value["state"] = "attested"
    db.atomic_json(path, value)
    checkpoint("operation-host-attestation")
    write_server(admin, value)
    checkpoint("operation-server-attestation")
    return value


def published(admin, environment_path, expected, infrastructure, operation,
              checkpoint=lambda stage: None):
    host, _, _ = owner(admin, environment_path, expected, infrastructure)
    path, local, remote = pair(admin, environment_path, expected, host)
    if (
        local is None or remote is None or binding(local) != binding(operation)
        or local["state"] not in ("attested", "published")
        or remote["state"] not in ("attested", "published")
        or local.get("status") != 0 or remote.get("status") != 0
    ):
        raise ValueError("application publication lacks successful attestation")
    value = {**local, "state": "published"}
    db.atomic_json(path, value)
    checkpoint("operation-host-publication")
    write_server(admin, value)
    checkpoint("operation-server-publication")
    return value


def retirement_state(admin, environment_path, expected, host, deletion):
    """Read-only terminal journal validation after complete exact deletion.

    A pending execution is never deletion permission. The complete deletion
    receipt plus verified absence handles a crash between server/host pruning.
    """
    if (
        deletion.get("state") != "complete" or deletion.get("server_verified") is not True
        or deletion.get("environment") != expected or deletion.get("token") != host["token"]
        or db.catalog_entry(admin, expected) is not None
        or db.schema_comment(admin, expected["database"]) is not None
        or db.account_evidence(admin, expected["account"])
    ):
        raise ValueError("operation retirement lacks completed exact database deletion")
    path = environment_path / "database-operation.json"
    local = json.loads(db.read_private(path)) if path.exists() or path.is_symlink() else None
    remote = server(admin, expected)
    for value in (local, remote):
        if value is not None:
            validate(value, expected, host)
            if not (value["state"] == "published"
                    or value["state"] == "attested" and value["status"] != 0):
                raise ValueError("pending execution cannot be retired by deletion")
    if remote is not None:
        if local != remote:
            raise ValueError("operation retirement host/catalog mismatch")
    return path, local, remote


def retire_deleted(admin, environment_path, expected, host, deletion,
                   checkpoint=lambda stage: None):
    path, _, remote = retirement_state(admin, environment_path, expected, host, deletion)
    if remote is not None:
        admin.query(f"DELETE FROM {TABLE} WHERE environment_id=" + db.literal(expected["digest"])
                    + " AND document=" + db.literal(encoded(remote)) + ";")
        if server(admin, expected) is not None:
            raise ValueError("operation retirement not completed")
        checkpoint("operation-server-retirement")
    path.unlink(missing_ok=True)
    checkpoint("operation-host-retirement")
