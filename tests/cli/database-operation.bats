#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "bounded database operation requires matching authorization completion and exact provenance" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import copy
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import database_operation as op
import database_provision as db
import environment
root = Path(sys.argv[2])
project = root / "project"
project.mkdir()
(project / "composer.json").write_text("{}")
expected = environment.identity(project, "integration", "")
path = environment.ensure(root / "state", expected)
private = root / "private"
private.mkdir(mode=0o700)
infra = {"namespace": "1" * 64, "path": str(private)}
host = {"version": 2, "environment": expected, "infrastructure": infra["namespace"],
        "token": "2" * 64, "password": "3" * 64, "state": "ready"}
db.atomic_json(path / "database.json", host)
db.atomic_json(private / "catalog.json",
               {"version": 2, "namespace": infra["namespace"], "token": "4" * 64, "state": "ready"})
marker = "m2t-v2:" + expected["digest"] + ":" + host["token"]
row = {"environment_id": expected["digest"], "token": host["token"],
       "identity": op.encoded(expected["identity"]), "database": expected["database"],
       "account": expected["account"], "state": "ready"}
state = {"remote": None, "comment": marker, "account": True, "grants": True, "row": row}
def comment(admin, database):
    return ("m2t-v2:" + infra["namespace"] + ":" + "4" * 64
            if database == db.CATALOG else state["comment"])
db.schema_comment = comment
db.catalog_entry = lambda admin, identity: state["row"]
db.account_evidence = lambda admin, account: (
    "" if state["account"] is None else
    "%:mysql_native_password:" + db.password_hash(host["password"]) if state["account"] else "foreign")
def grants(admin, identity):
    if not state["grants"]:
        raise ValueError("unexpected grants")
db.verify_grants = grants
op.server = lambda admin, identity: copy.deepcopy(state["remote"])
op.write_server = lambda admin, value: state.update(remote=copy.deepcopy(value))
class Admin:
    def query(self, sql):
        if sql.startswith(f"DELETE FROM {op.TABLE} "):
            assert db.literal(op.encoded(state["remote"])) in sql
            state["remote"] = None
            return ""
        assert sql.startswith("ALTER DATABASE ") and sql.endswith(db.literal(marker) + ";")
        state["comment"] = marker
admin = Admin()
def refused(action):
    before = copy.deepcopy(state)
    try:
        action()
    except (ValueError, FileNotFoundError):
        assert state == before, "refused operation mutated server state"
    else:
        raise AssertionError("unproven operation accepted")
args = ("run-20261125T000000Z-11111111", "5" * 64, "sha256:" + "6" * 64, "7" * 64)
state["comment"] = ""
refused(lambda: op.authorize(admin, path, expected, infra, *args))
state["comment"] = marker
operation = op.authorize(admin, path, expected, infra, *args)
refused(lambda: op.assert_idle(admin, path, expected))
state["comment"] = ""
for field, value in (("invocation", "run-20261125T000000Z-22222222"),
                     ("runtime", "8" * 64), ("nonce", "9" * 64)):
    refused(lambda: op.attest(admin, path, expected, infra, {**operation, field: value, "status": 0}))
state["comment"] = "foreign"
refused(lambda: op.attest(admin, path, expected, infra, {**operation, "status": 0}))
state["comment"] = ""
for field in ("account", "grants"):
    state[field] = False
    refused(lambda: op.attest(admin, path, expected, infra, {**operation, "status": 0}))
    state[field] = True
