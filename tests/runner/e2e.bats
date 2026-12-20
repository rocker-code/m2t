#!/usr/bin/env bats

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
