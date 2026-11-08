# shellcheck shell=bash
# R is an associative array declared by the preceding run_registry library.
declare -gA R

m2t_runs_dir() {
  m2t_run_id_valid "$1" || m2t_die "$M2T_EX_USAGE" 'invalid run ID'
  local dir
  dir=$(m2t_run_root)/$1
  [[ -d $dir && ! -L $dir && -f $dir/record && ! -L $dir/record ]] || m2t_die "$M2T_EX_USAGE" 'unknown run ID'
  printf '%s' "$dir"
}

m2t_runs_summary() {
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s %s\n' \
    "${R[run_id]}" "${R[kind]}" "${R[state]}" "${R[exit_code]:--}" "${R[created_at]}" \
    "${R[duration_ms]:--}" "${R[identity]:-unavailable}" "${R[worktree]:--}" "${R[source]}" "${R[verified_at]}"
}

m2t_cmd_runs() {
  local command=list json=false limit=20 dir id key value count=0 comma='' file verified
  case ${1:-} in show|export|verify|fingerprint) command=$1; shift ;; esac
  case $command in
    verify) (($# == 1)) || m2t_die "$M2T_EX_USAGE" 'runs verify needs a run ID or directory'; m2t_runs_verify "$1"; return ;;
    export) m2t_runs_export "$@"; return ;;
    fingerprint) m2t_runs_fingerprint "$@"; return ;;
    show)
      (($# >= 1)) || m2t_die "$M2T_EX_USAGE" 'runs show needs an ID'
      id=$1; shift; dir=$(m2t_runs_dir "$id") || return
      [[ $# == 0 || ( $# == 1 && $1 == --json ) ]] || m2t_die "$M2T_EX_USAGE" 'runs show accepts only --json'
      file=$M2T_TMP/show.json
      m2t_run_reconcile "$dir" >"$file" || return 1
      if [[ ${1:-} == --json ]]; then cat "$file"; else
        m2t_run_record_read "$dir" || return 1
        verified=$(m2t_run_now) || return 1
        R[verified_at]=$verified
        printf 'RUN\tKIND\tSTATE\tEXIT\tSTART\tDURATION_MS\tIDENTITY\tWORKTREE\tVERIFIED\n'
        m2t_runs_summary
      fi
      return ;;
  esac
  M2T_RUN_TAGS=()
  while (($#)); do
    case $1 in
      --json) json=true ;;
      --limit) (($# >= 2)) && [[ $2 =~ ^[1-9][0-9]{0,5}$ ]] || m2t_die "$M2T_EX_USAGE" 'invalid --limit'; limit=$2; shift ;;
      --tag) (($# >= 2)) || m2t_die "$M2T_EX_USAGE" '--tag needs key=value'; m2t_run_tag "$2"; shift ;;
      *) m2t_die "$M2T_EX_USAGE" "unknown runs option '$1'" ;;
    esac
    shift
  done
  if [[ $json == true ]]; then
    verified=$(m2t_run_now) || return 1
    printf '{"schema":"m2t.run-list","schema_version":1,"verified_at":'; m2t_run_json_string "$verified"; printf ',"runs":['
  else printf 'RUN\tKIND\tSTATE\tEXIT\tSTART\tDURATION_MS\tIDENTITY\tWORKTREE\tVERIFIED\n'
  fi
  local -a dirs=()
  local root
  root=$(m2t_run_root)
  if [[ -d $root && ! -L $root ]]; then
    local entry
    while IFS= read -r -d '' entry; do dirs+=("$root/${entry#* }"); done < <(
      while IFS= read -r -d '' dir; do
        if ! m2t_run_id_valid "${dir##*/}" || ! m2t_run_record_read "$dir"; then continue; fi
        [[ ${R[created_ms]:-} =~ ^[0-9]{1,16}$ ]] || continue
        printf '%020d %s\0' "${R[created_ms]}" "${dir##*/}"
      done < <(find "$root" -mindepth 1 -maxdepth 1 -type d -name 'run-*' -print0) | sort -zr
    )
  fi
  for dir in "${dirs[@]}"; do
    m2t_run_record_read "$dir" || continue
    local matches=true
    for key in "${!M2T_RUN_TAGS[@]}"; do
      value=$(m2t_run_json_string "${M2T_RUN_TAGS[$key]}")
      [[ ${R[tags]} == *\"$key\":$value* ]] || matches=false
    done
    [[ $matches == true ]] || continue
    file=$M2T_TMP/list-$count.json
    m2t_run_reconcile "$dir" >"$file" || return 1
    if [[ $json == true ]]; then printf '%s' "$comma"; cat "$file"; comma=,
    else m2t_run_record_read "$dir" && m2t_runs_summary
    fi
    count=$((count + 1)); ((count < limit)) || break
  done
  [[ $json != true ]] || printf ']}\n'
  return 0
}

m2t_runs_fingerprint() {
  local json=false id='' dir
  while (($#)); do
    case $1 in
      --json) json=true ;;
      --run) (($# >= 2)) || m2t_die "$M2T_EX_USAGE" '--run needs an ID'; id=$2; shift ;;
      *) m2t_die "$M2T_EX_USAGE" 'unknown fingerprint option' ;;
    esac
    shift
  done
  m2t_select_worktree
  R=([kind]=integration [worktree]=$M2T_WORKTREE)
  if [[ -n $id ]]; then
    dir=$(m2t_runs_dir "$id") || return
    m2t_run_record_read "$dir" || return 1
    [[ ${R[worktree]} == "$M2T_WORKTREE" ]] || m2t_die "$M2T_EX_USAGE" '--run belongs to a different worktree'
  fi
  m2t_run_identity_update before || return 1
  if [[ $json == true ]]; then printf '%s\n' "${R[code]}"; else printf '%s\n' "${R[fingerprint]:-unavailable}"; fi
}

# Small strict JSON reader for offline portable verification. No eval, external
# interpreter or Docker dependency. It validates the whole document before any
# schema/artifact field is trusted. Bounded input/depth prevents runaway input.
declare -gA M2T_JSON=() M2T_JSON_TYPE=()
m2t_json_space() {
  while [[ ${J_TEXT:J_POS:1} == ' ' || ${J_TEXT:J_POS:1} == $'\t' || ${J_TEXT:J_POS:1} == $'\r' || ${J_TEXT:J_POS:1} == $'\n' ]]; do J_POS=$((J_POS + 1)); done
}
m2t_json_string_read() {
  local char escape hex decoded
  J_VALUE=
  [[ ${J_TEXT:J_POS:1} == '"' ]] || return 1
  J_POS=$((J_POS + 1))
  while ((J_POS < ${#J_TEXT})); do
    char=${J_TEXT:J_POS:1}; J_POS=$((J_POS + 1))
    case $char in
      '"') return 0 ;;
      \\)
        escape=${J_TEXT:J_POS:1}; J_POS=$((J_POS + 1))
        case $escape in
          '"'|/|\\) J_VALUE+=$escape ;;
          b) J_VALUE+=$'\b' ;; f) J_VALUE+=$'\f' ;; n) J_VALUE+=$'\n' ;; r) J_VALUE+=$'\r' ;; t) J_VALUE+=$'\t' ;;
          u)
            hex=${J_TEXT:J_POS:4}
            [[ $hex =~ ^[a-fA-F0-9]{4}$ && $hex != 0000 && ! $hex =~ ^[dD][89aAbBcCdDeEfF] ]] || return 1
            printf -v decoded '%b' "\\u$hex"; J_VALUE+=$decoded; J_POS=$((J_POS + 4)) ;;
          *) return 1 ;;
        esac ;;
      *) [[ $char > $'\037' ]] || return 1; J_VALUE+=$char ;;
    esac
  done
  return 1
}
m2t_json_value_read() {
  local path=$1 depth=$2 char key escaped index=0 start token slot=${1:-@}
  local -A seen=()
  ((depth < 32)) || return 1
  m2t_json_space
  char=${J_TEXT:J_POS:1}
  case $char in
    '{')
      M2T_JSON_TYPE[$slot]=object; J_POS=$((J_POS + 1)); m2t_json_space
      if [[ ${J_TEXT:J_POS:1} == '}' ]]; then J_POS=$((J_POS + 1)); return 0; fi
      while :; do
        m2t_json_string_read || return 1; key=$J_VALUE
        [[ -n $key && -z ${seen[$key]+present} ]] || return 1; seen[$key]=1
        escaped=${key//\~/~0}; escaped=${escaped//\//~1}
        m2t_json_space; [[ ${J_TEXT:J_POS:1} == : ]] || return 1; J_POS=$((J_POS + 1))
        m2t_json_value_read "$path/$escaped" "$((depth + 1))" || return 1
        m2t_json_space; char=${J_TEXT:J_POS:1}; J_POS=$((J_POS + 1))
        [[ $char != '}' ]] || return 0
        [[ $char == , ]] || return 1; m2t_json_space
      done ;;
    '[')
      M2T_JSON_TYPE[$slot]=array; J_POS=$((J_POS + 1)); m2t_json_space
      if [[ ${J_TEXT:J_POS:1} == ']' ]]; then J_POS=$((J_POS + 1)); M2T_JSON[$slot]=0; return 0; fi
      while :; do
        m2t_json_value_read "$path/$index" "$((depth + 1))" || return 1
        index=$((index + 1)); m2t_json_space; char=${J_TEXT:J_POS:1}; J_POS=$((J_POS + 1))
        if [[ $char == ']' ]]; then M2T_JSON[$slot]=$index; return 0; fi
        [[ $char == , ]] || return 1
      done ;;
    '"') m2t_json_string_read || return 1; M2T_JSON[$slot]=$J_VALUE; M2T_JSON_TYPE[$slot]=string ;;
    *)
      start=$J_POS
      while [[ -n ${J_TEXT:J_POS:1} ]]; do
        case ${J_TEXT:J_POS:1} in [[:space:]]|,|'}'|']') break ;; esac
        J_POS=$((J_POS + 1))
      done
      token=${J_TEXT:start:J_POS-start}
      case $token in true|false) M2T_JSON_TYPE[$slot]=boolean ;; null) M2T_JSON_TYPE[$slot]=null ;;
        *) [[ $token =~ ^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?$ ]] || return 1; M2T_JSON_TYPE[$slot]=number ;;
      esac
      M2T_JSON[$slot]=$token ;;
  esac
}
m2t_json_read() {
  local bytes
  bytes=$(stat -c %s -- "$1") || return 1
  ((bytes > 0 && bytes <= 8388608)) || return 1
  J_TEXT=$(cat -- "$1") || return 1
  J_POS=0 M2T_JSON=() M2T_JSON_TYPE=()
  m2t_json_value_read '' 0 && m2t_json_space && ((J_POS == ${#J_TEXT}))
}

m2t_runs_verify_dir() {
  local dir=$1 line hash name extra actual file index prefix status
  local -A entries=() declared=()
  [[ -d $dir && ! -L $dir && -f $dir/SHA256SUMS && ! -L $dir/SHA256SUMS ]] || { m2t_error 'SHA256SUMS missing or unsafe'; return 1; }
  while IFS= read -r line || [[ -n $line ]]; do
    [[ $line =~ ^([a-f0-9]{64})\ \ (run.json|output.log|junit.xml|timings.tsv)$ ]] || { m2t_error 'unsafe manifest entry'; return 1; }
    hash=${BASH_REMATCH[1]} name=${BASH_REMATCH[2]}
    [[ ! -v entries[$name] ]] || { m2t_error "duplicate manifest entry: $name"; return 1; }
    entries[$name]=$hash
  done <"$dir/SHA256SUMS"
  [[ -v entries[run.json] ]] || { m2t_error 'run.json missing from manifest'; return 1; }
  # Always check metadata first, before parsing it or trusting its references.
  for file in run.json output.log junit.xml timings.tsv; do
    [[ -v entries[$file] ]] || continue
    [[ -f $dir/$file && ! -L $dir/$file ]] || { m2t_error "$file missing or unsafe"; return 1; }
    actual=$(sha256sum <"$dir/$file") || return 1
    [[ ${actual%% *} == "${entries[$file]}" ]] || { m2t_error "$file checksum mismatch"; return 1; }
  done
  m2t_json_read "$dir/run.json" || { m2t_error 'run.json invalid'; return 1; }
  [[ ${M2T_JSON[/schema]:-} == m2t.run && ${M2T_JSON[/schema_version]:-} == 1 &&
    ${M2T_JSON_TYPE[/schema_version]:-} == number && ${M2T_JSON[/terminal]:-} == true &&
    ${M2T_JSON_TYPE[/terminal]:-} == boolean && ${M2T_JSON_TYPE[/artifacts]:-} == array &&
    ${M2T_JSON[/artifacts]:-} == 3 ]] || { m2t_error 'run.json incomplete or unsupported'; return 1; }
  for ((index=0; index<3; index++)); do
    prefix=/artifacts/$index
    name=${M2T_JSON[$prefix/name]:-} status=${M2T_JSON[$prefix/status]:-}
    case $name in output.log|junit.xml|timings.tsv) ;; *) m2t_error 'unsafe artifact name'; return 1 ;; esac
    [[ ! -v declared[$name] ]] || { m2t_error 'duplicate artifact'; return 1; }; declared[$name]=1
    case $status in
      present)
        hash=${M2T_JSON[$prefix/sha256]:-}
        [[ -v entries[$name] && $hash == "${entries[$name]}" && ${M2T_JSON[$prefix/bytes]:-} == "$(stat -c %s "$dir/$name")" ]] \
          || { m2t_error "$name not covered by metadata and manifest"; return 1; } ;;
      absent|excluded) [[ ! -v entries[$name] && ! -e $dir/$name && ! -L $dir/$name ]] || { m2t_error "$name unexpectedly included"; return 1; } ;;
      *) m2t_error 'invalid artifact status'; return 1 ;;
    esac
  done
  m2t_log 'integrity verified (not authenticity or test sufficiency)'
}

