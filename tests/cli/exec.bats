#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  stub_installed_dependency
  mkdir -p "$BATS_TEST_TMPDIR/project/src/nested" "$BATS_TEST_TMPDIR/project/packages/tool"
  printf '{"name":"fixture/root"}\n' >"$BATS_TEST_TMPDIR/project/composer.json"
  printf '{"name":"fixture/custom"}\n' >"$BATS_TEST_TMPDIR/project/packages/tool/composer.json"
  cd "$BATS_TEST_TMPDIR/project/src/nested"
}

exec_log() {
  local result=${stderr:-$output} path
  path=${result##*'log '}
  [[ $path == /* && -f $path ]] || return 1
  printf '%s' "$path"
}

@test "locked exec rejects absent and invalid fixed auth after recovery but before image or source" {
  printf '{"packages":[]}' >"$BATS_TEST_TMPDIR/project/composer.lock"
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export COMPOSER_AUTH='SENTINEL_LEGACY' M2T_COMPOSER_AUTH_FILE="$BATS_TEST_TMPDIR/legacy.json"
  stub_docker '
    case $1 in
      version) exit 0 ;;
      volume) [[ $2 == ls ]] && exit 0 ;;
      image|run) exit 99 ;;
    esac
    exit 1'
  rm "$HOME/.composer/auth.json"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec -- php -v
  [ "$status" -eq 70 ]
  [[ "$stderr" == *'exit 70'* && "$stderr" != *SENTINEL* ]]
  grep -F '$HOME/.composer/auth.json' "$(exec_log)"
  ! grep -Eq '^(image|run|volume create)' "$DOCKER_LOG"
  [ "$(find "$XDG_STATE_HOME/m2t/exec-receipts" -type f | wc -l)" -eq 0 ]
  printf 'not-json-SENTINEL' >"$HOME/.composer/auth.json"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec -- php -v
  [ "$status" -eq 70 ]
  [[ "$stderr" == *'exit 70'* && "$stderr" != *SENTINEL* ]]
  grep -F 'valid JSON object' "$(exec_log)"
  ! grep -Eq '^(image|run|volume create)' "$DOCKER_LOG"
}

@test "locked exec recovers a proven old orphan despite absent auth and preserves shared cache" {
  printf '{"packages":[]}' >"$BATS_TEST_TMPDIR/project/composer.lock"
  rm "$HOME/.composer/auth.json"
  export token=$(printf %032d 7) volume=$(printf %064d 9)
  mkdir -p "$XDG_STATE_HOME/m2t/exec-receipts" "$XDG_STATE_HOME/m2t/locks"
  namespace=$(realpath -e "$XDG_STATE_HOME/m2t")
  namespace=$(printf '%s' "$namespace" | sha256sum | cut -c1-32)
  export namespace
  printf '%s\t%s\nsource\t%s\t%s\n' "$token" "$namespace" "$volume" "$(($(date +%s)-60))" \
    >"$XDG_STATE_HOME/m2t/exec-receipts/$token"
  stub_docker '
    case $1 in
      version) exit 0 ;;
      volume)
        case $2 in
          ls) echo "$volume" ;;
          inspect) if [[ $* == *m2t.kind* ]]; then echo "exec|$namespace|$token|source"; else echo "$token"; fi ;;
          rm) exit 0 ;;
        esac; exit 0 ;;
      ps) exit 0 ;;
      image|run) exit 99 ;;
    esac
    exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec -- php -v
  [ "$status" -eq 70 ]
  [[ "$stderr" == *'exit 70'* ]]
  grep -F 'exec recovery: removed' "$(exec_log)"
  grep -F '$HOME/.composer/auth.json' "$(exec_log)"
  grep -q "^volume rm $volume$" "$DOCKER_LOG"
  ! grep -Eq '^(image|run|volume create)' "$DOCKER_LOG"
  [ ! -e "$XDG_STATE_HOME/m2t/exec-receipts/$token" ]
}

@test "exec binds a custom non-Git root before Docker, even when preparation fails" {
  root=$BATS_TEST_TMPDIR/project
  rm "$root/composer.json"
  export M2T_EXEC_PROJECT=/ignored M2T_WORKTREE=/ignored
  stub_docker '
    for dir in "$XDG_STATE_HOME"/m2t/executions/exec-*; do
      [[ ! -e $dir/result ]] && /code/bin/m2t --worktree "$BATS_TEST_TMPDIR/project" logs --tail 0 2>"$BATS_TEST_TMPDIR/early"
    done
    exit 1'
  run -78 --separate-stderr "$M2T_BIN" --worktree "$root" exec --composer-dir packages/tool -- php sentinel
  log=$(exec_log)
  dir=${log%/*}
  grep -F "${dir##*/} | exec | $log | worktree $root" "$BATS_TEST_TMPDIR/early"
  mapfile -d '' -t fields <"$dir/selection"
  [ "${#fields[@]}" -eq 3 ]
  [[ ${fields[0]} == "${dir##*/}" && ${fields[1]} == "$root" && ${fields[2]} =~ ^[0-9]{13}$ ]]
  grep -Fx 'status=78' "$dir/result"
}

@test "exact php -v uses only the runner with receipt outside a project" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export DOCKER_TOOL_ARGS=$BATS_TEST_TMPDIR/tool-args
  stub_docker '
case $1 in
  version) exit 0 ;;
  image) echo sha256:stub; exit 0 ;;
  volume) [[ $2 == ls ]]; exit $? ;;
  inspect) exit 1 ;;
  run)
    printf "<%s>\n" "$@" >"$DOCKER_TOOL_ARGS"
    for ((i=1;i<=$#;i++)); do
      if [[ ${!i} == --cidfile ]]; then
        next=$((i+1))
        printf "%064d\n" 2 >"${!next}"
      fi
    done
    echo "PHP 8.3.0 (cli)"
    exit "${TOOL_STATUS:-0}" ;;
esac
exit 1'
  cd "$BATS_TEST_TMPDIR"
  export M2T_EXEC_PROJECT=$BATS_TEST_TMPDIR/project
  run --separate-stderr "$M2T_BIN" exec -- php -v
  [ "$status" -eq 0 ]
  [[ $output != *'PHP 8.3.0'* && $stderr == *'M2T: passed'* ]]
  log=$(exec_log)
  [ ! -e "${log%/*}/selection" ]
  grep -Fx preflight "${log%/*}/helper"
  [ ! -e "${log%/*}/helper.cid" ]
  grep -Fx 'PHP 8.3.0 (cli)' "$log"
  grep -F 'project, source copy, vendor and coverage skipped' "$log"
  grep -F 'exec image: done' "$log"
  grep -F 'exec tool: done' "$log"
  grep -F 'exec cleanup: done' "$log"
  grep -Fx 'status=0' "${log%/*}/result"
  grep -Fx '<-w>' "$DOCKER_TOOL_ARGS"
  grep -Fx '</home/exec>' "$DOCKER_TOOL_ARGS"
  ! grep -E '/project|/source|COMPOSER_AUTH|/m2t/vendor|/var/run/docker.sock' "$DOCKER_TOOL_ARGS"
  ! grep -q '^volume create ' "$DOCKER_LOG"
  [ "$(find "$XDG_STATE_HOME/m2t/exec-receipts" -type f | wc -l)" -eq 0 ]
  export TOOL_STATUS=19
  run --separate-stderr "$M2T_BIN" exec -- php -v
  [ "$status" -eq 19 ]
  [[ $stderr == *'stage exec tool | exit 19'* ]]
  grep -F 'exec tool: failed' "$(exec_log)"
  ! grep -q '^rm -f ' "$DOCKER_LOG"
}

@test "supplied selectors and authority flags never enter php version preflight" {
  cd "$BATS_TEST_TMPDIR"
  local -a cases=(
    '--worktree=' '--worktree' '--composer-dir=' '--composer-dir' '--write' '--git'
    '--require-coverage-driver' '--extra-arg' '--unknown-command'
  )
  local selector
  for selector in "${cases[@]}"; do
    case $selector in
      --worktree=) run "$M2T_BIN" --worktree= exec -- php -v ;;
      --worktree) run "$M2T_BIN" --worktree '' exec -- php -v ;;
      --composer-dir=) run "$M2T_BIN" exec --composer-dir= -- php -v ;;
      --composer-dir) run "$M2T_BIN" exec --composer-dir '' -- php -v ;;
      --extra-arg) run "$M2T_BIN" exec -- php -v extra ;;
      --unknown-command) run "$M2T_BIN" exec -- unknown-tool ;;
      *) run "$M2T_BIN" exec "$selector" -- php -v ;;
    esac
    [ "$status" -eq 64 ]
    [[ $output != *'runner-only'* ]]
  done
  [ ! -e "$DOCKER_LOG" ]
}

