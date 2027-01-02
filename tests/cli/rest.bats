#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  M2T_API_SUITE=rest
  common_setup
  load_libs
  make_initialized_worktree "$BATS_TEST_TMPDIR/wt"
  cd "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$PWD
  api=dev/tests/api-functional
  target="$api/testsuite/A B/MyTest.php"
  module=app/code/Example/Shop/Test/Api/FileTest.php
  xml=src/$api/phpunit_rest.xml.dist
  mkdir -p "src/${target%/*}" "src/${module%/*}" src/$api/{config,framework} db .m2t/templates
  echo synthetic >db/dump.sql
  echo synthetic >.m2t/templates/env.php.template
  echo '<?php' >src/$api/config/install-config-mysql.php.dist
  echo '<?php' >src/$api/framework/bootstrap.php
  echo '<?php' >"src/$target"
  echo '<?php' >"src/$module"
  cat >"$xml" <<'XML'
<phpunit bootstrap="./framework/bootstrap.php"><php><const name="TESTS_WEB_API_ADAPTER" value="rest"/></php>
<testsuites><testsuite><directory>testsuite</directory><directory>../../../app/code/*/*/Test/Api</directory>
<exclude>testsuite/Magento/GraphQl</exclude><exclude>testsuite/private</exclude></testsuite></testsuites></phpunit>
XML
  sed 's/value="rest"/value="soap"/;s|<exclude>testsuite/Magento/GraphQl</exclude>||' "$xml" >"${xml/rest/soap}"
  git init -q
  git add .
  report=$BATS_TEST_TMPDIR/out.xml
  export M2T_SUITE_RUNTIME='{}'
}

@test "SOAP help and literal suite selection reject overrides, escapes and exclusions before Docker" {
  run -0 env M2T_API_JOB=forged M2T_API_OWNED=forged "$M2T_BIN" --worktree /missing soap --help
  [[ $output == *phpunit_soap.xml.dist*testCreateGroupSoap* ]]
  run -64 "$M2T_BIN" soap
  mkdir -p src/$api/testsuite/{Magento/GraphQl,private}
  touch src/$api/testsuite/{Magento/WebApiTest.php,Magento/GraphQl/FileTest.php,private/FileTest.php}
  ln -s "$PWD/src/$target" src/$api/testsuite/LinkTest.php
  for bad in "$api"/testsuite/{Magento/WebApiTest.php,Magento/GraphQl/FileTest.php,private/FileTest.php,LinkTest.php} \
      '../MyTest.php' "$api/testsuite/missingTest.php" "$api/testsuite/*Test.php"; do
    run -64 "$M2T_BIN" soap "$bad"
  done
  for flag in --endpoint --token --request --adapter --config --sandbox-id --runner; do
    run -64 "$M2T_BIN" soap "$target" "$flag" SENTINEL
    [[ $output != *SENTINEL* ]]
  done
  run -64 "$M2T_BIN" soap "$target" --filter testOne --filter testTwo
  run -78 env M2T_SOAP_TOKEN=SENTINEL "$M2T_BIN" soap "$target"
  m2t_select_worktree required soap "$module"
  m2t_select_worktree required soap "$target"
  old=$M2T_SUITE_DIGEST
  echo edit >>"src/$target"
  m2t_select_worktree required soap "$target"
  [[ $old != "$M2T_SUITE_DIGEST" && $M2T_GRAPHQL_XML == phpunit_soap.xml.dist ]]
  rm "${xml/rest/soap}"
  run -78 "$M2T_BIN" soap "$target"
  [[ $output == *phpunit_soap.xml.dist* && ! -e $DOCKER_LOG ]]
}

