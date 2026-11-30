# shellcheck shell=bash
# Called from m2t-graphql under scoped host/runner quiescence. The private
# original and its checksums outlive every failed attempt and any rollback.
# shellcheck disable=SC2154
m2t_graphql_search_pending() {
  [[ -e $state/search-transition || -L $state/search-transition ]]
}

m2t_graphql_search_cancel_check() {
  local transition=$1
  [[ $transition =~ ^[a-f0-9]{32}$ && ${M2T_HTTP_QUIESCED:-} == 1 ]] || return 78
  [[ -d $state && ! -L $state ]] || return 78
  ! m2t_graphql_search_pending || return 78
  [[ ! -e $state/search-transition-$transition && ! -L $state/search-transition-$transition ]] || return 78
  # Any staging directory may be an interrupted private proof publication.
  ! compgen -G "$state/.search-proof.*" >/dev/null
}

# #60 dumps are intentionally byte-compatible with existing baselines and
# omit events. Certify that omitted object class separately on the target DB,
# using the already verified scoped account (ALL on its schema).
m2t_graphql_search_no_events() {
  local events
  events=$(sql -NB -e 'SELECT COUNT(*) FROM information_schema.EVENTS WHERE EVENT_SCHEMA=DATABASE()') || return 78
  if [[ $events != 0 ]]; then
    m2t_error 'GraphQL search transition cannot attest database events omitted by the baseline dump'
    return 78
  fi
}

m2t_graphql_search_dump() {
  m2t_graphql_search_no_events && dbdump > "$1" && m2t_graphql_search_no_events
}

m2t_graphql_search_clock() {
  sql -NB -e "SELECT DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%d %H:%i:%s')"
}

