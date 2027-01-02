#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "selected preview from an unprepared project never provisions, reconciles or calls Docker" {
  make_initialized_worktree "$BATS_TEST_TMPDIR/project"
  cd "$BATS_TEST_TMPDIR/project/src"
  stub_docker 'exit 99'
  TMPDIR=$BATS_TEST_TMPDIR/missing run -78 "$M2T_BIN" gc selected --dry-run --stop-search run-20261225T120000Z-abcd1234
  [[ $output == *'preserved unproven' ]]
  [ ! -e "$XDG_STATE_HOME" ] && [ ! -e "$DOCKER_LOG" ]
}

@test "scoped recovery selects only the nested project and job with missing test inputs" {
  wt=$BATS_TEST_TMPDIR/repo
  git init -q "$wt"
  make_application "$wt/site/backend/magento"
  # Reset needs only the selected roots, even when a snapshot would fail.
  mkdir -p "$wt/site/backend/magento/unrelated:checkout/.git"
  mkdir -p "$wt/site/.m2t"
  echo '{"version":1,"magento_root":"backend/magento"}' >"$wt/site/.m2t/config.json"
  stub_docker 'exit 0'
  cd "$wt/site/backend/magento/app/code"
  [ "$(m2t_lifecycle_root)" = "$wt/site" ]
  for job in review neighbor; do
    m2t_lock_environment graphql "$wt/site" "$job" 1 backend/magento
    m2t_unlock_environment
  done
  run -0 "$M2T_BIN" down --scope graphql --sandbox-id review --dry-run
  [[ "$output" == *"worktree \"$wt/site\""*'scope=graphql job=review'* ]]
  [[ "$output" != *neighbor* ]]
  m2t_lock_environment graphql "$wt/site" review 1 backend/magento
  run -73 "$M2T_BIN" reset --scope graphql --sandbox-id review
  m2t_unlock_environment
  run -0 "$M2T_BIN" --worktree "$wt/site" reset --scope graphql --sandbox-id review
  m2t_environment verify graphql "$wt/site" neighbor backend/magento >/dev/null
  run -0 "$M2T_BIN" down --scope graphql --sandbox-id review --dry-run
  [[ "$output" != *'job=review'* ]]
}

@test "live E2E relay blocks generic removal between requests, including orphan GC" {
  python3 -B - "$M2T_SCRIPTS/lib" "$BATS_TEST_TMPDIR" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
import environment as e,environment_lifecycle as life
from search_ownership import labels_for
record=e.record_for(dict(e.selection(sys.argv[2])["identity"],scope="e2e",job="one"))
item={"Name":"/"+record["name"]+"-relay-1","Id":"a"*64,"State":{"Running":True},
      "Config":{"Labels":dict(labels_for(record),**{"com.docker.compose.service":"relay"})}}
life.inspected=lambda *args:item
life.docker=lambda *args:item["Id"] if args[0]=="ps" else ""
try: life.application(record)
except BlockingIOError: pass
else: raise AssertionError("active publisher was eligible for cleanup")
assert life.application(record,e2e_owner=True)[0]["role"]=="relay"
item["Config"]["Labels"]["m2t.sandbox-id"]="neighbor"
try: life.application(record,e2e_owner=True)
except ValueError: pass
else: raise AssertionError("changed ownership was accepted")
PY
}

@test "noninteractive down requires consent before Docker state discovery or deletion" {
  stub_docker 'exit 99'
  run --separate-stderr m2t_cmd_down
  [ "$status" = 64 ]
  [[ $stderr == *'requires explicit --yes'* ]]
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t" ]
}

@test "lifecycle isolated Python entrypoint discovers help without backend effects" {
  run python3 -I "$M2T_HOME/lib/lifecycle_cli.py" --help
  [ "$status" = 0 ]
  [[ $output == *'{plan,remove,dispose-rest,dispose-soap,dispose-functional}'* ]]
}

@test "dry-run of an unprepared worktree creates no state scratch or service" {
  make_worktree "$BATS_TEST_TMPDIR/project"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/project
  stub_docker 'exit 0'
  run m2t_cmd_down --dry-run
  [ "$status" = 0 ]
  [[ $output == *'keep: shared MariaDB'* ]]
  [ ! -e "$XDG_STATE_HOME/m2t" ]
  ! grep -E '^(run|create|start|rm)( |$)|^compose (up|down|run|start|stop|restart|rm|create)( |$)' "$DOCKER_LOG"
}

