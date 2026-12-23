#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers
setup() {
  common_setup
  wt=$BATS_TEST_TMPDIR/project
  git init -q "$wt"
  mkdir "$wt/.m2t"
  cp -r /code/tests/fixtures/e2e "$wt/.m2t/"
  application src
  commit_fixture
}

application() {
  local app=$wt/$1 file
  mkdir -p "$app/"{app/code/Example/Module,bin,pub}
  for file in app/bootstrap.php bin/magento pub/index.php composer.json composer.lock; do
    echo '{}' >"$app/$file"
  done
}

commit_fixture() {
  git -C "$wt" add .
  git -C "$wt" -c user.name=test -c user.email=test@example.invalid commit -qm fixture
}

@test "E2E selects only the Git owner's application from a module without init or suites" {
  local layout module
  for layout in src . shop/web; do
    application "$layout"
    module="$wt/$layout/app/code/Example/Module"
    mkdir "$module/.m2t"
    echo '{"version":1,"magento_root":"missing"}' >"$module/.m2t/config.json"
    if [[ $layout != src ]]; then
      printf '{"version":1,"magento_root":"./%s/"}\n' "$layout" >"$wt/.m2t/config.json"
    fi
    commit_fixture
    cd "$module"
    python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$layout" <<'PY'
import contextlib, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import e2e
with contextlib.ExitStack() as stack:
    app = e2e.Sandbox({}, {"action": "status", "sandbox_id": "one"}, "", stack)
    assert app.root == Path(sys.argv[2])
    assert e2e.inputs.selection(app.root) == sys.argv[3]
    assert not (app.root / sys.argv[3] / "dev/tests").exists()
PY
    [[ -z $(git status --porcelain) ]]
  done
  echo '{"version":1}' >"$wt/.m2t/config.json"
  commit_fixture
  python3 -IB - "$M2T_SCRIPTS/lib" "$wt" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from e2e_inputs import selection
assert selection(Path(sys.argv[2])) == "src"
PY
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
assert v["version"] == 1 and (not v["exit_code"] or v["guidance"])
if sys.argv[2] == "invalid_config":
    assert "Check magento_root" in v["guidance"] and ".m2t/config.json" in v["guidance"]
' "$code" "$reason" <<<"$output"
}

@test "unused E2E IDs observe the selected layout without provisioning" {
  stub_docker 'exit 1'
  local layout
  for layout in src . shop/web; do
    if [[ $layout != src ]]; then
      application "$layout"
      printf '{"version":1,"magento_root":"%s"}\n' "$layout" >"$wt/.m2t/config.json"
      commit_fixture
    fi
    cd "$wt/$layout/app/code/Example/Module"
    run "$M2T_BIN" e2e status --sandbox-id one --json
    [[ $status == 0 && $output == *'"stopped"'* ]]
    result 0 ok status --sandbox-id one
    result 78 recovery_required seed --sandbox-id one --scenario catalog
    result 78 recovery_required reset --sandbox-id one
    if [[ $layout == src ]]; then mv "$wt/src" "$wt/decoy"; fi
  done
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
  [ ! -e "$XDG_STATE_HOME/m2t/locks" ]
}

@test "invalid E2E selection never falls back to a committed src or provisions" {
  stub_docker 'exit 1'
  application shop/web
  commit_fixture
  local config=$wt/.m2t/config.json value
  ln -s shop "$wt/link"
  for value in 'invalid suite settings: sensitive' '{"version":2}' '{"version":1,"version":1}' \
      '{"version":1,"graphql":{"dump":"../test.sql"}}' '{"version":1,"magento_root":false}' \
      '{"version":1,"magento_root":"missing"}' '{"version":1,"magento_root":"/src"}' \
      '{"version":1,"magento_root":"shop/../src"}' '{"version":1,"magento_root":"link/web"}'; do
    echo "$value" >"$config"
    result 78 invalid_config up --sandbox-id one --adapter demo
  done
  echo '{"version":1,"magento_root":"shop/web"}' >"$config"
  mkdir "$wt/shop/.git"
  result 78 invalid_config up --sandbox-id one --adapter demo
  rmdir "$wt/shop/.git"
  touch "$wt/shop/web/.git"
  result 78 invalid_config up --sandbox-id one --adapter demo
  rm "$config"
  ln -s missing "$config"
  result 78 invalid_config up --sandbox-id one --adapter demo
  result 78 invalid_config status --sandbox-id one
  mv "$wt/.m2t" "$wt/settings"
  ln -s settings "$wt/.m2t"
  result 78 invalid_config up --sandbox-id one --adapter demo
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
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
    assert not (Path(d)/"project/src/app/etc/env.php").exists()
PY
  mv "$wt/.m2t/e2e" "$wt/other"
  ln -s "$wt/other" "$wt/.m2t/e2e"
  result 78 adapter up --sandbox-id one --adapter demo
  rm "$wt/.m2t/e2e"
  mv "$wt/other" "$wt/.m2t/e2e"
  echo sensitive >>"$wt/src/bin/magento"
  result 78 adapter up --sandbox-id one --adapter demo
}