m2t_graphql_search_window() {
  local intent=$1 dir=$2 now
  now=$(m2t_graphql_search_clock) || return "$?"
  [[ $now =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}\ [0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || return 78
  php -r '
    [$file,$operation,$now]=array_slice($argv,1);
    $attempts=json_decode(file_get_contents($file),true,512,JSON_THROW_ON_ERROR);
    $last=array_key_last($attempts);
    if ($last !== null && $attempts[$last]["end"] === null) {
        if ($operation !== "close" || $now < $attempts[$last]["start"]) exit(78);
        $attempts[$last]["end"]=$now;
    } elseif ($operation === "open") {
        if ($last !== null && $now < $attempts[$last]["end"]) exit(78);
        $attempts[]=["start"=>$now,"end"=>null];
    } else {
        exit(0);
    }
    $handle=fopen($file . ".tmp","wb");
    $bytes=json_encode($attempts,JSON_THROW_ON_ERROR) . PHP_EOL;
    if (fwrite($handle,$bytes)!==strlen($bytes) || !fsync($handle) || !fclose($handle)
        || !rename($file . ".tmp",$file)) exit(78);
  ' "$dir/windows.json" "$intent" "$now" && sync -f "$dir"
}

m2t_graphql_search_input() {
  [[ ${M2T_SEARCH_SOURCE_FINGERPRINT:-} =~ ^sha256:[a-f0-9]{64}$ ]] || return 78
  printf 'v1\n%s\n%s\n%s\n%s\n%s\n%s\n' "$1" "$M2T_ENVIRONMENT_DIGEST" "$M2T_DB_ID" "$M2T_SEARCH_SOURCE_FINGERPRINT" \
    "$(m2t_graphql_policy)" "$(sha256sum "$M2T_PHASE_INPUTS" | cut -d' ' -f1)"
}

m2t_graphql_search_observe() {
  php -d memory_limit=4G /m2t/bin/m2t-catalogsearch-reindex.php observe "$src" "$1"
}

m2t_graphql_search_materialized() {
  local aliases=$1 stores=$2
  php -r '
    $aliases=json_decode($argv[1],true,512,JSON_THROW_ON_ERROR);
    $stores=json_decode($argv[2],true,512,JSON_THROW_ON_ERROR)["stores"];
    foreach ($stores as $store) {
      $wanted="m2t_functional_product_".$store;
      $matching=array_values(array_filter($aliases,static fn($row)=>($row["alias"]??null)===$wanted));
      if(count($matching)!==1 || !str_starts_with($matching[0]["index"]??"", $wanted."_v")) exit(78);
    }
  ' "$aliases" "$stores"
}

m2t_graphql_search_transition() (
  set -e
  umask 077
  local intent=$1 transition=$2 dir="$state/search-transition" archive="$state/search-transition-$2"
  local staging observation aliases
  trap 'result=$?; if ((result)); then m2t_error "scoped GraphQL search proof failed; original SQL evidence remains private"; fi' EXIT
  [[ $transition =~ ^[a-f0-9]{32}$ && ${M2T_HTTP_QUIESCED:-} == 1 ]] || return 78
  [[ ! -e $state/setup.attempt && ! -L $state/setup.attempt ]] || return 78
  ! m2t_graphql_mode_pending && ! m2t_graphql_restore_pending || return 78
  render_env
  m2t_phase_init graphql
  m2t_phase_recheck
  m2t_graphql_modes_valid
  if ! m2t_graphql_search_pending && [[ -e $archive || -L $archive ]]; then
    [[ -d $archive && ! -L $archive && $(cat "$archive/complete") == "$transition" ]] || return 78
    mv -T -- "$archive" "$dir"
    sync -f "$state"
  fi
  if ! m2t_graphql_search_pending; then
    [[ $intent == search-prove && $(cat "$state/phase") == READY ]] || return 78
    baseline_valid
    m2t_graphql_verify_application
    m2t_graphql_search_no_events
    clean_state
    m2t_graphql_search_no_events
    observation=$(m2t_graphql_search_observe valid)
    staging=$(mktemp -d "$state/.search-proof.XXXXXXXX")
    cp -- "$state/baseline.sql" "$staging/original.sql"
    m2t_graphql_search_input "$transition" > "$staging/authority"
    printf '%s\n' "$observation" > "$staging/observation"
    php /m2t/bin/m2t-search-sql-proof.php snapshot "$staging/original.sql" \
      "$(php -r 'echo json_encode(json_decode($argv[1],true)["stores"]);' "$observation")" > "$staging/proof.json"
    printf '[]\n' > "$staging/windows.json"
    (cd "$staging" && sha256sum original.sql proof.json authority observation > SHA256SUMS)
    sync -f "$staging"
    mv -T -- "$staging" "$dir"
    sync -f "$state"
  fi
  [[ -d $dir && ! -L $dir ]] || return 78
  (cd "$dir" && sha256sum --quiet -c SHA256SUMS)
  cmp -s "$dir/authority" <(m2t_graphql_search_input "$transition")
  # The host has checked detached process and HTTP liveness again. This is
  # the first safe upper bound for a write that committed before interruption.
  observation=$(m2t_graphql_search_observe partial)
  php -r '
    $old=json_decode(file_get_contents($argv[1]),true); $live=json_decode($argv[2],true);
    if ($old["stores"]!==$live["stores"] || $old["state_id"]!==$live["state_id"]) exit(78);
  ' "$dir/observation" "$observation"
  m2t_graphql_search_window close "$dir"
  m2t_graphql_search_dump "$dir/live.sql"
  php /m2t/bin/m2t-search-sql-proof.php partial "$dir/original.sql" "$dir/live.sql" \
    "$dir/proof.json" "$dir/windows.json"
  mark PREPARING
  [[ $intent == search-reindex ]] || return 0
  m2t_graphql_search_window open "$dir"
  php -d memory_limit=4G /m2t/bin/m2t-catalogsearch-reindex.php reindex "$src" partial >/dev/null
  m2t_graphql_search_window close "$dir"
  m2t_graphql_search_dump "$dir/live.sql"
  php /m2t/bin/m2t-search-sql-proof.php complete "$dir/original.sql" "$dir/live.sql" \
    "$dir/proof.json" "$dir/windows.json"
  m2t_graphql_modes_valid
  aliases=$(curl -fsS --max-time 10 'http://search:9200/_cat/aliases/m2t_functional_*?format=json&h=alias,index')
  m2t_graphql_search_materialized "$aliases" "$observation"
  m2t_phase_recheck
  # Publish exactly the SQL bytes checked above, paired with the new search
  # digest. The host journal remains active until it re-attests the container.
  m2t_graphql_capture_baseline "$dir/live.sql"
  m2t_graphql_verify_application
  clean_state
  m2t_graphql_search_no_events
  printf '%s\n' "$transition" > "$dir/complete"
  sync -f "$dir"
)

m2t_graphql_search_commit() {
  local transition=$1 dir="$state/search-transition" evidence="$state/search-transition-$1"
  [[ $transition =~ ^[a-f0-9]{32}$ && ${M2T_HTTP_QUIESCED:-} == 1 ]] || return 78
  if [[ -d $dir && ! -L $dir ]]; then
    [[ $(cat "$dir/complete") == "$transition" && ! -e $evidence && ! -L $evidence ]] || return 78
    mv -T -- "$dir" "$evidence" && sync -f "$state" || return "$?"
  fi
  [[ -d $evidence && ! -L $evidence && $(cat "$evidence/complete") == "$transition" ]] || return 78
  render_env
  m2t_graphql_verify_application &&
    (cd "$evidence" && sha256sum --quiet -c SHA256SUMS) &&
    cmp -s "$evidence/authority" <(m2t_graphql_search_input "$transition") &&
    baseline_valid && m2t_graphql_search_no_events && clean_state && m2t_graphql_search_no_events && mark READY
}
