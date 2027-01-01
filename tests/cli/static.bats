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
  mkdir -p src/dev/tests/static src/app/code
  target='app/code/Preço A.php'
  echo '<?php' >"src/$target"
  xml=src/dev/tests/static/phpunit.xml.dist
  suite='PHP Coding Standard Verification'
  file='<file>testsuite/Magento/Test/Php/LiveCodeTest.php</file>'
  config
  report="$BATS_TEST_TMPDIR/new report.xml"
  export VALID='<testsuites><testsuite tests="1" errors="0" failures="0" skipped="0" assertions="1"><testcase name="testStrictTypes" class="Magento\Test\Php\LiveCodeTest" classname="Magento.Test.Php.LiveCodeTest" file="/app/src/dev/tests/static/testsuite/Magento/Test/Php/LiveCodeTest.php" assertions="1"/></testsuite></testsuites>'
  stub_docker '
case " $* " in
  *" m2t-verify-suite "*) exit "${RUNTIME:-0}" ;;
  *" m2t-static --report "*) printf "%s" "${REPORT-$VALID}"; exit 0 ;;
  *" m2t-static "*)
    echo SENTINEL_PRIVATE
    touch "$BATS_TEST_TMPDIR/started"
    if [[ ${DELAY:-0} == 1 ]]; then sleep 1; fi
    if [[ ${COLLISION:-0} == 1 ]]; then echo mine >"$BATS_TEST_TMPDIR/new report.xml"; fi
    exit "${NATIVE:-0}" ;;
esac
if [[ $* == *:/workspace* && -e $BATS_TEST_TMPDIR/started ]]; then exit "${CLEANUP:-0}"; fi
exit 0'
}

config() {
  echo "<phpunit bootstrap=\"./framework/bootstrap.php\"><testsuites><testsuite name=\"$suite\">$file</testsuite>${1:-}</testsuites></phpunit>" >"$xml"
}