@test "worktree admission blocks confirmed down before any selected deletion" {
  make_worktree "$BATS_TEST_TMPDIR/project"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/project
  stub_docker 'exit 0'
  identity=$(python3 -I "$M2T_HOME/lib/environment.py" ensure --state "$XDG_STATE_HOME/m2t" \
    --worktree "$M2T_WORKTREE_ARG" --scope integration)
  worktree_id=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["worktree_id"])' <<<"$identity")
  mkdir -p "$XDG_STATE_HOME/m2t/locks"
  exec {fd}>>"$XDG_STATE_HOME/m2t/locks/v2-admission-$worktree_id.lock"
  flock -s "$fd"
  run m2t_cmd_down --yes
  [ "$status" = 73 ]
  [ ! -e "$XDG_STATE_HOME/m2t/removed-environments-v2" ]
  ! grep -E '^(run|create|start|rm)( |$)|^compose (up|down|run|start|stop|restart|rm|create)( |$)' "$DOCKER_LOG"
  exec {fd}>&-
}

@test "read-only lifecycle inventory refuses foreign identity and external references without secret disclosure" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import copy
import json
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
import environment
import environment_lifecycle as lifecycle
root = Path(sys.argv[2])
project = root / "project"
(project / "src").mkdir(parents=True)
(project / "src/composer.json").write_text("{}")
state = root / "state"
expected = environment.identity(project, "integration", "", "src")
path = environment.ensure(state, expected)
secret = "b7" * 32
host = {"version": 2, "environment": expected, "infrastructure": "1"*64,
        "token": "2"*64, "password": secret, "state": "ready"}
db.atomic_json(path / "database.json", host)
project_name = expected["name"]
labels = {"m2t.instance": project_name, "m2t.environment": expected["digest"],
          "m2t.worktree": str(project), "com.docker.compose.project": project_name}
cid = "3"*64
container = {"Id": cid, "Name": "/"+project_name+"-runner-1", "Image": "sha256:"+"4"*64,
             "Created": "fixture-time", "State": {"Running": True},
             "Config": {"Labels": {**labels, "com.docker.compose.service": "runner"}}}
volume = {"Name": project_name+"_app", "CreatedAt": "fixture-time", "Labels": labels,
          "Driver": "local", "Options": None}
network = {"Name": project_name+"_default", "Id": "5"*64, "Created": "fixture-time",
           "Labels": labels, "Driver": "bridge", "Options": {}, "Containers": {cid: {}}}
calls = []
outside = False
def docker(*args):
    calls.append(args)
    if "label=m2t.kind=database-sql-client" in args:
        return ""
    if args[0] == "ps":
        if any(arg.startswith("name=^/") for arg in args):
            return cid if "name=^/"+project_name+"-runner-1$" in args else ""
        return (cid+"\n"+"6"*64) if outside and any(arg.startswith("volume=") for arg in args) else cid
    if args[:2] == ("volume", "ls"): return volume["Name"]
    if args[:2] == ("network", "ls"):
        return network["Id"] if "-q" in args else network["Name"]
    raise AssertionError("mutating or unexpected backend operation: "+repr(args))
lifecycle.docker = docker
lifecycle.inspected = lambda kind, name: copy.deepcopy(
    {"container": container, "volume": volume, "network": network}[kind])
lifecycle.integration_operation.runtime = lambda *args, **kwargs: None
db.Admin = lambda *args: (_ for _ in ()).throw(AssertionError("administration during read-only preview"))
def tree():
    return [(str(p.relative_to(root)), p.lstat().st_mode, p.lstat().st_mtime_ns,
             p.read_bytes() if p.is_file() else None) for p in sorted(root.rglob("*"))]
before = tree()
snapshot = lifecycle.plan(state, project)
assert len(snapshot["resources"]) == 3
assert secret not in json.dumps(snapshot)
assert tree() == before
outside = True
try: lifecycle.plan(state, project)
except BlockingIOError: pass
else: raise AssertionError("external workspace reference accepted")
assert tree() == before
outside = False
container["Config"]["Labels"]["m2t.environment"] = "7"*64
try: lifecycle.plan(state, project)
except ValueError: pass
else: raise AssertionError("foreign runtime adopted")
assert tree() == before
assert not any(args[0] in ("run", "start", "create", "rm", "compose") for args in calls)
PY
}

@test "all selected database provenance is checked before any selected deletion" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from contextlib import contextmanager
from pathlib import Path
import json
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
import environment
import environment_lifecycle as lifecycle
root = Path(sys.argv[2])
project = root / "project"
(project / "src").mkdir(parents=True)
(project / "src/composer.json").write_text("{}")
state = root / "state"
records = []
for scope in ("integration", "graphql"):
    expected = environment.identity(project, scope, "", "src")
    path = environment.ensure(state, expected)
    host = {"version": 2, "environment": expected, "infrastructure": "1"*64,
            "token": "2"*64, "password": "3"*64, "state": "ready"}
    db.atomic_json(path / "database.json", host)
    records.append({"environment": expected, "database": {
        "name": expected["database"], "account": expected["account"],
        "host_fingerprint": environment.digest(host)}, "resources": []})
