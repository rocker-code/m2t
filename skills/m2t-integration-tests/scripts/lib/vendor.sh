# shellcheck shell=bash
# Shared vendor cache (design.md Decision 8): one read-only volume per key, built once.

readonly M2T_VENDOR_MARKER=.m2t-complete
readonly M2T_COMPOSER_CACHE_VOLUME=m2t-composer-cache

# V2 identity is separate from the legacy key/marker/volume namespace. Command
# adoption follows once publication and local-package materialization are ready.
# m2t_dependency_revision <project root> <Composer directory> <refresh generation>
m2t_dependency_revision() {
  local root=$1 directory=$2 generation=${3:-0} identity worktree_id
  identity=$(m2t_environment identity tool "$root" '' "$directory") || return "$?"
  worktree_id=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["worktree_id"])' <<<"$identity")
  python3 "$M2T_HOME/lib/dependency_revision.py" --root "$root" \
    --directory "$directory" --image "$M2T_RUNNER_IMAGE_ID" \
    --worktree-id "$worktree_id" --generation "$generation"
}

m2t_dependency_volume() {
  [[ $1 =~ ^[a-f0-9]{64}$ ]] || return "$M2T_EX_CONFIG"
  printf 'm2t-vendor-v2-%s\n' "$1"
}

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
  python3 -I "$M2T_HOME/lib/composer_credentials.py" "$mode" || status=$?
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
m2t_ensure_legacy_vendor() {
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

# All command types use the same installed-state API. Scope admission is already
# held by the caller; this shared use descriptor remains open through execution.
m2t_ensure_dependencies() {
  local root=$1 directory=$2 scope=$3 job=${4:-} git_composer_home=${5:-} description result key use_lock
  [[ -n $git_composer_home ]] || m2t_vendor_preflight
  [[ -f $root/$directory/composer.lock ]] \
    || m2t_die "$M2T_EX_VENDOR" 'selected Composer lock is missing; installed dependencies cannot be prepared'
  description="$M2T_TMP/dependency-identity.json"
  result="$M2T_TMP/dependency-ready.json"
  local arguments=(--state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t"
    --root "$root" --directory "$directory" --image "$M2T_RUNNER_IMAGE_ID" --scope "$scope" --job "$job")
  if [[ -n $git_composer_home ]]; then
    arguments+=(--git-composer-home "$git_composer_home")
  fi
  (umask 077; python3 -I "$M2T_HOME/lib/dependency_store.py" identity "${arguments[@]}" >"$description") || return "$?"
  IFS=$'\t' read -r key use_lock < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["digest"]+"\t"+d["use_lock"])' <"$description"
  )
  [[ $key =~ ^[a-f0-9]{64}$ && -f $use_lock && ! -L $use_lock ]] || return "$M2T_EX_CONFIG"
  exec {M2T_VENDOR_LOCK_FD}>>"$use_lock"
  flock -s "$M2T_VENDOR_LOCK_FD"
  (umask 077; python3 -I "$M2T_HOME/lib/dependency_store.py" prepare "${arguments[@]}" \
    --expected-key "$key" >"$result") || return "$?"
  IFS=$'\t' read -r M2T_VENDOR_KEY M2T_VENDOR_VOLUME M2T_VENDOR_CACHE_HIT < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["digest"]+"\t"+d["volume"]+"\t"+("1" if d["cache_hit"] else "0"))' <"$result"
  )
  export M2T_VENDOR_KEY M2T_VENDOR_VOLUME
  m2t_log "dependencies: $([[ $M2T_VENDOR_CACHE_HIT == 1 ]] && printf reused || printf prepared) installed revision $M2T_VENDOR_KEY"
}

m2t_ensure_vendor() {
  local scope=${M2T_SCOPE:-integration} job=''
  [[ $scope != graphql && $scope != e2e ]] || job=${M2T_SANDBOX_ID:-}
  m2t_ensure_dependencies "$1" "$M2T_MAGENTO_ROOT" "$scope" "$job"
}

m2t_dependency_observed_identity() {
  local value
  value=$(python3 -I "$M2T_HOME/lib/dependency_store.py" verify \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --root "$M2T_WORKTREE" --directory "$M2T_MAGENTO_ROOT" --image "$M2T_RUNNER_IMAGE_ID" \
    --scope integration --expected-key "$M2T_VENDOR_KEY") || return "$?"
  printf '%s' "$value" | sha256sum | cut -d' ' -f1
}