@test "runner-only failure preserves status and never removes an unverified container" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  stub_docker '
case $1 in
  version) exit 0 ;;
  image) echo sha256:stub; exit 0 ;;
  volume) [[ $2 == ls ]]; exit $? ;;
  inspect) echo "/foreign|exec-tool|wrong|wrong|$(printf %064d 2)"; exit 0 ;;
  rm) exit 99 ;;
  run)
    [[ ${COLLISION:-0} != 1 ]] || exit 125
    for ((i=1;i<=$#;i++)); do
      if [[ ${!i} == --cidfile ]]; then
        next=$((i+1))
        printf "%064d\n" 2 >"${!next}"
      fi
    done
    exit 19 ;;
esac
exit 1'
  cd "$BATS_TEST_TMPDIR"
  run --separate-stderr "$M2T_BIN" exec -- php -v
  [ "$status" -eq 19 ]
  [[ $stderr == *'exit 19'* ]]
  grep -F 'cidfile absent or unverified' "$(exec_log)"
  ! grep -q '^rm -f ' "$DOCKER_LOG"
  export COLLISION=1
  run --separate-stderr "$M2T_BIN" exec -- php -v
  [ "$status" -eq 125 ]
  ! grep -q '^rm -f ' "$DOCKER_LOG"
}

@test "exec selects the root Composer directory from nested CWD and validates argv before Docker" {
  run --separate-stderr "$M2T_BIN" exec
  [ "$status" -eq 64 ]
  run --separate-stderr "$M2T_BIN" exec --composer-dir . -- php -v
  [ "$status" -eq 78 ]
  [[ $stderr == *'exit 78'* ]]
  grep -F '(Composer: .)' "$(exec_log)"
  [ ! -e "$DOCKER_LOG" ]
}

@test "exec resolves src and explicit custom Composer directories" {
  rm "$BATS_TEST_TMPDIR/project/composer.json"
  printf '{"name":"fixture/src"}\n' >"$BATS_TEST_TMPDIR/project/src/composer.json"
  run "$M2T_BIN" exec --composer-dir src -- php -v
  [ "$status" -eq 78 ]
  grep -F '(Composer: src)' "$(exec_log)"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir packages/tool -- php -v
  [ "$status" -eq 78 ]
  grep -F '(Composer: packages/tool)' "$(exec_log)"
}

@test "exec rejects ambiguous, escaping and missing Composer selection without Docker" {
  rm "$BATS_TEST_TMPDIR/project/composer.json"
  run "$M2T_BIN" exec --composer-dir packages/tool -- php -v
  [ "$status" -eq 64 ]
  grep -F -- '--composer-dir' "$(exec_log)"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir ../../.. -- php -v
  [ "$status" -eq 64 ]
  grep -F 'escapes the project' "$(exec_log)"
  run "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --composer-dir absent -- php -v
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "exec conservative vendor classification does not reuse mutable inputs" {
  load_libs
  M2T_EXEC_PROJECT=$BATS_TEST_TMPDIR/project
  M2T_EXEC_DIR=
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  [ "$(m2t_exec_vendor_class)" = cached ]
  printf '{"scripts":{"post-install-cmd":"echo ok"}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"repositories":[{"type":"path","url":"packages/*"}]}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"autoload":{"classmap":["src/"]}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"scr\\u0069pts":{"post-install-cmd":"echo ok"}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
  printf '{"packages":[{"type":"composer-plugin"}]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  printf '{"require":{}}\n' >"$M2T_EXEC_PROJECT/composer.json"
  [ "$(m2t_exec_vendor_class)" = fresh ]
}

@test "generic cache identity includes image, lock and Composer directory" {
  load_libs
  M2T_EXEC_PROJECT=$BATS_TEST_TMPDIR/project
  M2T_EXEC_DIR=
  M2T_RUNNER_IMAGE_ID=image-one
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  first=$(m2t_exec_cache_key)
  M2T_RUNNER_IMAGE_ID=image-two
  [ "$(m2t_exec_cache_key)" != "$first" ]
  M2T_RUNNER_IMAGE_ID=image-one
  printf '{"packages":[1]}\n' >"$M2T_EXEC_PROJECT/composer.lock"
  [ "$(m2t_exec_cache_key)" != "$first" ]
  M2T_EXEC_DIR=packages/tool
  printf '{"packages":[]}\n' >"$M2T_EXEC_PROJECT/packages/tool/composer.lock"
  [ "$(m2t_exec_cache_key)" != "$first" ]
}

@test "exec passes literal argv and original nonzero tool status without Compose" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export DOCKER_ARGS=$BATS_TEST_TMPDIR/tool-args
  export DOCKER_HOST_PROJECT=$BATS_TEST_TMPDIR/project
  stub_docker '
case $1 in
  version|rm) exit 0 ;;
  image) [[ " $* " == *" -f {{.Id}} "* ]] && printf "sha256:%064d\n" 7; exit 0 ;;
  info) [[ ${NO_SERVER_ID:-0} == 0 ]] || exit 1; echo daemon; exit 0 ;;
  volume)
    case $2 in
      create)
        n=1
        for arg in "$@"; do
          case $arg in m2t.role=*)
              [[ ${arg#*=} == source ]] || n=2
              echo "${arg#*=}" >"$BATS_TEST_TMPDIR/role-$n" ;;
            m2t.namespace=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/namespace" ;;
            m2t.invocation=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/token" ;; esac
        done
        printf "%064d\n" "$n" ;;
      inspect)
        if [[ $* == *CreatedAt* ]]; then date -u +%Y-%m-%dT%H:%M:%S.%NZ; exit 0; fi
        n=$((10#${*: -1}))
        echo "exec|$(cat "$BATS_TEST_TMPDIR/namespace")|$(cat "$BATS_TEST_TMPDIR/token")|$(cat "$BATS_TEST_TMPDIR/role-$n")" ;;
      ls) : ;;
      rm) [[ ${FAIL_CLEANUP:-0} != 1 ]] || exit 55 ;;
    esac
    exit 0 ;;
  ps) exit 0 ;;
  inspect) exit 1 ;;
  exec)
    if [[ " $* " == *" php -r "* ]]; then
      touch "$BATS_TEST_TMPDIR/ran-tool"
      printf "<%s>\n" "$@" >"$DOCKER_ARGS"
      printf "tool-output\n"
      exit 19
    fi
    exit 0 ;;
  run)
    if [[ " $* " == *"find /workspace "* && ${FAIL_CLEANUP:-0} == 1 \
      && -e $BATS_TEST_TMPDIR/ran-tool ]]; then exit 55; fi
    if [[ " $* " == *" sha256sum <"* ]]; then
      sha256sum <"$DOCKER_HOST_PROJECT/composer.json"
      printf "no-lock\n"
      exit 0
    fi
    [[ " $* " == *" m2t-exec-copy "* ]] && exit 0
    [[ " $* " == *" m2t-exec-recheck "* ]] && exit 0
    [[ " $* " == *" --entrypoint "* ]] && exit 0
    [[ " $* " == *" --cidfile "* && ${TOOL_COLLISION:-0} == 1 ]] && exit 125
    for ((i=1;i<=$#;i++)); do
      if [[ ${!i} == --cidfile ]]; then
        next=$((i+1))
        if [[ ${MALFORMED_CID:-0} == 1 ]]; then printf 'bad\n' >"${!next}"
        else printf "%064d\n" 2 >"${!next}"; fi
        if [[ ${INTERRUPT_TOOL:-0} == 1 ]]; then kill -TERM "$PPID"; exit 143; fi
      fi
    done
    printf "<%s>\n" "$@" >"$DOCKER_ARGS"
    printf "tool-output\n"
    exit 19 ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" \
    exec -- php -r 'echo $argv[1];' 'a;$(echo injected) "two words"'
  [ "$status" -eq 19 ]
  [[ $output != *tool-output* && $stderr == *'stage exec tool | exit 19'* ]] || {
    printf 'stdout=%s\nstderr=%s\n' "$output" "$stderr"; false;
  }
  grep -Fx tool-output "$(exec_log)"
  grep -Fx persistent "$(dirname "$(exec_log)")/helper"
  grep -F 'exec tool: failed' "$(exec_log)"
  grep -F 'exec cleanup: done' "$(exec_log)"
  grep -Fx '<a;$(echo injected) "two words">' "$DOCKER_ARGS"
  ! grep -E '^compose ' "$DOCKER_LOG"
  [[ $stderr != *injected* ]]
  export FAIL_CLEANUP=1
  rm "$BATS_TEST_TMPDIR/ran-tool"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" \
    exec -- php -r 'exit(19);'
  [ "$status" -eq 19 ]
  [[ $stderr == *'exit 19'* ]]
  grep -F 'exec cleanup: failed' "$(exec_log)"
  unset FAIL_CLEANUP
  export TOOL_COLLISION=1
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 125 ]
  dir=$(dirname "$(exec_log)")
  grep -Fx exec-tool "$dir/helper"
  [ ! -e "$dir/helper.cid" ]
  grep -F 'cidfile absent or unverified' "$(exec_log)"
  ! grep -q '^rm -f ' "$DOCKER_LOG"
  unset TOOL_COLLISION
  export NO_SERVER_ID=1
  run -19 --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ ! -e "$(dirname "$(exec_log)")/helper" ]
  grep -F '/exec.cid>' "$DOCKER_ARGS"
  unset NO_SERVER_ID
  export INTERRUPT_TOOL=1
  run -130 --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  dir=$(dirname "$(exec_log)")
  grep -Fx 'status=130' "$dir/result"
  grep -Fx "$(printf '%064d' 2)" "$dir/helper.cid"
  unset INTERRUPT_TOOL
  export MALFORMED_CID=1
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 19 ]
  grep -F 'cidfile absent or unverified' "$(exec_log)"
  ! grep -q '^rm -f ' "$DOCKER_LOG"
}

