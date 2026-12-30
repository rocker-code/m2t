# shellcheck shell=bash
# Batch authority is deliberately separate from fail-open v1 run telemetry.
declare -gA R B_FILES B_OWNER
declare -gA B_STATE=() B_CHILD=() B_EXIT=() B_REASON=() B_COUNTS=() B_EVIDENCE=() B_REUSED=() B_ATTEMPT=()

m2t_batch_root() { printf '%s/m2t/batches' "${XDG_STATE_HOME:-$HOME/.local/state}"; }
m2t_batch_id_valid() { [[ $1 =~ ^batch-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}$ ]]; }

m2t_batch_safe_destination() {
  local current=/ part
  local -a parts=()
  [[ $1 == /* ]] || return 1
  IFS=/ read -r -a parts <<<"$1"
  for part in "${parts[@]}"; do
    [[ -n $part ]] || continue
    [[ $part != . && $part != .. ]] || return 1
    current=${current%/}/$part
    [[ ! -L $current ]] || return 1
  done
}

# Re-encode a validated subtree, never substring-match JSON or evaluate it.
m2t_batch_json_at() {
  local prefix=$1 type=${M2T_JSON_TYPE[$1]:-} i comma=''
  case $type in
    string) m2t_run_json_string "${M2T_JSON[$prefix]}" ;;
    number|boolean|null) printf '%s' "${M2T_JSON[$prefix]}" ;;
    array)
      printf '['
      for ((i=0; i<${M2T_JSON[$prefix]}; i++)); do printf '%s' "$comma"; m2t_batch_json_at "$prefix/$i"; comma=,; done
      printf ']' ;;
    object)
      local key suffix
      printf '{'
      while IFS= read -r key; do
        suffix=${key#"$prefix/"}; [[ $suffix != */* ]] || continue
        printf '%s' "$comma"; m2t_run_json_string "$suffix"; printf ':'; m2t_batch_json_at "$key"; comma=,
      done < <(printf '%s\n' "${!M2T_JSON_TYPE[@]}" | LC_ALL=C sort | grep -F "$prefix/")
      printf '}' ;;
    *) printf null ;;
  esac
}

m2t_batch_verify() {
  local dir=$1 line name hash actual index evidence id
  local -A seen=()
  m2t_batch_safe_destination "$dir" && [[ -f $dir/SHA256SUMS && ! -L $dir/SHA256SUMS ]] || return 1
  # Every allowlisted relative entry is shorter than this framing bound. Read
  # a bounded line and inspect a final unterminated fragment as well.
  while IFS= read -r -n 512 line || [[ -n $line ]]; do
    [[ $line =~ ^([a-f0-9]{64})\ \ ([a-zA-Z0-9./-]+)$ ]] || return 1
    hash=${BASH_REMATCH[1]} name=${BASH_REMATCH[2]}
    case $name in batch.json|selection.json|manifest.json|identity.json) ;;
      *) [[ $name =~ ^attempts/[1-9][0-9]*/(batch.json|aggregate.xml|groups/[a-z][a-z0-9-]{0,63}/(record|run.json|SHA256SUMS|output.log|return.log|junit.xml|timings.tsv|selection.json|analysis.json))$ ]] || return 1 ;;
    esac
    [[ ! -v seen[$name] && -f $dir/$name ]] && m2t_batch_safe_destination "$dir/$name" || return 1
    seen[$name]=1
    actual=$(sha256sum <"$dir/$name") || return 1
    [[ ${actual%% *} == "$hash" ]] || return 1
  done <"$dir/SHA256SUMS"
  for name in batch.json selection.json manifest.json identity.json; do [[ -v seen[$name] ]] || return 1; done
  m2t_json_read "$dir/batch.json" || return 1
  [[ ${M2T_JSON[/schema]:-} == m2t.batch && ${M2T_JSON[/schema_version]:-} == 1 &&
    ${M2T_JSON[/batch_id]:-} == "${dir##*/}" && ${M2T_JSON_TYPE[/groups]:-} == array &&
    ${M2T_JSON_TYPE[/attempts]:-} == array && ${M2T_JSON_TYPE[/terminal]:-} == boolean &&
    ${M2T_JSON_TYPE[/process/pid]:-} == number && ${M2T_JSON[/process/pid]:-} =~ ^[1-9][0-9]{0,15}$ &&
    ${M2T_JSON[/process/pid_start_ticks]:-} =~ ^[0-9]{1,20}$ ]] || return 1
  case ${M2T_JSON[/state]:-} in preparing|running|passed|failed|interrupted|incomplete) ;; *) return 1 ;; esac
  [[ ${M2T_JSON[/exit_code]:-} == null || ( ${M2T_JSON_TYPE[/exit_code]:-} == number && ${M2T_JSON[/exit_code]} =~ ^[0-9]{1,3}$ ) ]] || return 1
  for name in /selection/digest /selection/config_digest /selection/filter_digest /identity/digest; do
    [[ ${M2T_JSON_TYPE[$name]:-} == string && ${M2T_JSON[$name]:-} =~ ^[a-f0-9]{64}$ ]] || return 1
  done
  for ((index=0; index<${M2T_JSON[/groups]}; index++)); do
    id=${M2T_JSON[/groups/$index/id]:-} evidence=${M2T_JSON[/groups/$index/evidence]:-null}
    [[ $id =~ ^[a-z][a-z0-9-]{0,63}$ ]] || return 1
    case ${M2T_JSON[/groups/$index/state]:-} in not_started|running|passed|failed|interrupted|incomplete) ;; *) return 1 ;; esac
    [[ ${M2T_JSON[/groups/$index/child_run_id]:-} == null ]] || m2t_run_id_valid "${M2T_JSON[/groups/$index/child_run_id]:-}" || return 1
    [[ $evidence == null || $evidence =~ ^attempts/[1-9][0-9]*/groups/$id$ ]] || return 1
    if [[ ${M2T_JSON[/groups/$index/state]:-} == passed ]]; then
      [[ $evidence != null ]] || return 1
      for name in record run.json SHA256SUMS output.log junit.xml timings.tsv selection.json analysis.json; do
        [[ -v seen[$evidence/$name] ]] || return 1
      done
    fi
  done
}

