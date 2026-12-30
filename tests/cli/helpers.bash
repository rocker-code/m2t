# shellcheck shell=bash
# Shared setup for host CLI tests: isolated state dir, fake worktrees and a stub `docker`.

M2T_REPO=/code
M2T_SCRIPTS=$M2T_REPO/skills/m2t-integration-tests/scripts
M2T_BIN=$M2T_REPO/bin/m2t

common_setup() {
  export XDG_STATE_HOME=$BATS_TEST_TMPDIR/state
  export HOME=$BATS_TEST_TMPDIR/home
  mkdir -p "$HOME/.composer"
  printf '{}\n' >"$HOME/.composer/auth.json"
  export STUB_BIN=$BATS_TEST_TMPDIR/bin
  export DOCKER_LOG=$BATS_TEST_TMPDIR/docker.log
  mkdir -p "$STUB_BIN"
  # The test image has no docker: only stubs put one on PATH.
  export PATH=$STUB_BIN:/usr/local/bin:/usr/bin:/bin
}

init_images() {
  echo '{"name":"magento/magento2ce","version":"2.4.8-p5"}' >"$1/composer.json"
  cp /code/tests/cli/init-docker.py "$STUB_BIN/docker"
  chmod +x "$STUB_BIN/docker"
  # /code is a read-only bind mount; a linked checkout's Git directory is outside it.
  cat >"$STUB_BIN/git" <<'SH'
#!/bin/sh
if [ "$*" = "-C /code rev-parse HEAD" ]; then
  echo aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
else
  exec /usr/bin/git "$@"
fi
SH
  chmod +x "$STUB_BIN/git"
}

make_application() {
  mkdir -p "$1/bin" "$1/app/code" "$1/dev/tests/unit"
  touch "$1/bin/magento" "$1/app/bootstrap.php"
  echo '{}' >"$1/composer.json"
}

# make_worktree <path>: the minimal layout m2t recognizes.
make_worktree() {
  mkdir -p "$1/src/dev/tests/integration/etc" "$1/src/app/code"
  echo '{}' >"$1/src/composer.json"
  echo '{}' >"$1/src/composer.lock"
}

make_initialized_worktree() {
  make_worktree "$1"
  make_application "$1/src"
  mkdir -p "$1/.m2t"
  echo '{"version":1}' >"$1/.m2t/config.json"
  echo '<phpunit/>' >"$1/src/dev/tests/unit/phpunit.xml.dist"
  echo '<phpunit/>' >"$1/src/dev/tests/integration/phpunit.xml.dist"
  echo '<?php return [];' >"$1/src/dev/tests/integration/etc/install-config-mysql.php.dist"
}

# stub_docker <script body>: a docker executable that logs its arguments, then runs <body>.
stub_docker() {
  cat >"$STUB_BIN/docker" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >>"$DOCKER_LOG"
if [[ \${STUB_SUITE_IMAGES:-0} == 1 && ( \$1 == build || "\$1 \$2 \$3" == 'image inspect --' ) ]]; then
  exec /usr/bin/python3 /code/tests/cli/init-docker.py "\$@"
fi
if [[ \${STUB_PHP_RUNTIME:-0} == 1 && " \$* " == *" m2t-php-process "* ]]; then
  exit "\${STUB_PHP_PROCESS_STATUS:-0}"
fi
$1
STUB
  chmod +x "$STUB_BIN/docker"
}

# load_libs: source the CLI libraries into the test shell, as bin/m2t does.
load_libs() {
  M2T_HOME=$M2T_SCRIPTS
  M2T_SOURCE=$M2T_REPO
  local lib
  for lib in common cli worktree lock image vendor instance php_runtime run_registry output_capture cmd_runs batch_manifest cmd_batch cmd_test cmd_unit cmd_exec cmd_graphql cmd_db_sql cmd_down cmd_reset cmd_status cmd_gc; do
    # shellcheck source=/dev/null
    source "$M2T_SCRIPTS/lib/$lib.sh"
  done
}

# Explicit ownership protocol fixture for tests of unrelated output/timings.
stub_integration_ownership() {
  # Output/timing fixtures model this boundary explicitly. Journal, quiescence,
  # real locks and publication order have dedicated operation/live tests.
  m2t_integration_operation() {
    case $1 in
      begin) printf '%064d\n' 1 ;;
      finish|recover|idle) : ;;
      *) return 64 ;;
    esac
  }
}

# Explicit installed-revision protocol fixture for command argv/output tests.
# Real publication, concurrency, plugins and credentials are exercised separately
# by dependency-revision.bats and tests/live/dependency-store.py.
stub_installed_dependency() {
  export STUB_PHP_RUNTIME=1
  cat >"$STUB_BIN/python3" <<'SH'
#!/usr/bin/env bash
if [[ ${1:-} == -I && ${2:-} == */lib/dependency_store.py ]]; then
  exec /usr/bin/python3 - "$3" "$BATS_TEST_TMPDIR/dependency-use.lock" <<'PY'
import json
import os
import sys
key = "1" * 64
path = sys.argv[2]
fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
os.close(fd)
if sys.argv[1] == "identity":
    value = {"digest": key, "use_lock": path}
elif sys.argv[1] == "prepare":
    value = {"digest": key, "volume": "m2t-vendor-v2-fixture", "cache_hit": True}
elif sys.argv[1] == "verify":
    value = {"digest": key, "volume": "m2t-vendor-v2-fixture"}
else:
    raise SystemExit("unexpected dependency protocol operation")
print(json.dumps(value))
PY
fi
if [[ ${1:-} == -I && ${2:-} == */lib/php_runtime.py ]]; then
  printf '<%s>\n' "$@" >"$BATS_TEST_TMPDIR/php-runtime-args"
  exec /usr/bin/python3 - "$BATS_TEST_TMPDIR" <<'PY'
import json, sys
print(json.dumps({"container": "2" * 64, "volume": "m2t-php-workspace-fixture",
                  "invocation": sys.argv[1] + "/php-invocation.json"}))
PY
fi
exec /usr/bin/python3 "$@"
SH
  chmod +x "$STUB_BIN/python3"
}

# Fixed full-width clock observations, shared across command substitutions.
# All other date uses (IDs etc.) retain the test image's real GNU toolchain.
clock_sequence() {
  printf '%s\n' "$@" >"$BATS_TEST_TMPDIR/clock-values"
  date() {
    case "${*: -1}" in
      +%s%N|+%Y-%m-%dT%H:%M:%S.%NZ)
        local value
        IFS= read -r value <"$BATS_TEST_TMPDIR/clock-values" || return 1
        sed -i '1d' "$BATS_TEST_TMPDIR/clock-values"
        [[ $value != FAIL ]] || return 1
        printf '%s\n' "$value" ;;
      *) command date "$@" ;;
    esac
  }
}

# Existing output, timing and phase-order fixtures isolate service admission.
# Docker search image and backing inspection are covered by their own tests.
stub_search_coordinator() {
  m2t_application_idle() { :; }
  m2t_search_service() {
    case $1 in
      preflight|invalidate|start) : ;;
      prepare) printf 'fixture-search:dev\t%s\n' "${M2T_SEARCH_HEAP:-128m}" ;;
      identity|check)
        printf '{"heap":"%s","cpus":2,"image_id":"%s"}\n' \
          "${M2T_SEARCH_HEAP:-128m}" "${FAKE_SEARCH_IMAGE_ID:-sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb}" ;;
      *) return 64 ;;
    esac
  }
}
