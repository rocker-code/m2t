#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load ../cli/helpers

e2e_project() {
  common_setup
  wt=$BATS_TEST_TMPDIR/project
  git init -q "$wt"
  mkdir -p "$wt/src/"{app,bin,pub} "$wt/.m2t" "$wt/shop"
  local file
  for file in app/bootstrap.php bin/magento pub/index.php composer.json composer.lock; do
    echo '{}' >"$wt/src/$file"
  done
  cp -r "$wt/src" "$wt/shop/web"
  cp -r /code/tests/fixtures/e2e "$wt/.m2t/"
  git -C "$wt" add .
  git -C "$wt" -c user.name=test -c user.email=test@example.invalid commit -qm fixture
}

register() {
  python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$@" <<'PY'
import contextlib, fcntl, hashlib, sys
sys.path.insert(0, sys.argv[1])
import e2e
with contextlib.ExitStack() as stack:
    app = e2e.Sandbox({"worktree": sys.argv[2], "adapter": "demo"},
                      {"action": "up", "sandbox_id": sys.argv[3]}, "", stack)
    app.lock("v2-admission-" + app.expected["worktree_id"], fcntl.LOCK_SH)
    app.lock(app.expected["name"], fcntl.LOCK_EX)
    e2e.environment.ensure(app.state, app.expected)
    e2e.db.atomic_json(app.path / "database.json", {"environment": app.expected})
    app.baseline.write_bytes(b"installed")
    _, fingerprint = app.inputs()
    app.record = dict(version=1, environment=app.expected["digest"], adapter="demo", inputs=fingerprint,
                      daemon="engine", runner="image", search={"desired": {}}, generation="a"*32,
                      resources=[dict(kind="container", role="http", id="listener-" + app.job)],
                      port=int(sys.argv[4]), baseline=e2e.checksum(app.baseline))
    if sys.argv[3] == "legacy":
        digest = hashlib.sha256()
        for name, (mode, _) in sorted(e2e.inputs.tracked(app.root).items()):
            if name.startswith(("src/", ".m2t/e2e/demo/")):
                digest.update(name.encode() + b"\0" + mode.encode() + hashlib.sha256((app.root / name).read_bytes()).digest())
        assert digest.hexdigest() == fingerprint
    else:
        app.record["magento_root"] = app.magento_root
    app.publish("ready")
    print(app.path)
PY
}

# Exercise JSON, locks, real installation records and source checks with simulated services.
sandbox() {
  run --separate-stderr python3 -IB - "$M2T_SCRIPTS/lib" "$wt" "$@" <<'PY'
import os, sys
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, sys.argv[1])
import e2e
fault = os.environ.get("FAULT")
root = Path(sys.argv[2])
def switch():
    (root / ".m2t/config.json").write_text('{"version":1,"magento_root":"shop/web"}')

e2e.runtime.daemon = lambda: "engine"
e2e.runtime.image = lambda source: "image"
e2e.search_runtime.resolve = lambda *args: {}
e2e.runtime.verify_vendor = lambda *args, **kwargs: True
e2e.runtime.verify = lambda *args: None
e2e.lifecycle.inspected = lambda *args: {"State": {"Running": True}}
e2e.runtime.probe = lambda *args: True
def check(self, operation):
    assert operation == "check"
e2e.Sandbox.runner = check
if fault == "copy":
    checked = e2e.inputs.checked
    def copy(*args):
        data = checked(*args)
        if args[2] == "src/composer.json" and args[3]:
            switch()
        return data
    e2e.inputs.checked = copy