m2t_batch_identity() {
  local image id key value cli policy vendor available=true reason='' comma='' toolchain
  R=([kind]=integration [worktree]=$M2T_WORKTREE)
  m2t_run_identity_update before || return 1
  [[ ${R[identity]} == clean || ${R[identity]} == dirty ]] || { available=false; reason=${R[identity_reason]}; }
  cli=$(cd "$M2T_HOME" && { printf 'm2t\0'; find lib -maxdepth 1 \( -type f -o -type l \) \
    \( -name '*.sh' -o -name '*.py' -o -name '*.php' \) -print0; } \
    | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum) || return 1
  policy=$(cd "$M2T_HOME" && sha256sum compose/instance.yaml compose/shared-database.yaml | sha256sum) || return 1
  vendor=$(m2t_dependency_observed_identity 2>/dev/null) || {
    vendor=unavailable; available=false; reason=dependency-identity-unavailable;
  }
  toolchain=$(timeout --kill-after=1 15 docker run --rm --network none \
    -e "M2T_OPCACHE_CLI=${M2T_OPCACHE_CLI:-1}" "$M2T_RUNNER_IMAGE_ID" php -r '
      echo json_encode(["php"=>PHP_VERSION,"memory_limit"=>ini_get("memory_limit"),
        "opcache_cli"=>ini_get("opcache.enable_cli"),"composer"=>hash_file("sha256","/usr/local/bin/composer")]);
    ' 2>/dev/null | head -c 8193) || toolchain=''
  (umask 077; printf '%s' "$toolchain" >"$M2T_TMP/toolchain.json") || return 1
  if ((${#toolchain} <= 8192)) && m2t_json_read "$M2T_TMP/toolchain.json" &&
    [[ ${M2T_JSON_TYPE[/php]:-} == string && ${M2T_JSON[/php]:-} =~ ^[0-9]+\.[0-9]+\.[0-9]+[A-Za-z0-9.-]*$ &&
      ${M2T_JSON_TYPE[/memory_limit]:-} == string && ${M2T_JSON[/memory_limit]:-} =~ ^(-1|[1-9][0-9]*[KMG]?)$ &&
      ${M2T_JSON_TYPE[/opcache_cli]:-} == string && ${M2T_JSON[/opcache_cli]:-} =~ ^[01]$ &&
      ${M2T_JSON_TYPE[/composer]:-} == string && ${M2T_JSON[/composer]:-} =~ ^[a-f0-9]{64}$ ]]; then
    toolchain=$(printf '{"php":"%s","memory_limit":"%s","opcache_cli":"%s","composer":"%s"}' \
      "${M2T_JSON[/php]}" "${M2T_JSON[/memory_limit]}" "${M2T_JSON[/opcache_cli]}" "${M2T_JSON[/composer]}")
  else
    available=false; reason='toolchain-unavailable'; toolchain=null
  fi
  local environment search
  search=$(m2t_search_service identity) || return "$?"
  environment=$(printf '{"images":['
    for image in "$M2T_RUNNER_IMAGE" "${M2T_DB_IMAGE:-mariadb:11.4}" "${M2T_AMQP_IMAGE:-rabbitmq:3.13-alpine}"; do
      id=$(timeout --kill-after=1 5 docker image inspect -f '{{.Id}}' "$image" 2>/dev/null) || id=''
      [[ $id =~ ^sha256:[a-f0-9]{64}$ ]] || id=unavailable
      printf '%s' "$comma"; m2t_run_json_string "$id"; comma=,
    done
    printf '],"toolchain":%s,"vendor_key":"%s","cli":"%s","compose":"%s","settings":{' "$toolchain" "$vendor" "${cli%% *}" "${policy%% *}"
    comma=''
    for key in M2T_PHP_MEMORY_LIMIT M2T_OPCACHE_CLI M2T_STARTUP_TIMEOUT M2T_DB_TMPFS_SIZE; do
      case $key in
        M2T_PHP_MEMORY_LIMIT) value=${M2T_PHP_MEMORY_LIMIT:-4G} ;;
        M2T_OPCACHE_CLI) value=${M2T_OPCACHE_CLI:-1} ;;
        M2T_STARTUP_TIMEOUT) value=${M2T_STARTUP_TIMEOUT:-180} ;;
        M2T_DB_TMPFS_SIZE) value=${M2T_DB_TMPFS_SIZE:-2g} ;;
      esac
      [[ $value =~ ^[A-Za-z0-9.-]{1,64}$ ]] || value=unavailable
      printf '%s"%s":' "$comma" "$key"; m2t_run_json_string "$value"; comma=,
    done
    printf '},"search":%s}' "$search") || return 1
  [[ $environment != *'"unavailable"'* ]] || { available=false; reason='environment-unavailable'; }
  B_IDENTITY_DIGEST=$(printf '%s\0' "$M2T_WORKTREE" "${R[head]}" "${R[identity]}" "${R[fingerprint]}" "$B_SELECTION_DIGEST" "$environment" | sha256sum)
  B_IDENTITY_DIGEST=${B_IDENTITY_DIGEST%% *}
  B_IDENTITY=$(printf '{"available":%s,"reason":' "$available"; m2t_run_nullable "$reason"
    printf ',"digest":"%s","code":%s,"configuration":"%s","environment":%s}' "$B_IDENTITY_DIGEST" "${R[code]}" "$B_CONFIG_DIGEST" "$environment")
  B_IDENTITY_AVAILABLE=$available
}

# Pin the actual installed generation before batch equivalence is recorded.
# Preparation gets its own existing-format private execution receipt; no Composer
# stream escapes to the caller and it is never reported as a test result.
m2t_batch_prepare_vendor() {
  local status=0 finished=0
  m2t_output_begin dependency-preparation || return "$M2T_EX_CONFIG"
  m2t_stage_start 'batch dependencies'
  m2t_ensure_vendor "$M2T_WORKTREE" || status=$?
  m2t_stage_end "$status"
  m2t_output_finish "$status" dependencies || finished=$?
  M2T_OUTPUT_WRITER_OUT='' M2T_OUTPUT_WRITER_ERR=''
  ((status != 0)) || status=$finished
  return "$status"
}

m2t_batch_inputs_equal() (
  m2t_batch_manifest "$1"
  m2t_batch_identity || return "$?"
  [[ $B_IDENTITY_AVAILABLE == true && $B_IDENTITY_DIGEST == "$2" && $B_SELECTION_DIGEST == "$3" ]]
)

m2t_batch_read_paths() {
  local prefix=$1 i path
  B_PATHS=()
  [[ ${M2T_JSON_TYPE[$prefix]:-} == array ]] || return 1
  for ((i=0; i<${M2T_JSON[$prefix]}; i++)); do
    path=${M2T_JSON[$prefix/$i]:-}
    [[ ${M2T_JSON_TYPE[$prefix/$i]:-} == string && $path == *.php ]] &&
      m2t_batch_path "$path" /nonexistent-m2t-path-validation || return 1
    B_PATHS+=("$path")
  done
}

