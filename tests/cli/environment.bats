#!/usr/bin/env bats

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_worktree "$BATS_TEST_TMPDIR/project"
  wt=$BATS_TEST_TMPDIR/project
}

field() { python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"; }

@test "E2E requires an ID and separates account, database and resources across scopes and jobs" {
  run m2t_environment identity e2e "$wt"
  [ "$status" -eq 78 ]
  make_worktree "$BATS_TEST_TMPDIR/other"
  for key in digest account database; do
    selected=$(m2t_environment identity e2e "$wt" one | field "$key")
    [ "$selected" != "$(m2t_environment identity e2e "$wt" two | field "$key")" ]
    [ "$selected" != "$(m2t_environment identity graphql "$wt" one | field "$key")" ]
    [ "$selected" != "$(m2t_environment identity e2e "$BATS_TEST_TMPDIR/other" one | field "$key")" ]
  done
  run "$M2T_BIN" --worktree "$wt" db:sql --scope e2e --sandbox-id one 'SELECT 1'
  [ "$status" -eq 64 ]
}

@test "v2 identity is deterministic canonical bounded and read-only" {
  ln -s "$wt" "$BATS_TEST_TMPDIR/link"
  a=$(m2t_environment identity integration "$wt")
  b=$(m2t_environment identity integration "$BATS_TEST_TMPDIR/link")
  [ "$a" = "$b" ]
  [ ! -e "$XDG_STATE_HOME" ]
  database=$(field database <<<"$a")
  account=$(field account <<<"$a")
  [[ "$database" =~ ^m2t_[a-f0-9]{8}_[a-f0-9]{12}_it$ ]]
  [ "${#account}" -le 32 ]
}

@test "non-Git Composer projects same basenames and relocation have distinct identity" {
  make_worktree "$BATS_TEST_TMPDIR/other/project"
  a=$(m2t_environment identity integration "$wt" | field digest)
  b=$(m2t_environment identity integration "$BATS_TEST_TMPDIR/other/project" | field digest)
  [ "$a" != "$b" ]
  mv "$wt" "$BATS_TEST_TMPDIR/moved"
  c=$(m2t_environment identity integration "$BATS_TEST_TMPDIR/moved" | field digest)
  [ "$a" != "$c" ]
}

@test "standalone Composer root works without a Magento layout" {
  mkdir "$BATS_TEST_TMPDIR/standalone"
  printf '{}' >"$BATS_TEST_TMPDIR/standalone/composer.json"
  run m2t_environment ensure tool "$BATS_TEST_TMPDIR/standalone"
  [ "$status" -eq 0 ]
  [ -f "$(field path <<<"$output")/ownership.json" ]
}

@test "non-Git custom Composer selection retains project root identity" {
  root=$BATS_TEST_TMPDIR/custom-project
  mkdir -p "$root/packages/tool" "$root/packages/another"
  printf '{}' >"$root/packages/tool/composer.json"
  printf '{}' >"$root/packages/another/composer.json"
  M2T_WORKTREE_ARG=$root
  m2t_exec_project "$root" packages/tool
  [ "$M2T_EXEC_PROJECT" = "$root" ]
  a=$(m2t_environment ensure tool "$M2T_EXEC_PROJECT" '' "$M2T_EXEC_DIR")
  b=$(m2t_environment verify tool "$root" '' packages/another)
  [ "$a" = "$b" ]
  project=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["identity"]["project"]["path"])' <<<"$a")
  [ "$project" = "$root" ]
  [ ! -e "$root/composer.json" ] && [ ! -e "$root/src/composer.json" ]
}

