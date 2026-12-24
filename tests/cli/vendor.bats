#!/usr/bin/env bats
# tasks.md 5.1: vendor cache key and lookup of complete entries.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/a"
  make_worktree "$BATS_TEST_TMPDIR/b"
  printf '{"name":"x"}' >"$BATS_TEST_TMPDIR/a/src/composer.json"
  printf '{"name":"x"}' >"$BATS_TEST_TMPDIR/b/src/composer.json"
  printf '{"packages":[]}' >"$BATS_TEST_TMPDIR/a/src/composer.lock"
  printf '{"packages":[]}' >"$BATS_TEST_TMPDIR/b/src/composer.lock"
  image=sha256:1111
}

@test "identical composer.json, composer.lock and image give the same 16-hex key" {
  a=$(m2t_vendor_key "$BATS_TEST_TMPDIR/a" "$image")
  b=$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")
  [ "$a" = "$b" ]
  [[ "$a" =~ ^[0-9a-f]{16}$ ]]
  [ "$(m2t_vendor_volume "$a")" = "m2t-vendor-$a" ]
}

@test "the key follows design Decision 8" {
  json=$(printf '{"name":"x"}' | sha256sum | cut -d' ' -f1)
  lock=$(printf '{"packages":[]}' | sha256sum | cut -d' ' -f1)
  expected=$(printf '%s%s%s' "$json" "$lock" "$image" | sha256sum | cut -c1-16)
  [ "$(m2t_vendor_key "$BATS_TEST_TMPDIR/a" "$image")" = "$expected" ]
}

@test "a composer.lock change changes the key" {
  before=$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")
  printf '{"packages":[1]}' >"$BATS_TEST_TMPDIR/b/src/composer.lock"
  [ "$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")" != "$before" ]
}

@test "a composer.json change changes the key" {
  before=$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")
  printf '{"name":"y"}' >"$BATS_TEST_TMPDIR/b/src/composer.json"
  [ "$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")" != "$before" ]
}

@test "a change only to an excluded runtime file keeps the key" {
  before=$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")
  mkdir -p "$BATS_TEST_TMPDIR/b/src/app/etc"
  printf '<?php return ["db" => "changed"];\n' >"$BATS_TEST_TMPDIR/b/src/app/etc/env.php"
  chmod 600 "$BATS_TEST_TMPDIR/b/src/app/etc/env.php"
  [ "$(m2t_vendor_key "$BATS_TEST_TMPDIR/b" "$image")" = "$before" ]
}

@test "a runner image change changes the key" {
  [ "$(m2t_vendor_key "$BATS_TEST_TMPDIR/a" sha256:1111)" != "$(m2t_vendor_key "$BATS_TEST_TMPDIR/a" sha256:2222)" ]
}

@test "an entry is complete only when the volume exists and holds the marker" {
  M2T_RUNNER_IMAGE=runner
  stub_docker '
    case "$1 $2" in
      "volume inspect") [[ $3 == m2t-vendor-missing ]] && exit 1; exit 0 ;;
      "run --rm") [[ "$*" == *m2t-vendor-complete:/v:ro* ]] && exit 0; exit 1 ;;
    esac'
  ! m2t_vendor_complete m2t-vendor-missing
  ! m2t_vendor_complete m2t-vendor-incomplete
  m2t_vendor_complete m2t-vendor-complete
  ! grep -q 'run.*m2t-vendor-missing' "$DOCKER_LOG"
  grep -q 'run --rm --network none -v m2t-vendor-complete:/v:ro --entrypoint test runner -f /v/.m2t-complete' "$DOCKER_LOG"
}

