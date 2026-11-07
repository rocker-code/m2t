#!/usr/bin/env bats
# Runs inside the test image as the runner user (tests/run.sh): the worktree snapshot boundary
# (openspec worktree-snapshot-boundaries). Mode 000 as owner gives the runner the same EACCES
# as mode 600 owned by another user.

bats_require_minimum_version 1.5.0

setup() {
  # shellcheck source=/dev/null
  source /m2t/bin/m2t-lib.sh
  # shellcheck source=/dev/null
  source /m2t/bin/m2t-snapshot-lib.sh
}

teardown() {
  local dir
  for dir in /src /build /m2t/vendor-out "$BATS_TEST_TMPDIR"; do
    chmod -R u+rwX "$dir" 2>/dev/null || true
    find "$dir" -mindepth 1 -delete 2>/dev/null || true
  done
}

# A src/ tree with a root script that reads a versioned file, and no packages, so a real
# `composer install` runs offline.
make_project() {
  local src=$1
  mkdir -p "$src/app/etc" "$src/app/code/Vendor/Module" "$src/dev/tests/integration/etc"
  cat >"$src/composer.json" <<'JSON'
{
  "name": "m2t/snapshot-fixture",
  "require": {},
  "repositories": [{"packagist.org": false}],
  "scripts": {"post-install-cmd": ["cp app/etc/config.php vendor/m2t-script-read.php"]}
}
JSON
  printf '<?php return ["versioned" => true];\n' >"$src/app/etc/config.php"
  printf '<?php return [];\n' >"$src/app/etc/env.php.template"
  printf '<?php return [];\n' >"$src/dev/tests/integration/etc/install-config-mysql.php.dist"
  printf '<?php // module\n' >"$src/app/code/Vendor/Module/registration.php"
  (cd "$src" && composer update --no-install --no-interaction --quiet)
}

@test "the catalog is identical for the vendor and snapshot anchors" {
  mapfile -t vendor < <(m2t_snapshot_runtime_paths /)
  mapfile -t sync < <(m2t_snapshot_runtime_paths /src/)
  expected=(app/etc/env.php auth.json .env nginx.conf
    dev/tests/integration/etc/install-config-mysql.php
    dev/tests/api-functional/config/install-config-mysql.php)
  [ "${vendor[*]}" = "${expected[*]/#//}" ]
  [ "${sync[*]}" = "${expected[*]/#//src/} /.env" ]
}

@test "preflight ignores unreadable catalog files and dangling symlinks" {
  root=$BATS_TEST_TMPDIR/w
  mkdir -p "$root/app/etc" "$root/pub/static" "$root/vendor/x"
  printf secret >"$root/app/etc/env.php"
  printf secret >"$root/nginx.conf"
  printf x >"$root/vendor/x/locked"
  chmod 000 "$root/app/etc/env.php" "$root/nginx.conf" "$root/vendor/x/locked"
  ln -s /nonexistent/pub/static/frontend "$root/pub/static/frontend"
  mapfile -t skipped < <(m2t_snapshot_runtime_paths /)
  run --separate-stderr m2t_snapshot_preflight "vendor build" 70 "$root" src/ "${skipped[@]}" /vendor
  [ "$status" -eq 0 ]
  [ -z "$stderr" ]
}

@test "preflight names the phase and every unreadable file and directory" {
  root=$BATS_TEST_TMPDIR/w
  mkdir -p "$root/app/code/Vendor/Locked" "$root/app/code/Vendor/NoSearch"
  printf x >"$root/app/code/Vendor/Locked/registration.php"
  printf x >"$root/app/code/Vendor/NoSearch/registration.php"
  chmod 000 "$root/app/code/Vendor/Locked/registration.php"
  chmod 000 "$root/app/code/Vendor/NoSearch"
  run --separate-stderr m2t_snapshot_preflight "integration snapshot" 78 "$root" src/
  [ "$status" -eq 78 ]
  [[ $stderr == "m2t: error: integration snapshot: cannot read required input "* ]]
  [[ $stderr == *src/app/code/Vendor/Locked/registration.php* ]]
  [[ $stderr == *src/app/code/Vendor/NoSearch* ]]
}

@test "preflight bounds the list of reported paths" {
  root=$BATS_TEST_TMPDIR/w
  mkdir -p "$root"
  for i in $(seq 12); do printf x >"$root/f$i"; chmod 000 "$root/f$i"; done
  run --separate-stderr m2t_snapshot_preflight "vendor build" 70 "$root" src/
  [ "$status" -eq 70 ]
  [[ $stderr == *" and 2 more;"* ]]
}

@test "vendor build ignores unreadable runtime files and leaves them out of every output" {
  make_project /src/src
  printf '<?php return ["db" => "SECRET-ENV"];\n' >/src/src/app/etc/env.php
  printf 'SECRET-NGINX\n' >/src/src/nginx.conf
  printf '{"http-basic":{}}\n' >/src/src/auth.json
  chmod 000 /src/src/app/etc/env.php /src/src/nginx.conf /src/src/auth.json
  run m2t-vendor-build
  [ "$status" -eq 0 ]
  [ -f /m2t/vendor-out/.m2t-complete ]
  [[ $output != *SECRET* ]]
  [ ! -e /build/app/etc/env.php ]
  [ ! -e /build/nginx.conf ]
  [ ! -e /build/auth.json ]
  [ -f /build/app/etc/env.php.template ]
  [ -f /build/dev/tests/integration/etc/install-config-mysql.php.dist ]
  # The source keeps its mode.
  [ "$(stat -c %a /src/src/app/etc/env.php)" = 0 ]
  run grep -rq SECRET /m2t/vendor-out /build
  [ "$status" -eq 1 ]
}

@test "vendor build runs a root Composer script that reads a versioned file" {
  make_project /src/src
  run m2t-vendor-build
  [ "$status" -eq 0 ]
  [ -f /m2t/vendor-out/.m2t-complete ]
  cmp /src/src/app/etc/config.php /m2t/vendor-out/m2t-script-read.php
}

@test "vendor build fails with 70, the phase and the path for an unreadable required input" {
  make_project /src/src
  touch /m2t/vendor-out/.m2t-complete /m2t/vendor-out/stale
  chmod 000 /src/src/app/code/Vendor/Module/registration.php
  run --separate-stderr m2t-vendor-build
  [ "$status" -eq 70 ]
  [[ $stderr == *"vendor build: cannot read required input src/app/code/Vendor/Module/registration.php;"* ]]
  [ ! -e /m2t/vendor-out/.m2t-complete ]
  [ ! -e /m2t/vendor-out/stale ]
  [ ! -e /build/composer.json ]
}
