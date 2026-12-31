#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  wt=$BATS_TEST_TMPDIR/project
  app=$wt/backend/magento
  suites=$app/dev/tests
  git init -q "$wt"
  make_application "$app"
  init_images "$app"
  for command in php composer mysql mariadb psql magento; do
    printf '#!/bin/sh\ntouch "$DOCKER_LOG"\nexit 99\n' >"$STUB_BIN/$command"
    chmod +x "$STUB_BIN/$command"
  done
  cp "$STUB_BIN/magento" "$app/bin/magento"
  cd "$app/app/code"
}

teardown() {
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME" ]
}

stock() {
  mkdir -p "$suites/integration/etc" "$suites/api-functional/config"
  echo '<phpunit bootstrap="unit.php"/>' >"$suites/unit/phpunit.xml.dist"
  echo '<phpunit bootstrap="integration.php"/>' >"$suites/integration/phpunit.xml.dist"
  echo '<phpunit bootstrap="../bootstrap.php"><php><const name="TESTS_BASE_URL" value="placeholder"/></php>
    <extensions><bootstrap class="Example"/></extensions><testsuites><testsuite name="tests">
    <directory>../relative</directory></testsuite></testsuites></phpunit>' >"$suites/api-functional/phpunit_graphql.xml.dist"
  for folder in integration/etc api-functional/config; do
    echo '<?php return ["test" => "fixture"];' >"$suites/$folder/install-config-mysql.php.dist"
  done
}

@test "selected application and pending template determine exact image set" {
  stock
  make_application "$wt/other"
  mkdir "$wt/db"
  touch "$wt/db/dump.sql"
  run -0 "$M2T_BIN" init --magento-root backend/magento --json
  python3 -c 'import json,sys
assert json.load(sys.stdin)["runtime"]==dict(magento="2.4.8-p5",profile="m248",built=2,pulled=3,reused=0)' <<<"$output"
  grep -q 'PHP_MINOR=8.4' "$HOME/operations"
  grep -q 'valkey/valkey@' "$HOME/operations"
  run -0 "$M2T_BIN" init
  [[ "$output" == *"All required images cached"* ]]
  [ "$(grep -Ec '^(build|pull)' "$HOME/operations")" = 5 ]
}

product_under_src() {
  stock
  cd "$wt"
  mv "$app" src
  mkdir db
  touch db/dump.sql
  echo '{"require":{"magento/product-community-edition":"2.4.8-p4"}}' >src/composer.json
  echo '{"packages":[{"name":"magento/product-community-edition","version":"2.4.8-p4"}]}' >src/composer.lock
  sha256sum src/composer.* >"$HOME/before"
}

@test "init discovers a 2.4.8-p4 product under src and reports its exact version" {
  product_under_src
  run -0 "$M2T_BIN" init
  [[ $output == *"Magento: src"*"Magento 2.4.8-p4 · m248"*"3 images downloaded"*"2 images built"* ]]
  [ -f .m2t/config.json ]
  [ -f .m2t/templates/env.php.template ]
  sha256sum -c "$HOME/before"
}

@test "init JSON preserves 2.4.8-p4, explicit and inferred roots agree on warm retry" {
  product_under_src
  run -0 "$M2T_BIN" init --magento-root src --json
  check_json 0
  python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["magento_root"]=="src" and all(s["configured"] for s in d["capabilities"].values())
assert d["runtime"]==dict(magento="2.4.8-p4",profile="m248",built=2,pulled=3,reused=0)' <<<"$output"
  sha256sum .m2t/config.json .m2t/templates/env.php.template >>"$HOME/before"
  run -0 "$M2T_BIN" init --json
  check_json 0
  python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["magento_root"]=="src" and not d["created"]
assert d["runtime"]==dict(magento="2.4.8-p4",profile="m248",built=0,pulled=0,reused=5)' <<<"$output"
  [ "$(grep -Ec '^(build|pull) ' "$HOME/operations")" = 5 ]
  sha256sum -c "$HOME/before"
}

