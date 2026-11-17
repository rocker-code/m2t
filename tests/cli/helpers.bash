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

# make_worktree <path>: the minimal layout m2t recognizes.
make_worktree() {
  mkdir -p "$1/src/dev/tests/integration/etc" "$1/src/app/code"
  echo '{}' >"$1/src/composer.json"
  echo '{}' >"$1/src/composer.lock"
}

# stub_docker <script body>: a docker executable that logs its arguments, then runs <body>.
stub_docker() {
  cat >"$STUB_BIN/docker" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >>"$DOCKER_LOG"
$1
STUB
  chmod +x "$STUB_BIN/docker"
}

# load_libs: source the CLI libraries into the test shell, as bin/m2t does.
load_libs() {
  M2T_HOME=$M2T_SCRIPTS
  M2T_SOURCE=$M2T_REPO
  local lib
  for lib in common cli worktree lock image vendor instance run_registry output_capture cmd_runs batch_manifest cmd_batch cmd_test cmd_unit cmd_exec cmd_graphql cmd_db_sql cmd_down cmd_reset cmd_status cmd_gc; do
    # shellcheck source=/dev/null
    source "$M2T_SCRIPTS/lib/$lib.sh"
  done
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
