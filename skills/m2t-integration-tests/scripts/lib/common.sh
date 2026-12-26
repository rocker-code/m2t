# shellcheck shell=bash
# Shared by the host CLI (bin/m2t) and the runner's in-container scripts (/m2t/bin).
# Logging goes to stderr so stdout stays PHPUnit's; exit codes follow design.md Decision 10.

readonly M2T_EX_OK=0
readonly M2T_EX_USAGE=64       # invalid arguments
readonly M2T_EX_NOWORKTREE=65  # not a Magento worktree
readonly M2T_EX_SERVICE=69     # service startup failed
readonly M2T_EX_VENDOR=70      # vendor build failed
readonly M2T_EX_BUSY=73        # instance busy (--no-wait)
readonly M2T_EX_PLATFORM=76    # platform mismatch
readonly M2T_EX_CONFIG=78      # configuration error

# Exit-code table printed by `m2t --help`.
m2t_exit_code_table() {
  cat <<'EOF'
  0    tests passed / doctor essential checks healthy
  1    tests failed (PHPUnit)
  2    PHPUnit error or exception
  64   invalid arguments
  65   not a Magento worktree (including explicit doctor selection)
  69   service startup failed
  70   vendor build failed
  73   instance busy (--no-wait)
  76   platform mismatch
  78   configuration error / doctor essential check failed or inconclusive
  130  interrupted (Ctrl-C)
EOF
}

m2t_log() { printf 'm2t: %s\n' "$*" >&2; }
m2t_warn() { printf 'm2t: warning: %s\n' "$*" >&2; }
m2t_error() { printf 'm2t: error: %s\n' "$*" >&2; }

# Civil clock, NOT monotonic: one observation, full nanoseconds, then truncate.
# Narrow date %3N is incorrect on uutils 0.12. Never perform epoch-nanosecond
# arithmetic (overflow), accept partial output, or substitute a coarse/stale read.
m2t_clock_ms() {
  local value
  # Sentinel preserves trailing newlines so only date's one optional newline
  # is removed, rather than silently accepting multiline output.
  if ! value=$(LC_ALL=C date +%s%N 2>/dev/null && printf .); then
    m2t_warn 'clock measurement unavailable'; return 1
  fi
  value=${value%.}; value=${value%$'\n'}
  if [[ $value =~ ^([1-9][0-9]{0,11})([0-9]{9})$ ]]; then
    printf '%s\n' "${value:0:${#value}-6}"
  else
    m2t_warn 'clock measurement unavailable'
    return 1
  fi
}

m2t_clock_utc() {
  local value
  if ! value=$(LC_ALL=C date -u +'%Y-%m-%dT%H:%M:%S.%NZ' 2>/dev/null && printf .); then
    m2t_warn 'clock measurement unavailable'; return 1
  fi
  value=${value%.}; value=${value%$'\n'}
  if [[ $value =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{9}Z$ ]]; then
    printf '%sZ\n' "${value:0:23}"
  else
    m2t_warn 'clock measurement unavailable'
    return 1
  fi
}

# Endpoints are bounded epoch milliseconds from m2t_clock_ms. Empty means a
# failed read, not zero. Genuine backwards deltas stay signed for rejection.
m2t_clock_elapsed() {
  if [[ $1 =~ ^[1-9][0-9]{0,14}$ && $2 =~ ^[1-9][0-9]{0,14}$ ]]; then
    printf '%s\n' "$((10#$2 - 10#$1))"
  else
    m2t_warn 'clock measurement unavailable'
    return 1
  fi
}

m2t_clock_seconds() {
  local elapsed sign=''
  if ! elapsed=$(m2t_clock_elapsed "$1" "$2"); then printf invalid; return 0; fi
  if ((elapsed < 0)); then sign=-; elapsed=$((-elapsed)); fi
  printf '%s%d.%03d' "$sign" "$((elapsed / 1000))" "$((elapsed % 1000))"
}

# m2t_die <exit code> <message...>
m2t_die() {
  local code=$1
  shift
  m2t_error "$*"
  m2t_stage_fail "$code"
  exit "$code"
}

# Live stage progress, independent of the opt-in --timings report. The actor
# stage stack is single-process state: a subshell inherits it but never owns
# it, so a child exiting (for example m2t_instance_up inside m2t_services_ready
# is subshell-only) cannot print or close the parent's stage. The exit
# finalizer closes a locally owned stage on bare errexit failure,
# interruption or explicit exit. Helpers never touch M2T_TIMING_*.
#
# Stack layout (env-independent):
#   M2T_STAGE          innermost stage label
#   M2T_STAGE_OUTER    previous label when nested
#   M2T_STAGE_STARTED  start time in ms of the innermost stage
#   M2T_STAGE_OUTER_STARTED  outer start time when nested
#   M2T_STAGE_OWNER    BASHPID of the shell that started the innermost stage

