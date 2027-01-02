# shellcheck shell=bash
# Independent private receipts for unit, static, REST, SOAP, Functional and exec.
m2t_output_begin() {
  local kind=$1 root id attempt
  M2T_OUTPUT_INTERACTIVE=0
  [[ -t 0 && -t 1 ]] && M2T_OUTPUT_INTERACTIVE=1
  root=${XDG_STATE_HOME:-$HOME/.local/state}/m2t/executions
  [[ $root == /* && ! -L $root && ! -L ${root%/*} ]] || return 1
  (umask 077; mkdir -p -- "$root") || return 1
  for ((attempt=0; attempt<5; attempt++)); do
    id=$kind-$(date -u +%Y%m%dT%H%M%SZ)-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n') || return 1
    if (umask 077; mkdir -- "$root/$id") 2>/dev/null; then break; fi
  done
  ((attempt < 5)) || return 1
  M2T_OUTPUT_DIR=$root/$id
  M2T_OUTPUT_ID=$id
  M2T_OUTPUT_STARTED=$(m2t_clock_ms) || M2T_OUTPUT_STARTED=
  (umask 077; : >"$M2T_OUTPUT_DIR/output.log") || return 1
  exec {M2T_OUTPUT_STDOUT}>&1 {M2T_OUTPUT_STDERR}>&2
  exec > >(exec tee --ignore-interrupts --output-error=exit -a "$M2T_OUTPUT_DIR/output.log" >/dev/null 2>&"$M2T_OUTPUT_STDERR")
  M2T_OUTPUT_WRITER_OUT=$!
  exec 2> >(exec tee --ignore-interrupts --output-error=exit -a "$M2T_OUTPUT_DIR/output.log" >/dev/null 2>&"$M2T_OUTPUT_STDERR")
  M2T_OUTPUT_WRITER_ERR=$!
}

# Publish the ID, physical root and original start together, independently of
# the final receipt. NUL separators preserve arbitrary directory names.
m2t_output_associate() {
  local file=$M2T_OUTPUT_DIR/selection
  if ! (umask 077
    printf '%s\0' "$M2T_OUTPUT_ID" "$1" "$M2T_OUTPUT_STARTED" >"$file.tmp" &&
      mv -T -- "$file.tmp" "$file") 2>/dev/null; then
    printf 'm2t: warning: log selection unavailable; use the execution ID\n' >&"$M2T_OUTPUT_STDERR"
  fi
}

m2t_output_finish() {
  local status=$1 phase=$2 writer i incomplete=false duration=unavailable
  [[ -n ${M2T_OUTPUT_WRITER_ERR:-} ]] || return "$status"
  exec 1>&"$M2T_OUTPUT_STDOUT" 2>&"$M2T_OUTPUT_STDERR"
  exec {M2T_OUTPUT_STDOUT}>&- {M2T_OUTPUT_STDERR}>&-
  for writer in "$M2T_OUTPUT_WRITER_OUT" "$M2T_OUTPUT_WRITER_ERR"; do
    for ((i=0; i<40; i++)); do
      m2t_run_pid_ticks "$writer" >/dev/null 2>&1 || break
      sleep .05
    done
    if m2t_run_pid_ticks "$writer" >/dev/null 2>&1; then
      kill -KILL "$writer" 2>/dev/null || true
      incomplete=true
    fi
    wait "$writer" 2>/dev/null || incomplete=true
  done
  [[ -f $M2T_OUTPUT_DIR/output.log && ! -L $M2T_OUTPUT_DIR/output.log && -r $M2T_OUTPUT_DIR/output.log ]] || incomplete=true
  if [[ -n ${M2T_OUTPUT_STARTED:-} ]]; then
    local now elapsed
    now=$(m2t_clock_ms) && elapsed=$(m2t_clock_elapsed "$M2T_OUTPUT_STARTED" "$now") || elapsed=
    [[ $elapsed =~ ^[0-9]+$ ]] && duration=${elapsed}ms
  fi
  # Only publish a complete receipt once both writers have drained. A
  # partial capture remains inspectable but is never advertised as complete.
  if [[ $incomplete == false ]]; then
    if ! (umask 077
      printf 'execution=%s\nstatus=%s\nphase=%s\nduration=%s\nlog=%s\n' \
        "$M2T_OUTPUT_ID" "$status" "$phase" "$duration" "$M2T_OUTPUT_DIR/output.log" \
        >"$M2T_OUTPUT_DIR/result.tmp" &&
        mv -T -- "$M2T_OUTPUT_DIR/result.tmp" "$M2T_OUTPUT_DIR/result"); then
      incomplete=true
    fi
  fi
  local detail=''
  if [[ $M2T_OUTPUT_ID == rest-* || $M2T_OUTPUT_ID == soap-* || $M2T_OUTPUT_ID == functional-* ]]; then
    local api=${M2T_OUTPUT_ID%%-*} label
    label=${api^^}
    local log=available
    if [[ $incomplete == true ]]; then
      log=incomplete
      if ((status == 0)); then status=78; phase=capture; fi
    fi
    detail=${M2T_API_DETAIL:+$M2T_API_DETAIL | }
    if [[ $api == functional ]]; then
      label=Functional
      if [[ $incomplete == true ]]; then echo 'Functional capture incomplete.' >&2; fi
      printf 'm2t logs %s --tail 30\n' "$M2T_OUTPUT_ID" >&2
    fi
    if ((status == 0)); then
      printf 'M2T: passed | %sexecution %s | exit 0 | duration %s | private log %s\n' \
        "$detail" "$M2T_OUTPUT_ID" "$duration" "$log" >&2
    else
      if [[ -n ${M2T_API_ERROR:-} ]]; then
        printf '%s\n' "$M2T_API_ERROR" >&2
      elif ((status == 130)); then
        echo "$label execution interrupted." >&2
      elif [[ $phase == 'HTTP readiness' ]]; then
        echo "$label endpoint unavailable. Check the sandbox services." >&2
      elif [[ $phase == "${api^^} setup" || $phase == preparation || $phase == 'snapshot sync' ]]; then
        echo "$label setup failed. Check the functional inputs and private log." >&2
      else
        echo "$label execution failed. Check the private log." >&2
      fi
      printf 'M2T: failed | %sexecution %s | stage %s | exit %s | duration %s | private log %s\n' \
        "$detail" "$M2T_OUTPUT_ID" "$phase" "$status" "$duration" "$log" >&2
    fi
    return "$status"
  fi
  if [[ $M2T_OUTPUT_ID == static-* ]]; then
    detail='testStrictTypes | 1 executed, 1 assertion | '
    if [[ -n ${M2T_STATIC_FAILURE:-} ]]; then
      printf 'testStrictTypes failed: %s is missing strict_types=1.\n' "$M2T_STATIC_FAILURE" >&2
    fi
    if [[ ${M2T_STATIC_EXPORT_FAILED:-} == 1 ]]; then
      echo 'Static JUnit export failed. Use a fresh file outside the worktree.' >&2
    elif ((status == M2T_EX_USAGE)); then
      echo 'No matching tests ran. Check the selected static target.' >&2
    elif [[ -z ${M2T_STATIC_FAILURE:-} && $status != 0 ]]; then
      if [[ $phase == 'static evidence' || $status != 78 && $status != 70 && $status != 76 ]]; then
        echo 'Static execution failed. Check the private log.' >&2
      else
        echo 'Static setup or finalization failed. Check the locked tools, configuration and private log.' >&2
      fi
    fi
  fi
  if [[ $incomplete == true ]]; then
    ((status != 0)) || status=$M2T_EX_CONFIG
    if [[ -f $M2T_OUTPUT_DIR/output.log && ! -L $M2T_OUTPUT_DIR/output.log && -r $M2T_OUTPUT_DIR/output.log ]]; then
      printf 'M2T: failed | execution %s | stage %s | exit %s | partial log %s\n' \
        "$M2T_OUTPUT_ID" "$phase" "$status" "$M2T_OUTPUT_DIR/output.log" >&2
    else
      printf 'M2T: failed | execution %s | stage %s | exit %s | log unavailable\n' \
        "$M2T_OUTPUT_ID" "$phase" "$status" >&2
    fi
  elif ((status == 0)); then
    printf 'M2T: passed | %sexecution %s | duration %s | log %s\n' \
      "$detail" "$M2T_OUTPUT_ID" "$duration" "$M2T_OUTPUT_DIR/output.log" >&2
  else
    printf 'M2T: failed | execution %s | stage %s | exit %s | duration %s | log %s\n' \
      "$M2T_OUTPUT_ID" "$phase" "$status" "$duration" "$M2T_OUTPUT_DIR/output.log" >&2
  fi
  return "$status"
}
