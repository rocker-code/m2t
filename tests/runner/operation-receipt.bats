#!/usr/bin/env bats

@test "durable terminal atomic writes bind status and refuse stale conflicts partial bytes symlinks and modes" {
  php -d zend.assertions=1 -d assert.exception=1 /dev/stdin "$BATS_TEST_TMPDIR" <<'PHP'
<?php
require '/m2t/bin/m2t-operation-receipt.php';
set_error_handler(static function (): never { throw new RuntimeException('checked IO failure'); });
$root = $argv[1] . '/state';
mkdir($root, 0700);
$directory = "$root/operations-v1";
$value = ['version'=>1, 'environment'=>str_repeat('1',64),
    'invocation'=>'run-20261125T000000Z-11111111', 'nonce'=>str_repeat('2',64),
    'runtime'=>str_repeat('3',64), 'image'=>'sha256:'.str_repeat('4',64), 'status'=>0];
$refused = static function (callable $action): void {
    try { $action(); } catch (RuntimeException|JsonException|TypeError) { return; }
    throw new LogicException('invalid terminal accepted');
};
M2tOperationReceipt::write($directory, $value);
assert(M2tOperationReceipt::read($directory) === $value);
assert((fileperms("$directory/terminal.json") & 0777) === 0600);
assert((fileperms($directory) & 0777) === 0700);
M2tOperationReceipt::write($directory, $value); // exact idempotence
$refused(fn()=>M2tOperationReceipt::write($directory, [...$value,'status'=>1]));
foreach ([true,'0',0.0,-1,256] as $status) {
    $refused(fn()=>M2tOperationReceipt::validate([...$value,'status'=>$status]));
}

foreach ([1,130,143,255] as $status) {
    $value['invocation'] = 'run-20261125T000000Z-'.sprintf('%08x',$status);
    $value['nonce'] = hash('sha256', (string)$status);
    $value['status'] = $status;
    M2tOperationReceipt::write($directory, $value);
    assert(M2tOperationReceipt::read($directory) === $value);
}
$saved = file_get_contents("$directory/terminal.json");
file_put_contents("$directory/terminal.json", '{"version":1,'); // interrupted/partial bytes
$refused(fn()=>M2tOperationReceipt::read($directory));
file_put_contents("$directory/terminal.json", $saved);
chmod("$directory/terminal.json",0644);
$refused(fn()=>M2tOperationReceipt::read($directory));
chmod("$directory/terminal.json",0600);
rename("$directory/terminal.json","$root/foreign");
symlink("$root/foreign","$directory/terminal.json");
$refused(fn()=>M2tOperationReceipt::read($directory));
$refused(fn()=>M2tOperationReceipt::write($directory, $value));
assert(file_get_contents("$root/foreign") === $saved);
unlink("$directory/terminal.json");
link("$root/foreign","$directory/terminal.json");
$refused(fn()=>M2tOperationReceipt::read($directory));
unlink("$directory/terminal.json");
symlink($directory,"$root/link");
$refused(fn()=>M2tOperationReceipt::write("$root/link", $value));
// A failed write must not create terminal success or modify another file.
chmod($root,0777);
$refused(fn()=>M2tOperationReceipt::write($directory, $value));
assert(!file_exists("$directory/terminal.json"));
chmod($root,0700);
assert(file_get_contents("$root/foreign") === $saved);
PHP
}

@test "runner EXIT and TERM preserve original status and never suppress terminal write failure" {
  sed -n '/^m2t_integration_result()/,/^}/p' /m2t/bin/m2t-run >"$BATS_TEST_TMPDIR/finalizer.sh"
  export M2T_ENVIRONMENT_DIGEST=1111111111111111111111111111111111111111111111111111111111111111
  export M2T_OPERATION_RUNTIME=3333333333333333333333333333333333333333333333333333333333333333
  export M2T_RUNNER_IMAGE_ID=sha256:4444444444444444444444444444444444444444444444444444444444444444
  export M2T_DB_OPERATION=2222222222222222222222222222222222222222222222222222222222222222
  export M2T_RUN_ID=run-20261125T000000Z-11111111
  local directory=/m2t/state/operations-v1
  # This suite owns only its service-free temporary test container.
  [ ! -e "$directory" ]
  for result in 0 19 143; do
    run bash -c '
      set -euo pipefail
      source "$1"
      m2t_stage_fail() { :; }
      SID_FILE=$2/sid; M2T_EX_CONFIG=78
      trap '\''m2t_integration_result "$?"'\'' EXIT
      trap '\''exit 143'\'' TERM
      if [[ $3 == 143 ]]; then kill -TERM $$; else exit "$3"; fi
    ' _ "$BATS_TEST_TMPDIR/finalizer.sh" "$BATS_TEST_TMPDIR" "$result"
    [ "$status" = "$result" ]
    php -r '$v=json_decode(file_get_contents($argv[1]),true,16,JSON_THROW_ON_ERROR);
      if($v["status"]!==(int)$argv[2]) exit(1);' "$directory/terminal.json" "$result"
    rm "$directory/terminal.json"
    rmdir "$directory"
  done
  # A symlinked destination is a real failed write, not a mocked success.
  ln -s "$BATS_TEST_TMPDIR" "$directory"
  for result in 0 19 143; do
    run bash -c '
      set -euo pipefail
      source "$1"
      m2t_stage_fail() { :; }
      SID_FILE=$2/sid; M2T_EX_CONFIG=78
      trap '\''m2t_integration_result "$?"'\'' EXIT
      exit "$3"
    ' _ "$BATS_TEST_TMPDIR/finalizer.sh" "$BATS_TEST_TMPDIR" "$result"
    if [[ $result == 0 ]]; then [ "$status" = 78 ]; else [ "$status" = "$result" ]; fi
    [[ $output == *'durable terminal receipt write failed'* ]]
    [ ! -e "$BATS_TEST_TMPDIR/terminal.json" ]
  done
  rm "$directory"
}
