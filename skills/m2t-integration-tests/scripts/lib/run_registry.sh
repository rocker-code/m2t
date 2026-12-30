# shellcheck shell=bash
# Private host telemetry. Never source records or evaluate their contents.
# All entry points used by test commands are guarded: telemetry cannot own the
# command's status. Queries, in contrast, fail closed on incomplete evidence.
# R mutations inside publication/update subshells are intentionally persisted
# through record_write; callers reload the private record under update.lock.
# shellcheck disable=SC2030,SC2031
declare -gA R=() M2T_RUN_TAGS=()
declare -ga M2T_RUN_EXACT_OUTPUTS=()

m2t_run_now() { m2t_clock_utc; }

m2t_run_json_string() {
  local value=$1 char code i LC_ALL=C
  printf '"'
  for ((i=0; i<${#value}; i++)); do
    char=${value:i:1}
    case $char in
      '"') printf '%s' '\"' ;; \\) printf '%s' "\\\\" ;;
      *) printf -v code '%d' "'$char"
         if ((code < 32)); then printf '\\u%04x' "$code"; else printf '%s' "$char"; fi ;;
    esac
  done
  printf '"'
}

m2t_run_nullable() {
  if [[ -n $1 ]]; then m2t_run_json_string "$1"; else printf null; fi
}

m2t_run_pid_ticks() {
  local stat
  [[ $1 =~ ^[1-9][0-9]*$ ]] || return 1
  IFS= read -r stat <"/proc/$1/stat" 2>/dev/null || return 1
  # comm may contain spaces and parentheses; everything after the last ') '
  # starts at field 3, so starttime (22) is the twentieth remaining field.
  stat=${stat##*) }
  local fields
  read -r -a fields <<<"$stat"
  [[ ${fields[0]:-} != Z && ${fields[19]:-} =~ ^[0-9]+$ ]] || return 1
  printf '%s' "${fields[19]}"
}

m2t_run_root() { printf '%s/m2t/runs' "${XDG_STATE_HOME:-$HOME/.local/state}"; }

m2t_run_id_valid() { [[ $1 =~ ^run-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}$ ]]; }

# R stores private NUL-framed values, not shell code. JSON object fields are
# generated internally and stored as such; neither a query nor finalize evals them.
m2t_run_record_read() {
  local dir=$1 key value
  [[ -d $dir && ! -L $dir && -f $dir/record && ! -L $dir/record ]] || return 1
  R=()
  while IFS= read -r -d '' key; do
    IFS= read -r -d '' value || return 1
    [[ $key =~ ^[a-z_]+$ && ! -v R[$key] ]] || return 1
    R[$key]=$value
  done <"$dir/record"
  m2t_run_id_valid "${R[run_id]:-}" && [[ ${R[terminal]:-} == true || ${R[terminal]:-} == false ]]
}

m2t_run_record_write() {
  local dir=$1 key temporary="$1/record.$BASHPID"
  (
    umask 077
    for key in "${!R[@]}"; do printf '%s\0%s\0' "$key" "${R[$key]}"; done >"$temporary" &&
      mv -f -- "$temporary" "$dir/record"
  )
}

m2t_run_render() {
  local key comma=
  printf '{"schema":"m2t.run","schema_version":1'
  for key in run_id kind state; do printf ',"%s":' "$key"; m2t_run_json_string "${R[$key]}"; done
  printf ',"terminal":%s,"phase":' "${R[terminal]}"; m2t_run_nullable "${R[phase]:-}"
  printf ',"exit_code":%s' "${R[exit_code]:-null}"
  printf ',"times":{"created_at":'; m2t_run_json_string "${R[created_at]}"
  printf ',"running_at":'; m2t_run_nullable "${R[running_at]:-}"
  printf ',"finished_at":'; m2t_run_nullable "${R[finished_at]:-}"
  printf ',"duration_ms":%s}' "${R[duration_ms]:-null}"
  printf ',"verification":{"verified_at":'; m2t_run_json_string "${R[verified_at]}"
  printf ',"source":'; m2t_run_json_string "${R[source]}"
  printf ',"runner":'; m2t_run_nullable "${R[runner]:-}"
  printf ',"reason":'; m2t_run_nullable "${R[verification_reason]:-}"; printf '}'
  printf ',"process":{"host":'; m2t_run_nullable "${R[host]:-}"
  printf ',"pid":%s,"pid_start_ticks":' "${R[pid]:-null}"; m2t_run_nullable "${R[ticks]:-}"
  printf ',"instance":'; m2t_run_nullable "${R[instance]:-}"
  printf ',"sandbox_id":'; m2t_run_nullable "${R[sandbox_id]:-}"; printf '}'
  for key in code selection environment tags counts artifacts exports; do
    printf ',"%s":%s' "$key" "${R[$key]:-null}"
  done
  printf '}\n'
}

# Called under the separate update lock. Publication is fail closed: if the
# manifest rename fails after JSON replacement, verification sees a mismatch.
m2t_run_publish() {
  local dir=$1 file temporary="$1/.publish.$BASHPID"
  (
    umask 077
    m2t_run_record_write "$dir" &&
      m2t_run_render >"$temporary.json" &&
      mv -f -- "$temporary.json" "$dir/run.json" || exit 1
    # A growing log is not an integrity boundary. Only a witnessed final record
    # can have a complete manifest (verify explicitly rejects provisional runs).
    (
      cd "$dir" || exit 1
      sha256sum run.json || exit 1
      if [[ ${R[terminal]} == true ]]; then
        for file in output.log junit.xml timings.tsv; do
          [[ ! -f $file || -L $file ]] || sha256sum "$file" || exit 1
        done
      fi
    ) >"$temporary.sums" && mv -f -- "$temporary.sums" "$dir/SHA256SUMS"
  )
}

