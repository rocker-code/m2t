#!/usr/bin/env bats
# Functional identity is deliberately distinct from integration and from other CI jobs.

bats_require_minimum_version 1.5.0
load helpers

@test "service verification consumes a private record on stdin and rejects file arguments" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import io, sys
sys.path.insert(0, sys.argv[1])
import runtime_environment as runtime
runtime.identity = lambda *args: {}
runtime.verify = lambda expected: None
seen = []
runtime.service_versions = lambda expected, database: seen.append(database)
sys.argv = ["runtime_environment.py", "--worktree", ".", "--scope", "integration", "--verify-services"]
for bad in ("", "[]", "{}", '{"container":42}'):
    sys.stdin = io.StringIO(bad)
    assert runtime.main() == 78
assert not seen
sys.stdin = io.StringIO('{"container":"abc123"}')
assert runtime.main() == 0 and seen == ["abc123"]
PY
  run -2 python3 -B "$M2T_HOME/lib/runtime_environment.py" --worktree . --scope integration --infrastructure unused
  [[ $output == *"unrecognized arguments"* ]]
}

@test "service probes require the selected image and exact version components" {
  python3 -B - "$M2T_HOME/lib" <<'PY'
import json, os, sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import runtime_environment as runtime

container = "a" * 64
image = "sha256:" + "b" * 64
runtime.docker = lambda command, *args: container if command == "ps" else image
def probe(command, **kwargs):
    assert command[:3] == ["docker", "exec", container]
    assert kwargs["timeout"] == 15 and kwargs["check"]
    return SimpleNamespace(stdout=output)
runtime.subprocess.run = probe
for role, version, good, bad in [
    ("db", "11.8", "mariadbd Ver 11.8.6-MariaDB", "11.80.6"),
    ("amqp", "4.3", "4.3.9", "4.30.0"),
    ("cache", "9", "Valkey server v=9.2.2", "v=8.1.12"),
    ("search", "3", '{"version":{"number":"3.10.0"}}', '{"version":{"number":"30.1"}}'),
]:
    for selected, output, valid in [(image, good, True), (image, bad, False), ("wrong", good, False)]:
        os.environ["M2T_SUITE_RUNTIME"] = json.dumps({
            "images": {role: {"id": selected}}, "versions": {role: version}})
        try:
            runtime.service_versions({"digest": "test"}, container)
        except ValueError:
            assert not valid
        else:
            assert valid
PY
}

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt
}

@test "same canonical checkout and token select the same functional instance" {
  m2t_select_graphql_instance run-123-attempt-1
  first=$M2T_INSTANCE
  [[ $first == m2t-gql-* ]]
  [ "$first" != "$(m2t_instance_name "$M2T_WORKTREE")" ]
  m2t_select_graphql_instance run-123-attempt-1
  [ "$first" = "$M2T_INSTANCE" ]
}

@test "the same checkout with different jobs has different mutable instance names" {
  m2t_select_graphql_instance run-123-attempt-1
  first=$M2T_INSTANCE
  m2t_select_graphql_instance run-123-attempt-2
  [ "$first" != "$M2T_INSTANCE" ]
  [ "${#M2T_INSTANCE}" -le 63 ]
}

@test "runtime switches retain independently addressable database and application generations" {
  make_initialized_worktree "$M2T_WORKTREE_ARG"
  python3 - "$M2T_HOME/lib" "$M2T_WORKTREE_ARG" "$XDG_STATE_HOME" <<'PY'
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import environment
root, state = map(Path, sys.argv[2:])
state.mkdir()
def select(runner, engine, job="job1"):
    os.environ["M2T_SUITE_RUNTIME"] = json.dumps({
        "images": {"db": {"id": "sha256:" + engine * 64}, "runner": {"id": runner}}})
    record = environment.identity(root, "graphql", job, "src")
    environment.ensure(state, record)
    return record
first = select("php85", "a")
old = select("php83", "b")
pair = select("php84", "a")
peer = select("php85", "a", "job2")
assert first == select("php85", "a")
try:
    environment.selected_database(state, first, "src")
except ValueError:
    pass
else:
    raise AssertionError("ambiguous generation selected")
(root/"src/composer.lock").write_text('{"packages":[]}')
changed = select("php85", "a")
for key in ("name", "account", "database"):
    assert len({item[key] for item in (first, old, pair, peer, changed)}) == 5
assert len(environment.list_owned(state, root)["records"]) == 5
assert environment.selected_database(state, first, "src") == changed
PY
}