m2t_runs_verify() {
  local dir=$1
  if m2t_run_id_valid "$dir"; then dir=$(m2t_runs_dir "$dir") || return; fi
  m2t_runs_verify_dir "$dir"
}

m2t_runs_export() {
  (($# >= 2)) || m2t_die "$M2T_EX_USAGE" 'runs export needs ID and destination'
  local dir destination=$2 include_logs=false include_reports=false file key update_fd resolved current component rendered published partial=false
  dir=$(m2t_runs_dir "$1") || return
  shift 2
  while (($#)); do
    case $1 in --include-logs) include_logs=true ;; --include-reports) include_reports=true ;; *) m2t_die "$M2T_EX_USAGE" 'unknown export option' ;; esac
    shift
  done
  # Walk the lexical absolute destination, rejecting symlinks in ANY component,
  # not just a final symlink that realpath would silently resolve.
  [[ $destination == /* ]] || destination=$PWD/$destination
  current=/
  local -a components=()
  IFS=/ read -r -a components <<<"$destination"
  for component in "${components[@]}"; do
    [[ -n $component ]] || continue
    [[ $component != .. && $component != . ]] || m2t_die "$M2T_EX_USAGE" 'export destination must be canonical'
    current=${current%/}/$component
    [[ ! -L $current ]] || m2t_die "$M2T_EX_USAGE" 'symlink export destination rejected'
  done
  if [[ -e $destination ]]; then
    [[ -d $destination && -z $(find "$destination" -mindepth 1 -maxdepth 1 -print -quit) ]] || m2t_die "$M2T_EX_USAGE" 'export destination must be empty'
  else (umask 077; mkdir -- "$destination") || m2t_die "$M2T_EX_USAGE" 'cannot create export destination'
  fi
  chmod 700 -- "$destination" || return 1
  [[ ! -L $dir/update.lock ]] || return 1
  exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" || return 1
  m2t_runs_verify_dir "$dir" && m2t_run_record_read "$dir" || return 1
  rendered=$(m2t_run_render | sha256sum) && published=$(sha256sum <"$dir/run.json") || return 1
  [[ $rendered == "$published" ]] || { m2t_error 'private record does not match verified run.json'; return 1; }
  [[ $include_logs != true ]] || m2t_warn 'logs are unredacted and sensitive; review before sharing'
  [[ $include_reports != true ]] || m2t_warn 'JUnit is unredacted and sensitive; review before sharing'
  (
    umask 077
    R[host]='' R[worktree]='' R[junit_destination]='' R[timings_destination]=''
    R[code]=$(m2t_run_code_json)
    R[exports]='{"junit":{"path":null,"written":false},"timings":{"path":null,"written":false}}'
    for file in output.log junit.xml timings.tsv; do
      [[ $file != output.log || $include_logs == true ]] || continue
      [[ $file != junit.xml || $include_reports == true ]] || continue
      [[ ! -f $dir/$file ]] || { cp -- "$dir/$file" "$destination/$file" && chmod 600 "$destination/$file"; } || exit 1
    done
    [[ ${R[artifacts]} != *'"partial":true'* ]] || partial=true
    R[artifacts]=$(m2t_run_artifacts "$destination" "$partial" "$include_logs" "$include_reports")
    m2t_run_render >"$destination/run.json" || exit 1
    (cd "$destination" && sha256sum run.json && for file in output.log junit.xml timings.tsv; do [[ ! -f $file ]] || sha256sum "$file" || exit 1; done) >"$destination/SHA256SUMS"
  )
  local status=$?
  exec {update_fd}>&-
  return "$status"
}
