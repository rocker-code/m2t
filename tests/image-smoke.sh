#!/usr/bin/env bash
# Smoke test for the runner image (tasks.md 2.1): required PHP extensions, tools, user, limits.
set -euo pipefail
image=${1:-m2t-runner:dev}
minor=${2:-8.4}
[[ $minor =~ ^8\.[345]$ ]]
[[ $(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image") == linux/amd64 ]]
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
required=(bcmath ctype curl dom fileinfo ftp gd iconv intl mbstring openssl pcntl pdo_mysql
  simplexml soap sockets sodium xsl zip xmlwriter redis)
modules=$(docker run --rm "$image" php -m | tr '[:upper:]' '[:lower:]')
status=0
for ext in "${required[@]}"; do
  if ! grep -qx "$ext" <<<"$modules"; then
    echo "missing PHP extension: $ext" >&2
    status=1
  fi
done
docker run --rm -e EXPECTED_MINOR="$minor" "$image" bash -c '
  set -e
  [[ $(php -r "echo PHP_MAJOR_VERSION, \".\", PHP_MINOR_VERSION;") == "$EXPECTED_MINOR" ]] || { echo "PHP is not $EXPECTED_MINOR" >&2; exit 1; }
  [ "$(php -r "echo ini_get(\"memory_limit\");")" = 4G ] || { echo "memory_limit is not 4G" >&2; exit 1; }
  composer --version 2>/dev/null | grep -q "^Composer version 2\.10\." || { echo "Composer 2.10 missing" >&2; exit 1; }
  test ! -e /app/src/vendor/bin/phpunit
  test -x /m2t/bin/m2t-static
  test -x /m2t/bin/m2t-rest-probe
  test -x /m2t/bin/m2t-functional
  test -s /m2t/bin/M2tStorefrontProductTest.xml
  for file in /m2t/bin/m2t-functional*.php; do php -l "$file"; done
  php -l /m2t/bin/m2t-rest.php
  php -l /m2t/bin/m2t-soap.php
  php -l /m2t/bin/m2t-static-input.php
  for tool in bash mariadb mariadb-dump rsync tar tini ps pgrep git ssh unzip curl; do
    command -v "$tool" >/dev/null || { echo "missing tool: $tool" >&2; exit 1; }
  done
  [ "$(id -u)" != 0 ] || { echo "runner runs as root" >&2; exit 1; }
  packages=$(dpkg-query -W -f="\${Package}\n")
  if grep -E "(-dev|^gcc(-[0-9]+)?|^g\+\+(-[0-9]+)?|^make|^autoconf)$" <<<"$packages"; then
    echo "build packages present" >&2
    exit 1
  fi
  for tool in install-php-extensions phpize php-config cc c++ make phpunit; do
    if command -v "$tool"; then echo "build tool present: $tool" >&2; exit 1; fi
  done
  test -z "$(find /usr -name "*.h" -print -quit)"
  for notice in /m2t/LICENSE /m2t/NOTICE /usr/share/doc/git/copyright \
    /usr/local/share/doc/php/{LICENSE,Zend/LICENSE,redis/LICENSE,redis/liblzf/LICENSE}; do
    test -s "$notice" || { echo "missing notice: $notice" >&2; exit 1; }
  done
' || status=1
docker run --rm "$image" php -r '
  Phar::loadPhar("/usr/local/bin/composer", "composer.phar");
  $zip = new ZipArchive();
  exit(getenv("PHP_INI_DIR") === "/usr/local/etc/php"
    && file_get_contents("phar://composer.phar/LICENSE")
    && phpversion("redis") === "6.4.0"
    && openssl_x509_read("file:///etc/ssl/certs/ca-certificates.crt")
    && imagepng(imagecreatetruecolor(1, 1), "/tmp/test.png")
    && Normalizer::normalize("e\u{301}") === "é"
    && (string) simplexml_load_string("<test>ok</test>") === "ok"
    && in_array("mysql", PDO::getAvailableDrivers(), true)
    && $zip->open("/tmp/test.zip", ZipArchive::CREATE) === true
    && $zip->addFromString("test", "ok") && $zip->close() ? 0 : 1);
' || status=1
docker run --rm -e M2T_OPCACHE_CLI=0 "$image" php -r '
  exit(extension_loaded("Zend OPcache") && ini_get("opcache.enable_cli") === "0" ? 0 : 1);
' || status=1
docker run --rm "$image" php -r '
  $status = opcache_get_status(false);
  exit(($status["opcache_enabled"] ?? false)
    && ini_get("opcache.validate_timestamps") === "1"
    && ini_get("opcache.revalidate_freq") === "0"
    && ini_get("opcache.file_update_protection") === "2"
    && ini_get("opcache.save_comments") === "1"
    && ini_get("opcache.jit_buffer_size") === "0" ? 0 : 1);
' || status=1
docker run --rm \
  -v "$root/tests/runner/opcache-config.php:/m2t/opcache-config.php:ro" \
  "$image" php /m2t/opcache-config.php || status=1
docker run --rm "$image" bash -c '
  for payload in m2t-live-progress m2t-php-memory; do
    test -r "/m2t/lib/$payload.php" && php -l "/m2t/lib/$payload.php" || exit 1
  done
' || status=1
[[ $status -eq 0 ]] && echo "runner image smoke test passed"
exit "$status"
