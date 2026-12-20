# shellcheck shell=bash
# Worktree resolution, instance naming and host state (design.md Decisions 2 and 3).

# Project discovery is independent of the legacy integration layout guard.
m2t_project() {
  local action=$1 start=$PWD
  shift
  if [[ ${M2T_WORKTREE_GIVEN:-0} == 1 || -n ${M2T_WORKTREE_ARG:-} ]]; then
    start=$M2T_WORKTREE_ARG
  fi
  python3 -IB "$M2T_HOME/lib/project.py" "$action" "$start" "$@"
}

# m2t_resolve_worktree [start]: print the canonical path of the nearest ancestor of <start>
# (default: $PWD) that contains src/composer.json and src/dev/tests/integration.
m2t_resolve_worktree() {
  local start=${1:-$PWD} dir
  dir=$(realpath -e -- "$start" 2>/dev/null) \
    || m2t_die "$M2T_EX_NOWORKTREE" "no such path: $start"
  [[ -d $dir ]] || dir=$(dirname -- "$dir")
  while :; do
    if [[ -f $dir/src/composer.json && -d $dir/src/dev/tests/integration ]]; then
      printf '%s\n' "$dir"
      return 0
    fi
    [[ $dir == / ]] && break
    dir=$(dirname -- "$dir")
  done
  m2t_die "$M2T_EX_NOWORKTREE" "not inside a Magento worktree: no ancestor of $start contains" \
    "src/composer.json and src/dev/tests/integration (expected <worktree>/src as the Magento root)"
}

# m2t_instance_name <canonical worktree path>: m2t-<slug>-<hash8>.
m2t_instance_name() {
  local path=$1 slug hash
  slug=$(basename -- "$path" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | tr -s '-')
  slug=${slug:0:20}
  slug=${slug#-}
  slug=${slug%-}
  [[ -n $slug ]] || slug=wt
  hash=$(printf '%s' "$path" | sha256sum | cut -c1-8)
  printf 'm2t-%s-%s\n' "$slug" "$hash"
}

# Functional instances have a separate Compose project even for the same worktree. A validated
# token is hashed with the canonical path, not embedded in a Docker resource name. Callers must
# choose a unique token for each concurrently running CI job (including retry/attempt).
m2t_graphql_instance_name() {
  local path=$1 token=${2:-} slug hash
  slug=$(basename -- "$path" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | tr -s '-')
  slug=${slug:0:20}
  slug=${slug#-}
  slug=${slug%-}
  [[ -n $slug ]] || slug=wt
  hash=$(printf '%s\0%s' "$path" "$token" | sha256sum | cut -c1-16)
  printf 'm2t-gql-%s-%s\n' "$slug" "$hash"
}

m2t_select_graphql_instance() {
  local token=${1:-}
  if [[ -n $token && ( ${#token} -gt 128 || ! $token =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ) ]]; then
    m2t_die "$M2T_EX_USAGE" "--sandbox-id must be 1-128 ASCII letters, digits, dots, underscores or dashes (starting with a letter or digit)"
  fi
  m2t_select_worktree "${@:2}"
  M2T_INSTANCE=$(m2t_graphql_instance_name "$M2T_WORKTREE" "$token")
  M2T_SANDBOX_ID=$token
  export M2T_INSTANCE M2T_SANDBOX_ID
}

# Host state lives outside every worktree.
m2t_state_dir() {
  local dir=${XDG_STATE_HOME:-$HOME/.local/state}/m2t
  # New coordinator storage is private regardless of the caller's umask.
  # mkdir never changes permissions of pre-existing legacy/user directories.
  (umask 077; mkdir -p "$dir/locks" "$dir/instances")
  printf '%s\n' "$dir"
}

# Explicit versioned environment API. identity/verify are mutation-free; ensure
# atomically creates ownership, never Docker resources or application state.
# Keep legacy instance selectors intact until their runtime migration.
m2t_environment() {
  local operation=$1 scope=$2 worktree=$3 job=${4:-}
  local composer_args=()
  [[ $# -lt 5 ]] || composer_args=(--composer-dir "$5")
  python3 "$M2T_HOME/lib/environment.py" "$operation" \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --worktree "$worktree" --scope "$scope" --job "$job" "${composer_args[@]}"
}

# Sets M2T_WORKTREE and M2T_INSTANCE for the target worktree (--worktree or $PWD).
m2t_select_worktree() {
  local selection action=select
  # Database access and reset need project identity only, never snapshot filters.
  [[ ${1:-} != roots ]] || action=roots
  selection=$(m2t_project "$action" "${@:2}") || exit
  if [[ -n $selection ]]; then
    IFS=$'\t' read -r M2T_WORKTREE M2T_MAGENTO_ROOT M2T_UNIT_XML M2T_INTEGRATION_XML \
      M2T_INTEGRATION_INSTALL M2T_GRAPHQL_XML M2T_GRAPHQL_INSTALL M2T_GRAPHQL_DUMP \
      M2T_GRAPHQL_TEMPLATE M2T_CONFIG_DIGEST M2T_SUITE_DIGEST M2T_SNAPSHOT_SKIP <<<"$selection"
  elif [[ ${1:-} == required ]]; then
    m2t_die "$M2T_EX_CONFIG" 'project_not_initialized: with permission to create project files, run m2t init --json'
  else
    M2T_WORKTREE=$(m2t_resolve_worktree "${M2T_WORKTREE_ARG:-$PWD}") || exit
    M2T_MAGENTO_ROOT=src
    M2T_SNAPSHOT_SKIP=
  fi
  export M2T_MAGENTO_ROOT M2T_CONFIG_DIGEST M2T_SNAPSHOT_SKIP M2T_GRAPHQL_TEMPLATE M2T_GRAPHQL_DUMP
  export M2T_UNIT_XML M2T_INTEGRATION_XML M2T_INTEGRATION_INSTALL M2T_SUITE_DIGEST
  export M2T_GRAPHQL_XML M2T_GRAPHQL_INSTALL
  M2T_INSTANCE=$(m2t_instance_name "$M2T_WORKTREE")
  # Compose interpolates both into compose/instance.yaml.
  export M2T_WORKTREE M2T_INSTANCE
}

# Shared lifecycle selector: follows execution's canonical ancestors and full
# private custom-root ownership, without manufacturing state during discovery.
m2t_lifecycle_root() {
  local explicit=() project
  if [[ -d ${M2T_WORKTREE_ARG:-$PWD} ]]; then
    project=$(m2t_project lifecycle) || return "$?"
    if [[ -n $project ]]; then
      printf '%s\n' "$project"
      return
    fi
  fi
  [[ -z ${M2T_WORKTREE_ARG:-} ]] || explicit=(--explicit)
  python3 -I "$M2T_HOME/lib/environment.py" resolve \
    --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" \
    --worktree "${M2T_WORKTREE_ARG:-$PWD}" "${explicit[@]}"
}
