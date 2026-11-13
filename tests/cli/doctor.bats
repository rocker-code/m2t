#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  make_worktree "$BATS_TEST_TMPDIR/wt"
  cd "$BATS_TEST_TMPDIR"
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-fixture-1\trunning\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "volume ls --filter label=m2t.instance "*) printf "m2t-fixture-1\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "network ls --filter label=m2t.instance "*) exit 0 ;;
      "ps -a --filter label=m2t.kind=unit "*|"ps -a --filter label=m2t.kind=vendor-build "*) exit 0 ;;
      "volume ls --filter label=m2t.kind=exec "*) printf "m2t-exec-fixture\texec\n" ;;
      "volume ls --filter label=m2t.kind=vendor "*) printf "m2t-vendor-fixture\tvendor\n" ;;
      "volume ls --filter label=m2t.kind=exec-vendor "*) printf "m2t-exec-vendor-fixture\texec-vendor\n" ;;
      "volume ls --filter label=m2t.kind=composer-cache "*) exit 0 ;;
      "ps -aq --filter volume=m2t-exec-fixture"*) exit 0 ;;
      *) exit 1 ;;
    esac'
}

@test "running unit and vendor-build jobs appear in conservative inventory without identifiers" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.kind=unit "*) printf "unit\trunning\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "ps -a --filter label=m2t.kind=vendor-build "*) printf "vendor-build\trunning\n" ;;
      "ps -a --filter label=m2t.instance "*|"volume ls --filter label="*|"network ls --filter label=m2t.instance "*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/wt" doctor
  [ "$status" -eq 0 ]
  [[ "$output" == *'active unit/vendor-build jobs: 2'* ]]
  [[ "$output" == *'active instances/unit jobs in selected worktree: 1'* ]]
  [[ "$output$stderr" != *"$BATS_TEST_TMPDIR"* && -z "$stderr" ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "failed job inventory cannot be reported as empty" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.kind=unit "*) printf "SENTINEL_JOB\n" >&2; exit 1 ;;
      "ps -a --filter label=m2t.instance "*|"volume ls --filter label="*|"network ls --filter label=m2t.instance "*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] resources:'* && "$output$stderr" != *SENTINEL_JOB* ]]
}

@test "outside Magento succeeds with global observations and no state or scratch" {
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 0 ]
  [[ "$output" == *'[N/A] worktree:'* && "$output" == *'[OK] resources:'* ]]
  [ -z "$stderr" ]
  [ ! -e "$XDG_STATE_HOME" ]
  [[ $(cat "$DOCKER_LOG") != *'volume rm'* ]]
  [[ $(cat "$DOCKER_LOG") != *' pull'* ]]
  [[ $(cat "$DOCKER_LOG") != *' build'* ]]
}