m2t_run_artifacts() {
  local dir=$1 partial=${2:-false} include_logs=${3:-true} include_reports=${4:-true} file kind sensitive bytes hash comma='' excluded artifact_partial
  printf '['
  for file in output.log junit.xml timings.tsv; do
    case $file in output.log) kind=log; sensitive=true ;; junit.xml) kind=junit; sensitive=true ;; *) kind=timings; sensitive=false ;; esac
    excluded=false artifact_partial=$partial
    if [[ ( $file == output.log && $include_logs == false ) || ( $file == junit.xml && $include_reports == false ) ]]; then
      excluded=true artifact_partial=false
    fi
    printf '%s{"name":"%s","kind":"%s","sensitive":%s,"partial":%s' "$comma" "$file" "$kind" "$sensitive" "$artifact_partial"
    if [[ $excluded == true ]]; then
      printf ',"status":"excluded","bytes":null,"sha256":null,"reason":"excluded by export policy"}'
    elif [[ -f $dir/$file && ! -L $dir/$file ]] && bytes=$(stat -c %s -- "$dir/$file") && hash=$(sha256sum <"$dir/$file"); then
      printf ',"status":"present","bytes":%s,"sha256":"%s","reason":null}' "$bytes" "${hash%% *}"
    else
      printf ',"status":"absent","bytes":null,"sha256":null,"reason":"not produced or unverified"}'
    fi
    comma=,
  done
  printf ']'
}

