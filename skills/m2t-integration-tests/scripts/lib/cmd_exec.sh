# shellcheck shell=bash
# One-shot PHP tooling. Deliberately independent of Magento's instance and vendor paths.

m2t_exec_docker() { timeout -k 2 8 docker "$@"; }

# Receipts are deliberately not a list of Docker names to trust: only entries
# written after an exact label inspection can ever authorize a deletion.
m2t_exec_receipt_write() {
  local tmp
  tmp=$(mktemp "$M2T_EXEC_RECEIPT.XXXXXXXX") || return 1
  chmod 600 "$tmp" || { rm -f -- "$tmp"; return 1; }
  printf '%s\t%s\n' "$M2T_EXEC_TOKEN" "$M2T_EXEC_NAMESPACE" >"$tmp" \
    || { rm -f -- "$tmp"; return 1; }
  printf '%s' "${1-${M2T_EXEC_ENTRIES:-}}" >>"$tmp" \
    || { rm -f -- "$tmp"; return 1; }
  mv -f -- "$tmp" "$M2T_EXEC_RECEIPT" || { rm -f -- "$tmp"; return 1; }
}

m2t_exec_volume_identity() {
  local actual
  actual=$(m2t_exec_docker volume inspect --format '{{index .Labels "m2t.kind"}}|{{index .Labels "m2t.namespace"}}|{{index .Labels "m2t.invocation"}}|{{index .Labels "m2t.role"}}' "$1") || return 1
  [[ $actual == "exec|$2|$3|$4" ]]
}

m2t_exec_referenced() {
  local refs
  refs=$(m2t_exec_docker ps -a --filter "volume=$1" --format '{{.ID}}') || return 2
  [[ -n $refs ]]
}

m2t_exec_safe_volume_remove() {
  local volume=$1 namespace=$2 token=$3 role=$4 refs
  m2t_exec_volume_identity "$volume" "$namespace" "$token" "$role" || {
    m2t_warn "exec cleanup: preserved $volume (identity unavailable or changed)"; return 1;
  }
  if m2t_exec_referenced "$volume"; then
    m2t_warn "exec cleanup: preserved $volume (container reference)"; return 1
  else
    refs=$?
    if ((refs != 1)); then
      m2t_warn "exec cleanup: preserved $volume (reference query failed)"; return 1
    fi
  fi
  # Recheck both properties immediately before removal, under the token lock.
  m2t_exec_volume_identity "$volume" "$namespace" "$token" "$role" || return 1
  if m2t_exec_referenced "$volume"; then return 1
  else
    refs=$?
    ((refs == 1)) || return 1
  fi
  if ! m2t_exec_docker volume rm "$volume" >/dev/null; then
    m2t_warn "exec cleanup: failed to remove $volume"; return 1
  fi
  m2t_log "exec cleanup: removed $volume"
}

m2t_exec_container_identity() {
  local actual
  actual=$(m2t_exec_docker inspect --type container --format '{{.Name}}|{{index .Config.Labels "m2t.kind"}}|{{index .Config.Labels "m2t.namespace"}}|{{index .Config.Labels "m2t.invocation"}}|{{.Id}}' "$1" 2>/dev/null) || return 1
  [[ $actual == "/$M2T_EXEC_CONTAINER_NAME|exec-tool|$M2T_EXEC_NAMESPACE|$M2T_EXEC_TOKEN|$1" ]]
}

m2t_exec_container_capture() {
  local id
  [[ -f ${M2T_EXEC_CIDFILE:-} && ! -L $M2T_EXEC_CIDFILE ]] || return 1
  id=$(cat -- "$M2T_EXEC_CIDFILE") || return 1
  [[ $id =~ ^[a-f0-9]{64}$ ]] || return 1
  m2t_exec_container_identity "$id" || return 1
  M2T_EXEC_CONTAINER_ID=$id
}

m2t_exec_container_cleanup() {
  [[ -n ${M2T_EXEC_CONTAINER_ID:-} ]] || return 0
  if ! m2t_exec_container_identity "$M2T_EXEC_CONTAINER_ID"; then
    # --rm may already have removed it; no substitute name is ever a target.
    m2t_warn 'exec cleanup: owned container absent or changed; no force removal'
    M2T_EXEC_CONTAINER_ID=
    return 1
  fi
  m2t_exec_docker rm -f "$M2T_EXEC_CONTAINER_ID" >/dev/null || {
    m2t_warn 'exec cleanup: failed to stop owned container'; return 1;
  }
  M2T_EXEC_CONTAINER_ID=
}

m2t_exec_receipt_remove_entry() {
  local role=$1 volume=$2 line kept=''
  while IFS= read -r line; do
    [[ -n $line ]] || continue
    [[ $line == "$role"$'\t'"$volume"$'\t'* ]] || kept+="$line"$'\n'
  done <<<"${M2T_EXEC_ENTRIES:-}"
  m2t_exec_receipt_write "$kept" || return 1
  M2T_EXEC_ENTRIES=$kept
}