@test "E2E requires all five committed nonempty entry points under the selected root" {
  application shop/web
  echo '{"version":1,"magento_root":"shop/web"}' >"$wt/.m2t/config.json"
  commit_fixture
  stub_docker 'exit 1'
  local file
  for file in composer.json composer.lock app/bootstrap.php bin/magento pub/index.php; do
    git -C "$wt" rm -q --cached "shop/web/$file"
    git -C "$wt" -c user.name=test -c user.email=test@example.invalid commit -qm missing
    result 78 adapter up --sandbox-id one --adapter demo
    : >"$wt/shop/web/$file"
    commit_fixture
    result 78 adapter up --sandbox-id one --adapter demo
    echo '{}' >"$wt/shop/web/$file"
    commit_fixture
  done
  chmod +x "$wt/shop/web/bin/magento"
  result 78 adapter up --sandbox-id one --adapter demo
  [ ! -e "$DOCKER_LOG" ]
}

@test "root snapshot opens only authorized committed files and ignores sibling drift" {
  application .
  echo '{"version":1,"magento_root":"."}' >"$wt/.m2t/config.json"
  local file
  for file in app/code/Example/Module/{composer.json,Model.php} \
      app/etc/{env.php,env.php.template} auth.json .env.local .ssh/config .composer/config.json \
      nginx.conf generated/code.php var/cache vendor/autoload.php pub/{media,static}/asset \
      dev/tests/integration/{tmp/file,etc/install-config-mysql.php} dev/tests/api-functional/fixture \
      db/dump.sql .m2t/e2e/demo/scenarios/extra.php nested/file linked/file local/file; do
    mkdir -p "$wt/$(dirname "$file")"
    echo '{}' >"$wt/$file"
  done
  commit_fixture
  mkdir "$wt/nested/.git"
  touch "$wt/linked/.git"
  application local
  rm "$wt/src/app/bootstrap.php"
  mkfifo "$wt/.env" "$wt/app/code/Example/Module/auth.json"
  python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$BATS_TEST_TMPDIR/staged" <<'PY'
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import e2e_inputs as inputs
root, staged = map(Path, sys.argv[2:])
allowed = {"composer.json", "composer.lock", "app/bootstrap.php", "bin/magento", "pub/index.php",
           "app/code/Example/Module/composer.json", "app/code/Example/Module/Model.php",
           ".m2t/e2e/demo/adapter.json", ".m2t/e2e/demo/scenarios/catalog.php",
           ".m2t/e2e/demo/scenarios/partial.php"}

def guard(event, args):
    if event == "open" and isinstance(args[0], str):
        path = Path(args[0])
        if path.is_relative_to(root) and path != root:
            assert str(path.relative_to(root)) in allowed, path

sys.addaudithook(guard)
_, digest, selected = inputs.snapshot(root, "demo", staged)
assert selected == "."
expected = {("runtime/" if name.startswith(".m2t/") else "project/") + name: name for name in allowed}
assert {str(p.relative_to(staged)) for p in staged.rglob("*") if p.is_file()} == expected.keys()
assert all((staged / target).read_bytes() == (root / name).read_bytes() for target, name in expected.items())
assert inputs.snapshot(root, "demo")[1] == digest
PY
  echo sensitive >>"$wt/app/code/Example/Module/Model.php"
  result 78 adapter up --sandbox-id one --adapter demo
}

@test "both dependency operations see only the selected application at its original directory" {
  application .
  application shop/web
  commit_fixture
  python3 -IB - "$M2T_SCRIPTS/lib" "$wt" <<'PY'
import contextlib, json, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import dependency_revision, e2e

root = Path(sys.argv[2])
image = "sha256:" + "a" * 64
keys = []
class Built(Exception):
    pass

for layout in ("src", ".", "shop/web"):
    (root / ".m2t/config.json").write_text(json.dumps({"version": 1, "magento_root": layout}))
    with contextlib.ExitStack() as stack:
        app = e2e.Sandbox({"worktree": root, "adapter": "demo"},
                          {"action": "up", "sandbox_id": "one"}, "", stack)
        for owner, name, value in [(e2e.runtime, "image", image), (e2e.search_runtime, "resolve", {}),
                                   (e2e.search_service, "require_empty_application", None)]:
            stack.enter_context(patch.object(owner, name, return_value=value))
        store = stack.enter_context(patch.object(e2e.dependency_store, "Store")).return_value
        def describe(project, directory, runner, expected):
            assert project != root and directory == layout and runner == image
            assert {p.relative_to(project) for p in project.rglob("*") if p.is_file()} == {
                Path(layout) / name for name in e2e.inputs.REQUIRED}
            revision = dependency_revision.revision(project, directory, runner, expected["worktree_id"])
            assert revision["inputs"]["composer_directory"] == layout
            keys.append(revision["digest"])
            return dict(revision, use_lock=str(app.state / "use.lock"))
        store.describe.side_effect = describe
        stack.enter_context(patch.object(e2e.shared, "prepare", side_effect=Built))
        try:
            app.prepare("engine")
        except Built:
            pass
        else:
            raise AssertionError("dependency stage was not reached")
        store.describe.assert_called_once()
        store.prepare.assert_called_once_with(*store.describe.call_args.args, keys[-1])
        assert app.read()["magento_root"] == layout
assert len(set(keys)) == 3
PY
}

