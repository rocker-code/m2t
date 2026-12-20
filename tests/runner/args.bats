#!/usr/bin/env bats
# tasks.md 7.4: test path and option arguments, configuration selection.

bats_require_minimum_version 1.5.0

setup() {
  source /m2t/bin/m2t-lib.sh
  src=$BATS_TEST_TMPDIR/src
  itest=$src/dev/tests/integration
  mkdir -p "$itest" "$src/app/code/Rancho/Club/Test/Integration" \
    "$src/app/code/Rancho/Artist/Test/Integration" "$src/app/code/Rancho/Bottle/Test/Integration"
  touch "$src/app/code/Rancho/Club/Test/Integration/FavoriteFlowTest.php"
}

@test "a module test directory and a --filter option" {
  m2t_expand_test_args "$src" app/code/Rancho/Club/Test/Integration --filter FavoriteFlowTest
  [ "${#M2T_PHPUNIT_ARGS[@]}" -eq 3 ]
  [ "${M2T_PHPUNIT_ARGS[0]}" = "$src/app/code/Rancho/Club/Test/Integration" ]
  [ "${M2T_PHPUNIT_ARGS[1]}" = --filter ]
  [ "${M2T_PHPUNIT_ARGS[2]}" = FavoriteFlowTest ]
}

@test "a glob expands to every match in sorted order" {
  m2t_expand_test_args "$src" 'app/code/Rancho/*/Test/Integration'
  [ "${M2T_PHPUNIT_ARGS[*]}" = "$src/app/code/Rancho/Artist/Test/Integration $src/app/code/Rancho/Bottle/Test/Integration $src/app/code/Rancho/Club/Test/Integration" ]
}

@test "a file path" {
  m2t_expand_test_args "$src" app/code/Rancho/Club/Test/Integration/FavoriteFlowTest.php
  [ "${M2T_PHPUNIT_ARGS[0]}" = "$src/app/code/Rancho/Club/Test/Integration/FavoriteFlowTest.php" ]
}

@test "options pass through unchanged, including --opt=value and option values" {
  m2t_expand_test_args "$src" --stop-on-failure --group=slow --exclude-group db -d memory_limit=-1 app/code/Rancho/Club/Test/Integration
  [ "${M2T_PHPUNIT_ARGS[*]}" = "--stop-on-failure --group=slow --exclude-group db -d memory_limit=-1 $src/app/code/Rancho/Club/Test/Integration" ]
}

@test "a path with no match exits 64" {
  run --separate-stderr m2t_expand_test_args "$src" app/code/Rancho/Missing/Test/Integration
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"no test path matches 'app/code/Rancho/Missing/Test/Integration'"* ]]
}

@test "a glob with no match exits 64" {
  run --separate-stderr m2t_expand_test_args "$src" 'app/code/Nope/*/Test'
  [ "$status" -eq 64 ]
}

@test "an absolute path outside src/ exits 64" {
  run --separate-stderr m2t_expand_test_args "$src" /etc
  [ "$status" -eq 64 ]
}

@test "default configuration uses only the project derivative" {
  touch "$itest/phpunit.xml.dist" "$itest/phpunit-rancho.xml.dist"
  run -64 m2t_select_config "$itest"
  touch "$itest/phpunit-m2t.xml.dist"
  [ "$(m2t_select_config "$itest")" = phpunit-m2t.xml.dist ]
}

@test "selection and configuration cannot escape through links or traversal" {
  ln -s /etc/passwd "$itest/unsafe.xml"
  run -64 m2t_select_config "$itest" unsafe.xml
  run -64 m2t_expand_test_args "$src" dev/tests/integration/unsafe.xml
  run -64 m2t_expand_test_args "$src" '../src/app/code'
  run -64 m2t_expand_test_args "$src" app/code -c other.xml
}

@test "--config selects the named configuration" {
  touch "$itest/phpunit.xml.dist" "$itest/phpunit-rancho.xml.dist"
  [ "$(m2t_select_config "$itest" phpunit.xml.dist)" = phpunit.xml.dist ]
}

@test "a missing --config exits 64" {
  run --separate-stderr m2t_select_config "$itest" nope.xml
  [ "$status" -eq 64 ]
}

@test "no configuration at all exits 64" {
  run --separate-stderr m2t_select_config "$itest"
  [ "$status" -eq 64 ]
}