elif fault == "install":
    e2e.search_service.require_empty_application = lambda *args: None
    store = Mock()
    store.describe.return_value = dict(use_lock=os.environ["XDG_STATE_HOME"] + "/use.lock", digest="key")
    store.prepare.return_value = dict(digest="key", volume="vendor")
    e2e.dependency_store.Store = lambda state: store
    e2e.shared.prepare = lambda *args: {"name": "shared"}
    e2e.db.provision = lambda *args: None
    e2e.runtime.compose = lambda *args: (["docker", "compose"], os.environ)
    e2e.runtime.resources = lambda *args: [dict(kind="container", role="runner", id="runner")]
    e2e.runtime.topology = lambda *args, **kwargs: 12345
    e2e.search_service.check = lambda *args, **kwargs: {}
    def install(self, operation, *args):
        assert (operation, *args) == ("prepare", "fresh", "", "")
        switch()
    e2e.Sandbox.runner = install
elif fault == "probe":
    e2e.runtime.probe = lambda *args: switch() or True
elif fault == "verify":
    e2e.runtime.verify = lambda *args: switch()
elif fault == "unexpected":
    def crash(*args):
        raise RuntimeError("sensitive" * 4096)
    e2e.runtime.verify = crash
if sys.argv[4] == "down":
    job = sys.argv[3]
    listener = "listener-" + job
    # Keep the real catalog selection, daemon, resource and receipt checks.
    e2e.lifecycle.docker = lambda *args: ""
    e2e.lifecycle.application = lambda expected, **kwargs: [
        dict(kind="container", role="http", id="unknown" if fault == "resource" else listener)]
    if fault == "daemon":
        e2e.runtime.daemon = lambda: "other"
    events = []
    def database(state, path, expected, record):
        if fault == "database":
            raise ValueError("unverified database")
        assert expected["identity"]["job"] == job
        events.append("verified")
    def stop(*args):
        assert args == ("stop", "-t", "10", listener)
        events.append("stopped")
    def remove(state, plan):
        entry, = plan["records"]
        assert events == ["verified", "stopped"] and entry["database"]
        assert entry["environment"]["identity"]["job"] == job
        directory = state / "environments-v2" / entry["environment"]["name"]
        directory.rename(state / ("removed-" + job))
    e2e.runtime.database = database
    e2e.shared.docker = stop
    e2e.lifecycle.inspected = lambda *args: {"State": {"Running": "stopped" not in events}}
    e2e.lifecycle.remove = remove
sys.argv = ["m2t", "", "--worktree", sys.argv[2], "e2e", *sys.argv[4:], "--sandbox-id", sys.argv[3], "--json"]
sys.exit(e2e.main())
PY
}

@test "a switch during copying or installation cannot publish a reusable sandbox" {
  e2e_project
  stub_docker 'if [[ $1 == exec ]]; then tar -tf - >"$BATS_TEST_TMPDIR/package"; fi'
  FAULT=copy sandbox copying up --adapter demo
  failed incompatible
  [ ! -e "$XDG_STATE_HOME/m2t/environments-v2" ]
  [ ! -e "$DOCKER_LOG" ]
  rm "$wt/.m2t/config.json"
  FAULT=install sandbox installing up --adapter demo
  failed incompatible
  grep -Fx './src/app/bootstrap.php' "$BATS_TEST_TMPDIR/package"
  grep -Fx './.m2t/e2e/demo/scenarios/catalog.php' "$BATS_TEST_TMPDIR/package"
  python3 -B - "$XDG_STATE_HOME/m2t/environments-v2" <<'PY'
import json, sys
from pathlib import Path
journal, = Path(sys.argv[1]).glob("*/e2e.json")
record = json.loads(journal.read_text())
assert record["phase"] == "failed" and record["magento_root"] == "src"
assert "baseline" not in record and not (journal.parent / "installed.tar").exists()
PY
}

@test "a late switch withholds URLs and preserves existing data; diagnostics stay private" {
  e2e_project
  local target before
  target=$(register bound 12345)
  before=$(sha256sum "$target"/{e2e.json,installed.tar})
  stub_docker 'exit 1'
  FAULT=probe sandbox bound up --adapter demo
  failed incompatible
  rm "$wt/.m2t/config.json"
  FAULT=probe sandbox bound seed --scenario catalog
  failed incompatible
  rm "$wt/.m2t/config.json"
  FAULT=verify sandbox bound reset
  failed incompatible
  rm "$wt/.m2t/config.json"
  FAULT=unexpected sandbox bound up --adapter demo
  failed unexpected
  [[ $output == *'Withhold both URLs'* && $output == *'preserve the sandbox'* ]]
  [ ! -e "$DOCKER_LOG" ]
  [[ $(sha256sum "$target"/{e2e.json,installed.tar}) == "$before" ]]
}

