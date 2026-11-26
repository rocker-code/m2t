# shellcheck shell=bash
# Loaded by owned application runners, under the selected workspace lock.
m2t_phase_init() {
  local scope=$1
  [[ ${M2T_DB_ID:-} =~ ^[a-f0-9]{64}$ && ${M2T_VENDOR_KEY:-} =~ ^[a-f0-9]{64}$ ]] \
    || m2t_die "$M2T_EX_CONFIG" 'application phase identity missing; use the v2 host coordinator'
  M2T_PHASE_STATE=/m2t/state/phases-v2
  M2T_PHASE_INPUTS=/m2t/etc/phase-inputs.json
  M2T_PHASE_SCOPE=$scope
  M2T_PHASE_ROOT=/app
  # Integration's deployed test modules are runtime outputs, not host inputs.
  [[ $scope != integration ]] || M2T_PHASE_ROOT=/src
  (umask 077; mkdir -p "$M2T_PHASE_STATE")
  # Computing the whole inventory also validates private storage before reuse.
  php /m2t/bin/m2t-phase-state.php inventory "$M2T_PHASE_ROOT" "$scope" "$M2T_VENDOR_KEY" "$M2T_DB_ID" \
    "$M2T_PHASE_STATE/vendor-inputs-v3-$M2T_VENDOR_KEY.json" >"$M2T_PHASE_INPUTS.tmp" \
    || m2t_die "$M2T_EX_CONFIG" 'application inputs could not be parsed/verified; no phase reused'
  chmod 600 "$M2T_PHASE_INPUTS.tmp"
  mv -f "$M2T_PHASE_INPUTS.tmp" "$M2T_PHASE_INPUTS"
}

m2t_phase_recheck() {
  php /m2t/bin/m2t-phase-state.php inventory /src "$M2T_PHASE_SCOPE" \
    "$M2T_VENDOR_KEY" "$M2T_DB_ID" "$M2T_PHASE_STATE/vendor-inputs-v3-$M2T_VENDOR_KEY.json" \
    >"$M2T_PHASE_INPUTS.check" || return "$M2T_EX_CONFIG"
  cmp -s "$M2T_PHASE_INPUTS" "$M2T_PHASE_INPUTS.check" || {
    m2t_error 'application phase inputs moved during preparation; no current phase success published'
    return "$M2T_EX_CONFIG"
  }
  rm -f "$M2T_PHASE_INPUTS.check"
}

m2t_phase_input() {
  php -r '$v=json_decode(file_get_contents($argv[1]),true,flags:JSON_THROW_ON_ERROR); echo $v[$argv[2]];' \
    "$M2T_PHASE_INPUTS" "$1"
}

m2t_phase_receipt() {
  local operation=$1 phase=$2 backing=$3 input_phase=${4:-$2} vendor=$M2T_VENDOR_KEY
  # Baseline and index configuration have independent lifetimes from vendor.
  [[ $phase != baseline && $phase != index ]] || vendor=independent
  [[ $operation != publish ]] || m2t_phase_recheck || return "$?"
  php /m2t/bin/m2t-phase-state.php "$operation" "$M2T_PHASE_STATE" "$phase" \
    "$(m2t_phase_input "$input_phase")" "$vendor" "$M2T_DB_ID" "$backing" "$M2T_PHASE_INPUTS"
}

m2t_phase_begin() {
  php /m2t/bin/m2t-phase-state.php begin "$M2T_PHASE_STATE" "$1"
}

m2t_phase_sql() {
  MYSQL_PWD=$M2T_DB_PASSWORD mariadb --skip-ssl -h "$M2T_DB_HOST" -u "$M2T_DB_USER" "$M2T_DB_NAME" -N -B "$@"
}

m2t_phase_schema() {
  m2t_phase_sql -e 'SELECT TABLE_NAME,COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COALESCE(COLUMN_DEFAULT,"<null>"),EXTRA
    FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME,ORDINAL_POSITION' \
    | sha256sum | cut -d' ' -f1
}
