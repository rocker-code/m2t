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
  for command in docker php composer mysql mariadb psql magento; do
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

@test "five stock derivatives preserve relative paths, original bytes and permissions" {
  stock
  cd "$suites"
  chmod 440 integration/phpunit.xml.dist
  files=(unit/*.dist integration/*.dist integration/etc/*.dist api-functional/*.dist api-functional/config/*.dist)
  sha256sum "${files[@]}" >"$BATS_TEST_TMPDIR/original"
  modes=$(stat -c %a "${files[@]}")
  run -0 "$M2T_BIN" init
  sha256sum -c "$BATS_TEST_TMPDIR/original"
  [ "$(stat -c %a "${files[@]}")" = "$modes" ]
  for suite in unit integration; do
    cmp "$suite/phpunit.xml.dist" "$suite/phpunit-m2t.xml.dist"
  done
  for folder in integration/etc api-functional/config; do
    cmp "$folder/install-config-mysql.php.dist" "$folder/install-config-m2t-mysql.php.dist"
  done
  python3 - <<'PY'
import xml.etree.ElementTree as ET
x=ET.parse("api-functional/phpunit-m2t-graphql.xml.dist").getroot()
assert x.get("bootstrap") == "../bootstrap.php"
assert x.find("extensions/bootstrap").get("class") == "Example"
assert x.find(".//directory").text == "../relative"
assert {e.get("name"):e.get("value") for e in x.findall("php/const")} == {
    "TESTS_BASE_URL":"http://m2t.test:8080/", "TESTS_CLEANUP":"enabled",
    "TESTS_INSTALL_CONFIG_FILE":"config/install-config-mysql.php",
    "TESTS_MAGENTO_INSTALLATION":"disabled", "TESTS_GLOBAL_CONFIG_DIR":"../../../app/etc"}
PY
}

@test "only explicit reviewed integration XML overrides stock" {
  stock
  cd "$suites"
  echo '<phpunit bootstrap="relative.php"><filter><file>../a.php</file></filter></phpunit>' >integration/custom.xml
  cp integration/custom.xml unit/custom.xml
  run -0 "$M2T_BIN" init --integration-config custom.xml
  cmp integration/custom.xml integration/phpunit-m2t.xml.dist
  cmp unit/phpunit.xml.dist unit/phpunit-m2t.xml.dist
}

@test "malformed, DTD and duplicate protected XML stop the whole plan" {
  stock
  cd "$suites"
  for xml in '<phpunit>' '<wrong/>' '<!DOCTYPE phpunit><phpunit/>' \
    '<phpunit><php><const name="TESTS_BASE_URL"/><const name="TESTS_BASE_URL"/></php></phpunit>'; do
    echo "$xml" >api-functional/custom.xml
    run -78 "$M2T_BIN" init --graphql-config custom.xml
    [[ "$output" == *invalid_xml* ]]
    [ ! -e unit/phpunit-m2t.xml.dist ]
    [ ! -e "$wt/.m2t" ]
  done
}

@test "missing stock suites remain absent" {
  echo '<phpunit/>' >"$suites/unit/phpunit.xml.dist"
  run -0 "$M2T_BIN" init
  [ -f "$suites/unit/phpunit-m2t.xml.dist" ]
  [ ! -e "$suites/integration" ]
  [ ! -e "$suites/api-functional" ]
}

@test "independent keys are fixed per project and survive edits and Git checkout" {
  run -0 "$M2T_BIN" init
  template=.m2t/templates/env.php.template
  make_application "$BATS_TEST_TMPDIR/other"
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
  run -78 "$M2T_BIN" init
  [[ "$output" == *Restore* ]]
  [ ! -e "$template" ]
}

@test "noninteractive init help and selectors require no runtime or project execution" {
  run -0 "$M2T_BIN" init --help <&-
  [[ "$output" == *--magento-root*--unit-config*--integration-config*--graphql-config* ]]
  [ ! -e "$wt/.m2t" ]
  for suite in unit integration api-functional; do
    mkdir -p "$suites/$suite"
    echo '<phpunit/>' >"$suites/$suite/custom.xml"
  done
  cd /
  run -0 "$M2T_BIN" --worktree "$app" init --magento-root backend/magento \
    --unit-config=custom.xml --integration-config custom.xml --graphql-config custom.xml --json <&-
  [[ "$output" == *backend/magento* ]]
}

@test "invalid init syntax, targets and explicit sources refuse writes" {
  run -64 "$M2T_BIN" init --unknown <&-
  run -64 "$M2T_BIN" init --unit-config --json <&-
  run -64 "$M2T_BIN" init --magento-root=. --magento-root . <&-
  run -65 "$M2T_BIN" --worktree "$wt/no" init <&-
  run -78 "$M2T_BIN" init --magento-root .. <&-
  run -78 "$M2T_BIN" init --unit-config ../foo.xml <&-
  run -78 "$M2T_BIN" init --integration-config missing.xml <&-
  [ ! -e "$wt/.m2t" ]
}

@test "concurrent agents preserve git state, E2E, dump and edited derivatives" {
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
assert not a and len(b)==7 and b[-1]==".m2t/config.json"
PY
  echo '<phpunit bootstrap="edited"/>' >"$suites/unit/phpunit-m2t.xml.dist"
  sha256sum "$suites/unit/phpunit-m2t.xml.dist" .m2t/config.json .m2t/templates/env.php.template >>"$BATS_TEST_TMPDIR/before"
  run -0 "$M2T_BIN" init
  run -78 "$M2T_BIN" init --unit-config phpunit.xml.dist
  [[ "$output" == *configuration_conflict* ]]
  make_application "$wt/src"
  run -78 "$M2T_BIN" init --magento-root src
  [[ "$output" == *configuration_conflict* ]]
  sha256sum -c "$BATS_TEST_TMPDIR/before"
}

@test "preflight refuses inaccessible destination before writes" {
  stock
  chmod 555 "$suites/api-functional/config"
  run -78 "$M2T_BIN" init
  chmod 755 "$suites/api-functional/config"
  [ ! -e "$suites/unit/phpunit-m2t.xml.dist" ]
  [ ! -e "$wt/.m2t" ]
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
assert len(d["created"])==6 and d["created"][-1]==".m2t/templates/env.php.template"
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
assert d.keys()==set("version action result magento_root created preserved capabilities exit_code error_code guidance".split())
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
assert d["preserved"]==[".m2t/templates/env.php.template",".m2t/config.json"]
assert len(d["created"])==5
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
}
