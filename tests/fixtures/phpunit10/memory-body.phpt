--TEST--
Allocation in the PHPT subprocess
--FILE--
<?php
$buffer = str_repeat('x', 6 * 1024 * 1024);
file_put_contents('/tmp/profile-phpt', (string) getmypid());
echo strlen($buffer), "\n";
?>
--EXPECT--
6291456
