#!/usr/bin/env bats
# tasks.md 4.2: worktree resolution, instance naming and host state.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  wt=$BATS_TEST_TMPDIR/repo
}

@test "discover unit-only installations from a module or explicit --worktree" {
  git init -q "$wt"
  make_application "$wt/backend/magento"
  cd "$wt/backend/magento/app/code"
  run -0 m2t_project discover
  [[ "$output" == *'"magento_root": "backend/magento"'* ]]
  M2T_WORKTREE_ARG=$PWD
  cd /
  run -0 m2t_project discover
  [[ "$output" == *"\"project\": \"$wt\""* ]]
  M2T_WORKTREE_ARG=$wt/missing
  run -65 m2t_project discover
}

@test "nearest config is authoritative even if invalid, within Git boundaries" {
  git init -q "$wt"
  mkdir -p "$wt/.m2t" "$wt/module/.m2t" "$wt/module/sub"
  echo '{}' >"$wt/.m2t/config.json"
  echo broken >"$wt/module/.m2t/config.json"
  cd "$wt/module/sub"
  run -0 m2t_project locate
  [[ "$output" == *"\"project\": \"$wt/module\""* ]]
  run -78 m2t_project discover
  [[ "$output" == *invalid_config* ]]
  git init -q
  run -0 m2t_project locate
  [[ "$output" == *'"initialized": false'* ]]
  run -78 m2t_project discover
}

@test "sparse v1 and explicit settings resolve identically across layouts" {
  for root in src . backend/magento; do
    make_application "$wt/$root"
    mkdir -p "$wt/.m2t"
    cd "$wt"
    printf '{"version":1,"magento_root":"%s","integration":{}}' "$root" >.m2t/config.json
    if [[ $root == src ]]; then echo '{"version":1}' >.m2t/config.json; fi
    sparse=$(m2t_project discover)
    [[ "$sparse" == *"\"magento_root\": \"$root\""* ]]
    python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["unit"]["phpunit"] == d["integration"]["phpunit"] == "phpunit.xml.dist"
assert d["integration"]["install_config"] == "etc/install-config-mysql.php.dist"
assert d["graphql"] == dict(phpunit="phpunit_graphql.xml.dist", dump="db/dump.sql",
    env_template=".m2t/templates/env.php.template", install_config="config/install-config-mysql.php.dist")
print(json.dumps({k:v for k,v in d.items() if k not in ("project","initialized")}))' <<<"$sparse" >.m2t/config.json
    [ "$(m2t_project discover)" = "$sparse" ]
  done
}

@test "v1 rejects oversized, duplicate, unknown and mistyped fields" {
  make_application "$wt/src"
  mkdir -p "$wt/.m2t"
  cd "$wt"
  for bad in '[]' '{}' '{"version":true}' '{"version":1.0}' '{"version":2}' \
      '{"version":1,"unit":[]}' '{"version":1,"graphql":{"dump":true}}' \
      '{"version":1,"unknown":1}' '{"version":1,"unit":{"extra":1}}' \
      '{"version":1,"version":1}' '{"version":1,"unit":{"phpunit":"a","phpunit":"b"}}'; do
    echo "$bad" >.m2t/config.json
    run -78 m2t_project discover
    [[ "$output" == *invalid_config* ]]
  done
  printf '{"version":1}%65536s' '' >.m2t/config.json
  run -78 m2t_project discover
}