@test "custom Composer selection rejects absolute missing and escaping directories without state" {
  root=$BATS_TEST_TMPDIR/custom-project
  mkdir -p "$root" "$BATS_TEST_TMPDIR/outside"
  printf '{}' >"$BATS_TEST_TMPDIR/outside/composer.json"
  ln -s "$BATS_TEST_TMPDIR/outside" "$root/escape"
  for directory in / ../outside escape missing ''; do
    run m2t_environment ensure tool "$root" '' "$directory"
    [ "$status" -eq 78 ]
    [ ! -e "$XDG_STATE_HOME" ]
  done
}

@test "concurrent ownership creation publishes one complete private record" {
  m2t_environment ensure integration "$wt" >"$BATS_TEST_TMPDIR/a" &
  first=$!
  m2t_environment ensure integration "$wt" >"$BATS_TEST_TMPDIR/b" &
  second=$!
  wait "$first"
  wait "$second"
  cmp "$BATS_TEST_TMPDIR/a" "$BATS_TEST_TMPDIR/b"
  run m2t_environment verify integration "$wt"
  [ "$status" -eq 0 ]
}

@test "linked worktrees share project identity not mutable environment identity" {
  git -C "$wt" init -q
  git -C "$wt" -c user.name=test -c user.email=test@example.invalid commit -qm initial --allow-empty
  git -C "$wt" worktree add -q -b linked "$BATS_TEST_TMPDIR/linked"
  a=$(m2t_environment identity integration "$wt")
  b=$(m2t_environment identity integration "$BATS_TEST_TMPDIR/linked")
  [ "$(field project_id <<<"$a")" = "$(field project_id <<<"$b")" ]
  [ "$(field digest <<<"$a")" != "$(field digest <<<"$b")" ]
}

@test "scopes and jobs have independent identities and invalid jobs fail" {
  a=$(m2t_environment identity integration "$wt" | field digest)
  b=$(m2t_environment identity graphql "$wt" | field digest)
  c=$(m2t_environment identity graphql "$wt" ci-1 | field digest)
  d=$(m2t_environment identity graphql "$wt" ci-2 | field digest)
  [ "$a" != "$b" ] && [ "$b" != "$c" ] && [ "$c" != "$d" ]
  run m2t_environment identity integration "$wt" ci-1
  [ "$status" -eq 78 ]
  run m2t_environment identity graphql "$wt" ../invalid
  [ "$status" -eq 78 ]
}

@test "private ownership is idempotent and verify never creates missing state" {
  run m2t_environment verify integration "$wt"
  [ "$status" -eq 78 ]
  [ ! -e "$XDG_STATE_HOME" ]
  a=$(m2t_environment ensure integration "$wt")
  b=$(m2t_environment verify integration "$wt")
  [ "$a" = "$b" ]
  [ "$a" = "$(m2t_environment ensure integration "$wt")" ]
  path=$(field path <<<"$a")
  [ "$(stat -c %a "$path")" = 700 ]
  [ "$(stat -c %a "$path/ownership.json")" = 600 ]
}

@test "full digest collision and missing provenance are refused without overwrite" {
  a=$(m2t_environment ensure integration "$wt")
  path=$(field path <<<"$a")
  python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["digest"]="0"*64; open(p,"w").write(json.dumps(d))' "$path/ownership.json"
  before=$(sha256sum "$path/ownership.json")
  run m2t_environment ensure integration "$wt"
  [ "$status" -eq 78 ]
  [ "$before" = "$(sha256sum "$path/ownership.json")" ]
  rm "$path/ownership.json"
  run m2t_environment ensure integration "$wt"
  [ "$status" -eq 78 ]
  [ ! -e "$path/ownership.json" ]
}

@test "foreign permissions and symlinked private storage are refused" {
  a=$(m2t_environment ensure integration "$wt")
  path=$(field path <<<"$a")
  chmod 644 "$path/ownership.json"
  run m2t_environment verify integration "$wt"
  [ "$status" -eq 78 ]
  mv "$path" "$path.saved"
  ln -s "$path.saved" "$path"
  run m2t_environment ensure integration "$wt"
  [ "$status" -eq 78 ]
}
