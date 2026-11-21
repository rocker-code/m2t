#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

hex() { printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n'; }

# Synthetic Docker output uses the same per-field encoding and full IDs as the
# real Go template. The unchanged live smoke exercises the real Docker CLI.
doctor_row() {
  local probe=$1 id=$2
  if [[ $probe == container || $probe == network || $probe == unit || $probe == vendor-build || $probe == refs ]]; then
    printf -v id '%064d' "$id"
  fi
  printf '|%s|%s|%s|%s|\n' "$(hex "$id")" "$(hex "${3:-}")" "$(hex "${4:-}")" "$(hex "${5:-}")" \
    >>"$DOCTOR_FIXTURES/$probe"
}

empty_inventory() {
  export DOCTOR_FIXTURES
  DOCTOR_FIXTURES=$(mktemp -d "$BATS_TEST_TMPDIR/inventory.XXXXXXXX")
}

setup() {
  common_setup
  wt="$BATS_TEST_TMPDIR/wt"
  other="$BATS_TEST_TMPDIR/other worktree"
  make_worktree "$wt"
  make_worktree "$other"
  cd "$BATS_TEST_TMPDIR"
  empty_inventory
  doctor_row container 11 m2t-fixture-1 running "$wt"
  doctor_row volume m2t-fixture-volume m2t-fixture-1 '' "$wt"
  doctor_row exec m2t-exec-fixture exec
  doctor_row vendor m2t-vendor-fixture vendor
  doctor_row exec-vendor m2t-exec-vendor-fixture exec-vendor
  stub_docker '
    case "$*" in
      "compose version"|"version --format"*) exit 0 ;;
      "image inspect "*) printf "SENTINEL_INSPECT_ERROR\n" >&2; exit 1 ;;
      "image ls -q --filter reference="*)
        [[ ! -e "$DOCTOR_FIXTURES/image.fail" ]] && exit 0
        printf "SENTINEL_LIST_ERROR\n" >&2; exit 1 ;;
      "ps -a --no-trunc --filter label=m2t.instance --format "*) probe=container ;;
      "volume ls --filter label=m2t.instance --format "*) probe=volume ;;
      "network ls --no-trunc --filter label=m2t.instance --format "*) probe=network ;;
      "ps -a --no-trunc --filter label=m2t.kind=unit --format "*) probe=unit ;;
      "ps -a --no-trunc --filter label=m2t.kind=vendor-build --format "*) probe=vendor-build ;;
      "volume ls --filter label=m2t.kind=exec --format "*) probe=exec ;;
      "volume ls --filter label=m2t.kind=vendor --format "*) probe=vendor ;;
      "volume ls --filter label=m2t.kind=exec-vendor --format "*) probe=exec-vendor ;;
      "volume ls --filter label=m2t.kind=composer-cache --format "*) probe=composer-cache ;;
      "ps -a --no-trunc --filter volume=m2t-exec-fixture --format "*) probe=refs ;;
      *) printf "SENTINEL_UNEXPECTED\n" >&2; exit 1 ;;
    esac
    if [[ -e "$DOCTOR_FIXTURES/$probe.fail" ]]; then
      printf "SENTINEL_PROBE_STDOUT\n"
      printf "SENTINEL_PROBE_STDERR\n" >&2
      exit 1
    fi
    if [[ -e "$DOCTOR_FIXTURES/$probe" ]]; then
      cat "$DOCTOR_FIXTURES/$probe"
    fi'
}

prepare_lock() {
  mkdir -p "$XDG_STATE_HOME/m2t/locks"
  lock="$XDG_STATE_HOME/m2t/locks/${1:-m2t-fixture-1}.lock"
  printf 'fixture lock\n' >"$lock"
}

assert_unknown() {
  [ "$status" -eq 78 ]
  [[ $output == *'[UNKNOWN] resources:'* && $output == *'[FAIL] summary:'* ]]
  [[ $output$stderr != *SENTINEL* && $output$stderr != *"$BATS_TEST_TMPDIR"* && -z $stderr ]]
}