dump_fixture() {
  local manifest
  manifest=$(grep -lE '"mode"[[:space:]]*:[[:space:]]*"dump"' /code/tests/fixtures/e2e/*/adapter.json)
  dump_adapter=$(basename "$(dirname "$manifest")")
  adapter=.m2t/e2e/$dump_adapter/adapter.json
  original=$manifest
}

@test "fresh and dump packages map only the selected application to /app/src" {
  dump_fixture
  application .
  application shop/web
  mkdir -p "$wt/docker/db"
  echo 'SELECT 1;' >"$wt/docker/db/dump.sql"
  local layout prefix
  for layout in src . shop/web; do
    mkdir -p "$wt/$layout/app/etc"
    echo "template $layout" >"$wt/$layout/app/etc/env.php.template"
    printf '{"version":1,"magento_root":"%s"}\n' "$layout" >"$wt/.m2t/config.json"
    prefix=$layout/
    if [[ $layout == . ]]; then prefix=; fi
    sed "s|src/app/etc|${prefix}app/etc|" "$original" >"$wt/$adapter"
    commit_fixture
    python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$layout" "$dump_adapter" <<'PY'
import sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import e2e_inputs as inputs
root, layout = Path(sys.argv[2]), sys.argv[3]
for adapter in ("demo", sys.argv[4]):
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        value, _, selected = inputs.snapshot(root, adapter, stage)
        assert selected == layout
        runtime = inputs.package(stage, selected)
        expected = {f"src/{name}" for name in inputs.REQUIRED}
        prefix = f".m2t/e2e/{adapter}/"
        expected.add(prefix + "adapter.json")
        expected.update(prefix + name for name in value["scenarios"].values())
        if value["install"]["mode"] == "dump":
            expected.update(inputs.INSTALL.values())
            assert (runtime / inputs.INSTALL["template"]).read_text().strip() == f"template {layout}"
            assert (runtime / inputs.INSTALL["dump"]).read_text().strip() == "SELECT 1;"
        assert {str(p.relative_to(runtime)) for p in runtime.rglob("*") if p.is_file()} == expected
        assert not any(p.is_file() for p in (stage / "project").rglob("*"))
with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp)
    inputs.snapshot(root, "demo", stage)
    (stage / "runtime/src").mkdir()
    try: inputs.package(stage, layout)
    except ValueError: pass
    else: raise AssertionError("overwrote a conflicting runtime directory")
PY
  done
}

@test "declared installation files cannot cross protected, linked or sibling directories" {
  stub_docker 'exit 1'
  application shop/web
  echo '{"version":1,"magento_root":"shop/web"}' >"$wt/.m2t/config.json"
  local path
  dump_fixture
  mkdir -p "$wt/shop/web/app/etc"
  echo template >"$wt/shop/web/app/etc/env.php.template"
  ln -s fixtures "$wt/link"
  for path in src/db shop/web/var shop/web/pub/media vendor/db fixtures link; do
    mkdir -p "$wt/$path"
    echo 'SELECT 1;' >"$wt/$path/dump.sql"
    sed "s|docker/db|$path|;s|src/app/etc|shop/web/app/etc|" \
      "$original" >"$wt/$adapter"
    commit_fixture
    if [[ $path == fixtures ]]; then touch "$wt/fixtures/.git"; fi
    result 78 adapter up --sandbox-id one --adapter "$dump_adapter"
    if [[ $path == fixtures ]]; then rm "$wt/fixtures/.git"; fi
  done
  mkdir -p "$wt/docker/db" "$wt/src/app/etc"
  echo template >"$wt/src/app/etc/env.php.template"
  echo 'SELECT 1;' >"$wt/docker/db/dump.sql"
  cp "$original" "$wt/$adapter"
  commit_fixture
  rm "$wt/src/bin/magento"
  result 78 adapter up --sandbox-id one --adapter "$dump_adapter"
  [ ! -e "$DOCKER_LOG" ]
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