@test "unsafe suite and project paths fail before opening targets or trying defaults" {
  make_application "$wt/src"
  cd "$wt"
  mkdir -p .m2t src/app/etc
  git init -q other
  unit=src/dev/tests/unit
  touch "$unit/phpunit.xml.dist" other/fixture.sql
  ln -s /dev/null "$unit/device.xml"
  ln -s "$wt/other" "$unit/link"
  mkfifo "$unit/pipe.xml" src/app/etc/env.php
  for path in ../unit/x.xml /dev/null device.xml pipe.xml link/file.xml vendor/file.xml .; do
    printf '{"version":1,"unit":{"phpunit":"%s"}}' "$path" >.m2t/config.json
    run -78 timeout 3 python3 -IB "$M2T_HOME/lib/project.py" discover "$wt"
    [[ "$output" == *invalid_config* ]]
  done
  for path in other/fixture.sql src/app/etc/env.php .env auth.json src/nginx.conf \
      src/dev/tests/integration/etc/install-config-mysql.php \
      src/dev/tests/api-functional/config/install-config-mysql.php; do
    printf '{"version":1,"graphql":{"dump":"%s"}}' "$path" >.m2t/config.json
    run -78 m2t_project discover
  done
  rm .m2t/config.json
  ln -s /dev/zero .m2t/config.json
  run -78 m2t_project discover
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "a symlinked settings directory blocks fallback to the parent checkout" {
  git init -q "$wt"
  make_application "$wt/src"
  mkdir "$wt/.m2t"
  echo '{"version":1}' >"$wt/.m2t/config.json"
  ln -s "$wt/.m2t" "$wt/src/.m2t"
  cd "$wt/src/app"
  run -78 m2t_project discover
}

@test "configuration guide resolves project and suite bases from a module" {
  git init -q "$wt"
  make_application "$wt/src"
  mkdir -p "$wt/.m2t" "$wt/src/app/code/Vendor/Module"
  sed -n '/^```json$/,/^```$/{ /^```/!p; }' "$M2T_REPO/docs/wiki/Configuration.md" >"$wt/.m2t/config.json"
  cd "$wt/src/app/code/Vendor/Module"
  m2t_project paths | python3 -c 'import json,sys
assert json.load(sys.stdin) == {
 "unit":{"phpunit":"src/dev/tests/unit/phpunit.xml.dist"},
 "integration":{"phpunit":"src/dev/tests/integration/phpunit.xml.dist",
 "install_config":"src/dev/tests/integration/etc/install-config-mysql.php.dist"},
 "graphql":{"phpunit":"src/dev/tests/api-functional/phpunit_graphql.xml.dist",
 "install_config":"src/dev/tests/api-functional/config/install-config-mysql.php.dist",
 "dump":"db/dump.sql","env_template":".m2t/templates/env.php.template"}}'
}

@test "ambiguous src and root require --magento-root; excluded and nested trees are skipped" {
  make_application "$wt"
  make_application "$wt/vendor/other"
  make_application "$wt/generated"
  git init -q "$wt/sub"
  make_application "$wt/sub"
  ln -s "$wt/sub" "$wt/link"
  cd "$wt"
  run -0 m2t_project discover
  [[ "$output" == *'"magento_root": "."'* ]]
  make_application "$wt/src"
  run -78 m2t_project discover
  [[ "$output" == *ambiguous_magento_root*--magento-root* ]]
  run -0 m2t_project discover ./src/
  [[ "$output" == *'"magento_root": "src"'* ]]
  for bad in "$wt" ../repo link sub vendor/other src/bin; do
    run -78 m2t_project discover "$bad"
  done
  [ ! -e .m2t ]
}

@test "missing native inputs fail before provisioning even with legacy files present" {
  make_initialized_worktree "$wt"
  stub_docker 'exit 99'
  cd "$wt/src/dev/tests"
  for path in unit/phpunit.xml.dist integration/phpunit.xml.dist integration/etc/install-config-mysql.php.dist; do
    command=test
    [[ $path != unit/* ]] || command=unit
    decoy=${path/phpunit.xml/phpunit-m2t.xml}
    decoy=${decoy/install-config-mysql/install-config-m2t-mysql}
    mv "$path" "$decoy"
    run -78 "$M2T_BIN" --worktree "$wt" "$command" app/code
    [[ $output == *missing_input*"$path"* ]]
    mv "$decoy" "$path"
  done
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$XDG_STATE_HOME/m2t/runs" ]
}

@test "snapshot selection follows local changes and prunes only nested boundaries" {
  make_initialized_worktree "$wt"
  cd "$wt"
  mkdir -p src/app/code/Module src/app/code/Linked src/app/code/Repo/.git
  echo '{}' >src/app/code/Module/composer.json
  touch src/app/code/Linked/.git
  make_application src/store
  make_application src/store/another
  make_application src/vendor/ignored
  ln -s store src/link
  m2t_select_worktree required unit ''
  [ "$M2T_SNAPSHOT_SKIP" = 'app/code/Linked:app/code/Repo:store' ]

  rm src/app/code/Linked/.git src/store/bin/magento
  make_application src/app/code/Module
  m2t_select_worktree required unit ''
  [ "$M2T_SNAPSHOT_SKIP" = 'app/code/Module:app/code/Repo:store/another' ]
}

@test "same worktree from different subdirectories resolves to the same instance" {
  make_worktree "$BATS_TEST_TMPDIR/feature"
  mkdir -p "$BATS_TEST_TMPDIR/feature/src/app/code/Rancho/Club"
  a=$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/feature/src/app/code/Rancho/Club")
  b=$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/feature/src/dev/tests/integration")
  c=$(cd "$BATS_TEST_TMPDIR/feature" && m2t_resolve_worktree)
  [ "$a" = "$BATS_TEST_TMPDIR/feature" ]
  [ "$a" = "$b" ] && [ "$b" = "$c" ]
  [ "$(m2t_instance_name "$a")" = "$(m2t_instance_name "$c")" ]
}

@test "a symlinked path resolves to the canonical worktree" {
  make_worktree "$BATS_TEST_TMPDIR/real"
  ln -s "$BATS_TEST_TMPDIR/real" "$BATS_TEST_TMPDIR/link"
  [ "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/link/src")" = "$BATS_TEST_TMPDIR/real" ]
}

@test "same basename in different paths yields different instances" {
  make_worktree "$BATS_TEST_TMPDIR/a/feature"
  make_worktree "$BATS_TEST_TMPDIR/b/feature"
  a=$(m2t_instance_name "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/a/feature")")
  b=$(m2t_instance_name "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/b/feature")")
  [ "$a" != "$b" ]
  [[ "$a" == m2t-feature-* && "$b" == m2t-feature-* ]]
}

@test "instance name is m2t-<slug>-<hash8> with a sanitized, truncated slug" {
  name=$(m2t_instance_name "/tmp/opencode/Issue_404 Rancho.Club-Fixture-Scoped")
  [[ "$name" =~ ^m2t-[a-z0-9-]{1,20}-[0-9a-f]{8}$ ]]
  [[ "$name" == m2t-issue-404-rancho-clu-* ]]
  expected=$(printf '%s' "/tmp/opencode/Issue_404 Rancho.Club-Fixture-Scoped" | sha256sum | cut -c1-8)
  [[ "$name" == *"-$expected" ]]
}

@test "a basename with no usable character still gets a slug" {
  [[ "$(m2t_instance_name "/tmp/___")" =~ ^m2t-wt-[0-9a-f]{8}$ ]]
}

@test "all suites require initialization before state, registration, Docker or project writes" {
  make_worktree "$wt"
  make_application "$wt/src"
  git init -q "$wt"
  cd "$wt/src/app/code"
  stub_docker 'exit 99'
  before=$(git status --porcelain -uall)
  for command in unit test graphql manifest resume; do
    args=("$command" app/code)
    if [[ $command == manifest || $command == resume ]]; then
      args=(test --manifest missing.json)
      if [[ $command == resume ]]; then args+=(--resume batch-20261113T000000Z-12345678); fi
    fi
    run -78 --separate-stderr "$M2T_BIN" "${args[@]}"
    [[ "$stderr" == *project_not_initialized*'m2t init --json'* ]]
  done
  [ ! -e "$wt/.m2t" ]
  [ "$before" = "$(git status --porcelain -uall)" ]
  [ ! -e "$XDG_STATE_HOME/m2t" ]
  [ ! -e "$DOCKER_LOG" ]
  run -0 "$M2T_BIN" help
  run -0 "$M2T_BIN" runs --json
  run -65 "$M2T_BIN" --worktree "$wt/missing" unit app/code
}

@test "--worktree selects the worktree containing the given path" {
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt/src/app
  cd /
  m2t_select_worktree
  [ "$M2T_WORKTREE" = "$BATS_TEST_TMPDIR/wt" ]
  [ "$M2T_INSTANCE" = "$(m2t_instance_name "$BATS_TEST_TMPDIR/wt")" ]
}

@test "host state lives under XDG_STATE_HOME, outside the worktree" {
  dir=$(m2t_state_dir)
  [ "$dir" = "$XDG_STATE_HOME/m2t" ]
  [ -d "$dir/locks" ] && [ -d "$dir/instances" ]
}
