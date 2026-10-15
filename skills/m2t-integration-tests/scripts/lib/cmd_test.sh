# shellcheck shell=bash
# m2t test (design.md Decision 9).

m2t_cmd_test() {
  local no_wait=0 config='' junit='' args=() status=0
  while [[ $# -gt 0 ]]; do
    case $1 in
      --no-wait) no_wait=1 ;;
      --config)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--config needs a file"
        config=$2
        shift
        ;;
      --config=*) config=${1#--config=} ;;
      --junit)
        [[ $# -ge 2 ]] || m2t_die "$M2T_EX_USAGE" "--junit needs a host path"
        junit=$2
        shift
        ;;
      --junit=*) junit=${1#--junit=} ;;
      --) shift; args+=("$@"); break ;;
      *) args+=("$1") ;;
    esac
    shift
  done

  m2t_select_worktree
  # Absolute host paths inside the worktree's src/ become relative to src/.
  local i prefix="$M2T_WORKTREE/src/"
  for i in "${!args[@]}"; do
    [[ ${args[i]} != "$prefix"* ]] || args[i]=${args[i]#"$prefix"}
  done
  [[ ${#args[@]} -gt 0 ]] || m2t_die "$M2T_EX_USAGE" "m2t test needs at least one test path (see m2t --help)"
  if [[ -n $junit ]]; then
    junit=$(realpath -m -- "$junit")
    [[ -d $(dirname -- "$junit") ]] || m2t_die "$M2T_EX_USAGE" "--junit: directory $(dirname -- "$junit") does not exist"
  fi

  if [[ -n ${M2T_PHP_MEMORY_LIMIT:-} && ! $M2T_PHP_MEMORY_LIMIT =~ ^(-1|[1-9][0-9]*[KMG]?)$ ]]; then
    m2t_die "$M2T_EX_CONFIG" "M2T_PHP_MEMORY_LIMIT must be -1 or a size such as 4G, got '$M2T_PHP_MEMORY_LIMIT'"
  fi

  m2t_require_docker
  m2t_ensure_runner_image
  m2t_ensure_vendor "$M2T_WORKTREE"
  m2t_lock_instance "$M2T_INSTANCE" "$no_wait"
  m2t_log "instance $M2T_INSTANCE for $M2T_WORKTREE"
  m2t_instance_up

  m2t_compose exec -T -u root runner m2t-sync

  local run=(m2t-run)
  [[ -z $config ]] || run+=(--config "$config")
  [[ -z $junit ]] || run+=(--junit)
  run+=(-- "${args[@]}")
  # No TTY: Ctrl-C must reach this process, whose trap stops the run inside the instance.
  trap 'm2t_compose exec -T -u root runner m2t-stop >/dev/null 2>&1 || true; exit 130' INT TERM
  m2t_compose exec -T -e "M2T_PHP_MEMORY_LIMIT=${M2T_PHP_MEMORY_LIMIT:-}" runner "${run[@]}" || status=$?
  trap - INT TERM

  if [[ -n $junit ]]; then
    # /m2t/out is a tmpfs, which `docker cp` cannot read: stream the report out instead.
    if m2t_compose exec -T runner test -f /m2t/out/junit.xml; then
      if m2t_compose exec -T runner cat /m2t/out/junit.xml >"$junit"; then
        m2t_log "JUnit report written to $junit"
      else
        m2t_warn "could not write the JUnit report to $junit"
      fi
    else
      m2t_warn "PHPUnit produced no JUnit report, so $junit was not written"
    fi
  fi
  m2t_record_last_run
  return "$status"
}
