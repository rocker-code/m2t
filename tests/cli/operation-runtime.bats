#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "selected search reuses runner liveness and preserves uncertain starts" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import selected_cleanup as gc
proof = dict(operation=dict(runtime="runner",image="image"), search={}, cid="search", started="before")
service = dict(Id="search", HostConfig=dict(AutoRemove=False, RestartPolicy=dict(Name="no")),
               State=dict(StartedAt="after", Status="exited", Running=False, Pid=0, Paused=False,
                          Restarting=False, Dead=False))
with patch.object(gc.database_sql, "assert_clients_quiet"), patch.object(gc.integration_operation, "runtime") as runtime, \
        patch.object(gc.integration_operation, "runner_ids", return_value={"runner"}) as ids, \
        patch.object(gc.search_service, "checked_image"), patch.object(gc.search_ownership, "observe", return_value={"container_id":"search"}), \
        patch.object(gc.search_ownership, "inspect", return_value=service):
    def running(): return gc.search_running(Path("."), {"name":"project"}, proof)
    runtime.side_effect = BlockingIOError
    try: running()
    except BlockingIOError: pass
    else: raise AssertionError("active runner ignored")
    runtime.side_effect = None
    try: running()
    except gc.Preserve: pass
    else: raise AssertionError("changed start accepted")
    service["State"]["StartedAt"]="before"
    assert running() is False
    ids.return_value.add("another")
    try: running()
    except gc.Preserve: pass
    else: raise AssertionError("ambiguous runner accepted")
PY
}

@test "host ownership adapter imports under the actual isolated CLI Python mode" {
  run python3 -I "$M2T_HOME/lib/integration_operation.py" --help
  [ "$status" = 0 ]
  [[ $output == *'{begin,finish,recover,idle}'* ]]
}

@test "integration runtime binding rejects replacement image source authority database and unknown liveness" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import copy
import json
import sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import integration_operation as runner
expected = {"digest": "1"*64, "name": "m2t-v2-"+"1"*24,
            "database": "m2t_owned_it", "account": "m2t_owned",
            "identity": {"worktree": "/fixture", "scope": "integration"}}
container = "2"*64
image = "sha256:"+"3"*64
found = {"Id": container, "Image": image, "State": {"Running": True}, "Mounts": [
    {"Destination": "/src", "Type": "bind", "Source": "/fixture", "RW": False},
    {"Destination": "/m2t/state", "Type": "volume", "Name": expected["name"]+"_state", "RW": True}],
    "Config": {"Labels": {
        "m2t.environment": expected["digest"], "m2t.instance": expected["name"],
        "m2t.worktree": "/fixture", "com.docker.compose.project": expected["name"],
        "com.docker.compose.service": "runner"},
        "Env": ["M2T_DB_NAME=m2t_owned_it","M2T_DB_USER=m2t_owned","M2T_DB_HOST=m2t-database"]}}
runner.shared.docker = lambda *args: json.dumps([found])
runner.subprocess.run = lambda *args, **kwargs: SimpleNamespace(returncode=0)
runner.runtime(expected, container, image)
original = copy.deepcopy(found)
for change in (
    lambda: found.update(Id="4"*64),
    lambda: found.update(Image="sha256:"+"4"*64),
    lambda: found["Config"]["Labels"].update({"m2t.environment": "4"*64}),
    lambda: found["Mounts"][0].update(RW=True),
    lambda: found["Mounts"][0].update(Source="/other"),
    lambda: found["Mounts"][1].update(Name="foreign-state"),
    lambda: found["Mounts"][1].update(Type="bind"),
    lambda: found["Config"]["Env"].append("M2T_DB_USER=other"),
    lambda: found["Config"]["Env"].append("MYSQL_ROOT_PASSWORD=fixture-forbidden"),
):
    found = copy.deepcopy(original)
    change()
    try: runner.runtime(expected, container, image)
    except ValueError: pass
    else: raise AssertionError("wrong runtime or authority accepted")
found = original
runner.subprocess.run = lambda argv, **kwargs: SimpleNamespace(returncode=73 if argv[-1] == runner.QUIET else 0)
try: runner.runtime(expected, container, image)
except BlockingIOError: pass
else: raise AssertionError("ambiguous process accepted")
def quiet_timeout(argv, **kwargs):
    if argv[-1] == runner.QUIET:
        import subprocess
        raise subprocess.TimeoutExpired("unreported-private-argv",10)
    return SimpleNamespace(returncode=0)
runner.subprocess.run = quiet_timeout
try: runner.runtime(expected, container, image)
except BlockingIOError: pass
else: raise AssertionError("unverifiable quiet probe accepted")

# Pre-start uses the actual old image; post-up requires the candidate.
visible = ""
probes = []
def docker(*args):
    return visible if args[0] == "ps" else json.dumps([found])
def probe(argv, **kwargs):
    probes.append(argv)
    return SimpleNamespace(returncode=0)