@test "exec refuses a returned existing volume even if it carries matching labels" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  stub_docker '
case $1 in
  version) exit 0 ;;
  image) echo sha256:stub; exit 0 ;;
  volume)
    case $2 in
      ls) exit 0 ;;
      create)
        for arg in "$@"; do
          case $arg in
            m2t.namespace=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/ns" ;;
            m2t.invocation=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/token" ;;
          esac
        done
        echo "$(printf %064d 1)"; exit 0 ;;
      inspect)
        if [[ ${STUB_MATCH:-0} == 1 ]]; then
          if [[ $* == *CreatedAt* ]]; then echo 2020-01-01T00:00:00Z
          else echo "exec|$(cat "$BATS_TEST_TMPDIR/ns")|$(cat "$BATS_TEST_TMPDIR/token")|source"; fi
        else echo "exec|foreign|foreign|source"; fi
        exit 0 ;;
      rm) exit 99 ;;
    esac ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'unverified volume creation' "$(exec_log)"
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  export STUB_MATCH=1
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'volume predates creation' "$(exec_log)"
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "exec reconciliation preserves an unreceipted labeled volume" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  stub_docker '
case $1 in
  version) exit 0 ;;
  volume)
    case $2 in
      ls) printf "%064d\n" 1; exit 0 ;;
      inspect) printf "%032d\n" 2; exit 0 ;;
      rm) exit 99 ;;
    esac ;;
  image) echo sha256:stub; exit 0 ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'no verified receipt' "$(exec_log)"
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "failed volume receipt replacement never promotes the created volume to cleanup" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export volume=$(printf %064d 4)
  cat >"$STUB_BIN/mv" <<'SH'
