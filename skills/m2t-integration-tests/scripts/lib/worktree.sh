# shellcheck shell=bash
# Worktree resolution, instance naming and host state (design.md Decisions 2 and 3).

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

# Host state lives outside every worktree.
m2t_state_dir() {
  local dir=${XDG_STATE_HOME:-$HOME/.local/state}/m2t
  mkdir -p "$dir/locks" "$dir/instances"
  printf '%s\n' "$dir"
}

# Sets M2T_WORKTREE and M2T_INSTANCE for the target worktree (--worktree or $PWD).
m2t_select_worktree() {
  M2T_WORKTREE=$(m2t_resolve_worktree "${M2T_WORKTREE_ARG:-$PWD}") || exit
  M2T_INSTANCE=$(m2t_instance_name "$M2T_WORKTREE")
  # Compose interpolates both into compose/instance.yaml.
  export M2T_WORKTREE M2T_INSTANCE
}
