#!/usr/bin/env bash
# Owned, disposable MariaDB-only proof. Never points at an existing Magento sandbox.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp/opencode}/m2t-db-sql-live.XXXXXX")
ids=()
cleanup() {
  local id name failed=0
  for id in "${ids[@]}"; do
    name=$(docker inspect -f '{{index .Config.Labels "m2t.fixture"}}' "$id" 2>/dev/null) ||
      { echo "fixture identity unavailable; retaining $id" >&2; failed=1; continue; }
    [[ $name == "$tmp" ]] ||
      { echo "fixture ownership mismatch; retaining $id" >&2; failed=1; continue; }
    docker rm -f -v "$id" >/dev/null ||
      { echo "fixture cleanup failed for $id" >&2; failed=1; }
  done
  if ((failed)); then echo "fixture state retained at $tmp" >&2; return 1; fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
export XDG_STATE_HOME="$tmp/state"
mkdir -p "$tmp/home" "$tmp/bin"
export HOME="$tmp/home"
for n in 1 2; do
  wt="$tmp/worktree-$n"
  mkdir -p "$wt/src/dev/tests/integration"
  printf '{}\n' >"$wt/src/composer.json"
  instance=$(printf '%s\n' "$wt" | bash -c '
    source "$1/skills/m2t-integration-tests/scripts/lib/worktree.sh"
    m2t_instance_name "$(cat)"
  ' _ "$root")
  id=$(docker run -d --network none --tmpfs /var/lib/mysql:size=512m \
    --label "m2t.fixture=$tmp" --label "m2t.instance=$instance" \
    --label "m2t.worktree=$wt" --label "com.docker.compose.project=$instance" \
    --label com.docker.compose.service=db \
    --health-cmd='healthcheck.sh --connect --innodb_initialized' --health-interval=2s \
    -e MARIADB_ROOT_PASSWORD=fixture-root mariadb:11.4)
  ids+=("$id")
  for _ in $(seq 1 90); do
    [[ $(docker inspect -f '{{.State.Health.Status}}' "$id") == healthy ]] && break
    sleep 1
  done
  [[ $(docker inspect -f '{{.State.Health.Status}}' "$id") == healthy ]]
  docker exec -e MYSQL_PWD=fixture-root "$id" mariadb -uroot -e "
    CREATE DATABASE magento_integration_tests;
    CREATE DATABASE forbidden_fixture;
    CREATE USER 'magento'@'%' IDENTIFIED BY 'magento';
    GRANT ALL ON magento_integration_tests.* TO 'magento'@'%';
    CREATE TABLE forbidden_fixture.probe (value INT);
    INSERT INTO forbidden_fixture.probe VALUES (99);
    CREATE TABLE magento_integration_tests.probe (value INT);
    INSERT INTO magento_integration_tests.probe VALUES ($n);
  " >/dev/null
  printf '%s\n' "$wt" >"$tmp/wt-$n"
  printf '%s\n' "$id" >"$tmp/id-$n"
done
cli="$root/bin/m2t"
wt1=$(cat "$tmp/wt-1")
wt2=$(cat "$tmp/wt-2")
[[ $("$cli" --worktree "$wt1" db:sql 'SELECT value FROM probe' 2>"$tmp/err") == *'>1<'* ]]
[[ $("$cli" --worktree "$wt2" db:sql 'SELECT value FROM probe' 2>"$tmp/err") == *'>2<'* ]]
printf "SELECT NULL AS n, 'NULL' AS text, 'á<&' AS utf8;\nSELECT 'second' AS result;\n" |
  "$cli" --worktree "$wt1" db:sql >"$tmp/out" 2>"$tmp/err"
grep -q '<field name="n" xsi:nil="true"' "$tmp/out"
grep -q 'á&lt;&amp;' "$tmp/out"
grep -q 'second' "$tmp/out"
"$cli" --worktree "$wt1" db:sql \
  "SELECT CONCAT('a', CHAR(9), 'b', CHAR(10), 'c') AS control_values" \
  >"$tmp/out" 2>"$tmp/err"
python3 - "$tmp/out" <<'PY'
import sys
import xml.etree.ElementTree as ET
field = ET.parse(sys.argv[1]).find("./row/field")
assert field is not None and field.text == "a\tb\nc", repr(field.text if field is not None else None)
PY
"$cli" --worktree "$wt1" db:sql \
  'CREATE TABLE added_by_cli (value VARCHAR(255)); INSERT INTO added_by_cli VALUES ("O'\''Reilly<&"); SELECT value FROM added_by_cli' \
  >"$tmp/out" 2>"$tmp/err"
grep -q 'O.Reilly&lt;&amp;' "$tmp/out"
if "$cli" --worktree "$wt1" db:sql \
  'UPDATE probe SET value=3; SELECT value FROM probe; NOT_SQL sentinel-secret;' \
  >"$tmp/out" 2>"$tmp/err"; then exit 1; fi
grep -q '>3<' "$tmp/out"
if grep -q sentinel-secret "$tmp/err"; then
  echo 'sentinel echoed in stderr' >&2; exit 1
fi
if grep -R -q sentinel-secret "$XDG_STATE_HOME" 2>/dev/null; then
  echo 'sentinel retained in M2T state' >&2; exit 1
fi
grep -q 'prior DML/DDL effects may persist' "$tmp/err"
for sql in 'UPDATE forbidden_fixture.probe SET value=0' \
  'CREATE TABLE forbidden_fixture.exploit (value INT)' \
  'USE forbidden_fixture; UPDATE probe SET value=0' \
  'USE forbidden_fixture; CREATE TABLE exploit (value INT)'; do
  if "$cli" --worktree "$wt1" db:sql "$sql" >"$tmp/out" 2>"$tmp/err"; then exit 1; fi
done
id1=$(cat "$tmp/id-1")
[[ $(docker exec -e MYSQL_PWD=fixture-root "$id1" mariadb -uroot -N -e 'SELECT value FROM forbidden_fixture.probe') == 99 ]]
[[ $(docker exec -e MYSQL_PWD=fixture-root "$id1" mariadb -uroot -N -e "SHOW TABLES FROM forbidden_fixture LIKE 'exploit'") == '' ]]
# These commands would run inside this disposable DB container if the SQL client
# interpreted input as local commands. They must fail without either side effect.
if "$cli" --worktree "$wt1" db:sql $'\\! touch /tmp/m2t-client-command-sentinel\n' \
  >"$tmp/out" 2>"$tmp/err"; then exit 1; fi
if docker exec "$id1" test -e /tmp/m2t-client-command-sentinel; then
  echo 'client command created sentinel' >&2; exit 1
fi
docker exec -i "$id1" sh -c 'cat > /tmp/m2t-client-source.sql' \
  <<<'CREATE TABLE magento_integration_tests.sourced_by_client (value INT);'
if printf '\\. /tmp/m2t-client-source.sql\n' | "$cli" --worktree "$wt1" db:sql \
  >"$tmp/out" 2>"$tmp/err"; then exit 1; fi
[[ $(docker exec -e MYSQL_PWD=fixture-root "$id1" mariadb -uroot -N -e \
  "SHOW TABLES FROM magento_integration_tests LIKE 'sourced_by_client'") == '' ]]
# MariaDB 11.4 retains client delimiter and character-set commands in binary
# mode. Confirm that both still work in the documented multiline stdin flow.
printf 'DELIMITER $$\nSELECT "delimited" AS value$$\nDELIMITER ;\n\\C utf8mb4\nSELECT "á" AS value;\n' |
  "$cli" --worktree "$wt1" db:sql >"$tmp/out" 2>"$tmp/err"
grep -q '>delimited<' "$tmp/out"
grep -q '>á<' "$tmp/out"
docker exec -e MYSQL_PWD=fixture-root "$id1" mariadb -uroot -e \
  "GRANT ALL ON forbidden_fixture.* TO 'magento'@'%'" >/dev/null
if "$cli" --worktree "$wt1" db:sql 'SELECT 1' >"$tmp/out" 2>"$tmp/err"; then exit 1; fi
grep -q 'unexpected effective grants' "$tmp/err"
echo 'owned MariaDB fixture SQL routing/privileges/output: PASS'