@test "static help is project free; invalid selections never provision" {
  run -0 "$M2T_BIN" --worktree /absent static --help
  [[ $output == *testStrictTypes*"$suite"*StoreDimensionProvider.php* ]]
  run -64 "$M2T_BIN" static
  ln -s 'Preço A.php' src/app/code/link.php
  for bad in app/code/link.php ../file.php /file.php "$target"$'\n.php' missing.php composer.json; do
    run -64 "$M2T_BIN" static "$bad"
  done
  run -64 "$M2T_BIN" static "$target" --filter testStrictTypes
  run -64 "$M2T_BIN" static "$target" --testsuite wrong
  run -64 "$M2T_BIN" static "$target" "$target"
  config "<testsuite name=\"$suite\">$file</testsuite>"
  run -64 "$M2T_BIN" static "$target"
  file=${file/Php/Xml}
  config
  run -64 "$M2T_BIN" static "$target"
  rm "$xml"
  run -78 "$M2T_BIN" static "$target"
  [[ $output == *'Static configuration missing.'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "static rejects hard-linked source and configuration before provisioning" {
  ln "src/$target" "$BATS_TEST_TMPDIR/other.php"
  run -64 "$M2T_BIN" static "$target"
  [[ $output == *'without links'* ]]
  rm "$BATS_TEST_TMPDIR/other.php"
  ln "$xml" "$BATS_TEST_TMPDIR/other.xml"
  run -78 "$M2T_BIN" static "$target"
  [[ $output == *'without hard links'* ]]
  [ ! -e "$DOCKER_LOG" ]
}

@test "static default and renamed suite use fresh input without unit XML; output stays private" {
  rm src/dev/tests/unit/phpunit.xml.dist
  before=$(sha256sum "src/$target")
  run -0 --separate-stderr "$M2T_BIN" static --junit "$report" "$target"
  [[ -z $output && $stderr == *'passed | testStrictTypes | 1 executed, 1 assertion | execution static-'* ]]
  [[ $stderr != *SENTINEL* && ${#stderr} -lt 1024 ]]
  [ "$(cat "$report")" = "$VALID" ]
  [ "$(stat -c %a "$report")" = 600 ]
  [ "$before" = "$(sha256sum "src/$target")" ]
  grep -F "m2t-static $suite $target" "$DOCKER_LOG"
  grep -F SENTINEL_PRIVATE "${stderr##*log }"
  suite='Padrão PHP'
  config
  echo edit >>"src/$target"
  digest=$(sha256sum <"src/$target")
  run -0 "$M2T_BIN" static --testsuite "$suite" "$target"
  grep -F "m2t-static $suite $target" "$DOCKER_LOG" | grep -F "${digest%% *}"
  ! grep -E 'compose .*up|COMPOSER_AUTH|docker.sock' "$DOCKER_LOG"
}

@test "static refuses collisions, linked parents, worktree destinations and failed cleanup" {
  ln -s "$BATS_TEST_TMPDIR" "$BATS_TEST_TMPDIR/link"
  for bad in "$PWD/inside" "$BATS_TEST_TMPDIR/link/file" "$PWD/src/composer.lock"; do
    run -64 "$M2T_BIN" static --junit "$bad" "$target"
  done
  [ ! -e "$DOCKER_LOG" ]
  run -78 env COLLISION=1 "$M2T_BIN" static --junit "$report" "$target"
  [[ $output == *'Static JUnit export failed.'* && $output != *'testStrictTypes failed:'* ]]
  [ "$(cat "$report")" = mine ]
  rm "$BATS_TEST_TMPDIR/started"
  run -1 env CLEANUP=1 "$M2T_BIN" static "$target"
  [[ $output == *'stage static cleanup'* && $output != *passed* ]]
  rm "$BATS_TEST_TMPDIR/started"
  run -19 env CLEANUP=1 NATIVE=19 "$M2T_BIN" static "$target"
}

@test "static rejects invalid evidence, missing tools and conflicting native outcomes" {
  run -76 env RUNTIME=76 "$M2T_BIN" static "$target"
  ! grep -F ' m2t-static ' "$DOCKER_LOG"
  run -64 env REPORT='<testsuites/>' "$M2T_BIN" static "$target"
  [[ $output == *'No matching tests ran.'* ]]
  for bad in '' '<' "${VALID/testStrictTypes/other}" "${VALID/LiveCodeTest.php/other.php}" \
    "${VALID/1/2}" "${VALID/\/>/><skipped\/><\/testcase>}" "$VALID$VALID"; do
    run -78 env REPORT="$bad" "$M2T_BIN" static --junit "$report" "$target"
    [ ! -e "$report" ]
  done
  run -1 env NATIVE=1 "$M2T_BIN" static --junit "$report" "$target"
  [ ! -e "$report" ]
  failure="<failure>Following files are missing strict type declaration:&#10;/app/src/$target&#10;SENTINEL</failure>"
  bad=${VALID/failures=\"0\"/failures=\"1\"}
  bad="${bad%%/>*}>$failure</testcase></testsuite></testsuites>"
  run -78 env REPORT="$bad" "$M2T_BIN" static "$target"
  run -1 env NATIVE=1 REPORT="$bad" "$M2T_BIN" static --junit "$report" "$target"
  [[ $output == *"testStrictTypes failed: $target"* && $output != *SENTINEL* ]]
  [ "$(cat "$report")" = "$bad" ]
}

@test "static preserves the verified violation and exit when JUnit export races" {
  failure="<failure>Following files are missing strict type declaration:&#10;/app/src/$target&#10;SENTINEL</failure>"
  bad=${VALID/failures=\"0\"/failures=\"1\"}
  bad="${bad%%/>*}>$failure</testcase></testsuite></testsuites>"
  run -1 --separate-stderr env NATIVE=1 REPORT="$bad" COLLISION=1 "$M2T_BIN" static --junit "$report" "$target"
  [[ -z $output && $stderr == *"testStrictTypes failed: $target is missing strict_types=1."* ]]
  [[ $stderr == *'Static JUnit export failed.'* && $stderr == *'exit 1'* && $stderr != *SENTINEL* ]]
  [ "$(cat "$report")" = mine ]
  [ "$(cat "$XDG_STATE_HOME"/m2t/executions/static-*/static.xml)" = "$bad" ]
}

@test "interrupted static releases the shared workspace for Unit and retains private evidence" {
  DELAY=1 "$M2T_BIN" static "$target" >"$BATS_TEST_TMPDIR/out" 2>&1 &
  pid=$!
  for _ in {1..100}; do
    [[ ! -e $BATS_TEST_TMPDIR/started ]] || break
    sleep .05
  done
  [ -e "$BATS_TEST_TMPDIR/started" ]
  "$M2T_BIN" unit app/code >"$BATS_TEST_TMPDIR/unit" 2>&1 &
  peer=$!
  kill -0 "$peer"
  kill -TERM "$pid"
  result=0
  wait "$pid" || result=$?
  [ "$result" = 130 ]
  wait "$peer"
  grep -F 'passed | execution unit-' "$BATS_TEST_TMPDIR/unit"
  grep -Fx status=130 "$XDG_STATE_HOME"/m2t/executions/static-*/result
  grep -E ' m2t-php-process stop [a-f0-9]{32}$' "$DOCKER_LOG"
}

@test "failed private writer prevents a complete static receipt and retains the primary exit" {
  printf '#!/bin/sh\nexec /usr/bin/tee --output-error=warn /dev/full\n' >"$STUB_BIN/tee"
  chmod +x "$STUB_BIN/tee"
  run -78 "$M2T_BIN" static "$target"
  [[ $output == *'partial log '* && $output != *SENTINEL* ]]
  run -19 env NATIVE=19 "$M2T_BIN" static "$target"
  [[ $output != *SENTINEL* ]]
  ! find "$XDG_STATE_HOME/m2t/executions" -name result | grep -q .
}