@test "explicit valid selection applies project checks without opening credentials" {
  export COMPOSER_AUTH='SECRET_SENTINEL_ENV'
  export M2T_RUNNER_IMAGE='secret-image-SENTINEL_REF'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/wt" doctor
  [ "$status" -eq 0 ]
  [[ "$output" == *'[OK] worktree:'* && "$output" == *'[OK] composer-auth:'* ]]
  [[ "$output" == *'Source override'* && "$output" == *'possible leftovers: 1'* ]]
  [[ "$output$stderr" != *SENTINEL_REF* && "$output$stderr" != *SECRET_SENTINEL_ENV* ]]
  [[ "$output$stderr" != *"$BATS_TEST_TMPDIR"* ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "invalid explicit worktree and unexpected argument return documented errors without disclosure" {
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/private-SENTINEL_PATH" doctor
  [ "$status" -eq 65 ]
  [[ "$output" == *'[FAIL] worktree:'* && "$output$stderr" != *SENTINEL_PATH* ]]
  run --separate-stderr "$M2T_BIN" doctor private-SENTINEL_ARG
  [ "$status" -eq 64 ]
  [[ "$output$stderr" != *SENTINEL_ARG* ]]
  run --separate-stderr "$M2T_BIN" --worktree= doctor
  [ "$status" -eq 65 ]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "missing daemon fails without false empty resource inventory and still checks credentials" {
  rm "$HOME/.composer/auth.json"
  stub_docker 'printf "SENTINEL_PROBE\n"; printf "SENTINEL_ERROR\n" >&2; exit 1'
  export M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/private-SENTINEL_CREDENTIAL_PATH"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/wt" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[FAIL] daemon:'* && "$output" == *'[N/A] resources:'* ]]
  [[ "$output" == *'[WARN] composer-auth:'* ]]
  [[ "$output$stderr" != *SENTINEL_* ]]
}

@test "missing Docker executable reports all dependent checks unavailable" {
  rm "$STUB_BIN/docker"
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[FAIL] docker:'* && "$output" == *'[N/A] compose:'* ]]
  [[ "$output" == *'[N/A] image:'* && "$output" == *'[N/A] resources:'* ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "doctor observes only fixed file presence, ignores overrides and never parses contents" {
  printf 'SENTINEL_FILE_SECRET-not-json\n' >"$HOME/.composer/auth.json"
  export M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/auth.json"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/wt" doctor
  [ "$status" -eq 0 ]
  [[ "$output" == *'Fixed HOME credential file present'* && "$output$stderr" != *SENTINEL_FILE_SECRET* ]]
  rm "$HOME/.composer/auth.json"
  printf 'SENTINEL_OTHER' >"$M2T_COMPOSER_AUTH_FILE"
  COMPOSER_AUTH=SENTINEL_ENV_SECRET run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/wt" doctor
  [ "$status" -eq 0 ]
  [[ "$output" == *'[WARN] composer-auth:'* && "$output$stderr" != *SENTINEL_ENV_SECRET* ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "probe failures and hostile metadata become unknown and never leak either stream" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-fixture-1\texited\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "volume ls --filter label=m2t.instance "*) printf "m2t-fixture-1\tSENTINEL_LABEL\n" ;;
      "network ls --filter label=m2t.instance "*) printf "SENTINEL_BAD\tSENTINEL_PATH\n" ;;
      "volume ls --filter label=m2t.kind=exec "*) printf "SENTINEL_VOLUME\texec\n" ;;
      "volume ls --filter label=m2t.kind=vendor "*) exit 1 ;;
      "ps -a --filter label=m2t.kind="*) exit 0 ;;
      *) printf "SENTINEL_STDOUT\n"; printf "SENTINEL_STDERR\n" >&2; exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] resources:'* ]]
  [[ "$output$stderr" != *SENTINEL* ]]
}

@test "image inspection failure is unknown rather than a misleading cache miss" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) printf "SENTINEL_INSPECT_ERROR\n" >&2; exit 1 ;;
      "image ls -q --filter reference="*) printf "SENTINEL_LIST_ERROR\n" >&2; exit 1 ;;
      "ps -a --filter label="*|"volume ls --filter label="*|"network ls --filter label=m2t.instance "*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] image:'* && "$output$stderr" != *SENTINEL* ]]
}

@test "stopped instance with absent lock is unknown, not orphan or safe to delete" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-fixture-1\texited\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "volume ls --filter label=m2t.instance "*|"network ls --filter label=m2t.instance "*|"volume ls --filter label=m2t.kind="*|"ps -a --filter label=m2t.kind="*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] resources:'* && "$output" != *'orphan'* ]]
}

@test "held instance lock classifies busy without changing the lock" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-fixture-1\texited\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "volume ls --filter label=m2t.instance "*|"network ls --filter label=m2t.instance "*|"volume ls --filter label=m2t.kind="*|"ps -a --filter label=m2t.kind="*) exit 0 ;;
      *) exit 1 ;;
    esac'
  mkdir -p "$XDG_STATE_HOME/m2t/locks"
  lock="$XDG_STATE_HOME/m2t/locks/m2t-fixture-1.lock"
  printf 'fixture lock\n' >"$lock"
  bash -c 'exec 9<"$1"; flock -x 9; exec sleep 8' _ "$lock" &
  holder=$!
  sleep 0.2
  before=$(stat -c '%s:%Y' "$lock")
  run --separate-stderr "$M2T_BIN" doctor
  kill "$holder"
  [ "$status" -eq 0 ]
  [[ "$output" == *'active/busy instances: 1'* ]]
  [ "$before" = "$(stat -c '%s:%Y' "$lock")" ]
}

@test "inconsistent ownership labels cannot be reported as healthy" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-fixture-1\trunning\t%s\n" "$BATS_TEST_TMPDIR/wt" ;;
      "volume ls --filter label=m2t.instance "*) printf "m2t-fixture-1\t/SENTINEL_OTHER\n" ;;
      "network ls --filter label=m2t.instance "*|"volume ls --filter label=m2t.kind="*|"ps -a --filter label=m2t.kind="*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] resources:'* && "$output$stderr" != *SENTINEL_OTHER* ]]
}

@test "prefix-only spoof and injected output cannot establish ownership" {
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) printf "SENTINEL_IMAGE_ERROR\n" >&2; exit 1 ;;
      "image ls -q --filter reference="*) exit 0 ;;
      "ps -a --filter label=m2t.instance "*) printf "m2t-spoof-SENTINEL_NAME\trunning\t/SENTINEL_PATH\n" ;;
      "volume ls --filter label=m2t.instance "*|"network ls --filter label=m2t.instance "*|"volume ls --filter label=m2t.kind="*|"ps -a --filter label=m2t.kind="*) exit 0 ;;
      *) exit 1 ;;
    esac'
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ "$output" == *'[UNKNOWN] resources:'* && "$output$stderr" != *SENTINEL* ]]
}