#!/usr/bin/env bash
if [[ ${*: -1} == "$XDG_STATE_HOME/m2t/exec-receipts/"* ]]; then
  count=0
  [[ ! -f $BATS_TEST_TMPDIR/mv-count ]] || read -r count <"$BATS_TEST_TMPDIR/mv-count"
  printf '%s\n' "$((count+1))" >"$BATS_TEST_TMPDIR/mv-count"
  ((count == 0)) || exit 1
fi
exec /usr/bin/mv "$@"
SH
  chmod +x "$STUB_BIN/mv"
  stub_docker '
case $1 in
  version) exit 0 ;;
  image) echo sha256:stub; exit 0 ;;
  volume)
    case $2 in
      ls) [[ -f $BATS_TEST_TMPDIR/created ]] && echo "$volume"; exit 0 ;;
      create)
        for arg in "$@"; do
          case $arg in
            m2t.namespace=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/ns" ;;
            m2t.invocation=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/token" ;;
          esac
        done
        touch "$BATS_TEST_TMPDIR/created"
        echo "$volume"; exit 0 ;;
      inspect)
        if [[ $* == *CreatedAt* ]]; then date -u +%Y-%m-%dT%H:%M:%S.%NZ
        elif [[ $* == *m2t.kind* ]]; then echo "exec|$(cat "$BATS_TEST_TMPDIR/ns")|$(cat "$BATS_TEST_TMPDIR/token")|source"
        else cat "$BATS_TEST_TMPDIR/token"; fi
        exit 0 ;;
      rm) exit 99 ;;
    esac ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'cannot record verified volume' "$(exec_log)"
  [ "$(cat "$BATS_TEST_TMPDIR/mv-count")" -eq 2 ]
  receipt="$XDG_STATE_HOME/m2t/exec-receipts/$(cat "$BATS_TEST_TMPDIR/token")"
  [ ! -e "$receipt" ]
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  # Even a later invocation cannot recover a volume with no persisted row.
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'no verified receipt' "$(exec_log)"
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "failed receipt entry write cannot promote a partial row to cleanup or recovery" {
  export M2T_RUNNER_IMAGE=m2t-exec:stub
  export volume=$(printf %064d 4)
  # The header write succeeds; the row write leaves partial bytes and fails.
  # The implementation must check the write itself, not just the final mv.
  printf() {
    if [[ $1 == '%s' && ${2:-} == source$'\t'* ]]; then
      builtin printf '%s' "${2:0:8}"
      return 1
    fi
    builtin printf "$@"
  }
  export -f printf
  stub_docker '
case $1 in
  version) exit 0 ;;
  image) echo sha256:stub; exit 0 ;;
  volume)
    case $2 in
      ls) [[ -f $BATS_TEST_TMPDIR/created ]] && echo "$volume"; exit 0 ;;
      create)
        for arg in "$@"; do
          case $arg in
            m2t.namespace=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/ns" ;;
            m2t.invocation=*) echo "${arg#*=}" >"$BATS_TEST_TMPDIR/token" ;;
          esac
        done
        touch "$BATS_TEST_TMPDIR/created"
        echo "$volume"; exit 0 ;;
      inspect)
        if [[ $* == *CreatedAt* ]]; then date -u +%Y-%m-%dT%H:%M:%S.%NZ
        elif [[ $* == *m2t.kind* ]]; then echo "exec|$(cat "$BATS_TEST_TMPDIR/ns")|$(cat "$BATS_TEST_TMPDIR/token")|source"
        else cat "$BATS_TEST_TMPDIR/token"; fi
        exit 0 ;;
      rm) exit 99 ;;
    esac ;;
