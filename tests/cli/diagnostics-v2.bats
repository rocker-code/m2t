#!/usr/bin/env bats
load helpers

setup() {
  common_setup
  load_libs
}

@test "v2 diagnostics entrypoint is isolated and absent state causes no Docker or host effects" {
  stub_docker 'exit 99'
  run python3 -I "$M2T_HOME/lib/diagnostics_v2.py" --state "$XDG_STATE_HOME/m2t"
  [ "$status" = 0 ]
  [ -z "$output" ]
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t" ]
}

@test "v2 diagnostics report stopped shared storage once and never claim cached readiness is backing validation" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
import diagnostics_v2 as diagnostic
import environment
root = Path(sys.argv[2])
project = root / "project"
(project / "src").mkdir(parents=True)
(project / "src/composer.json").write_text("{}")
state = root / "state"
secret = "8"*64
token = "9"*64
for scope in ("integration", "graphql"):
    expected = environment.identity(project, scope, "", "src")
    path = environment.ensure(state, expected)
    db.atomic_json(path / "database.json", {"version": 2, "environment": expected, "state": "ready",
                                          "infrastructure": "1"*64, "token": token, "password": secret})
    if scope == "integration":
        db.atomic_json(path / "database-deletion.json", {"state": "pending"})
infra = {"namespace": "1"*64, "resources": {"volume": ["owned-shared-volume"]},
         "observed_state": {"Status": "exited", "Health": {"Status": "unhealthy"}}}
diagnostic.shared.existing = lambda *args, **kwargs: infra
calls = []
def docker(*args):
    calls.append(args)
    if args[:2] == ("system", "df"):
        return json.dumps({"Volumes": [{"Name": "owned-shared-volume", "Size": "42MB"},
                                     {"Name": "foreign-volume", "Size": "999GB"}]})
    if args[0] == "ps": return ""
    raise AssertionError("unexpected/mutating diagnostic operation: "+repr(args))
diagnostic.shared.docker = docker
db.Admin = lambda *args: (_ for _ in ()).throw(AssertionError("diagnostic administrator use"))
def tree():
    return [(str(p.relative_to(root)), p.lstat().st_mode, p.lstat().st_mtime_ns,
             p.read_bytes() if p.is_file() else None) for p in sorted(root.rglob("*"))]
before = tree()
report = diagnostic.collect(state)
assert tree() == before
assert report["shared_database"]["state"] == "exited", "stopped is not automatically corrupt"
assert report["shared_database"]["disk_usage"] == "42MB"
assert len([args for args in calls if args[:2] == ("system", "df")]) == 1
assert len(report["environments"]) == 2
assert any(entry["pending_deletion"] for entry in report["environments"])
assert all(entry["server_catalog"] == "not-queried" for entry in report["environments"])
assert all(entry["application"] == "unknown" for entry in report["environments"])
serialized = json.dumps(report)
assert secret not in serialized and token not in serialized and "999GB" not in serialized
assert "not proof" in report["readiness_note"]
PY
}

@test "application diagnostics use verified state mounts and fixed archive reads without starting services" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import diagnostics_v2 as diagnostic
import environment
root = Path(sys.argv[2]) / "project"
root.mkdir()
(root / "composer.json").write_text("{}")
expected = environment.identity(root, "graphql", "")
cid = "2"*64
labels = {"m2t.environment": expected["digest"], "m2t.instance": expected["name"],
          "m2t.worktree": str(root), "com.docker.compose.project": expected["name"],
          "com.docker.compose.service": "runner"}
found = {"Id": cid, "Name": "/"+expected["name"]+"-runner-1", "Config": {"Labels": labels},
         "Mounts": [{"Destination": "/m2t/state", "Type": "volume", "Name": expected["name"]+"_state"}],
         "State": {"Status": "exited"}}
diagnostic.shared.docker = lambda *args: cid if args[0] == "ps" else json.dumps([found])
reads = []
def state_file(container, name, limit=4096):
    assert container == cid
    reads.append(name)
    phase = name.rsplit("/", 1)[-1].split(".")[0]
    return "DIRTY\n" if name == "phase" else json.dumps({
        "version": 2, "phase": phase, "success": True,
        "input": "i", "vendor": "v", "database": "d", "backing": "b"})
diagnostic.state_file = state_file
report = diagnostic.runtime_state(expected)
assert report["runtime"] == "exited" and report["application"] == "DIRTY"
assert report["phase_receipts"]["setup"] == "recorded-unverified"
assert "validate-current-source" in report["upgrade_readiness"]
assert reads == ["phase", "phases-v2/setup.json", "phases-v2/di.json",
                 "phases-v2/index.json", "phases-v2/application.json"]
assert diagnostic.preparation(dict(report, pending_deletion=False)) == "application-dirty"
assert diagnostic.preparation(dict(report, pending_deletion=True)) == "pending-deletion"
report["application"] = "READY"
assert diagnostic.preparation(dict(report, pending_deletion=False)).startswith("recorded-success-requires")
assert diagnostic.preparation(dict(report, pending_deletion=False, last_operation="authorized")) == "operation-pending-or-unverifiable"
report["phase_receipts"]["setup"] = "invalid"
assert diagnostic.preparation(dict(report, pending_deletion=False)) == "invalid-phase-receipt"
expected = environment.identity(root, "integration", "")
labels["m2t.environment"] = expected["digest"]
labels["m2t.instance"] = labels["com.docker.compose.project"] = expected["name"]
found["Name"] = "/" + expected["name"] + "-runner-1"
found["Mounts"][0]["Name"] = expected["name"] + "_state"
reads.clear()
report = diagnostic.runtime_state(expected)
assert set(report["phase_receipts"]) == {"integration", "di"}
assert reads == ["phases-v2/integration.json", "phases-v2/di.json"]
diagnostic.state_file = lambda *args: "{}"
report = diagnostic.runtime_state(expected)
assert all(value == "invalid" for value in report["phase_receipts"].values())
found["Mounts"][0]["Name"] = "foreign-state-volume"
reads.clear()
assert diagnostic.runtime_state(expected)["runtime"] == "conflict"
assert not reads, "read foreign state before checking storage identity"
PY
}
