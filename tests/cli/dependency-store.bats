#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  export PYTHONDONTWRITEBYTECODE=1
  make_worktree "$BATS_TEST_TMPDIR/project"
}

@test "selected application controls dependency reuse and local Composer inputs across roots" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
base = Path(sys.argv[2])
root = base / "selection"
package = root / "packages/shared"
package.mkdir(parents=True)
(package / "composer.json").write_text('{"name":"fixture/shared","version":"1.0.0"}')
(package / "input").write_text("local")
store = dep.Store(base / "state", daemon="fixture", reuse_legacy_cache=False)
image = "sha256:" + "1"*64
records = {}
store.cached = lambda description, image: records.get(description["digest"])
def build(root, directory, image, expected, description, checkpoint):
    key = description["digest"]
    output = base / key
    dep.snapshot(root, root / directory, output)
    app = output / directory
    subprocess.run(["composer", "install", "--quiet", "--no-interaction"], cwd=app, check=True,
                   env=dict(os.environ, COMPOSER_MIRROR_PATH_REPOS="1", COMPOSER_DISABLE_NETWORK="1"))
    assert (app / "vendor/fixture/shared/input").read_text() == "local"
    assert (app / "vendor/script-output").read_text() == directory
    records[key] = {"volume":"fixture-"+key, "token":key[:32]}
    return records[key]
store.build = build
for directory in ("src", ".", "backend/magento"):
    app = root / directory
    app.mkdir(parents=True, exist_ok=True)
    (app / "composer.json").write_text(json.dumps({
        "name":"fixture/app","require":{"fixture/shared":"1.0.0"},
        "repositories":[{"type":"path","url":os.path.relpath(package,app)},{"packagist.org":False}],
        "scripts":{"post-install-cmd":"@php read.php"}}))
    (app / "read.php").write_text("<?php copy('versioned.txt','vendor/script-output');")
    (app / "versioned.txt").write_text(directory)
    subprocess.run(["composer","update","--quiet","--no-install","--no-interaction"], cwd=app,check=True)
    for scope in ("unit","integration","graphql"):
        expected = environment.identity(root, scope, "", directory)
        environment.ensure(store.state,expected)
        key = store.describe(root,directory,image,expected)["digest"]
        result = store.prepare(root,directory,image,expected,key)
        assert result["cache_hit"] == (scope != "unit")
        assert store.prepare(root,directory,image,expected,key)["cache_hit"]
    (app / "read.php").write_text("<?php // changed")
    assert store.describe(root,directory,image,expected)["digest"] != key
assert len(records)==3
PY
}

@test "vendor receives the configured directory even with a competing src" {
  cd "$BATS_TEST_TMPDIR/project"
  make_application backend/magento
  mkdir -p .m2t
  echo '{"version":1,"magento_root":"backend/magento"}' >.m2t/config.json
  m2t_select_worktree
  m2t_ensure_dependencies() { [ "$2" = backend/magento ]; }
  m2t_ensure_vendor "$M2T_WORKTREE"
}

@test "installed revision reader rejects foreign volume provenance before any consumer runs" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
base = Path(sys.argv[2])
store = dep.Store(base / "state", daemon="fixture", reuse_legacy_cache=False)
root = base / "project"
expected = environment.identity(root, "tool", "", "src")
environment.ensure(store.state, expected)
image = "sha256:" + "1" * 64
description = store.describe(root, "src", image, expected)
record = {"format":2, "namespace":store.namespace, "digest":description["digest"],
          "inputs":description["inputs"], "image":image, "token":"2"*32,
          "volume":"m2t-vendor-v2-" + description["digest"] + "-" + "2"*32}
dep.atomic_json(store.path / "revisions" / (description["digest"] + ".json"), record)
operations = []
def docker(*args):
    operations.append(args)
    if args[:2] == ("volume","ls"):
        return record["volume"]
    if args[:2] == ("volume","inspect"):
        return json.dumps([{"Labels":{"m2t.kind":"dependency-v2","m2t.namespace":"foreign"}}])
    raise AssertionError("consumer/builder must not run for foreign volume")
dep.shared.docker = docker
try:
    store.cached(description, image)
except ValueError:
    pass
