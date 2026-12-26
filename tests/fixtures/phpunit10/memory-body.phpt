--TEST--
Allocation in the PHPT subprocess
--SKIPIF--
<?php
if (getenv('PROFILE_SKIP_PHPT') === '1') {
    echo 'skip PHPT fixture';
}
?>
--FILE--
<?php
$buffer = str_repeat('x', 6 * 1024 * 1024);
file_put_contents('/tmp/profile-phpt', (string) getmypid());
echo strlen($buffer), "\n";
?>
--EXPECT--
6291456