esac
exit 1'
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'cannot record verified volume' "$(exec_log)"
  receipt="$XDG_STATE_HOME/m2t/exec-receipts/$(cat "$BATS_TEST_TMPDIR/token")"
  [ ! -e "$receipt" ]
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  run --separate-stderr "$M2T_BIN" --worktree "$BATS_TEST_TMPDIR/project" exec --write -- php -v
  [ "$status" -eq 78 ]
  grep -F 'no verified receipt' "$(exec_log)"
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "invocations use distinct opaque receipts without project paths or argv" {
  load_libs
  stub_docker '[[ $1 == volume && $2 == ls ]]'
  m2t_exec_identity_start
  first=$M2T_EXEC_TOKEN
  receipt=$M2T_EXEC_RECEIPT
  [ "$(wc -l <"$receipt")" -eq 1 ]
  [ "$(stat -c %a "$receipt")" -eq 600 ]
  ! grep -q "$BATS_TEST_TMPDIR/project\|php -v" "$receipt"
  exec {M2T_EXEC_LOCK_FD}>&-
  M2T_EXEC_LOCK_FD=
  m2t_exec_identity_start
  [ "$M2T_EXEC_TOKEN" != "$first" ]
  [ "$M2T_EXEC_RECEIPT" != "$receipt" ]
  exec {M2T_EXEC_LOCK_FD}>&-
  M2T_EXEC_LOCK_FD=
}

