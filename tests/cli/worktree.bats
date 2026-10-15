#!/usr/bin/env bats
# tasks.md 4.2: worktree resolution, instance naming and host state.

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
}

@test "same worktree from different subdirectories resolves to the same instance" {
  make_worktree "$BATS_TEST_TMPDIR/feature"
  mkdir -p "$BATS_TEST_TMPDIR/feature/src/app/code/Rancho/Club"
  a=$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/feature/src/app/code/Rancho/Club")
  b=$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/feature/src/dev/tests/integration")
  c=$(cd "$BATS_TEST_TMPDIR/feature" && m2t_resolve_worktree)
  [ "$a" = "$BATS_TEST_TMPDIR/feature" ]
  [ "$a" = "$b" ] && [ "$b" = "$c" ]
  [ "$(m2t_instance_name "$a")" = "$(m2t_instance_name "$c")" ]
}

@test "a symlinked path resolves to the canonical worktree" {
  make_worktree "$BATS_TEST_TMPDIR/real"
  ln -s "$BATS_TEST_TMPDIR/real" "$BATS_TEST_TMPDIR/link"
  [ "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/link/src")" = "$BATS_TEST_TMPDIR/real" ]
}

@test "same basename in different paths yields different instances" {
  make_worktree "$BATS_TEST_TMPDIR/a/feature"
  make_worktree "$BATS_TEST_TMPDIR/b/feature"
  a=$(m2t_instance_name "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/a/feature")")
  b=$(m2t_instance_name "$(m2t_resolve_worktree "$BATS_TEST_TMPDIR/b/feature")")
  [ "$a" != "$b" ]
  [[ "$a" == m2t-feature-* && "$b" == m2t-feature-* ]]
}

@test "instance name is m2t-<slug>-<hash8> with a sanitized, truncated slug" {
  name=$(m2t_instance_name "/tmp/opencode/Issue_404 Rancho.Club-Fixture-Scoped")
  [[ "$name" =~ ^m2t-[a-z0-9-]{1,20}-[0-9a-f]{8}$ ]]
  [[ "$name" == m2t-issue-404-rancho-clu-* ]]
  expected=$(printf '%s' "/tmp/opencode/Issue_404 Rancho.Club-Fixture-Scoped" | sha256sum | cut -c1-8)
  [[ "$name" == *"-$expected" ]]
}

@test "a basename with no usable character still gets a slug" {
  [[ "$(m2t_instance_name "/tmp/___")" =~ ^m2t-wt-[0-9a-f]{8}$ ]]
}

@test "a directory outside any worktree exits 65 naming the expected layout" {
  mkdir -p "$BATS_TEST_TMPDIR/elsewhere"
  cd "$BATS_TEST_TMPDIR/elsewhere"
  run --separate-stderr "$M2T_BIN" test app/code
  [ "$status" -eq 65 ]
  [[ "$stderr" == *"src/composer.json and src/dev/tests/integration"* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "--worktree selects the worktree containing the given path" {
  make_worktree "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$BATS_TEST_TMPDIR/wt/src/app
  cd /
  m2t_select_worktree
  [ "$M2T_WORKTREE" = "$BATS_TEST_TMPDIR/wt" ]
  [ "$M2T_INSTANCE" = "$(m2t_instance_name "$BATS_TEST_TMPDIR/wt")" ]
}

@test "host state lives under XDG_STATE_HOME, outside the worktree" {
  dir=$(m2t_state_dir)
  [ "$dir" = "$XDG_STATE_HOME/m2t" ]
  [ -d "$dir/locks" ] && [ -d "$dir/instances" ]
}
