# shellcheck shell=bash
# Native Git on the selected checkout, using the invocation-owned exec helper.

m2t_git_host_config() {
  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR \
    git -C "$M2T_EXEC_PROJECT" config "$@"
}

m2t_git_hook_options() {
  local configured resolved target status=0
  configured=$(m2t_git_host_config --path --get core.hooksPath) || status=$?
  case $status in
    0) ;;
    1) return 0 ;; # Git's default hooks directory is already mounted.
    *) m2t_die "$M2T_EX_CONFIG" 'git: cannot read core.hooksPath' ;;
  esac
  [[ -n $configured ]] || m2t_die "$M2T_EX_CONFIG" 'git: core.hooksPath is empty'
  [[ $configured == /* ]] || configured=$M2T_EXEC_PROJECT/$configured
  resolved=$(realpath -e -- "$configured" 2>/dev/null) || resolved=
  [[ -d $resolved && -r $resolved && -x $resolved ]] \
    || m2t_die "$M2T_EX_CONFIG" "git: core.hooksPath is inaccessible: $configured"
  if [[ $resolved == "$M2T_EXEC_GIT_DIR" || $resolved == "$M2T_EXEC_GIT_DIR/"* ]]; then
    target=$M2T_EXEC_CONTAINER_GIT_DIR${resolved#"$M2T_EXEC_GIT_DIR"}
  elif [[ $resolved == "$M2T_EXEC_COMMON_DIR" || $resolved == "$M2T_EXEC_COMMON_DIR/"* ]]; then
    target=$M2T_EXEC_CONTAINER_COMMON_DIR${resolved#"$M2T_EXEC_COMMON_DIR"}
  elif [[ $resolved == "$M2T_EXEC_PROJECT" || $resolved == "$M2T_EXEC_PROJECT/"* ]]; then
    target=/project${resolved#"$M2T_EXEC_PROJECT"}
  else
    m2t_die "$M2T_EX_CONFIG" "git: core.hooksPath is outside the checkout or its Git metadata: $configured"
  fi
  git_options+=(-c "core.hooksPath=$target")
}

m2t_git_commit_options() {
  local field value
  for field in user.name user.email user.useConfigOnly author.name author.email \
    committer.name committer.email commit.gpgSign user.signingKey gpg.format \
    gpg.program gpg.openpgp.program gpg.x509.program gpg.ssh.program; do
    if value=$(m2t_git_host_config --get "$field"); then
      git_options+=(-c "$field=$value")
    fi
  done
  for field in GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_AUTHOR_DATE \
    GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL GIT_COMMITTER_DATE; do
    if [[ -v $field ]]; then M2T_EXEC_ENV+=(-e "$field=${!field}"); fi
  done
}

m2t_git_prepare_vendor() {
  local composer_dir=$1 composer_home=$2 vendor_path
  # A plain Git checkout may still have hooks that use PHP without dependencies.
  local M2T_EXEC_DIR
  m2t_exec_composer_dir "$composer_dir" 1
  [[ -v M2T_EXEC_DIR ]] || return 0
  m2t_lock_environment tool "$M2T_EXEC_PROJECT" '' 0 "${M2T_EXEC_DIR:-.}" || return "$?"
  m2t_ensure_dependencies "$M2T_EXEC_PROJECT" "${M2T_EXEC_DIR:-.}" tool '' "$composer_home" || return "$?"
  vendor_path=${M2T_EXEC_DIR:+$M2T_EXEC_DIR/}vendor
  if [[ ! -e $M2T_EXEC_PROJECT/$vendor_path ]]; then
    M2T_EXEC_CREATED_VENDOR_DIR=$M2T_EXEC_PROJECT/$vendor_path
  fi
  M2T_EXEC_MOUNTS+=(--mount "type=volume,src=$M2T_VENDOR_VOLUME,dst=/project/$vendor_path,readonly,volume-nocopy")
}

m2t_git_ssh_options() {
  local identity=$1 known_hosts=$2 uid=$3 gid=$4 name
  # OpenSSH needs a passwd entry for the invoking UID. Supply only the
  # container identity; never mount the host's account database.
  printf 'root:x:0:0:root:/root:/bin/bash\n' >"$M2T_TMP/git-passwd"
  if ((uid != 0)); then
    name=$(id -un) || return "$?"
    printf '%s:x:%s:%s:m2t Git:/home/exec:/bin/bash\n' "$name" "$uid" "$gid" >>"$M2T_TMP/git-passwd"
  fi
  M2T_EXEC_MOUNTS+=(
    --mount "type=bind,src=$M2T_TMP/git-passwd,dst=/etc/passwd,readonly"
    --mount "type=bind,src=$identity,dst=/m2t/ssh/identity,readonly"
    --mount "type=bind,src=$known_hosts,dst=/m2t/ssh/known_hosts,readonly"
  )
  local ssh='ssh -F /dev/null -i /m2t/ssh/identity -o IdentitiesOnly=yes -o IdentityAgent=none'
  ssh+=' -o UserKnownHostsFile=/m2t/ssh/known_hosts -o GlobalKnownHostsFile=/dev/null'
  ssh+=' -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o BatchMode=yes -o PreferredAuthentications=publickey'
  M2T_EXEC_ENV+=(-e GIT_ALLOW_PROTOCOL=ssh -e GIT_SSH_VARIANT=ssh -e "GIT_SSH_COMMAND=$ssh")
}

m2t_cmd_git() {
  (($#)) && [[ -n $1 && $1 != -* ]] || m2t_die "$M2T_EX_USAGE" 'git requires a direct subcommand'
  local start project relative settings uid gid tool_pid status=0 network=none operation=$1
  start=$(realpath -e -- "${M2T_WORKTREE_ARG:-$PWD}") \
    || m2t_die "$M2T_EX_USAGE" 'git: select an existing checkout path'
  [[ -d $start ]] || start=$(dirname -- "$start")
  project=$(m2t_checkout_root "$start") || m2t_die "$M2T_EX_USAGE" 'git: select a Git checkout'
  relative=${start#"$project"}
  M2T_EXEC_PROJECT=$project
  M2T_EXEC_WRITE=1
  M2T_EXEC_NATIVE_OUTPUT=1
  local -a M2T_EXEC_MOUNTS=(--mount "type=bind,src=$project,dst=/project") M2T_EXEC_ENV=()
  m2t_exec_git_mounts git
  settings=$(python3 -IB "$M2T_HOME/lib/project.py" git "$project" "$operation" \
    "$M2T_EXEC_GIT_DIR" "$M2T_EXEC_COMMON_DIR" "$(realpath -m -- "${XDG_STATE_HOME:-$HOME/.local/state}/m2t")") \
    || return "$?"
  local -a git_config git_options=()
  mapfile -t git_config <<<"$settings"
  uid=$(id -u); gid=$(id -g)
  if [[ $operation == push ]]; then
    network=bridge
    m2t_git_ssh_options "${git_config[2]}" "${git_config[3]}" "$uid" "$gid" || return "$?"
  fi
  M2T_EXEC_MOUNTS+=(--mount "type=bind,src=${git_config[0]},dst=/m2t/composer,readonly")
  M2T_EXEC_ENV+=(-e COMPOSER_HOME=/m2t/composer -e COMPOSER_CACHE_DIR=/home/exec/cache)
  if [[ $1 == commit || $1 == push ]]; then
    m2t_git_hook_options
    M2T_EXEC_ENV+=(-e "GRUMPHP_GIT_REPOSITORY_DIR=$M2T_EXEC_CONTAINER_GIT_DIR" -e GRUMPHP_GIT_WORKING_DIR=/project)
  fi
  if [[ $1 == commit ]]; then m2t_git_commit_options; fi
  m2t_exec_identity_start
  m2t_ensure_runner_image
  if [[ $1 == commit || $1 == push ]]; then
    m2t_git_prepare_vendor "${git_config[1]:-}" "${git_config[0]}" || return "$?"
  fi
  M2T_EXEC_CONTAINER_NAME=m2t-exec-$M2T_EXEC_TOKEN
  M2T_EXEC_CIDFILE=$M2T_TMP/exec.cid
  [[ ! -e $M2T_EXEC_CIDFILE ]] || m2t_die "$M2T_EX_CONFIG" 'git: cidfile already exists'
  docker run --rm --cidfile "$M2T_EXEC_CIDFILE" --name "$M2T_EXEC_CONTAINER_NAME" \
    --label m2t.kind=exec-tool --label "m2t.namespace=$M2T_EXEC_NAMESPACE" \
    --label "m2t.invocation=$M2T_EXEC_TOKEN" --network "$network" --log-driver none \
    -u "$uid:$gid" -i \
    --tmpfs "/home/exec:rw,uid=$uid,gid=$gid,mode=700" -e HOME=/home/exec \
    "${M2T_EXEC_ENV[@]}" "${M2T_EXEC_MOUNTS[@]}" -w "/project$relative" \
    "$M2T_RUNNER_IMAGE_ID" git "${git_options[@]}" "$@" <&0 &
  tool_pid=$!
  wait "$tool_pid" || status=$?
  m2t_exec_container_capture || true
  m2t_exec_cleanup || true
  trap - INT TERM HUP
  return "$status"
}
