# shellcheck shell=bash
# Conservative, opt-in management of the default Git pre-commit slot.

m2t_hooks_path() {
  local project=$1 gitdir common hooks worktrees
  project=$(realpath -e -- "$project") || m2t_die "$M2T_EX_USAGE" 'hooks: project does not exist'
  [[ $(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" rev-parse --show-toplevel 2>/dev/null) == "$project" ]] \
    || m2t_die "$M2T_EX_USAGE" 'hooks: --worktree must select a Git top-level'
  gitdir=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" rev-parse --absolute-git-dir)
  common=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" rev-parse --path-format=absolute --git-common-dir)
  gitdir=$(realpath -e -- "$gitdir"); common=$(realpath -e -- "$common")
  if env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" config --get core.hooksPath >/dev/null; then
    m2t_die "$M2T_EX_USAGE" \
      'hooks: core.hooksPath is configured; leave it unchanged and call m2t --worktree <project> exec --git -- vendor/bin/grumphp run from your existing pre-commit hook'
  fi
  hooks=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" rev-parse --path-format=absolute --git-path hooks)
  [[ $hooks == "$common/hooks" && ! -L $hooks && ! -L $common/hooks/pre-commit ]] \
    || m2t_die "$M2T_EX_USAGE" 'hooks: unsafe or externally owned hook slot; compose manually in the existing pre-commit hook'
  # The primary checkout also shares common/hooks when linked siblings exist.
  # Consult Git's registered worktrees rather than only the selected gitdir.
  if ! worktrees=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$project" worktree list --porcelain); then
    m2t_die "$M2T_EX_CONFIG" 'hooks: cannot determine shared worktree scope'
  fi
  if [[ ( $gitdir != "$common" || $worktrees == *$'\nworktree '* ) && $M2T_HOOK_SHARED != 1 ]]; then
    m2t_die "$M2T_EX_USAGE" 'hooks: worktrees share this slot; repeat with --shared to acknowledge siblings'
  fi
  M2T_HOOK_PATH=$hooks/pre-commit
  M2T_HOOK_PROJECT=$project
}

m2t_hooks_body() {
  local cli=$1 composer=$2 write=$3 coverage=$4
  cat <<'HOOK'
#!/usr/bin/env bash
# m2t managed pre-commit v1. Do not edit; uninstall refuses modified content.
set -euo pipefail
# Git normally starts a pre-commit hook in the invoking checkout. Ignore ambient
# Git directory overrides when resolving it, but keep Git's alternate index.
project=$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR git -C "$PWD" rev-parse --show-toplevel)
HOOK
  printf 'cli=%q\n' "$cli"
  printf 'composer=%q\nwrite=%q\ncoverage=%q\n' "$composer" "$write" "$coverage"
  cat <<'HOOK'
args=(--worktree "$project" exec --git)
[[ $write != 1 ]] || args+=(--write)
[[ -z $composer ]] || args+=(--composer-dir "$composer")
[[ $coverage != 1 ]] || args+=(--require-coverage-driver)
printf 'm2t hook: checking invoking worktree\n' >&2
exec "$cli" "${args[@]}" -- env GRUMPHP_GIT_REPOSITORY_DIR=/m2t/gitdir GRUMPHP_GIT_WORKING_DIR=/project vendor/bin/grumphp run "$@"
HOOK
}

m2t_cmd_hooks() {
  local action=${1:-} composer='' write=0 coverage=0 cli content hash existing
  M2T_HOOK_SHARED=0
  [[ $action == install || $action == uninstall ]] \
    || m2t_die "$M2T_EX_USAGE" 'hooks: use install or uninstall'
  shift
  while (($#)); do
    case $1 in
      --composer-dir) (($# >= 2)) || m2t_die "$M2T_EX_USAGE" 'hooks: --composer-dir needs a value'; composer=$2; shift 2 ;;
      --write) write=1; shift ;;
      --shared) M2T_HOOK_SHARED=1; shift ;;
      --require-coverage-driver) coverage=1; shift ;;
      *) m2t_die "$M2T_EX_USAGE" 'hooks: unknown option' ;;
    esac
  done
  [[ $action == install || ( -z $composer && $write == 0 && $coverage == 0 ) ]] \
    || m2t_die "$M2T_EX_USAGE" 'hooks: uninstall accepts only --shared'
  m2t_hooks_path "${M2T_WORKTREE_ARG:-$PWD}"
  if [[ $action == install ]]; then
    [[ -z $composer || ( $composer != /* && $composer != -* ) ]] \
      || m2t_die "$M2T_EX_USAGE" 'hooks: Composer directory must be relative'
    # Use the same selection and validation as exec; no Docker required for setup.
    m2t_exec_project "$M2T_HOOK_PROJECT" "$composer"
    cli=$M2T_HOME/m2t
    content=$(m2t_hooks_body "$cli" "$composer" "$write" "$coverage")
    hash=$(printf '%s\n' "$content" | sha256sum | cut -d' ' -f1)
    content+=$'\n# m2t-sha256: '"$hash"
    if [[ -e $M2T_HOOK_PATH || -L $M2T_HOOK_PATH ]]; then
      [[ -f $M2T_HOOK_PATH && $(cat -- "$M2T_HOOK_PATH") == "$content" ]] \
        || m2t_die "$M2T_EX_USAGE" 'hooks: pre-commit occupied; compose manually in the existing hook (m2t --worktree <project> exec --git -- vendor/bin/grumphp run)'
      m2t_log 'hooks: already installed (unchanged)'
      return 0
    fi
    # The Git-owned hooks directory may have been removed. Never follow a link.
    if [[ ! -d ${M2T_HOOK_PATH%/*} ]]; then
      mkdir -- "${M2T_HOOK_PATH%/*}" || m2t_die "$M2T_EX_CONFIG" 'hooks: cannot create hook directory'
    fi
    local temporary
    temporary=$(mktemp "${M2T_HOOK_PATH%/*}/.m2t-pre-commit.XXXXXXXX") \
      || m2t_die "$M2T_EX_CONFIG" 'hooks: cannot create temporary hook'
    printf '%s\n' "$content" >"$temporary"
    chmod 755 "$temporary"
    if ! ln -- "$temporary" "$M2T_HOOK_PATH"; then
      rm -- "$temporary"
      m2t_die "$M2T_EX_USAGE" 'hooks: pre-commit occupied during install; no replacement made'
    fi
    rm -- "$temporary"
    m2t_log 'hooks: installed pre-commit (Git configuration unchanged)'
  else
    [[ -f $M2T_HOOK_PATH && ! -L $M2T_HOOK_PATH ]] \
      || m2t_die "$M2T_EX_USAGE" 'hooks: no unchanged managed pre-commit to remove'
    existing=$(cat -- "$M2T_HOOK_PATH")
    [[ $existing == '#!'* && $existing == *$'\n# m2t-sha256: '* ]] \
      || m2t_die "$M2T_EX_USAGE" 'hooks: pre-commit is not an unchanged managed hook'
    hash=${existing##*$'\n# m2t-sha256: '}
    [[ $hash =~ ^[0-9a-f]{64}$ && $(printf '%s\n' "${existing%$'\n# m2t-sha256: '*}" | sha256sum | cut -d' ' -f1) == "$hash" \
      && $existing == *'# m2t managed pre-commit v1.'* ]] \
      || m2t_die "$M2T_EX_USAGE" 'hooks: pre-commit changed; refusing removal'
    rm -- "$M2T_HOOK_PATH"
    m2t_log 'hooks: removed unchanged managed pre-commit'
  fi
}
