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
  0    tests passed (PHPUnit)
  1    tests failed (PHPUnit)
  2    PHPUnit error or exception
  64   invalid arguments
  65   not a Magento worktree
  69   service startup failed
  70   vendor build failed
  73   instance busy (--no-wait)
  76   platform mismatch
  78   configuration error
  130  interrupted (Ctrl-C)
EOF
}

m2t_log() { printf 'm2t: %s\n' "$*" >&2; }
m2t_warn() { printf 'm2t: warning: %s\n' "$*" >&2; }
m2t_error() { printf 'm2t: error: %s\n' "$*" >&2; }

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
  local now=$(( $(date +%s%3N) - M2T_STAGE_STARTED ))
  printf '%d.%d' "$((now / 1000))" "$(( now % 1000 / 100 ))"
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
  M2T_STAGE_STARTED=$(date +%s%3N)
  M2T_STAGE_OWNER=$BASHPID
  return 0
}

m2t_stage_end() {
  local status=${1:-0}
  [[ -n ${M2T_STAGE:-} && ${M2T_STAGE_OWNER:-} == "$BASHPID" ]] || return 0
  local label=$M2T_STAGE elapsed
  elapsed=$(_m2t_stage_elapsed)
  if [[ -n ${M2T_STAGE_OUTER:-} ]]; then
    M2T_STAGE=$M2T_STAGE_OUTER
    M2T_STAGE_STARTED=$M2T_STAGE_OUTER_STARTED
    M2T_STAGE_OWNER=${M2T_STAGE_OUTER_OWNER:-$BASHPID}
    unset M2T_STAGE_OUTER M2T_STAGE_OUTER_STARTED M2T_STAGE_OUTER_OWNER
  else
    unset M2T_STAGE M2T_STAGE_STARTED
  fi
  if ((status == 0)); then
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
  M2T_TIMING_STARTED=$(date +%s%3N)
}

m2t_timing_record() {
  [[ -n ${M2T_TIMING_FILE:-}${M2T_RUN_TIMING_FILE:-} ]] || return 0
  local now elapsed
  now=$(date +%s%3N)
  elapsed=$((now - M2T_TIMING_STARTED))
  if [[ -n ${M2T_TIMING_FILE:-} ]]; then
    printf '%s\t%d.%03d\t%s\n' "$1" "$((elapsed / 1000))" "$((elapsed % 1000))" "${2:-0}" >>"$M2T_TIMING_FILE"
  fi
  if [[ -n ${M2T_RUN_TIMING_FILE:-} ]]; then
    printf '%s\t%d.%03d\t%s\n' "$1" "$((elapsed / 1000))" "$((elapsed % 1000))" "${2:-0}" >>"$M2T_RUN_TIMING_FILE" \
      || m2t_warn 'run timing mirror unavailable'
    m2t_run_update phase "$1"
  fi
  M2T_TIMING_STARTED=$now
}
