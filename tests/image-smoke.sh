#!/usr/bin/env bash
# Smoke test for the runner image (tasks.md 2.1): required PHP extensions, tools, user, limits.
set -euo pipefail
image=${1:-m2t-runner:dev}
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
docker run --rm "$image" bash -c '
  set -e
  php -r "exit(PHP_MAJOR_VERSION === 8 && PHP_MINOR_VERSION === 4 ? 0 : 1);" || { echo "PHP is not 8.4" >&2; exit 1; }
  [ "$(php -r "echo ini_get(\"memory_limit\");")" = 4G ] || { echo "memory_limit is not 4G" >&2; exit 1; }
  composer --version 2>/dev/null | grep -q "Composer version 2" || { echo "Composer 2 missing" >&2; exit 1; }
  command -v mariadb rsync tini ssh >/dev/null || { echo "mariadb client, rsync, tini or SSH client missing" >&2; exit 1; }
  [ "$(id -u)" != 0 ] || { echo "runner runs as root" >&2; exit 1; }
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