m2t_batch_render() {
  local id key comma='' index file verified
  verified=$(m2t_run_now) || return 1
  local -a submitted=() reported=() pending=() unobserved=() unexpected=() missing=()
  local -A observed=() sent=() total=([tests]=0 [assertions]=0 [failures]=0 [errors]=0 [skipped]=0)
  local partial=false complete=true
  for id in "${B_IDS[@]}"; do
    case ${B_STATE[$id]} in
      not_started|running|interrupted|incomplete) complete=false; partial=true ;;
    esac
    if [[ ${B_COUNTS[$id]:-null} != null ]]; then
      printf '%s' "${B_COUNTS[$id]}" >"$M2T_TMP/counts.json"
      m2t_json_read "$M2T_TMP/counts.json" || return 1
      for key in tests assertions failures errors skipped; do
        [[ ${M2T_JSON_TYPE[/$key]:-} == number && ${M2T_JSON[/$key]:-} =~ ^[0-9]{1,12}$ ]] || return 1
        total[$key]=$((${total[$key]} + ${M2T_JSON[/$key]}))
      done
    else missing+=("$id"); partial=true; fi
    if [[ -n ${B_EVIDENCE[$id]:-} && -f $B_DIR/${B_EVIDENCE[$id]}/selection.json ]]; then
      m2t_json_read "$B_DIR/${B_EVIDENCE[$id]}/selection.json" || return 1
      if m2t_batch_read_paths /submitted; then for file in "${B_PATHS[@]}"; do sent[$file]=1; done; fi
    fi
    if [[ -n ${B_EVIDENCE[$id]:-} && -f $B_DIR/${B_EVIDENCE[$id]}/analysis.json ]]; then
      m2t_json_read "$B_DIR/${B_EVIDENCE[$id]}/analysis.json" || return 1
      if m2t_batch_read_paths /reported; then for file in "${B_PATHS[@]}"; do observed[$file]=1; done; fi
    fi
  done
  for file in "${B_SELECTED[@]}"; do
    [[ ! -v sent[$file] ]] || submitted+=("$file")
    if [[ -v observed[$file] ]]; then reported+=("$file"); unset 'observed[$file]'
    elif [[ ${B_STATE[${B_OWNER[$file]}]} == not_started ]]; then pending+=("$file"); complete=false
    else unobserved+=("$file"); complete=false; fi
  done
  if ((${#observed[@]})); then mapfile -d '' -t unexpected < <(printf '%s\0' "${!observed[@]}" | LC_ALL=C sort -z); complete=false; fi
  [[ ${B_VERIFY_REASON:-} != aggregate-unavailable ]] || partial=true
  printf '{"schema":"m2t.batch","schema_version":1,"batch_id":"%s","kind":"integration","state":"%s","terminal":%s,"exit_code":%s' "$B_ID" "$B_STATUS" "$B_TERMINAL" "${B_RESULT:-null}"
  printf ',"times":{"created_at":"%s","finished_at":' "$B_CREATED"; m2t_run_nullable "${B_FINISHED:-}"; printf '}'
  printf ',"process":{"pid":%s,"pid_start_ticks":"%s","instance":' "$B_PID" "$B_TICKS"; m2t_run_json_string "$M2T_INSTANCE"; printf '}'
  printf ',"verification":{"verified_at":"%s","source":"%s","reason":' "$verified" "${B_SOURCE:-host-process}"; m2t_run_nullable "${B_VERIFY_REASON:-}"; printf '}'
  printf ',"selection":{"digest":"%s","config_digest":"%s","filter_digest":"%s","selected_files":' "$B_SELECTION_DIGEST" "$B_CONFIG_DIGEST" "$B_FILTER_DIGEST"
  m2t_batch_strings "${B_SELECTED[@]}"; printf '},"identity":%s,"groups":[' "$B_IDENTITY"
  for id in "${B_IDS[@]}"; do
    printf '%s{"id":"%s","files":%s,"state":"%s","child_run_id":' "$comma" "$id" "${B_FILES[$id]}" "${B_STATE[$id]}"
    m2t_run_nullable "${B_CHILD[$id]:-}"
    printf ',"child_state":'; m2t_run_nullable "${B_CHILD_STATE[$id]:-}"
    printf ',"child_exit_code":%s,"attempt":%s,"reused":%s,"reason":' "${B_EXIT[$id]:-null}" "${B_ATTEMPT[$id]:-null}" "${B_REUSED[$id]:-false}"
    m2t_run_nullable "${B_REASON[$id]:-}"
    printf ',"counts":%s,"evidence":' "${B_COUNTS[$id]:-null}"; m2t_run_nullable "${B_EVIDENCE[$id]:-}"; printf '}'
    comma=,
  done
  printf '],"coverage":{"selected":'; m2t_batch_strings "${B_SELECTED[@]}"
  printf ',"submitted":'; m2t_batch_strings "${submitted[@]}"
  printf ',"reported":'; m2t_batch_strings "${reported[@]}"
  printf ',"not_started":'; m2t_batch_strings "${pending[@]}"
  printf ',"not_observed":'; m2t_batch_strings "${unobserved[@]}"
  printf ',"unexpected":'; m2t_batch_strings "${unexpected[@]}"; printf ',"complete":%s}' "$complete"
  printf ',"totals":{'; comma=''
  for key in tests assertions failures errors skipped; do printf '%s"%s":%s' "$comma" "$key" "${total[$key]}"; comma=,; done
  printf ',"partial":%s},"missing_reports":' "$partial"; m2t_batch_strings "${missing[@]}"
  printf ',"attempts":['; comma=''
  for ((index=1; index<=B_ORDINAL; index++)); do printf '%s{"ordinal":%s}' "$comma" "$index"; comma=,; done
  printf '],"sensitive_artifacts":["manifest.json","selection receipts","output.log","return.log","junit.xml","aggregate.xml"]}\n'
}

m2t_batch_publish() {
  local temporary=$B_DIR/.publish.$BASHPID file
  (umask 077
    local update_fd
    [[ ! -L $B_DIR/update.lock ]] || exit 1
    exec {update_fd}>"$B_DIR/update.lock" && flock -w 2 "$update_fd" || exit 1
    m2t_batch_render >"$temporary.json" || exit 1
    local bytes
    bytes=$(stat -c %s -- "$temporary.json") || exit 1
    ((bytes <= 8388608)) && mv -f -- "$temporary.json" "$B_DIR/batch.json" || exit 1
    (cd "$B_DIR" || exit 1
      sha256sum batch.json selection.json manifest.json identity.json || exit 1
      while IFS= read -r -d '' file; do sha256sum "$file" || exit 1; done < <(find attempts -type f -print0 | LC_ALL=C sort -z)
    ) >"$temporary.sums" && mv -f -- "$temporary.sums" "$B_DIR/SHA256SUMS"
  )
}

m2t_batch_capture() {
  local id=$1 destination=$B_DIR/${B_EVIDENCE[$1]} dir file tuple after rendered published partial=false
  dir=$(m2t_runs_dir "${B_CHILD[$id]}") || return 1
  local update_fd
  [[ ! -L $dir/update.lock ]] || return 1
  exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" || return 1
  m2t_runs_verify_dir "$dir" && m2t_run_record_read "$dir" || return 1
  rendered=$(m2t_run_render | sha256sum); published=$(sha256sum <"$dir/run.json")
  [[ $rendered == "$published" ]] || { m2t_error 'child private record differs from verified public metadata'; return 1; }
  [[ ${R[artifacts]} != *'"partial":true'* ]] || partial=true
  B_CHILD_STATE[$id]=${R[state]}
  [[ ${R[exit_code]} == "${B_EXIT[$id]}" && ${R[identity]} != ambiguous && ${R[identity]} != unavailable ]] || return 1
  [[ ${B_EXIT[$id]} != 0 || ${R[state]} == passed ]] || return 1
  m2t_json_read "$B_DIR/identity.json" || return 1
  [[ ${R[kind]} == integration && ${R[worktree]} == "$M2T_WORKTREE" &&
    ${R[head]} == "${M2T_JSON[/code/head]:-}" && ${R[fingerprint]} == "${M2T_JSON[/code/fingerprint]:-}" &&
    ${R[fingerprint_after_snapshot]:-} == "${R[fingerprint]}" ]] || return 1
  tuple=$(m2t_run_tuple) || return 1
  for file in record run.json SHA256SUMS output.log junit.xml timings.tsv; do
    [[ ! -L $dir/$file ]] || return 1
    [[ -f $dir/$file ]] || continue
    cp -- "$dir/$file" "$destination/$file" || return 1
  done
  local receipt=$M2T_TMP/receipt-$id.json
  m2t_run_runner_exec cat /m2t/out/selection.json >"$receipt" || return 1
  after=$(m2t_run_tuple) || return 1
  [[ $after == "$tuple" ]] && m2t_json_read "$receipt" || return 1
  m2t_batch_read_paths /submitted || return 1
  [[ ${M2T_JSON[/schema]:-} == m2t.selection-receipt && ${M2T_JSON[/schema_version]:-} == 1 &&
    ${M2T_JSON[/tuple]:-} == "$tuple" && ${M2T_JSON[/config]:-} == "$B_CONFIG" &&
    ${M2T_JSON[/config_digest]:-} == "$B_CONFIG_DIGEST" && ${M2T_JSON[/filter_digest]:-} == "$B_FILTER_DIGEST" &&
    $(m2t_batch_json_at /submitted) == "${B_FILES[$id]}" ]] || return 1
  cp -- "$receipt" "$destination/selection.json" || return 1
  timeout --kill-after=1 15 docker run --rm -i --network none "$M2T_RUNNER_IMAGE_ID" \
    php /m2t/bin/m2t-batch-report.php analyze <"$destination/junit.xml" >"$destination/analysis.json" || return 1
  m2t_json_read "$destination/analysis.json" || return 1
  m2t_batch_read_paths /reported || return 1
  B_COUNTS[$id]=$(m2t_batch_json_at /counts)
  [[ ${M2T_JSON[/unknown]:-true} == false && $(m2t_batch_json_at /reported) == "${B_FILES[$id]}" ]] || return 1
  [[ ${B_EXIT[$id]} != 0 || ( ${M2T_JSON[/counts/failures]:-1} == 0 && ${M2T_JSON[/counts/errors]:-1} == 0 ) ]] || return 1
  [[ $partial == false && -f $destination/output.log && -f $destination/timings.tsv ]] || return 1
  exec {update_fd}>&-
}

declare -gA B_CHILD_STATE=()

m2t_batch_child_state() (
  local dir fd rendered published
  dir=$(m2t_runs_dir "$1") || return 1
  [[ ! -L $dir/update.lock ]] || return 1
  exec {fd}>"$dir/update.lock" && flock -w 2 "$fd" || return 1
  m2t_runs_verify_dir "$dir" && m2t_run_record_read "$dir" || return 1
  rendered=$(m2t_run_render | sha256sum); published=$(sha256sum <"$dir/run.json")
  [[ $rendered == "$published" && ${R[exit_code]} == "$2" ]] || return 1
  printf '%s' "${R[state]}"
)

m2t_batch_load() {
  local dir=$1 index id key file
  B_DIR=$dir
  m2t_json_read "$dir/selection.json" || return 1
  [[ ${M2T_JSON_TYPE[/groups]:-} == array ]] && m2t_batch_read_paths /selected_files || return 1
  B_SELECTION=$(cat "$dir/selection.json")
  B_CONFIG=${M2T_JSON[/config]} B_CONFIG_DIGEST=${M2T_JSON[/config_digest]} B_FILTER_DIGEST=${M2T_JSON[/filter_digest]}
  B_SELECTED=("${B_PATHS[@]}") B_IDS=() B_FILES=() B_OWNER=()
  for ((index=0; index<${M2T_JSON[/groups]}; index++)); do
    id=${M2T_JSON[/groups/$index/id]}
    [[ $id =~ ^[a-z][a-z0-9-]{0,63}$ ]] && m2t_batch_read_paths "/groups/$index/files" || return 1
    for file in "${B_PATHS[@]}"; do B_OWNER[$file]=$id; done
    B_IDS+=("$id"); B_FILES[$id]=$(m2t_batch_json_at "/groups/$index/files")
  done
  B_IDENTITY=$(cat "$dir/identity.json")
  m2t_json_read "$dir/batch.json" || return 1
  [[ ${M2T_JSON_TYPE[/attempts]:-} == array ]] || return 1
  B_ID=${M2T_JSON[/batch_id]} B_STATUS=${M2T_JSON[/state]} B_TERMINAL=${M2T_JSON[/terminal]} B_RESULT=${M2T_JSON[/exit_code]}
  B_CREATED=${M2T_JSON[/times/created_at]} B_FINISHED=${M2T_JSON[/times/finished_at]}
  [[ $B_FINISHED != null ]] || B_FINISHED=''
  B_PID=${M2T_JSON[/process/pid]} B_TICKS=${M2T_JSON[/process/pid_start_ticks]} M2T_INSTANCE=${M2T_JSON[/process/instance]}
  B_SELECTION_DIGEST=${M2T_JSON[/selection/digest]} B_IDENTITY_DIGEST=${M2T_JSON[/identity/digest]}
  B_IDENTITY_AVAILABLE=${M2T_JSON[/identity/available]} B_ORDINAL=${M2T_JSON[/attempts]}
  B_SOURCE=final-record B_VERIFY_REASON=${M2T_JSON[/verification/reason]:-}
  [[ $B_VERIFY_REASON != null ]] || B_VERIFY_REASON=''
  for ((index=0; index<${#B_IDS[@]}; index++)); do
    id=${B_IDS[index]}
    [[ ${M2T_JSON[/groups/$index/id]} == "$id" ]] || return 1
    B_STATE[$id]=${M2T_JSON[/groups/$index/state]}
    B_COUNTS[$id]=$(m2t_batch_json_at "/groups/$index/counts")
    for key in child_run_id child_exit_code child_state reason evidence attempt; do
      local value=${M2T_JSON[/groups/$index/$key]:-null}
      [[ $value != null ]] || value=''
      case $key in
        child_run_id) B_CHILD[$id]=$value ;; child_exit_code) B_EXIT[$id]=$value ;;
        child_state) B_CHILD_STATE[$id]=$value ;; reason) B_REASON[$id]=$value ;;
        evidence) B_EVIDENCE[$id]=$value ;; attempt) B_ATTEMPT[$id]=$value ;;
      esac
    done
    [[ ${M2T_JSON_TYPE[/groups/$index/reused]:-} == boolean ]] || return 1
    B_REUSED[$id]=${M2T_JSON[/groups/$index/reused]}
    [[ -z ${B_EVIDENCE[$id]} || ${B_EVIDENCE[$id]} =~ ^attempts/[1-9][0-9]*/groups/$id$ ]] || return 1
  done
}