@test "outside Magento succeeds with global observations and only read-only Docker probes" {
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'[N/A] worktree:'* && $output == *'[OK] resources:'* && $output == *'[OK] summary:'* ]]
  [[ $output != *selected-resources* && -z $stderr ]]
  [[ $output == *'reusable caches: 2'* && $output == *'possible leftovers: 1'* ]]
  [[ $output == *'Possible leftover; no container references observed. Inspect locally'* ]]
  [ ! -e "$XDG_STATE_HOME" ]
  mapfile -t probes < "$DOCKER_LOG"
  [ "${#probes[@]}" -eq 14 ]
  local probe
  for probe in "${probes[@]}"; do
    case $probe in
      "compose version"|"version --format "*|"image inspect "*|"image ls -q --filter reference="*|\
      "ps -a --no-trunc --filter label=m2t."*|"ps -a --no-trunc --filter volume=m2t-exec-fixture "*|\
      "volume ls --filter label=m2t."*|"network ls --no-trunc --filter label=m2t.instance "*) ;;
      *) return 1 ;;
    esac
  done
}

@test "explicit and implicit valid selections apply project checks without disclosing data" {
  export COMPOSER_AUTH='SECRET_SENTINEL_ENV'
  export M2T_RUNNER_IMAGE='secret-image-SENTINEL_REF'
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'[OK] worktree:'* && $output == *'[OK] composer-auth:'* && $output == *'Source override'* ]]
  [[ $output$stderr != *SENTINEL* && $output$stderr != *"$wt"* ]]
  [[ $output == *'active instances/unit jobs in selected worktree: 1'* ]]
  explicit_output=$output
  cd "$wt/src/dev/tests"
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 0 ]
  [ "$output" = "$explicit_output" ]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "invalid explicit worktree and unexpected argument return documented errors without disclosure" {
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/private-SENTINEL_PATH" doctor
  [ "$status" -eq 65 ]
  [[ $output == *'[FAIL] worktree:'* && $output$stderr != *SENTINEL_PATH* ]]
  run --separate-stderr "$M2T_BIN" doctor private-SENTINEL_ARG
  [ "$status" -eq 64 ]
  [[ $output$stderr != *SENTINEL_ARG* ]]
  run --separate-stderr "$M2T_BIN" --worktree= doctor
  [ "$status" -eq 65 ]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "missing daemon fails without false empty resource inventory and still checks credentials" {
  rm "$HOME/.composer/auth.json"
  stub_docker 'printf "SENTINEL_PROBE\n"; printf "SENTINEL_ERROR\n" >&2; exit 1'
  export M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/private-SENTINEL_CREDENTIAL_PATH"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 78 ]
  [[ $output == *'[FAIL] daemon:'* && $output == *'[N/A] resources:'* ]]
  [[ $output == *'[WARN] composer-auth:'* && $output$stderr != *SENTINEL_* ]]
}

@test "missing Docker executable reports all dependent checks unavailable" {
  rm "$STUB_BIN/docker"
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ $output == *'[FAIL] docker:'* && $output == *'[N/A] compose:'* ]]
  [[ $output == *'[N/A] image:'* && $output == *'[N/A] resources:'* ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "doctor observes only fixed file presence, ignores overrides and never parses contents" {
  printf 'SENTINEL_FILE_SECRET-not-json\n' >"$HOME/.composer/auth.json"
  export M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/auth.json"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'Fixed HOME credential file present'* && $output$stderr != *SENTINEL_FILE_SECRET* ]]
  rm "$HOME/.composer/auth.json"
  printf 'SENTINEL_OTHER' >"$M2T_COMPOSER_AUTH_FILE"
  COMPOSER_AUTH=SENTINEL_ENV_SECRET run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'[WARN] composer-auth:'* && $output$stderr != *SENTINEL_ENV_SECRET* ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "image inspection failure is unknown rather than a misleading cache miss" {
  touch "$DOCTOR_FIXTURES/image.fail"
  run --separate-stderr "$M2T_BIN" doctor
  [ "$status" -eq 78 ]
  [[ $output == *'[UNKNOWN] image:'* && $output == *'[OK] resources:'* && $output$stderr != *SENTINEL* ]]
}

@test "running and stopped unit and vendor-build jobs are observations; only unit contributes to selected counts" {
  doctor_row unit 21 unit running "$wt"
  doctor_row unit 22 unit exited "$wt"
  doctor_row vendor-build 31 vendor-build running
  doctor_row vendor-build 32 vendor-build exited
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'active unit/vendor-build jobs: 2'* && $output == *'stopped unit/vendor-build jobs: 2'* ]]
  [[ $output == *'active instances/unit jobs in selected worktree: 2; stopped instances/unit jobs: 1'* ]]
  [[ $output$stderr != *"$BATS_TEST_TMPDIR"* && -z $stderr ]]
  [ ! -e "$XDG_STATE_HOME" ]
}

@test "a free read-only lock preserves the stopped observation and only affects its proven worktree" {
  empty_inventory
  doctor_row container 11 m2t-fixture-1 exited "$other"
  prepare_lock
  chmod a-w "$lock"
  local before
  before=$(stat -c '%s:%Y:%a' "$lock")
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[OK] selected-resources:'* ]]
  [[ $output == *'[OK] instance-container #1: Stopped container observed'* ]]
  [[ $output == *'[UNKNOWN] instance-container #1: Lock free; instance liveness unverified.'* ]]
  run --separate-stderr "$M2T_BIN" --worktree "$other" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree is affected.'* ]]
  run --separate-stderr "$M2T_BIN" doctor
  assert_unknown
  [[ $output != *selected-resources* && $output != *'orphan'* ]]
  [ "$(cat "$lock")" = 'fixture lock' ]
  [ "$before" = "$(stat -c '%s:%Y:%a' "$lock")" ]
}

@test "held instance lock classifies busy without changing the lock" {
  empty_inventory
  doctor_row container 11 m2t-fixture-1 exited "$wt"
  prepare_lock
  local held_fd before
  exec {held_fd}<"$lock"
  flock -x "$held_fd"
  before=$(stat -c '%s:%Y' "$lock")
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  exec {held_fd}<&-
  [ "$status" -eq 0 ]
  [[ $output == *'active/busy instances: 1'* && $output == *'existing lock is held'* ]]
  [[ $output == *'Stopped container observed'* && $output == *'[OK] selected-resources:'* ]]
  [ "$before" = "$(stat -c '%s:%Y' "$lock")" ]
}

@test "missing, unsafe and failed lock probes are not contention" {
  empty_inventory
  doctor_row container 11 m2t-fixture-1 exited "$wt"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'Lock missing or unavailable'* && $output == *'Stopped container observed'* ]]
  [ ! -e "$XDG_STATE_HOME" ]
  prepare_lock
  mv "$lock" "$lock.target"
  ln -s "$lock.target" "$lock"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'Unsafe lock path'* && $output != *'Instance busy'* ]]
  mv -T "$lock.target" "$lock"
  printf '#!/bin/sh\nprintf "SENTINEL_FLOCK\\n" >&2\nexit 1\n' >"$STUB_BIN/flock"
  chmod +x "$STUB_BIN/flock"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'Lock probe failed'* && $output != *'Instance busy'* ]]
  [ "$(cat "$lock")" = 'fixture lock' ]
}

