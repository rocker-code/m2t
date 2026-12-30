# shellcheck shell=bash
# The integration test framework owns installation of its sandbox. Unsupported
# in-place schema/patch upgrades are explicit reset guidance, never silent SQL
# mutation or a reset of another worktree's/GraphQL database.
m2t_integration_phase_prepare() {
  local schema tables match_status backing
  m2t_phase_init integration
  m2t_phase_recheck || m2t_die "$M2T_EX_CONFIG" 'integration phase inputs moved'
  schema=$(m2t_phase_schema) || m2t_die "$M2T_EX_SERVICE" 'cannot verify integration schema'
  tables=$(m2t_phase_sql -e 'SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()') \
    || m2t_die "$M2T_EX_SERVICE" 'cannot observe integration database backing'
  [[ $tables =~ ^[0-9]+$ ]] || m2t_die "$M2T_EX_CONFIG" 'integration schema observation invalid'
  M2T_INTEGRATION_INSTALL_PENDING=0 M2T_INTEGRATION_DI_PENDING=0
  if ((tables == 0)); then
    m2t_phase_begin integration
    m2t_phase_begin di
    M2T_INTEGRATION_INSTALL_PENDING=1
    m2t_log 'integration installation pending: owned schema empty; Magento bootstrap installs this scope only'
  else
    match_status=0
    m2t_phase_receipt matches integration "$schema" setup || match_status=$?
    ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'integration preparation receipt unverifiable'
    if ((match_status == 1)); then
      m2t_die "$M2T_EX_CONFIG" \
        'integration module/schema/patch/dependency inputs or backing state changed; in-place sandbox upgrade unsupported, explicit reset --scope integration required'
    fi
    m2t_log 'integration installation reused: inputs and backing schema verified; no upgrade/reinstall for restart'
  fi
  match_status=0
  backing=$(php /m2t/bin/m2t-generated-state.php verify /app/src/generated "$M2T_PHASE_STATE/generated-files.json") \
    || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'integration generated receipt ownership/format unverifiable'
  ((match_status == 0)) || backing=unavailable
  match_status=0
  m2t_phase_receipt matches di "$backing" || match_status=$?
  ((match_status <= 1)) || m2t_die "$M2T_EX_CONFIG" 'integration generated-state receipt unverifiable'
  if [[ $backing == unavailable ]] || ((match_status == 1)); then
    m2t_phase_begin di
    find /app/src/generated -mindepth 1 -delete
    while IFS= read -r -d '' directory; do
      find "$directory" -mindepth 1 -delete
    done < <(find /app/src/dev/tests/integration/tmp -mindepth 2 -maxdepth 2 -type d -name generated -print0)
    M2T_INTEGRATION_DI_PENDING=1
    m2t_log 'integration DI invalidated: signatures/configuration/dependencies or generated files changed; bootstrap regenerates on demand, no full compile'
  else
    m2t_log 'integration DI reused: signatures/configuration and required generated files verified'
  fi
}

m2t_integration_setup_present() {
  local modules
  modules=$(m2t_phase_sql -e 'SELECT COUNT(*) FROM setup_module') || return 1
  if [[ $modules == 0 ]]; then
    # Declarative installs record applied patches instead of legacy module versions.
    modules=$(m2t_phase_sql -e 'SELECT COUNT(patch_name) FROM patch_list') || return 1
  fi
  [[ $modules =~ ^[1-9][0-9]*$ ]]
}

m2t_integration_phase_stage() {
  local schema backing
  m2t_integration_setup_present ||
    m2t_die "$M2T_EX_SERVICE" 'integration bootstrap did not leave a verified Magento setup schema'
  schema=$(m2t_phase_schema) || m2t_die "$M2T_EX_SERVICE" 'cannot verify completed integration schema'
  if [[ ${M2T_INTEGRATION_DI_PENDING:-1} == 1 ]]; then
    backing=$(php /m2t/bin/m2t-generated-state.php capture-empty /app/src/generated "$M2T_PHASE_STATE/operation-generated.json") \
      || m2t_die "$M2T_EX_CONFIG" 'cannot verify integration generated state'
  else
    backing=$(php /m2t/bin/m2t-generated-state.php verify /app/src/generated "$M2T_PHASE_STATE/generated-files.json") \
      || m2t_die "$M2T_EX_CONFIG" 'integration generated state moved before staging'
  fi
  m2t_phase_recheck || m2t_die "$M2T_EX_CONFIG" 'integration inputs moved during execution'
  php -r '
    $v=["nonce"=>$argv[2],"invocation"=>$argv[3],"schema"=>$argv[4],"generated"=>$argv[5],
      "di_pending"=>$argv[6],"inputs"=>hash_file("sha256",$argv[7])];
    file_put_contents($argv[1].".tmp",json_encode($v,JSON_THROW_ON_ERROR));
    chmod($argv[1].".tmp",0600); rename($argv[1].".tmp",$argv[1]);
  ' "$M2T_PHASE_STATE/operation-stage.json" "${M2T_DB_OPERATION:?}" "${M2T_RUN_ID:?}" \
    "$schema" "$backing" "$M2T_INTEGRATION_DI_PENDING" "$M2T_PHASE_INPUTS" \
    || m2t_die "$M2T_EX_CONFIG" 'integration results could not be staged'
  m2t_log 'integration results staged; ownership attestation required before phase publication'
}

m2t_integration_phase_publish() {
  local schema backing pending generated verify_only=${1:-0}
  m2t_phase_init integration
  schema=$(m2t_phase_schema) || return "$M2T_EX_SERVICE"
  pending=$(php -r '
    $v=json_decode(file_get_contents($argv[1]),true,flags:JSON_THROW_ON_ERROR);
    if($v["nonce"]!==$argv[2] || $v["invocation"]!==$argv[3] || $v["schema"]!==$argv[4]
      || $v["inputs"]!==hash_file("sha256",$argv[5])) exit(78);
    echo $v["di_pending"];
  ' "$M2T_PHASE_STATE/operation-stage.json" "${M2T_DB_OPERATION:?}" "${M2T_RUN_ID:?}" \
    "$schema" "$M2T_PHASE_INPUTS") || return "$M2T_EX_CONFIG"
  generated=$M2T_PHASE_STATE/generated-files.json
  if [[ $pending == 1 && -f $M2T_PHASE_STATE/operation-generated.json ]]; then
    generated=$M2T_PHASE_STATE/operation-generated.json
  fi
  backing=$(php /m2t/bin/m2t-generated-state.php verify /app/src/generated "$generated") \
    || return "$M2T_EX_CONFIG"
  php -r '$v=json_decode(file_get_contents($argv[1]),true);exit($v["generated"]===$argv[2]?0:78);' \
    "$M2T_PHASE_STATE/operation-stage.json" "$backing" || return "$M2T_EX_CONFIG"
  [[ $verify_only != 1 ]] || return 0
  if [[ $pending == 1 ]]; then
    # Repeating publication after a host/catalog gap is idempotent.
    [[ $generated == "$M2T_PHASE_STATE/generated-files.json" ]] \
      || mv "$generated" "$M2T_PHASE_STATE/generated-files.json"
    m2t_phase_receipt publish di "$backing" || return "$M2T_EX_CONFIG"
  fi
  m2t_phase_receipt publish integration "$schema" setup || return "$M2T_EX_CONFIG"
  m2t_log 'integration successful phase receipts published after host ownership attestation'
}