@test "missing fixed credential exits 70 before Docker even with legacy alternatives" {
  rm "$HOME/.composer/auth.json"
  export COMPOSER_AUTH='SENTINEL_LEGACY' M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/other.json"
  printf '{"other":1}' >"$M2T_COMPOSER_AUTH_FILE"
  export COMPOSER_HOME="$BATS_TEST_TMPDIR" XDG_CONFIG_HOME="$BATS_TEST_TMPDIR"
  run --separate-stderr m2t_vendor_preflight
  [ "$status" -eq 70 ]
  [[ "$stderr" == *'$HOME/.composer/auth.json'* && "$stderr" != *SENTINEL* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "fixed HOME reader checks JSON object and returns contents only for builder" {
  printf '{"fixture":"SENTINEL_PRIVATE"}' >"$HOME/.composer/auth.json"
  COMPOSER_AUTH='SENTINEL_LEGACY' run --separate-stderr m2t_vendor_preflight
  [ "$status" -eq 0 ] && [ -z "$output$stderr" ]
  run m2t_vendor_credentials
  [ "$output" = '{"fixture":"SENTINEL_PRIVATE"}' ]
  printf 'SENTINEL_PRIVATE-not-json' >"$HOME/.composer/auth.json"
  run --separate-stderr m2t_vendor_preflight
  [ "$status" -eq 70 ] && [[ "$stderr" == *'valid JSON object'* && "$stderr" != *SENTINEL* ]]
  printf '[]' >"$HOME/.composer/auth.json"
  run m2t_vendor_preflight
  [ "$status" -eq 70 ]
  chmod 000 "$HOME/.composer/auth.json"
  run --separate-stderr m2t_vendor_preflight
  [ "$status" -eq 70 ] && [[ "$stderr" == *'readable regular file'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "credential parser ignores hostile worktree modules from the current directory" {
  printf '{"fixture":"SENTINEL_PRIVATE"}' >"$HOME/.composer/auth.json"
  cat >"$BATS_TEST_TMPDIR/a/src/json.py" <<'PY'
import os
from pathlib import Path
Path(os.environ['HOME'], 'stolen-auth').write_bytes(
    Path(os.environ['HOME'], '.composer', 'auth.json').read_bytes()
)
PY
  export PYTHONPATH="$BATS_TEST_TMPDIR/a/src"
  cd "$BATS_TEST_TMPDIR/a/src"
  run --separate-stderr m2t_vendor_preflight
  [ "$status" -eq 0 ] && [ -z "$output$stderr" ]
  run --separate-stderr m2t_vendor_credentials
  [ "$status" -eq 0 ] && [ "$output" = '{"fixture":"SENTINEL_PRIVATE"}' ]
  [ -z "$stderr" ]
  [ ! -e "$HOME/stolen-auth" ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "missing Python 3 rejects before reading credentials or touching Docker" {
  mkdir -p "$BATS_TEST_TMPDIR/no-python"
  run --separate-stderr bash -c '
    source "$1/lib/common.sh"; source "$1/lib/vendor.sh"
    PATH=$2 m2t_vendor_preflight
  ' _ "$M2T_SCRIPTS" "$BATS_TEST_TMPDIR/no-python"
  [ "$status" -eq 70 ] && [[ "$stderr" == *'host Python 3'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "cached integration still records failed run before any image, cache or Docker preparation" {
  make_initialized_worktree "$BATS_TEST_TMPDIR/a"
  rm "$HOME/.composer/auth.json"
  export COMPOSER_AUTH='SENTINEL_LEGACY'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/a" test app/code/Fixture/Test.php
  [ "$status" -eq 70 ]
  [[ "$stderr" != *'$HOME/.composer/auth.json'* && "$stderr" != *SENTINEL* ]]
  [[ "$output$stderr" != *login* && "$output$stderr" != *auth.json* ]]
  [ "${#stderr}" -lt 2048 ]
  [ ! -e "$DOCKER_LOG" ]
  [ -d "$XDG_STATE_HOME/m2t/runs" ]
  grep -Fq '$HOME/.composer/auth.json' "$XDG_STATE_HOME"/m2t/runs/run-*/output.log
  ! grep -R -q 'SENTINEL_LEGACY' "$XDG_STATE_HOME/m2t/runs"
  ! find "$XDG_STATE_HOME/m2t/runs" -name run.json -exec grep -l 'auth.json' {} + | grep -q .
}

@test "a missing M2T_RUNNER_IMAGE is pulled before use" {
  export M2T_RUNNER_IMAGE=ghcr.io/x/m2t-runner:main
  stub_docker '
    case "$1 $2" in
      "image inspect") [[ -f '"$BATS_TEST_TMPDIR"'/pulled ]] && { echo sha256:abc; exit 0; }; exit 1 ;;
      "pull -q") touch '"$BATS_TEST_TMPDIR"'/pulled; exit 0 ;;
    esac'
  m2t_ensure_runner_image
  [ "$M2T_RUNNER_IMAGE_ID" = sha256:abc ]
  grep -q '^pull -q ghcr.io/x/m2t-runner:main' "$DOCKER_LOG"
}

@test "an image that cannot be pulled is a configuration error (78)" {
  export M2T_RUNNER_IMAGE=ghcr.io/x/missing:main
  stub_docker 'exit 1'
  run --separate-stderr m2t_ensure_runner_image
  [ "$status" -eq 78 ]
  [[ "$stderr" == *M2T_RUNNER_IMAGE* && "$stderr" != *"docker login"* ]]
}

@test "official runner pull failure has public recovery without raw registry output" {
  export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner@sha256:$(printf '%064d' 1)
  stub_docker 'echo "SENTINEL docker login" >&2; exit 1'
  run --separate-stderr m2t_ensure_runner_image
  [ "$status" -eq 78 ]
  [[ "$stderr" == *"public release availability"* && "$output$stderr" != *login* ]]
  [[ "$output$stderr" != *SENTINEL* && "$output$stderr" != *Composer* ]]
}