@test "recovery removes only old receipted unused volumes; active, referenced and mismatched ones survive" {
  load_libs
  M2T_EXEC_RECEIPTS=$BATS_TEST_TMPDIR/state/m2t/exec-receipts
  M2T_EXEC_LOCKS=$BATS_TEST_TMPDIR/state/m2t/locks
  mkdir -p "$M2T_EXEC_RECEIPTS" "$M2T_EXEC_LOCKS"
  M2T_EXEC_NAMESPACE=$(printf '%s' "$BATS_TEST_TMPDIR/state/m2t" | sha256sum | cut -c1-32)
  token=$(printf %032d 7)
  volume=$(printf %064d 9)
  printf '%s\t%s\nsource\t%s\t%s\n' "$token" "$M2T_EXEC_NAMESPACE" "$volume" "$(($(date +%s)-60))" >"$M2T_EXEC_RECEIPTS/$token"
  export M2T_EXEC_NAMESPACE token volume
  stub_docker '
case $1 in
  volume)
    case $2 in
      ls) echo "$volume" ;;
      inspect)
        if [[ $* == *m2t.invocation* && $* != *m2t.kind* ]]; then echo "$token"
        else echo "exec|$M2T_EXEC_NAMESPACE|$token|source"; fi ;;
      rm) exit 0 ;;
    esac ;;
  ps) [[ ${REFERENCED:-0} == 1 ]] && echo abc; exit 0 ;;
