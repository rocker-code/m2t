#!/usr/bin/env bats
# tasks.md 4.1: entry point, help and host prerequisites.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  make_initialized_worktree "$BATS_TEST_TMPDIR/wt"
  cd "$BATS_TEST_TMPDIR/wt"
}

@test "--help lists every subcommand and the exit-code table" {
  run "$M2T_BIN" --help
  [ "$status" -eq 0 ]
  for command in test down reset status doctor gc logs help; do
    [[ "$output" == *"  $command"* ]]
  done
  for code in 0 1 2 64 65 69 70 73 76 78; do
    [[ "$output" == *"  $code "* ]]
  done
}

@test "logs help separates operator follow from limited agent diagnosis" {
  run -0 "$M2T_BIN" help
  [[ $output == *'logs [<id>] [--tail N] [-f|--follow]'*'last 100 lines'* ]]
  [[ $output == *'Operator in another terminal: m2t logs -f'* ]]
  [[ $output == *'Agent after failure:'*'m2t logs <id> --tail 30'* ]]
  [[ $output == *'use summaries first'*'Never follow unless the user explicitly asks'* ]]
  [[ $output == *'tail -f, repeated reads, polling or streaming subprocesses'* ]]
  [[ $output == *'Skip complete success logs'*'concrete diagnostic need'* ]]
}

@test "help documents the direct-only private test memory option" {
  run -0 "$M2T_BIN" help
  [[ $output == *'--test-memory'*'Direct test only'*'private run log. Pass before --; off by default.'* ]]
}

@test "doctor help describes read-only context and documented exits" {
  run "$M2T_BIN" --help
  [ "$status" -eq 0 ]
  [[ "$output" == *'doctor    Read-only prerequisites'* ]]
  [[ "$output" == *'project checks are not applicable'* ]]
  [[ "$output" == *'doctor essential check failed or inconclusive'* ]]
}

@test "help needs no docker" {
  run "$M2T_BIN" help
  [ "$status" -eq 0 ]
  [[ "$output" == *"Usage: m2t"* ]]
}

@test "no command prints usage and exits 64" {
  run --separate-stderr "$M2T_BIN"
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"Usage: m2t"* ]]
}

@test "unknown command exits 64" {
  run --separate-stderr "$M2T_BIN" frobnicate
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"unknown command 'frobnicate'"* ]]
}

@test "missing docker is a configuration error (78)" {
  run --separate-stderr "$M2T_BIN" status
  [ "$status" -eq 78 ]
  [[ "$stderr" == *"docker not found"* ]]
}

@test "docker without Compose v2 is a configuration error (78)" {
  stub_docker '[[ $1 == compose ]] && exit 1; exit 0'
  run --separate-stderr "$M2T_BIN" status
  [ "$status" -eq 78 ]
  [[ "$stderr" == *"Docker Compose v2"* ]]
}

@test "unreachable daemon is a configuration error (78)" {
  stub_docker '[[ $1 == version ]] && exit 1; exit 0'
  run --separate-stderr "$M2T_BIN" status
  [ "$status" -eq 78 ]
  [[ "$stderr" == *"cannot reach the Docker daemon"* ]]
}

@test "test without any path exits 64 before touching docker" {
  run --separate-stderr "$M2T_BIN" test
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "test options that need a value exit 64 without one" {
  run "$M2T_BIN" test app --junit
  [ "$status" -eq 64 ]
  run "$M2T_BIN" test app --config
  [ "$status" -eq 64 ]
}

@test "an invalid M2T_PHP_MEMORY_LIMIT is a configuration error (78)" {
  M2T_PHP_MEMORY_LIMIT=lots run --separate-stderr "$M2T_BIN" test app
  [ "$status" -eq 78 ]
  [[ "$stderr" == *M2T_PHP_MEMORY_LIMIT* ]]
}

@test "an invalid M2T_OPCACHE_CLI is rejected before touching Docker" {
  M2T_OPCACHE_CLI=yes run --separate-stderr "$M2T_BIN" test app
  [ "$status" -eq 78 ]
  [[ "$stderr" == *M2T_OPCACHE_CLI* ]]
  [ ! -e "$DOCKER_LOG" ]
}
