#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() { helper=/m2t/bin/m2t-batch-report.php; }

@test "batch parser sums leaf suites once and preserves inherited skip file accounting" {
  xml='<testsuites><testsuite tests="2"><testsuite file="/app/src/Pass.php" tests="1" assertions="2" failures="0" errors="0" skipped="0"><testcase name="pass with data set &quot;one&quot;"/></testsuite><testsuite file="/app/src/Skip.php" tests="1" assertions="0" failures="0" errors="0" skipped="1"><testcase name="inherited" file="/app/src/Base.php"><skipped/></testcase></testsuite></testsuite></testsuites>'
  run bash -c 'printf "%s" "$1" | php "$2" analyze' _ "$xml" "$helper"
  [ "$status" = 0 ]
  [[ "$output" == *'"tests":2,"assertions":2,"failures":0,"errors":0,"skipped":1'* ]]
  [[ "$output" == *'"reported":["Pass.php","Skip.php"]'* ]]
  [[ "$output" == *'"unknown":false'* ]]
}

@test "batch parser rejects DTD malformed counters and unsafe files" {
  for xml in '<!DOCTYPE testsuite [<!ENTITY x SYSTEM "file:///etc/passwd">]><testsuite/>' '<bad' \
    '<testsuite tests="-1" assertions="0" failures="0" errors="0" skipped="0"/>' \
    '<testsuite tests="1" assertions="0" failures="0" errors="0" skipped="0"><testcase file="/etc/passwd"/></testsuite>' \
    '<testsuite tests="1" assertions="0" failures="0" errors="0" skipped="0"><testcase file="../secret.php"/></testsuite>'; do
    run bash -c 'printf "%s" "$1" | php "$2" analyze' _ "$xml" "$helper"
    [ "$status" = 69 ]
  done
}

@test "batch parser reports unknown attribution without inventing a file" {
  run bash -c 'printf "%s" "$1" | php "$2" analyze' _ '<testsuite tests="1" assertions="0" failures="0" errors="0" skipped="1"><testcase name="skip"><skipped/></testcase></testsuite>' "$helper"
  [ "$status" = 0 ]
  [[ "$output" == *'"reported":[],"unknown":true'* ]]
}

@test "runner receipt records exact tuple config hash literal files and option digest" {
  mkdir -p /app/src/dev/tests/integration /app/src/m2t-batch-fixture
  config=m2t-batch-fixture.xml
  printf '<phpunit/>\n' >"/app/src/dev/tests/integration/$config"
  touch '/app/src/m2t-batch-fixture/A Test.php'
  printf 'v1\trun-20261107T000000Z-1234abcd\t123\t456\n' >/m2t/out/run.tuple
  run php "$helper" receipt "$config" '/app/src/m2t-batch-fixture/A Test.php' --filter 'testA|testB'
  [ "$status" = 0 ]
  php -r '
    $r=json_decode(file_get_contents("/m2t/out/selection.json"),true,512,JSON_THROW_ON_ERROR);
    if ($r["tuple"]!=="v1\trun-20261107T000000Z-1234abcd\t123\t456"
      || $r["submitted"]!==["m2t-batch-fixture/A Test.php"]
      || $r["filter_digest"]!==hash("sha256","--filter\0testA|testB\0")
      || $r["config_digest"]!==hash_file("sha256","/app/src/dev/tests/integration/".$argv[1])) exit(1);
  ' "$config"
  run php "$helper" receipt "$config" --bootstrap secret.php
  [ "$status" = 69 ]
  rm -f "/app/src/dev/tests/integration/$config" '/app/src/m2t-batch-fixture/A Test.php' /m2t/out/selection.json /m2t/out/run.tuple
  rmdir /app/src/m2t-batch-fixture
}