_m2t_stage_elapsed() {
  local now elapsed
  now=$(m2t_clock_ms) || return 1
  elapsed=$(m2t_clock_elapsed "$M2T_STAGE_STARTED" "$now") || return 1
  ((elapsed >= 0)) || return 1
  printf '%d.%d' "$((elapsed / 1000))" "$(( elapsed % 1000 / 100 ))"
}

m2t_stage_start() {
  local label=$1
  [[ -z ${M2T_RUN_DIR:-} ]] || m2t_run_update phase "$label"
  m2t_log "$label: started"
  if [[ -n ${M2T_STAGE:-} ]]; then
    M2T_STAGE_OUTER=$M2T_STAGE
    M2T_STAGE_OUTER_STARTED=$M2T_STAGE_STARTED
    M2T_STAGE_OUTER_OWNER=$M2T_STAGE_OWNER
  else
    unset M2T_STAGE_OUTER M2T_STAGE_OUTER_STARTED M2T_STAGE_OUTER_OWNER
  fi
  M2T_STAGE=$label
  M2T_STAGE_STARTED=$(m2t_clock_ms) || M2T_STAGE_STARTED=''
  M2T_STAGE_OWNER=$BASHPID
  return 0
}

m2t_stage_end() {
  local status=${1:-0}
  [[ -n ${M2T_STAGE:-} && ${M2T_STAGE_OWNER:-} == "$BASHPID" ]] || return 0
  local label=$M2T_STAGE elapsed
  if ((status != 0)); then M2T_STAGE_FAILED=$label; fi
  elapsed=$(_m2t_stage_elapsed) || elapsed=''
  if [[ -n ${M2T_STAGE_OUTER:-} ]]; then
    M2T_STAGE=$M2T_STAGE_OUTER
    M2T_STAGE_STARTED=$M2T_STAGE_OUTER_STARTED
    M2T_STAGE_OWNER=${M2T_STAGE_OUTER_OWNER:-$BASHPID}
    unset M2T_STAGE_OUTER M2T_STAGE_OUTER_STARTED M2T_STAGE_OUTER_OWNER
  else
    unset M2T_STAGE M2T_STAGE_STARTED
  fi
  if [[ -z $elapsed ]]; then
    if ((status == 0)); then m2t_log "$label: done (duration unavailable)"
    else m2t_log "$label: failed (duration unavailable; status $status)"; fi
  elif ((status == 0)); then
    m2t_log "$label: done in ${elapsed}s"
  else
    m2t_log "$label: failed after ${elapsed}s (status $status)"
  fi
  return 0
}

# Used by m2t_die before exiting: prints failure lines for every locally
# owned active stage, innermost first, with the die status.
m2t_stage_fail() {
  local status=$1
  while [[ -n ${M2T_STAGE:-} && ${M2T_STAGE_OWNER:-} == "$BASHPID" ]]; do
    m2t_stage_end "$status"
  done
  return 0
}

m2t_selection() {
  local arg rendered=() quoted
  for arg in "$@"; do
    printf -v quoted '%q' "$arg"
    rendered+=("$quoted")
  done
  local IFS=' '
  printf '%s' "${rendered[*]}"
}


# Optional sequential phase measurements. No command is wrapped in a conditional: the
# caller's errexit behavior and original exit status must remain unchanged.
m2t_timing_start() {
  [[ -n ${M2T_TIMING_FILE:-}${M2T_RUN_TIMING_FILE:-} ]] || return 0
  M2T_TIMING_STARTED=$(m2t_clock_ms) || M2T_TIMING_STARTED=''
  return 0
}

m2t_timing_record() {
  [[ -n ${M2T_TIMING_FILE:-}${M2T_RUN_TIMING_FILE:-} ]] || return 0
  local now elapsed
  now=$(m2t_clock_ms) || now=''
  elapsed=$(m2t_clock_seconds "${M2T_TIMING_STARTED:-}" "$now")
  if [[ -n ${M2T_TIMING_FILE:-} ]]; then
    printf '%s\t%s\t%s\n' "$1" "$elapsed" "${2:-0}" >>"$M2T_TIMING_FILE"
  fi
  if [[ -n ${M2T_RUN_TIMING_FILE:-} ]]; then
    printf '%s\t%s\t%s\n' "$1" "$elapsed" "${2:-0}" >>"$M2T_RUN_TIMING_FILE" \
      || m2t_warn 'run timing mirror unavailable'
    m2t_run_update phase "$1"
  fi
  M2T_TIMING_STARTED=$now
}

# Read one bounded, complete observation. Keep empty values explicit; a torn
# record or extra input is never a source of a confirmed cause.
m2t_php_memory_read() {
  local record pattern=$'^v1\t(-|-1|[1-9][0-9]{0,18})\t(-|[1-9][0-9]{0,18})\t[01]\n\\.$'
  record=$(set -o pipefail; head -c 128 | LC_ALL=C tr '\000' '?' && printf '.') || return 1
  [[ $record =~ $pattern ]] || return 1
  printf '%s' "${record%$'\n.'}"
}
