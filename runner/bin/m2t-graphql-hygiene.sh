#!/usr/bin/env bash
# Called after HTTP is quiesced by the host coordinator. A failed test remains
# authoritative even when subsequent baseline recovery also fails.
m2t_graphql_hygiene() {
  local status=$1 hygiene_status=0 search_clean=0
  local hygiene_state=${state:?GraphQL state path required}
  m2t_stage_start 'data hygiene'
  if ! m2t_graphql_mode_pending && ! m2t_graphql_restore_pending && baseline_valid && dbdump >"$hygiene_state/after.tmp"; then
    if m2t-search-digest >"$hygiene_state/search-after.tmp" &&
      cmp -s "$hygiene_state/search.sha256" "$hygiene_state/search-after.tmp"; then
      search_clean=1
    fi
    if ((status == 0 && search_clean == 1)) &&
      cmp -s "$hygiene_state/baseline.sql" "$hygiene_state/after.tmp" && (m2t_graphql_verify_application); then
      m2t_log 'database and functional search baselines match; flushing mutable cache'
      if ! flush || ! mark READY; then
        mark DIRTY || true
        hygiene_status=$M2T_EX_SERVICE
        status=$M2T_EX_SERVICE
      fi
    else
      m2t_log 'HTTP/fixture data differs from clean baseline; restoring before reuse'
      if ! mark DIRTY || ! restore; then
        m2t_warn 'baseline restore failed; state quarantined'
        hygiene_status=$M2T_EX_SERVICE
        ((status != 0)) || status=$M2T_EX_SERVICE
      fi
    fi
  else
    mark DIRTY || true
    m2t_warn "could not verify GraphQL baseline hygiene; ${M2T_GRAPHQL_RESET_HINT:-explicit reset --scope graphql required}"
    hygiene_status=$M2T_EX_SERVICE
    ((status != 0)) || status=$M2T_EX_SERVICE
  fi
  rm -f "$hygiene_state/after.tmp" "$hygiene_state/search-after.tmp"
  m2t_stage_end "$hygiene_status"
  if ((hygiene_status != 0)); then progress_failure 'data hygiene' "$hygiene_status"; fi
  m2t_timing_record hygiene "$status"
  return "$hygiene_status"
}
