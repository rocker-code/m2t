# shellcheck shell=bash
# Sourced by m2t-vendor-build and m2t-sync: the worktree snapshot boundary shared by the
# vendor build, the integration snapshot and the GraphQL snapshot.

# Host runtime files, relative to src/, that no preparation phase reads or copies. Their mode,
# owner and presence never matter: test configuration comes only from m2t's own generators.
# Versioned templates (*.dist, *.sample, *.template) are not listed and stay in every copy.
M2T_SNAPSHOT_RUNTIME_FILES=(
  app/etc/env.php
  auth.json
  .env
  nginx.conf
  dev/tests/integration/etc/install-config-mysql.php
  dev/tests/api-functional/config/install-config-mysql.php
)

# m2t_snapshot_runtime_paths <anchor>: prints the catalog as rsync-anchored paths, one per line.
# Anchor "/" is a copy rooted at src/ (vendor build); "/src/" is a copy rooted at the worktree
# (instance snapshot), which also excludes the repository-root .env.
m2t_snapshot_runtime_paths() {
  local anchor=$1 path
  for path in "${M2T_SNAPSHOT_RUNTIME_FILES[@]}"; do
    printf '%s%s\n' "$anchor" "$path"
  done
  if [[ $anchor == /src/ ]]; then
    printf '/.env\n'
  fi
}

# m2t_snapshot_preflight <phase> <exit code> <copy root> <path prefix> [skipped path...]
# Dies with "<phase>: cannot read required input <path>" when an entry the copy needs cannot be
# read by the current user. Skipped paths use the same anchored syntax as the rsync excludes
# (relative to <copy root>, leading "/"). <path prefix> turns a root-relative path into a
# worktree-relative one. Symlinks are never tested or followed: rsync copies them as links.
m2t_snapshot_preflight() {
  local phase=$1 code=$2 root=$3 prefix=$4 path errors status=0
  shift 4
  local prune=(-false) found=() shown=()
  for path in "$@"; do
    prune+=(-o -path "$root$path")
  done
  errors=$(mktemp)
  mapfile -t found < <(find "$root" \( "${prune[@]}" \) -prune \
    -o -type d \( ! -readable -o ! -executable \) -print -prune \
    -o -type f ! -readable -print 2>"$errors" || echo "find-status:$?")
  if (( ${#found[@]} > 0 )) && [[ ${found[-1]} == find-status:* ]]; then
    status=${found[-1]#find-status:}
    unset 'found[-1]'
  fi
  # find's own access errors name a path too; anything else is reported as it is.
  while IFS= read -r path; do
    found+=("$path")
  done < <(sed -E "s/^find: [‘'\`\"](.*)[’'\"]: .*$/\\1/" "$errors")
  rm -f "$errors"
  if [[ ${#found[@]} -eq 0 ]]; then
    [[ $status == 0 ]] || m2t_die "$code" "$phase: cannot scan the worktree (find exit $status)"
    return 0
  fi
  for path in "${found[@]:0:10}"; do
    if [[ $path == "$root" ]]; then
      path=${prefix:-.}
    elif [[ $path == "$root"/* ]]; then
      path=$prefix${path#"$root"/}
    fi
    shown+=("$path")
  done
  local list more=
  list=$(printf '%s, ' "${shown[@]}")
  if [[ ${#found[@]} -gt 10 ]]; then
    more=" and $((${#found[@]} - 10)) more"
  fi
  m2t_die "$code" "$phase: cannot read required input ${list%, }$more;" \
    "make it readable by other users (only host runtime files such as src/app/etc/env.php are skipped)"
}
