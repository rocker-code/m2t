# shellcheck shell=bash
# Adapter-specific phase orchestration. GraphQL fixture hygiene is deliberately
# separate from successful installation/upgrade/DI/index receipts.
m2t_graphql_prepare_phases() {
  : "${state:?GraphQL state root required}" "${src:?GraphQL source root required}"
  local changed=0 baseline_new=0 schema final_schema backing match_status old_phase all invalid configured id remaining di_backing
  local scheduled has_baseline=0 deferred_restore=0
  local -a targets=() mode_targets=()
  local -A known=()
  m2t_stage_start 'application phase inputs'
  render_env
  m2t_phase_init graphql
  m2t_phase_begin application
  if m2t_graphql_mode_pending; then
    m2t_die "$M2T_EX_CONFIG" "previous GraphQL index mode attempt did not complete; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
  fi
  if m2t_graphql_restore_pending; then
    m2t_die "$M2T_EX_CONFIG" "previous deferred GraphQL baseline restore did not complete; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
  fi
  m2t_phase_recheck || m2t_die "$M2T_EX_CONFIG" 'snapshot/application input mismatch'
  m2t_stage_end
  m2t_timing_record fingerprint
  sql -e 'SELECT 1' >/dev/null || m2t_die "$M2T_EX_SERVICE" 'owned functional database is unavailable'
  old_phase=$(cat "$state/phase" 2>/dev/null || true)
  match_status=0
  m2t_phase_receipt matches baseline owned-database-present || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'baseline phase receipt unverifiable'
  if ((match_status == 0)) && [[ -e $state/setup.attempt ]]; then
    m2t_die "$M2T_EX_CONFIG" 'previous config/upgrade attempt did not complete; explicit reset --scope graphql required'
  fi
  if [[ -e $state/baseline.sql || -e $state/baseline.sha256 || -e $state/search.sha256 ||
    -e $state/baseline.attestation || ( -n $old_phase && $old_phase != PREPARING ) ]]; then
    if ! baseline_valid; then
      mark DIRTY
      m2t_die "$M2T_EX_CONFIG" "clean GraphQL baseline policy or backing incompatible; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
    fi
    has_baseline=1
  fi
  if ((match_status == 1)) || ! installed; then
    m2t_log 'baseline invalidated: selected dump/template changed, missing receipt or missing installed schema'
    mark PREPARING
    for id in baseline setup di index; do m2t_phase_begin "$id"; done
    rm -f "$state/inputs" "$state/baseline.sql" "$state/baseline.sha256" "$state/search.sha256" \
      "$state/baseline.attestation" "$state/setup.attempt"
    php -r '$r=new Redis(); $r->connect("valkey",6379); $r->flushAll();' \
      || m2t_die "$M2T_EX_SERVICE" 'Valkey reset before baseline preparation failed'
    reset_search || m2t_die "$M2T_EX_SERVICE" 'functional search reset failed'
    m2t-clear-database
    m2t_stage_start 'source dump import'
    dbsql < /app/.m2t-project/dump.sql || m2t_die "$M2T_EX_SERVICE" 'source dump import failed; reset GraphQL sandbox'
    m2t_phase_receipt publish baseline owned-database-present \
      || m2t_die "$M2T_EX_CONFIG" 'baseline phase publication failed'
    m2t_stage_end
    m2t_timing_record source_dump
    changed=1 baseline_new=1
  else
    m2t_log 'baseline reused: owned database and selected source baseline unchanged'
    # PREPARING may contain a verified successful upgrade followed by an
    # interrupted DI/index phase. Do not roll that upgrade back to an old dump.
    if [[ $old_phase != PREPARING ]]; then
      ((has_baseline)) || m2t_die "$M2T_EX_CONFIG" \
        "clean GraphQL baseline evidence missing; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
      if [[ $old_phase != READY ]] || ! m2t_graphql_modes_valid || ! clean_state; then
        m2t_log 'hygiene recovery: interrupted/dirty live state, not a new installation'
        mark DIRTY
        # The restored SQL can report valid indexes even after search has
        # been cleared. Keep this obligation separate from setup and mode changes.
        (umask 077; mkdir -- "$state/restore.attempt") \
          || m2t_die "$M2T_EX_CONFIG" 'cannot record pending deferred GraphQL baseline restore'
        M2T_DEFER_RESTORE_INDEX=1 restore \
          || m2t_die "$M2T_EX_SERVICE" "baseline hygiene recovery failed; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
        deferred_restore=1 baseline_new=1 changed=1
        m2t_timing_record baseline_recovery
      fi
    fi
  fi
  mark PREPARING
  schema=$(m2t_phase_schema) || m2t_die "$M2T_EX_SERVICE" 'cannot verify scoped schema state'
  match_status=0
  m2t_phase_receipt matches setup "$schema" || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'setup receipt unverifiable'
  if ((match_status == 1)); then
    [[ ! -e $state/setup.attempt ]] || m2t_die "$M2T_EX_CONFIG" \
      'previous config/upgrade attempt did not complete; explicit reset --scope graphql required'
    php /m2t/bin/m2t-phase-state.php patch-check "$M2T_PHASE_STATE" "$M2T_PHASE_INPUTS" \
      || m2t_die "$M2T_EX_CONFIG" 'changed already-applied patch or unverifiable patch state; reset --scope graphql'
    m2t_log 'setup invalidated: dependency/module/schema/config/patch inputs or backing schema changed'
    m2t_phase_begin setup
    m2t_phase_begin di
    (umask 077; printf '%s\n' "$(m2t_phase_input setup)" >"$state/setup.attempt.tmp")
    mv "$state/setup.attempt.tmp" "$state/setup.attempt"
    m2t_stage_start 'config import and upgrade'
    magento app:config:import --no-interaction || m2t_die "$M2T_EX_SERVICE" 'Magento config import failed; reset --scope graphql'
    magento setup:upgrade --keep-generated --no-interaction || m2t_die "$M2T_EX_SERVICE" 'Magento upgrade failed; reset --scope graphql'
    magento config:set web/unsecure/base_url http://m2t.test:8080/ || m2t_die "$M2T_EX_SERVICE" 'Magento base URL setup failed'
    magento config:set web/secure/base_url http://m2t.test:8080/ || m2t_die "$M2T_EX_SERVICE" 'Magento secure base URL setup failed'
    if [[ ${M2T_FUNCTIONAL_SUITE:-} == functional ]]; then
      # The guest router accepts public rewrites and rejects executable paths.
      magento config:set web/seo/use_rewrites 1 || m2t_die "$M2T_EX_SERVICE" 'Storefront URL rewrite setup failed'
    fi
    installed || m2t_die "$M2T_EX_SERVICE" 'upgraded database has no verified Magento setup schema'
    schema=$(m2t_phase_schema) || m2t_die "$M2T_EX_SERVICE" 'cannot verify upgraded schema'
    m2t_phase_receipt publish setup "$schema" || m2t_die "$M2T_EX_CONFIG" 'setup receipt publication failed'
    rm "$state/setup.attempt"
    m2t_stage_end
    m2t_timing_record config_and_upgrade
    changed=1
  else
    m2t_log 'setup reused: module/schema/patch inputs and backing schema verified; no upgrade'
  fi

  match_status=0
  backing=$(php /m2t/bin/m2t-generated-state.php verify "$src/generated" "$M2T_PHASE_STATE/generated-files.json") || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'generated-state receipt ownership/format unverifiable'
  ((match_status == 0)) || backing=unavailable
  match_status=0
  m2t_phase_receipt matches di "$backing" || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'DI receipt unverifiable'
  if [[ $backing == unavailable ]] || ((match_status == 1)); then
    m2t_log 'DI invalidated: class/method/constructor signatures, DI/module/dependency inputs or generated files changed'
    m2t_phase_begin di
    find "$src/generated" -mindepth 1 -delete
    m2t_stage_start 'DI compile'
    magento setup:di:compile || m2t_die "$M2T_EX_SERVICE" 'Magento DI compile failed; generated phase invalid'
    backing=$(php /m2t/bin/m2t-generated-state.php capture "$src/generated" "$M2T_PHASE_STATE/generated-files.json") \
      || m2t_die "$M2T_EX_CONFIG" 'compiled generated state could not be verified'
    m2t_phase_receipt publish di "$backing" || m2t_die "$M2T_EX_CONFIG" 'DI receipt publication failed'
    m2t_stage_end
    m2t_timing_record di_compile
    changed=1
  else
    m2t_log 'DI reused: signatures/configuration and compiled files verified; no full compilation'
  fi
  di_backing=$backing

  all=$(php /m2t/bin/m2t-index-state.php all "$src") \
    || m2t_die "$M2T_EX_CONFIG" 'cannot observe scoped index inventory'
  invalid=$(php /m2t/bin/m2t-index-state.php invalid "$src") \
    || m2t_die "$M2T_EX_CONFIG" 'cannot verify scoped index validity'
  while IFS= read -r id; do
    [[ -n $id ]] || continue
    [[ $id =~ ^[A-Za-z0-9_]+$ ]] || m2t_die "$M2T_EX_CONFIG" 'index observation has non-protocol output'
    known[$id]=1
  done <<<"$all"
  configured=$(php /m2t/bin/m2t-phase-state.php changed-indexes "$M2T_PHASE_STATE" "$M2T_PHASE_INPUTS") \
    || m2t_die "$M2T_EX_CONFIG" 'cannot verify changed index configuration'
  scheduled=$(m2t_graphql_scheduled_indexes) \
    || m2t_die "$M2T_EX_CONFIG" 'cannot verify scoped GraphQL index modes'
  if [[ -n $scheduled ]]; then
    mapfile -t mode_targets <<<"$scheduled"
    for id in "${mode_targets[@]}"; do
      [[ $id =~ ^[A-Za-z0-9_]+$ && -v known[$id] ]] &&
        [[ " ${M2T_GRAPHQL_REALTIME_INDEXERS[*]} " == *" $id "* ]] \
        || m2t_die "$M2T_EX_CONFIG" 'GraphQL mode observation has non-protocol output'
    done
    m2t_phase_begin index
    # Native unsubscribe may remove a changelog before saving the new mode.
    # Never route an interrupted transition through setup/schema recovery.
    if ! (umask 077; printf '%s\n' "$scheduled" >"$state/mode.attempt.tmp" &&
      mv -f "$state/mode.attempt.tmp" "$state/mode.attempt"); then
      m2t_die "$M2T_EX_CONFIG" 'cannot record pending GraphQL index mode attempt'
    fi
    m2t_stage_start 'GraphQL realtime index modes'
    magento indexer:set-mode realtime "${mode_targets[@]}" \
      || m2t_die "$M2T_EX_SERVICE" "GraphQL index mode transition failed; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
    m2t_graphql_modes_valid || m2t_die "$M2T_EX_CONFIG" 'cannot verify realtime GraphQL modes after transition'
    m2t_stage_end
  fi
  backing=$(m2t_graphql_index_backing "$all") || m2t_die "$M2T_EX_CONFIG" 'cannot hash GraphQL index policy'
  match_status=0
  m2t_phase_receipt matches index "$backing" || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'index receipt unverifiable'
  # A resumed cold preparation may not have an index receipt yet; valid status
  # imported from a dump is not evidence that it materialized this search scope.
  if ((baseline_new)) || { [[ $old_phase == PREPARING ]] && ((match_status == 1 && has_baseline == 0)); }; then
    invalid=$all
  fi
  while IFS= read -r id; do
    [[ $id =~ ^[A-Za-z0-9_]+$ ]] || continue
    [[ -v known[$id] ]] || continue
    targets+=("$id")
  done < <(printf '%s\n' "$invalid" "$configured" "${mode_targets[@]}" | LC_ALL=C sort -u)
  if ((deferred_restore && ${#targets[@]} == 0)); then
    m2t_die "$M2T_EX_CONFIG" "no registered indexes to materialize after deferred GraphQL restore; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
  fi
  if ((${#targets[@]} > 0 || match_status == 1)); then
    m2t_phase_begin index
    m2t_stage_start 'targeted index recovery'
    if ((${#targets[@]})); then
      m2t_log "indexes invalid/configuration-changed: ${targets[*]}"
      magento indexer:reindex "${targets[@]}" || m2t_die "$M2T_EX_SERVICE" 'targeted Magento reindex failed'
    else
      m2t_log 'index receipt refreshed after validity observation; no reindex required'
    fi
    remaining=$(php /m2t/bin/m2t-index-state.php invalid "$src") \
      || m2t_die "$M2T_EX_CONFIG" 'index recovery could not be verified'
    [[ -z $remaining ]] || m2t_die "$M2T_EX_SERVICE" 'Magento indexes remain invalid after targeted recovery'
    m2t_graphql_modes_valid || m2t_die "$M2T_EX_CONFIG" 'cannot verify GraphQL modes after index recovery'
    m2t_phase_receipt publish index "$backing" || m2t_die "$M2T_EX_CONFIG" 'index receipt publication failed'
    m2t_stage_end
    m2t_timing_record targeted_index
    changed=1
  else
    m2t_log 'indexes reused: current index validity/configuration verified; no full reindex'
  fi
  # Indexers can legitimately create replica/changelog tables after upgrade.
  # Bind successful setup to that verified final schema, not an intermediate
  # pre-index shape that would cause an unnecessary upgrade on the warm run.
  final_schema=$(m2t_phase_schema) || m2t_die "$M2T_EX_SERVICE" 'cannot verify final application schema'
  if [[ $final_schema != "$schema" ]]; then
    ((changed)) || m2t_die "$M2T_EX_CONFIG" 'schema changed outside a prepared phase; explicit reset --scope graphql required'
    installed || m2t_die "$M2T_EX_SERVICE" 'final application installation backing state invalid'
    schema=$final_schema
    m2t_phase_receipt publish setup "$schema" || m2t_die "$M2T_EX_CONFIG" 'final setup backing receipt publication failed'
  fi
  flush || m2t_die "$M2T_EX_SERVICE" 'Magento cache flush failed during phase preparation'
  if ((changed)) || [[ $old_phase == PREPARING ]]; then
    m2t_stage_start 'baseline capture'
    m2t_phase_recheck || m2t_die "$M2T_EX_CONFIG" 'application inputs moved before readiness'
    printf '%s\n' "$(m2t_phase_input setup)" >"$state/inputs.tmp"
    mv "$state/inputs.tmp" "$state/inputs"
    if ! (installed && m2t_graphql_capture_baseline); then
      m2t_die "$M2T_EX_SERVICE" 'cannot capture verified GraphQL database/search baseline'
    fi
    m2t_stage_end
    m2t_timing_record baseline_capture
  fi
  m2t_phase_recheck || m2t_die "$M2T_EX_CONFIG" 'application inputs moved before readiness'
  backing=$(printf '%s\0%s\0%s' "$schema" "$di_backing" "$backing" | sha256sum | cut -d' ' -f1)
  if ((${#mode_targets[@]})); then
    rm -- "$state/mode.attempt" || m2t_die "$M2T_EX_CONFIG" 'cannot complete GraphQL index mode attempt'
  fi
  m2t_phase_receipt publish application "$backing" readiness \
    || m2t_die "$M2T_EX_CONFIG" 'application readiness receipt publication failed'
  # Keep the obligation through verified reindex, baseline and application
  # publication. An interruption after removal has all the final backing.
  if ((deferred_restore)); then
    rmdir -- "$state/restore.attempt" || m2t_die "$M2T_EX_CONFIG" 'cannot complete deferred GraphQL baseline restore'
  fi
  mark READY
}

m2t_graphql_verify_application() {
  local schema di all invalid backing
  if m2t_graphql_mode_pending || m2t_graphql_restore_pending; then return "$M2T_EX_CONFIG"; fi
  m2t_phase_init graphql
  m2t_phase_recheck || return "$M2T_EX_CONFIG"
  schema=$(m2t_phase_schema) || return "$M2T_EX_SERVICE"
  di=$(php /m2t/bin/m2t-generated-state.php verify /app/src/generated "$M2T_PHASE_STATE/generated-files.json") \
    || return "$M2T_EX_CONFIG"
  all=$(php /m2t/bin/m2t-index-state.php all /app/src) || return "$M2T_EX_CONFIG"
  invalid=$(php /m2t/bin/m2t-index-state.php invalid /app/src) || return "$M2T_EX_CONFIG"
  [[ -z $invalid ]] || return "$M2T_EX_CONFIG"
  m2t_graphql_modes_valid || return "$M2T_EX_CONFIG"
  backing=$(m2t_graphql_index_backing "$all") || return "$M2T_EX_CONFIG"
  backing=$(printf '%s\0%s\0%s' "$schema" "$di" "$backing" | sha256sum | cut -d' ' -f1)
  m2t_phase_receipt matches application "$backing" readiness || return "$M2T_EX_CONFIG"
}