@test "foreign volume/network-only groups require canonical and consistent origin" {
  empty_inventory
  doctor_row volume m2t-foreign-volume m2t-fixture-1 '' "$other"
  prepare_lock
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[OK] selected-resources:'* && $output == *'[WARN] instance-volume #1: Possible leftover instance volume/network'* ]]
  run --separate-stderr "$M2T_BIN" --worktree "$other" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] selected-resources:'* ]]
  doctor_row network 18 m2t-fixture-1 '' "$wt"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] instance-network #1: Ownership conflicts with instance-volume #1'* ]]
  [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree cannot be excluded'* ]]
  doctor_row container 11 m2t-fixture-1 running "$other"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] instance-network #1: Ownership conflicts with instance-container #1'* ]]
  [[ $output == *'active/busy instances: 1'* && $output == *'[UNKNOWN] selected-resources:'* ]]
  local bad
  ln -s "$other" "$BATS_TEST_TMPDIR/alias"
  for bad in "$BATS_TEST_TMPDIR/alias" "$other/../other worktree" "$BATS_TEST_TMPDIR/no-longer-exists"; do
    empty_inventory
    doctor_row volume m2t-foreign-volume m2t-fixture-1 '' "$bad"
    run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
    assert_unknown
    [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree cannot be excluded'* ]]
  done
}