m2t_run_tag() {
  local tag=$1 key=${1%%=*} value=${1#*=}
  [[ $tag == *=* && ( $key == workflow_run || $key == issue || $key == stage ) &&
    $value =~ ^[A-Za-z0-9][A-Za-z0-9._:/#@+=-]{0,255}$ && ! -v M2T_RUN_TAGS[$key] ]] \
    || m2t_die "$M2T_EX_USAGE" 'invalid or duplicate --tag (use workflow_run, issue, stage and a safe identifier)'
  # Identifiers are not a channel for credentials, even if their bytes match
  # the general safe alphabet.
  [[ ! $value =~ (gh[pousr]_|github_pat_|sk_live_|AKIA|Bearer|password|secret|token=) ]] \
    || m2t_die "$M2T_EX_USAGE" 'secret-looking --tag value rejected'
  M2T_RUN_TAGS[$key]=$value
}

m2t_run_tags_json() {
  local key comma=
  printf '{'
  for key in workflow_run issue stage; do
    [[ -v M2T_RUN_TAGS[$key] ]] || continue
    printf '%s"%s":' "$comma" "$key"; m2t_run_json_string "${M2T_RUN_TAGS[$key]}"; comma=,
  done
  printf '}'
}

m2t_run_selection_json() {
  local config=$1 adapter=$2 arg prev='' comma=
  shift 2
  printf '{"args":['
  for arg in "$@"; do
    printf '%s' "$comma"
    if m2t_run_runtime_path "$arg" || m2t_run_runtime_path "${arg#"${M2T_MAGENTO_ROOT:-src}/"}"; then
      m2t_run_json_string '[redacted]'
    elif [[ $prev == --filter && $arg =~ ^[A-Za-z_][A-Za-z0-9_\\]{0,127}$ ]]; then
      m2t_run_json_string "$arg"
    elif [[ $arg =~ ^--[a-zA-Z][a-zA-Z-]*$ ]]; then
      m2t_run_json_string "$arg"
    elif [[ $arg != /* && $arg != *..* && $arg =~ ^[A-Za-z0-9_./*?\\-]+$ && $arg == *.php* ]]; then
      m2t_run_json_string "$arg"
    else
      m2t_run_json_string '[redacted]'
    fi
    prev=$arg; comma=,
  done
  printf '],"config":'
  local selected=${M2T_INTEGRATION_XML:-}
  if [[ ${R[kind]} == graphql ]]; then selected=${M2T_GRAPHQL_XML:-}; fi
  if [[ -z $config ]]; then
    printf null
  elif [[ $config == "$selected" && $config != /* && /$config/ != */../* && $config == *.xml* ]]; then
    m2t_run_json_string "$config"
  else
    m2t_run_json_string '[redacted]'
  fi
  printf ',"adapter":'; m2t_run_nullable "$adapter"; printf '}'
}

# Application-relative exclusions shared by selection and Git capture.
M2T_RUN_RUNTIME=(.git vendor generated var dev/tests/integration/tmp app/etc/env.php
  auth.json .env nginx.conf dev/tests/integration/etc/install-config-mysql.php
  dev/tests/api-functional/config/install-config-mysql.php)

m2t_run_excludes_test_modules() {
  [[ ${R[kind]:-integration} == integration &&
    ! -f $1/${M2T_MAGENTO_ROOT:-src}/app/code/Magento/Store/etc/module.xml ]]
}

m2t_run_runtime_path() {
  local path=$1 skip
  for skip in "${M2T_RUN_RUNTIME[@]}"; do
    [[ $path != "$skip" && $path != "$skip/"* ]] || return 0
  done
  [[ $path == app/code/Magento || $path == app/code/Magento/* ]] &&
    m2t_run_excludes_test_modules "${M2T_WORKTREE:-}"
}

# Git has already restricted the inventory to the two snapshot sources.
m2t_run_excluded() {
  local path=$1 output
  for output in "${M2T_RUN_EXACT_OUTPUTS[@]}"; do [[ $path != "$output" ]] || return 0; done
  return 1
}

m2t_run_decode_outputs() {
  local encoded escaped decoded i
  local -a entries=()
  M2T_RUN_EXACT_OUTPUTS=()
  IFS=, read -r -a entries <<<"${R[output_hex]:-}"
  for encoded in "${entries[@]}"; do
    [[ -n $encoded && $encoded =~ ^([a-f0-9]{2})+$ ]] || continue
    escaped=
    for ((i=0; i<${#encoded}; i+=2)); do escaped+="\\x${encoded:i:2}"; done
    printf -v decoded '%b' "$escaped"
    M2T_RUN_EXACT_OUTPUTS+=("$decoded")
  done
}

m2t_run_remote() {
  local remote=$1
  case $remote in
    https://*|http://*|ssh://*)
      [[ $remote != *'?'* && $remote != *'#'* && $remote != *$'\n'* && $remote != *$'\r'* ]] || return 0
      local scheme=${remote%%://*} rest=${remote#*://}
      rest=${rest##*@}
      [[ $rest =~ ^[A-Za-z0-9.-]+(:[0-9]{1,5})?/[A-Za-z0-9_./-]+$ ]] || return 0
      printf '%s://%s' "$scheme" "$rest" ;;
    git@*:* )
      [[ $remote =~ ^git@([A-Za-z0-9.-]+):([A-Za-z0-9_./-]+)$ ]] || return 0
      printf 'ssh://%s/%s' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" ;;
  esac
}

# Query project inputs separately: Git applies exclusions after inclusions,
# so an application at "." would otherwise lose .m2t/config.json.
m2t_run_git_snapshot() {
  GIT_OPTIONAL_LOCKS=0 "${git[@]}" "$@" -- "${scope[@]}" &&
    GIT_OPTIONAL_LOCKS=0 "${git[@]}" "$@" -- "${private_inputs[@]}"
}

# Fingerprint uses read-only Git and filesystem operations, NUL framing and
# mode/stage-aware index entries. Scratch files are never in the checkout.
m2t_run_fingerprint_capture() {
  local worktree=$1 scratch started head_after index_before index_after status entry path old mode hash
  local -a git=(git --no-optional-locks -C "$worktree")
  # Decode at most the two declared outputs once, not via od/tr per Git path.
  m2t_run_decode_outputs
  # Exclude runtime inputs in Git itself as well as the byte-hashing loop:
  # unrestricted `git status` can otherwise read a tracked runtime secret to
  # refresh its stat/content comparison, even when we later discard its path.
  local root=${M2T_MAGENTO_ROOT:-src} prefix skip
  prefix=$root/
  [[ $root != . ]] || prefix=''
  local -a scope=("$root") private_inputs=(.m2t/config.json) extra=()
  IFS=: read -ra extra <<<"${M2T_SNAPSHOT_SKIP:-}"
  if m2t_run_excludes_test_modules "$worktree"; then extra+=(app/code/Magento); fi
  for skip in "${M2T_RUN_RUNTIME[@]}" "${extra[@]}"; do
    scope+=(":(exclude,literal)$prefix$skip")
  done
  if [[ ${R[kind]:-integration} == graphql ]]; then
    private_inputs+=("${M2T_GRAPHQL_DUMP:-db/dump.sql}" "${M2T_GRAPHQL_TEMPLATE:-.m2t/templates/env.php.template}")
  fi
  F_IDENTITY=unavailable F_REASON=git-unavailable F_HEAD='' F_BRANCH='' F_REPOSITORY='' F_FINGERPRINT='' F_CHANGED=0 F_MS=0
  F_CLOCK_FAILED=false
  started=$(m2t_clock_ms) || { F_CLOCK_FAILED=true; return 1; }
  command -v git >/dev/null 2>&1 || return 0
  # Porcelain paths are always relative to the repository root. Never open
  # them against a nested project or a different ambient Git worktree.
  [[ $(GIT_OPTIONAL_LOCKS=0 "${git[@]}" rev-parse --show-toplevel 2>/dev/null) == "$worktree" ]] \
    || { F_REASON='git-root-mismatch'; return 0; }
  F_HEAD=$(GIT_OPTIONAL_LOCKS=0 "${git[@]}" rev-parse --verify HEAD 2>/dev/null) || { F_REASON=no-git-head; return 0; }
  [[ $F_HEAD =~ ^[a-f0-9]{40,64}$ ]] || { F_HEAD=''; F_REASON=no-git-head; return 0; }
  F_BRANCH=$(GIT_OPTIONAL_LOCKS=0 "${git[@]}" symbolic-ref --short -q HEAD 2>/dev/null) || F_BRANCH=
  F_REPOSITORY=$(GIT_OPTIONAL_LOCKS=0 "${git[@]}" remote get-url origin 2>/dev/null) || F_REPOSITORY=
  F_REPOSITORY=$(m2t_run_remote "$F_REPOSITORY")
  scratch=$(mktemp -d "${M2T_TMP:-${TMPDIR:-/tmp}}/identity.XXXXXX") || return 1
  if ! m2t_run_git_snapshot ls-files --stage -z >"$scratch/index" 2>/dev/null ||
     ! m2t_run_git_snapshot status --porcelain=v1 -z --untracked-files=all >"$scratch/status" 2>/dev/null ||
     ! m2t_run_git_snapshot ls-files -v -z >"$scratch/flags" 2>/dev/null ||
     ! m2t_run_git_snapshot ls-files --others --exclude-standard -z >"$scratch/untracked" 2>/dev/null ||
     ! m2t_run_git_snapshot ls-files --others --ignored --exclude-standard -z >"$scratch/ignored" 2>/dev/null; then
    F_REASON='git-read-failed'; rm -rf -- "$scratch"; return 0
  fi
  index_before=$(sha256sum <"$scratch/index") || { rm -rf -- "$scratch"; return 1; }
  F_IDENTITY=clean F_REASON=
  while IFS= read -r -d '' entry; do
    if [[ ${entry:0:1} == [a-zS] ]]; then
      F_IDENTITY=unavailable F_REASON=unmonitored-index-input
      break
    fi
  done <"$scratch/flags"
  while IFS= read -r -d '' path; do
    m2t_run_excluded "$path" && continue
    F_IDENTITY=unavailable F_REASON=ignored-copied-input
    break
  done <"$scratch/ignored"
  if [[ $F_IDENTITY != unavailable ]]; then
    printf '%s\0' "$F_HEAD" >"$scratch/canonical" || return 1
    while IFS= read -r -d '' entry; do
      status=${entry:0:2}; path=${entry:3}; old=
      if [[ $status == *R* || $status == *C* ]]; then IFS= read -r -d '' old <&3 || { F_IDENTITY=unavailable; F_REASON='git-read-failed'; break; }; fi
      if m2t_run_excluded "$path"; then
        [[ -z $old ]] && continue
        m2t_run_excluded "$old" && continue
      fi
      F_CHANGED=$((F_CHANGED + 1)); F_IDENTITY=dirty
      printf '%s\0%s\0%s\0' "$status" "$path" "$old" >>"$scratch/canonical" || return 1
      m2t_run_excluded "$path" || printf '%s\0' "$path" >>"$scratch/paths" || return 1
      [[ -z $old ]] || m2t_run_excluded "$old" || printf '%s\0' "$old" >>"$scratch/paths" || return 1
    done 3<"$scratch/status" <&3
    # Index entries cover staged-only changes, including changes whose working
    # bytes happen to match HEAD. All files are framed by name, mode and hash.
    while IFS= read -r -d '' entry; do
      path=${entry#*$'\t'}
      m2t_run_excluded "$path" && continue
      printf 'index\0%s\0' "$entry" >>"$scratch/canonical" || return 1
    done <"$scratch/index"
    while IFS= read -r -d '' path; do
      m2t_run_excluded "$path" && continue
      printf '%s\0' "$path" >>"$scratch/paths" || return 1
    done <"$scratch/untracked"
    if [[ -f $scratch/paths ]]; then
      sort -zu "$scratch/paths" >"$scratch/sorted" || return 1
      while IFS= read -r -d '' path; do
        if [[ -L $worktree/$path ]]; then
          mode=symlink; hash=$(readlink -z -- "$worktree/$path" | sha256sum) || { F_IDENTITY=unavailable; F_REASON=input-unreadable; break; }
        elif [[ -f $worktree/$path ]]; then
          mode=$(stat -c %a -- "$worktree/$path") || { F_IDENTITY=unavailable; F_REASON=input-unreadable; break; }
          hash=$(sha256sum <"$worktree/$path") || { F_IDENTITY=unavailable; F_REASON=input-unreadable; break; }
        elif [[ ! -e $worktree/$path ]]; then mode=deleted; hash=;
        else F_IDENTITY=unavailable; F_REASON=unsupported-input; break
        fi
        printf 'file\0%s\0%s\0%s\0' "$path" "$mode" "${hash%% *}" >>"$scratch/canonical" || return 1
      done <"$scratch/sorted"
    fi
    if [[ $F_IDENTITY != unavailable ]]; then
      hash=$(sha256sum <"$scratch/canonical") || return 1
      F_FINGERPRINT=sha256:${hash%% *}
    fi
  fi
  head_after=$(GIT_OPTIONAL_LOCKS=0 "${git[@]}" rev-parse --verify HEAD 2>/dev/null) || head_after=
  index_after=$(m2t_run_git_snapshot ls-files --stage -z 2>/dev/null | sha256sum) || index_after=
  if [[ $head_after != "$F_HEAD" || $index_after != "$index_before" ]]; then F_IDENTITY=ambiguous; F_REASON='git-changed-during-capture'; fi
  local finished
  if ! finished=$(m2t_clock_ms) || ! F_MS=$(m2t_clock_elapsed "$started" "$finished"); then
    F_CLOCK_FAILED=true; rm -rf -- "$scratch"; return 1
  fi
  rm -rf -- "$scratch"
}

m2t_run_code_json() {
  local key
  printf '{'
  for key in repository worktree head branch; do
    [[ $key == repository ]] || printf ','
    printf '"%s":' "$key"; m2t_run_nullable "${R[$key]:-}"
  done
  printf ',"identity":'; m2t_run_json_string "${R[identity]:-unavailable}"
  printf ',"fingerprint":'; m2t_run_nullable "${R[fingerprint]:-}"
  printf ',"fingerprint_after_snapshot":'; m2t_run_nullable "${R[fingerprint_after_snapshot]:-}"
  printf ',"changed_paths":%s,"capture_ms":%s,"reason":' "${R[changed_paths]:-0}" "${R[capture_ms]:-0}"
  m2t_run_nullable "${R[identity_reason]:-}"; printf '}'
}

m2t_run_identity_update() {
  local when=$1
  m2t_run_fingerprint_capture "${R[worktree]}" || return 1
  if [[ $when == before ]]; then
    R[head]=$F_HEAD R[branch]=$F_BRANCH R[repository]=$F_REPOSITORY R[identity]=$F_IDENTITY
    R[fingerprint]=$F_FINGERPRINT R[identity_reason]=$F_REASON R[changed_paths]=$F_CHANGED R[capture_ms]=$F_MS
  else
    [[ $when != snapshot ]] || R[fingerprint_after_snapshot]=$F_FINGERPRINT
    if [[ ${R[identity]} == unavailable || $F_IDENTITY == unavailable ]]; then
      R[identity]=unavailable R[identity_reason]=${F_REASON:-identity-unavailable}
    elif [[ ${R[fingerprint]} != "$F_FINGERPRINT" || $F_IDENTITY == ambiguous ]]; then
      R[identity]=ambiguous R[identity_reason]=code-changed
    fi
  fi
  R[code]=$(m2t_run_code_json)
}

m2t_run_output_scope() {
  local output path encoded
  R[output_hex]=
  for output in "$@"; do
    [[ -n $output ]] || continue
    path=$(realpath -m -- "$output") || return 1
    [[ $path == "${R[worktree]}/"* && ! -e $path && ! -L $output ]] || continue
    path=${path#"${R[worktree]}/"}
    # A deleted tracked/staged file is still an input, not a new output.
    if git --no-optional-locks -C "${R[worktree]}" ls-files --error-unmatch -- "$path" >/dev/null 2>&1; then continue; fi
    encoded=$(printf '%s' "$path" | od -An -v -tx1 | tr -d ' \n') || return 1
    R[output_hex]+=${R[output_hex]:+,}$encoded
  done
}

m2t_run_environment_json() {
  local key value comma='' image=${M2T_RUNNER_IMAGE:-} image_id=${M2T_RUNNER_IMAGE_ID:-} vendor=${M2T_VENDOR_KEY:-}
  [[ $image =~ ^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,255}$ && $image != *://* && $image != *token* && $image != *secret* ]] || image=
  [[ $image_id =~ ^sha256:[a-f0-9]{64}$ ]] || image_id=
  [[ $vendor =~ ^[a-zA-Z0-9._-]{1,128}$ ]] || vendor=
  printf '{"runner_image":'; m2t_run_nullable "$image"
  printf ',"runner_image_id":'; m2t_run_nullable "$image_id"
  printf ',"vendor_key":'; m2t_run_nullable "$vendor"
  printf ',"settings":{'
  for key in M2T_PHP_MEMORY_LIMIT M2T_OPCACHE_CLI M2T_STARTUP_TIMEOUT M2T_DB_IMAGE M2T_AMQP_IMAGE M2T_DB_TMPFS_SIZE M2T_RUNNER_IMAGE; do
    value=${!key:-}
    [[ -n $value && $value =~ ^[A-Za-z0-9._:/-]{1,200}$ && $value != *'@'* && $value != *'token'* && $value != *'secret'* ]] || continue
    printf '%s"%s":' "$comma" "$key"; m2t_run_json_string "$value"; comma=,
  done
  printf '},"search":%s}' "${M2T_SEARCH_EVIDENCE:-null}"
}

m2t_run_init_record() {
  local id=$1 kind=$2 config=$3 adapter=$4 junit=$5 timings=$6 host_pid=$BASHPID
  shift 6
  R=()
  R[run_id]=$id R[kind]=$kind R[state]=preparing R[terminal]=false R[phase]=prerequisites
  R[created_at]=$(m2t_run_now) || return 1
  R[verified_at]=$(m2t_run_now) || return 1
  # Measurement failure is not a functional failure. UTC record timestamps
  # remain mandatory, but a broken duration clock must not prevent a run.
  R[created_ms]=$(m2t_clock_ms) || R[created_ms]=
  R[source]=host-process R[pid]=$host_pid R[ticks]=$(m2t_run_pid_ticks "$host_pid")
  R[host]=$(hostname) R[instance]=${M2T_INSTANCE:-} R[sandbox_id]=${M2T_SANDBOX_ID:-}
  R[worktree]=$M2T_WORKTREE R[junit_destination]=$junit R[timings_destination]=$timings
  R[selection]=$(m2t_run_selection_json "$config" "$adapter" "$@")
  R[tags]=$(m2t_run_tags_json) R[environment]=$(m2t_run_environment_json)
  R[counts]=null R[junit_written]=false R[timings_written]=false
  R[exports]=$(m2t_run_exports_json)
  m2t_run_output_scope "$junit" "$timings" || return 1
  if ! m2t_run_identity_update before; then
    [[ ${F_CLOCK_FAILED:-false} == true ]] || return 1
    R[identity]=unavailable R[identity_reason]=clock-unavailable
    R[code]=$(m2t_run_code_json)
  fi
}

m2t_run_exports_json() {
  printf '{"junit":{"path":'; m2t_run_nullable "${R[junit_destination]:-}"
  printf ',"written":%s},"timings":{"path":' "${R[junit_written]:-false}"
  m2t_run_nullable "${R[timings_destination]:-}"
  printf ',"written":%s}}' "${R[timings_written]:-false}"
}

m2t_run_begin_setup() {
  local kind=$1 config=$2 adapter=$3 junit=$4 timings=$5 root id dir attempt random created=false
  shift 5
  root=$(m2t_run_root) || return 1
  [[ ! -L $root ]] || return 1
  (umask 077; mkdir -p -- "$root") || return 1
  for ((attempt=0; attempt<5; attempt++)); do
    random=$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n') || return 1
    id=run-$(date -u +%Y%m%dT%H%M%SZ)-$random
    dir=$root/$id
    if (umask 077; mkdir -- "$dir") 2>/dev/null; then created=true; break; fi
  done
  [[ $created == true && -d $dir && ! -L $dir ]] || return 1
  { exec {M2T_RUN_LOCK}>"$dir/lock"; } 2>/dev/null || return 1
  chmod 600 "$dir/lock" || return 1
  flock -n "$M2T_RUN_LOCK" || return 1
  m2t_run_init_record "$id" "$kind" "$config" "$adapter" "$junit" "$timings" "$@" || return 1
  (umask 077; : >"$dir/output.log"; printf 'phase\tseconds\texit_code\n' >"$dir/timings.tsv"; : >"$dir/update.lock") || return 1
  R[artifacts]=$(m2t_run_artifacts "$dir") || return 1
  m2t_run_publish "$dir" || return 1
  M2T_RUN_DIR=$dir M2T_RUN_ID=$id M2T_RUN_OWNER=$BASHPID M2T_RUN_TIMING_FILE=$dir/timings.tsv
  export M2T_RUN_ID
}

m2t_run_begin() {
  # Do not wrap the test command itself in a conditional or disable errexit
  # globally. Only this telemetry helper runs in a guarded context.
  unset M2T_RUN_FAILURE_STAGE_STATUS M2T_RUN_PHP_MEMORY
  if ! m2t_run_begin_setup "$@"; then
    [[ -z ${M2T_RUN_LOCK:-} ]] || { exec {M2T_RUN_LOCK}>&-; }
    unset M2T_RUN_ID M2T_RUN_DIR M2T_RUN_TIMING_FILE M2T_RUN_LOCK
    m2t_die "$M2T_EX_CONFIG" 'run log unavailable; command not started'
  fi
  m2t_log "run $M2T_RUN_ID"
  trap 'exit 130' INT TERM
  exec {M2T_RUN_STDOUT}>&1 {M2T_RUN_STDERR}>&2
  # The writer's exit status is checked after closing both pipe ends. Never
  # forward operational bytes to the caller, including on a write failure.
  exec > >(exec tee --ignore-interrupts --output-error=exit -a "$M2T_RUN_DIR/output.log" >/dev/null 2>&"$M2T_RUN_STDERR")
  M2T_RUN_TEE_OUT=$!
  exec 2> >(exec tee --ignore-interrupts --output-error=exit -a "$M2T_RUN_DIR/output.log" >/dev/null 2>&"$M2T_RUN_STDERR")
  M2T_RUN_TEE_ERR=$!
  return 0
}

m2t_run_update() {
  local event=$1 dir=${M2T_RUN_DIR:-}
  [[ -n $dir && ${M2T_RUN_OWNER:-} == "$BASHPID" ]] || return 0
  (
    local update_fd
    [[ ! -L $dir/update.lock ]] || exit 1
    exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" && m2t_run_record_read "$dir" || exit 1
    case $event in
      runtime_selection) R[instance]=$M2T_INSTANCE ;;
      snapshot) m2t_run_identity_update snapshot || exit 1 ;;
      search) : ;;
      running) R[running_at]=$(m2t_run_now) || exit 1; R[state]=running ;;
      phase) R[phase]=$2 ;;
      exported)
        case $2 in junit) R[junit_written]=true ;; timings) R[timings_written]=true ;; *) exit 1 ;; esac
        R[exports]=$(m2t_run_exports_json) ;;
    esac
    R[verified_at]=$(m2t_run_now) || exit 1
    R[source]=host-process R[environment]=$(m2t_run_environment_json)
    m2t_run_publish "$dir"
  ) 2>/dev/null || m2t_warn 'run registry update unavailable'
  return 0
}

# Bounded Docker operations use the recorded instance directly (not Compose
# interpolation requiring the original worktree/vendor to still exist).
m2t_run_runner_exec() {
  local id
  id=$(timeout --kill-after=1 5 docker ps -q --filter "label=m2t.instance=${R[instance]}" \
    --filter label=com.docker.compose.service=runner 2>/dev/null) || return 1
  [[ $id =~ ^[a-f0-9]{12,64}$ ]] || return 1
  timeout --kill-after=1 5 docker exec "$id" "$@" </dev/null
}

m2t_run_tuple() {
  local tuple version run sid ticks extra
  tuple=$(m2t_run_runner_exec cat /m2t/out/run.tuple 2>/dev/null) || return 1
  IFS=$'\t' read -r version run sid ticks extra <<<"$tuple"
  [[ $version == v1 && $run == "${R[run_id]}" && $sid =~ ^[1-9][0-9]*$ && $ticks =~ ^[0-9]+$ && -z $extra ]] || return 1
  printf '%s' "$tuple"
}

m2t_run_collect() {
  local dir=$1 tuple after file source temporary counts
  local count_pattern='^\{"tests":[0-9]+,"assertions":[0-9]+,"failures":[0-9]+,"errors":[0-9]+,"skipped":[0-9]+\}$'
  # Set only after successful sync and host report invalidation, before first
  # runner invocation. Early failures never inspect old runner reports.
  [[ ${R[reports_eligible]:-false} == true ]] || return 0
  tuple=$(m2t_run_tuple) || return 0
  for file in junit.xml timings.tsv; do
    source=$file
    if [[ $file == timings.tsv ]]; then
      [[ ${R[kind]} != graphql ]] || source=graphql-timings.tsv
    fi
    temporary=$dir/.capture.$file.$BASHPID
    if m2t_run_runner_exec cat "/m2t/out/$source" >"$temporary" 2>/dev/null; then
      after=$(m2t_run_tuple) || after=
      if [[ $after == "$tuple" ]]; then
        if [[ $file == junit.xml ]]; then mv -f -- "$temporary" "$dir/$file" || return 1
        else cat "$temporary" >>"$dir/$file" || return 1
        fi
      fi
    fi
    rm -f -- "$temporary" || return 1
  done
  if [[ -s $dir/junit.xml ]]; then
    # Parse in the runner, not on the host. Leaf suites avoid double counting
    # PHPUnit 10's nested suite totals; malformed XML gives null, never zero.
    counts=$(m2t_run_runner_exec php -r '
      libxml_use_internal_errors(true); $x=simplexml_load_file("/m2t/out/junit.xml"); if (!$x) exit(1);
      $s=$x->xpath("//testsuite[not(testsuite)]"); if (!$s) exit(1);
      $c=array_fill_keys(["tests","assertions","failures","errors","skipped"],0);
      foreach($s as $suite) foreach($c as $k=>$_) { if (!isset($suite[$k]) || !ctype_digit((string)$suite[$k])) exit(1); $c[$k]+=(int)$suite[$k]; }
      echo json_encode($c);
    ' 2>/dev/null) || counts=null
    after=$(m2t_run_tuple) || after=
    if [[ $after == "$tuple" && $counts =~ $count_pattern ]]; then
      R[counts]=$counts
    fi
  fi
}

m2t_run_reports_eligible() {
  local dir=${M2T_RUN_DIR:-}
  [[ -n $dir ]] || return 0
  (
    local update_fd
    [[ ! -L $dir/update.lock ]] || exit 1
    exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" && m2t_run_record_read "$dir" || exit 1
    R[reports_eligible]=true
    m2t_run_publish "$dir"
  ) 2>/dev/null || m2t_warn 'run report attribution unavailable'
}

# Called only for direct integration, after the runner returned and while the
# host still owns the instance lock. An old runner can prove it reached
# PHPUnit with its tuple and phase even if it has no measurement.
m2t_run_integration_memory() {
  local status=$1 enabled=$2 tuple phase observation after version limit=- peak=- exhausted=0
  local -A R=([instance]="$M2T_INSTANCE" [run_id]="$M2T_RUN_ID")
  tuple=$(m2t_run_tuple) || return 0
  phase=$(m2t_run_runner_exec head -c 16 /m2t/out/phase 2>/dev/null) || return 0
  [[ $phase == phpunit ]] || return 0
  after=$(m2t_run_tuple) || return 0
  [[ $after == "$tuple" ]] || return 0
  if ((enabled)); then
    observation=$(set -o pipefail; m2t_run_runner_exec head -c 128 /m2t/out/php-memory 2>/dev/null |
      m2t_php_memory_read) || observation=
    after=$(m2t_run_tuple) || after=
    if [[ $after == "$tuple" && -n $observation ]]; then
      IFS=$'\t' read -r version limit peak exhausted <<<"$observation"
    fi
  fi
  case $limit in -1) limit=unlimited ;; -) limit=unavailable ;; *) limit="$limit bytes" ;; esac
  case $peak in -) peak=unavailable ;; *) peak="$peak bytes" ;; esac
  M2T_RUN_PHP_MEMORY=" | PHP memory limit $limit | PHP allocation peak $peak"
  if [[ $exhausted == 1 && $status != 0 ]]; then
    M2T_RUN_PHP_MEMORY+=" | confirmed PHP memory-limit exhaustion"
  fi
}

m2t_run_restore_traps() {
  if [[ -n ${M2T_RUN_DIR:-} ]]; then trap 'exit 130' INT TERM; else trap - INT TERM; fi
}

# Runs only after the private log writers have drained. Keep the summarizer in
# the packaged registry so it runs in source and installed CLIs alike.
m2t_run_summarize_test_memory() {
  python3 -IB - "$@" <<'PY'
import json
import sys


MAX_RECORD = 4096
RANK_SIZE = 5


def frames(stream, prefix):
    while line := stream.readline(MAX_RECORD + 1):
        if line.startswith(prefix):
            yield line[len(prefix):-1] if line.endswith(b"\n") and len(line) <= MAX_RECORD else b""
        while not line.endswith(b"\n") and len(line) == MAX_RECORD + 1:
            line = stream.readline(MAX_RECORD + 1)


def is_bytes(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def summarize(stream, run_id, interrupted):
    prefix = b"M2T_TEST_MEMORY_V1\t" + run_id.encode("ascii") + b"\t"
    ranking = []
    pending = None
    last = measured = 0
    done = False
    partial = interrupted
    for frame in frames(stream, prefix):
        try:
            event, number, *fields = json.loads(frame)
            if not is_bytes(number) or done:
                raise ValueError
            if event == "start":
                test, before = fields
                if (number <= last or not isinstance(test, str) or not test
                        or (before is not None and not is_bytes(before))):
                    raise ValueError
                partial |= pending is not None or number != last + 1
                last = number
                pending = (test, before)
            elif event == "sample" and pending is not None and number == last:
                test, start = pending
                before, after, delta = fields
                if (start is None or before != start or not is_bytes(before) or not is_bytes(after)
                        or type(delta) is not int or delta != after - before):
                    raise ValueError
                pending = None
                measured += 1
                if delta > 0:
                    ranking.append((-delta, number, test, before, after))
                    ranking.sort()
                    del ranking[RANK_SIZE:]
            elif event == "unavailable" and not fields and pending is not None and number == last:
                pending = None
                partial = True
            elif event == "done" and not fields:
                partial |= number != last or pending is not None
                done = True
            else:
                raise ValueError
        except (ValueError, TypeError, RecursionError):
            pending = None
            partial = True

    if not measured and not last:
        state = "unavailable"
    elif partial or not done:
        state = "partial"
    else:
        state = "complete"
    return state, measured, ranking


path, run_id, interrupted = sys.argv[1:]
with open(path, "rb") as stream:
    state, measured, ranking = summarize(stream, run_id, interrupted == "true")
lines = [f"\nM2T test memory: {state} | measured {measured} | PHP allocation bytes"]
for negative_delta, occurrence, test, before, after in ranking:
    lines.append(
        f"M2T test memory rank: +{-negative_delta} bytes | before {before} | after {after}"
        f" | occurrence {occurrence} | {json.dumps(test)}"
    )
if not ranking and state == "complete":
    lines.append("M2T test memory: no positive growth")
with open(path, "a", encoding="ascii") as stream:
    stream.write("\n".join(lines) + "\n")
print(state)
PY
}

m2t_run_finalize() {
  local status=$1 dir=${M2T_RUN_DIR:-} pid i partial=false capture_failure=false result=0
  [[ -n $dir && ${M2T_RUN_OWNER:-} == "$BASHPID" ]] || return 0
  exec 1>&"$M2T_RUN_STDOUT" 2>&"$M2T_RUN_STDERR"
  exec {M2T_RUN_STDOUT}>&- {M2T_RUN_STDERR}>&-
  for pid in "$M2T_RUN_TEE_OUT" "$M2T_RUN_TEE_ERR"; do
    for ((i=0; i<40; i++)); do m2t_run_pid_ticks "$pid" >/dev/null 2>&1 || break; sleep .05; done
    # A forwarder can inherit ignored TERM (including CI signal policy). Once
    # the bounded drain expires, KILL guarantees wait cannot block forever.
    if m2t_run_pid_ticks "$pid" >/dev/null 2>&1; then kill -KILL "$pid" 2>/dev/null || true; partial=true; fi
    if ! wait "$pid" 2>/dev/null; then partial=true; capture_failure=true; fi
  done
  if [[ $partial == true ]]; then capture_failure=true; fi
  if [[ ! -f $dir/output.log || -L $dir/output.log || ! -r $dir/output.log ]]; then
    capture_failure=true; partial=true
  fi
  if [[ $capture_failure == true && $status == 0 ]]; then
    status=$M2T_EX_CONFIG; result=$status
  fi
  if [[ ${M2T_RUN_TEST_MEMORY_ID:-} == "$M2T_RUN_ID" ]]; then
    local memory_state=unavailable memory_partial=$partial
    if [[ $status == 130 || $status == 143 ]]; then memory_partial=true; fi
    if [[ -f $dir/output.log && ! -L $dir/output.log ]]; then
      memory_state=$(m2t_run_summarize_test_memory "$dir/output.log" "$M2T_RUN_ID" "$memory_partial" 2>/dev/null) ||
        memory_state=unavailable
    fi
    printf 'm2t: test memory %s | run %s\n' "$memory_state" "$M2T_RUN_ID" >&2
    unset M2T_RUN_TEST_MEMORY_ID
  fi
  (
    umask 077
    local update_fd
    [[ ! -L $dir/update.lock ]] || exit 1
    exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" && m2t_run_record_read "$dir" || exit 1
    m2t_run_collect "$dir" || partial=true
    if ! m2t_run_identity_update after; then
      [[ ${F_CLOCK_FAILED:-false} == true ]] || exit 1
      R[identity]=unavailable R[identity_reason]=clock-unavailable; R[code]=$(m2t_run_code_json)
    fi
    case $status in 0) R[state]=passed ;; 130) R[state]=interrupted; partial=true ;; *) R[state]=failed ;; esac
    R[finished_at]=$(m2t_run_now) || exit 1
    R[verified_at]=$(m2t_run_now) || exit 1
    local finished
    R[duration_ms]=null
    if [[ -n ${R[created_ms]:-} ]]; then
      finished=$(m2t_clock_ms) && R[duration_ms]=$(m2t_clock_elapsed "${R[created_ms]}" "$finished") || R[duration_ms]=null
    fi
    R[terminal]=true R[exit_code]=$status R[source]=final-record R[runner]='' R[verification_reason]=''
    R[environment]=$(m2t_run_environment_json) R[artifacts]=$(m2t_run_artifacts "$dir" "$partial")
    m2t_run_publish "$dir"
  ) 2>/dev/null || {
    m2t_warn 'run finalization unavailable; use command exit status, not missing evidence'
    if ((status == 0)); then status=$M2T_EX_CONFIG; result=$status; fi
  }
  if [[ $capture_failure == true ]]; then
    m2t_error 'run log capture incomplete or unavailable'
  fi
  if [[ -f $dir/run.json && $capture_failure == false ]] && m2t_run_record_read "$dir" &&
    [[ ${R[terminal]:-} == true && ${R[exit_code]:-} == "$status" ]]; then
    local duration=unavailable count=unavailable
    [[ ${R[duration_ms]:-} =~ ^[0-9]+$ ]] && duration="${R[duration_ms]}ms"
    if [[ ${R[counts]:-} =~ \"tests\":([0-9]+) ]]; then count=${BASH_REMATCH[1]}; fi
    if ((status == 0)); then
      printf 'M2T: passed | run %s | duration %s | tests %s%s\n' \
        "$M2T_RUN_ID" "$duration" "$count" "${M2T_RUN_PHP_MEMORY:-}" >&2
    else
      local stage="${R[phase]:-unknown}"
      if [[ ${M2T_RUN_FAILURE_STAGE_STATUS:-} =~ ^[1-9][0-9]{0,2}$ &&
            ${M2T_RUN_FAILURE_STAGE_STATUS} != "$status" ]]; then
        stage+=" (stage exit $M2T_RUN_FAILURE_STAGE_STATUS)"
      fi
      printf 'M2T: failed | run %s | stage %s | exit %s | duration %s%s | log %s\n' \
        "$M2T_RUN_ID" "$stage" "$status" "$duration" "${M2T_RUN_PHP_MEMORY:-}" "$dir/output.log" >&2
    fi
  else
    m2t_error 'run evidence unavailable; no complete log or verified success can be claimed'
    if ((status == 0)); then status=$M2T_EX_CONFIG; result=$status; fi
  fi
  exec {M2T_RUN_LOCK}>&-
  unset M2T_RUN_DIR M2T_RUN_TIMING_FILE M2T_RUN_FAILURE_STAGE_STATUS M2T_RUN_PHP_MEMORY
  return "$result"
}

m2t_run_reconcile() {
  local dir=$1
  (
    umask 077
    local update_fd life_fd held=false ticks tuple probe probe_status=0
    [[ ! -L $dir/update.lock ]] || exit 1
    exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" && m2t_run_record_read "$dir" || exit 1
    if [[ ${R[terminal]} == true ]]; then
      # A terminal query verifies state from the witnessed final record; do not
      # rewrite its integrity boundary just to refresh the observation time.
      R[verified_at]=$(m2t_run_now) || exit 1
      R[source]=final-record
      m2t_run_render
      exit
    fi
    [[ ! -L $dir/lock ]] || exit 1
    exec {life_fd}>"$dir/lock" || exit 1
    flock -n "$life_fd" || held=true
    ticks=$(m2t_run_pid_ticks "${R[pid]}") || ticks=
    if [[ $held == true && -n $ticks && $ticks == "${R[ticks]}" ]]; then
      R[source]=host-process R[runner]='' R[verification_reason]=''
      [[ ${R[state]} == preparing ]] || R[state]=running
    else
      R[state]=incomplete R[runner]=unverified R[source]=reconciled R[verification_reason]=runner-unverified
      [[ $held != true ]] || R[source]=orphaned-client
      tuple=$(m2t_run_tuple) || tuple=
      if [[ -n $tuple ]]; then
        probe=$(m2t_run_runner_exec bash -c '
          expected=$1
          actual=$(cat /m2t/out/run.tuple) || exit 3
          [[ $actual == "$expected" ]] || exit 3
          IFS=$(printf "\t") read -r version run pid ticks extra <<<"$actual"
          [[ $pid =~ ^[1-9][0-9]*$ ]] || exit 3
          IFS= read -r stat <"/proc/$pid/stat" || exit 3
          stat=${stat##*) }; read -r -a fields <<<"$stat"
          [[ ${fields[0]} != Z && ${fields[3]} == "$pid" && ${fields[19]} == "$ticks" ]] || exit 3
          [[ $(cat /m2t/out/run.tuple) == "$expected" ]] || exit 3
          printf alive
        ' m2t-probe "$tuple" 2>/dev/null) || probe_status=$?
        if [[ $probe_status == 0 && $probe == alive ]]; then
          R[state]=detached R[runner]=alive R[source]=runner-session R[verification_reason]=''
        elif [[ $probe_status == 3 ]]; then
          R[runner]=gone R[verification_reason]=runner-gone
        fi
      fi
      R[exit_code]=null R[finished_at]='' R[duration_ms]=null R[counts]=null
    fi
    R[verified_at]=$(m2t_run_now) || exit 1
    m2t_run_publish "$dir" && m2t_run_render
  )
}
