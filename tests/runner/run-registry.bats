#!/usr/bin/env bats

setup() {
  rm -f /m2t/out/run.sid /m2t/out/run.tuple
  export M2T_RUN_ID=run-20261107T040000Z-1234abcd
  printf old >/m2t/out/junit.xml
  printf old >/m2t/out/timings.tsv
  printf old >/m2t/out/graphql-timings.tsv
}

@test "integration attributes the session after report reset before validation" {
  run /m2t/bin/m2t-run --invalid
  [[ $status == 64 ]]
  [[ ! -e /m2t/out/junit.xml && ! -e /m2t/out/timings.tsv && ! -e /m2t/out/run.sid ]]
  IFS=$'\t' read -r version id pid ticks </m2t/out/run.tuple
  [[ $version == v1 && $id == "$M2T_RUN_ID" && $pid =~ ^[0-9]+$ && $ticks =~ ^[0-9]+$ ]]
  ! kill -0 "$pid" 2>/dev/null
}

@test "GraphQL prepare resets both reports and test preserves only preparation timings" {
  # Selection/config fail before any DB/service work, but after entry reset.
  run /m2t/bin/m2t-graphql prepare
  [[ $status != 0 && ! -e /m2t/out/junit.xml && ! -e /m2t/out/graphql-timings.tsv ]]
  grep -q "$M2T_RUN_ID" /m2t/out/run.tuple
  printf current-preparation >/m2t/out/graphql-timings.tsv
  printf old >/m2t/out/junit.xml
  run /m2t/bin/m2t-graphql test --invalid
  [[ $status != 0 && ! -e /m2t/out/junit.xml ]]
  [[ $(cat /m2t/out/graphql-timings.tsv) == current-preparation ]]
  grep -q "$M2T_RUN_ID" /m2t/out/run.tuple
}

@test "legacy untagged invocation invalidates old attribution" {
  printf 'old tuple\n' >/m2t/out/run.tuple
  unset M2T_RUN_ID
  run /m2t/bin/m2t-run --invalid
  [[ $status == 64 && ! -e /m2t/out/run.tuple ]]
}

@test "integration JUnit requires an executable testcase, not a root count or skipped-only selection" {
  local report="$BATS_TEST_TMPDIR/junit.xml"
  printf '%s\n' '<?xml version="1.0"?><testsuites/>' >"$report"
  run /m2t/bin/m2t-junit-executable "$report"
  [[ $status == 1 ]]
  printf '%s\n' '<testsuites tests="1"><testsuite><testcase name="skip"><skipped/></testcase></testsuite></testsuites>' >"$report"
  run /m2t/bin/m2t-junit-executable "$report"
  [[ $status == 1 ]]
  printf '%s\n' '<testsuites><testsuite tests="1"><testcase name="pass"/></testsuite></testsuites>' >"$report"
  run /m2t/bin/m2t-junit-executable "$report"
  [[ $status == 0 ]]
  printf '%s\n' 'broken XML' >"$report"
  run /m2t/bin/m2t-junit-executable "$report"
  [[ $status == 1 ]]
  run /m2t/bin/m2t-junit-executable "$BATS_TEST_TMPDIR/missing.xml"
  [[ $status == 1 ]]
  for outcome in failure error incomplete; do
    printf '<testsuite><testcase name="case"><%s/></testcase></testsuite>' "$outcome" >"$report"
    run /m2t/bin/m2t-junit-executable "$report"
    [[ $status == 1 ]]
  done
}