esac'
  m2t_exec_reconcile
  grep -q "^volume rm $volume$" "$DOCKER_LOG"
  [ ! -e "$M2T_EXEC_RECEIPTS/$token" ]
  printf '%s\t%s\nsource\t%s\t%s\n' "$token" "$M2T_EXEC_NAMESPACE" "$volume" "$(($(date +%s)-60))" >"$M2T_EXEC_RECEIPTS/$token"
  : >"$DOCKER_LOG"
  export REFERENCED=1
  m2t_exec_reconcile
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  [ -e "$M2T_EXEC_RECEIPTS/$token" ]
  export REFERENCED=0
  exec {lockfd}>>"$M2T_EXEC_LOCKS/$token.lock"
  flock -x "$lockfd"
  : >"$DOCKER_LOG"
  m2t_exec_reconcile
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  exec {lockfd}>&-
  printf '%s\t%s\nsource\t%s\t%s\n' "$token" "$M2T_EXEC_NAMESPACE" "$volume" "$(date +%s)" >"$M2T_EXEC_RECEIPTS/$token"
  : >"$DOCKER_LOG"
  m2t_exec_reconcile
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "partial recovery receipt rewrite retains the second orphan row and reports failure" {
  load_libs
  M2T_EXEC_RECEIPTS=$BATS_TEST_TMPDIR/receipts
  M2T_EXEC_LOCKS=$BATS_TEST_TMPDIR/locks
  mkdir -p "$M2T_EXEC_RECEIPTS" "$M2T_EXEC_LOCKS"
  export M2T_EXEC_NAMESPACE=$(printf %032d 1)
  export token=$(printf %032d 2)
  export first=$(printf %064d 3) second=$(printf %064d 4)
  created=$(($(date +%s)-60))
  receipt=$M2T_EXEC_RECEIPTS/$token
  printf '%s\t%s\nsource\t%s\t%s\nvendor\t%s\t%s\n' \
    "$token" "$M2T_EXEC_NAMESPACE" "$first" "$created" "$second" "$created" >"$receipt"
  cp "$receipt" "$BATS_TEST_TMPDIR/original"
  # Simulate a short successful write followed by an I/O error on the retained row.
  printf() {
    if [[ $1 == '%s\n' && ${2:-} == vendor$'\t'* ]]; then
      builtin printf '%s' "${2:0:7}"
      return 1
    fi
    builtin printf "$@"
  }
  stub_docker '
case $1 in
  volume) case $2 in
    ls) echo "$first" ;;
    inspect)
      if [[ $* == *m2t.invocation* && $* != *m2t.kind* ]]; then echo "$token"
      else echo "exec|$M2T_EXEC_NAMESPACE|$token|source"; fi ;;
    rm) exit 0 ;;
  esac ;;
  ps) exit 0 ;;
esac'
  m2t_exec_reconcile >"$BATS_TEST_TMPDIR/recovery-log" 2>&1
  cmp "$receipt" "$BATS_TEST_TMPDIR/original"
  grep -q 'could not update receipt' "$BATS_TEST_TMPDIR/recovery-log"
  ! grep -q 'exec recovery: removed ' "$BATS_TEST_TMPDIR/recovery-log"
  [ "$(find "$M2T_EXEC_RECEIPTS" -type f | wc -l)" -eq 1 ]
}

@test "EXIT receipt write failure keeps remaining ownership in memory and on disk" {
  load_libs
  M2T_EXEC_RECEIPT=$BATS_TEST_TMPDIR/receipt
  M2T_EXEC_NAMESPACE=$(printf %032d 1)
  M2T_EXEC_TOKEN=$(printf %032d 2)
  first=$(printf %064d 3)
  second=$(printf %064d 4)
  M2T_EXEC_ENTRIES=$(printf 'source\t%s\t1234567890\nvendor\t%s\t1234567890\n' "$first" "$second")
  M2T_EXEC_ENTRIES+=$'\n'
  m2t_exec_receipt_write
  cp "$M2T_EXEC_RECEIPT" "$BATS_TEST_TMPDIR/original"
  printf() {
    if [[ $1 == '%s' && ${2:-} == vendor$'\t'* ]]; then
      builtin printf '%s' "${2:0:7}"
      return 1
    fi
    builtin printf "$@"
  }
  ! m2t_exec_receipt_remove_entry source "$first"
  [[ $M2T_EXEC_ENTRIES == source$'\t'* ]]
  cmp "$M2T_EXEC_RECEIPT" "$BATS_TEST_TMPDIR/original"
}

@test "container cleanup never targets reserved name or a replaced identity" {
  load_libs
  M2T_EXEC_CONTAINER_NAME=m2t-exec-mine
  M2T_EXEC_NAMESPACE=$(printf %032d 1)
  M2T_EXEC_TOKEN=$(printf %032d 2)
  M2T_EXEC_CONTAINER_ID=$(printf %064d 3)
  stub_docker '
case $1 in
  inspect) echo "/m2t-exec-reused|exec-tool|$M2T_EXEC_NAMESPACE|$M2T_EXEC_TOKEN|$M2T_EXEC_CONTAINER_ID" ;;
  rm) exit 99 ;;
esac'
  ! m2t_exec_container_cleanup
  ! grep -q '^rm ' "$DOCKER_LOG"
  M2T_EXEC_CONTAINER_ID=
  m2t_exec_container_cleanup
  ! grep -q '^rm ' "$DOCKER_LOG"
}

