# shellcheck shell=bash
# One-shot PHP tooling. Deliberately independent of Magento's instance and vendor paths.

m2t_exec_cleanup() {
  local status=0 volume
  m2t_stage_start 'exec cleanup'
  if [[ -n ${M2T_EXEC_CONTAINER:-} ]]; then
    docker rm -f "$M2T_EXEC_CONTAINER" >/dev/null 2>&1 || true
    M2T_EXEC_CONTAINER=
  fi
  for volume in ${M2T_EXEC_VOLUMES:-}; do
    docker volume rm "$volume" >/dev/null || status=$M2T_EX_CONFIG
  done
  M2T_EXEC_VOLUMES=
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
  m2t_stage_end "$status"
  ((status == 0)) || m2t_error 'exec cleanup: could not remove an invocation volume'
  return "$status"
}

m2t_exec_project() {
  local start=$1 explicit=$2 dir git_root matches
  dir=$(realpath -e -- "$start") || m2t_die "$M2T_EX_USAGE" 'exec project path does not exist'
  [[ -d $dir ]] || dir=$(dirname -- "$dir")
  git_root=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || git_root=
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
  docker volume create --label m2t.kind=exec "$1" >/dev/null \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot create disposable volume'
  M2T_EXEC_VOLUMES="${M2T_EXEC_VOLUMES:+$M2T_EXEC_VOLUMES }$1"
}

