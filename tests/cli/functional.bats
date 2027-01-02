#!/usr/bin/env bats
bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  make_initialized_worktree "$BATS_TEST_TMPDIR/wt"
  cd "$BATS_TEST_TMPDIR/wt"
  M2T_WORKTREE_ARG=$PWD
  target="app/code/A B/Shop/Test/Mftf/Test/BagTest.xml"
  mkdir -p "src/${target%/*}" src/dev/tests/api-functional/config db .m2t/templates
  echo synthetic >db/dump.sql
  echo synthetic >.m2t/templates/env.php.template
  echo '<?php return [];' >src/dev/tests/api-functional/config/install-config-mysql.php.dist
  sed 's/M2tStorefrontProductTest/BagTest/g' /code/runner/bin/M2tStorefrontProductTest.xml >"src/$target"
  git init -q
  git add .
}

@test "Functional help is offline and refusals precede provisioning" {
  run -0 --separate-stderr "$M2T_BIN" --worktree /missing functional --help
  [[ -z $stderr && $output == *M2tStorefrontProductTest*amOnPage* ]]
  run -64 "$M2T_BIN" functional
  for bad in unknown "../$target" "src/$target" "${target/Bag/*}" "${target/Bag/bag}"; do
    run -64 "$M2T_BIN" functional "$bad"
  done
  run -64 "$M2T_BIN" functional "$target" --filter x
  run -64 "$M2T_BIN" functional "$target" --junit /new --junit /other
  run -64 "$M2T_BIN" functional "$target" --junit "$PWD/here"
  for key in SELENIUM_HOST SELENIUM_JAR_PATH CHROMEDRIVER_DIR CHROME_BIN; do
    run -78 env "$key=SECRET" "$M2T_BIN" functional "$target"
    [[ $output == *'Unset Functional overrides'* && $output != *SECRET* && ! -e $DOCKER_LOG ]]
  done
}

@test "Functional rejects repeated worktree selectors before resolving either checkout" {
  other="$BATS_TEST_TMPDIR/other"
  make_initialized_worktree "$other"
  for style in split mixed equals; do
    case $style in
      split) args=(--worktree "$other" --worktree "$PWD") ;;
      mixed) args=(--worktree "$other" --worktree="$PWD") ;;
      equals) args=(--worktree="$PWD" --worktree="$other") ;;
    esac
    run -64 "$M2T_BIN" "${args[@]}" functional M2tStorefrontProductTest
    [[ $output == *'--worktree only once'* && ! -e $DOCKER_LOG ]]
  done
}

@test "Functional selects current nested content, rejecting unsafe or ambiguous tests" {
  m2t_select_worktree required functional M2tStorefrontProductTest
  m2t_select_worktree required functional "$target"
  old=$M2T_SUITE_DIGEST
  sed -i 's/24-MB01/wrong/' "src/$target"
  m2t_select_worktree required functional "$target"
  [[ $M2T_SUITE_DIGEST != "$old" ]]
  mv "src/$target" original
  ln -s "$PWD/original" "src/$target"
  run -64 "$M2T_BIN" functional "$target"
  rm "src/$target"
  for edit in 's/BagTest/OtherTest/' 's|/catalogsearch|//outside|' 's|/catalogsearch|/%2f|' \
    's/checkSku/openProduct/' 's/wrong/{{x}}/' 's/wrong/$x/' 's/click/actionGroup/' \
    's/MAJOR/{{x}}/' 's|<test |<test extends="Base" |' 's|</test>|<after/></test>|' \
    's|</tests>|<test name="OtherTest"/></tests>|' 's|<tests |<!DOCTYPE tests><tests |'; do
    sed "$edit" original >"src/$target"
    run -64 "$M2T_BIN" functional "$target"
  done
  [[ ! -e $DOCKER_LOG ]]
}

capture_guest() {
  M2T_TMP=$(mktemp -d)
  trap 'm2t_cli_exit "$?"' EXIT
  m2t_functional_execute() {
    M2T_API_OWNED=selected
    echo 'SENTINEL'
    if [[ $mode == interrupt ]]; then exit 130; fi
    if [[ $mode == primary ]]; then M2T_API_ERROR='Functional assertion failed: BagTest.'; exit 1; fi
    M2T_API_DETAIL='1 executed, 1 assertion'
  }
  m2t_api_dispose() {
    if [[ $mode == capture ]]; then rm "$M2T_OUTPUT_DIR/output.log"; fi
    if [[ $mode == cleanup || $mode == primary ]]; then return 73; fi
  }
  m2t_cmd_api functional "$target"
}

@test "Functional capture and cleanup withhold success and keep the primary exit and private output" {
  for pair in pass:0 capture:78 cleanup:73 primary:1 interrupt:130; do
    mode=${pair%:*}
    run "-${pair#*:}" --separate-stderr capture_guest
    [[ -z $output && $stderr != *SENTINEL* && ${#stderr} -lt 512 && $stderr == *"m2t logs functional-"* ]]
    case $mode in
      pass) [[ $stderr == *"passed | 1 executed, 1 assertion"* ]] ;;
      capture) [[ $stderr == *"capture incomplete"* && $stderr != *passed* ]] ;;
      cleanup) [[ $stderr == *"cleanup incomplete"* && $stderr != *passed* ]] ;;
      primary) [[ $stderr == *"assertion failed: BagTest."*"cleanup incomplete"* ]] ;;
      interrupt) [[ $stderr == *"interrupted"* ]] ;;
    esac
  done
}
