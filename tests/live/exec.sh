#!/usr/bin/env bash
# Disposable projects only; never mount the consumer's Magento checkout.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
image=${M2T_RUNNER_IMAGE:-m2t-runner:dev}
fixture=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-exec-live.XXXXXXXX")
export XDG_STATE_HOME=$fixture/state
cleanup() {
  if [[ -n ${fixture_container:-} ]] &&
      [[ $(docker inspect --format '{{index .Config.Labels "m2t.fixture"}}' "$fixture_container" 2>/dev/null || true) == issue36 ]]; then
    docker rm -f "$fixture_container" >/dev/null || true
  fi
  if [[ -n ${volume:-} && -n ${namespace:-} && -n ${token:-} ]] &&
      [[ $(docker volume inspect --format '{{index .Labels "m2t.kind"}}|{{index .Labels "m2t.namespace"}}|{{index .Labels "m2t.invocation"}}|{{index .Labels "m2t.role"}}' "$volume" 2>/dev/null || true) == "exec|$namespace|$token|source" ]]; then
    docker volume rm "$volume" >/dev/null || true
  fi
  chmod -R u+rwX "$fixture" 2>/dev/null || true
  rm -rf -- "$fixture"
}
trap cleanup EXIT
export M2T_RUNNER_IMAGE=$image
cli=$root/bin/m2t

lock() {
  docker run --rm --network none -u "$(id -u):$(id -g)" \
    -e HOME=/tmp -v "$1:/project" -w /project "$image" \
    composer update --no-install --no-interaction --no-progress --no-audit >/dev/null
}
project=$fixture/root
mkdir -p "$project/app/etc"
printf '{"name":"fixture/root","description":"%s","require":{}}\n' \
  "${fixture##*/}" >"$project/composer.json"
lock "$project"
output=$fixture/output
outside=$fixture/outside
mkdir -p "$outside"
for location in "$project" "$outside"; do
  ( cd "$location"
    M2T_COMPOSER_AUTH_FILE="$fixture/absent-auth.json" "$cli" exec -- php -v \
      >"$output" 2>"$fixture/preflight-stages"
  )
  grep -q '^PHP ' "$output"
  grep -q 'project, source copy, vendor and coverage skipped' "$fixture/preflight-stages"
  if grep -q 'exec source copy: started\|exec vendor: fresh build' "$fixture/preflight-stages"; then
    echo 'preflight unexpectedly prepared source or vendor' >&2
    exit 1
  fi
done
test ! -e "$outside/vendor"
test ! -e "$project/vendor"
mkdir -p "$fixture/preflight-wrapper"
real_docker=$(command -v docker)
cat >"$fixture/preflight-wrapper/docker" <<'SH'
#!/usr/bin/env bash
if [[ $1 == run && " $* " == *' php -v ' ]]; then
  set -- "${@:1:$#-2}" php -r 'fwrite(STDOUT,"preflight-before\n"); sleep(12);'
fi
exec "$M2T_REAL_DOCKER" "$@"
SH
chmod +x "$fixture/preflight-wrapper/docker"
( cd "$outside"; PATH="$fixture/preflight-wrapper:$PATH" M2T_REAL_DOCKER="$real_docker" \
    exec \
    "$cli" exec -- php -v >"$fixture/preflight-output" 2>"$fixture/preflight-stages" ) &
preflight_pid=$!
for _ in {1..300}; do
  grep -q '^preflight-before$' "$fixture/preflight-output" 2>/dev/null && break
  sleep 0.05
done
grep -q '^preflight-before$' "$fixture/preflight-output" || {
  cat "$fixture/preflight-output" "$fixture/preflight-stages" >&2
  exit 1
}
kill -TERM "$preflight_pid" || {
  echo 'preflight process exited before signal' >&2
  cat "$fixture/preflight-stages" >&2
  exit 1
}
set +e
wait "$preflight_pid"
status=$?
set -e
test "$status" -eq 130 || {
  echo "preflight interrupt returned $status" >&2
  cat "$fixture/preflight-stages" >&2
  exit 1
}
grep -q 'exec cleanup: done' "$fixture/preflight-stages" || {
  cat "$fixture/preflight-stages" >&2
  exit 1
}
printf 'SECRET-NEVER-PRINT\n' >"$project/auth.json"
printf 'SECRET-NEVER-PRINT\n' >"$project/.env"
printf 'SECRET-NEVER-PRINT\n' >"$project/app/etc/env.php"
printf 'template\n' >"$project/app/etc/env.php.template"
chmod 000 "$project/auth.json" "$project/.env" "$project/app/etc/env.php"