# Read-only observation: a free parent lifetime lock is not runner death proof.
# A provisional child is reconciled through the existing exact tuple machinery.
m2t_batch_observe() {
  local fd ticks id observation
  B_SOURCE=final-record
  [[ $B_TERMINAL != true ]] || return 0
  B_VERIFY_REASON=''
  [[ ! -L $B_DIR/lock ]] || return 1
  exec {fd}>"$B_DIR/lock" || return 1
  ticks=$(m2t_run_pid_ticks "$B_PID") || ticks=''
  if ! flock -n "$fd" && [[ $ticks == "$B_TICKS" && -n $ticks ]]; then
    B_SOURCE=host-process B_VERIFY_REASON=parent-alive
  else
    B_STATUS=incomplete B_RESULT=null B_SOURCE=reconciled B_VERIFY_REASON=runner-unverified
    for id in "${B_IDS[@]}"; do
      [[ ${B_STATE[$id]} == running && -n ${B_CHILD[$id]:-} ]] || continue
      B_STATE[$id]=incomplete B_COUNTS[$id]=null B_REASON[$id]=client-loss
      observation=$M2T_TMP/batch-child.json
      m2t_run_reconcile "$(m2t_runs_dir "${B_CHILD[$id]}")" >"$observation" || continue
      m2t_json_read "$observation" || continue
      case ${M2T_JSON[/verification/runner]:-} in
        alive) B_VERIFY_REASON=runner-alive ;;
        gone) B_VERIFY_REASON=runner-gone ;;
      esac
      B_CHILD_STATE[$id]=${M2T_JSON[/state]:-incomplete}
      if [[ ${M2T_JSON[/terminal]:-false} == true ]]; then
        # The child may have finalized after abrupt parent loss. Establish its
        # session death, but never upgrade that unwitnessed batch group to pass.
        local liveness=0
        m2t_batch_runner_gone || liveness=$?
        case $liveness in 0) B_VERIFY_REASON=runner-gone ;; 73) B_VERIFY_REASON=runner-alive ;; *) B_VERIFY_REASON=runner-unverified ;; esac
      fi
    done
  fi
  exec {fd}>&-
}