@test "REST help and refusals do not require a project or Docker" {
  run -0 "$M2T_BIN" --worktree /missing rest --help
  [[ $output == *testCreateGroupDuplicateGroupRest*Magento_Customer::group* ]]
  run -64 "$M2T_BIN" rest
  for bad in --adapter --endpoint --config --token --sandbox-id --bootstrap --log-junit --; do
    run -64 "$M2T_BIN" rest "$target" "$bad" x
  done
  run -64 "$M2T_BIN" rest "$target" --filter 'test.*'
  run -64 "$M2T_BIN" rest "$target" --resource Magento_Backend::admin
  run -64 "$M2T_BIN" rest "$target" --resource '*'
  run -64 "$M2T_BIN" rest "$target" --filter test --filter test
  run -78 env M2T_RUNNER_IMAGE=override "$M2T_BIN" rest "$target"
  run -78 env TESTS_BASE_URL=https://example.invalid "$M2T_BIN" rest "$target"
  run -64 "$M2T_BIN" rest "$target" --junit "$PWD/here"
  [ ! -e "$DOCKER_LOG" ]
}

@test "REST enforces native exclusions, file ownership, explicit adapter and current content" {
  mkdir -p src/$api/testsuite/{Magento/GraphQl,private}
  touch src/$api/testsuite/{Magento/WebApiTest.php,Magento/GraphQl/FileTest.php,private/FileTest.php}
  ln -s "$PWD/src/$target" src/$api/testsuite/LinkTest.php
  for bad in src/$api/testsuite/{Magento/WebApiTest.php,Magento/GraphQl/FileTest.php,private/FileTest.php,LinkTest.php} \
      src/../MyTest.php src/missingTest.php 'src/*Test.php'; do
    run -64 "$M2T_BIN" rest "${bad#src/}"
  done
  m2t_select_worktree required rest "$target"
  old=$M2T_SUITE_DIGEST
  echo edit >>"src/$target"
  m2t_select_worktree required rest "$target"
  [[ $old != "$M2T_SUITE_DIGEST" && $M2T_GRAPHQL_XML == phpunit_rest.xml.dist ]]
  m2t_select_worktree required rest "$module"
  sed -i 's/value="rest"/value="wrong"/' "$xml"
  run -78 "$M2T_BIN" rest "$target"
  rm "$xml"
  run -78 "$M2T_BIN" rest "$target"
  [[ $output == *"Restore $api/phpunit_rest.xml.dist"* ]]
}

proof() {
  printf '%s\n' "$1" >native.xml
  echo job >job
  python3 -IB "$M2T_HOME/lib/project.py" rest-report "$PWD" "$PWD" "$2" "$target" testOne '' "$report" hashes
}

@test "REST accepts exact datasets, scrubs diagnostics and never overwrites exports" {
  xml="<testsuite tests=\"1\" assertions=\"2\" errors=\"0\" skipped=\"0\" failures=\"1\"><testcase class=\"Shop\" name=\"testOne with data set &quot;SENTINEL&quot;\" time=\"0.2\" assertions=\"2\" file=\"/app/src/$target\"><failure>Authorization: SENTINEL</failure></testcase></testsuite>"
  run -0 proof "$xml" 1
  [[ $output == '1 executed, 2 assertions' && $(stat -c %a "$report") == 600 ]]
  ! grep -q SENTINEL "$report"
  rm rest.json
  echo keep >"$report"
  run -74 proof "$xml" 1
  [[ $(cat "$report") == keep ]]
}

@test "REST rejects empty, skipped, duplicate, mismatched, malformed and conflicting results" {
  run -64 proof '<testsuites/>' 0
  header='<testsuite tests="1" assertions="2" errors="0" skipped="0" failures="0">'
  leaf="<testcase class=\"Shop\" name=\"testOne\" time=\"0.2\" assertions=\"2\" file=\"/app/src/$target\"></testcase>"
  run -64 proof "${header/skipped=\"0\"/skipped=\"1\"}${leaf/>\</><skipped\/><}</testsuite>" 0
  run -78 proof "$header$leaf</testsuite>" 1
  for content in "$leaf$leaf" "${leaf/One/one}" "${leaf/MyTest/OtherTest}" "${leaf/2\" file/3\" file}" "$header" ""; do
    run -78 proof "$header$content</testsuite>" 0
  done
  [ ! -e "$report" ]
}

