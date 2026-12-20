# shellcheck shell=bash
# Manifest data is parsed by the bounded, duplicate-key-rejecting run reader.
# No project text is evaluated and the simple test grammar is not changed.
declare -ga B_SELECTED=() B_IDS=() B_OPTIONS=()
declare -gA B_FILES=() B_OWNER=()

m2t_batch_invalid() { m2t_die "$M2T_EX_USAGE" "manifest: $*"; }

m2t_batch_text() { [[ -n $1 && ! $1 =~ [[:cntrl:]] ]]; }

m2t_batch_path() {
  local path=$1 component current=$2 ancestor=$2
  local -a components=()
  m2t_batch_text "$path" && [[ $path != /* && $path != -* && $path != */ && $path != *//* ]] || return 1
  while [[ $ancestor != / && -n $ancestor ]]; do
    [[ ! -L $ancestor ]] || return 1
    ancestor=${ancestor%/*}
  done
  IFS=/ read -r -a components <<<"$path"
  for component in "${components[@]}"; do
    [[ $component != . && $component != .. ]] || return 1
    current+=/$component
    [[ ! -L $current ]] || return 1
  done
}

m2t_batch_array() {
  local prefix=$1 index value
  B_VALUES=()
  [[ ${M2T_JSON_TYPE[$prefix]:-} == array && ${M2T_JSON[$prefix]:-0} -gt 0 ]] || m2t_batch_invalid "$prefix must be a nonempty array"
  for ((index=0; index<${M2T_JSON[$prefix]}; index++)); do
    value=${M2T_JSON[$prefix/$index]:-}
    if [[ ${M2T_JSON_TYPE[$prefix/$index]:-} != string ]] || ! m2t_batch_text "$value"; then m2t_batch_invalid "$prefix contains an invalid string"; fi
    B_VALUES+=("$value")
  done
}

# Resolve each pattern separately, retaining duplicates as errors. Shell glob
# expansion never evaluates project text; control characters are rejected.
m2t_batch_expand() {
  local pattern file relative matched skip
  local -a skipped=()
  IFS=: read -ra skipped <<<"$M2T_SNAPSHOT_SKIP"
  local -A seen=()
  B_EXPANDED=()
  for pattern in "$@"; do
    m2t_batch_path "$pattern" "$B_APPLICATION" || m2t_batch_invalid 'unsafe file pattern'
    matched=false
    while IFS= read -r -d '' file; do
      relative=${file#"$B_APPLICATION/"}
      for skip in "${skipped[@]}"; do
        [[ $relative != "$skip" && $relative != "$skip/"* ]] || m2t_batch_invalid 'excluded application path'
      done
      if ! m2t_batch_path "$relative" "$B_APPLICATION" || [[ ! -f $file || $file != *.php ]] ||
        m2t_run_runtime_path "$relative"; then m2t_batch_invalid 'selection must contain regular non-runtime PHP files without symlinks'; fi
      [[ ! -v seen[$relative] ]] || m2t_batch_invalid "duplicate file: $relative"
      seen[$relative]=1; B_EXPANDED+=("$relative"); matched=true
    done < <(
      IFS=; shopt -s nullglob
      # Deliberate glob expansion with word splitting disabled. No eval, and
      # NUL framing preserves whitespace/newlines until validation rejects them.
      # shellcheck disable=SC2206
      matches=( "$B_APPLICATION/"$pattern )
      ((${#matches[@]} == 0)) || printf '%s\0' "${matches[@]}" | LC_ALL=C sort -z
    )
    [[ $matched == true ]] || m2t_batch_invalid "no file matches: $pattern"
  done
  mapfile -d '' -t B_EXPANDED < <(printf '%s\0' "${B_EXPANDED[@]}" | LC_ALL=C sort -z)
}

m2t_batch_strings() {
  local comma='' item
  printf '['
  for item in "$@"; do printf '%s' "$comma"; m2t_run_json_string "$item"; comma=,; done
  printf ']'
}

m2t_batch_manifest() {
  local manifest=$1 key index id prefix option value config='' file comma='' bytes
  local -A assigned=() selected=() ids=()
  B_SELECTED=() B_IDS=() B_FILES=() B_OPTIONS=() B_OWNER=()
  B_APPLICATION=$M2T_WORKTREE
  [[ $M2T_MAGENTO_ROOT == . ]] || B_APPLICATION+=/$M2T_MAGENTO_ROOT
  [[ -d $B_APPLICATION && $(realpath -e -- "$B_APPLICATION") == "$B_APPLICATION" ]] \
    || m2t_batch_invalid 'unsafe Magento directory'
  [[ -f $manifest && ! -L $manifest ]] || m2t_batch_invalid 'missing or unsafe manifest'
  bytes=$(stat -c %s -- "$manifest")
  ((bytes > 0 && bytes <= 8388608)) || m2t_batch_invalid 'manifest size out of bounds'
  # Both commands only read the original file.
  # shellcheck disable=SC2094
  LC_ALL=C tr -d '\000' <"$manifest" | cmp -s - "$manifest" || m2t_batch_invalid 'NUL byte in manifest'
  if ! m2t_json_read "$manifest"; then m2t_batch_invalid 'invalid JSON (size/depth/duplicate keys)'; fi
  key=@
  [[ ${M2T_JSON_TYPE[$key]:-} == object ]] || m2t_batch_invalid 'root must be an object'
  # Every descendant has an allowlisted structural path; object keys cannot
  # smuggle config/report/discovery overrides into PHPUnit.
  for key in "${!M2T_JSON_TYPE[@]}"; do
    case $key in
      @|/schema|/schema_version|/selection|/config|/phpunit|/phpunit/filter|/phpunit/group|/phpunit/exclude_group|/groups) ;;
      *) [[ $key =~ ^/selection/[0-9]+$ || $key =~ ^/phpunit/(group|exclude_group)/[0-9]+$ ||
        $key =~ ^/groups/[0-9]+(/(id|files)(/[0-9]+)?)?$ ]] || m2t_batch_invalid 'unknown field' ;;
    esac
  done
  [[ ${M2T_JSON[/schema]:-} == m2t.test-manifest && ${M2T_JSON_TYPE[/schema]:-} == string &&
    ${M2T_JSON[/schema_version]:-} == 1 && ${M2T_JSON_TYPE[/schema_version]:-} == number ]] || m2t_batch_invalid 'unsupported schema/version'
  [[ ! -v M2T_JSON_TYPE[/phpunit] || ${M2T_JSON_TYPE[/phpunit]} == object ]] || m2t_batch_invalid 'phpunit must be an object'
  for option in filter group exclude_group; do
    prefix=/phpunit/$option
    [[ -v M2T_JSON_TYPE[$prefix] ]] || continue
    if [[ $option == filter ]]; then
      value=${M2T_JSON[$prefix]:-}
      if [[ ${M2T_JSON_TYPE[$prefix]} != string ]] || ! m2t_batch_text "$value"; then m2t_batch_invalid 'invalid filter'; fi
      B_OPTIONS+=(--filter "$value")
    else
      [[ ${M2T_JSON_TYPE[$prefix]} == array ]] || m2t_batch_invalid 'group options must be arrays'
      for ((index=0; index<${M2T_JSON[$prefix]}; index++)); do
        value=${M2T_JSON[$prefix/$index]:-}
        if [[ ${M2T_JSON_TYPE[$prefix/$index]:-} != string ]] || ! m2t_batch_text "$value"; then m2t_batch_invalid 'invalid group option'; fi
        B_OPTIONS+=("--${option//_/-}" "$value")
      done
    fi
  done
  B_FILTER_DIGEST=$(printf '%s\0' "${B_OPTIONS[@]}" | sha256sum); B_FILTER_DIGEST=${B_FILTER_DIGEST%% *}
  if [[ -v M2T_JSON_TYPE[/config] ]]; then
    [[ ${M2T_JSON_TYPE[/config]} == string ]] || m2t_batch_invalid 'config must be a string'
    config=${M2T_JSON[/config]}
  else
    config=$M2T_INTEGRATION_XML
  fi
  m2t_batch_path "$config" "$B_APPLICATION/dev/tests/integration" || m2t_batch_invalid 'unsafe config'
  if m2t_run_runtime_path "dev/tests/integration/$config"; then m2t_batch_invalid 'excluded runtime config'; fi
  if [[ -v M2T_JSON_TYPE[/config] ]]; then
    [[ -f $B_APPLICATION/dev/tests/integration/$config && ( $config == *.xml || $config == *.xml.dist ) ]] \
      || m2t_batch_invalid 'missing or unsafe config'
  fi
  B_CONFIG=$config
  local inputs
  inputs=$(python3 -IB "$M2T_HOME/lib/project.py" batch "$M2T_WORKTREE" "$M2T_CONFIG_DIGEST" "$config") || exit "$?"
  B_CONFIG_DIGEST=${inputs%%:*}
  B_INSTALL_DIGEST=${inputs#*:}
  m2t_batch_array /selection
  m2t_batch_expand "${B_VALUES[@]}"; B_SELECTED=("${B_EXPANDED[@]}")
  for file in "${B_SELECTED[@]}"; do selected[$file]=1; done
  [[ ${M2T_JSON_TYPE[/groups]:-} == array && ${M2T_JSON[/groups]:-0} -gt 0 ]] || m2t_batch_invalid 'groups must be nonempty'
  for ((index=0; index<${M2T_JSON[/groups]}; index++)); do
    prefix=/groups/$index; id=${M2T_JSON[$prefix/id]:-}
    [[ ${M2T_JSON_TYPE[$prefix]:-} == object && ${M2T_JSON_TYPE[$prefix/id]:-} == string &&
      $id =~ ^[a-z][a-z0-9-]{0,63}$ && ! -v ids[$id] ]] || m2t_batch_invalid 'invalid or duplicate group id'
    ids[$id]=1; B_IDS+=("$id")
    m2t_batch_array "$prefix/files"; m2t_batch_expand "${B_VALUES[@]}"
    for file in "${B_EXPANDED[@]}"; do
      [[ -v selected[$file] ]] || m2t_batch_invalid "extra file: $file"
      [[ ! -v assigned[$file] ]] || m2t_batch_invalid "duplicate assignment: $file"
      assigned[$file]=$id B_OWNER[$file]=$id
    done
    B_FILES[$id]=$(m2t_batch_strings "${B_EXPANDED[@]}")
  done
  for file in "${B_SELECTED[@]}"; do [[ -v assigned[$file] ]] || m2t_batch_invalid "omitted file: $file"; done
  # Canonical meaning, not JSON whitespace/key order, owns equivalence. Retain
  # original pattern order as well as the independently resolved partition.
  B_PATTERN_DIGEST=$({
    for prefix in /selection /groups; do
      for key in $(printf '%s\n' "${!M2T_JSON[@]}" | LC_ALL=C sort); do
        [[ $key != "$prefix" && $key != "$prefix/"* ]] || printf '%s\0%s\0' "$key" "${M2T_JSON[$key]}"
      done
    done
  } | sha256sum); B_PATTERN_DIGEST=${B_PATTERN_DIGEST%% *}
  B_SELECTION=$(printf '{"schema":"m2t.batch-selection","schema_version":1,"pattern_digest":"%s","config":' "$B_PATTERN_DIGEST"
    m2t_run_json_string "$B_CONFIG"
    printf ',"project_digest":"%s","install_digest":"%s","magento_root":' "$M2T_CONFIG_DIGEST" "$B_INSTALL_DIGEST"
    m2t_run_json_string "$M2T_MAGENTO_ROOT"
    printf ',"config_digest":"%s","filter_digest":"%s","selected_files":' "$B_CONFIG_DIGEST" "$B_FILTER_DIGEST"
    m2t_batch_strings "${B_SELECTED[@]}"
    printf ',"groups":['
    for id in "${B_IDS[@]}"; do printf '%s{"id":"%s","files":%s}' "$comma" "$id" "${B_FILES[$id]}"; comma=,; done
    printf ']}')
  ((${#B_SELECTION} <= 8388608)) || m2t_batch_invalid 'expanded selection too large'
  B_SELECTION_DIGEST=$(printf '%s\n' "$B_SELECTION" | sha256sum); B_SELECTION_DIGEST=${B_SELECTION_DIGEST%% *}
}
