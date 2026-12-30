# shellcheck shell=bash
# Private runtime generations; never invocation cleanup targets.
m2t_php_prepare() {
  local root=$1 scope=$2 directory=$3 uid=$4 gid=$5 result
  result=$(python3 -I "$M2T_HOME/lib/php_runtime.py" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --root "$root" \
    --scope "$scope" --directory "$directory" --image "$M2T_RUNNER_IMAGE_ID" \
    --vendor "${M2T_VENDOR_VOLUME:-}" --uid "$uid" --gid "$gid") || return "$?"
  IFS=$'\t' read -r M2T_PHP_CONTAINER M2T_PHP_VOLUME M2T_PHP_INVOCATION < <(
    python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["container"]+"\t"+d["volume"]+"\t"+d["invocation"])' <<<"$result"
  )
  M2T_PHP_UID=$uid M2T_PHP_GID=$gid M2T_PHP_SCOPE=$scope M2T_PHP_DIRECTORY=$directory
  # Cleanup uses the runtime mountpoint, while generation identity uses the host directory.
  if [[ $scope == unit ]]; then M2T_PHP_DIRECTORY=src; fi
  M2T_PHP_ACTIVE=1
  # A held workspace lock is not proof a detached Docker exec died. Reconcile
  # the exact previous token before clearing or copying a single source file.
  m2t_php_reconcile || return "$?"
  m2t_log "PHP environment reused/prepared: $M2T_PHP_CONTAINER ($scope)"
}

m2t_php_process() {
  timeout -k 1 8 docker exec -u "$M2T_PHP_UID:$M2T_PHP_GID" \
    "$M2T_PHP_CONTAINER" m2t-php-process "$1" "$2"
}

m2t_php_reconcile() {
  local token references reference
  references=$(timeout -k 1 8 docker ps -a --no-trunc --filter "volume=$M2T_PHP_VOLUME" \
    --format '{{.ID}}') || return "$M2T_EX_BUSY"
  while IFS= read -r reference; do
    [[ -z $reference || $reference == "$M2T_PHP_CONTAINER" ]] || {
      m2t_error 'PHP workspace has an external helper/reference; preserve and reconcile it'
      return "$M2T_EX_BUSY"
    }
  done <<<"$references"
  token=$(python3 -I - "$M2T_PHP_INVOCATION" "$M2T_PHP_CONTAINER" "$M2T_HOME/lib" <<'PY'
import json, pathlib, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[3])
from database_provision import read_private
p = pathlib.Path(sys.argv[1])
if p.exists() or p.is_symlink():
    value = json.loads(read_private(p))
    assert value["container"] == sys.argv[2]
    print(value["token"])
else:
    print("0" * 32)
PY
  ) || return "$M2T_EX_BUSY"
  [[ $token =~ ^[a-f0-9]{32}$ ]] || return "$M2T_EX_BUSY"
  if ! m2t_php_process stop "$token"; then
    m2t_error 'PHP workspace busy/unverifiable; persistent runtime preserved'
    return "$M2T_EX_BUSY"
  fi
  rm -f -- "$M2T_PHP_INVOCATION" || return "$M2T_EX_CONFIG"
}

m2t_php_begin() {
  M2T_PHP_TOKEN=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
  [[ $M2T_PHP_TOKEN =~ ^[a-f0-9]{32}$ ]] || return "$M2T_EX_CONFIG"
  python3 -I - "$M2T_PHP_INVOCATION" "$M2T_PHP_CONTAINER" "$M2T_PHP_TOKEN" "$M2T_HOME/lib" <<'PY'
import pathlib, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[4])
from database_provision import atomic_json
atomic_json(pathlib.Path(sys.argv[1]), {"version": 2, "container": sys.argv[2], "token": sys.argv[3]})
PY
}

m2t_php_command() {
  local workdir=$1 status=0 pid
  local -a runtime_env=()
  shift
  if [[ $1 == m2t-verify-suite ]]; then
    runtime_env=(-e M2T_SUITE_RUNTIME)
  fi
  m2t_php_begin || return "$M2T_EX_CONFIG"
  trap 'exit 130' INT TERM HUP
  docker exec -i -u "$M2T_PHP_UID:$M2T_PHP_GID" \
    "${runtime_env[@]}" \
    -e "M2T_INVOCATION_TOKEN=$M2T_PHP_TOKEN" \
    -e HOME=/home/exec -e COMPOSER_HOME=/home/exec -e COMPOSER_CACHE_DIR=/home/exec/cache \
    -e GIT_CONFIG_NOSYSTEM=1 -e GIT_CONFIG_GLOBAL=/dev/null \
    -w "$workdir" "$M2T_PHP_CONTAINER" "$@" <&0 &
  pid=$!
  wait "$pid" || status=$?
  # Descendants may outlive the direct program, even after exit zero.
  m2t_php_reconcile || { ((status != 0)) || status=$M2T_EX_BUSY; }
  trap - INT TERM HUP
  return "$status"
}

m2t_php_clear() {
  # Reset only owned invocation scratch, never the read-only vendor volume.
  # No host bind is present. Unknown detached liveness blocks this operation.
  m2t_php_reconcile || return "$?"
  docker exec -u "$M2T_PHP_UID:$M2T_PHP_GID" "$M2T_PHP_CONTAINER" bash -c \
    'find /home/exec /tmp -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +' || return "$M2T_EX_CONFIG"
  docker run --rm --network none --user root \
    -v "$M2T_PHP_VOLUME:/workspace" --entrypoint bash "$M2T_RUNNER_IMAGE_ID" -c '
      set -e
      if [[ -z $4 ]]; then
        find /workspace -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
        chown "$1:$2" /workspace
        exit 0
      fi
      # Keep the vendor mountpoint AND its ancestors stable in the running
      # namespace. Never traverse/delete installed vendor; this helper mounts
      # only the workspace, not the dependency volume.
      directory=${3#./}
      [[ $directory != . ]] || directory=
      vendor=${directory:+$directory/}vendor
      mkdir -p /tmp/m2t-empty
      filters=()
      parent=$directory
      while [[ -n $parent ]]; do
        filters+=("--filter=P /$parent/")
        [[ $parent == */* ]] || break
        parent=${parent%/*}
      done
      rsync -a --delete "${filters[@]}" --exclude="/$vendor" /tmp/m2t-empty/ /workspace/
      mkdir -p "/workspace/$vendor"
      parent="/workspace${directory:+/$directory}"
      while [[ $parent == /workspace/* ]]; do
        chown "$1:$2" "$parent"
        parent=${parent%/*}
      done
      chown "$1:$2" /workspace
    ' _ "$M2T_PHP_UID" "$M2T_PHP_GID" "$M2T_PHP_DIRECTORY" "${M2T_VENDOR_VOLUME:-}"
}

m2t_php_finish() {
  [[ ${M2T_PHP_ACTIVE:-0} == 1 ]] || return 0
  m2t_php_clear || return "$?"
  M2T_PHP_ACTIVE=0
}