original = state["row"]
state["row"] = {**original, "token": "a" * 64}
refused(lambda: op.attest(admin, path, expected, infra, {**operation, "status": 0}))
state["row"] = original
attested = op.attest(admin, path, expected, infra, {**operation, "status": 0})
assert state["comment"] == marker
assert attested["state"] == "attested"
refused(lambda: op.assert_idle(admin, path, expected))  # publication is still pending
op.published(admin, path, expected, infra, attested)
op.assert_idle(admin, path, expected)
refused(lambda: op.authorize(admin, path, expected, infra, *args))  # stale auth cannot replay
args = ("run-20261125T000000Z-22222222", *args[1:3], "a" * 64)
operation = op.authorize(admin, path, expected, infra, *args)
state["comment"] = ""
attested = op.attest(admin, path, expected, infra, {**operation, "status": 19})
assert attested["status"] == 19 and state["comment"] == marker
op.assert_idle(admin, path, expected)
refused(lambda: op.published(admin, path, expected, infra, attested))
class Interrupted(Exception):
    pass
sequence = 100
def next_args():
    global sequence
    sequence += 1
    return (f"run-20261125T000000Z-{sequence:08x}", "5" * 64,
            "sha256:" + "6" * 64, f"{sequence:064x}")
def interrupt_at(stage):
    def interrupt(current):
        if current == stage:
            raise Interrupted(stage)
    return interrupt
for stage in ("operation-host-intent", "operation-server-authorization",
              "operation-host-authorization"):
    args = next_args()
    try:
        op.authorize(admin, path, expected, infra, *args, checkpoint=interrupt_at(stage))
    except Interrupted:
        pass
    else:
        raise AssertionError("authorization fault not reached")
    refused(lambda: op.assert_idle(admin, path, expected))
    operation = op.authorize(admin, path, expected, infra, *args)
    state["comment"] = ""
    attested = op.attest(admin, path, expected, infra, {**operation, "status": 0})
    op.published(admin, path, expected, infra, attested)
for stage in ("operation-host-completion", "operation-server-completion",
              "operation-marker-restored", "operation-host-attestation",
              "operation-server-attestation"):
    operation = op.authorize(admin, path, expected, infra, *next_args())
    state["comment"] = ""
    result = {**operation, "status": 0}
    try:
        op.attest(admin, path, expected, infra, result, checkpoint=interrupt_at(stage))
    except Interrupted:
        pass
    else:
        raise AssertionError("attestation fault not reached")
    refused(lambda: op.assert_idle(admin, path, expected))
    attested = op.attest(admin, path, expected, infra, result)
    assert attested["state"] == "attested" and state["comment"] == marker
    op.published(admin, path, expected, infra, attested)
for stage in ("operation-host-publication", "operation-server-publication"):
    operation = op.authorize(admin, path, expected, infra, *next_args())
    state["comment"] = ""
    attested = op.attest(admin, path, expected, infra, {**operation, "status": 0})
    try:
        op.published(admin, path, expected, infra, attested, checkpoint=interrupt_at(stage))
    except Interrupted:
        pass
    else:
        raise AssertionError("publication fault not reached")
    op.published(admin, path, expected, infra, attested)
    op.assert_idle(admin, path, expected)
# A second loss after completed attestation is unexpected, not permission
# to reuse an old operation to bless another recreate.
operation = op.authorize(admin, path, expected, infra, *next_args())
state["comment"] = ""
attested = op.attest(admin, path, expected, infra, {**operation, "status": 0})
state["comment"] = ""
refused(lambda: op.attest(admin, path, expected, infra, {**operation, "status": 0}))
state["comment"] = marker  # Fixture restores only its own simulated mutation.
op.published(admin, path, expected, infra, attested)
deletion = {"environment": expected, "token": host["token"], "state": "pending", "server_verified": True}
refused(lambda: op.retire_deleted(admin, path, expected, host, deletion))
state.update(row=None, comment=None, account=None)
deletion["state"] = "complete"
try:
    op.retire_deleted(admin, path, expected, host, deletion, interrupt_at("operation-server-retirement"))
except Interrupted:
    pass
else:
    raise AssertionError("retirement publication fault not reached")
assert state["remote"] is None and (path / "database-operation.json").exists()
op.retire_deleted(admin, path, expected, host, deletion)
assert not (path / "database-operation.json").exists()
PY
}
