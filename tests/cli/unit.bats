#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  stub_installed_dependency
  make_initialized_worktree "$BATS_TEST_TMPDIR/wt"
  cd "$BATS_TEST_TMPDIR/wt"
  init_images src
  echo '{"packages":[]}' >src/composer.lock
  export STUB_SUITE_IMAGES=1
}

@test "unit rejects conflicting overrides and unsupported Magento before dependency use" {
  stub_docker 'exit 0'
  run -78 env M2T_RUNNER_IMAGE=untrusted:latest "$M2T_BIN" unit app/code
  grep -Fq 'Unset M2T_RUNNER_IMAGE' "$XDG_STATE_HOME"/m2t/executions/unit-*/output.log
  echo '{"name":"magento/magento2ce","version":"2.4.6"}' >src/composer.json
  run -78 "$M2T_BIN" unit app/code
  grep -Fq 'Check the supported Magento bases' "$XDG_STATE_HOME"/m2t/executions/unit-*/output.log
  echo '{"packages":[{"name":"magento/product-community-edition","version":"2.4.9"}]}' >src/composer.lock
  before=$(sha256sum src/composer.* .m2t/config.json)
  run -78 "$M2T_BIN" unit app/code
  grep -Fq 'Reconcile Magento versions' "$XDG_STATE_HOME"/m2t/executions/unit-*/output.log
  [ "$before" = "$(sha256sum src/composer.* .m2t/config.json)" ]
  [ ! -e "$BATS_TEST_TMPDIR/dependency-use.lock" ]
  [ ! -e "$HOME/operations" ]
}

@test "unit needs a path and rejects conflicting config/report flags before Docker" {
  run "$M2T_BIN" unit
  [ "$status" -eq 64 ]
  run "$M2T_BIN" unit --bootstrap /tmp/bootstrap.php app/code
  [ "$status" -eq 64 ]
  run "$M2T_BIN" unit -cother.xml app/code
  [ "$status" -eq 64 ]
  run "$M2T_BIN" unit --log-junit /tmp/report.xml app/code
  [ "$status" -eq 64 ]
  run "$M2T_BIN" unit --config app/code
  [ "$status" -eq 64 ]
  [ ! -e "$DOCKER_LOG" ]
}

@test "unit usage includes the default XML and empty selection semantics" {
  run "$M2T_BIN" help
  [ "$status" -eq 0 ]
  [[ $output == *'unit [--config'* ]]
  [[ $output == *'dev/tests/unit/phpunit.xml.dist'* ]]
  [[ $output == *'Empty/skipped-only selections exit 64'* ]]
}

@test "unit requires the fixed Composer file before even a simulated vendor cache hit" {
  rm "$HOME/.composer/auth.json"
  export COMPOSER_AUTH='SENTINEL_LEGACY'
  stub_docker 'exit 1'
  run -70 "$M2T_BIN" unit app/code
  [[ $output != *SENTINEL* && $output != *auth.json* ]]
  [ ! -e "$DOCKER_LOG" ]
  [ ! -e "$BATS_TEST_TMPDIR/dependency-use.lock" ]
  grep -Fq '$HOME/.composer/auth.json' "$XDG_STATE_HOME"/m2t/executions/unit-*/output.log
  ! grep -Rq SENTINEL "$XDG_STATE_HOME/m2t/executions"
}

@test "unit value options remain argv and no service stack is invoked" {
  echo '<phpunit/>' >'src/dev/tests/unit/custom suite.xml.dist'
  stub_docker '
if [[ $1 == version ]]; then
  for dir in "$XDG_STATE_HOME"/m2t/executions/unit-*; do
    [[ ! -e $dir/result ]] && /code/bin/m2t logs --tail 0 2>"$BATS_TEST_TMPDIR/early"
  done
fi
case $1 in
  compose|version|volume) exit 0 ;;
  image) [[ $2 == inspect ]] && { [[ ${*: -1} == "{{.Id}}" ]] && echo image-id; exit 0; } ;;
  run) [[ " $* " == *" -f /v/.m2t-complete "* ]] && exit 0; echo container-id ;;
  exec) [[ " $* " != *" m2t-unit "* ]] || { echo "native unit stdout"; echo "native unit stderr" >&2; }; exit 0 ;;
  rm) exit 0 ;;
