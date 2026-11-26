# shellcheck shell=bash
# Observations only. Never reuse helpers that create state, open locks for append or ensure images.

m2t_doctor_line() { printf '[%s] %s: %s\n' "$1" "$2" "$3"; }

m2t_doctor_problem() { M2T_DOCTOR_FAILED=1; m2t_doctor_line "$1" "$2" "$3"; }

# Missing, unsafe or inaccessible lock files are not evidence of idleness.
m2t_doctor_lock() {
  local root=$1 owner=$2 file fd rc=0
  file=$root/locks/$owner.lock
  [[ ! -L $root && ! -L $root/locks && ! -L $file ]] || return 3
  [[ -e $file ]] || return 2
  [[ -f $file ]] || return 3
  { exec {fd}<"$file"; } 2>/dev/null || return 4
  flock -n -x -E 99 "$fd" 2>/dev/null || rc=$?
  exec {fd}<&-
  case $rc in
    0) return 1 ;;  # free
    99) return 0 ;; # confirmed contention, distinct from an unexpected flock error
    *) return 5 ;;
  esac
}

# Use hex in the Docker template, before Bash sees the data: a label can contain
# newlines, delimiters or controls. Hex ordering matches byte ordering; decoded
# values are validated privately and never used in report text.
m2t_doctor_decode() {
  local hex=$1 i byte decoded=''
  for ((i=0; i<${#hex}; i+=2)); do
    byte=${hex:i:2}
    [[ $byte != 0[0-9a-f] && $byte != 1[0-9a-f] && $byte != 7f ]] || return 1
    printf -v byte '%b' "\\x$byte"
    decoded+=$byte
  done
  printf -v "$2" '%s' "$decoded"
}

# Return sorted framed rows, or reject the entire source if record boundaries or
# identities cannot be trusted. Appending a marker preserves trailing newlines.
m2t_doctor_inventory() {
  local type=$1 label=$2 state=$3 path=$4 id='.ID' data row previous='' native hex_id
  local ignored hex_label hex_state hex_path
  local LC_ALL=C
  shift 4
  [[ $type != volume ]] || id='.Name'
  data=$(set -o pipefail
    docker "$@" --format "|{{printf \"%x\" $id}}|$label|$state|$path|" 2>/dev/null |
      tr '\000' '!' 2>/dev/null && printf '.') || return 1
  [[ $data != '.' ]] || return 0
  [[ $data == *$'\n.' ]] || return 2
  data=${data%$'\n.'}
  local frame='^\|([0-9a-f]{2})+\|([0-9a-f]{2})*\|([0-9a-f]{2})*\|([0-9a-f]{2})*\|$'
  while IFS= read -r row; do
    [[ $row =~ $frame ]] || return 2
    IFS='|' read -r ignored hex_id hex_label hex_state hex_path ignored <<<"$row"
    [[ ( -n $label || -z $hex_label ) && ( -n $state || -z $hex_state ) && ( -n $path || -z $hex_path ) ]] || return 2
    m2t_doctor_decode "$hex_id" native || return 2
    if [[ $type == volume ]]; then
      [[ $native =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || return 2
    else
      [[ $native =~ ^[0-9a-f]{64}$ ]] || return 2
    fi
  done <<<"$data"
  # Sort only the identity: the frame delimiter would put a prefix after a
  # longer identity when sorting the whole row (e.g. alpha after alpha-beta).
  data=$(LC_ALL=C sort -s -t '|' -k2,2 <<<"$data" 2>/dev/null) || return 2
  while IFS='|' read -r ignored hex_id ignored; do
    [[ $hex_id != "$previous" ]] || return 2
    previous=$hex_id
  done <<<"$data"
  printf '%s\n' "$data"
}

# Scope is evaluated only when the caller can trust the relevant inventories.
m2t_doctor_scope() {
  local path=$1 canonical
  REPLY=unproved
  if [[ $path == "${M2T_DOCTOR_WORKTREE:-}" ]]; then
    REPLY=selected
  elif IFS= read -r -d '' canonical < <(realpath -ez -- "$path" 2>/dev/null) &&
    [[ $path == "$canonical" && -f $path/src/composer.json && -d $path/src/dev/tests/integration ]]; then
    REPLY=foreign
  fi
}

# Update the resource report's accumulators. Only fixed text and safe references
# reach this boundary; a report reference is never a Docker selector.
m2t_doctor_resource_unknown() {
  local ref=$1 reason=$2 scope=$3 action=$4 note=''
  uncertain=1
  if [[ -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
    case $scope in
      foreign|shared) ;;
      selected) selected_uncertain=1; note=' Selected worktree is affected.' ;;
      *) selected_uncertain=1; note=' Selected worktree cannot be excluded with the available evidence.' ;;
    esac
  fi
  m2t_doctor_line UNKNOWN "$ref" "$reason$note $action"
}

m2t_doctor_resources() {
  local LC_ALL=C
  local source kind type filter label state_format path_format
  local root=${XDG_STATE_HOME:-$HOME/.local/state}/m2t
  local check_labels='Rerun the read-only listing and inspect labels locally.'
  local check_state='Inspect container state and labels locally.'
  local check_lock='Check the existing lock and container states locally; do not delete.'
  local state_pattern='^(running|exited|created|paused|restarting|removing|dead)$'
  local -a command=() owners=() cache_listing_failures=() observations=()
  local -A anchor=() origin=() conflict=() running=() exited=() transitional=() has_container=()
  local inventory_ok=1 containers_ok=1 uncertain=0 selected_uncertain=0 selected_active=0 selected_stopped=0 selected_leftovers=0
  local active=0 stopped=0 residual=0 jobs=0 stopped_jobs=0 caches=0 leftovers=0 attached=0
  local data status ordinal row ignored hex_id hex_label hex_state hex_path identity value state path owner ref scope REPLY reason refs
  for source in instance-container instance-volume instance-network unit vendor-build exec vendor exec-vendor composer-cache; do
    label='{{printf "%x" (.Label "m2t.kind")}}'
    path_format=''
    state_format=''
    case $source in
      instance-*)
        kind=instance
        type=${source#instance-}
        filter=m2t.instance
        label='{{printf "%x" (.Label "m2t.instance")}}'
        path_format='{{printf "%x" (.Label "m2t.worktree")}}'
        ;;
      *)
        kind=$source
        filter=m2t.kind=$kind
        type=volume
        case $kind in
          unit) type=container; path_format='{{printf "%x" (.Label "m2t.worktree")}}' ;;
          vendor-build) type=container ;;
        esac
        ;;
    esac
    case $type in
      container) command=(ps -a --no-trunc); state_format='{{printf "%x" .State}}' ;;
      volume) command=(volume ls) ;;
      network) command=(network ls --no-trunc) ;;
    esac
    status=0
    data=$(m2t_doctor_inventory "$type" "$label" "$state_format" "$path_format" \
      "${command[@]}" --filter "label=$filter") || status=$?
    if ((status)); then
      [[ $kind != instance ]] || inventory_ok=0
      [[ $source != instance-container ]] || containers_ok=0
      if ((status == 1)); then
        case $kind in
          vendor|exec-vendor|composer-cache) cache_listing_failures+=("$source"); continue ;;
        esac
        reason='Docker inventory probe failed.'
      else
        reason='Docker inventory has invalid framing or ambiguous identities.'
      fi
      m2t_doctor_resource_unknown "$source inventory" "$reason" unproved "$check_labels"
      continue
    fi
    [[ -n $data ]] || continue
    ordinal=0
    while IFS= read -r row; do
      ordinal=$((ordinal + 1))
      ref="$source #$ordinal"
      IFS='|' read -r ignored hex_id hex_label hex_state hex_path ignored <<<"$row"
      if ! m2t_doctor_decode "$hex_label" value || ! m2t_doctor_decode "$hex_state" state ||
        ! m2t_doctor_decode "$hex_path" path ||
        { [[ $type == container ]] && [[ ! $state =~ $state_pattern ]]; } ||
        { [[ -n $path_format ]] && [[ $path != /* ]]; } ||
        { [[ $kind == instance ]] && [[ ! $value =~ ^m2t-[a-z0-9-]+$ ]]; } ||
        { [[ $kind != instance ]] && [[ $value != "$kind" ]]; }; then
        [[ $kind != instance ]] || inventory_ok=0
        [[ $source != instance-container ]] || containers_ok=0
        m2t_doctor_resource_unknown "$ref" 'Invalid ownership, kind or state metadata.' unproved "$check_labels"
        continue
      fi
      case $kind in
        instance)
          owner=$value
          if [[ -z ${anchor[$owner]:-} ]]; then
            owners+=("$owner")
            anchor["$owner"]=$ref
            origin["$owner"]=$path
          elif [[ ${origin[$owner]} != "$path" ]]; then
            conflict["$owner"]=1
            m2t_doctor_resource_unknown "$ref" "Ownership conflicts with ${anchor[$owner]}." unproved "$check_labels"
          fi
          case $state in
            running) has_container["$owner"]=1; running["$owner"]=1 ;;
            exited) has_container["$owner"]=1; exited["$owner"]=1 ;;
            ?*) has_container["$owner"]=1; transitional["$owner"]=1 ;;
          esac
          ;;
        unit|vendor-build)
          scope=unproved
          if [[ $kind == unit && -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
            m2t_doctor_scope "$path"
            scope=$REPLY
          fi
          case $state in
            running)
              jobs=$((jobs + 1))
              [[ $scope != selected ]] || selected_active=$((selected_active + 1))
              ;;
            exited)
              stopped_jobs=$((stopped_jobs + 1))
              [[ $scope != selected ]] || selected_stopped=$((selected_stopped + 1))
              ;;
            *) m2t_doctor_resource_unknown "$ref" 'Potentially active job; liveness unverified.' "$scope" "$check_state" ;;
          esac
          ;;
        exec)
          m2t_doctor_decode "$hex_id" identity
          status=0
          # Use the same full-ID framing to distinguish no references from a
          # failed listing or a malformed response.
          refs=$(m2t_doctor_inventory container '' '' '' ps -a --no-trunc --filter "volume=$identity") || status=$?
          case $status in
            1) m2t_doctor_resource_unknown "$ref" 'Container-reference probe failed.' unproved 'Rerun the read-only volume/container listings.' ;;
            2) m2t_doctor_resource_unknown "$ref" 'Container-reference probe returned malformed data.' unproved 'Rerun the read-only volume/container listings.' ;;
            *)
              if [[ -n $refs ]]; then
                attached=$((attached + 1))
              else
                leftovers=$((leftovers + 1))
                m2t_doctor_line WARN "$ref" 'Possible leftover; no container references observed. Inspect locally; do not delete based on this report.'
              fi
              ;;
          esac
          ;;
        *) caches=$((caches + 1)) ;;
      esac
    done <<<"$data"
  done
  for source in "${cache_listing_failures[@]}"; do
    # The independent, unfiltered-by-kind instance-volume probe covers
    # dual-labeled volumes. Any other selected ambiguity remains blocking.
    m2t_doctor_resource_unknown "$source inventory" 'Shared-cache listing failed.' shared "$check_labels"
  done
  for owner in "${owners[@]}"; do
    ref=${anchor[$owner]}
    scope=unproved
    if ((inventory_ok)) && [[ -z ${conflict[$owner]:-} && -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
      m2t_doctor_scope "${origin[$owner]}"
      scope=$REPLY
    fi
    if [[ -n ${exited[$owner]:-} ]]; then
      stopped=$((stopped + 1))
      [[ $scope != selected ]] || selected_stopped=$((selected_stopped + 1))
      m2t_doctor_line OK "$ref" 'Stopped container observed; not evidence of idleness.'
    fi
    if ((containers_ok)) && [[ -z ${has_container[$owner]:-} ]]; then
      residual=$((residual + 1))
      [[ $scope != selected ]] || selected_leftovers=$((selected_leftovers + 1))
      m2t_doctor_line WARN "$ref" 'Possible leftover instance volume/network; no container observed. Inspect locally; do not delete based on this report.'
    fi
    if [[ -n ${running[$owner]:-} ]]; then
      active=$((active + 1))
      [[ $scope != selected ]] || selected_active=$((selected_active + 1))
      continue
    fi
    status=0
    m2t_doctor_lock "$root" "$owner" || status=$?
    case $status in
      0)
        active=$((active + 1))
        [[ $scope != selected ]] || selected_active=$((selected_active + 1))
        m2t_doctor_line OK "$ref" 'Instance busy; existing lock is held.'
        continue
        ;;
      1) reason='Lock free; instance liveness unverified.' ;;
      2) reason='Lock missing or unavailable; instance liveness unverified.' ;;
      3) reason='Unsafe lock path; instance liveness unverified.' ;;
      4) reason='Lock inaccessible; instance liveness unverified.' ;;
      *) reason='Lock probe failed; instance liveness unverified.' ;;
    esac
    [[ -z ${transitional[$owner]:-} ]] || reason="Potentially active container state. $reason"
    m2t_doctor_resource_unknown "$ref" "$reason" "$scope" "$check_lock"
  done

  # An incomplete inventory can still provide positive observations. Do not
  # present missing rows as zero, or partial counts as totals.
  local i
  local -a names=('active/busy instances' 'instances with stopped containers' 'possible leftover instance groups'
    'active unit/vendor-build jobs' 'stopped unit/vendor-build jobs' 'reusable caches' 'attached exec volumes' 'possible leftovers')
  local -a counts=("$active" "$stopped" "$residual" "$jobs" "$stopped_jobs" "$caches" "$attached" "$leftovers")
  for i in "${!names[@]}"; do
    if ((uncertain == 0 || counts[i] > 0)); then
      observations+=("${names[i]}: ${counts[i]};")
    fi
  done
  if ((uncertain)); then
    local partial=''
    ((${#observations[@]} == 0)) || partial=" Observed so far: ${observations[*]}"
    m2t_doctor_problem UNKNOWN resources "Evidence incomplete; follow the read-only checks above.$partial"
  else
    m2t_doctor_line OK resources "Observed ${observations[*]} no deletion is proven safe."
  fi
  if [[ -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
    if ((selected_uncertain)); then
      m2t_doctor_line UNKNOWN selected-resources 'Selected ownership, inventory or liveness is incomplete; follow the checks above that affect or cannot exclude this worktree.'
    else
      m2t_doctor_line OK selected-resources "Observed active instances/unit jobs in selected worktree: $selected_active; stopped instances/unit jobs: $selected_stopped; possible leftover instance groups: $selected_leftovers. Absence does not prove cleanup eligibility."
    fi
  fi
}

m2t_cmd_doctor() {
  if (($#)); then
    m2t_doctor_line FAIL usage 'Unexpected doctor argument; use m2t [--worktree <path>] doctor.'
    return "$M2T_EX_USAGE"
  fi
  local worktree='' candidate image='' source='' daemon=0 explicit=${M2T_WORKTREE_GIVEN:-0} image_matches
  local M2T_DOCTOR_WORKTREE=''
  M2T_DOCTOR_FAILED=0
  m2t_doctor_line OK cli 'CLI reached; no setup action needed.'
  if ((explicit)); then
    candidate=$M2T_WORKTREE_ARG
  else
    candidate=$PWD
  fi
  if [[ -n $candidate ]] && worktree=$(realpath -e -- "$candidate" 2>/dev/null); then
    [[ -d $worktree ]] || worktree=$(dirname -- "$worktree")
    while [[ $worktree != / && ( ! -f $worktree/src/composer.json || ! -d $worktree/src/dev/tests/integration ) ]]; do
      worktree=$(dirname -- "$worktree")
    done
    [[ -f $worktree/src/composer.json && -d $worktree/src/dev/tests/integration ]] || worktree=''
  else
    worktree=''
  fi
  if [[ -z $worktree && $explicit == 1 ]]; then
    m2t_doctor_line FAIL worktree 'Explicit selection is not a Magento worktree; choose a directory containing src/composer.json and src/dev/tests/integration.'
    return "$M2T_EX_NOWORKTREE"
  elif [[ -n $worktree ]]; then
    M2T_DOCTOR_WORKTREE=$worktree
    m2t_doctor_line OK worktree 'Magento layout found; project checks apply.'
  else
    m2t_doctor_line N/A worktree 'No Magento checkout; project checks do not apply.'
  fi
  if ! command -v docker >/dev/null 2>&1; then
    m2t_doctor_problem FAIL docker 'Install Docker Engine and Compose v2.'
    m2t_doctor_line N/A compose 'Docker executable unavailable.'
    m2t_doctor_line N/A daemon 'Docker executable unavailable.'
  else
    m2t_doctor_line OK docker 'Docker executable found.'
    if docker compose version >/dev/null 2>&1; then
      m2t_doctor_line OK compose 'Compose v2 responds.'
    else
      m2t_doctor_problem FAIL compose 'Install or enable Docker Compose v2.'
    fi
    if docker version --format '{{.Server.Version}}' >/dev/null 2>&1; then
      daemon=1
      m2t_doctor_line OK daemon 'Docker daemon responds.'
    else
      m2t_doctor_problem FAIL daemon 'Start Docker Engine and check user access.'
    fi
  fi
  if [[ -n ${M2T_RUNNER_IMAGE:-} ]]; then
    source=override; image=$M2T_RUNNER_IMAGE
  elif [[ -n $M2T_SOURCE ]]; then
    source=local-source
    image=$(m2t_runner_source_hash 2>/dev/null) || image=''
    [[ -z $image ]] || image="m2t-runner:$image"
  elif [[ -f $M2T_HOME/../../../runner-image ]]; then
    source=installed
    IFS= read -r image <"$M2T_HOME/../../../runner-image" 2>/dev/null || true
  else
    source=published; image=$M2T_PUBLISHED_IMAGE
  fi
  if ((daemon == 0)); then
    m2t_doctor_line N/A image "Source $source; local availability needs the daemon."
    m2t_doctor_line N/A resources 'Docker inventory unavailable; do not infer emptiness.'
  else
    if [[ -z $image ]]; then
      m2t_doctor_problem UNKNOWN image "Source $source; reference could not be resolved; check image configuration."
    elif docker image inspect "$image" >/dev/null 2>&1; then
      m2t_doctor_line OK image "Source $source; image is cached locally."
    elif ! image_matches=$(docker image ls -q --filter "reference=$image" 2>/dev/null); then
      m2t_doctor_problem UNKNOWN image "Source $source; local image inspection failed; check Docker access."
    elif [[ -n $image_matches ]]; then
      m2t_doctor_problem UNKNOWN image "Source $source; local image inspection is inconsistent; check Docker access."
    else
      m2t_doctor_line WARN image "Source $source; not cached locally. Use the normal image setup path; no pull or build was attempted."
    fi
    m2t_doctor_resources
    if ! m2t_v2_diagnostics "$worktree"; then
      m2t_doctor_problem UNKNOWN v2-ownership 'Private persistent state could not be verified; preserve it and inspect ownership locally.'
    fi
  fi
  if [[ -z $worktree ]]; then
    m2t_doctor_line N/A composer-auth 'No Magento checkout; credential presence not checked.'
  elif [[ -n ${HOME:-} && -f $HOME/.composer/auth.json && -r $HOME/.composer/auth.json ]]; then
    m2t_doctor_line OK composer-auth 'Fixed HOME credential file present and readable; JSON validity and access not tested.'
  else
    m2t_doctor_line WARN composer-auth 'Configure $HOME/.composer/auth.json for vendor-dependent operations; presence not verified.'
  fi
  if ((M2T_DOCTOR_FAILED)); then
    m2t_doctor_line FAIL summary 'Essential checks failed or are inconclusive; follow the safe actions above.'
    return "$M2T_EX_CONFIG"
  fi
  m2t_doctor_line OK summary 'Essential checks healthy; observations are not cleanup authorization.'
}
