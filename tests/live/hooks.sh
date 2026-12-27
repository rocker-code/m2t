#!/usr/bin/env bash
# Real GrumPHP in disposable Git/Composer checkouts only; never touch a consumer.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
fixture=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-hooks-live.XXXXXXXX")
cleanup() {
  local status=$?
  if ((status != 0)); then
    [[ ! -f $fixture/stages ]] || tail -n 90 "$fixture/stages" >&2
    [[ ! -f $fixture/output ]] || tail -n 30 "$fixture/output" >&2
    echo "Hook fixture retained for diagnosis: $fixture" >&2
    return
  fi
  chmod -R u+rwX "$fixture" 2>/dev/null || true
  rm -rf -- "$fixture"
}
trap cleanup EXIT
export HOME="$fixture/home" XDG_STATE_HOME="$fixture/state"
mkdir -p "$HOME/.composer"
printf '{}\n' >"$HOME/.composer/auth.json"
image=${M2T_RUNNER_IMAGE:-m2t-runner:dev}
export M2T_RUNNER_IMAGE=$image
repo="$fixture/repo with spaces"
linked="$fixture/linked checkout with spaces"
mkdir -p "$repo" "$fixture/bin"
git -C "$repo" init -q
git -C "$repo" config user.name 'Fixture Identity'
git -C "$repo" config user.email fixture@example.invalid
cat >"$repo/composer.json" <<'JSON'
{"name":"fixture/generic-quality","require":{"phpro/grumphp":"^2.0"},"config":{"allow-plugins":{"phpro/grumphp":false}}}
JSON
cat >"$repo/grumphp.yml" <<'YAML'
grumphp:
    tasks:
        jsonlint: ~
YAML
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$repo:/project" -w /project "$image" composer update --no-install --no-plugins --no-interaction --no-progress --no-audit
git -C "$repo" add composer.json composer.lock grumphp.yml
git -C "$repo" commit -qm base
git -C "$repo" worktree add -qb linked "$linked" >/dev/null
cli=$root/bin/m2t
"$cli" --worktree "$linked" hooks install --shared
real_docker=$(command -v docker)
cat >"$fixture/bin/docker" <<'SH'
#!/usr/bin/env bash
if [[ " $* " == *' --name m2t-exec-'* ]]; then
  index=${GIT_INDEX_FILE:-$(git rev-parse --git-path index)}
  printf '%s\n' "$index" >>"$M2T_HOOK_INDEX_PATHS"
  if [[ -f $index ]]; then
    sha256sum "$index" | cut -d' ' -f1 >>"$M2T_HOOK_INDEX_BEFORE"
  fi
  "$M2T_REAL_DOCKER" "$@"
  status=$?
  if [[ -f $index ]]; then
    sha256sum "$index" | cut -d' ' -f1 >>"$M2T_HOOK_INDEX_AFTER"
  fi
  exit "$status"
fi
exec "$M2T_REAL_DOCKER" "$@"
SH
chmod +x "$fixture/bin/docker"
export M2T_REAL_DOCKER=$real_docker
export M2T_HOOK_INDEX_BEFORE="$fixture/index-before" M2T_HOOK_INDEX_AFTER="$fixture/index-after"
export M2T_HOOK_INDEX_PATHS="$fixture/index-paths"
printf '{"ok":true}\n' >"$linked/example.json"
git -C "$linked" add example.json
printf '{"ok":false}\n' >"$linked/example.json"
output="$fixture/output" stages="$fixture/stages"
execution_log() {
  local log
  log=$(sed -n 's/^M2T: .* | log //p' "$stages")
  [[ $log == "$XDG_STATE_HOME"/m2t/executions/exec-*/output.log && -f $log ]] || return 1
  printf '%s\n' "$log"
}
# GrumPHP selects staged filenames but jsonlint reads the working-tree content.
# Distinct valid staged and unstaged bytes must not be auto-staged or corrected.
PATH="$fixture/bin:$PATH" git -C "$linked" commit -m 'valid staged' >"$output" 2>"$stages" &
commit_pid=$!
early_seen=0
for _ in {1..200}; do
  if grep -q 'exec source copy: started' "$XDG_STATE_HOME"/m2t/executions/exec-*/output.log 2>/dev/null \
      && kill -0 "$commit_pid" 2>/dev/null; then
    early_seen=1
    break
  fi
  sleep 0.05
