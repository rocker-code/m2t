#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  export PYTHONDONTWRITEBYTECODE=1
  make_worktree "$BATS_TEST_TMPDIR/one"
  make_worktree "$BATS_TEST_TMPDIR/two"
  stub_docker '[[ $1 != info ]] || printf "fixture\n"'
  python3 - "$M2T_HOME/lib" "$XDG_STATE_HOME/m2t" "$BATS_TEST_TMPDIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
state = Path(sys.argv[2])
store = dep.Store(state, daemon="fixture", reuse_legacy_cache=False)
for name in ("one", "two"):
    for scope, job in (("tool", ""), ("unit", ""), ("integration", ""), ("graphql", "job")):
        expected = environment.identity(Path(sys.argv[3]) / name, scope, job, "src")
        environment.ensure(state, expected)
        record = store.worktree(expected)
        record["references"][expected["digest"]] = {"digest":"1"*64, "volume":"retained-fixture", "token":"2"*32}
        dep.atomic_json(store.path / "worktrees" / (expected["worktree_id"] + ".json"), record)
PY
}

@test "vendor reset changes only selected worktree generation and never provisions or deletes" {
  before=$(sha256sum "$BATS_TEST_TMPDIR/one/src/composer.json")
  rm "$HOME/.composer/auth.json"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/one" reset --scope vendor
  [ "$status" = 0 ]
  [[ $output == *'databases and shared revisions retained'* ]]
  [ "$(sha256sum "$BATS_TEST_TMPDIR/one/src/composer.json")" = "$before" ]
  python3 - "$M2T_HOME/lib" "$XDG_STATE_HOME/m2t" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
store = dep.Store(Path(sys.argv[2]), daemon="fixture", reuse_legacy_cache=False)
one = store.worktree(environment.selection(Path(sys.argv[3]) / "one"))
two = store.worktree(environment.selection(Path(sys.argv[3]) / "two"))
assert one["generation"] == 1 and one["references"] == {}
assert one["application_compatibility_pending"] is True
assert two["generation"] == 0 and len(two["references"]) == 4
PY
  ! grep -E 'run |exec |volume |compose |start|stop|rm ' "$DOCKER_LOG"
}

@test "busy worktree refuses vendor reset before namespace or Docker access" {
  selected=$(m2t_environment identity tool "$BATS_TEST_TMPDIR/one" '' src)
  read -r worktree_id name < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["worktree_id"],d["name"])' <<<"$selected"
  )
  m2t_lock_environment_set "$worktree_id" execute 1 "$name"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/one" reset --scope vendor --no-wait
  [ "$status" = 73 ]
  [ ! -e "$DOCKER_LOG" ]
  m2t_unlock_environment
}

@test "vendor reset selects an owned custom Composer root even after manifest loss" {
  root=$BATS_TEST_TMPDIR/custom
  mkdir -p "$root/packages/tool"
  printf '{}\n' >"$root/packages/tool/composer.json"
  m2t_environment ensure tool "$root" '' packages/tool >/dev/null
  rm "$root/packages/tool/composer.json"
  run "$M2T_BIN" --worktree "$root" reset --scope vendor
  [ "$status" = 0 ]
  ! grep -E 'run |exec |volume |compose |start|stop|rm ' "$DOCKER_LOG"
}

@test "vendor reset refuses scope-job ambiguity and corrupted provenance" {
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/one" reset --scope vendor --sandbox-id job
  [ "$status" = 64 ]
  [ ! -e "$DOCKER_LOG" ]
  selected=$(m2t_environment identity integration "$BATS_TEST_TMPDIR/one" '')
  path=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["path"])' <<<"$selected")
  printf '{}\n' >"$path/ownership.json"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/one" reset --scope vendor
  [ "$status" = 78 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "nested file and symlink vendor selectors refresh the execution root association only" {
  root=$BATS_TEST_TMPDIR/one
  ln -s "$root/src" "$BATS_TEST_TMPDIR/selected-link"
  generation=0
  for selector in "$root/src" "$root/src/composer.json" "$BATS_TEST_TMPDIR/selected-link"; do
    run "$M2T_BIN" --worktree "$selector" reset --scope vendor
    [ "$status" = 0 ]
    generation=$((generation + 1))
    python3 -B - "$M2T_HOME/lib" "$XDG_STATE_HOME/m2t" "$root" "$generation" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
store = dep.Store(Path(sys.argv[2]), daemon="fixture", reuse_legacy_cache=False)
assert store.worktree(environment.selection(sys.argv[3]))["generation"] == int(sys.argv[4])
assert len(list((store.path / "worktrees").glob("*.json"))) == 2, "unrelated nested association created"
PY
  done
}

@test "custom layout nested and file lifecycle selectors retain the full owned project root" {
  root=$BATS_TEST_TMPDIR/custom
  mkdir -p "$root/packages/tool"
  printf '{}\n' >"$root/packages/tool/composer.json"
  m2t_environment ensure tool "$root" '' packages/tool >/dev/null
  for selector in "$root/packages/tool" "$root/packages/tool/composer.json"; do
    run "$M2T_BIN" --worktree "$selector" reset --scope vendor
    [ "$status" = 0 ]
  done
  python3 -B - "$M2T_HOME/lib" "$XDG_STATE_HOME/m2t" "$root" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import dependency_store as dep
import environment
store = dep.Store(Path(sys.argv[2]), daemon="fixture", reuse_legacy_cache=False)
assert store.worktree(environment.selection(sys.argv[3]))["generation"] == 2
PY
  run "$M2T_BIN" --worktree "$root/packages/tool/composer.json" down --yes
  [ "$status" = 0 ]
  run m2t_environment verify tool "$root" '' packages/tool
  [ "$status" = 78 ]
  run m2t_environment verify tool "$BATS_TEST_TMPDIR/two" '' src
  [ "$status" = 0 ]
}

@test "Git nested lifecycle selectors match execution root and do not create descendant state" {
  root=$BATS_TEST_TMPDIR/git-project
  make_worktree "$root"
  git -c core.hooksPath=/dev/null init -q "$root"
  m2t_environment ensure tool "$root" '' src >/dev/null
  ln -s "$root/src/composer.json" "$BATS_TEST_TMPDIR/file-link"
  for selector in "$root/src/app/code" "$root/src/composer.json" "$BATS_TEST_TMPDIR/file-link"; do
    M2T_WORKTREE_ARG=$selector
    m2t_exec_project "$selector" ''
    [ "$M2T_EXEC_PROJECT" = "$root" ]
    [ "$(m2t_lifecycle_root)" = "$M2T_EXEC_PROJECT" ]
    run "$M2T_BIN" --worktree "$selector" reset --scope vendor
    [ "$status" = 0 ]
  done
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/file-link" down --yes
  [ "$status" = 0 ]
  run m2t_environment verify tool "$root" '' src
  [ "$status" = 78 ]
}

@test "ambiguous owned custom ancestors fail closed without vendor refresh" {
  root=$BATS_TEST_TMPDIR/custom
  mkdir -p "$root/packages/nested/deeper"
  printf '{}\n' >"$root/packages/composer.json"
  printf '{}\n' >"$root/packages/nested/composer.json"
  m2t_environment ensure tool "$root" '' packages >/dev/null
  m2t_environment ensure tool "$root/packages/nested" '' . >/dev/null
  run "$M2T_BIN" --worktree "$root/packages/nested/deeper" reset --scope vendor
  [ "$status" = 78 ]
  [ ! -e "$DOCKER_LOG" ]
}
