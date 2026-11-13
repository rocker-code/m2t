# shellcheck shell=bash
# Observations only. Never reuse helpers that create state, open locks for append or ensure images.

m2t_doctor_line() { printf '[%s] %s: %s\n' "$1" "$2" "$3"; }

m2t_doctor_problem() { M2T_DOCTOR_FAILED=1; m2t_doctor_line "$1" "$2" "$3"; }

# No stat/lock creation and no path in the report. Missing lock is not evidence of idleness.
m2t_doctor_lock() {
  local file=$1 fd
  [[ -f $file && ! -L $file ]] || return 2
  exec {fd}<"$file" 2>/dev/null || return 2
  if flock -n -x "$fd" 2>/dev/null; then
    exec {fd}<&-
    return 1
  fi
  exec {fd}<&-
  return 0
}

# A failed or malformed inventory is unknown, not an empty inventory. Never render its bytes.
m2t_doctor_resources() {
  local containers volumes networks exec_volumes cache_volumes unit_jobs vendor_jobs row name state kind owner path refs
  local active=0 jobs=0 uncertain=0 caches=0 leftovers=0 attached=0 selected_active=0 selected_uncertain=0
  local root=${XDG_STATE_HOME:-$HOME/.local/state}/m2t lock_status
  if ! containers=$(docker ps -a --filter label=m2t.instance \
    --format '{{.Label "m2t.instance"}}{{printf "\t"}}{{.State}}{{printf "\t"}}{{.Label "m2t.worktree"}}' 2>/dev/null) ||
    ! volumes=$(docker volume ls --filter label=m2t.instance \
    --format '{{.Label "m2t.instance"}}{{printf "\t"}}{{.Label "m2t.worktree"}}' 2>/dev/null) ||
    ! networks=$(docker network ls --filter label=m2t.instance \
    --format '{{.Label "m2t.instance"}}{{printf "\t"}}{{.Label "m2t.worktree"}}' 2>/dev/null) ||
    ! unit_jobs=$(docker ps -a --filter label=m2t.kind=unit \
    --format '{{.Label "m2t.kind"}}{{printf "\t"}}{{.State}}{{printf "\t"}}{{.Label "m2t.worktree"}}' 2>/dev/null) ||
    ! vendor_jobs=$(docker ps -a --filter label=m2t.kind=vendor-build \
    --format '{{.Label "m2t.kind"}}{{printf "\t"}}{{.State}}' 2>/dev/null) ||
    ! exec_volumes=$(docker volume ls --filter label=m2t.kind=exec \
    --format '{{.Name}}{{printf "\t"}}{{.Label "m2t.kind"}}' 2>/dev/null) ||
    ! cache_volumes=$(docker volume ls --filter label=m2t.kind=vendor \
    --format '{{.Name}}{{printf "\t"}}{{.Label "m2t.kind"}}' 2>/dev/null); then
    m2t_doctor_problem UNKNOWN resources 'Docker inventory unavailable; inspect manually before cleanup.'
    return
  fi
  local exec_caches composer_caches
  if ! exec_caches=$(docker volume ls --filter label=m2t.kind=exec-vendor \
    --format '{{.Name}}{{printf "\t"}}{{.Label "m2t.kind"}}' 2>/dev/null) ||
    ! composer_caches=$(docker volume ls --filter label=m2t.kind=composer-cache \
    --format '{{.Name}}{{printf "\t"}}{{.Label "m2t.kind"}}' 2>/dev/null); then
    m2t_doctor_problem UNKNOWN resources 'Docker inventory unavailable; inspect manually before cleanup.'
    return
  fi
  local -A seen=() running=() busy=() origin=()
  while IFS= read -r row; do
    [[ -n $row ]] || continue
    IFS=$'\t' read -r owner state path refs <<<"$row"
    if [[ -n $refs || ! $owner =~ ^m2t-[a-z0-9-]+$ || ! $state =~ ^(running|exited|created|paused|restarting|dead)$ || $path != /* || $path == *$'\r'* || ( -n ${origin[$owner]:-} && ${origin[$owner]} != "$path" ) ]]; then
      uncertain=$((uncertain + 1)); continue
    fi
    seen["$owner"]=1
    origin["$owner"]=$path
    [[ $state != running ]] || running["$owner"]=1
  done <<<"$containers"
  for row in "$volumes" "$networks"; do
    local entry
    while IFS= read -r entry; do
      [[ -n $entry ]] || continue
      IFS=$'\t' read -r owner path refs <<<"$entry"
      if [[ -n $refs || ! $owner =~ ^m2t-[a-z0-9-]+$ || $path != /* || $path == *$'\r'* || ( -n ${origin[$owner]:-} && ${origin[$owner]} != "$path" ) ]]; then
        uncertain=$((uncertain + 1)); continue
      fi
      seen["$owner"]=1
      origin["$owner"]=$path
    done <<<"$row"
  done
  for owner in "${!seen[@]}"; do
    if [[ -n ${running[$owner]:-} ]]; then
      active=$((active + 1)); continue
    fi
    if [[ -L $root || -L $root/locks ]]; then
      uncertain=$((uncertain + 1)); continue
    fi
    lock_status=0
    m2t_doctor_lock "$root/locks/$owner.lock" || lock_status=$?
    if ((lock_status == 0)); then
      active=$((active + 1))
      busy["$owner"]=1
    else
      uncertain=$((uncertain + 1))
    fi
  done
  # These disposable jobs do not carry an instance label. A vendor build has no
  # worktree label either, so it can only be counted globally, not attributed.
  while IFS= read -r row; do
    [[ -n $row ]] || continue
    IFS=$'\t' read -r kind state path refs <<<"$row"
    if [[ -n $refs || $kind != unit || $path != /* || $path == *$'\r'* || ! $state =~ ^(running|exited|created|paused|restarting|dead)$ ]]; then
      uncertain=$((uncertain + 1)); continue
    fi
    if [[ $state == running ]]; then
      jobs=$((jobs + 1))
      [[ $path != "${M2T_DOCTOR_WORKTREE:-}" ]] || selected_active=$((selected_active + 1))
    else
      uncertain=$((uncertain + 1))
    fi
  done <<<"$unit_jobs"
  while IFS= read -r row; do
    [[ -n $row ]] || continue
    IFS=$'\t' read -r kind state refs <<<"$row"
    if [[ -n $refs || $kind != vendor-build || ! $state =~ ^(running|exited|created|paused|restarting|dead)$ ]]; then
      uncertain=$((uncertain + 1)); continue
    fi
    if [[ $state == running ]]; then
      jobs=$((jobs + 1))
    else
      uncertain=$((uncertain + 1))
    fi
  done <<<"$vendor_jobs"
  if [[ -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
    for owner in "${!seen[@]}"; do
      [[ ${origin[$owner]:-} == "$M2T_DOCTOR_WORKTREE" ]] || continue
      if [[ -n ${running[$owner]:-} || -n ${busy[$owner]:-} ]]; then
        selected_active=$((selected_active + 1))
      else
        # A stopped instance, even with an unlocked lock, is not proven idle.
        selected_uncertain=$((selected_uncertain + 1))
      fi
    done
  fi
  for row in "$cache_volumes" "$exec_caches" "$composer_caches"; do
    while IFS= read -r name; do
      [[ -n $name ]] || continue
      IFS=$'\t' read -r owner kind refs <<<"$name"
      if [[ -n $refs || ! $owner =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ || ( $kind != vendor && $kind != exec-vendor && $kind != composer-cache ) ]]; then
        uncertain=$((uncertain + 1)); continue
      fi
      caches=$((caches + 1))
    done <<<"$row"
  done
  while IFS= read -r row; do
    [[ -n $row ]] || continue
    IFS=$'\t' read -r name kind refs <<<"$row"
    if [[ -n $refs || $kind != exec || ! $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]]; then
      uncertain=$((uncertain + 1)); continue
    fi
    if ! refs=$(docker ps -aq --filter "volume=$name" 2>/dev/null); then
      uncertain=$((uncertain + 1))
    elif [[ -n $refs && ! $refs =~ ^[a-f0-9]+($'\n'[a-f0-9]+)*$ ]]; then
      uncertain=$((uncertain + 1))
    elif [[ -n $refs ]]; then
      attached=$((attached + 1))
    else
      leftovers=$((leftovers + 1))
    fi
  done <<<"$exec_volumes"
  if ((uncertain)); then
    m2t_doctor_problem UNKNOWN resources 'Evidence incomplete; inspect labels, locks and live jobs manually; do not delete.'
  else
    m2t_doctor_line OK resources "Observed active/busy instances: $active; active unit/vendor-build jobs: $jobs; reusable caches: $caches; attached exec volumes: $attached; possible leftovers: $leftovers. Inspect possible leftovers manually; no deletion is proven safe."
  fi
  if [[ -n ${M2T_DOCTOR_WORKTREE:-} ]]; then
    if ((uncertain || selected_uncertain)); then
      m2t_doctor_line UNKNOWN selected-resources 'Project ownership or liveness is incomplete; inspect manually.'
    else
      m2t_doctor_line OK selected-resources "Observed active instances/unit jobs in selected worktree: $selected_active; vendor builds cannot be attributed; absence does not prove cleanup eligibility."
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
  fi
  if [[ -z $worktree ]]; then
    m2t_doctor_line N/A composer-auth 'No Magento checkout; credential presence not checked.'
  elif [[ -n ${COMPOSER_AUTH:-} ]]; then
    m2t_doctor_line OK composer-auth 'Environment credential present; validity not tested.'
  elif [[ -n ${M2T_COMPOSER_AUTH_FILE:-} && -f $M2T_COMPOSER_AUTH_FILE && -r $M2T_COMPOSER_AUTH_FILE ]]; then
    m2t_doctor_line OK composer-auth 'Credential file readable; validity not tested.'
  else
    m2t_doctor_line WARN composer-auth 'No readable credential source; supply credentials if a vendor build is needed.'
  fi
  if ((M2T_DOCTOR_FAILED)); then
    m2t_doctor_line FAIL summary 'Essential checks failed or are inconclusive; follow the safe actions above.'
    return "$M2T_EX_CONFIG"
  fi
  m2t_doctor_line OK summary 'Essential checks healthy; observations are not cleanup authorization.'
}
