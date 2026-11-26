#!/usr/bin/env bats
# tasks.md 6.5: m2t gc argument handling (removal itself is verified live).

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "durations parse to seconds" {
  [ "$(m2t_parse_duration 0s)" = 0 ]
  [ "$(m2t_parse_duration 45s)" = 45 ]
  [ "$(m2t_parse_duration 30m)" = 1800 ]
  [ "$(m2t_parse_duration 12h)" = 43200 ]
  [ "$(m2t_parse_duration 2d)" = 172800 ]
}

@test "an invalid duration exits 64" {
  stub_docker 'exit 0'
  run --separate-stderr "$M2T_BIN" gc --idle 3weeks
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"invalid duration '3weeks'"* ]]
}

@test "a busy instance is kept even when its worktree is gone" {
  export GC_FIXTURE_NAME
  GC_FIXTURE_NAME=$(m2t_instance_name /nonexistent/wt)
  stub_docker '
    case "$*" in
      "ps -a --filter label=m2t.instance --format"*) printf "%s\t/nonexistent/wt\tk\n" "$GC_FIXTURE_NAME" ;;
    esac
    exit 0'
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 30' _ "$(m2t_state_dir)/locks/$GC_FIXTURE_NAME.lock" &
  holder=$!
  sleep 0.5
  run --separate-stderr "$M2T_BIN" gc
  kill "$holder"
  [ "$status" -eq 0 ]
  [[ "$stderr" == *"kept $GC_FIXTURE_NAME: a run is in progress"* ]]
  ! grep -q '^rm ' "$DOCKER_LOG"
  ! grep -q '^volume rm' "$DOCKER_LOG"
}

@test "gc retains an active exec vendor cache then removes it after the invocation lock releases" {
  stub_docker '
    case "$*" in
      "volume ls -q --filter label=m2t.kind=exec-vendor") echo m2t-exec-vendor-fixture ;;
      "run --rm --network none -v m2t-exec-vendor-fixture:/v/0:ro alpine:3 du -sb /v")
        printf "0\t/v\n" ;;
    esac
    exit 0'
  lock="$(m2t_state_dir)/locks/exec-vendor-fixture.lock"
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 30' _ "$lock" &
  holder=$!
  sleep 0.3
  run --separate-stderr "$M2T_BIN" gc
  [ "$status" -eq 0 ]
  [[ $stderr == *'kept exec vendor cache fixture'* ]]
  ! grep -q '^volume rm m2t-exec-vendor-fixture' "$DOCKER_LOG"
  kill "$holder"
  wait "$holder" 2>/dev/null || true
  run --separate-stderr "$M2T_BIN" gc
  [ "$status" -eq 0 ]
  [[ $stderr == *'removed exec vendor cache fixture'* ]]
  grep -q '^volume rm m2t-exec-vendor-fixture' "$DOCKER_LOG"
}
