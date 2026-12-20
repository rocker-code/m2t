#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers
setup() {
  common_setup
  wt=$BATS_TEST_TMPDIR/project
  git init -q "$wt"
  mkdir -p "$wt/src/"{app,bin,pub} "$wt/.m2t"
  for file in app/bootstrap.php bin/magento pub/index.php composer.json composer.lock; do
    echo '{}' >"$wt/src/$file"
  done
  cp -r /code/tests/fixtures/e2e "$wt/.m2t/"
  git -C "$wt" add .
  git -C "$wt" -c user.name=test -c user.email=test@example.invalid commit -qm fixture
}

result() {
  local code=$1 reason=$2
  shift 2
  run --separate-stderr "$M2T_BIN" --worktree "$wt" e2e "$@" --json </dev/null
  [ "$status" -eq "$code" ]
  [ "${#stderr}" -lt 1024 ]
  [[ $output$stderr != *sensitive* ]]
  python3 -c '
import json,sys
v=json.load(sys.stdin)
assert v["exit_code"]==int(sys.argv[1]) and (v["error_code"] or "ok")==sys.argv[2]
assert v["base_url"] is None and v["graphql_url"] is None
assert v["state"] == ("stopped" if not v["exit_code"] else "failed")
assert not v["exit_code"] or v["guidance"]
' "$code" "$reason" <<<"$output"
}

@test "all E2E actions close stdin and own bounded JSON before setup" {
  result 0 ok status --sandbox-id one
  result 0 ok down --dry-run --sandbox-id one
  result 0 ok down --yes --sandbox-id one
  result 64 usage down --sandbox-id one
  result 64 usage down --yes --dry-run --sandbox-id one
  result 64 usage status --sandbox-id one --sandbox-id two
  result 64 usage status --sandbox-id '../sensitive'
  result 64 usage up --adapter demo --sandbox-id one --timeout 3601
  result 64 usage seed --sandbox-id one
  result 64 usage reset --sandbox-id one --adapter demo
  result 64 usage sensitive
  [ ! -e "$XDG_STATE_HOME" ]
  result 78 recovery_required reset --sandbox-id one
  result 78 recovery_required seed --sandbox-id one --scenario catalog
  result 78 adapter up --sandbox-id one --adapter missing
  wt=$wt/missing
  result 65 worktree status --sandbox-id one
}

@test "a worktree literally named e2e does not select the command" {
  cd "$BATS_TEST_TMPDIR"
  mv "$wt" e2e
  wt=e2e
  make_worktree "$wt"
  run "$M2T_BIN" --worktree e2e test --config
  [[ $status == 64 && $output == *"--config needs a file"* ]]
  run "$M2T_BIN" --worktree e2e graphql --sandbox-id
  [[ $status == 64 && $output == *"--sandbox-id needs a value"* ]]
  result 0 ok status --sandbox-id one
  run "$M2T_BIN" --worktree=e2e e2e status --sandbox-id one --json
  [[ $status == 0 && $output == *'"stopped"'* ]]
}

@test "E2E status and retirement respect admission and up locks before registration" {
  python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$M2T_BIN" <<'PY'
import contextlib, fcntl, json, subprocess, sys
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import e2e

def before_registration(daemon):
    assert not app.path.exists()
    for args in (["status"], ["down", "--dry-run"], ["down", "--yes"]):
        p = subprocess.run([sys.argv[3], "--worktree", sys.argv[2], "e2e", *args,
                            "--sandbox-id", "one", "--json"], capture_output=True, timeout=5)
        r = json.loads(p.stdout)
        assert p.returncode == r["exit_code"] == 73 and r["error_code"] == "busy", r
        assert r["state"] == "failed" and not r["base_url"] and not r["graphql_url"]
    assert not app.path.exists()

with contextlib.ExitStack() as stack:
    app = e2e.Sandbox({"worktree": sys.argv[2], "adapter": "demo"},
                      {"action": "up", "sandbox_id": "one"}, "", stack)
    with patch.object(e2e.runtime, "daemon", return_value="engine"):
        app.prepare = before_registration
        app.execute()
admission = app.state / "locks" / ("v2-admission-" + app.expected["worktree_id"] + ".lock")
with admission.open("rb") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    before_registration("engine")
PY
  result 0 ok status --sandbox-id one
  result 0 ok down --yes --sandbox-id one
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
}