runner.shared.docker = docker
runner.subprocess.run = probe
assert runner.selected_runtime(expected, allow_missing=True) is None
visible = container
found["State"].update(Running=False, Status="exited")
assert runner.selected_runtime(expected, allow_missing=True) == container and not probes
found["State"].update(Running=True, Status="running")
assert runner.selected_runtime(expected, allow_missing=True) == container and len(probes) == 2
candidate = "sha256:" + "5"*64
try: runner.selected_runtime(expected, candidate)
except ValueError: pass
else: raise AssertionError("old image passed post-up candidate gate")
found["Image"] = candidate
assert runner.selected_runtime(expected, candidate) == container
found["State"].update(Running=False, Status="removing")
try: runner.selected_runtime(expected, allow_missing=True)
except ValueError: pass
else: raise AssertionError("a removing container was treated as stopped")
PY
}

@test "explicit readiness is bounded and never makes unknown activity quiet" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import subprocess
import sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import integration_operation as runner
calls = []
def probe(argv, **kwargs):
    calls.append(argv)
    assert kwargs["timeout"] == 10
    return SimpleNamespace(returncode=0)
runner.subprocess.run = probe
runner.readiness("runtime")
assert calls[0][-1] == "ready"
for failure in (1, 78, subprocess.TimeoutExpired("private-argv-not-reported", 10)):
    def fail(argv, **kwargs):
        if isinstance(failure, Exception): raise failure
        return SimpleNamespace(returncode=failure)
    runner.subprocess.run = fail
    try: runner.readiness("runtime")
    except runner.ReadinessError: pass
    else: raise AssertionError("running container mistaken for ready PHP/helpers")
PY
}

@test "terminal completion binds every identity and exact integer status without replay" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import json
import sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import integration_operation as runner
value = {"version": 1, "environment": "1"*64, "owner": "2"*64,
         "invocation": "run-20261125T000000Z-11111111", "runtime": "3"*64,
         "image": "sha256:"+"4"*64, "nonce": "5"*64, "state": "authorized"}
receipt = {k:v for k,v in value.items() if k not in ("owner", "state")}
receipt["status"] = 0
runner.runtime = lambda *args: None
current = receipt
def probe(argv, **kwargs):
    assert argv[-1] == "read" and kwargs["timeout"] == 10
    assert "m2t-run" not in argv
    return SimpleNamespace(returncode=0, stdout=json.dumps(current).encode())
runner.subprocess.run = probe
for status in (0, 1, 19, 130, 143, 255):
    current = {**receipt, "status":status}
    assert runner.completion({}, value)["status"] == status
for field, bad in (("environment","6"*64),("invocation","run-20261125T000000Z-22222222"),
                   ("nonce","6"*64),("runtime","6"*64),("image","sha256:"+"6"*64),
                   ("status",True),("status","0"),("status",0.0),("status",-1),
                   ("status",256),("version",True)):
    current = {**receipt, field:bad}
    try: runner.completion({}, value)
    except runner.TerminalReceiptError: pass
    else: raise AssertionError("terminal identity/status mismatch accepted: "+field)
for current in ({}, [], {**receipt, "extra":"refused"}):
    try: runner.completion({}, value)
    except runner.TerminalReceiptError: pass
    else: raise AssertionError("malformed terminal accepted")
runner.subprocess.run = lambda *a,**k: SimpleNamespace(returncode=78,stdout=b"")
try: runner.completion({},value)
except runner.TerminalReceiptError: pass
else: raise AssertionError("missing receipt became success")
PY
}

@test "host verifies backing then attests then publishes with short admin transitions and no test replay" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
sys.path.insert(0, sys.argv[1])
import integration_operation as runner
value = {"version": 1, "environment": "1"*64, "owner": "2"*64,
         "invocation": "run-20261125T000000Z-11111111", "runtime": "3"*64,
         "image": "sha256:"+"4"*64, "nonce": "5"*64, "state": "authorized"}
expected = {"name": "m2t-v2-"+"1"*24}
events = []
active = False
status = 0
fail_verify = False
runner.runtime = lambda *args: events.append("quiescence")
runner.completion = lambda *args: {**runner.operation.binding(value), "status": status}
@contextmanager
def lock(*args):
    global active
    assert not active
    active = True
    try: yield Path("/private")
    finally: active = False
runner.db.infrastructure_lock = lock
runner.db.Admin = lambda *args: None
def attest(*args):
    assert active
    events.append("attest")
    return {**value, "status": status, "state": "attested"}
runner.operation.attest = attest
def published(*args):
    assert active
    events.append("ack")
runner.operation.published = published
def run(argv, **kwargs):
    assert not active, "administrative lock held over runtime operation"
    assert "m2t-run" not in argv, "test execution replayed"
    if argv[-1] == "--verify-only":
        events.append("backing")
        if fail_verify: raise subprocess.CalledProcessError(78, argv)
    else:
        assert events.index("attest") < len(events)
        events.append("publish")
    return SimpleNamespace(returncode=0)
runner.subprocess.run = run
runner.finish(Path("/state"), expected, {}, value, 0)
assert events.index("backing") < events.index("attest") < events.index("publish") < events.index("ack")
events.clear()
fail_verify = True
try: runner.finish(Path("/state"), expected, {}, value, 0)
except subprocess.CalledProcessError: pass
else: raise AssertionError("unverified backing accepted")
assert "attest" not in events and "publish" not in events
fail_verify = False
events.clear()
status = 19
runner.finish(Path("/state"), expected, {}, value, 19)
assert events == ["attest"], events
events.clear()
try: runner.finish(Path("/state"), expected, {}, value, 0)
except ValueError: pass
else: raise AssertionError("original completion status changed")
assert not events
PY
}