@test "malformed or missing cidfile cannot authorize container removal" {
  load_libs
  M2T_EXEC_CIDFILE=$BATS_TEST_TMPDIR/id
  M2T_EXEC_CONTAINER_NAME=m2t-exec-mine
  M2T_EXEC_NAMESPACE=$(printf %032d 1)
  M2T_EXEC_TOKEN=$(printf %032d 2)
  stub_docker '[[ $1 != rm ]]'
  ! m2t_exec_container_capture
  printf 'short\n' >"$M2T_EXEC_CIDFILE"
  ! m2t_exec_container_capture
  m2t_exec_container_cleanup
  ! grep -q '^rm ' "$DOCKER_LOG"
}

@test "volume cleanup preserves changed ownership and Docker reference-query errors" {
  load_libs
  export M2T_EXEC_NAMESPACE=$(printf %032d 1)
  export M2T_EXEC_TOKEN=$(printf %032d 2)
  volume=$(printf %064d 3)
  stub_docker '
case $1 in
  volume) [[ $2 == inspect ]] && echo "exec|$M2T_EXEC_NAMESPACE|$M2T_EXEC_TOKEN|source" ;;
  ps) exit 57 ;;
esac'
  ! m2t_exec_safe_volume_remove "$volume" "$M2T_EXEC_NAMESPACE" "$M2T_EXEC_TOKEN" source
  ! grep -q '^volume rm ' "$DOCKER_LOG"
  stub_docker '
case $1 in
  volume) [[ $2 == inspect ]] && echo "exec|foreign|$M2T_EXEC_TOKEN|source" ;;
  ps) exit 0 ;;
esac'
  ! m2t_exec_safe_volume_remove "$volume" "$M2T_EXEC_NAMESPACE" "$M2T_EXEC_TOKEN" source
  ! grep -q '^volume rm ' "$DOCKER_LOG"
}

@test "help declares access, trust and literal command boundary" {
  run "$M2T_BIN" --help
  [ "$status" -eq 0 ]
  [[ $output == *'exec [--composer-dir <relative-dir>] [--write] [--git] [--require-coverage-driver] -- <program>'* ]]
  [[ $output == *'Project code is trusted'* ]]
}

@test "Git alternate index is mapped only from selected metadata, without external mounts" {
  repo="$BATS_TEST_TMPDIR/project"
  git -C "$repo" init -q
  git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.org commit --allow-empty -qm base
  linked="$BATS_TEST_TMPDIR/linked worktree"
  git -C "$repo" worktree add -qb linked "$linked" >/dev/null
  gitdir=$(git -C "$linked" rev-parse --absolute-git-dir)
  common=$(git -C "$linked" rev-parse --path-format=absolute --git-common-dir)
  cat >"$BATS_TEST_TMPDIR/check-index" <<'SH'
#!/usr/bin/env bash
source "$M2T_SCRIPTS/lib/common.sh"
source "$M2T_SCRIPTS/lib/cmd_exec.sh"
M2T_EXEC_PROJECT=$1
M2T_EXEC_WRITE=$2
M2T_EXEC_MOUNTS=()
M2T_EXEC_ENV=()
m2t_exec_git_mounts
printf '%s\n' "${M2T_EXEC_MOUNTS[@]}" "${M2T_EXEC_ENV[@]}"
SH
  chmod +x "$BATS_TEST_TMPDIR/check-index"
  export M2T_SCRIPTS
  export GIT_INDEX_FILE="$gitdir/index.lock"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 0
  [ "$status" -eq 0 ]
  [[ $output == *"GIT_INDEX_FILE=/m2t/gitdir/index.lock"* && $output == *'readonly'* ]]
  export GIT_DIR="$repo/.git" GIT_WORK_TREE="$repo"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 0
  [ "$status" -eq 0 ]
  [[ $output == *"src=$gitdir,dst=/m2t/gitdir"* ]]
  unset GIT_DIR GIT_WORK_TREE
  export GIT_INDEX_FILE="$common/alternate-index"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 1
  [ "$status" -eq 0 ]
  [[ $output == *"GIT_INDEX_FILE=/m2t/common/alternate-index"* ]]
  export GIT_INDEX_FILE="$BATS_TEST_TMPDIR/outside"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 0
  [ "$status" -eq 64 ]
  ln -s index "$gitdir/linked-index"
  export GIT_INDEX_FILE="$gitdir/linked-index"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 0
  [ "$status" -eq 64 ]
  export GIT_INDEX_FILE="$gitdir/../index"
  run "$BATS_TEST_TMPDIR/check-index" "$linked" 0
  [ "$status" -eq 64 ]
}