esac
exit 0'
  # The installed-revision API reports a hit; keep this test on argv/mount wiring.
  run --separate-stderr "$M2T_BIN" unit --config 'custom suite.xml.dist' \
    'app/code/Module/Test/Unit Test.php' --filter 'method with spaces'
  [ "$status" -eq 0 ]
  [[ $stderr == *'M2T: passed | execution unit-'* ]]
  [[ $output != *'vendor cache hit:'* ]]
  log=$(find "$XDG_STATE_HOME/m2t/executions" -name output.log -print -quit)
  [ -r "$log" ]
  grep -F 'vendor cache hit:' "$log"
  grep -F 'unit snapshot: started' "$log"
  grep -F 'unit cleanup: done' "$log"
  grep -Fx 'native unit stdout' "$log"
  grep -Fx 'native unit stderr' "$log"
  [[ $stderr != *'native unit'* && $output != *'native unit'* ]]
  grep -Fx 'status=0' "${log%/*}/result"
  dir=${log%/*}
  [ "$(stat -c %a "$dir/selection")" = 600 ]
  grep -F "${dir##*/} | unit | $log | worktree $PWD" "$BATS_TEST_TMPDIR/early"
  mapfile -d '' -t fields <"$dir/selection"
  [ "${#fields[@]}" -eq 3 ]
  [[ ${fields[0]} == "${dir##*/}" && ${fields[1]} == "$PWD" && ${fields[2]} =~ ^[0-9]{13}$ ]]
  grep -F -- '--network none' "$DOCKER_LOG"
  grep -F -- ':/src:ro' "$DOCKER_LOG"
  grep -Fx '<m2t-vendor-v2-fixture>' "$BATS_TEST_TMPDIR/php-runtime-args"
  grep -F 'PHP environment reused/prepared:' "$log"
  grep -F -- 'm2t-unit --config custom suite.xml.dist -- app/code/Module/Test/Unit Test.php --filter method with spaces' "$DOCKER_LOG"
  ! grep -E 'services|compose .*up|COMPOSER_AUTH' "$DOCKER_LOG"
}

@test "missing start keeps the root; publication failure preserves native status and receipt" {
  load_libs
  m2t_clock_ms() { return 1; }
  capture() {
    m2t_output_begin unit
    m2t_output_associate "$PWD"
    m2t_output_finish 19 fixture
  }
  run -19 --separate-stderr capture
  dir=${stderr%/output.log}
  dir=${dir##*'log '}
  printf '%s\0' "${dir##*/}" "$PWD" '' | cmp - "$dir/selection"
  mv() {
    [[ ${*: -1} != */selection ]] && command mv "$@"
  }
  run -19 --separate-stderr capture
  [[ $stderr == *'log selection unavailable'*'exit 19'* ]]
  dir=${stderr%/output.log}
  dir=${dir##*'log '}
  [ ! -e "$dir/selection" ]
  grep -Fx 'status=19' "$dir/result"
}

@test "unit-only nested application selects its own configured XML before Docker" {
  git init -q
  make_application site/magento
  cp src/composer.json site/magento/composer.json
  cp src/composer.lock site/magento/composer.lock
  echo '{"version":1,"magento_root":"site/magento","unit":{"phpunit":"review.xml"}}' >.m2t/config.json
  stub_docker 'if [[ $1 == image ]]; then echo image-id; fi'
  cd site/magento/app/code
  run -78 "$M2T_BIN" unit app/code
  [[ $output == *site/magento/dev/tests/unit/review.xml* ]]
  echo '<phpunit/>' >../../dev/tests/unit/review.xml
  ln -s review.xml ../../dev/tests/unit/link.xml
  run -78 "$M2T_BIN" unit --config link.xml app/code
  run -78 "$M2T_BIN" unit --config ../review.xml app/code
  [ ! -e "$DOCKER_LOG" ]
  run -0 "$M2T_BIN" unit app/code --filter 'a .* method'
  grep -F 'm2t-unit --config review.xml -- app/code --filter a .* method' "$DOCKER_LOG"
  ! grep -E 'compose .*up|services|db:|search:' "$DOCKER_LOG"
}

@test "runtime verification failure never launches PHPUnit or exports stale XML" {
  stub_docker '
if [[ " $* " == *" m2t-verify-suite "* ]]; then exit 78; fi
exit 0'
  report="$BATS_TEST_TMPDIR/report.xml"
  run -78 "$M2T_BIN" unit --junit "$report" app/code/Test.php
  [ ! -e "$report" ]
  grep -F 'm2t-verify-suite' "$DOCKER_LOG"
  ! grep -E ' m2t-unit |cat /app/unit-junit.xml' "$DOCKER_LOG"
}

@test "a failing PHPUnit retains its status while exporting only the requested report" {
  stub_docker '
case $1 in
  compose|version|volume|rm) exit 0 ;;
  image) [[ ${*: -1} == "{{.Id}}" ]] && echo image-id; exit 0 ;;
  run) [[ " $* " == *" -f /v/.m2t-complete "* ]] && exit 0; echo container-id ;;
  exec)
    [[ " $* " == *" m2t-unit "* ]] && exit 1
    [[ " $* " == *" cat /app/unit-junit.xml"* ]] && { echo "<testsuite tests=\"1\" />"; exit 0; }
    exit 0 ;;