done
wait "$commit_pid"
test "$early_seen" -eq 1
grep -q 'm2t hook: checking' "$stages"
grep -q 'exec tool: started' "$(execution_log)"
test "$(git -C "$linked" log -1 --format=%an)" = 'Fixture Identity'
test "$(git -C "$linked" log -1 --format=%ae)" = fixture@example.invalid
test "$(cat "$linked/example.json")" = '{"ok":false}'
"$cli" --worktree "$linked" exec --git -- vendor/bin/grumphp run >"$output" 2>"$stages"
grep -q 'exec tool: done' "$(execution_log)"
printf '{broken\n' >"$linked/example.json"
git -C "$linked" add example.json
printf '{also-broken\n' >"$linked/example.json"
before_commit=$(git -C "$linked" rev-parse HEAD)
set +e
PATH="$fixture/bin:$PATH" git -C "$linked" commit -m 'invalid staged' >"$output" 2>"$stages"
status=$?
set -e
test "$status" -ne 0
test "$(git -C "$linked" rev-parse HEAD)" = "$before_commit"
grep -q 'exec tool: failed' "$(execution_log)"
test "$(cat "$linked/example.json")" = '{also-broken'
test "$(git -C "$linked" show :example.json)" = '{broken'
test "$(wc -l <"$M2T_HOOK_INDEX_BEFORE")" -eq 2
cmp "$M2T_HOOK_INDEX_BEFORE" "$M2T_HOOK_INDEX_AFTER"
# Git's explicit alternate index must be the one seen inside the container;
# the ordinary checkout index is not rewritten by that commit.
gitdir=$(git -C "$linked" rev-parse --absolute-git-dir)
alternate="$gitdir/issue26-alternate-index"
cp "$(git -C "$linked" rev-parse --git-path index)" "$alternate"
printf '{"ok":"alternate"}\n' >"$linked/example.json"
GIT_INDEX_FILE="$alternate" git -C "$linked" add example.json
default_index_before=$(sha256sum "$(git -C "$linked" rev-parse --git-path index)" | cut -d' ' -f1)
PATH="$fixture/bin:$PATH" GIT_INDEX_FILE="$alternate" git -C "$linked" commit -m 'alternate index' >"$output" 2>"$stages"
test "$(sha256sum "$(git -C "$linked" rev-parse --git-path index)" | cut -d' ' -f1)" = "$default_index_before"
test "$(git -C "$linked" log -1 --format=%an)" = 'Fixture Identity'
test "$(wc -l <"$M2T_HOOK_INDEX_BEFORE")" -eq 3
cmp "$M2T_HOOK_INDEX_BEFORE" "$M2T_HOOK_INDEX_AFTER"
printf '{"ok":"commit-all"}\n' >"$linked/example.json"
PATH="$fixture/bin:$PATH" git -C "$linked" commit -am 'commit all with temporary index' >"$output" 2>"$stages"
test "$(wc -l <"$M2T_HOOK_INDEX_BEFORE")" -eq 4
cmp "$M2T_HOOK_INDEX_BEFORE" "$M2T_HOOK_INDEX_AFTER"
grep -q 'issue26-alternate-index' "$M2T_HOOK_INDEX_PATHS"
test "$(git -C "$linked" log -1 --format=%an)" = 'Fixture Identity'
# The stock image does not claim coverage. Check the opt-in failure occurs before tool.
"$cli" --worktree "$linked" hooks uninstall --shared
"$cli" --worktree "$linked" hooks install --shared --require-coverage-driver
set +e
PATH="$fixture/bin:$PATH" git -C "$linked" commit -m 'coverage absent' >"$output" 2>"$stages"
status=$?
set -e
test "$status" -ne 0
grep -q 'no enabled Xdebug coverage mode or PCOV' "$(execution_log)"
if grep -q 'exec tool: started' "$(execution_log)"; then exit 1; fi
"$cli" --worktree "$linked" hooks uninstall --shared
cat >"$fixture/Dockerfile" <<'DOCKER'
ARG RUNNER_IMAGE
FROM php:8.4-cli-bookworm AS coverage
COPY --from=mlocati/php-extension-installer:2 /usr/bin/install-php-extensions /usr/local/bin/
RUN IPE_PROCESSOR_COUNT=2 install-php-extensions pcov \
    && cp "$(php-config --extension-dir)/pcov.so" /pcov.so \
    && printf 'extension=/usr/local/lib/php/pcov.so\npcov.enabled=1\n' > /pcov.ini
FROM ${RUNNER_IMAGE}
COPY --from=coverage /pcov.so /usr/local/lib/php/pcov.so
COPY --from=coverage /pcov.ini /usr/local/etc/php/conf.d/zz-pcov-fixture.ini
DOCKER
capable_image=m2t-issue26-pcov-$(od -An -N5 -tx1 /dev/urandom | tr -d ' \n'):dev
docker build -q --build-arg RUNNER_IMAGE="$image" -t "$capable_image" - <"$fixture/Dockerfile" >/dev/null
M2T_RUNNER_IMAGE=$capable_image "$cli" --worktree "$linked" exec --require-coverage-driver -- \
  php -r 'exit(extension_loaded("pcov") && ini_get("pcov.enabled") ? 0 : 1);' >"$output" 2>"$stages"
grep -q 'exec coverage driver: done' "$(execution_log)"
M2T_RUNNER_IMAGE=$capable_image "$cli" --worktree "$linked" hooks install --shared --require-coverage-driver
printf '{"ok":"coverage"}\n' >"$linked/example.json"
git -C "$linked" add example.json
PATH="$fixture/bin:$PATH" M2T_RUNNER_IMAGE=$capable_image git -C "$linked" commit -m 'coverage-capable gate' >"$output" 2>"$stages"
grep -q 'exec tool: done' "$(execution_log)"
M2T_RUNNER_IMAGE=$capable_image "$cli" --worktree "$linked" hooks uninstall --shared
"$cli" --worktree "$linked" hooks install --shared --write
printf '{"ok":"writable"}\n' >"$linked/example.json"
git -C "$linked" add example.json
PATH="$fixture/bin:$PATH" git -C "$linked" commit -m 'explicit writable policy' >"$output" 2>"$stages"
grep -q 'exec Git: enabled (writable)' "$(execution_log)"
test ! -e "$linked/vendor"
"$cli" --worktree "$linked" hooks uninstall --shared
# Both image generations persist until the private fixture's tool environment is removed.
"$cli" --worktree "$linked" down --yes
docker image rm "$capable_image" >/dev/null
echo 'hooks live GrumPHP fixture passed'