@test "failed instance or unit listing overrides otherwise foreign evidence without treating the probe as empty" {
  local probe source
  for probe in container volume network unit; do
    empty_inventory
    doctor_row volume m2t-foreign-volume m2t-fixture-1 '' "$other"
    doctor_row vendor m2t-vendor-fixture vendor
    touch "$DOCTOR_FIXTURES/$probe.fail"
    source=$probe
    [[ $probe == unit ]] || source=instance-$probe
    run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
    assert_unknown
    [[ $output == *"[UNKNOWN] $source inventory: Docker inventory probe failed."* ]]
    [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree cannot be excluded'* ]]
    [[ $output == *'reusable caches: 1'* && $output != *': 0;'* ]]
  done
}

@test "valid transitional foreign unit is separable but a transitional selected instance is not stopped" {
  empty_inventory
  doctor_row unit 21 unit paused "$other"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] unit #1: Potentially active job'* && $output == *'[OK] selected-resources:'* ]]
  doctor_row container 11 m2t-fixture-1 restarting "$wt"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'Potentially active container state'* && $output == *'[UNKNOWN] selected-resources:'* ]]
  [[ $output != *'Stopped container observed'* ]]
}

@test "removing containers retain worktree attribution but an unrecognized state fails closed" {
  empty_inventory
  doctor_row container 11 m2t-fixture-1 removing "$other"
  doctor_row unit 21 unit removing "$other"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] instance-container #1: Potentially active container state.'* ]]
  [[ $output == *'[UNKNOWN] unit #1: Potentially active job'* && $output == *'[OK] selected-resources:'* ]]
  [[ $output != *'Stopped container observed'* && $output != *'stopped unit/vendor-build jobs: 1'* ]]

  run --separate-stderr "$M2T_BIN" --worktree "$other" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree is affected.'* ]]

  doctor_row container 12 m2t-fixture-2 SENTINEL_UNKNOWN_STATE "$other"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] instance-container #2: Invalid ownership, kind or state metadata.'* ]]
  [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'Selected worktree cannot be excluded'* ]]
}

@test "shared-cache probe failure is isolated only with trustworthy independent broad volume evidence" {
  local probe
  for probe in vendor exec-vendor composer-cache; do
    empty_inventory
    # This one Docker volume is labeled both m2t.instance and m2t.kind.
    doctor_row volume m2t-dual-volume m2t-fixture-1 '' "$other"
    doctor_row "$probe" m2t-dual-volume "$probe"
    touch "$DOCTOR_FIXTURES/$probe.fail"
    run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
    assert_unknown
    [[ $output == *"[UNKNOWN] $probe inventory: Shared-cache listing failed."* ]]
    [[ $output == *'[UNKNOWN] instance-volume #1: Lock missing or unavailable'* && $output == *'[OK] selected-resources:'* ]]
    touch "$DOCTOR_FIXTURES/volume.fail"
    run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
    assert_unknown
    [[ $output == *'[UNKNOWN] instance-volume inventory: Docker inventory probe failed.'* && $output == *'[UNKNOWN] selected-resources:'* ]]
    rm "$DOCTOR_FIXTURES/volume.fail"
    doctor_row volume m2t-dual-volume m2t-fixture-2 '' "$other"
    run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
    assert_unknown
    [[ $output == *'[UNKNOWN] instance-volume inventory: Docker inventory has invalid framing or ambiguous identities.'* ]]
    [[ $output == *'[UNKNOWN] selected-resources:'* && $output != *'instance-volume #'* ]]
  done
}

@test "inconclusive shared vendor builds are not separable from the selected worktree" {
  empty_inventory
  touch "$DOCTOR_FIXTURES/vendor-build.fail"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] vendor-build inventory: Docker inventory probe failed.'* && $output == *'[UNKNOWN] selected-resources:'* ]]
  rm "$DOCTOR_FIXTURES/vendor-build.fail"
  doctor_row vendor-build 31 vendor-build created
  doctor_row vendor-build 32 vendor-build SENTINEL_STATE
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] vendor-build #1: Potentially active job'* && $output == *'[UNKNOWN] vendor-build #2: Invalid ownership'* ]]
  [[ $output == *'[UNKNOWN] selected-resources:'* ]]
}

