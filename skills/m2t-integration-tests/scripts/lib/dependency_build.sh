#!/usr/bin/env bash
# Ephemeral v2 builder. /project is a sanitized immutable copy, never host source.
set -euo pipefail
source /m2t/bin/m2t-lib.sh
directory=${M2T_EXEC_COMPOSER_DIR:-}
rsync -a --no-owner --no-group /project/ /build/
cd "/build${directory:+/$directory}"
m2t_check_platform "$PWD" "${directory:+$directory/}composer.lock"
composer install --no-interaction --no-progress \
  || m2t_die "$M2T_EX_VENDOR" 'dependency install failed'
[[ -d vendor ]] || m2t_die "$M2T_EX_VENDOR" 'dependency install produced no vendor'
# Check every followed entry, including links nested inside linked packages.
# A failed/cyclic traversal is an error, not an empty successful inventory.
find -L vendor -print0 >/build/.vendor-inventory
while IFS= read -r -d '' path; do
  target=$(realpath -e -- "$path") || exit "$M2T_EX_VENDOR"
  [[ $target == /build/* ]] || m2t_die "$M2T_EX_VENDOR" 'vendor contains an escaping link'
done </build/.vendor-inventory
rsync -aL --no-owner --no-group --omit-dir-times vendor/ /m2t/vendor-out/
chmod -R a+rX /m2t/vendor-out
# The host coordinator alone publishes v2 completion after input rechecks.