@test "REST rejects hidden results and enclosing warnings before publishing any proof" {
  local header='<testsuite tests="1" assertions="1" errors="0" skipped="0" failures="0">'
  local leaf="<testcase class=\"Shop\" name=\"testOne\" time=\"0.2\" assertions=\"1\" file=\"/app/src/$target\">"
  local hidden='<testcase name="testOther"><failure>bad</failure></testcase>'
  local close='</testcase></testsuite>' tag
  for tag in system-out system-err failure skipped; do
    local group=$header code=0
    if [[ $tag == failure ]]; then group=${header/failures=\"0\"/failures=\"1\"}; code=1; fi
    if [[ $tag == skipped ]]; then group=${header/skipped=\"0\"/skipped=\"1\"}; fi
    run -78 proof "$group$leaf<$tag>$hidden</$tag>$close" "$code"
    [[ ! -e rest.json && ! -e $report ]]
  done
  run -78 proof "<testsuites warnings=\"1\">$header$leaf$close</testsuites>" 0
  [[ ! -e rest.json && ! -e $report ]]
  run -78 proof "${header%>}"' warnings="1">'"$leaf$close" 0
  [[ ! -e rest.json && ! -e $report ]]
  run -0 proof "${header%>}"' warnings="0">'"$leaf<system-out>&lt;failure&gt;SENTINEL&lt;/failure&gt;</system-out>$close" 0
  [[ -s rest.json && -s $report && $(cat "$report") != *SENTINEL* ]]
}

@test "REST ignores inherited timing destinations before shared setup and recording" {
  export M2T_TIMING_FILE=$HOME/timing M2T_RUN_TIMING_FILE=$HOME/mirror
  printf sentinel >"$M2T_TIMING_FILE"
  printf sentinel >"$M2T_RUN_TIMING_FILE"
  invoke() {
    M2T_TMP=$(mktemp -d)
    trap 'm2t_cli_exit "$?"' EXIT
    m2t_vendor_preflight() { :; }
    m2t_require_docker() { :; }
    m2t_search_service() { :; }
    m2t_ensure_runner_image() { :; }
    m2t_select_persistent_environment() { return 78; }
    m2t_cmd_api rest "$target"
  }
  run -78 invoke
  [ "$(cat "$HOME/timing")" = sentinel ]
  [ "$(cat "$HOME/mirror")" = sentinel ]
}

@test "API preparation ignores inherited registry state and rejects missing SOAP support" {
  export M2T_RUN_DIR=$HOME/foreign M2T_RUN_ID=run-20270101T000000Z-01234567 M2T_RUN_OWNER=1
  mkdir "$M2T_RUN_DIR"
  printf sentinel >"$M2T_RUN_DIR/update.lock"
  stub_docker 'exit 0'
  invoke() {
    M2T_TMP=$(mktemp -d)
    trap 'm2t_cli_exit "$?"' EXIT
    m2t_vendor_preflight() { :; }
    m2t_require_docker() { :; }
    m2t_search_service() { :; }
    m2t_ensure_runner_image() { :; }
    m2t_select_persistent_environment() { :; }
    m2t_search_prepare() { :; }
    m2t_graphql_idle() { :; }
    m2t_ensure_vendor() { :; }
    m2t_prepare_persistent_database() { :; }
    m2t_services_ready() { :; }
    m2t_compose() {
      if [[ $* == *'extension_loaded("soap")'* ]]; then
        return 78
      fi
      if [[ $* == *'m2t-graphql prepare' ]]; then
        touch "$HOME/prepared"
        [[ -z ${M2T_RUN_DIR+x}${M2T_RUN_ID+x}${M2T_RUN_OWNER+x} ]] || return 78
        return 69
      fi
    }
    m2t_cmd_api "$1" "$target"
  }
  run invoke rest
  [ -e "$HOME/prepared" ]
  [ "$(cat "$M2T_RUN_DIR/update.lock")" = sentinel ]
  [ "$status" = 69 ]
  rm "$HOME/prepared"
  run -78 --separate-stderr invoke soap
  [[ -z $output && $stderr == *"SOAP extension unavailable."* && ! -e $HOME/prepared ]]
  [ "$(cat "$M2T_RUN_DIR/update.lock")" = sentinel ]
}

@test "REST help cannot inherit another command's cleanup or capture ownership" {
  stub_docker 'exit 99'
  printf sentinel >"$HOME/foreign-receipt"
  run -0 env M2T_UNIT_CONTAINER=foreign M2T_PHP_ACTIVE=1 M2T_EXEC_RECEIPT="$HOME/foreign-receipt" \
    M2T_EXEC_LOCK_FD=99 M2T_OUTPUT_DIR="$HOME" M2T_OUTPUT_WRITER_ERR=invalid "$M2T_BIN" rest --help
  [[ ! -e $DOCKER_LOG && ! -e $HOME/result && $(cat "$HOME/foreign-receipt") == sentinel ]]
}

@test "REST grants unique jobs and keeps raw output private on interruption and retry" {
  m2t_functional_execute() {
    echo SENTINEL
    printf '%s\t%s\t%s\n' "$M2T_API_JOB" "$method" "$resource" >>"$HOME/jobs"
    exit 130
  }
  invoke() {
    M2T_TMP=$(mktemp -d)
    trap 'm2t_cli_exit "$?"' EXIT
    m2t_cmd_api rest "$target" --filter testOne --resource Example_Shop::read
  }
  for _ in 1 2; do
    run -130 --separate-stderr invoke
    [[ -z $output && $stderr == *'REST execution interrupted.'*rest-* && $stderr != *SENTINEL* ]]
  done
  [ "$(sort -u "$HOME/jobs" | wc -l)" = 2 ]
}

fake_execution() {
  M2T_TMP=$(mktemp -d)
  trap 'm2t_cli_exit "$?"' EXIT
  m2t_functional_execute() {
    M2T_API_OWNED=selected
    [[ $mode != prepare ]] || exit 130
    m2t_api_test
  }
  m2t_compose() {
    if [[ $* == *'m2t-graphql test '* ]]; then
      echo 'Authorization: SENTINEL'
      [[ $mode != interrupt ]] || exit 130
      [[ $mode != error ]] || return 2
      [[ $mode != assertion && $mode != assertion_collision && $mode != nested ]] || return 1
      return 0
    fi
    [[ $* == *'m2t-rest.php report '* ]] || return 78
    if [[ ${api_suite:-rest} == soap ]]; then
      case $mode in
        wsdl) return 81 ;;
        transport) return 82 ;;
        auth) return 83 ;;
        missing) echo '[]' ;;
        *) python3 -c 'import hashlib,json,sys; print(json.dumps([json.dumps(dict(job=sys.argv[1],wsdl="a"*64,
          service="storeV1",operation="storeV1Get",outcome="response",case=hashlib.sha256(b"testOne").hexdigest(),**{"class":"Example"}))]))' \
            "$M2T_API_JOB" ;;
      esac
    fi
    local failures=0 details=''
    if [[ $mode == assertion || $mode == assertion_collision ]]; then failures=1; details='<failure>SENTINEL</failure>'; fi
    if [[ $mode == nested ]]; then failures=1; details='<failure><testcase/></failure>'; fi
    if [[ $mode == collision || $mode == assertion_collision ]]; then echo original >"$report"; fi
    if [[ $mode == empty ]]; then echo '<testsuites/>'; return; fi
    printf '<testsuite tests="1" assertions="1" failures="%s" errors="0" skipped="0"><testcase class="Example" name="testOne" file="/app/src/%s" time="1" assertions="1">%s</testcase></testsuite>' "$failures" "$target" "$details"
  }
  m2t_api_dispose() {
    printf '%s\n' "$M2T_API_JOB" >"$HOME/disposed"
    if [[ $mode == capture ]]; then rm "$M2T_OUTPUT_DIR/output.log"; fi
    if [[ $mode == cleanup || $mode == error ]]; then return 73; fi
  }
  m2t_cmd_api "${api_suite:-rest}" "$target" --filter testOne --junit "$report"
}

