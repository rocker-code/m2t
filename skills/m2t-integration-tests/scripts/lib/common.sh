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
  exit "$code"
}


# Optional sequential phase measurements. No command is wrapped in a conditional: the
# caller's errexit behavior and original exit status must remain unchanged.
m2t_timing_start() {
  [[ -n ${M2T_TIMING_FILE:-} ]] || return 0
  M2T_TIMING_STARTED=$(date +%s%3N)
}

m2t_timing_record() {
  [[ -n ${M2T_TIMING_FILE:-} ]] || return 0
  local now elapsed
  now=$(date +%s%3N)
  elapsed=$((now - M2T_TIMING_STARTED))
  printf '%s\t%d.%03d\t%s\n' "$1" "$((elapsed / 1000))" "$((elapsed % 1000))" "${2:-0}" >>"$M2T_TIMING_FILE"
  M2T_TIMING_STARTED=$now
}