failed() {
  [ "$status" -eq "${2:-78}" ]
  [[ ${#stderr} -lt 1024 && ${#output} -lt 1024 && $output$stderr != *sensitive* ]]
  python3 -c '
import json,sys
r=json.load(sys.stdin)
assert r["version"]==1 and r["exit_code"]==int(sys.argv[2]) and r["error_code"]==sys.argv[1], r
assert r["result"]=="error" and r["state"]=="failed" and r["guidance"]
assert r["base_url"] is None and r["graphql_url"] is None
' "$1" "$status" <<<"$output"
}

@test "bound and legacy IDs reject identical files at a different root before mutation" {
  e2e_project
  local id target before
  for id in legacy bound; do
    target=$(register "$id" 12345)
    before=$(sha256sum "$target"/{e2e.json,installed.tar})
    sandbox "$id" up --adapter demo
    [[ $status == 0 && $output == *'127.0.0.1:12345/graphql'* ]]
    echo '{"version":1,"magento_root":"shop/web"}' >"$wt/.m2t/config.json"
    sandbox "$id" up --adapter demo
    failed incompatible
    sandbox "$id" status
    failed incompatible
    sandbox "$id" seed --scenario catalog
    failed incompatible
    sandbox "$id" reset
    failed incompatible
    [[ $(sha256sum "$target"/{e2e.json,installed.tar}) == "$before" ]]
    echo '{"version":1,"magento_root":"./src/"}' >"$wt/.m2t/config.json"
    sandbox "$id" status
    [[ $status == 0 && $output == *'127.0.0.1:12345/graphql'* ]]
  done
}

@test "verified previews survive invalid selections and only the authorized ID is retired" {
  e2e_project
  local target neighbor before peer fd fault config=$wt/.m2t/config.json
  target=$(register bound 12345)
  before=$(sha256sum "$target"/{e2e.json,installed.tar})
  echo '{"version":1,"magento_root":"shop/web"}' >"$config"
  neighbor=$(register other 23456)
  peer=$(sha256sum "$neighbor"/{e2e.json,installed.tar})
  sandbox bound down --dry-run
  failed incompatible
  [[ $output == *'"containers": ["http"]'* && $output == *'"database": true'* ]]
  sandbox bound down
  failed usage 64
  exec {fd}>"$XDG_STATE_HOME/m2t/locks/${target##*/}.lock"
  flock "$fd"
  sandbox bound down --yes
  failed busy 73
  flock -u "$fd"
  for fault in daemon resource database; do
    FAULT=$fault sandbox bound down --yes
    failed ownership
  done
  [[ $(sha256sum "$target"/{e2e.json,installed.tar}) == "$before" ]]
  sandbox bound down --yes
  [[ $status == 0 && $output == *'"stopped"'* && ! -e $target ]]
  sandbox bound down --yes
  [[ $status == 0 && $output == *'"stopped"'* ]]
  sandbox other status
  [[ $status == 0 && $output == *'127.0.0.1:23456/graphql'* ]]
  echo sensitive >"$config"
  sandbox other down --dry-run
  failed invalid_config
  [[ $output == *'"containers": ["http"]'* && $output == *'"database": true'* ]]
  [[ $(sha256sum "$neighbor"/{e2e.json,installed.tar}) == "$peer" ]]
  sandbox other down --yes
  [[ $status == 0 && $output == *'"stopped"'* && ! -e $neighbor ]]
  sandbox other down --yes
  [[ $status == 0 && $output == *'"stopped"'* ]]
}

@test "E2E dump rendering uses its independent placeholder and original domain" {
  cd "$BATS_TEST_TMPDIR"
  mkdir .m2t
  echo invalid >.m2t/config.json
  sed 's/@TEST_KEY@/${MAGENTO_CRYPT_KEY}/' /code/skills/m2t-integration-tests/scripts/templates/env.php.template >fixture.php
  M2T_DB_HOST=db M2T_DB_NAME=owned M2T_DB_USER=fixture M2T_DB_PASSWORD=test \
    php /m2t/bin/m2t-render-env.php e2e fixture.php rendered.php
  php -r '$e=require "rendered.php"; exit((int)($e["downloadable_domains"]!==["magento.test"] ||
    !str_starts_with($e["crypt"]["key"],"base64:") || $e["db"]["connection"]["default"]["dbname"]!=="owned"));'
  [ "$(stat -c %a rendered.php)" = 600 ]
}

@test "E2E baseline attests SQL and search and rejects changed proof before restore" {
  state=$BATS_TEST_TMPDIR/state
  mkdir -m 700 "$state"
  source /m2t/bin/m2t-graphql-baseline.sh
  dbdump() { echo 'CREATE TABLE test (id INT);'; }
  m2t-search-digest() { printf '%064d\n' 1; }
  m2t_graphql_capture_baseline
  baseline_valid
  echo 'mutation' >>"$state/baseline.sql"
  ! baseline_valid
  m2t_graphql_capture_baseline
  printf '%064d\n' 2 >"$state/search.sha256"
  ! baseline_valid
}

@test "compatible up never imports, installs or reindexes; mismatch fails before runner work" {
  python3 -B - "$BATS_TEST_TMPDIR" <<'PY'
import contextlib,os,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,"/code/skills/m2t-integration-tests/scripts/lib")
import e2e
root=Path(sys.argv[1])
os.environ["XDG_STATE_HOME"]=str(root)
project=root/"app"
project.mkdir()
e2e.subprocess.run(["git","init","-q",project],check=True)
with contextlib.ExitStack() as stack:
    app=e2e.Sandbox({"worktree":project,"adapter":"demo"},{"action":"up","sandbox_id":"one"},"",stack)
    e2e.environment.ensure(app.state,app.expected)
    app.baseline.write_bytes(b"installed")
    app.record=dict(version=1,environment=app.expected["digest"],adapter="demo",inputs="source",
                    runner="image",daemon="engine",search={"desired":{}},generation="a"*32,
                    resources=[],baseline=e2e.checksum(app.baseline))
    app.publish("ready")
    for module,func,value in [(e2e.runtime,"image","image"),(e2e.runtime,"daemon","engine"),
                              (e2e.search_runtime,"resolve",{}),(e2e.runtime,"verify",None),(e2e.runtime,"verify_vendor",True),
                              (e2e.composer_credentials,"read_fixed",None),(app,"ready",None)]:
        stack.enter_context(patch.object(module,func,return_value=value))
    app.inputs=lambda: ({},"source")
    app.select=lambda: None
    calls=[]
    app.runner=calls.append
    app.execute()
    assert calls==["check"]
    app.lock=lambda *args:True
    for change,expected in (("source","incompatible"),("baseline","recovery_required")):
        if change=="source": app.inputs=lambda: ({},"other")
        else: app.baseline.write_bytes(b"corrupt")
        try: app.execute()
        except e2e.Failure as exc: assert exc.reason==expected
        else: raise AssertionError("stale reuse")
        assert calls==["check"]
    app.action="down"
    app.options["dry-run"]=True
    plan={"records":[{"database":True}],"resources":[]}
    with patch.object(e2e.lifecycle,"plan",return_value=plan):
        try: app.execute()
        except e2e.Failure as exc: assert exc.reason=="recovery_required"
        else: raise AssertionError("preview advertised a corrupt baseline")
        assert app.result["preview"]["database"] and calls==["check"]
        app.baseline.write_bytes(b"installed")
        app.inputs=lambda: ({},"source")
        app.execute()
        assert calls==["check","check"]
PY
}
