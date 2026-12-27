# shellcheck shell=bash
# The GraphQL runner supplies the scope's state and application snapshot paths.
# shellcheck disable=SC2154
# Only GraphQL owns this policy. The observer and native Magento command are
# shared with other scopes, whose modes this policy must not change.
readonly -a M2T_GRAPHQL_REALTIME_INDEXERS=(
  cataloginventory_stock catalog_category_product catalog_product_category
  catalog_product_attribute inventory catalog_product_price catalogsearch_fulltext
)

m2t_graphql_setup_present() {
  local modules patches
  modules=$(dbsql -N -B -e 'SELECT COUNT(*) FROM setup_module' 2>/dev/null) || return 1
  [[ $modules =~ ^[1-9][0-9]*$ ]] && return 0
  # Declarative installs such as Magento Open Source 2.4.9 keep setup_module
  # empty. Only a successful empty result permits checking applied patches.
  [[ $modules == 0 ]] || return 1
  patches=$(dbsql -N -B -e 'SELECT COUNT(patch_name) FROM patch_list' 2>/dev/null) || return 1
  [[ $patches =~ ^[1-9][0-9]*$ ]]
}

m2t_graphql_policy() {
  local policy=(realtime-v1 "${M2T_GRAPHQL_REALTIME_INDEXERS[@]}")
  if [[ ${M2T_SCOPE:-} == graphql ]]; then
    policy+=(http://m2t.test:8080/)
  fi
  printf '%s\n' "${policy[@]}" | sha256sum | cut -d' ' -f1
}

m2t_graphql_scheduled_indexes() {
  php /m2t/bin/m2t-index-state.php scheduled "$src" "${M2T_GRAPHQL_REALTIME_INDEXERS[@]}"
}

m2t_graphql_modes_valid() {
  local scheduled
  scheduled=$(m2t_graphql_scheduled_indexes) && [[ -z $scheduled ]]
}

m2t_graphql_mode_pending() {
  [[ -e $state/mode.attempt || -L $state/mode.attempt ]]
}

m2t_graphql_restore_pending() {
  [[ -e $state/restore.attempt || -L $state/restore.attempt ]]
}

m2t_graphql_index_backing() {
  local policy
  policy=$(m2t_graphql_policy) || return
  printf '%s\0%s' "$policy" "$1" | sha256sum | cut -d' ' -f1
}

m2t_graphql_baseline_manifest() {
  local policy search
  policy=$(m2t_graphql_policy) || return
  search=$(cat "$2") && [[ $search =~ ^[a-f0-9]{64}$ ]] || return 1
  printf 'realtime-v1 %s\n%s\n%s\n' "$policy" "$1" "$search"
}

baseline_valid() {
  local checksum manifest
  [[ -s $state/baseline.sql && -s $state/baseline.sha256 && -s $state/search.sha256 &&
     -s $state/baseline.attestation ]] || return 1
  checksum=$(sha256sum "$state/baseline.sql") || return
  checksum=${checksum%% *}
  cmp -s "$state/baseline.sha256" <(printf '%s  baseline.sql\n' "$checksum") || return 1
  manifest=$(m2t_graphql_baseline_manifest "$checksum" "$state/search.sha256") || return
  cmp -s "$state/baseline.attestation" <(printf '%s\n' "$manifest")
}

m2t_graphql_capture_baseline() (
  umask 077
  local checksum
  dbdump >"$state/baseline.tmp" && [[ -s $state/baseline.tmp ]] || return 1
  checksum=$(sha256sum "$state/baseline.tmp") || return
  checksum=${checksum%% *}
  printf '%s  baseline.sql\n' "$checksum" >"$state/baseline.sha256.tmp" &&
    m2t-search-digest >"$state/search.tmp" &&
    m2t_graphql_baseline_manifest "$checksum" "$state/search.tmp" >"$state/baseline.attestation.tmp" || return 1
  # Remove the previous proof before replacing any of its backing files. The
  # final rename is the only publication point, under the selected scope lock.
  rm -f "$state/baseline.attestation" &&
    mv -f "$state/baseline.tmp" "$state/baseline.sql" &&
    mv -f "$state/baseline.sha256.tmp" "$state/baseline.sha256" &&
    mv -f "$state/search.tmp" "$state/search.sha256" &&
    mv -f "$state/baseline.attestation.tmp" "$state/baseline.attestation" &&
    baseline_valid
)