@test "verified API assertion and JUnit collision preserve both diagnoses and native exit" {
  mode=assertion_collision
  for api_suite in soap rest; do
    rm -f "$report" "$HOME/disposed"
    run -1 --separate-stderr fake_execution
    [[ -z $output && $stderr != *SENTINEL* && $stderr == *"exit 1"* ]]
    [[ $stderr == *"${api_suite^^} assertion failed: testOne."*"${api_suite^^} JUnit export failed. Use a fresh file outside the worktree."* ]]
    [[ $(cat "$HOME/disposed") == "$api_suite"-* ]]
    cmp "$report" <(echo original)
  done
}

@test "SOAP distinguishes WSDL, transport, authorization and assertion failures and requires exchange proof" {
  api_suite=soap
  for pair in prepare:130 interrupt:130 error:2 empty:64 cleanup:73 collision:74 capture:78 nested:1 assertion:1 \
      missing:78 wsdl:78 transport:78 auth:78 pass:0; do
    mode=${pair%:*}
    rm -f "$report" "$HOME/disposed"
    run "-${pair#*:}" --separate-stderr fake_execution
    [[ -z $output && $stderr != *SENTINEL* && $stderr == *"exit ${pair#*:}"* && $(cat "$HOME/disposed") == soap-* ]]
    case $mode in
      wsdl) [[ $stderr == *'SOAP WSDL unavailable.'* ]] ;;
      transport) [[ $stderr == *'SOAP transport failed.'* ]] ;;
      auth) [[ $stderr == *'SOAP authorization failed.'* ]] ;;
      missing|nested) [[ $stderr == *'SOAP execution failed.'* && ! -e $report ]] ;;
      empty) [[ $stderr == *'Check the selected soap target.'* ]] ;;
      assertion) [[ $stderr == *'SOAP assertion failed: testOne.'* && $(cat "$report") != *SENTINEL* ]] ;;
      pass) [[ $stderr == *'passed | 1 executed'*soap-* ]] ;;
    esac
  done
}