m2t_batch_runner_gone() {
  local id last='' record container tuple result version current_run sid ticks extra
  for id in "${B_IDS[@]}"; do [[ -z ${B_CHILD[$id]:-} ]] || last=$id; done
  [[ -n $last ]] || return 0
  record=$(m2t_run_root)/${B_CHILD[$last]}
  if ! m2t_run_record_read "$record"; then
    [[ -n ${B_EVIDENCE[$last]:-} ]] || return 78
    m2t_run_record_read "$B_DIR/${B_EVIDENCE[$last]}" || return 78
  fi
  [[ ${R[run_id]} == "${B_CHILD[$last]}" && ${R[instance]} == "$M2T_INSTANCE" ]] || return 78
  container=$(timeout --kill-after=1 5 docker ps -q --filter "label=m2t.instance=${R[instance]}" \
    --filter label=com.docker.compose.service=runner 2>/dev/null) || return 78
  [[ -n $container ]] || return 0
  [[ $container =~ ^[a-f0-9]{12,64}$ ]] || return 78
  tuple=$(m2t_run_runner_exec cat /m2t/out/run.tuple 2>/dev/null) || return 78
  IFS=$'\t' read -r version current_run sid ticks extra <<<"$tuple"
  [[ $version == v1 && $sid =~ ^[1-9][0-9]*$ && $ticks =~ ^[0-9]+$ && -z $extra ]] &&
    m2t_run_id_valid "$current_run" || return 78
  if [[ $current_run != "${R[run_id]}" ]]; then
    # A later invocation can legitimately replace the tuple of an already
    # witnessed terminal child. Probe that current session for activity, but
    # never borrow its result or infer death of an unwitnessed original child.
    [[ ${R[terminal]} == true && ${R[exit_code]:-null} =~ ^[0-9]+$ ]] || return 78
  fi
  result=$(m2t_run_runner_exec bash -c '
    expected=$1
    [[ $(cat /m2t/out/run.tuple) == "$expected" ]] || exit 78
    IFS=$(printf "\t") read -r version run pid ticks extra <<<"$expected"
    if [[ ! -e /proc/$pid ]]; then printf gone; exit; fi
    IFS= read -r stat <"/proc/$pid/stat" || exit 78
    stat=${stat##*) }; read -r -a fields <<<"$stat"
    if [[ ${fields[0]} == Z || ${fields[19]} != "$ticks" ]]; then printf gone
    elif [[ ${fields[3]} == "$pid" ]]; then printf alive
    else exit 78; fi
  ' m2t-batch-probe "$tuple" 2>/dev/null) || return 78
  case $result in gone) return 0 ;; alive) return 73 ;; *) return 78 ;; esac
}

m2t_batch_verify_retained() (
  local dir=$1 rendered published index
  m2t_runs_verify_dir "$dir" && m2t_run_record_read "$dir" || return 1
  rendered=$(m2t_run_render | sha256sum); published=$(sha256sum <"$dir/run.json")
  [[ $rendered == "$published" && ${R[state]} == passed && ${R[exit_code]} == 0 &&
    ${R[artifacts]} != *'"partial":true'* && ( ${R[identity]} == clean || ${R[identity]} == dirty ) &&
    ${R[fingerprint_after_snapshot]:-} == "${R[fingerprint]}" ]]
)

