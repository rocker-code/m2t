#!/usr/bin/env bats
# Runs inside the runner image (tests/run.sh): the in-container shared library at /m2t/bin.

bats_require_minimum_version 1.5.0

setup() {
  # shellcheck source=/dev/null
  source /m2t/bin/m2t-lib.sh
}

@test "exit codes follow design Decision 10" {
  [ "$M2T_EX_USAGE" -eq 64 ]
  [ "$M2T_EX_NOWORKTREE" -eq 65 ]
  [ "$M2T_EX_SERVICE" -eq 69 ]
  [ "$M2T_EX_VENDOR" -eq 70 ]
  [ "$M2T_EX_BUSY" -eq 73 ]
  [ "$M2T_EX_PLATFORM" -eq 76 ]
  [ "$M2T_EX_CONFIG" -eq 78 ]
}

@test "CLI exit codes never collide with PHPUnit's 0, 1 and 2" {
  for code in "$M2T_EX_USAGE" "$M2T_EX_NOWORKTREE" "$M2T_EX_SERVICE" "$M2T_EX_VENDOR" \
    "$M2T_EX_BUSY" "$M2T_EX_PLATFORM" "$M2T_EX_CONFIG"; do
    [ "$code" -gt 2 ]
  done
}

@test "logging goes to stderr with the m2t prefix" {
  run --separate-stderr m2t_log "hello"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  [ "$stderr" = "m2t: hello" ]
}

@test "m2t_die prints an error and exits with the given code" {
  run --separate-stderr bash -c 'source /m2t/bin/m2t-lib.sh; m2t_die 76 "platform mismatch"'
  [ "$status" -eq 76 ]
  [ "$stderr" = "m2t: error: platform mismatch" ]
}

@test "exit-code table lists every code" {
  run m2t_exit_code_table
  for code in 0 1 2 64 65 69 70 73 76 78; do
    [[ "$output" == *"  $code "* ]]
  done
}