else:
    raise AssertionError("foreign volume accepted")
assert len(operations) == 2
PY
}

@test "builder diagnostics redact multiline quoted URL and basic-auth credentials across chunks" {
  python3 - "$M2T_HOME/lib" <<'PY'
import base64
import json
import sys
from urllib.parse import quote
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
secret = "fixture-secret\nwith@characters"
credentials = json.dumps({"http-basic":{"fixture.invalid":{"username":"fixture-user","password":secret}}}, indent=2)
redact = dep.secret_redactor(credentials)
basic = base64.b64encode(("fixture-user:" + secret).encode()).decode()
text = "native start\n" + credentials + "\n" + secret + "\n" + quote(secret, safe="") + "\n" + basic + "\nnative end\n"
class Chunks:
    def __init__(self):
        self.value = text.encode()
    def read1(self, size):
        result, self.value = self.value[:7], self.value[7:]
        return result
output = []
dep.stream_redacted(Chunks(), output.append, redact)
value = "".join(output)
assert secret not in value and quote(secret, safe="") not in value and basic not in value
assert json.dumps(secret)[1:-1] not in value
assert value.startswith("native start\n") and value.endswith("native end\n")
assert "[REDACTED]" in value
PY
}

@test "sanitized dependency snapshots do not open excluded runtime credentials" {
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
base = Path(sys.argv[2])
root = base / "project"
secret = root / "src/app/etc/env.php"
secret.parent.mkdir(parents=True)
secret.write_text("fixture secret never copied")
secret.chmod(0)
(root / "auth.json").symlink_to(base / "missing-private-credential")
output = base / "snapshot"
dep.snapshot(root, root / "src", output)
assert not (output / "src/app/etc/env.php").exists()
assert not (output / "auth.json").exists()
assert (output / "src/composer.json").read_bytes() == (root / "src/composer.json").read_bytes()
PY
}

@test "initialized snapshots omit unselected installations and private GraphQL inputs" {
  cd "$BATS_TEST_TMPDIR/project"
  make_application src
  make_application backend/magento
  init_images backend/magento
  mkdir -p src/app/etc db
  touch src/app/etc/env.php db/dump.sql
  chmod 000 src/app/etc/env.php db/dump.sql
  "$M2T_BIN" init --magento-root backend/magento --json
  python3 - "$M2T_HOME/lib" "$BATS_TEST_TMPDIR" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import dependency_store as dep
import project
root=Path.cwd()
output=Path(sys.argv[2])/"snapshot"
dep.snapshot(root,root/"backend/magento",output,project.settings(root))
assert (output/"backend/magento/composer.json").exists()
assert not any((output/p).exists() for p in ("src","db/dump.sql",".m2t/templates/env.php.template"))
PY
}

@test "unreadable required dependency input names vendor phase and relative path without publication" {
  stub_docker '[[ $1 != info ]] || printf "fixture\n"'
  python3 - "$M2T_HOME/lib" "$XDG_STATE_HOME/m2t" "$BATS_TEST_TMPDIR/project" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import environment
environment.ensure(Path(sys.argv[2]), environment.identity(sys.argv[3], "integration", "", "src"))
PY
  printf 'never emit this source body\n' >"$BATS_TEST_TMPDIR/project/src/Blocked.php"
  chmod 000 "$BATS_TEST_TMPDIR/project/src/Blocked.php"
  arguments=(--state "$XDG_STATE_HOME/m2t" --root "$BATS_TEST_TMPDIR/project" --directory src \
    --scope integration --image "sha256:$(printf '%064d' 1)")
  value=$(python3 -I "$M2T_HOME/lib/dependency_store.py" identity "${arguments[@]}")
  key=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["digest"])' <<<"$value")
  run python3 -I "$M2T_HOME/lib/dependency_store.py" prepare "${arguments[@]}" --expected-key "$key"
  [ "$status" = 70 ]
  [[ $output == *'vendor build'* && $output == *'src/Blocked.php'* ]]
  [[ $output != *'never emit this source body'* ]]
  ! grep -E '^volume |^run ' "$DOCKER_LOG"
  [ -z "$(find "$XDG_STATE_HOME/m2t/dependencies-v2" -path '*/revisions/*.json' -print)" ]
}