@test "exec references distinguish attached from failed or malformed without false leftover observations" {
  doctor_row refs 41
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  [ "$status" -eq 0 ]
  [[ $output == *'attached exec volumes: 1'* && $output != *'Possible leftover;'* ]]
  touch "$DOCTOR_FIXTURES/refs.fail"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] exec #1: Container-reference probe failed.'* && $output == *'[UNKNOWN] selected-resources:'* ]]
  [[ $output != *'Possible leftover;'* ]]
  rm "$DOCTOR_FIXTURES/refs.fail"
  printf 'SENTINEL_INVALID_REFERENCE\n' >>"$DOCTOR_FIXTURES/refs"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] exec #1: Container-reference probe returned malformed data.'* && $output == *'[UNKNOWN] selected-resources:'* ]]
  [[ $output != *'Possible leftover;'* ]]
}

@test "hostile metadata cannot create extra rows and malformed framing has no ordinal" {
  doctor_row container 12 m2t-spoof-SENTINEL_NAME running "$wt"
  doctor_row container 13 m2t-fixture-2 exited "$wt"$'\n|injected|\tSENTINEL_PATH'
  printf 'SENTINEL_BAD_FRAMING\n' >"$DOCTOR_FIXTURES/network"
  doctor_row vendor SENTINEL_CACHE composer-cache
  touch "$DOCTOR_FIXTURES/exec.fail"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'instance-container #2: Invalid ownership'* && $output == *'instance-container #3: Invalid ownership'* ]]
  [[ $output == *'instance-network inventory: Docker inventory has invalid framing'* && $output != *'instance-network #'* ]]
  [[ $output == *'vendor #1: Invalid ownership'* && $output == *'exec inventory: Docker inventory probe failed.'* ]]
  [[ $output == *'[UNKNOWN] selected-resources:'* && $output == *'active/busy instances: 1'* ]]
  [[ $output$stderr != *"$(hex "$wt")"* && $output$stderr != *"$(hex SENTINEL_CACHE)"* ]]
}

@test "redacted references follow C-sorted full inventory and fixed group anchor priority" {
  empty_inventory
  doctor_row volume SENTINEL_Z m2t-last '' "$other"
  doctor_row volume SENTINEL_A m2t-healthy '' "$wt"
  doctor_row volume SENTINEL_A-extra m2t-first '' "$other"
  doctor_row container 12 m2t-healthy running "$wt"
  doctor_row container 11 m2t-last exited "$other"
  doctor_row volume SENTINEL_C m2t-middle '' "$other"
  prepare_lock m2t-first
  ln -s "$lock" "$XDG_STATE_HOME/m2t/locks/m2t-middle.lock"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  # C-sorted native volume names: A (healthy), A-extra (free), C (unsafe), Z
  # (reported by its container, which sorts before the healthy container).
  [[ $output == *'[UNKNOWN] instance-volume #2: Lock free'* && $output == *'[UNKNOWN] instance-volume #3: Unsafe lock path'* ]]
  [[ $output == *'[UNKNOWN] instance-container #1: Lock missing or unavailable'* && $output != *'instance-volume #4'* ]]
  local first=$output data probe
  for probe in volume container; do
    data=$(tac "$DOCTOR_FIXTURES/$probe")
    printf '%s\n' "$data" >"$DOCTOR_FIXTURES/$probe"
  done
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [ "$output" = "$first" ]
  [[ $output$stderr != *m2t-last* && $output$stderr != *"$(printf '%064d' 11)"* ]]
  [[ $output$stderr != *"$(hex SENTINEL_A)"* && $output$stderr != *"$(hex SENTINEL_A-extra)"* ]]

  printf 'SENTINEL_BAD_FRAMING\n' >>"$DOCTOR_FIXTURES/volume"
  run --separate-stderr "$M2T_BIN" --worktree "$wt" doctor
  assert_unknown
  [[ $output == *'[UNKNOWN] instance-volume inventory: Docker inventory has invalid framing'* && $output != *'instance-volume #'* ]]
}
