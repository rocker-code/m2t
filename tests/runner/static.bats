#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  export M2T_INVOCATION_TOKEN=00001111222233334444555566667777
  src=/app/src
  dir=$src/dev/tests/static
  base=$dir/testsuite/Magento/Test
  list=$base/_files/changed_files_m2t.added.txt
  phpcs=$src/vendor/squizlabs/php_codesniffer
  target="Preço A.php"
  mkdir -p "$src/vendor/bin" "$phpcs" "$base/_files" "$base/Php/_files/blacklist" "$dir/framework"
  touch "$phpcs/autoload.php" "$dir/framework/autoload.php" "$base/Php/LiveCodeTest.php"
  echo '# empty' >"$base/Php/_files/blacklist/strict_type.txt"
  echo '{"packages":[],"packages-dev":[{"name":"phpunit/phpunit"},{"name":"squizlabs/php_codesniffer"}]}' >"$src/composer.lock"
  echo "<phpunit><extensions><bootstrap class='Extension'/></extensions></phpunit>" >"$dir/phpunit.xml.dist"
  echo '<?php' >"$src/$target"
  hashes="$(sha256sum <"$dir/phpunit.xml.dist" | cut -d' ' -f1):$(sha256sum <"$src/$target" | cut -d' ' -f1)"
  cat >"$dir/framework/bootstrap.php" <<'PHP'
<?php
namespace PHPUnit\Runner {
    interface Hook {}
    class Version { static function id() { return getenv('LEGACY') ? '9.6.15' : '12.5.14'; } }
}
namespace PHPUnit\Runner\Extension { interface Extension {} }
namespace {
    define('BP', '/app/src');
    class Extension implements \PHPUnit\Runner\Extension\Extension {}
    class LegacyExtension implements \PHPUnit\Runner\Hook {}
}
namespace PHP_CodeSniffer { class Config {} }
namespace Magento\TestFramework\Utility {
    class AddedFiles {
        static function getAddedFilesList($path) {
            if (getenv('EMPTY_LIST')) return [];
            return [BP . '/' . trim(file_get_contents(glob("$path/_files/changed_files*.added.*")[0]))];
        }
    }
}
namespace Magento\Framework\App\Utility {
    class Files {
        static function init() { return new self; }
        function readLists($path) { return file($path, FILE_IGNORE_NEW_LINES); }
    }
}
PHP
  cat >"$src/vendor/bin/phpunit" <<'SH'
#!/usr/bin/env bash
set -eu
[[ $PWD == /app/src/dev/tests/static && $1 == -c && $2 == phpunit.xml.dist ]]
[[ $3 == --testsuite && $4 == 'Renamed suite' && $5 == --filter && $6 == '/^Magento\\Test\\Php\\LiveCodeTest::testStrictTypes$/' && $7 == --log-junit ]]
cat testsuite/Magento/Test/_files/changed_files_m2t.added.txt >"$BATS_TEST_TMPDIR/seen"
if [[ ${LEGACY:-} ]]; then
  [[ $# == 8 ]]
else
  [[ $# == 10 && $9 == --log-events-text ]]
  printf '%s\n' "${EVENT:-Extension Bootstrapped (Extension)}" >"${10}"
fi
echo report >"$8"
if [[ ${DRIFT:-} ]]; then echo changed >>'/app/src/Preço A.php'; fi
SH
  chmod +x "$src/vendor/bin/phpunit"
}

teardown() {
  rm -rf "$dir" "$phpcs"
  rm -f "$src/vendor/bin/phpunit" "$src/composer.lock" "$src/$target" /app/static-"$M2T_INVOCATION_TOKEN"*.{xml,events}
}

@test "native preflight binds one added file and only publishes the current invocation" {
  run -0 m2t-static 'Renamed suite' "$target" "$hashes"
  [ "$(cat "$BATS_TEST_TMPDIR/seen")" = "$target" ]
  run -0 m2t-static --report "$M2T_INVOCATION_TOKEN" 0
  [ "$output" = report ]
  run -78 m2t-static --report "$M2T_INVOCATION_TOKEN" 1
  run -78 m2t-static --report 00001111222233334444555566667778 0
}

@test "static rejects an incompatible class and a bootstrap warning despite a zero PHPUnit exit" {
  sed -i 's/Extension/stdClass/' "$dir/phpunit.xml.dist"
  digest=$(sha256sum <"$dir/phpunit.xml.dist" | cut -d' ' -f1)
  run -78 m2t-static 'Renamed suite' "$target" "$digest:${hashes#*:}"
  [ ! -f "$BATS_TEST_TMPDIR/seen" ]
  rm "$list"
  sed -i 's/stdClass/Extension/' "$dir/phpunit.xml.dist"
  run -78 env EVENT='Test Runner Triggered PHPUnit Warning (Bootstrapping of extension Extension failed)' \
    m2t-static 'Renamed suite' "$target" "$hashes"
  [ -f "$BATS_TEST_TMPDIR/seen" ]
  [ -s "/app/static-$M2T_INVOCATION_TOKEN.xml" ]
  run -78 m2t-static --report "$M2T_INVOCATION_TOKEN" 0
}

@test "PHPUnit 9 requires a hook and registers it without event options" {
  sed -i 's/bootstrap class=.Extension./extension class="LegacyExtension"/' "$dir/phpunit.xml.dist"
  digest=$(sha256sum <"$dir/phpunit.xml.dist" | cut -d' ' -f1)
  run -0 env LEGACY=1 m2t-static 'Renamed suite' "$target" "$digest:${hashes#*:}"
  [ "$(cat "$BATS_TEST_TMPDIR/seen")" = "$target" ]
}

@test "effective list rejects empty, excluded, competing or linked inputs before PHPUnit" {
  run -64 env EMPTY_LIST=1 m2t-static 'Renamed suite' "$target" "$hashes"
  run -64 m2t-static 'Renamed suite' "$target" "$hashes"
  rm "$list"
  echo "$src/$target" >"$base/Php/_files/blacklist/strict_type.txt"
  run -64 m2t-static 'Renamed suite' "$target" "$hashes"
  rm "$list"
  rmdir "$base/_files"
  ln -s "$BATS_TEST_TMPDIR" "$base/_files"
  run -78 m2t-static 'Renamed suite' "$target" "$hashes"
  [ ! -e "$BATS_TEST_TMPDIR/seen" ]
}

@test "missing PHPCS, missing extension, snapshot drift and post-test edit prevent success" {
  run -78 m2t-static 'Renamed suite' "$target" wrong
  rm "$phpcs/autoload.php"
  run -78 m2t-static 'Renamed suite' "$target" "$hashes"
  touch "$phpcs/autoload.php"
  sed -i 's/class Extension/class Missing/' "$dir/framework/bootstrap.php"
  run -78 m2t-static 'Renamed suite' "$target" "$hashes"
  [ ! -e "$BATS_TEST_TMPDIR/seen" ]
  rm "$list"
  sed -i 's/class Missing/class Extension/' "$dir/framework/bootstrap.php"
  run -78 env DRIFT=1 m2t-static 'Renamed suite' "$target" "$hashes"
  run -78 m2t-static --report "$M2T_INVOCATION_TOKEN" 0
}