@test "SOAP evidence binds the selected job and method, strips dataset labels and rejects partial proof" {
  job=soap-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  echo "$job" >job
  native="<testsuite tests=\"1\" assertions=\"1\" errors=\"0\" failures=\"0\" skipped=\"0\"><testcase class=\"Shop\" name=\"testOne with data set &quot;SENTINEL&quot;\" time=\"1\" assertions=\"1\" file=\"/app/src/$target\"><system-out>Authorization: SENTINEL</system-out></testcase></testsuite>"
  exchange=$(python3 -c 'import hashlib,json,sys; print(json.dumps([json.dumps(dict(job=sys.argv[1],wsdl="b"*64,
    service="shopV1",operation="shopV1Get",case=hashlib.sha256(sys.argv[2].encode()).hexdigest(),
    outcome="response",**{"class":"Shop"}))]))' "$job" 'testOne with data set "SENTINEL"')
  verify=(python3 -IB "$M2T_HOME/lib/project.py" soap-report "$PWD" "$PWD" 0 "$target" testOne '' "$report" hashes)
  for proof in "${exchange/$job/${job%a}b}" "${exchange/Shop/Other}" "${exchange/response/fault}" '[]'; do
    printf '%s\n%s' "$proof" "$native" >soap.report
    run -78 "${verify[@]}"
    [[ ! -e $report && ! -e soap.json ]]
    rm -f native.xml
  done
  printf '%s\n%s' "$exchange" "$native" >soap.report
  run -0 "${verify[@]}"
  [[ $(cat "$report") == *'with data set #0'* && $(cat "$report") != *SENTINEL* ]]
  [[ $(cat soap.json) == *shopV1Get* ]]
}

@test "REST finalizes each disposable attempt and preserves the primary process failure" {
  for pair in prepare:130 interrupt:130 error:2 empty:64 cleanup:73 collision:74 capture:78 nested:1 assertion:1 pass:0; do
    mode=${pair%:*}
    rm -f "$report" "$HOME/disposed"
    run "-${pair#*:}" --separate-stderr fake_execution
    [[ -z $output && $stderr != *SENTINEL* && $stderr == *"exit ${pair#*:}"* && -s $HOME/disposed ]]
    case $mode in
      pass) [[ $stderr == *'passed | 1 executed'* ]] ;;
      assertion) [[ $stderr == *'REST assertion failed: testOne.'* && $(cat "$report") != *SENTINEL* ]] ;;
      nested) [[ $stderr == *'REST execution failed.'* && $stderr != *executed* && ! -e $report ]] ;;
      collision) [[ $(cat "$report") == original ]] ;;
      empty) [[ $stderr == *'No matching tests ran.'* ]] ;;
      error|cleanup) [[ $stderr == *'cleanup incomplete.'* ]] ;;
    esac
  done
}