m2t_exec_cleanup() {
  local status=0 volume role created line
  [[ ${M2T_EXEC_NATIVE_OUTPUT:-0} == 1 ]] || m2t_stage_start 'exec cleanup'
  m2t_exec_container_cleanup || status=$M2T_EX_CONFIG
  while IFS=$'\t' read -r role volume created; do
    [[ -n $volume ]] || continue
    if m2t_exec_safe_volume_remove "$volume" "$M2T_EXEC_NAMESPACE" "$M2T_EXEC_TOKEN" "$role"; then
      m2t_exec_receipt_remove_entry "$role" "$volume" || status=$M2T_EX_CONFIG
    else
      status=$M2T_EX_CONFIG
    fi
  done <<<"${M2T_EXEC_ENTRIES:-}"
  if [[ -n ${M2T_EXEC_RECEIPT:-} && -z ${M2T_EXEC_ENTRIES:-} ]]; then
    rm -f -- "$M2T_EXEC_RECEIPT" || status=$M2T_EX_CONFIG
  fi
  if [[ -n ${M2T_EXEC_LOCK_FD:-} ]]; then
    exec {M2T_EXEC_LOCK_FD}>&-
    M2T_EXEC_LOCK_FD=
  fi
  if [[ -n ${M2T_EXEC_CACHE_FD:-} ]]; then
    exec {M2T_EXEC_CACHE_FD}>&-
    M2T_EXEC_CACHE_FD=
  fi
  if [[ -n ${M2T_EXEC_CREATED_VENDOR_DIR:-} ]]; then
    if [[ -e $M2T_EXEC_CREATED_VENDOR_DIR ]]; then
      rmdir -- "$M2T_EXEC_CREATED_VENDOR_DIR" 2>/dev/null || status=$M2T_EX_CONFIG
    fi
    M2T_EXEC_CREATED_VENDOR_DIR=
  fi
  [[ ${M2T_EXEC_NATIVE_OUTPUT:-0} == 1 ]] || m2t_stage_end "$status"
  ((status == 0)) || m2t_error 'exec cleanup: one or more owned resources could not be removed'
  return "$status"
}

