#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  repo="$BATS_TEST_TMPDIR/repo with spaces"
  mkdir -p "$repo"
  git -C "$repo" init -q
  printf '{"name":"fixture/hooks"}\n' >"$repo/composer.json"
  hook=$(git -C "$repo" rev-parse --path-format=absolute --git-path hooks)/pre-commit
}

@test "install repeats exactly and uninstall only removes unchanged managed bytes" {
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 0 ]
  [ -x "$hook" ]
  first=$(sha256sum "$hook")
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 0 ]
  [ "$(sha256sum "$hook")" = "$first" ]
  run "$M2T_BIN" --worktree "$repo" hooks install --write
  [ "$status" -eq 64 ]
  run "$M2T_BIN" --worktree "$repo" hooks uninstall
  [ "$status" -eq 0 ]
  [ ! -e "$hook" ]
  run "$M2T_BIN" --worktree "$repo" hooks install --require-coverage-driver
  [ "$status" -eq 0 ]
  printf '\n# owner edit\n' >>"$hook"
  run "$M2T_BIN" --worktree "$repo" hooks uninstall
  [ "$status" -eq 64 ]
  [ -e "$hook" ]
}

@test "occupied, symlink and configured hooks are never changed" {
  printf '#!/bin/sh\nexit 0\n' >"$hook"
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 64 ]
  grep -qx 'exit 0' "$hook"
  rm "$hook"
  ln -s /dev/null "$hook"
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 64 ]
  [ -L "$hook" ]
  git -C "$repo" config core.hooksPath custom
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 64 ]
  [[ $output == *core.hooksPath* ]]
  [ ! -e "$repo/custom/pre-commit" ]
}

@test "linked worktree requires acknowledgement, and unknown sibling fails closed" {
  git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.org commit --allow-empty -qm base
  linked="$BATS_TEST_TMPDIR/linked checkout"
  git -C "$repo" worktree add -qb linked "$linked" >/dev/null
  run "$M2T_BIN" --worktree "$linked" hooks install
  [ "$status" -eq 64 ]
  [[ $output == *--shared* ]]
  printf '{"name":"fixture/linked"}\n' >"$linked/composer.json"
  run "$M2T_BIN" --worktree "$linked" hooks install --shared
  [ "$status" -eq 0 ]
  [ -x "$hook" ]
  run "$M2T_BIN" --worktree "$linked" hooks uninstall --shared
  [ "$status" -eq 0 ]
  [ ! -e "$hook" ]
}

@test "primary checkout with linked sibling requires shared acknowledgement" {
  git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.org commit --allow-empty -qm base
  linked="$BATS_TEST_TMPDIR/linked checkout"
  git -C "$repo" worktree add -qb linked "$linked" >/dev/null
  run "$M2T_BIN" --worktree "$repo" hooks install
  [ "$status" -eq 64 ]
  [[ $output == *--shared* ]]
  [ ! -e "$hook" ]
  run "$M2T_BIN" --worktree "$repo" hooks install --shared
  [ "$status" -eq 0 ]
  [ -x "$hook" ]
  run "$M2T_BIN" --worktree "$repo" hooks install --shared
  [ "$status" -eq 0 ]
  run "$M2T_BIN" --worktree "$repo" hooks uninstall
  [ "$status" -eq 64 ]
  [ -e "$hook" ]
  run "$M2T_BIN" --worktree "$repo" hooks uninstall --shared
  [ "$status" -eq 0 ]
  [ ! -e "$hook" ]
}
