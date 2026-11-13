# shellcheck shell=bash
# Shared vendor cache (design.md Decision 8): one read-only volume per key, built once.

readonly M2T_VENDOR_MARKER=.m2t-complete
readonly M2T_COMPOSER_CACHE_VOLUME=m2t-composer-cache

# m2t_vendor_key <worktree> <runner image id>
m2t_vendor_key() {
  local worktree=$1 image_id=$2 json lock
  json=$(sha256sum <"$worktree/src/composer.json" | cut -d' ' -f1)
  lock=$(sha256sum <"$worktree/src/composer.lock" | cut -d' ' -f1)
  printf '%s%s%s' "$json" "$lock" "$image_id" | sha256sum | cut -c1-16
}

m2t_vendor_volume() { printf 'm2t-vendor-%s\n' "$1"; }

# m2t_vendor_complete <volume>: the volume exists and its marker was written. A Docker failure
# is an error, never "incomplete": a builder would otherwise empty a volume that is in use.
m2t_vendor_complete() {
  local status=0
  docker volume inspect "$1" >/dev/null 2>&1 || return 1
  docker run --rm --network none -v "$1:/v:ro" --entrypoint test "$M2T_RUNNER_IMAGE" \
    -f "/v/$M2T_VENDOR_MARKER" || status=$?
  case $status in
    0) return 0 ;;
    1) return 1 ;;
    *) m2t_die "$M2T_EX_VENDOR" "cannot inspect vendor cache volume $1 (docker exit $status)" ;;
  esac
}

# Validate at each vendor-dependent entry point, including cache hits. Only the
# ephemeral builder requests the contents. The fixed path is resolved by Python
# from the executor's HOME; neither path nor contents are passed as arguments.
m2t_vendor_auth() {
  local mode=${1:-check} status=0
  command -v python3 >/dev/null 2>&1 || m2t_die "$M2T_EX_VENDOR" \
    'Composer credentials: install host Python 3 before vendor-dependent commands.'
  # -I excludes the untrusted worktree (and PYTHONPATH) from module imports.
  python3 -I - "$mode" <<'PY' || status=$?
import json
import os
import stat
import sys

home = os.environ.get('HOME', '')
if not home or not os.path.isabs(home):
    sys.exit(2)
path = os.path.join(home, '.composer', 'auth.json')
try:
    info = os.stat(path)
except FileNotFoundError:
    sys.exit(2)
except OSError:
    sys.exit(3)
if not stat.S_ISREG(info.st_mode) or not info.st_mode & 0o444:
    sys.exit(3)
try:
    with open(path, 'r', encoding='utf-8') as auth_file:
        contents = auth_file.read()
except (OSError, UnicodeError):
    sys.exit(3)
try:
    document = json.loads(contents)
except (ValueError, UnicodeError):
    sys.exit(4)
if not isinstance(document, dict):
    sys.exit(4)
if sys.argv[1] == 'read':
    sys.stdout.write(contents)
PY
  case $status in
    0) return 0 ;;
    2) m2t_die "$M2T_EX_VENDOR" 'Composer credentials: configure $HOME/.composer/auth.json (missing or HOME unavailable).' ;;
    3) m2t_die "$M2T_EX_VENDOR" 'Composer credentials: $HOME/.composer/auth.json must be a readable regular file.' ;;
    *) m2t_die "$M2T_EX_VENDOR" 'Composer credentials: $HOME/.composer/auth.json must contain a valid JSON object.' ;;
  esac
}

m2t_vendor_preflight() { m2t_vendor_auth check; }
m2t_vendor_credentials() { m2t_vendor_auth read; }

# m2t_vendor_build <worktree> <key> <volume>: caller holds the exclusive vendor lock.
m2t_vendor_build() {
  local worktree=$1 key=$2 volume=$3 auth status=0
  auth=$(m2t_vendor_credentials) || exit
  m2t_log "building vendor cache $key (composer install; this takes a few minutes)"
  # A builder still running under this name lost its CLI: we hold the lock, so stop it.
  docker rm -f "m2t-vendor-build-$key" >/dev/null 2>&1 || true
  docker volume create --label m2t.kind=vendor --label "m2t.vendor-key=$key" "$volume" >/dev/null
  docker volume create --label m2t.kind=composer-cache "$M2T_COMPOSER_CACHE_VOLUME" >/dev/null
  # The credentials reach only this container, by variable name: never on a command line.
  COMPOSER_AUTH=$auth docker run --rm --name "m2t-vendor-build-$key" \
    --label m2t.kind=vendor-build --label "m2t.vendor-key=$key" \
    -e COMPOSER_AUTH \
    -v "$worktree:/src:ro" \
    -v "$volume:/m2t/vendor-out" \
    -v "$M2T_COMPOSER_CACHE_VOLUME:/home/m2t/.composer/cache" \
    "$M2T_RUNNER_IMAGE" m2t-vendor-build || status=$?
  case $status in
    0) m2t_log "vendor cache $key is ready" ;;
    "$M2T_EX_PLATFORM") exit "$M2T_EX_PLATFORM" ;;
    *) m2t_die "$M2T_EX_VENDOR" "vendor cache build failed (exit $status); see the output above" ;;
  esac
}

# m2t_ensure_vendor <worktree>: sets M2T_VENDOR_KEY and M2T_VENDOR_VOLUME, building the entry
# if needed. Two locks per key, so that a long run never blocks a build or another run:
# - locks/vendor-<key>.build.lock: exclusive, held only while building;
# - locks/vendor-<key>.lock: shared for as long as this process uses the entry
#   (M2T_VENDOR_LOCK_FD), so that gc, which needs it exclusively, cannot prune it mid-run.
m2t_ensure_vendor() {
  local worktree=$1 locks build_fd
  M2T_VENDOR_CACHE_HIT=1
  [[ -f $worktree/src/composer.lock ]] \
    || m2t_die "$M2T_EX_VENDOR" "$worktree/src/composer.lock is missing; the vendor cache is built from the lock file"
  M2T_VENDOR_KEY=$(m2t_vendor_key "$worktree" "$M2T_RUNNER_IMAGE_ID")
  M2T_VENDOR_VOLUME=$(m2t_vendor_volume "$M2T_VENDOR_KEY")
  export M2T_VENDOR_KEY M2T_VENDOR_VOLUME
  locks="$(m2t_state_dir)/locks"
  exec {M2T_VENDOR_LOCK_FD}>>"$locks/vendor-$M2T_VENDOR_KEY.lock"
  while :; do
    if m2t_vendor_complete "$M2T_VENDOR_VOLUME"; then
      # gc holds this exclusively only while it prunes; recheck afterwards.
      flock -s "$M2T_VENDOR_LOCK_FD"
      m2t_vendor_complete "$M2T_VENDOR_VOLUME" && return 0
      flock -u "$M2T_VENDOR_LOCK_FD"
      continue
    fi
    exec {build_fd}>>"$locks/vendor-$M2T_VENDOR_KEY.build.lock"
    if ! flock -n -x "$build_fd"; then
      m2t_log "waiting for vendor cache $M2T_VENDOR_KEY: another process is building it"
      flock -x "$build_fd"
    fi
    # Whoever got the build lock second finds the finished entry here.
    if ! m2t_vendor_complete "$M2T_VENDOR_VOLUME"; then
      m2t_vendor_build "$worktree" "$M2T_VENDOR_KEY" "$M2T_VENDOR_VOLUME"
      M2T_VENDOR_CACHE_HIT=0
    fi
    exec {build_fd}>&-
  done
}