@test "E2E plain preview includes the selection, both URLs and scoped resources" {
  python3 -IB - "$M2T_SCRIPTS/lib" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from e2e import diagnostic
base="http://127.0.0.1:12345/"
text=diagnostic(dict(action="down",sandbox_id="one",exit_code=0,error_code=None,
    state="ready",guidance=None,base_url=base,graphql_url=base+"graphql",
    preview=dict(resources=10,database=True,containers=["http","relay"])), "unavailable")
for field in ("sandbox=one", "base_url="+base, "graphql_url="+base+"graphql",
              '"resources":10', '"database":true', '"relay"'):
    assert field in text
PY
}

@test "adapter rejects drift, links and unknown fields; never copies protected files" {
  echo 'invalid suite settings' >"$wt/.m2t/config.json"
  python3 -B - "$M2T_SCRIPTS/lib" "$wt" <<'PY'
import sys,json,os,tempfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from e2e_inputs import manifest,snapshot
root=Path(sys.argv[2])
for adapter in ("demo","rancho"):
    raw=(root/f".m2t/e2e/{adapter}/adapter.json").read_text()
    data=manifest(raw)
    for invalid in [raw.replace('"version"', '"version":2,"version"'),
                    json.dumps(dict(data,command="false")),json.dumps(dict(data,version=True)),
                    json.dumps(dict(data,scenarios={"catalog":"../read.php"}))]:
        try: manifest(invalid)
        except ValueError: continue
        raise AssertionError("accepted unsafe adapter")
with tempfile.TemporaryDirectory() as d:
    for path in ["src/auth.json","src/app/etc/env.php","src/.env"]:
        p=root/path
        p.parent.mkdir(exist_ok=True)
        os.mkfifo(p)
    snapshot(root,"demo",Path(d))
    assert not (Path(d)/"src/app/etc/env.php").exists()
PY
  mv "$wt/.m2t/e2e" "$wt/other"
  ln -s "$wt/other" "$wt/.m2t/e2e"
  result 78 adapter up --sandbox-id one --adapter demo
  rm "$wt/.m2t/e2e"
  mv "$wt/other" "$wt/.m2t/e2e"
  echo sensitive >>"$wt/src/bin/magento"
  result 78 adapter up --sandbox-id one --adapter demo
}

@test "E2E timeout covers lock waits and blocked Docker without late ready publication" {
  load_libs
  identity=$(m2t_environment identity e2e "$wt" one)
  name=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])' <<<"$identity")
  mkdir -p "$XDG_STATE_HOME/m2t/locks"
  exec {fd}>"$XDG_STATE_HOME/m2t/locks/$name.lock"
  flock "$fd"
  result 69 timeout up --sandbox-id one --adapter demo --timeout 1
  flock -u "$fd"
  stub_docker 'exec sleep 20'
  result 69 timeout up --sandbox-id one --adapter demo --timeout 1
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
}

@test "E2E helper cleanup cannot replace the first timeout with an ownership failure" {
  run --separate-stderr python3 -IB - "$M2T_SCRIPTS/lib" "$wt" <<'PY'
import signal,sys
sys.path.insert(0,sys.argv[1])
import e2e
def interrupted(self):
    try:
        signal.raise_signal(signal.SIGALRM)
    finally:
        raise RuntimeError("sensitive helper already gone")
e2e.Sandbox.execute=interrupted
sys.argv=["m2t", "", "--worktree",sys.argv[2],"e2e","up","--adapter","demo","--sandbox-id","deadline","--json"]
sys.exit(e2e.main())
PY
  [[ $status == 69 && $output$stderr != *sensitive* ]]
  python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["error_code"]=="timeout" and v["graphql_url"] is None' <<<"$output"
}

@test "host POST ignores proxies, refuses redirect, errors and missing store" {
  python3 -B - "$M2T_SCRIPTS/lib" <<'PY'
import os,socket,subprocess,sys,time
sys.path.insert(0,sys.argv[1])
from e2e_runtime import probe
os.environ['HTTP_PROXY']='http://127.0.0.1:1'
for mode in ("valid","redirect","missing","invalid"):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    server=subprocess.Popen(["php","-S",f"127.0.0.1:{port}","tests/runner/graphql-probe-router.php"],
                            env=dict(os.environ,PROBE_RESPONSE=mode),stderr=subprocess.DEVNULL)
    try:
        time.sleep(.2)
        assert server.poll() is None and probe(port,2)==(mode=="valid")
    finally:
        server.terminate()
        server.wait()
PY
}