output=$fixture/output
"$cli" --worktree "$project" exec -- php -r \
  'echo file_get_contents("app/etc/env.php.template"); exit(file_exists("auth.json") || file_exists("app/etc/env.php") || file_exists(".env"));' \
  >"$output" 2>"$fixture/stages"
grep -qx template "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"
if grep -q 'SECRET-NEVER-PRINT' "$fixture/stages"; then exit 1; fi
printf '\n' >>"$project/composer.lock"
"$cli" --worktree "$project" exec -- php -r 'echo is_file("vendor/autoload.php") ? "new-lock\n" : "missing\n";' \
  >"$output" 2>"$fixture/stages"
grep -qx new-lock "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"
"$cli" --worktree "$project" exec -- php -r 'echo is_file("vendor/autoload.php") ? "hit\n" : "missing\n";' \
  >"$output" 2>"$fixture/stages"
grep -qx hit "$output"
grep -q 'proven-compatible cache hit' "$fixture/stages"

"$cli" --worktree "$project" exec -- php -r 'file_put_contents("isolated", "yes");' >/dev/null
test ! -e "$project/isolated"
"$cli" --worktree "$project" exec --write -- php -r 'file_put_contents("edited", "yes");' >/dev/null
test "$(cat "$project/edited")" = yes
test ! -e "$project/vendor"
test "$(stat -c %u "$project/edited")" = "$(id -u)"
set +e
"$cli" --worktree "$project" exec --write -- php -r \
  'exit(file_put_contents("vendor/forbidden", "bad") === false ? 21 : 0);' \
  >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 21
test ! -e "$project/vendor"
unlocked=$fixture/unlocked
mkdir -p "$unlocked"
printf '{"name":"fixture/unlocked","require":{},"repositories":[{"packagist.org":false}]}\n' >"$unlocked/composer.json"
set +e
"$cli" --worktree "$unlocked" exec --write -- composer install --no-interaction --no-progress \
  >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -ne 0
test ! -e "$unlocked/vendor"
# shellcheck disable=SC2016 # Literal PHP argv and shell metacharacters are the test.
"$cli" --worktree "$project" exec -- php -r 'echo $argv[1];' 'a;$(echo injected) "two words"' \
  >"$output" 2>"$fixture/stages"
# shellcheck disable=SC2016
grep -Fx 'a;$(echo injected) "two words"' "$output"
if grep -q 'injected' "$fixture/stages"; then exit 1; fi
printf 'piped-input' | "$cli" --worktree "$project" exec -- php -r 'echo stream_get_contents(STDIN);' \
  >"$output" 2>"$fixture/stages"
grep -qx piped-input "$output"
if command -v script >/dev/null 2>&1; then
  script -q -e -c "$cli --worktree $project exec -- stty -a" /dev/null \
    >"$output" 2>"$fixture/stages"
  grep -Eq 'speed [0-9]+' "$output"
fi
set +e
"$cli" --worktree "$project" exec -- php -r 'fwrite(STDERR,"native-error\n"); exit(19);' \
  >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 19
grep -q native-error "$fixture/stages"
grep -q 'exec tool: failed' "$fixture/stages"
grep -q 'exec cleanup: done' "$fixture/stages"