@test "unsupported and conflicting versions fail before acquisition" {
  for pin in 2.4.6-p9 2.4.10 2.4.80 2.5.0; do
    printf '{"name":"magento/magento2ce","version":"%s"}\n' "$pin" >"$app/composer.json"
    run -78 "$M2T_BIN" init --json
    check_json 78 unsupported_version
    [[ $output == *"supported Magento bases"* ]]
  done
  echo '{"require":{"magento/product-community-edition":"2.4.8-p5"}}' >"$app/composer.json"
  echo '{"packages":[{"name":"magento/product-community-edition","version":"2.4.8-p4"}]}' >"$app/composer.lock"
  run -78 "$M2T_BIN" init --json
  check_json 78 conflicting_version
  [ ! -e "$HOME/operations" ]
  [ ! -e "$wt/.m2t" ]
}

@test "switching branches reselects the runner and preserves verified images and project files" {
  git -C "$app" add composer.json
  git -C "$wt" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm m248
  git -C "$wt" branch newer
  git -C "$wt" switch -qc older
  sed -i s/2.4.8-p5/2.4.7-p10/ "$app/composer.json"
  git -C "$wt" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qam m247
  run -0 "$M2T_BIN" init --json
  [[ "$output" == *m247* ]]
  cp "$wt/.m2t/config.json" "$HOME/original"
  git -C "$wt" switch -q newer
  run -0 "$M2T_BIN" init --json
  [[ "$output" == *m248* ]]
  run -0 "$M2T_BIN" init --json
  python3 -c 'import json,sys
response=json.load(sys.stdin)
assert response["result"]=="success" and response["runtime"]==dict(
    magento="2.4.8-p5",profile="m248",built=0,pulled=0,reused=1)' <<<"$output"
  cmp "$wt/.m2t/config.json" "$HOME/original"
  [ "$(grep -c '^build ' "$HOME/operations")" = 2 ]
}

@test "separate projects serialize overlapping misses and retain their own profiles" {
  stock
  other=$BATS_TEST_TMPDIR/second
  cp -a "$wt" "$other"
  sed -i s/2.4.8-p5/2.4.7-p10/ "$other/backend/magento/composer.json"
  "$M2T_BIN" init --json >"$HOME/first" &
  pid=$!
  "$M2T_BIN" --worktree "$other" init --json >"$HOME/second"
  wait "$pid"
  grep -q m248 "$HOME/first"
  grep -q m247 "$HOME/second"
  [ "$(grep -c '^build ' "$HOME/operations")" = 3 ]
  [ "$(grep -c '^pull ' "$HOME/operations")" = 2 ]
  ! cmp -s "$wt/.m2t/templates/env.php.template" "$other/.m2t/templates/env.php.template"
}

@test "failed candidate build leaves project unpublished and retry reports singular counts" {
  FAIL=php84 run -78 --separate-stderr "$M2T_BIN" init --json
  check_json 78 build_failed
  [ -z "$stderr" ]
  [ ! -e "$wt/.m2t" ]
  run -0 "$M2T_BIN" init
  [[ "$output" == *"1 image built"*created:* ]]
}

@test "malformed Docker evidence and unexpected errors never publish or leak" {
  printf '#!/bin/sh\necho SENSITIVE\n' >"$STUB_BIN/docker"
  run -78 --separate-stderr "$M2T_BIN" init --json
  check_json 78 image_mismatch
  [ -z "$stderr" ]
  run -78 --separate-stderr python3 -IB - "$M2T_SCRIPTS/lib" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
import project,project_images
def fail(*args):
    raise RuntimeError("SENSITIVE")
project_images.prepare=fail
project.init_command(".", ["--json"])
PY
  check_json 78 init_failed
  [ -z "$stderr" ]
  [ ! -e "$wt/.m2t" ]
}