snapshot = {"records": records, "resources": [], "legacy": []}
infra = {"namespace": "1"*64, "observed_state": {"Status": "running"}}
lifecycle.shared_database.existing = lambda *args, **kwargs: infra
@contextmanager
def lock(*args):
    yield root
db.infrastructure_lock = lock
class Admin:
    def query(self, sql):
        assert sql.startswith("SELECT COUNT(*) FROM information_schema.PROCESSLIST")
        return "0"
db.Admin = lambda *args: Admin()
seen = []
def check(admin, private, path, expected, infra, deletion):
    seen.append(expected["identity"]["scope"])
    if expected["identity"]["scope"] == "graphql":
        raise ValueError("foreign schema marker")
lifecycle.database_lifecycle.preflight = check
lifecycle.database_lifecycle.remove_locked = lambda *args: (_ for _ in ()).throw(AssertionError("early SQL deletion"))
lifecycle.docker = lambda *args: (_ for _ in ()).throw(AssertionError("early resource deletion"))
try: lifecycle.remove(state, snapshot)
except ValueError: pass
else: raise AssertionError("unverified scope removed")
assert seen == ["integration", "graphql"]
for entry in records:
    path = state / "environments-v2" / entry["environment"]["name"]
    assert json.loads(db.read_private(path / "database-deletion.json"))["state"] == "pending"
    try: environment.ensure(state, entry["environment"])
    except ValueError: pass
    else: raise AssertionError("partially deleted environment reused")
assert (project / "src/composer.json").read_text() == "{}"
PY
}

@test "PHP teardown checks all process UIDs after the invocation-UID probe" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
from types import SimpleNamespace
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
import environment
import environment_lifecycle as lifecycle
root = Path(sys.argv[2])
project = root / "project"
project.mkdir()
(project / "composer.json").write_text("{}")
expected = environment.identity(project, "tool", "")
path = environment.ensure(root / "state", expected)
base = path / "php-runtimes"
environment.private_directory(base)
config = {"version": 2, "environment": expected["digest"], "image": "sha256:" + "1"*64,
          "vendor": "", "directory": ".", "uid": 1000, "gid": 1000, "protocol": 3}
key = environment.digest(config)
name = expected["name"] + "-php-" + key[:16]
record = {"config": config, "name": name, "volume": name+"-workspace",
          "token": "2"*64, "container_id": "3"*64}
db.atomic_json(base / (key + ".json"), record)
labels = {"m2t.kind": "php-runtime-v2", "m2t.environment": expected["digest"],
          "m2t.worktree": str(project), "m2t.runtime": key, "m2t.ownership": record["token"]}
container = {"Id": record["container_id"], "Image": config["image"],
             "Config": {"Labels": labels}, "State": {"Running": True}}
lifecycle.php_runtime.inspect = lambda kind, name: container if kind == "container" else None
calls = []
def probe(args, **kwargs):
    calls.append(args)
    return SimpleNamespace(returncode=0 if args[3] == "1000:1000" else 73)
lifecycle.subprocess.run = probe
try: lifecycle.php_generations(path, expected)
except BlockingIOError: pass
else: raise AssertionError("other-UID activity was ignored")
assert len(calls) == 2
assert calls[0][3] == "1000:1000" and calls[1][3] == "0:0"
assert calls[1][-1] == lifecycle.integration_operation.QUIET
PY
}

@test "partial workspace removal retries only original identities and archives ownership last" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import copy
import json
import sys
sys.path.insert(0, sys.argv[1])
import database_provision as db
import environment
import environment_lifecycle as lifecycle
root = Path(sys.argv[2])
project = root / "project"
project.mkdir()
(project / "composer.json").write_text("{}")
state = root / "state"
expected = environment.identity(project, "tool", "")
path = environment.ensure(state, expected)
items = [{"kind": "container", "id": "1"*64, "name": "owned", "role": "php-runtime", "fingerprint": "2"*64},
         {"kind": "volume", "id": "owned-workspace", "name": "owned-workspace", "role": "php-workspace", "fingerprint": "3"*64}]
entry = {"environment": expected, "database": None, "resources": items}
snapshot = {"records": [entry], "legacy": [], "resources": items}
live = {item["id"]: item for item in items}
lifecycle.external_references = lambda values: None
def verify(item):
    assert live[item["id"]] == item
lifecycle.verify_snapshot = verify
calls = []
fail = True
def docker(*args):
    global fail
    calls.append(args)
    if args[:2] == ("volume", "rm") and fail:
        fail = False
        raise RuntimeError("fixture storage temporarily unavailable")
    del live[args[-1]]
    return ""