m2t_exec_git_mounts() {
  local gitdir common
  [[ $(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$M2T_EXEC_PROJECT" rev-parse --show-toplevel 2>/dev/null) == "$M2T_EXEC_PROJECT" ]] \
    || m2t_die "$M2T_EX_USAGE" '--git requires the selected project to be a Git top-level'
  gitdir=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$M2T_EXEC_PROJECT" rev-parse --absolute-git-dir) \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot resolve Git directory'
  common=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$M2T_EXEC_PROJECT" rev-parse --path-format=absolute --git-common-dir) \
    || m2t_die "$M2T_EX_CONFIG" 'exec: cannot resolve Git common directory'
  gitdir=$(realpath -e -- "$gitdir")
  common=$(realpath -e -- "$common")
  local access=readonly
  [[ $M2T_EXEC_WRITE == 0 ]] || access=bind-propagation=rprivate
  M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$gitdir,dst=/m2t/gitdir,$access")
  if [[ $gitdir == "$common" ]]; then
    M2T_EXEC_ENV+=(-e GIT_COMMON_DIR=/m2t/gitdir)
  else
    M2T_EXEC_MOUNTS+=(--mount "type=bind,src=$common,dst=/m2t/common,$access")
    M2T_EXEC_ENV+=(-e GIT_COMMON_DIR=/m2t/common)
  fi
  M2T_EXEC_ENV+=(-e GIT_DIR=/m2t/gitdir -e GIT_WORK_TREE=/project)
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
      mapped=/m2t/gitdir/${index#"$gitdir/"}
    elif [[ $index == "$common/"* ]]; then
      mapped=/m2t/common/${index#"$common/"}
    else
      m2t_die "$M2T_EX_USAGE" 'exec: GIT_INDEX_FILE outside selected Git metadata'
    fi
    M2T_EXEC_ENV+=(-e "GIT_INDEX_FILE=$mapped")
  fi
}

m2t_cmd_exec() {
  local composer_dir='' arg status=0 uid gid token source_volume vendor_volume='' mode manifest_stamp snapshot_stamp
  M2T_EXEC_WRITE=0; M2T_EXEC_GIT=0; M2T_EXEC_COVERAGE=0; M2T_EXEC_VOLUMES=; M2T_EXEC_CONTAINER=
  M2T_EXEC_CREATED_VENDOR_DIR=; M2T_EXEC_CACHE_FD=
  while (($#)); do
    arg=$1; shift
    case $arg in
      --composer-dir)
        (($#)) || m2t_die "$M2T_EX_USAGE" '--composer-dir needs a value'
        composer_dir=$1; shift ;;
      --composer-dir=*)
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
  m2t_stage_start 'exec project'
  m2t_exec_project "${M2T_WORKTREE_ARG:-$PWD}" "$composer_dir"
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
  uid=$(id -u); gid=$(id -g)
  token=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')
  source_volume=m2t-exec-source-$token
  m2t_stage_start 'exec source copy'
  m2t_exec_volume "$source_volume"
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
    mode=$(m2t_exec_snapshot_class "$source_volume") \
      || m2t_die "$M2T_EX_CONFIG" 'exec: cannot classify copied Composer inputs'
    if [[ $mode == cached ]]; then
      local key lockfile build_fd
      key=$(m2t_exec_cache_key "$snapshot_stamp")
      vendor_volume=m2t-exec-vendor-$key
      lockfile="$(m2t_state_dir)/locks/exec-vendor-$key.lock"
      exec {build_fd}>>"$lockfile"
      flock -x "$build_fd"
    else
      vendor_volume=m2t-exec-vendor-$token
      m2t_exec_volume "$vendor_volume"
    fi
    if [[ $mode == cached ]] && m2t_vendor_complete "$vendor_volume"; then
      m2t_log 'exec vendor: proven-compatible cache hit'
    else
      m2t_log 'exec vendor: fresh build'
      if [[ $mode == cached ]]; then
        docker volume create --label m2t.kind=exec-vendor "$vendor_volume" >/dev/null \
          || m2t_die "$M2T_EX_VENDOR" 'exec vendor volume creation failed'
      fi
      local -a build_env=(-e "M2T_EXEC_COMPOSER_DIR=$M2T_EXEC_DIR" -e HOME=/home/exec
        -e COMPOSER_HOME=/home/exec -e COMPOSER_CACHE_DIR=/home/exec/cache)
      if [[ $mode == cached ]]; then build_env+=(-e M2T_EXEC_CACHE_BUILD=1); fi
      if [[ -n ${COMPOSER_AUTH:-} ]]; then build_env+=(-e COMPOSER_AUTH)
      elif [[ -n ${M2T_COMPOSER_AUTH_FILE:-} ]]; then
        [[ -r $M2T_COMPOSER_AUTH_FILE ]] || m2t_die "$M2T_EX_VENDOR" 'exec Composer auth file unreadable'
        build_env+=(-e COMPOSER_AUTH)
        export COMPOSER_AUTH
        COMPOSER_AUTH=$(cat -- "$M2T_COMPOSER_AUTH_FILE")
      fi
      docker run --rm -u m2t \
        --tmpfs /build:rw,uid=10001,gid=10001,mode=700 --tmpfs /home/exec:rw,uid=10001,gid=10001,mode=700 \
        "${build_env[@]}" -v "$source_volume:/project:ro" \
        -v "$vendor_volume:/m2t/vendor-out" "$M2T_RUNNER_IMAGE" m2t-exec-build \
        || m2t_die "$M2T_EX_VENDOR" 'exec vendor preparation failed'
      if [[ $mode == cached ]]; then
        [[ $(m2t_exec_manifest_stamp) == "$snapshot_stamp" ]] \
          || m2t_die "$M2T_EX_CONFIG" 'exec: Composer inputs changed during vendor preparation'
        docker run --rm --network none -v "$vendor_volume:/m2t/vendor-out" \
          --entrypoint touch "$M2T_RUNNER_IMAGE" /m2t/vendor-out/.m2t-complete \
          || m2t_die "$M2T_EX_VENDOR" 'exec vendor cache publication failed'
        m2t_vendor_complete "$vendor_volume" \
          || m2t_die "$M2T_EX_VENDOR" 'exec vendor cache incomplete'
      fi
    fi
    if [[ $mode == cached ]]; then
      # Downgrade the build lock; gc needs it exclusively while removing a
      # cache. Keep this shared lock through the tool and cleanup.
      flock -s "$build_fd"
      M2T_EXEC_CACHE_FD=$build_fd
    fi
    m2t_stage_end
  else
    m2t_log 'exec vendor: no lock; host vendor will be masked'
  fi
  [[ $(m2t_exec_manifest_stamp) == "$snapshot_stamp" ]] \
    || m2t_die "$M2T_EX_CONFIG" 'exec: Composer inputs changed during vendor preparation'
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
    local empty=m2t-exec-empty-$token
    m2t_exec_volume "$empty"
    vendor_volume=$empty
  fi
  if [[ -n $vendor_volume ]]; then
    if [[ $M2T_EXEC_WRITE == 1 && ! -e $vendor_path ]]; then
      M2T_EXEC_CREATED_VENDOR_DIR=$vendor_path
    fi
    M2T_EXEC_MOUNTS+=(-v "$vendor_volume:/project/${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}vendor:ro")
  fi
  M2T_EXEC_CONTAINER=m2t-exec-$token
  local -a interactive=(-i)
  [[ -t 0 && -t 1 ]] && interactive+=(-t)
  trap 'exit 130' INT TERM
  m2t_stage_start 'exec tool'
  docker run --rm --name "$M2T_EXEC_CONTAINER" --network none \
    -u "$uid:$gid" "${interactive[@]}" \
    --tmpfs "/home/exec:rw,uid=$uid,gid=$gid,mode=700" \
    -e HOME=/home/exec -e COMPOSER_HOME=/home/exec -e COMPOSER_CACHE_DIR=/home/exec/cache \
    "${M2T_EXEC_ENV[@]}" "${M2T_EXEC_MOUNTS[@]}" \
    -w "/project${M2T_EXEC_DIR:+/$M2T_EXEC_DIR}" \
    "$M2T_RUNNER_IMAGE" "${command[@]}" || status=$?
  if ((status >= 125 && status <= 127)); then
    m2t_warn "exec Docker/process start failed or tool returned reserved status $status; inspect Docker's preceding diagnostic"
  fi
  m2t_stage_end "$status"
  M2T_EXEC_CONTAINER=
  m2t_exec_cleanup || { ((status != 0)) || status=$M2T_EX_CONFIG; }
  trap - INT TERM
  return "$status"
}
