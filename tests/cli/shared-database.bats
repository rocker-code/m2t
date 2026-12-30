#!/usr/bin/env bats

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "shared database template has independent ownership and durable private topology" {
  export M2T_SHARED_DB_ID=$(printf '%064d' 1)
  export M2T_SHARED_DB_CONFIG=$(printf '%064d' 2)
  export M2T_SHARED_DB_IMAGE=sha256:$(printf '%064d' 3)
  export M2T_SHARED_DB_PROJECT=m2t-shared-test
  export M2T_SHARED_DB_PASSWORD_FILE=$BATS_TEST_TMPDIR/secret
  printf 'test-only\n' >"$M2T_SHARED_DB_PASSWORD_FILE"
  python3 - "$M2T_HOME/compose/shared-database.yaml" <<'PY'
from pathlib import Path
import sys
text = "\n".join(line for line in Path(sys.argv[1]).read_text().splitlines() if not line.lstrip().startswith("#"))
assert "m2t.instance:" not in text
assert "ports:" not in text
assert "tmpfs:" not in text
assert "restart: unless-stopped" in text
assert "internal: true" in text
assert "data:/var/lib/mysql" in text
assert "healthcheck.sh" in text
assert "MARIADB_ROOT_PASSWORD:" not in text
assert "MARIADB_ROOT_PASSWORD_FILE:" in text
assert "--innodb_flush_log_at_trx_commit=1" in text
PY
}

@test "shared compatibility identity is daemon scoped and rejects conflicting record" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import shared_database as shared
root = Path(sys.argv[2])
image = "sha256:" + "1" * 64
first = shared.expected_record(root, "daemon-a", image)
second = shared.expected_record(root, "daemon-b", image)
assert first["name"] != second["name"]
changed = shared.expected_record(root, "daemon-a", "sha256:" + "2" * 64)
assert first["name"] == changed["name"]
assert first["config_digest"] != changed["config_digest"]
other = changed["configuration"]["image"]
engines = [shared.expected_record(root, "daemon-a", key, key) for key in (image, other)]
assert len({record["name"] for record in [first, *engines]}) == 3
base = root / "infrastructure"
base.mkdir(mode=0o700)
shared.resources = lambda record: {"container": [], "volume": [], "network": []}
path = shared.create_record(base, first)
before = (path / "root-password").read_bytes()
assert shared.create_record(base, first) == path
try:
    shared.create_record(base, changed)
except ValueError:
    pass
else:
    raise AssertionError("incompatible configuration accepted")
assert (path / "root-password").read_bytes() == before
PY
}

@test "shared database refuses resources without provenance and never regenerates lost secret" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import shared_database as shared
root = Path(sys.argv[2])
record = shared.expected_record(root, "daemon", "sha256:" + "1" * 64)
base = root / "infrastructure"
base.mkdir(mode=0o700)
shared.resources = lambda record: {"container": [], "volume": ["foreign"], "network": []}
try:
    shared.create_record(base, record)
except ValueError:
    pass
else:
    raise AssertionError("foreign resources adopted")
assert not (base / record["name"]).exists()
shared.resources = lambda record: {"container": [], "volume": [], "network": []}
path = shared.create_record(base, record)
(path / "root-password").unlink()
try:
    shared.create_record(base, record)
except FileNotFoundError:
    pass
else:
    raise AssertionError("lost secret regenerated")
assert not (path / "root-password").exists()
PY
}

@test "existing shared selection is read-only refuses stopped or foreign service and never reads root credential contents" {
  python3 -B - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import shared_database as shared
root = Path(sys.argv[2]) / "lookup-state"
root.mkdir(mode=0o700)
record = shared.expected_record(root, "fixture-daemon", "sha256:" + "1" * 64)
base = root / "shared-infrastructure-v2"
base.mkdir(mode=0o700)
private = base / record["name"]
private.mkdir(mode=0o700)
ownership = private / "ownership.json"
ownership.write_text(json.dumps(record))
ownership.chmod(0o600)
secret = private / "root-password"
secret.write_text("excluded-unreadable-root-credential")
secret.chmod(0o000)
labels = shared.labels(record)
container = {
    "Config": {"Labels": {**labels, "com.docker.compose.project": record["name"],
                          "com.docker.compose.service": "db"}, "Cmd": shared.SERVER_ARGUMENTS},
    "Image": record["configuration"]["image"],
    "HostConfig": {"PortBindings": {}, "RestartPolicy": {"Name": "unless-stopped"}},
    "Mounts": [{"Destination": "/var/lib/mysql", "Type": "volume", "Name": record["name"] + "-data"}],
    "State": {"Status": "running", "Health": {"Status": "healthy"}},
}
calls = []
def docker(*args):
    calls.append(args)
    if args[0] == "info":
        return "fixture-daemon"
    if args[:2] == ("volume", "ls"):
        return record["name"] + "-data"
    if args[:2] == ("network", "ls"):
        return record["name"] + "-network"
    if args[0] == "ps":
        return "2" * 64
    if args[0] == "inspect":
        return json.dumps([container])
    if args[:2] == ("volume", "inspect"):
        return json.dumps([{"Labels": labels}])
    if args[:2] == ("network", "inspect"):
        return json.dumps([{"Labels": labels, "Internal": True}])
    raise AssertionError("mutation attempted: " + repr(args))
shared.docker = docker
def tree():
    return [(str(p.relative_to(root)), p.lstat().st_mode, p.lstat().st_mtime_ns, p.lstat().st_size)
            for p in sorted(root.rglob("*"))]
before = tree()
assert shared.existing(root)["container"] == "2" * 64
assert tree() == before
container["State"] = {"Status": "exited"}
try:
    shared.existing(root)
except RuntimeError:
    pass
else:
    raise AssertionError("stopped database accepted/start attempted")
assert shared.existing(root, require_running=False)["observed_state"]["Status"] == "exited"
container["Config"]["Labels"]["m2t.infrastructure"] = "foreign"
try:
    shared.existing(root, require_running=False)
except ValueError:
    pass
else:
    raise AssertionError("foreign shared service adopted")
assert tree() == before
assert not any(args[0] in ("run", "pull", "create", "start", "compose") for args in calls)
secret.chmod(0o600)
PY
}