m2t_cmd_batch() {
  local manifest='' resume='' no_wait=0 arg id random root child status=0 index saved_identity saved_selection control created=false
  local -a tags=() files=() reports=()
  M2T_RUN_TAGS=()
  while (($#)); do
    case $1 in
      --manifest|--resume|--tag)
        (($# >= 2)) || m2t_batch_invalid "$1 needs a value"
        case $1 in --manifest) [[ -z $manifest ]] || m2t_batch_invalid 'duplicate manifest'; manifest=$2 ;;
          --resume) [[ -z $resume ]] || m2t_batch_invalid 'duplicate resume'; resume=$2 ;;
          --tag) m2t_run_tag "$2"; tags+=(--tag "$2") ;; esac
        shift ;;
      --manifest=*) [[ -z $manifest ]] || m2t_batch_invalid 'duplicate manifest'; manifest=${1#*=} ;;
      --resume=*) [[ -z $resume ]] || m2t_batch_invalid 'duplicate resume'; resume=${1#*=} ;;
      --test-memory) m2t_batch_invalid '--test-memory is only supported by direct m2t test runs' ;;
      --no-wait) no_wait=1 ;;
      --tag=*) m2t_run_tag "${1#*=}"; tags+=("$1") ;;
      *) m2t_batch_invalid 'group mode accepts only --manifest, --resume, --no-wait and --tag' ;;
    esac
    shift
  done
  [[ -n $manifest ]] || m2t_batch_invalid '--resume requires --manifest'
  m2t_select_worktree required
  if [[ -n $resume ]]; then
    m2t_batch_id_valid "$resume" || m2t_die 64 'invalid batch ID'
    local prior
    prior=$(m2t_batch_root)/$resume
    if [[ -d $prior ]]; then
      m2t_batch_safe_destination "$prior" && [[ -f $prior/selection.json && ! -L $prior/selection.json ]] &&
        m2t_json_read "$prior/selection.json" && [[ ${M2T_JSON[/project_digest]:-} == "$M2T_CONFIG_DIGEST" ]] \
        || m2t_die 78 'project settings changed or unavailable; start a new non-resume batch'
    fi
  fi
  m2t_batch_manifest "$manifest"
  if [[ -n ${M2T_PHP_MEMORY_LIMIT:-} && ! $M2T_PHP_MEMORY_LIMIT =~ ^(-1|[1-9][0-9]*[KMG]?)$ ]]; then
    m2t_die "$M2T_EX_CONFIG" 'M2T_PHP_MEMORY_LIMIT must be -1 or a size such as 4G'
  fi
  [[ ${M2T_OPCACHE_CLI:-1} =~ ^[01]$ ]] || m2t_die "$M2T_EX_CONFIG" 'M2T_OPCACHE_CLI must be 0 or 1'
  m2t_startup_timeout >/dev/null
  m2t_vendor_preflight
  m2t_require_docker
  m2t_search_service preflight || return "$?"
  m2t_ensure_runner_image integration
  M2T_SCOPE=integration
  export M2T_SCOPE
  local legacy_lock_instance=$M2T_INSTANCE
  m2t_select_persistent_environment integration '' "$no_wait" || return "$?"
  m2t_search_prepare || return "$?"
  m2t_batch_prepare_vendor || return "$?"
  if [[ -z $resume ]]; then
    local image
    for image in "${M2T_DB_IMAGE:-mariadb:11.4}" "${M2T_AMQP_IMAGE:-rabbitmq:3.13-alpine}"; do
      if ! docker image inspect "$image" >/dev/null 2>&1; then
        docker pull -q "$image" >/dev/null || m2t_die 69 'cannot resolve immutable service image'
      fi
    done
  fi
  m2t_batch_identity || return "$?"
  root=$(m2t_batch_root)
  m2t_batch_safe_destination "$root" || m2t_die 69 'unsafe batch state directory'
  B_STATE=() B_CHILD=() B_EXIT=() B_REASON=() B_COUNTS=() B_EVIDENCE=() B_REUSED=() B_ATTEMPT=() B_CHILD_STATE=()
  local created_at
  created_at=$(m2t_run_now) || m2t_die 69 'batch creation clock unavailable'
  B_ORDINAL=1 B_PID=$BASHPID B_CREATED=$created_at
  B_TICKS=$(m2t_run_pid_ticks "$B_PID")
  B_STATUS=preparing B_TERMINAL=false B_RESULT='' B_FINISHED='' B_SOURCE=host-process B_VERIFY_REASON=''
  if [[ -n $resume ]]; then
    B_ID=$resume B_DIR=$root/$resume
    m2t_batch_safe_destination "$B_DIR" && [[ -d $B_DIR && ! -L $B_DIR/lock ]] || m2t_die 78 'unsafe or unavailable batch'
    exec {B_LIFE_FD}>"$B_DIR/lock"; flock -n "$B_LIFE_FD" || m2t_die 73 'batch busy'
    m2t_lock_instance "$legacy_lock_instance" "$no_wait"
    m2t_batch_verify "$B_DIR" || m2t_die 78 'batch integrity unavailable; start a new non-resume batch'
    local current_available=$B_IDENTITY_AVAILABLE current_config=$B_CONFIG current_config_digest=$B_CONFIG_DIGEST current_filter_digest=$B_FILTER_DIGEST
    local current_fingerprint=${R[fingerprint]:-} current_head=${R[head]:-} current_worktree=$M2T_WORKTREE
    saved_identity=$B_IDENTITY_DIGEST saved_selection=$B_SELECTION_DIGEST
    m2t_batch_load "$B_DIR" || m2t_die 78 'batch metadata unavailable'
    local prior_fingerprint=${M2T_JSON[/identity/code/fingerprint]:-} prior_head=${M2T_JSON[/identity/code/head]:-} prior_worktree=${M2T_JSON[/identity/code/worktree]:-}
    m2t_batch_observe || m2t_die 78 'batch liveness unavailable'
    [[ $B_VERIFY_REASON != parent-alive && $B_VERIFY_REASON != runner-alive ]] || m2t_die 73 'batch or detached child still active'
    [[ $B_TERMINAL == true || $B_VERIFY_REASON == runner-gone ]] || m2t_die 78 'runner death unverified; use scoped stop/status/reset recovery'
    local liveness=0
    m2t_batch_runner_gone || liveness=$?
    case $liveness in 0) ;; 73) m2t_die 73 'attributed runner still alive' ;; *) m2t_die 78 'runner death unverified; use scoped recovery' ;; esac
    [[ $current_available == true && $B_IDENTITY_AVAILABLE == true ]] || m2t_die 78 'code/environment identity unavailable; start a new non-resume batch'
    [[ $current_config == "$B_CONFIG" && $current_config_digest == "$B_CONFIG_DIGEST" ]] || m2t_die 78 'configuration path/content differs; start a new non-resume batch'
    [[ $current_filter_digest == "$B_FILTER_DIGEST" ]] || m2t_die 78 'PHPUnit filters differ; start a new non-resume batch'
    [[ $B_SELECTION_DIGEST == "$saved_selection" ]] || m2t_die 78 'manifest partition/order differs; start a new non-resume batch'
    [[ $current_fingerprint == "$prior_fingerprint" && $current_head == "$prior_head" && ( -z $prior_worktree || $current_worktree == "$prior_worktree" ) ]] || m2t_die 78 'source code/worktree differs; start a new non-resume batch'
    [[ $B_IDENTITY_DIGEST == "$saved_identity" ]] || m2t_die 78 'effective CLI/runtime/toolchain environment differs; start a new non-resume batch'
    for id in "${B_IDS[@]}"; do
      B_REUSED[$id]=false
      if [[ ${B_STATE[$id]} == passed ]]; then
        if [[ -z ${B_EVIDENCE[$id]} ]] || ! m2t_batch_verify_retained "$B_DIR/${B_EVIDENCE[$id]}"; then m2t_die 78 'retained child evidence unavailable'; fi
        B_REUSED[$id]=true
      fi
    done
    if [[ $B_STATUS == passed ]]; then m2t_log "batch $B_ID already passed; evidence verified, no execution"; return 0; fi
    if [[ ! -e $B_DIR/attempts/$B_ORDINAL/batch.json ]]; then
      if ! cp -- "$B_DIR/batch.json" "$M2T_TMP/prior-attempt.json" ||
        ! mv -- "$M2T_TMP/prior-attempt.json" "$B_DIR/attempts/$B_ORDINAL/batch.json"; then m2t_die 78 'cannot retain previous attempt'; fi
    fi
    B_ORDINAL=$((B_ORDINAL + 1))
    B_PID=$BASHPID B_STATUS=preparing B_TERMINAL=false B_RESULT='' B_FINISHED='' B_SOURCE=host-process B_VERIFY_REASON=''
    B_TICKS=$(m2t_run_pid_ticks "$B_PID")
  else
    (umask 077; mkdir -p -- "$root") || m2t_die 69 'cannot create batch store'
    for ((index=0; index<5; index++)); do
      random=$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')
      B_ID=batch-$(date -u +%Y%m%dT%H%M%SZ)-$random
      B_DIR=$root/$B_ID
      if (umask 077; mkdir -- "$B_DIR") 2>/dev/null; then created=true; break; fi
    done
    [[ $created == true && -d $B_DIR && ! -L $B_DIR ]] || m2t_die 69 'cannot allocate batch directory'
  fi
  umask 077
  if [[ -z $resume ]]; then
    exec {B_LIFE_FD}>"$B_DIR/lock"; flock -n "$B_LIFE_FD" || m2t_die 73 'batch busy'
  fi
  mkdir -p -- "$B_DIR/attempts/$B_ORDINAL/groups"
  if [[ -z $resume ]]; then
    cp -- "$manifest" "$B_DIR/manifest.json"
    printf '%s\n' "$B_SELECTION" >"$B_DIR/selection.json"
    printf '%s\n' "$B_IDENTITY" >"$B_DIR/identity.json"
  fi
  for id in "${B_IDS[@]}"; do
    [[ ${B_REUSED[$id]:-false} != true ]] || continue
    B_STATE[$id]=not_started B_REASON[$id]=pending B_EXIT[$id]='' B_CHILD[$id]='' B_EVIDENCE[$id]='' B_COUNTS[$id]=null B_ATTEMPT[$id]=''
  done
  m2t_batch_publish || m2t_die 69 'batch publication unavailable'
  m2t_log "batch $B_ID | private evidence: $B_DIR"
  [[ -n $resume ]] || m2t_lock_instance "$legacy_lock_instance" "$no_wait"
  B_CANCELLED=false
  trap 'B_CANCELLED=true; [[ -z ${child:-} ]] || kill -TERM "$child" 2>/dev/null || true' INT TERM
  saved_identity=$B_IDENTITY_DIGEST saved_selection=$B_SELECTION_DIGEST
  for id in "${B_IDS[@]}"; do
    [[ ${B_REUSED[$id]:-false} != true ]] || continue
    [[ $B_CANCELLED != true ]] || { status=130; break; }
    if ! m2t_batch_inputs_equal "$manifest" "$saved_identity" "$saved_selection"; then
      status=69; B_REASON[$id]=inputs-changed B_VERIFY_REASON=inputs-changed; break
    fi
    # A signal can arrive while the bounded identity check is in progress.
    # Recheck in the parent before allocating or launching another child.
    [[ $B_CANCELLED != true ]] || { status=130; break; }
    B_EVIDENCE[$id]=attempts/$B_ORDINAL/groups/$id B_ATTEMPT[$id]=$B_ORDINAL B_STATE[$id]=running B_REASON[$id]=''
    mkdir -- "$B_DIR/${B_EVIDENCE[$id]}"
    # A fresh, empty channel per attempt prevents a previous attempt's ID from
    # being observed before the new child atomically publishes its own ID.
    control=$(mktemp "$M2T_TMP/child-$B_ORDINAL-$id.XXXXXX")
    # A child can fail before its own run registry starts. Keep even that
    # operational output off the batch caller's streams. Publish the return
    # transcript only after the child exits so live writes cannot invalidate
    # a batch checksum while the child is running.
    local child_return=$M2T_TMP/child-return-$B_ORDINAL-$id.log
    (umask 077; : >"$child_return") || { status=69; B_REASON[$id]=capture-unavailable; break; }
    m2t_json_read "$B_DIR/selection.json"
    for ((index=0; index<${#B_IDS[@]}; index++)); do [[ ${B_IDS[index]} != "$id" ]] || break; done
    files=()
    for ((arg=0; arg<${M2T_JSON[/groups/$index/files]}; arg++)); do files+=("${M2T_JSON[/groups/$index/files/$arg]}"); done
    (
      exec >>"$child_return" 2>&1
      exec {B_LIFE_FD}>&-
      # Deliberately isolate child filesystem cleanup from the parent scratch.
      # shellcheck disable=SC2030
      M2T_TMP=$(mktemp -d "${TMPDIR:-/tmp}/m2t-child.XXXXXX")
      trap 'm2t_cli_exit "$?"' EXIT
      trap 'exit 130' INT TERM
      m2t_test_single "$M2T_INSTANCE_LOCK_FD" "$control" "${tags[@]}" --config "$B_CONFIG" -- "${files[@]}" "${B_OPTIONS[@]}"
    ) & child=$!
    local abort_child=false
    # Regular-file channel has no pipe EOF dependency or inherited descriptors.
    while m2t_run_pid_ticks "$child" >/dev/null 2>&1; do
      if [[ -z ${B_CHILD[$id]:-} && -s $control ]]; then
        IFS= read -r 'B_CHILD['"$id"']' <"$control"
        if ! m2t_run_id_valid "${B_CHILD[$id]}"; then
          B_CHILD[$id]=''; status=69; abort_child=true
        else
          B_STATUS=running; m2t_batch_publish || { status=69; abort_child=true; }
        fi
      fi
      if [[ $B_CANCELLED == true || $abort_child == true ]]; then
        kill -TERM "$child" 2>/dev/null || true
        if [[ -n ${B_CHILD[$id]:-} ]] && m2t_run_record_read "$(m2t_runs_dir "${B_CHILD[$id]}")"; then
          m2t_run_runner_exec m2t-stop >/dev/null 2>&1 || true
        fi
        # Existing child shutdown/finalization gets a bounded grace period.
        for ((index=0; index<400; index++)); do m2t_run_pid_ticks "$child" >/dev/null 2>&1 || break; sleep .05; done
        m2t_run_pid_ticks "$child" >/dev/null 2>&1 && kill -KILL "$child" 2>/dev/null || true
        break
      fi
      sleep .05
    done
    local child_status=0
    wait "$child" || child_status=$?; child=''
    if ! mv -- "$child_return" "$B_DIR/${B_EVIDENCE[$id]}/return.log"; then
      ((status != 0)) || status=69
      B_REASON[$id]=capture-unavailable
    fi
    [[ ! -s $control || -n ${B_CHILD[$id]:-} ]] || IFS= read -r 'B_CHILD['"$id"']' <"$control"
    B_EXIT[$id]=$child_status
    if [[ -n ${B_CHILD[$id]:-} ]]; then
      B_CHILD_STATE[$id]=$(m2t_batch_child_state "${B_CHILD[$id]}" "$child_status" 2>/dev/null) || B_CHILD_STATE[$id]=''
    fi
    if ((child_status != 0)); then status=$child_status; fi
    B_STATE[$id]=incomplete B_REASON[$id]=evidence-unavailable
    if [[ -n ${B_CHILD[$id]:-} ]] && (m2t_batch_capture "$id"); then
      # Capture runs in an isolated descriptor scope; reload only verified JSON.
      m2t_json_read "$B_DIR/${B_EVIDENCE[$id]}/analysis.json"
      B_COUNTS[$id]=$(m2t_batch_json_at /counts)
      B_STATE[$id]=passed B_REASON[$id]=''
    elif ((status == 0)); then status=69; fi
    # A valid, attributable report can still be incomplete file accounting.
    # Preserve its known counts rather than turning them into unknown/zero.
    if [[ -s $B_DIR/${B_EVIDENCE[$id]}/analysis.json ]] && m2t_json_read "$B_DIR/${B_EVIDENCE[$id]}/analysis.json"; then
      local counts_valid=true key
      for key in tests assertions failures errors skipped; do
        [[ ${M2T_JSON_TYPE[/counts/$key]:-} == number && ${M2T_JSON[/counts/$key]:-} =~ ^[0-9]{1,12}$ ]] || counts_valid=false
      done
      [[ $counts_valid != true ]] || B_COUNTS[$id]=$(m2t_batch_json_at /counts)
    fi
    if ((child_status != 0)); then B_STATE[$id]=failed B_REASON[$id]=child-failed; fi
    if [[ ! -f $B_DIR/${B_EVIDENCE[$id]}/return.log ]]; then
      B_STATE[$id]=incomplete B_REASON[$id]=capture-unavailable
      ((status != 0)) || status=69
    fi
    if [[ $B_CANCELLED == true ]]; then [[ $status != 0 && $status != 69 ]] || status=130; B_STATE[$id]=interrupted; fi
    if ! m2t_batch_inputs_equal "$manifest" "$saved_identity" "$saved_selection"; then
      B_STATE[$id]=incomplete B_REASON[$id]=inputs-changed; ((status != 0)) || status=69
    fi
    m2t_batch_publish || { ((status != 0)) || status=69; break; }
    ((status == 0)) || break
  done
  if [[ $B_CANCELLED == true && ( $status == 0 || $status == 69 ) ]]; then status=130; fi
  trap - INT TERM
  for id in "${B_IDS[@]}"; do
    if [[ ${B_STATE[$id]} == not_started && ( -z ${B_REASON[$id]:-} || ${B_REASON[$id]} == pending ) ]]; then B_REASON[$id]=earlier-group-stopped; fi
    [[ ${B_COUNTS[$id]:-null} != null && -n ${B_EVIDENCE[$id]:-} ]] || continue
    reports+=("${B_EVIDENCE[$id]}/junit.xml")
  done
  if ! timeout --kill-after=1 15 docker run --rm --network none --user "$(id -u):$(id -g)" -v "$B_DIR:/batch:ro" "$M2T_RUNNER_IMAGE_ID" \
    php /m2t/bin/m2t-batch-report.php aggregate "${reports[@]}" >"$B_DIR/attempts/$B_ORDINAL/aggregate.xml"; then
    B_VERIFY_REASON=aggregate-unavailable
    ((status != 0)) || status=69
  fi
  local finished_at
  if ! finished_at=$(m2t_run_now); then
    ((status != 0)) || status=69
    m2t_error 'batch completion clock unavailable; final evidence unavailable'
    return "$status"
  fi
  B_RESULT=$status B_TERMINAL=true B_FINISHED=$finished_at B_SOURCE=final-record
  case $status in 0) B_STATUS=passed ;; 130) B_STATUS=interrupted ;; 69) B_STATUS=incomplete ;; *) B_STATUS=failed ;; esac
  # The immutable final attempt snapshot must exist before a terminal root can
  # claim success. A failed write never leaves a newly published passed root.
  if ! m2t_batch_render >"$B_DIR/attempts/$B_ORDINAL/batch.json"; then
    ((status != 0)) || status=69
    m2t_error 'batch final attempt unavailable'
    return "$status"
  fi
  if ! m2t_batch_publish; then
    ((status != 0)) || status=69
    # This attempt snapshot was just generated, not prior retained evidence.
    # Without its root publication it must not stand as successful completion.
    rm -f -- "$B_DIR/attempts/$B_ORDINAL/batch.json"
    m2t_error 'batch final publication unavailable'
    return "$status"
  fi
  m2t_log "batch $B_ID: $B_STATUS (exit $status); evidence $B_DIR"
  return "$status"
}