for layout in src packages/tool; do
  target=$fixture/${layout//\//-}
  mkdir -p "$target/$layout/app/etc"
  printf '{"name":"fixture/%s","require":{},"repositories":[{"packagist.org":false}],"scripts":{"post-install-cmd":"cp app/etc/env.php.template vendor/template-copy.txt"}}\n' \
    "${layout//\//-}" >"$target/$layout/composer.json"
  lock "$target/$layout"
  printf secret >"$target/.env"; printf secret >"$target/auth.json"
  printf secret >"$target/$layout/auth.json"
  printf secret >"$target/$layout/app/etc/env.php"
  printf template >"$target/$layout/app/etc/env.php.template"
  chmod 000 "$target/.env" "$target/auth.json" "$target/$layout/auth.json" "$target/$layout/app/etc/env.php"
  args=()
  [[ $layout == src ]] || args+=(--composer-dir "$layout")
  "$cli" --worktree "$target" exec "${args[@]}" -- php -r \
    'echo file_get_contents("vendor/template-copy.txt"); exit(file_exists("auth.json") || file_exists("app/etc/env.php") || file_exists("/project/auth.json"));' \
    >"$output" 2>"$fixture/stages"
  grep -qx template "$output"
  grep -q 'exec vendor: fresh build' "$fixture/stages"
done

path=$fixture/path
mkdir -p "$path/packages/local"
printf '{"name":"fixture/local","version":"1.0.0"}\n' >"$path/packages/local/composer.json"
printf '<?php echo "first\n";' >"$path/packages/local/entry.php"
cat >"$path/composer.json" <<'JSON'
{"name":"fixture/path","repositories":[{"type":"path","url":"packages/*","options":{"symlink":true}},{"packagist.org":false}],"require":{"fixture/local":"1.0.0"}}
JSON
lock "$path"
"$cli" --worktree "$path" exec -- php vendor/fixture/local/entry.php >"$output" 2>"$fixture/stages"
grep -qx first "$output"
printf '<?php echo "second\n";' >"$path/packages/local/entry.php"
"$cli" --worktree "$path" exec -- php vendor/fixture/local/entry.php >"$output" 2>"$fixture/stages"
grep -qx second "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"

# Change the live lock at the controlled boundary just before a cached build.
# The snapshot's old inputs must never be published under the new key.
moving=$fixture/moving
mkdir -p "$moving" "$fixture/docker-wrapper"
printf '{"name":"fixture/moving","description":"%s","require":{}}\n' \
  "${fixture##*/}" >"$moving/composer.json"
lock "$moving"
real_docker=$(command -v docker)
cat >"$fixture/docker-wrapper/docker" <<'SH'
#!/usr/bin/env bash
if [[ " $* " == *' m2t-exec-build '* ]]; then
  printf '\n' >>"$M2T_RACE_LOCK"
fi
exec "$M2T_REAL_DOCKER" "$@"
SH
chmod +x "$fixture/docker-wrapper/docker"
set +e
PATH="$fixture/docker-wrapper:$PATH" M2T_REAL_DOCKER="$real_docker" M2T_RACE_LOCK="$moving/composer.lock" \
  "$cli" --worktree "$moving" exec -- php -r 'echo "SHOULD-NOT-RUN";' \
  >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 78
test ! -s "$output"
grep -q 'Composer inputs changed during vendor preparation' "$fixture/stages"
"$cli" --worktree "$moving" exec -- php -r 'echo "updated-lock\n";' \
  >"$output" 2>"$fixture/stages"
grep -qx updated-lock "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"
"$cli" --worktree "$moving" exec -- php -r 'echo "cache-hit\n";' \
  >"$output" 2>"$fixture/stages"
grep -qx cache-hit "$output"
grep -q 'proven-compatible cache hit' "$fixture/stages" || { cat "$fixture/stages" >&2; exit 1; }

bad=$fixture/bad
mkdir -p "$bad"
printf '{"name":"fixture/bad","require":{},"repositories":[{"packagist.org":false}]}\n' \
  >"$bad/composer.json"
lock "$bad"
printf '{"name":"fixture/bad","require":{"fixture/missing":"1.0.0"},"repositories":[{"packagist.org":false}]}\n' \
  >"$bad/composer.json"
set +e
"$cli" --worktree "$bad" exec -- php -r 'echo "SHOULD-NOT-RUN";' >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 70
test ! -s "$output"
grep -q 'exec vendor: failed' "$fixture/stages"
other=$fixture/path-other
mkdir -p "$other/packages/local"
cp "$path/composer.json" "$path/composer.lock" "$other/"
cp "$path/packages/local/composer.json" "$other/packages/local/"
printf '<?php echo "other\n";' >"$other/packages/local/entry.php"
"$cli" --worktree "$other" exec -- php vendor/fixture/local/entry.php >"$output" 2>"$fixture/stages"
grep -qx other "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"
mv "$path/packages/local" "$path/packages/local-original"
ln -s /nonexistent/m2t-exec-package "$path/packages/local"
set +e
"$cli" --worktree "$path" exec -- php -r 'echo "SHOULD-NOT-RUN";' >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 70
test ! -s "$output"

race=$fixture/race
mkdir -p "$race"
printf old >"$race/input.txt"
cat >"$race/composer.json" <<'JSON'
{"name":"fixture/race","require":{},"repositories":[{"packagist.org":false}],"scripts":{"post-install-cmd":"sleep 3; cp input.txt vendor/produced.txt"}}
JSON
lock "$race"
: >"$fixture/stages"
"$cli" --worktree "$race" exec --write -- php -r 'echo "SHOULD-NOT-RUN";' \
  >"$output" 2>"$fixture/stages" &
race_pid=$!
for _ in {1..100}; do
  grep -q 'exec vendor: fresh build' "$fixture/stages" 2>/dev/null && break
  sleep 0.05
done
grep -q 'exec vendor: fresh build' "$fixture/stages"
printf changed >"$race/input.txt"
set +e
wait "$race_pid"
status=$?
set -e
test "$status" -eq 78
test ! -s "$output"
grep -q 'exec source changed during preparation' "$fixture/stages"
script=$fixture/script
mkdir -p "$script"
printf first >"$script/input.txt"
cat >"$script/composer.json" <<'JSON'
{"name":"fixture/script","require":{},"repositories":[{"packagist.org":false}],"scripts":{"post-install-cmd":"cp input.txt vendor/produced.txt"}}
JSON
lock "$script"
"$cli" --worktree "$script" exec -- cat vendor/produced.txt >"$output" 2>"$fixture/stages"
grep -qx first "$output"
printf second >"$script/input.txt"
"$cli" --worktree "$script" exec -- cat vendor/produced.txt >"$output" 2>"$fixture/stages"
grep -qx second "$output"
grep -q 'exec vendor: fresh build' "$fixture/stages"
printf '{"http-basic":{"example.invalid":{"username":"synthetic","password":"SYNTHETIC-ONLY"}}}' \
  >"$fixture/synthetic-auth.json"
M2T_COMPOSER_AUTH_FILE="$fixture/synthetic-auth.json" "$cli" --worktree "$script" exec -- \
  php -r 'echo (getenv("COMPOSER_AUTH") === false && getenv("M2T_COMPOSER_AUTH_FILE") === false && !file_exists("/var/run/docker.sock") && getenv("HOME") === "/home/exec") ? "clean\n" : "leak\n";' \
  >"$output" 2>"$fixture/stages"
grep -qx clean "$output"
if grep -q 'SYNTHETIC-ONLY\|synthetic-auth.json' "$fixture/stages"; then exit 1; fi

repo=$fixture/'linked repo'
mkdir -p "$repo"
git -C "$repo" init -q
git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.org commit --allow-empty -qm base
linked=$fixture/'linked worktree'
git -C "$repo" worktree add -qb linked "$linked" >/dev/null
printf '{"name":"fixture/git"}\n' >"$linked/composer.json"
gitdir=$(git -C "$linked" rev-parse --absolute-git-dir)
alternate="$gitdir/alternate-index"
cp "$(git -C "$linked" rev-parse --git-path index)" "$alternate"
GIT_INDEX_FILE="$alternate" git -C "$linked" add composer.json
GIT_INDEX_FILE="$alternate" "$cli" --worktree "$linked" exec --git -- git ls-files --stage composer.json >"$output" 2>"$fixture/stages"
grep -q 'composer.json' "$output"
test -z "$(git -C "$linked" diff --cached --name-only)"
set +e
GIT_INDEX_FILE="$fixture/outside-index" "$cli" --worktree "$linked" exec --git -- git status >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -eq 64
grep -q 'outside selected Git metadata' "$fixture/stages"
"$cli" --worktree "$linked" exec --git -- git status --porcelain >"$output" 2>"$fixture/stages"
grep -q '?? composer.json' "$output"
set +e
"$cli" --worktree "$linked" exec --git -- git add composer.json >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -ne 0

# The root .git directory is hidden too (linked worktrees above use a .git file).
printf '{"name":"fixture/git-root"}\n' >"$repo/composer.json"
set +e
"$cli" --worktree "$repo" exec --write -- git status >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -ne 0
mkdir -p "$repo/vendor"
printf host-only >"$repo/vendor/host-marker"
"$cli" --worktree "$repo" exec -- php -r \
  'exit(file_exists("vendor/host-marker") ? 1 : 0);' >"$output" 2>"$fixture/stages"
test "$(cat "$repo/vendor/host-marker")" = host-only
test -z "$(git -C "$linked" diff --cached --name-only)"
"$cli" --worktree "$linked" exec --write --git -- git add composer.json >/dev/null
test "$(git -C "$linked" diff --cached --name-only)" = composer.json
printf ' \n' >>"$linked/composer.json"
if ! "$cli" --worktree "$linked" exec --git -- git status --porcelain >"$output" 2>"$fixture/stages"; then
  echo 'read-only Git status failed:' >&2
  tail -n 30 "$fixture/stages" >&2
  exit 1
fi
if ! grep -q '^AM composer.json' "$output"; then
  echo 'unexpected Git status (expected staged plus unstaged):' >&2
  cat "$output" >&2
  exit 1
fi
set +e
"$cli" --worktree "$linked" exec --write -- git status >"$output" 2>"$fixture/stages"
status=$?
set -e
test "$status" -ne 0

"$cli" --worktree "$project" exec -- php -r 'fwrite(STDOUT,"before\n"); sleep(12);' \
  >"$output" 2>"$fixture/stages" &
pid=$!
for _ in {1..300}; do
  grep -q '^before$' "$output" 2>/dev/null && break
  sleep 0.05
done
grep -q '^before$' "$output"
grep -q 'exec tool: started' "$fixture/stages"
( cd "$outside"; "$cli" exec -- php -v >"$fixture/concurrent-output" 2>"$fixture/concurrent-stages" )
grep -q '^PHP ' "$fixture/concurrent-output"
grep -q 'exec cleanup: done' "$fixture/concurrent-stages"
grep -q '^before$' "$output"
kill -TERM "$pid"
set +e
wait "$pid"
status=$?
set -e
test "$status" -eq 130
grep -q 'exec cleanup: done' "$fixture/stages"

# Terminate while the first owned volume is in preparation, not only while
# the foreground tool is running. The wrapper delays only this fixture's run.
mkdir -p "$fixture/prep-wrapper"
cat >"$fixture/prep-wrapper/docker" <<'SH'
#!/usr/bin/env bash
if [[ " $* " == *' --entrypoint chown '* ]]; then sleep 3; fi
exec "$M2T_REAL_DOCKER" "$@"
SH
chmod +x "$fixture/prep-wrapper/docker"
PATH="$fixture/prep-wrapper:$PATH" M2T_REAL_DOCKER="$(command -v docker)" \
  "$cli" --worktree "$project" exec -- php -v >"$output" 2>"$fixture/stages" &
prep_pid=$!
for _ in {1..300}; do
  if grep -ql '^source' "$XDG_STATE_HOME/m2t/exec-receipts/"* 2>/dev/null; then break; fi
  sleep 0.05
done
grep -ql '^source' "$XDG_STATE_HOME/m2t/exec-receipts/"*
kill -TERM "$prep_pid"
set +e
wait "$prep_pid"
status=$?
set -e
test "$status" -eq 130
grep -q 'exec cleanup: done' "$fixture/stages"

# A separate state namespace proves recovery without touching another user's
# Docker volumes. The stopped fixture container must prevent the first sweep.
state=$(realpath -e "${XDG_STATE_HOME:-$HOME/.local/state}/m2t")
namespace=$(printf '%s' "$state" | sha256sum | cut -c1-32)
token=$(printf '%032d' 36)
volume=$(docker volume create --label m2t.kind=exec \
  --label "m2t.namespace=$namespace" --label "m2t.invocation=$token" \
  --label m2t.role=source)
[[ $volume =~ ^[a-f0-9]{64}$ ]]
mkdir -p "$state/exec-receipts"
printf '%s\t%s\nsource\t%s\t%s\n' "$token" "$namespace" "$volume" \
  "$(($(date +%s)-60))" >"$state/exec-receipts/$token"
fixture_container=$(docker create --label m2t.fixture=issue36 \
  -v "$volume:/probe:ro" "$image" true)
[[ $fixture_container =~ ^[a-f0-9]{64}$ ]]
( cd "$outside"; "$cli" exec -- php -v >"$output" 2>"$fixture/stages" )
docker volume inspect "$volume" >/dev/null
grep -q 'container reference' "$fixture/stages"
[[ $(docker inspect --format '{{index .Config.Labels "m2t.fixture"}}' "$fixture_container") == issue36 ]]
docker rm "$fixture_container" >/dev/null
mkdir -p "$fixture/probe-wrapper"
cat >"$fixture/probe-wrapper/docker" <<'SH'
#!/usr/bin/env bash
if [[ $1 == ps && " $* " == *" volume=$M2T_FIXTURE_VOLUME "* ]]; then exit 57; fi
exec "$M2T_REAL_DOCKER" "$@"
SH
chmod +x "$fixture/probe-wrapper/docker"
PATH="$fixture/probe-wrapper:$PATH" M2T_REAL_DOCKER="$(command -v docker)" \
  M2T_FIXTURE_VOLUME="$volume" "$cli" exec -- php -v \
  >"$output" 2>"$fixture/stages"
docker volume inspect "$volume" >/dev/null
grep -q 'reference query failed' "$fixture/stages"
( cd "$outside"; "$cli" exec -- php -v >"$output" 2>"$fixture/stages" )
if docker volume inspect "$volume" >/dev/null 2>&1; then exit 1; fi
grep -q "exec recovery: removed $volume" "$fixture/stages"
echo 'exec live Docker fixtures passed'