m2t_exec_reconcile() {
  local list volume token role created file header line fd count=0 now age refs
  # A failed enumeration is not an empty result.
  list=$(m2t_exec_docker volume ls -q --filter label=m2t.kind=exec --filter "label=m2t.namespace=$M2T_EXEC_NAMESPACE") || {
    m2t_warn 'exec recovery: Docker enumeration failed; preserving resources'; return 0;
  }
  now=$(date +%s) || return 0
  while IFS= read -r volume; do
    [[ -n $volume ]] || continue
    ((count+=1))
    if ((count > 32)); then
      m2t_warn 'exec recovery: candidate limit reached; remaining resources preserved'; break
    fi
    [[ $volume =~ ^[a-f0-9]{64}$ ]] || { m2t_warn 'exec recovery: unrecognized volume name preserved'; continue; }
    # Read labels to locate the receipt, but never let them alone grant ownership.
    token=$(m2t_exec_docker volume inspect --format '{{index .Labels "m2t.invocation"}}' "$volume") || {
      m2t_warn "exec recovery: preserved $volume (inspection failed)"; continue;
    }
    [[ $token =~ ^[a-f0-9]{32}$ ]] || { m2t_warn "exec recovery: preserved $volume (invalid token)"; continue; }
    file=$M2T_EXEC_RECEIPTS/$token
    [[ -f $file && ! -L $file ]] || { m2t_warn "exec recovery: preserved $volume (no verified receipt)"; continue; }
    exec {fd}>>"$M2T_EXEC_LOCKS/$token.lock" || continue
    if ! flock -n -x "$fd"; then
      m2t_log "exec recovery: preserved $volume (active invocation)"
      exec {fd}>&-; continue
    fi
    IFS= read -r header <"$file" || header=
    if [[ $header != "$token"$'\t'"$M2T_EXEC_NAMESPACE" ]]; then
      m2t_warn "exec recovery: preserved $volume (receipt mismatch)"
      exec {fd}>&-; continue
    fi
    role=; created=
    while IFS=$'\t' read -r line refs age; do
      if [[ $refs == "$volume" ]]; then role=$line; created=$age; break; fi
    done < <(tail -n +2 -- "$file")
    if [[ ! $role =~ ^(source|vendor|empty)$ || ! $created =~ ^[0-9]{10}$ ]] || ((now - 10#$created < 30 || now - 10#$created > 604800)); then
      m2t_warn "exec recovery: preserved $volume (unverified or outside recovery age)"
      exec {fd}>&-; continue
    fi
    if m2t_exec_safe_volume_remove "$volume" "$M2T_EXEC_NAMESPACE" "$token" "$role"; then
      # Rewrite only the exact verified row, retaining other entries on partial sweep.
      local tmp row lines rewrite_ok=1
      tmp=$(mktemp "$file.XXXXXXXX") || rewrite_ok=0
      if ((rewrite_ok)) && ! chmod 600 "$tmp"; then rewrite_ok=0; fi
      if ((rewrite_ok)); then
        while IFS= read -r row || [[ -n $row ]]; do
          if [[ $row != "$role"$'\t'"$volume"$'\t'"$created" ]]; then
            printf '%s\n' "$row" >>"$tmp" || { rewrite_ok=0; break; }
          fi
        done <"$file" || rewrite_ok=0
      fi
      if ((rewrite_ok)); then
        lines=$(wc -l <"$tmp") || rewrite_ok=0
      fi
      if ((rewrite_ok)); then
        if [[ $lines -eq 1 ]]; then
          rm -f -- "$tmp" || rewrite_ok=0
          if ((rewrite_ok)); then rm -f -- "$file" || rewrite_ok=0; fi
        else
          mv -f -- "$tmp" "$file" || rewrite_ok=0
        fi
      fi
      if ((rewrite_ok)); then
        m2t_log "exec recovery: removed $volume"
      else
        [[ -z ${tmp:-} ]] || rm -f -- "$tmp"
        m2t_warn "exec recovery: removed $volume but could not update receipt; remaining entries preserved"
      fi
    fi
    exec {fd}>&-
  done <<<"$list"
}

m2t_exec_identity_start() {
  local state
  state=$(realpath -e -- "$(m2t_state_dir)") || m2t_die "$M2T_EX_CONFIG" 'exec: state directory unavailable'
  M2T_EXEC_NAMESPACE=$(printf '%s' "$state" | sha256sum | cut -c1-32)
  M2T_EXEC_RECEIPTS=$state/exec-receipts
  M2T_EXEC_LOCKS=$state/locks
  [[ ! -L $M2T_EXEC_RECEIPTS ]] || m2t_die "$M2T_EX_CONFIG" 'exec: unsafe receipt directory'
  (umask 077; mkdir -p -- "$M2T_EXEC_RECEIPTS") || m2t_die "$M2T_EX_CONFIG" 'exec: cannot create receipt directory'
  m2t_exec_reconcile
  M2T_EXEC_TOKEN=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
  [[ $M2T_EXEC_TOKEN =~ ^[a-f0-9]{32}$ ]] || m2t_die "$M2T_EX_CONFIG" 'exec: token generation failed'
  exec {M2T_EXEC_LOCK_FD}>>"$M2T_EXEC_LOCKS/$M2T_EXEC_TOKEN.lock"
  flock -n -x "$M2T_EXEC_LOCK_FD" || m2t_die "$M2T_EX_CONFIG" 'exec: invocation lock unavailable'
  M2T_EXEC_RECEIPT=$M2T_EXEC_RECEIPTS/$M2T_EXEC_TOKEN
  [[ ! -e $M2T_EXEC_RECEIPT && ! -L $M2T_EXEC_RECEIPT ]] || m2t_die "$M2T_EX_CONFIG" 'exec: invocation receipt collision'
  M2T_EXEC_ENTRIES=
  m2t_exec_receipt_write || m2t_die "$M2T_EX_CONFIG" 'exec: cannot record invocation receipt'
  trap 'exit 130' INT TERM HUP
}

m2t_checkout_root() {
  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$1" rev-parse --show-toplevel
}

m2t_exec_project() {
  local start=$1 explicit=$2 dir git_root
  dir=$(realpath -e -- "$start") || m2t_die "$M2T_EX_USAGE" 'exec project path does not exist'
  [[ -d $dir ]] || dir=$(dirname -- "$dir")
  git_root=$(m2t_checkout_root "$dir" 2>/dev/null) || git_root=
  if [[ -n $git_root ]]; then
    M2T_EXEC_PROJECT=$(realpath -e -- "$git_root")
  elif [[ -n $explicit && -n ${M2T_WORKTREE_ARG:-} ]]; then
    M2T_EXEC_PROJECT=$dir
  else
    while :; do
      if [[ -f $dir/src/composer.json ]]; then break; fi
      if [[ -f $dir/composer.json ]]; then
        # src/composer.json identifies the parent project, not src as project.
        if [[ $(basename -- "$dir") == src && -f $(dirname -- "$dir")/src/composer.json ]]; then
          dir=$(dirname -- "$dir")
        fi
        break
      fi
      [[ $dir != / ]] || m2t_die "$M2T_EX_USAGE" 'exec: no Composer project found; use --worktree and --composer-dir'
      dir=$(dirname -- "$dir")
    done
    M2T_EXEC_PROJECT=$dir
  fi
  m2t_exec_composer_dir "$explicit"
}

m2t_exec_composer_dir() {
  local explicit=$1 optional=${2:-0} dir matches
  if [[ -n $explicit ]]; then
    [[ $explicit != /* ]] || m2t_die "$M2T_EX_USAGE" '--composer-dir must be relative to the project'
    dir=$(realpath -e -- "$M2T_EXEC_PROJECT/$explicit") || m2t_die "$M2T_EX_USAGE" '--composer-dir does not exist'
    [[ $dir == "$M2T_EXEC_PROJECT" || $dir == "$M2T_EXEC_PROJECT/"* ]] \
      || m2t_die "$M2T_EX_USAGE" '--composer-dir escapes the project'
    [[ -f $dir/composer.json ]] || m2t_die "$M2T_EX_USAGE" '--composer-dir needs composer.json'
  elif [[ -f $M2T_EXEC_PROJECT/composer.json ]]; then
    dir=$M2T_EXEC_PROJECT
  elif [[ -f $M2T_EXEC_PROJECT/src/composer.json ]]; then
    dir=$M2T_EXEC_PROJECT/src
  else
    # Avoid silently picking one of several packages in a monorepo.
    matches=$(find "$M2T_EXEC_PROJECT" -mindepth 2 -maxdepth 4 -name composer.json -not -path '*/vendor/*' -print -quit)
    [[ -z $matches ]] || m2t_die "$M2T_EX_USAGE" 'exec: ambiguous Composer directory; specify --composer-dir'
    if [[ $optional == 1 ]]; then return 0; fi
    m2t_die "$M2T_EX_USAGE" 'exec: no composer.json at project root or src; specify --composer-dir'
  fi
  M2T_EXEC_DIR=${dir#"$M2T_EXEC_PROJECT"}
  M2T_EXEC_DIR=${M2T_EXEC_DIR#/}
  [[ ! -L $dir/vendor ]] || m2t_die "$M2T_EX_USAGE" 'exec: Composer vendor symlink is unsafe'
}

m2t_exec_vendor_class() {
  # A conservative textual classifier: unexpected/malformed JSON goes to fresh Composer
  # install, where Composer itself validates the manifest. No reuse with scripts/plugins/path.
  # Escaped JSON keys/values (including Unicode-escaped "scripts" or "path")
  # cannot safely be classified by a text scan: build fresh instead.
  local dir=${1:-$M2T_EXEC_PROJECT}/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}
  if grep -Fq "\\" "${dir}composer.json" "${dir}composer.lock" \
      || grep -Eiq '"(repositories|path|scripts|allow-plugins|composer-plugin|autoload|extra|config)"|"type"[[:space:]]*:[[:space:]]*"composer-plugin"' \
      "${dir}composer.json" "${dir}composer.lock"; then
    printf fresh
  else
    printf cached
  fi
}

m2t_exec_cache_key() {
  local stamp=${1:-$(m2t_exec_manifest_stamp)}
  printf '%s\0%s\0%s' "$M2T_RUNNER_IMAGE_ID" "$M2T_EXEC_DIR" "$stamp" \
    | sha256sum | cut -c1-16
}

m2t_exec_manifest_stamp() {
  local dir="$M2T_EXEC_PROJECT/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}"
  sha256sum <"${dir}composer.json" \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot read Composer manifest'
  if [[ -f ${dir}composer.lock ]]; then
    sha256sum <"${dir}composer.lock" \
      || m2t_die "$M2T_EX_CONFIG" 'exec: cannot read Composer lock'
  else
    printf 'no-lock\n'
  fi
}

m2t_exec_snapshot_stamp() {
  docker run --rm --network none -v "$1:/project:ro" --entrypoint bash \
    "$M2T_RUNNER_IMAGE" -c '
      set -e
      dir=/project/${1:+$1/}
      sha256sum <"${dir}composer.json"
      if [[ -f ${dir}composer.lock ]]; then
        sha256sum <"${dir}composer.lock"
      else
        printf "no-lock\n"
      fi' _ "$M2T_EXEC_DIR"
}

m2t_exec_snapshot_class() {
  # Classify exactly the bytes in the copied volume, not a moving host path.
  docker run --rm --network none -v "$1:/project:ro" --entrypoint bash \
    "$M2T_RUNNER_IMAGE" -c "$(declare -f m2t_exec_vendor_class)
      M2T_EXEC_PROJECT=/project
      M2T_EXEC_DIR=\$1
      m2t_exec_vendor_class" _ "$M2T_EXEC_DIR"
}

m2t_exec_volume() {
  local role=$1 candidate created started docker_created docker_seconds entry
  started=$(date +%s) || m2t_die "$M2T_EX_CONFIG" 'exec: cannot timestamp volume creation'
  candidate=$(m2t_exec_docker volume create --label m2t.kind=exec \
    --label "m2t.namespace=$M2T_EXEC_NAMESPACE" --label "m2t.invocation=$M2T_EXEC_TOKEN" \
    --label "m2t.role=$role") || m2t_die "$M2T_EX_CONFIG" 'exec: cannot create disposable volume'
  if [[ ! $candidate =~ ^[a-f0-9]{64}$ ]] || ! m2t_exec_volume_identity "$candidate" "$M2T_EXEC_NAMESPACE" "$M2T_EXEC_TOKEN" "$role"; then
    m2t_die "$M2T_EX_CONFIG" 'exec: unverified volume creation; preserved for diagnosis'
  fi
  docker_created=$(m2t_exec_docker volume inspect --format '{{.CreatedAt}}' "$candidate") || \
    m2t_die "$M2T_EX_CONFIG" 'exec: cannot verify volume creation time'
  docker_seconds=$(date -d "$docker_created" +%s) || \
    m2t_die "$M2T_EX_CONFIG" 'exec: invalid volume creation time'
  # Docker create may return an existing name. Even matching labels are not
  # sufficient if it predates this operation (Docker reports seconds only).
  if [[ ! $started =~ ^[0-9]{10}$ || ! $docker_seconds =~ ^[0-9]{10}$ ]] || ((10#$docker_seconds < 10#$started)); then
    m2t_die "$M2T_EX_CONFIG" 'exec: volume predates creation; preserved for diagnosis'
  fi
  created=$(date +%s) || m2t_die "$M2T_EX_CONFIG" 'exec: cannot timestamp volume'
  entry="$role"$'\t'"$candidate"$'\t'"$created"$'\n'
  # A failed receipt replacement must not make EXIT cleanup adopt this volume.
  m2t_exec_receipt_write "$M2T_EXEC_ENTRIES$entry" || m2t_die "$M2T_EX_CONFIG" 'exec: cannot record verified volume'
  M2T_EXEC_ENTRIES+="$entry"
  M2T_EXEC_VOLUME=$candidate
}

m2t_exec_git_mounts() {
  local gitdir common layout=${1:-exec}
  [[ $(m2t_checkout_root "$M2T_EXEC_PROJECT" 2>/dev/null) == "$M2T_EXEC_PROJECT" ]] \
    || m2t_die "$M2T_EX_USAGE" '--git requires the selected project to be a Git top-level'
  gitdir=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$M2T_EXEC_PROJECT" rev-parse --absolute-git-dir) \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot resolve Git directory'
  common=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$M2T_EXEC_PROJECT" rev-parse --path-format=absolute --git-common-dir) \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot resolve Git common directory'
  gitdir=$(realpath -e -- "$gitdir")
  common=$(realpath -e -- "$common")
  M2T_EXEC_GIT_DIR=$gitdir
  M2T_EXEC_COMMON_DIR=$common
  M2T_EXEC_CONTAINER_GIT_DIR=/m2t/gitdir
  M2T_EXEC_CONTAINER_COMMON_DIR=/m2t/common
  local access=readonly
  [[ $M2T_EXEC_WRITE == 0 ]] || access=bind-propagation=rprivate
  if [[ $gitdir == "$common" ]]; then
    M2T_EXEC_CONTAINER_COMMON_DIR=$M2T_EXEC_CONTAINER_GIT_DIR
    M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$gitdir,dst=$M2T_EXEC_CONTAINER_GIT_DIR,$access")
  elif [[ $layout == git && $gitdir == "$common/"* ]]; then
    # Keep worktrees/<name> under the common Git directory. Git uses this
    # layout to identify the current worktree when updating its symbolic HEAD.
    M2T_EXEC_CONTAINER_COMMON_DIR=/m2t/repository/.git
    M2T_EXEC_CONTAINER_GIT_DIR=$M2T_EXEC_CONTAINER_COMMON_DIR/${gitdir#"$common/"}
    M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$common,dst=$M2T_EXEC_CONTAINER_COMMON_DIR,$access")
  else
    M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$gitdir,dst=$M2T_EXEC_CONTAINER_GIT_DIR,$access"
      --mount "type=bind,src=$common,dst=$M2T_EXEC_CONTAINER_COMMON_DIR,$access")
  fi
  M2T_EXEC_ENV+=(-e "GIT_DIR=$M2T_EXEC_CONTAINER_GIT_DIR"
    -e "GIT_COMMON_DIR=$M2T_EXEC_CONTAINER_COMMON_DIR" -e GIT_WORK_TREE=/project)
  if [[ -v GIT_INDEX_FILE ]]; then
    local index=$GIT_INDEX_FILE parent mapped
    [[ $index == /* && $index != */ && $index != *'/../'* && $index != *'/./'* ]] \
      || m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE must be an absolute path inside selected Git metadata'
    parent=$(realpath -e -- "$(dirname -- "$index")") \
      || m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE parent does not exist'
    [[ $parent/$(basename -- "$index") == "$index" && ! -L $index ]] \
      || m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE symlink or noncanonical path is unsafe'
    [[ ! -e $index || -f $index ]] \
      || m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE must be a regular file'
    if [[ $index == "$gitdir/"* ]]; then
      mapped=$M2T_EXEC_CONTAINER_GIT_DIR/${index#"$gitdir/"}
    elif [[ $index == "$common/"* ]]; then
      mapped=$M2T_EXEC_CONTAINER_COMMON_DIR/${index#"$common/"}
    else
      m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE outside selected Git metadata'
    fi
    M2T_EXEC_ENV+=(-e "GIT_INDEX_FILE=$mapped")
  fi
}

m2t_exec_php_version() {
  local uid gid status=0 tool_pid
  docker version --format '{{.Server.Version}}' >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Docker daemon unavailable'
  m2t_exec_identity_start
  m2t_log 'exec preflight: runner-only php -v; project, source copy, vendor and coverage skipped'
  m2t_stage_start 'exec image'
  m2t_ensure_runner_image
  m2t_log "exec image: $M2T_RUNNER_IMAGE_ID"
  m2t_stage_end
  uid=$(id -u); gid=$(id -g)
  M2T_EXEC_CONTAINER_NAME=m2t-exec-$M2T_EXEC_TOKEN
  M2T_EXEC_CIDFILE=$M2T_TMP/exec.cid
  [[ ! -e $M2T_EXEC_CIDFILE ]] || m2t_die "$M2T_EX_CONFIG" 'exec: cidfile already exists'
  local -a interactive=(-i)
  [[ ${M2T_OUTPUT_INTERACTIVE:-0} == 1 ]] && interactive+=(-t)
  m2t_stage_start 'exec tool'
  docker run --rm --cidfile "$M2T_EXEC_CIDFILE" --name "$M2T_EXEC_CONTAINER_NAME" \
    --label m2t.kind=exec-tool --label "m2t.namespace=$M2T_EXEC_NAMESPACE" \
    --label "m2t.invocation=$M2T_EXEC_TOKEN" --network none \
    -u "$uid:$gid" "${interactive[@]}" \
    --tmpfs "/home/exec:rw,uid=$uid,gid=$gid,mode=700" \
    -e HOME=/home/exec -w /home/exec \
    "$M2T_RUNNER_IMAGE" php -v <&0 &
  tool_pid=$!
  wait "$tool_pid" || status=$?
  if ((status >= 125 && status <= 127)); then
    m2t_warn "exec Docker/process start failed or tool returned reserved status $status; inspect Docker's preceding diagnostic"
  fi
  m2t_stage_end "$status"
  if ! m2t_exec_container_capture && ((status != 0)); then
    m2t_warn 'exec tool: cidfile absent or unverified; no container force removal'
  fi
  m2t_exec_cleanup || { ((status != 0)) || status=$M2T_EX_CONFIG; }
  trap - INT TERM HUP
  return "$status"
}

# Default noninteractive tools run in the persistent, authority-free workspace.
# Explicit authority/TTY keeps the invocation-scoped helper below.
m2t_exec_persistent() {
  local stamp=$1 status=0 source_volume uid gid
  shift
  uid=$(id -u); gid=$(id -g)
  M2T_VENDOR_VOLUME=''
  if [[ $stamp != *$'\n'no-lock ]]; then
    m2t_stage_start 'exec vendor'
    m2t_ensure_dependencies "$M2T_EXEC_PROJECT" "${M2T_EXEC_DIR:-.}" tool '' || return "$?"
    m2t_stage_end
  fi
  m2t_stage_start 'exec PHP environment'
  m2t_php_prepare "$M2T_EXEC_PROJECT" tool "${M2T_EXEC_DIR:-.}" "$uid" "$gid" || return "$?"
  m2t_php_clear || return "$?"
  source_volume=$M2T_PHP_VOLUME
  m2t_stage_end
  m2t_stage_start 'exec source copy'
  docker run --rm --network none -u "$uid:$gid" \
    -e "M2T_EXEC_COMPOSER_DIR=$M2T_EXEC_DIR" \
    -v "$M2T_EXEC_PROJECT:/source:ro" -v "$source_volume:/project" \
    "$M2T_RUNNER_IMAGE_ID" m2t-exec-copy || return "$M2T_EX_CONFIG"
  [[ $(m2t_exec_snapshot_stamp "$source_volume") == "$stamp" ]] || return "$M2T_EX_CONFIG"
  docker run --rm --network none -u "$uid:$gid" \
    -e "M2T_EXEC_COMPOSER_DIR=$M2T_EXEC_DIR" \
    -v "$M2T_EXEC_PROJECT:/source:ro" -v "$source_volume:/project:ro" \
    "$M2T_RUNNER_IMAGE_ID" m2t-exec-recheck || return "$M2T_EX_CONFIG"
  if [[ -n $M2T_VENDOR_VOLUME ]]; then
    # The persistent runtime mounts vendor at its natural Composer location;
    # a symlink to /m2t/vendor breaks project-relative Composer autoload paths.
    python3 -I "$M2T_HOME/lib/dependency_store.py" verify \
      --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
      --root "$M2T_EXEC_PROJECT" --directory "${M2T_EXEC_DIR:-.}" \
      --image "$M2T_RUNNER_IMAGE_ID" --scope tool --expected-key "$M2T_VENDOR_KEY" >/dev/null || return "$?"
  else
    # No host vendor was copied; keep the familiar empty path for lockless tools.
    docker exec -u "$uid:$gid" "$M2T_PHP_CONTAINER" mkdir -p \
      "/project/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}vendor" || return "$M2T_EX_CONFIG"
  fi
  m2t_stage_end
  m2t_stage_start 'exec tool'
  m2t_php_command "/project${M2T_EXEC_DIR:+/$M2T_EXEC_DIR}" "$@" || status=$?
  m2t_stage_end "$status"
  m2t_stage_start 'exec cleanup'
  local cleanup_status=0
  m2t_php_finish || cleanup_status=$?
  m2t_stage_end "$cleanup_status"
  ((status != 0 || cleanup_status == 0)) || status=$cleanup_status
  m2t_exec_cleanup || { ((status != 0)) || status=$M2T_EX_CONFIG; }
  return "$status"
}

# Optional delayed-cleanup attribution. The invocation lock and the scope
# lock are held here; only Docker writes the exclusive, durable CID.
m2t_exec_attribution() {
  local role=$1 file=$M2T_OUTPUT_DIR/helper daemon digest
  if [[ $role == exec-tool ]]; then
    daemon=$(m2t_exec_docker info --format '{{.ID}}') || return 1
    digest=$(python3 -IB -c 'import json,sys; print(json.load(sys.stdin)["digest"])' <<<"$M2T_ENVIRONMENT") || return 1
    [[ $daemon =~ ^[a-zA-Z0-9:-]+$ && $digest =~ ^[a-f0-9]{64}$ && $M2T_RUNNER_IMAGE_ID =~ ^sha256:[a-f0-9]{64}$ ]] || return 1
    set -- "$role" "$M2T_OUTPUT_ID" "$digest" "$M2T_EXEC_NAMESPACE" "$daemon" "$M2T_EXEC_TOKEN" "$M2T_RUNNER_IMAGE_ID"
  fi
  (umask 077; printf '%s\n' "$@" >"$file.tmp" && mv -T -- "$file.tmp" "$file")
}

m2t_cmd_exec() {
  local composer_dir='' composer_dir_given=0 arg status=0 uid gid source_volume vendor_volume='' mode manifest_stamp snapshot_stamp
  M2T_EXEC_WRITE=0; M2T_EXEC_GIT=0; M2T_EXEC_COVERAGE=0; M2T_EXEC_ENTRIES=; M2T_EXEC_CONTAINER_ID=
  M2T_EXEC_CREATED_VENDOR_DIR=; M2T_EXEC_CACHE_FD=
  while (($#)); do
    arg=$1; shift
    case $arg in
      --composer-dir)
        (($#)) || m2t_die "$M2T_EX_USAGE" '--composer-dir needs a value'
        composer_dir_given=1
        composer_dir=$1; shift ;;
      --composer-dir=*)
        composer_dir_given=1
        composer_dir=${arg#*=}
        [[ -n $composer_dir ]] || m2t_die "$M2T_EX_USAGE" '--composer-dir needs a value' ;;
      --write) M2T_EXEC_WRITE=1 ;;
      --git) M2T_EXEC_GIT=1 ;;
      --require-coverage-driver) M2T_EXEC_COVERAGE=1 ;;
      --) break ;;
      *) m2t_die "$M2T_EX_USAGE" "exec: unknown option (use -- before the program)" ;;
    esac
  done
  (($#)) && [[ -n $1 ]] || m2t_die "$M2T_EX_USAGE" 'exec requires -- <program> [args...]'
  [[ -z $composer_dir || $composer_dir != -* ]] || m2t_die "$M2T_EX_USAGE" '--composer-dir needs a directory'
  local -a command=("$@")
  m2t_output_begin exec || m2t_die "$M2T_EX_CONFIG" 'execution log unavailable; command not started'
  if (($# == 2)) && [[ $1 == php && $2 == -v && ${M2T_WORKTREE_GIVEN:-0} == 0 \
    && $composer_dir_given == 0 && $M2T_EXEC_WRITE == 0 && $M2T_EXEC_GIT == 0 \
    && $M2T_EXEC_COVERAGE == 0 ]]; then
    m2t_exec_attribution preflight || :
    m2t_exec_php_version
    return $?
  fi
  m2t_stage_start 'exec project'
  m2t_exec_project "${M2T_WORKTREE_ARG:-$PWD}" "$composer_dir"
  m2t_output_associate "$M2T_EXEC_PROJECT"
  if [[ $M2T_EXEC_WRITE == 1 ]]; then
    local nested_git
    nested_git=$(find "$M2T_EXEC_PROJECT" -mindepth 2 -name vendor -prune -o -name .git -print -quit) \
      || m2t_die "$M2T_EX_CONFIG" 'exec: cannot inspect nested Git metadata'
    [[ -z $nested_git ]] || m2t_die "$M2T_EX_USAGE" \
      'exec: nested Git metadata cannot be safely masked on a writable project mount'
  fi
  m2t_log "exec project: $M2T_EXEC_PROJECT (Composer: ${M2T_EXEC_DIR:-.})"
  m2t_stage_end
  manifest_stamp=$(m2t_exec_manifest_stamp)
  docker version --format '{{.Server.Version}}' >/dev/null 2>&1 \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Docker daemon unavailable'
  m2t_exec_identity_start
  # Keep bounded orphan recovery before auth, but never prepare a new image or
  # disposable source for a locked project whose fixed credential is invalid.
  if [[ $manifest_stamp != *$'\n'no-lock ]]; then m2t_vendor_preflight; fi
  m2t_stage_start 'exec image'
  m2t_ensure_runner_image
  m2t_log "exec image: $M2T_RUNNER_IMAGE_ID"
  m2t_stage_end
  if [[ $M2T_EXEC_COVERAGE == 1 ]]; then
    m2t_stage_start 'exec coverage driver'
    docker run --rm --network none --entrypoint php "$M2T_RUNNER_IMAGE" -r '
      $xdebug = extension_loaded("xdebug") && function_exists("xdebug_info")
        && in_array("coverage", xdebug_info("mode"), true);
      $pcov = extension_loaded("pcov") && (bool) ini_get("pcov.enabled");
      exit($xdebug || $pcov ? 0 : 1);
    ' || m2t_die "$M2T_EX_CONFIG" \
      'exec coverage driver: no enabled Xdebug coverage mode or PCOV; supply M2T_RUNNER_IMAGE with a functional coverage driver (do not disable the consumer gate)'
    m2t_stage_end
  fi
  m2t_lock_environment tool "$M2T_EXEC_PROJECT" '' 0 "${M2T_EXEC_DIR:-.}" || return "$?"
  if [[ $M2T_EXEC_WRITE == 0 && $M2T_EXEC_GIT == 0 && ${M2T_OUTPUT_INTERACTIVE:-0} == 0 ]]; then
    m2t_exec_attribution persistent || :
    m2t_exec_persistent "$manifest_stamp" "${command[@]}"
    return "$?"
  fi
  uid=$(id -u); gid=$(id -g)
  m2t_stage_start 'exec source copy'
  m2t_exec_volume source
  source_volume=$M2T_EXEC_VOLUME
  # Only the disposable volume is chmodded; the original checkout is never chowned.
  docker run --rm --network none -v "$source_volume:/project" --entrypoint chown \
    -u root "$M2T_RUNNER_IMAGE" "$uid:$gid" /project >/dev/null \
    || m2t_die "$M2T_EX_CONFIG" 'exec source volume initialization failed'
  docker run --rm --network none -u "$uid:$gid" \
    -e "M2T_EXEC_COMPOSER_DIR=$M2T_EXEC_DIR" \
    -v "$M2T_EXEC_PROJECT:/source:ro" -v "$source_volume:/project" \
    "$M2T_RUNNER_IMAGE" m2t-exec-copy \
    || m2t_die "$M2T_EX_CONFIG" 'exec source copy failed'
  # Git-aware tools that inspect .git directly (including GrumPHP) need a
  # container-valid pointer. Only the disposable snapshot receives this link.
  if [[ $M2T_EXEC_GIT == 1 && $M2T_EXEC_WRITE == 0 ]]; then
    docker run --rm --network none -u "$uid:$gid" -v "$source_volume:/project" \
      --entrypoint ln "$M2T_RUNNER_IMAGE" -s /m2t/gitdir /project/.git \
      || m2t_die "$M2T_EX_CONFIG" 'exec: cannot expose Git pointer in disposable copy'
  fi
  # The builder runs as the image's unprivileged m2t user; widen only the
  # disposable sanitized copy, never any file in the caller's checkout.
  docker run --rm --network none -u root -v "$source_volume:/project" \
    --entrypoint chmod "$M2T_RUNNER_IMAGE" -R a+rX /project >/dev/null \
    || m2t_die "$M2T_EX_CONFIG" 'exec source copy permission setup failed'
  snapshot_stamp=$(m2t_exec_snapshot_stamp "$source_volume") \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot inspect copied Composer inputs'
  [[ $snapshot_stamp == "$manifest_stamp" ]] \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Composer inputs changed during source copy'
  [[ $(m2t_exec_manifest_stamp) == "$manifest_stamp" ]] \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Composer inputs changed during source copy'
  m2t_stage_end
  if [[ $snapshot_stamp != *$'\n'no-lock ]]; then
    m2t_stage_start 'exec vendor'
    m2t_ensure_dependencies "$M2T_EXEC_PROJECT" "${M2T_EXEC_DIR:-.}" tool '' || return "$?"
    vendor_volume=$M2T_VENDOR_VOLUME
    m2t_stage_end
  else
    m2t_log 'exec vendor: no lock; host vendor will be masked'
  fi
  [[ $(m2t_exec_manifest_stamp) == "$snapshot_stamp" ]] \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Composer inputs changed during vendor preparation'
  # Authority-specific mounts belong only to the disposable helper. Retain a
  # separate authority-free PHP generation for later default tool invocations.
  M2T_VENDOR_VOLUME=$vendor_volume
  m2t_php_prepare "$M2T_EXEC_PROJECT" tool "${M2T_EXEC_DIR:-.}" "$uid" "$gid" || return "$?"
  # For a live bind, reject changes during preparation instead of running with stale vendor.
  if [[ $M2T_EXEC_WRITE == 1 ]]; then
    m2t_stage_start 'exec source recheck'
    docker run --rm --network none -u "$uid:$gid" \
      -e "M2T_EXEC_COMPOSER_DIR=$M2T_EXEC_DIR" \
      -v "$M2T_EXEC_PROJECT:/source:ro" -v "$source_volume:/project:ro" \
      "$M2T_RUNNER_IMAGE" m2t-exec-recheck \
      || m2t_die "$M2T_EX_CONFIG" 'exec source changed during preparation'
    m2t_stage_end
  fi
  local -a M2T_EXEC_MOUNTS=() M2T_EXEC_ENV=()
  if [[ $M2T_EXEC_WRITE == 1 ]]; then
    M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$M2T_EXEC_PROJECT,dst=/project")
    m2t_log 'exec access: writable project'
  else
    M2T_EXEC_MOUNTS+=(-v "$source_volume:/project")
    m2t_log 'exec access: disposable copy'
  fi
  if [[ $M2T_EXEC_GIT == 1 ]]; then
    m2t_exec_git_mounts
    m2t_log "exec Git: enabled ($([[ $M2T_EXEC_WRITE == 1 ]] && printf writable || printf read-only))"
  else
    m2t_log 'exec Git: disabled'
    if [[ $M2T_EXEC_WRITE == 1 && -e $M2T_EXEC_PROJECT/.git ]]; then
      if [[ -d $M2T_EXEC_PROJECT/.git ]]; then
        M2T_EXEC_MOUNTS+=(--tmpfs "/project/.git:rw,uid=$uid,gid=$gid,mode=700")
      else
        M2T_EXEC_MOUNTS+=(-v /dev/null:/project/.git:ro)
      fi
    fi
    M2T_EXEC_ENV+=(-e GIT_CONFIG_NOSYSTEM=1 -e GIT_CONFIG_GLOBAL=/dev/null)
  fi
  local vendor_path="$M2T_EXEC_PROJECT/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}vendor"
  if [[ -z $vendor_volume ]]; then
    m2t_exec_volume empty
    vendor_volume=$M2T_EXEC_VOLUME
  fi
  if [[ -n $vendor_volume ]]; then
    if [[ $M2T_EXEC_WRITE == 1 && ! -e $vendor_path ]]; then
      M2T_EXEC_CREATED_VENDOR_DIR=$vendor_path
    fi
    M2T_EXEC_MOUNTS+=(-v "$vendor_volume:/project/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}vendor:ro")
  fi
  M2T_EXEC_CONTAINER_NAME=m2t-exec-$M2T_EXEC_TOKEN
  M2T_EXEC_CIDFILE=$M2T_TMP/exec.cid
  if m2t_exec_attribution exec-tool 2>/dev/null; then
    M2T_EXEC_CIDFILE=$M2T_OUTPUT_DIR/helper.cid
  fi
  # Docker itself writes the exclusive cidfile; a stale file is never reused.
  [[ ! -e $M2T_EXEC_CIDFILE ]] || m2t_die "$M2T_EX_CONFIG" 'exec: cidfile already exists'
  local -a interactive=(-i)
  [[ ${M2T_OUTPUT_INTERACTIVE:-0} == 1 ]] && interactive+=(-t)
  m2t_stage_start 'exec tool'
  (umask 077; exec docker run --rm --cidfile "$M2T_EXEC_CIDFILE" --name "$M2T_EXEC_CONTAINER_NAME" \
    --label m2t.kind=exec-tool --label "m2t.namespace=$M2T_EXEC_NAMESPACE" \
    --label "m2t.invocation=$M2T_EXEC_TOKEN" --network none \
    -u "$uid:$gid" "${interactive[@]}" \
    --tmpfs "/home/exec:rw,uid=$uid,gid=$gid,mode=700" \
    -e HOME=/home/exec -e COMPOSER_HOME=/home/exec -e COMPOSER_CACHE_DIR=/home/exec/cache \
    "${M2T_EXEC_ENV[@]}" "${M2T_EXEC_MOUNTS[@]}" \
    -w "/project${M2T_EXEC_DIR:+/$M2T_EXEC_DIR}" \
    "$M2T_RUNNER_IMAGE" "${command[@]}") <&0 &
  local tool_pid=$!
  wait "$tool_pid" || status=$?
  if ((status >= 125 && status <= 127)); then
    m2t_warn "exec Docker/process start failed or tool returned reserved status $status; inspect Docker's preceding diagnostic"
  fi
  m2t_stage_end "$status"
  # If Docker --rm already succeeded, inspection fails closed. The cidfile is
  # captured during EXIT too, in case a signal interrupted the foreground run.
  if ! m2t_exec_container_capture && ((status != 0)); then
    m2t_warn 'exec tool: cidfile absent or unverified; no container force removal'
  fi
  m2t_exec_cleanup || { ((status != 0)) || status=$M2T_EX_CONFIG; }
  trap - INT TERM HUP
  return "$status"
}