@test "REST cleanup interrupts cannot publish success or replace an earlier failure" {
  M2T_API_OWNED=selected
  m2t_api_dispose() { local status=0; kill -TERM "$BASHPID"; }
  for status_code in 0 1; do
    M2T_TMP=$(mktemp -d)
    run m2t_cli_exit "$status_code"
    if [[ $status_code == 0 ]]; then [ "$status" = 130 ]; else [ "$status" = 1 ]; fi
  done
}

@test "REST refuses teardown without both locks or on uncertain job ownership" {
  M2T_API_JOB=rest-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  M2T_API_OWNED=selected
  M2T_INSTANCE=peer
  M2T_TMP=$BATS_TEST_TMPDIR
  M2T_WORKTREE=$PWD
  timeout() { touch "$HOME/mutation"; }
  run -78 m2t_api_dispose
  M2T_ENVIRONMENT_LOCK_FDS=(3 4)
  run -78 m2t_api_dispose
  [ ! -e "$HOME/mutation" ]
}

@test "REST disposal under shared admission preserves locked REST and GraphQL peers" {
  export M2T_SUITE_RUNTIME='{"images":{"db":{"id":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}}}'
  stub_docker 'exit 0'
  M2T_OUTPUT_ID=rest-20270101T000000Z-01234567
  M2T_OUTPUT_DIR=$XDG_STATE_HOME/m2t/executions/$M2T_OUTPUT_ID
  mkdir -m700 -p "$M2T_OUTPUT_DIR"
  M2T_WORKTREE=$PWD
  M2T_MAGENTO_ROOT=src
  M2T_API_JOB=rest-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  (umask 077; echo "$M2T_API_JOB" >"$M2T_OUTPUT_DIR/job")
  peers=(rest-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb graphql-peer soap-cccccccccccccccccccccccccccccccc)
  for job in "${peers[@]}"; do
    m2t_lock_environment graphql "$PWD" "$job" 1 src
    # Keep the peer locks open on their original descriptors.
    M2T_ENVIRONMENT_LOCK_FDS=()
  done
  m2t_lock_environment graphql "$PWD" "$M2T_API_JOB" 1 src
  M2T_INSTANCE=$M2T_API_OWNED
  run -73 python3 -I "$M2T_HOME/lib/lifecycle_cli.py" dispose-rest --state "$XDG_STATE_HOME/m2t" \
    --worktree "$PWD" --scope graphql --job "$M2T_API_JOB" --execution "$M2T_OUTPUT_ID"
  [ ! -e "$M2T_OUTPUT_DIR/disposed" ]
  m2t_api_dispose
  m2t_unlock_environment
  [[ $(cat "$M2T_OUTPUT_DIR/disposed") == "$M2T_API_JOB" ]]
  for job in "${peers[@]}"; do
    m2t_environment verify graphql "$PWD" "$job" src
    run -73 m2t_lock_environment graphql "$PWD" "$job" 1 src
  done
  run m2t_environment verify graphql "$PWD" "$M2T_API_JOB" src
  [ "$status" != 0 ]
}

@test "SOAP refuses a preexisting sandbox before taking cleanup ownership" {
  export M2T_SUITE_RUNTIME='{"images":{"db":{"id":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}}}'
  stub_docker 'exit 0'
  M2T_MAGENTO_ROOT=src
  job=soap-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  m2t_lock_environment graphql "$PWD" "$job" 1 src
  m2t_unlock_environment
  M2T_API_SUITE=soap M2T_API_JOB=$job
  run -78 m2t_lock_environment graphql "$PWD" "$job" 1 src
  m2t_environment verify graphql "$PWD" "$job" src
}