esac
exit 0'
  report="$BATS_TEST_TMPDIR/report.xml"
  run --separate-stderr "$M2T_BIN" unit --junit "$report" app/code/Test.php
  [ "$status" -eq 1 ]
  [ "$(cat "$report")" = '<testsuite tests="1" />' ]
  [[ $stderr == *'M2T: failed | execution unit-'*'exit 1'*'log '* ]]
  log=${stderr##*'log '}
  [ -r "$log" ]
  grep -F 'unit PHPUnit: failed' "$log"
  grep -F 'unit cleanup: done' "$log"
  grep -Fx 'status=1' "${log%/*}/result"
}

@test "unit log write failure cannot publish a complete successful receipt" {
  stub_docker '
case $1 in
  compose|version|volume|rm) exit 0 ;;
  image) [[ ${*: -1} == "{{.Id}}" ]] && echo image-id; exit 0 ;;
  run) [[ " $* " == *" -f /v/.m2t-complete "* ]] && exit 0; echo container-id ;;
  exec) [[ " $* " != *" m2t-unit "* ]] || echo "native PHPUnit output"; exit 0 ;;
esac
exit 0'
  cat >"$STUB_BIN/tee" <<'SH'
#!/usr/bin/env bash
exec /usr/bin/tee --output-error=warn /dev/full
SH
  chmod +x "$STUB_BIN/tee"
  run --separate-stderr "$M2T_BIN" unit app/code/Test.php
  [ "$status" -eq 78 ]
  [[ $stderr == *'partial log '* && $output != *'native PHPUnit output'* ]]
  ! find "$XDG_STATE_HOME/m2t/executions" -name result | grep -q .
}

@test "TERM reconciles only invocation processes and preserves persistent runtime" {
  stub_docker '
case $1 in
  compose|version|volume|rm) exit 0 ;;
  image) [[ ${*: -1} == "{{.Id}}" ]] && echo image-id; exit 0 ;;
  run) [[ " $* " == *" -f /v/.m2t-complete "* ]] && exit 0; echo container-id ;;
  exec) [[ " $* " == *" m2t-unit "* ]] && { echo running >"$BATS_TEST_TMPDIR/running"; sleep 1; }; exit 0 ;;
esac
exit 0'
  "$M2T_BIN" unit app/code/Test.php >"$BATS_TEST_TMPDIR/stdout" 2>"$BATS_TEST_TMPDIR/stderr" &
  pid=$!
  for _ in {1..100}; do
    [[ ! -e $BATS_TEST_TMPDIR/running ]] || break
    sleep 0.05
  done
  [ -e "$BATS_TEST_TMPDIR/running" ]
  kill -TERM "$pid"
  result=0
  wait "$pid" || result=$?
  [ "$result" -eq 130 ]
  grep -E ' m2t-php-process stop [a-f0-9]{32}$' "$DOCKER_LOG"
  ! grep -E '^rm ' "$DOCKER_LOG"
}