@test "read-only suites: only two project files, no index, mode or source changes" {
  stock
  git -C "$wt" add .
  cd "$suites"
  chmod 440 integration/phpunit.xml.dist
  chmod 555 . unit integration integration/etc api-functional api-functional/config
  files=(unit/*.dist integration/*.dist integration/etc/*.dist api-functional/*.dist api-functional/config/*.dist)
  sha256sum "${files[@]}" "$wt/.git/index" >"$BATS_TEST_TMPDIR/original"
  modes=$(find . -printf '%m %p\n' | sort)
  run -0 "$M2T_BIN" init --json
  check_json 0
  python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["created"]==[".m2t/templates/env.php.template",".m2t/config.json"]
assert set(d["preserved"])=={"backend/magento/dev/tests/"+p for p in sys.argv[1:]}' "${files[@]}" <<<"$output"
  run -0 "$M2T_BIN" init --json
  check_json 0
  python3 -c 'import json,sys; assert not json.load(sys.stdin)["created"]' <<<"$output"
  sha256sum -c "$BATS_TEST_TMPDIR/original"
  [ "$(find . -printf '%m %p\n' | sort)" = "$modes" ]
  chmod 755 . unit integration integration/etc api-functional api-functional/config
}

@test "only explicit reviewed integration XML overrides stock" {
  stock
  cd "$suites"
  echo '<phpunit bootstrap="relative.php"><filter><file>../a.php</file></filter></phpunit>' >integration/custom.xml
  cp integration/custom.xml unit/custom.xml
  run -0 "$M2T_BIN" init --integration-config custom.xml
  python3 - "$wt/.m2t/config.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
assert d["integration"]["phpunit"]=="custom.xml"
assert d["unit"]["phpunit"]=="phpunit.xml.dist"
assert d["graphql"]["phpunit"]=="phpunit_graphql.xml.dist"
PY
  cp integration/custom.xml integration/identical.xml
  run -78 "$M2T_BIN" init --integration-config identical.xml
  [[ "$output" == *configuration_conflict* ]]
  run -0 "$M2T_BIN" init --integration-config custom.xml
}

@test "malformed, DTD and duplicate protected XML stop the whole plan" {
  stock
  cd "$suites"
  for xml in '<phpunit>' '<wrong/>' '<!DOCTYPE phpunit><phpunit/>' \
    '<phpunit><php><const name="TESTS_BASE_URL"/><const name="TESTS_BASE_URL"/></php></phpunit>'; do
    echo "$xml" >api-functional/custom.xml
    run -78 "$M2T_BIN" init --graphql-config custom.xml
    [[ "$output" == *invalid_xml* ]]
    [ ! -e "$wt/.m2t" ]
  done
}

@test "missing stock suites remain absent" {
  echo '<phpunit/>' >"$suites/unit/phpunit.xml.dist"
  run -0 "$M2T_BIN" init --json
  python3 - "$wt/.m2t/config.json" "$output" <<'PY'
import json,sys
assert json.load(open(sys.argv[1])) == {
    "version":1, "magento_root":"backend/magento",
    "unit":{"phpunit":"phpunit.xml.dist"},
    "integration":{"phpunit":"phpunit.xml.dist","install_config":"etc/install-config-mysql.php.dist"},
    "graphql":{"phpunit":"phpunit_graphql.xml.dist","install_config":"config/install-config-mysql.php.dist",
               "dump":"db/dump.sql","env_template":".m2t/templates/env.php.template"}}
d=json.loads(sys.argv[2])
base="backend/magento/dev/tests/"
assert d["preserved"] == [base+"unit/phpunit.xml.dist"]
assert d["capabilities"]["unit"]["configured"]
assert d["capabilities"]["integration"]["missing"] == [
    base+"integration/phpunit.xml.dist",base+"integration/etc/install-config-mysql.php.dist"]
assert d["capabilities"]["graphql"]["missing"] == [
    base+"api-functional/phpunit_graphql.xml.dist",base+"api-functional/config/install-config-mysql.php.dist","db/dump.sql"]
PY
  [ ! -e "$suites/integration" ]
  [ ! -e "$suites/api-functional" ]
}

@test "independent keys are fixed per project and survive edits and Git checkout" {
  run -0 "$M2T_BIN" init
  template=.m2t/templates/env.php.template
  make_application "$BATS_TEST_TMPDIR/other"
  init_images "$BATS_TEST_TMPDIR/other"
  run -0 "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/other" init
  cd "$wt"
  python3 - "$template" "$BATS_TEST_TMPDIR/other/$template" <<'PY'
import re, sys, base64
keys=[]
for path in sys.argv[1:]:
    data=open(path,"rb").read()
    matches=re.findall(rb"base64:([A-Za-z0-9+/]{43}=)", data)
    assert len(matches)==1 and b"${MAGENTO_DB_PASSWORD}" in data
    keys.append(base64.b64decode(matches[0],validate=True))
assert keys[0]!=keys[1] and all(len(k)==32 for k in keys)
PY
  echo '// reviewed' >>"$template"
  git add .
  git -c user.email=test@example.invalid -c user.name=fixture commit -qm synthetic
  git worktree add -q --detach "$BATS_TEST_TMPDIR/copy"
  run -0 "$M2T_BIN" init
  run -0 "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/copy" init
  cmp "$template" "$BATS_TEST_TMPDIR/copy/$template"
  git diff --exit-code --quiet
  rm "$template"
  run -78 "$M2T_BIN" init --json
  check_json 78 missing_template
  [[ "$output" == *Restore* ]]
  [ ! -e "$template" ]
}

@test "noninteractive init help and selectors require no runtime or project execution" {
  run -0 "$M2T_BIN" init --help <&-
  [ ! -e "$HOME/operations" ]
  [[ "$output" == *--magento-root*--unit-config*--integration-config*--graphql-config* ]]
  [[ "$output" == *permission*".m2t/config.json"*".m2t/templates/env.php.template"* ]]
  [[ "$output" == *"created, preserved"*missing*"file presence only"* ]]
  [ ! -e "$wt/.m2t" ]
  for suite in unit integration api-functional; do
    mkdir -p "$suites/$suite"
    echo '<phpunit/>' >"$suites/$suite/custom.xml"
  done
  cd /
  run -0 "$M2T_BIN" --worktree "$app" init --magento-root backend/magento \
    --unit-config=custom.xml --integration-config custom.xml --graphql-config custom.xml --json <&-
  [[ "$output" == *backend/magento* ]]
  python3 - "$wt/.m2t/config.json" "$output" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
assert all(d[s]["phpunit"]=="custom.xml" for s in ("unit","integration","graphql"))
assert json.loads(sys.argv[2])["preserved"] == [
    f"backend/magento/dev/tests/{s}/custom.xml" for s in ("unit","integration","api-functional")]
PY
}

@test "invalid init syntax, targets and explicit sources refuse writes" {
  run -64 "$M2T_BIN" init --unknown <&-
  run -64 "$M2T_BIN" init --unit-config --json <&-
  run -64 "$M2T_BIN" init --magento-root=. --magento-root . <&-
  run -65 "$M2T_BIN" --worktree "$wt/no" init <&-
  run -78 "$M2T_BIN" init --magento-root .. <&-
  run -78 "$M2T_BIN" init --unit-config ../foo.xml <&-
  run -78 "$M2T_BIN" init --integration-config missing.xml <&-
  [ ! -e "$HOME/operations" ]
  [ ! -e "$wt/.m2t" ]
}

@test "concurrent agents preserve git state, E2E, dump and edited sources" {
  stock
  cd "$wt"
  mkdir -p .m2t/e2e/example db
  echo demo >.m2t/e2e/example/adapter.json
  echo synthetic >db/dump.sql
  echo ignored >.gitignore
  git add .
  sha256sum .git/index .gitignore .m2t/e2e/example/adapter.json db/dump.sql >"$BATS_TEST_TMPDIR/before"
  "$M2T_BIN" init --json >"$BATS_TEST_TMPDIR/a" &
  first=$!
  "$M2T_BIN" init --json >"$BATS_TEST_TMPDIR/b"
  wait "$first"
  python3 - "$BATS_TEST_TMPDIR" <<'PY'
import json,sys
a,b=sorted([json.load(open(sys.argv[1]+"/"+n))["created"] for n in ("a","b")],key=len)
assert not a and b==[".m2t/templates/env.php.template",".m2t/config.json"]
PY
  echo '<phpunit bootstrap="edited"/>' >"$suites/unit/phpunit.xml.dist"
  sha256sum "$suites/unit/phpunit.xml.dist" .m2t/config.json .m2t/templates/env.php.template >>"$BATS_TEST_TMPDIR/before"
  run -0 "$M2T_BIN" init
  run -0 "$M2T_BIN" init --unit-config phpunit.xml.dist
  make_application "$wt/src"
  run -78 "$M2T_BIN" init --magento-root src
  [[ "$output" == *configuration_conflict* ]]
  sha256sum -c "$BATS_TEST_TMPDIR/before"
}

@test "preflight rejects unsafe inputs and inaccessible template destination before writes" {
  stock
  ln -s /dev/null "$suites/unit/link.xml"
  run -78 "$M2T_BIN" init --unit-config link.xml
  [ ! -e "$wt/.m2t" ]
  echo broken >"$suites/integration/etc/install-config-mysql.php.dist"
  run -78 "$M2T_BIN" init
  [ ! -e "$wt/.m2t" ]
  stock
  mkdir -p "$wt/.m2t/templates"
  chmod 555 "$wt/.m2t/templates"
  run -78 "$M2T_BIN" init
  chmod 755 "$wt/.m2t/templates"
  [ ! -e "$wt/.m2t/templates/env.php.template" ]
  [ ! -e "$wt/.m2t/config.json" ]
}

@test "interruption before config preserves complete key and allows retry" {
  stock
  cd "$wt"
  run -78 python3 -IB - "$M2T_SCRIPTS/lib/project.py" <<'PY'
import os,runpy,sys
link=os.link
def interrupt(src,dst,**kw):
    if dst=="config.json":
        raise OSError("interrupted")
    link(src,dst,**kw)
os.link=interrupt
sys.argv=sys.argv[1:]+["init",".","--json"]
runpy.run_path(sys.argv[0],run_name="__main__")
PY
  check_json 78 write_failed
  python3 -c 'import sys,json
d=json.load(sys.stdin)
assert d["created"]==[".m2t/templates/env.php.template"]
assert d["capabilities"]["graphql"]["missing"] == ["db/dump.sql"]' <<<"$output"
  [ ! -e .m2t/config.json ]
  before=$(sha256sum .m2t/templates/env.php.template)
  run -0 "$M2T_BIN" init --json
  [ "$before" = "$(sha256sum .m2t/templates/env.php.template)" ]
  [ -f .m2t/config.json ]
  [ -z "$(find . -name '.m2t-init-*')" ]
}

check_json() {
  python3 -c 'import sys,json
raw=sys.stdin.read()
assert len(raw)<32768 and not any(x in raw.lower() for x in ("base64:", "sensitive", "passed", "ready"))
d=json.loads(raw)
assert d.keys()==set("version action result magento_root created preserved capabilities exit_code error_code guidance runtime".split())
assert d["version"]==1 and d["action"]=="init" and d["guidance"]
assert d["exit_code"]==int(sys.argv[1]) and (d["error_code"] or "")==sys.argv[2]
assert d["result"]==("failure" if d["exit_code"] else "success")
assert set(d["capabilities"])=={"unit","integration","graphql"}
assert not set(d["created"]).intersection(d["preserved"])
for s in d["capabilities"].values():
    assert type(s["configured"]) is bool and type(s["missing"]) is list
' "$1" "${2:-}" <<<"$output"
}

@test "JSON distinguishes static availability, absent suites and metadata-only dump" {
  run -0 --separate-stderr "$M2T_BIN" init --json
  [ -z "$stderr" ]
  check_json 0
  python3 -c 'import sys,json
d=json.load(sys.stdin)
assert not any(s["configured"] for s in d["capabilities"].values())
assert d["created"]==[".m2t/templates/env.php.template",".m2t/config.json"]' <<<"$output"
  stock
  run -0 "$M2T_BIN" init --json
  check_json 0
  python3 -c 'import sys,json
d=json.load(sys.stdin)
assert d["preserved"][-2:]==[".m2t/templates/env.php.template",".m2t/config.json"]
assert len(d["preserved"])==7 and not d["created"]
c=d["capabilities"]
assert c["unit"]["configured"] and c["integration"]["configured"]
assert c["graphql"]=={"configured":False,"missing":["db/dump.sql"]}' <<<"$output"
  [ ! -e "$wt/db/dump.sql" ]
  mkdir "$wt/db"
  echo sensitive >"$wt/db/dump.sql"
  chmod 000 "$wt/db/dump.sql"
  run -0 "$M2T_BIN" init --json
  check_json 0
  python3 -c 'import sys,json
d=json.load(sys.stdin)
assert not d["created"] and all(s["configured"] for s in d["capabilities"].values())' <<<"$output"
}

@test "JSON failure is a single bounded object without raw inputs" {
  run -64 --separate-stderr "$M2T_BIN" init --json --sensitive
  [ -z "$stderr" ]
  check_json 64 invalid_arguments
  run -65 "$M2T_BIN" --worktree "$wt/sensitive" init --json
  check_json 65 invalid_worktree
  make_application "$wt/sensitive"
  run -78 "$M2T_BIN" init --json
  check_json 78 ambiguous_magento_root
  mkdir "$wt/.m2t"
  echo sensitive >"$wt/.m2t/config.json"
  run -78 "$M2T_BIN" init --json
  check_json 78 invalid_config
  [ ! -e "$HOME/operations" ]
}
