#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  mkdir -p "$BATS_TEST_TMPDIR/project/src/nested" "$BATS_TEST_TMPDIR/project/packages/tool"
  printf '{"name":"fixture/root"}\n' >"$BATS_TEST_TMPDIR/project/composer.json"
  printf '{"name":"fixture/custom"}\n' >"$BATS_TEST_TMPDIR/project/packages/tool/composer.json"
  cd "$BATS_TEST_TMPDIR/project/src/nested"
}

@test "exec selects the root Composer directory from nested CWD and validates argv before Docker" {
  run --separate-stderr "$M2T_BIN" exec
  [ "$status" -eq 64 ]
  run --separate-stderr "$M2T_BIN" exec -- php -v
  [ "$status" -eq 78 ]
  [[ $stderr == *'(Composer: .)'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "exec resolves src and explicit custom Composer directories" {
  rm "$BATS_TEST_TMPDIR/project/composer.json"
  printf '{"name":"fixture/src"}\n' >"$BATS_TEST_TMPDIR/project/src/composer.json"
  run "$M2T_BIN" exec -- php -v
  [ "$status" -eq 78 ]
  [[ $output == *'(Composer: src)'* ]]
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir packages/tool -- php -v
  [ "$status" -eq 78 ]
  [[ $output == *'(Composer: packages/tool)'* ]]
}

@test "exec rejects ambiguous, escaping and missing Composer selection without Docker" {
  rm "$BATS_TEST_TMPDIR/project/composer.json"
  run "$M2T_BIN" exec -- php -v
  [ "$status" -eq 64 ]
  [[ $output == *'--composer-dir'* ]]
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir ../../.. -- php -v
  [ "$status" -eq 64 ]
  [[ $output == *'escapes the project'* ]]
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir absent -- php -v
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "exec conservative vendor classification does not reuse mutable inputs" {
  load_libs
  M2T_EXEC_PROJECT=$BATS_TEST_TMPDIR/project
  M2T_EXEC_DIR=
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  [ "$(m2t_exec_vendor_class)" = cached ]
  printf '{"scripts":{"post-install-cmd":"echo ok"}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"repositories":[{"type":"path","url":"packages/*"}]}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"autoload":{"classmap":["src/"]}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"scr\\u0069pts":{"post-install-cmd":"echo ok"}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"packages":[{"type":"composer-plugin"}]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  printf '{"require":{}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
}

@test "generic cache identity includes image, lock and Composer directory" {
  load_libs
  M2T_EXEC_PROJECT=$BATS_TEST_TMPDIR/project
  M2T_EXEC_DIR=
  M2T_RUNNER_IMAGE_ID=image-one
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  first=$(m2t_exec_cache_key)
  M2T_RUNNER_IMAGE_ID=image-two
  [ "$(m2t_exec_cache_key)" != "$first" ]
  M2T_RUNNER_IMAGE_ID=image-one
  printf '{"packages":[1]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  [ "$(m2t_exec_cache_key)" != "$first" ]
  M2T_EXEC_DIR=packages/tool
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/packages/tool/composer.lock"
  [ "$(m2t_exec_cache_key)" != "$first" ]
}

@test "exec passes literal argv and original nonzero tool status without Compose" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export DOCKER_ARGS=$BATS_TEST_TMPDIR/tool-args
  export DOCKER_HOST_PROJECT=$BATS_TEST_TMPDIR/project
  stub_docker '
case $1 in
  version|rm) exit 0 ;;
  image) [[ " $* " == *" -f {{.Id}} "* ]] && echo sha256:stub; exit 0 ;;
  volume) [[ $2 == create ]] && printf "%s\n" "${*: -1}"; exit 0 ;;
  run)
    if [[ " $* " == *" sha256sum <"* ]]; then
      sha256sum <"$DOCKER_HOST_PROJECT/composer.json"
      printf "no-lock\n"
      exit 0
    fi
    [[ " $* " == *" m2t-exec-copy "* ]] && exit 0
    [[ " $* " == *" m2t-exec-recheck "* ]] && exit 0
    [[ " $* " == *" --entrypoint "* ]] && exit 0
    printf "<%s>\n" "$@" >"$DOCKER_ARGS"
    printf "tool-output\n"
    exit 19 ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" \
    exec -- php -r 'echo $argv[1];' 'a;$(echo injected) "two words"'
  [ "$status" -eq 19 ]
  [ "$output" = tool-output ]
  [[ $stderr == *'exec tool: failed'* && $stderr == *'exec cleanup: done'* ]]
  grep -Fx '<a;$(echo injected) "two words">' "$DOCKER_ARGS"
  ! grep -E '^compose ' "$DOCKER_LOG"
  ! grep -q 'injected' "$stderr"
}

@test "help declares access, trust and literal command boundary" {
  run "$M2T_BIN" --help
  [ "$status" -eq 0 ]
  [[ $output == *'exec [--composer-dir <relative-dir>] [--write] [--git] -- <program>'* ]]
  [[ $output == *'Project code is trusted'* ]]
}