m2t_cmd_batches() {
  [[ $# == 2 || ( $# == 3 && $3 == --json ) ]] && [[ $1 == show ]] || m2t_die 64 'usage: m2t batches show <id> [--json]'
  m2t_batch_id_valid "$2" || m2t_die 64 'invalid batch ID'
  local dir update_fd
  dir=$(m2t_batch_root)/$2
  [[ -d $dir ]] || m2t_die 64 'unknown batch ID'
  m2t_batch_safe_destination "$dir" && [[ ! -L $dir/update.lock ]] || return 1
  exec {update_fd}>"$dir/update.lock" && flock -w 2 "$update_fd" || return 1
  m2t_batch_verify "$dir" || { m2t_error 'batch integrity failure'; return 1; }
  m2t_batch_load "$dir" || return 1
  exec {update_fd}>&-
  m2t_batch_observe || return 1
  if [[ ${3:-} == --json ]]; then m2t_batch_render
  else
    local id key index verified
    verified=$(m2t_run_now) || return 1
    printf 'BATCH\tSTATE\tEXIT\tSOURCE\tVERIFIED\n%s\t%s\t%s\t%s\t%s\n' "$2" "$B_STATUS" "$B_RESULT" "$B_SOURCE" "$verified"
    printf 'GROUP\tSTATE\tCHILD\tCHILD_EXIT\tREASON\n'
    for id in "${B_IDS[@]}"; do
      printf '%s\t%s\t%s\t%s\t%s\n' "$id" "${B_STATE[$id]}" "${B_CHILD[$id]:--}" "${B_EXIT[$id]:--}" "${B_REASON[$id]:--}"
    done
    # This is the parent's scratch; the child-only assignment cannot change it.
    # shellcheck disable=SC2031
    m2t_batch_render >"$M2T_TMP/batch-summary.json" && m2t_json_read "$M2T_TMP/batch-summary.json" || return 1
    printf 'TOTALS tests=%s assertions=%s failures=%s errors=%s skipped=%s partial=%s\n' \
      "${M2T_JSON[/totals/tests]}" "${M2T_JSON[/totals/assertions]}" "${M2T_JSON[/totals/failures]}" \
      "${M2T_JSON[/totals/errors]}" "${M2T_JSON[/totals/skipped]}" "${M2T_JSON[/totals/partial]}"
    for key in selected submitted reported not_started not_observed unexpected; do
      printf '%s (%s):\n' "$key" "${M2T_JSON[/coverage/$key]}"
      for ((index=0; index<${M2T_JSON[/coverage/$key]}; index++)); do printf '  %s\n' "${M2T_JSON[/coverage/$key/$index]}"; done
    done
    printf 'File accounting is not proof of all methods or the consumer full suite.\n'
  fi
}
