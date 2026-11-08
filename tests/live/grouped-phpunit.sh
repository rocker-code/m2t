#!/usr/bin/env bash
# Controlled actual PHPUnit boundary; no Magento source, credentials or services.
set -euo pipefail
image=${1:?usage: grouped-phpunit.sh image private-evidence-dir}
out=${2:?private evidence directory}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
mkdir -p "$out"
chmod 700 "$out"
docker run --rm --user 0 -e "HOST_UID=$(id -u)" -e "HOST_GID=$(id -g)" \
  -v "$root:/code:ro" -v "$out:/batch" "$image" bash -euo pipefail -c '
  trap '\''chown -R "$HOST_UID:$HOST_GID" /batch'\'' EXIT
  umask 077
  mkdir -p /app/src/grouped
  cp /code/tests/fixtures/phpunit10/* /app/src/grouped/
  cd /app/src/grouped
  composer install --no-interaction --no-progress >/batch/composer.stdout 2>/batch/composer.stderr
  php --version >/batch/php-version.txt
  vendor/bin/phpunit --version >/batch/phpunit-version.txt
  sha256sum composer.lock >/batch/composer-lock.sha256
  filter="testPass$|testDataSet|testInheritedSkip"
  run() {
    local name=$1 expected=$2 result=0
    shift 2
    php -d auto_prepend_file=/m2t/lib/m2t-live-progress.php vendor/bin/phpunit \
      --no-configuration --log-junit "/batch/$name.xml" "$@" \
      >"/batch/$name.stdout" 2>"/batch/$name.stderr" || result=$?
    printf "%s\t%s\n" "$name" "$result" >>/batch/exits.tsv
    [[ $result == "$expected" ]]
    php /m2t/bin/m2t-batch-report.php analyze <"/batch/$name.xml" >"/batch/$name.json"
  }
  run manual 0 BatchPassTest.php LiveProgressTest.php BatchSkipTest.php --filter "$filter"
  run first 0 BatchPassTest.php LiveProgressTest.php --filter "$filter"
  run second 0 BatchSkipTest.php --filter "$filter"
  run failure 1 LiveProgressTest.php --filter testFailed
  run filtered 0 BatchPassTest.php BatchSkipTest.php --filter testPass
  mkdir -p /batch/attempts/1/groups/first /batch/attempts/1/groups/second
  cp /batch/first.xml /batch/attempts/1/groups/first/junit.xml
  cp /batch/second.xml /batch/attempts/1/groups/second/junit.xml
  php /m2t/bin/m2t-batch-report.php aggregate \
    attempts/1/groups/first/junit.xml attempts/1/groups/second/junit.xml >/batch/aggregate.xml
  php /m2t/bin/m2t-batch-report.php analyze </batch/aggregate.xml >/batch/aggregate.json
  mkdir -p /batch/attempts/1/groups/failure
  cp /batch/failure.xml /batch/attempts/1/groups/failure/junit.xml
  php /m2t/bin/m2t-batch-report.php aggregate \
    attempts/1/groups/first/junit.xml attempts/1/groups/failure/junit.xml >/batch/aggregate-failure.xml
  grep -q "fixture diff message" /batch/aggregate-failure.xml
  php -r '\''
    $manual=json_decode(file_get_contents("/batch/manual.json"),true,512,JSON_THROW_ON_ERROR);
    $aggregate=json_decode(file_get_contents("/batch/aggregate.json"),true,512,JSON_THROW_ON_ERROR);
    if ($manual!==$aggregate || $manual["counts"]["tests"]!==3
      || $manual["counts"]["assertions"]!==2 || $manual["counts"]["skipped"]!==1) exit(1);
    $ids=function($path) {
      $x=new DOMDocument(); $x->load($path,LIBXML_NONET); $p=new DOMXPath($x); $r=[];
      foreach ($p->query("//testcase") as $c) $r[]=$c->getAttribute("class")."::".$c->getAttribute("name");
      sort($r); return $r;
    };
    if ($ids("/batch/manual.xml")!==$ids("/batch/aggregate.xml")) exit(1);
    $filtered=json_decode(file_get_contents("/batch/filtered.json"),true,512,JSON_THROW_ON_ERROR);
    if ($filtered["reported"]!==["grouped/BatchPassTest.php"]) exit(1);
    $failed=json_decode(file_get_contents("/batch/failure.json"),true,512,JSON_THROW_ON_ERROR);
    if ($failed["counts"]["failures"]!==1) exit(1);
  '\''
  grep -q "named data set" /batch/aggregate.xml
  grep -q "Test Started" /batch/first.stderr
  grep -q "PHPUnit 10" /batch/manual.stdout
  printf "PASS: real PHPUnit case identities/counts/assertions/skips/filter/failure and live streams\n"
  '