lifecycle.docker = docker
try: lifecycle.remove(state, snapshot)
except RuntimeError: pass
else: raise AssertionError("injected partial failure did not surface")
assert json.loads(db.read_private(path / "lifecycle-deletion.json"))["state"] == "pending"
assert path.exists() and set(live) == {"owned-workspace"}
retry = {"records": [{**entry, "resources": items[1:]}], "legacy": [], "resources": items[1:]}
foreign = copy.deepcopy(retry)
foreign["records"][0]["resources"][0]["fingerprint"] = "4"*64
before = list(calls)
try: lifecycle.remove(state, foreign)
except ValueError: pass
else: raise AssertionError("changed replacement adopted after partial deletion")
assert calls == before and path.exists()
assert lifecycle.remove(state, retry)["removed_environments"] == 1
assert not live and not path.exists()
archived = list((state / "removed-environments-v2").glob("*/lifecycle-deletion.json"))
assert len(archived) == 1 and json.loads(db.read_private(archived[0]))["state"] == "complete"
assert len([call for call in calls if call[0] == "rm"]) == 1, "completed container removal replayed"
assert (project / "composer.json").read_text() == "{}"
PY
}

@test "GC selects privately owned orphan state even without containers and honors scope locks" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import fcntl
import os
import sys
sys.path.insert(0, sys.argv[1])
import environment
import lifecycle_gc as gc
root = Path(sys.argv[2])
state = root / "state"
projects = [root / "orphan", root / "present"]
records = []
for project in projects:
    project.mkdir()
    (project / "composer.json").write_text("{}")
    expected = environment.identity(project, "integration", "")
    path = environment.ensure(state, expected)
    records.append((expected, path))
# Only synthetic fixture source is removed to model an already absent root.
(projects[0] / "composer.json").unlink()
projects[0].rmdir()
expected, path = records[0]
seen = []
gc.lifecycle.plan_catalog = lambda state, catalog: seen.append(catalog) or {"records": catalog["records"]}
gc.lifecycle.remove = lambda state, snapshot: {"removed_environments": len(snapshot["records"])}
environment.private_directory(state / "locks")
fd = os.open(state / "locks" / (expected["name"] + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
fcntl.flock(fd, fcntl.LOCK_EX)
try:
    result = gc.collect(state)
    assert result["removed_environments"] == 0 and result["kept_worktrees"] == 2
    assert not seen, "GC planned removal under an active execution lock"
finally:
    os.close(fd)
result = gc.collect(state)
assert result["removed_environments"] == 1 and result["kept_worktrees"] == 1
assert len(seen) == 1 and seen[0]["records"][0]["digest"] == expected["digest"]
assert (projects[1] / "composer.json").read_text() == "{}"
# A recreated path with a different Composer/Git owner is not an orphan.
projects[0].mkdir()
(projects[0] / "composer.json").write_text("{}")
(projects[0] / ".git").write_text("unverifiable replaced project")
seen.clear()
result = gc.collect(state, idle=0)
assert result["failed_worktrees"] == 1
assert all(catalog["records"][0]["digest"] != expected["digest"] for catalog in seen)
PY
}

@test "public GC routes v2 and legacy through exact coordinators never legacy label removal" {
  make_worktree "$BATS_TEST_TMPDIR/project"
  local legacy
  legacy=$(m2t_instance_name "$BATS_TEST_TMPDIR/project")
  m2t_require_docker() { :; }
  m2t_list_instances() {
    printf '%s\t%s\tkey\n' m2t-v2-111111111111111111111111 "$BATS_TEST_TMPDIR/project"
    printf '%s\t%s\tkey\n' "$legacy" "$BATS_TEST_TMPDIR/project"
  }
  m2t_last_activity() { echo 0; }
  m2t_instance_size() { echo 0; }
  m2t_instance_remove() { echo 'unsafe legacy sweep' >&2; return 99; }
  docker() { :; }
  # Explicit coordinator boundary fixture; real registry, ownership, liveness
  # and SQL deletion are exercised by the dedicated modeled/live suites.
  python3() { printf '%s\n' "$*" >>"$BATS_TEST_TMPDIR/coordinators"; }
  m2t_cmd_gc --idle 0s
  [ "$(wc -l <"$BATS_TEST_TMPDIR/coordinators")" = 2 ]
  grep -q -- '--idle 0' "$BATS_TEST_TMPDIR/coordinators"
  grep -q -- "--legacy-instance $legacy --worktree $BATS_TEST_TMPDIR/project" "$BATS_TEST_TMPDIR/coordinators"
  ! grep -q -- '--legacy-instance m2t-v2-' "$BATS_TEST_TMPDIR/coordinators"
}