@test "invalid identity is rejected before docker is touched" {
  for token in '../other' '/root' '*bad' 'a b' '=bad'; do
    run --separate-stderr m2t_select_graphql_instance "$token"
    [ "$status" -eq 64 ]
    [[ "$stderr" == *"--sandbox-id"* ]]
  done
  long=$(printf '%0129d' 1)
  run m2t_select_graphql_instance "$long"
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "functional instance lock reports busy with no-wait" {
  m2t_select_graphql_instance job-1
  exec {fd}>>"$(m2t_state_dir)/locks/$M2T_INSTANCE.lock"
  flock -x "$fd"
  run --separate-stderr bash -c '
    source /code/skills/m2t-integration-tests/scripts/lib/common.sh
    source /code/skills/m2t-integration-tests/scripts/lib/worktree.sh
    source /code/skills/m2t-integration-tests/scripts/lib/lock.sh
    m2t_lock_instance "$1" 1
  ' _ "$M2T_INSTANCE"
  [ "$status" -eq 73 ]
  [[ "$stderr" == *"busy"* ]]
  exec {fd}>&-
}

@test "reset delegates explicit scoped consent to the exact lifecycle coordinator" {
  m2t_cmd_down() { printf '%s\n' "$@" >"$BATS_TEST_TMPDIR/selection"; }
  m2t_cmd_reset --scope graphql --sandbox-id job-1
  [ "$(cat "$BATS_TEST_TMPDIR/selection")" = $'--yes\n--scope\ngraphql\n--sandbox-id\njob-1' ]
  m2t_cmd_reset
  [ "$(cat "$BATS_TEST_TMPDIR/selection")" = $'--yes\n--scope\nintegration' ]
}

@test "down selects exact functional job and rejects job token without functional scope" {
  stub_docker 'exit 0'
  M2T_TMP=$BATS_TEST_TMPDIR/scratch
  mkdir "$M2T_TMP"
  for job in job-1 job-2; do
    python3 -I "$M2T_HOME/lib/environment.py" ensure --state "$XDG_STATE_HOME/m2t" \
      --worktree "$M2T_WORKTREE_ARG" --scope graphql --job "$job" >/dev/null
  done
  m2t_cmd_down --scope graphql --sandbox-id job-2 --yes
  run python3 -I "$M2T_HOME/lib/environment.py" verify --state "$XDG_STATE_HOME/m2t" \
    --worktree "$M2T_WORKTREE_ARG" --scope graphql --job job-1
  [ "$status" = 0 ]
  run python3 -I "$M2T_HOME/lib/environment.py" verify --state "$XDG_STATE_HOME/m2t" \
    --worktree "$M2T_WORKTREE_ARG" --scope graphql --job job-2
  [ "$status" != 0 ]
  [ "$(find "$XDG_STATE_HOME/m2t/removed-environments-v2" -name ownership.json | wc -l)" = 1 ]
  run --separate-stderr m2t_cmd_down --sandbox-id job-1
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"requires GraphQL"* ]]
  run --separate-stderr m2t_cmd_down --scope graphql --sandbox-id=
  [ "$status" -eq 64 ]
}

@test "gc skips a locked GraphQL job without touching the other job at the same path" {
  python3 -B - "$M2T_HOME/lib" "$M2T_WORKTREE_ARG" "$XDG_STATE_HOME/m2t" <<'PY'
from pathlib import Path
import fcntl
import os
import sys
sys.path.insert(0, sys.argv[1])
import environment
import environment_lifecycle as lifecycle
import lifecycle_gc as gc
worktree, state = sys.argv[2], Path(sys.argv[3])
state.mkdir(parents=True)
environment.private_directory(state / "locks")
busy = lifecycle.legacy_name(worktree, "graphql", "job-busy")
idle = lifecycle.legacy_name(worktree, "graphql", "job-idle")
groups = [{"project": name, "worktree": worktree, "scope": "graphql", "job": job, "resources": []}
          for name, job in ((busy, "job-busy"), (idle, "job-idle"))]
seen = []
gc.lifecycle.legacy_resources = lambda *args: groups
gc.lifecycle.external_references = lambda values: None
gc.lifecycle.remove = lambda state, snapshot: seen.append(snapshot) or {}
fd = os.open(state / "locks" / (busy + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
fcntl.flock(fd, fcntl.LOCK_EX)
try:
    try: gc.collect_legacy(state, busy, worktree)
    except BlockingIOError: pass
    else: raise AssertionError("locked legacy job admitted")
    assert not seen
    gc.collect_legacy(state, idle, worktree)
    assert len(seen) == 1 and seen[0]["legacy"] == [groups[1]]
finally:
    os.close(fd)
PY
}
