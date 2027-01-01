<?php
declare(strict_types=1);

use Magento\Framework\App\Utility\Files;
use Magento\TestFramework\Utility\AddedFiles;

function requireInput(bool $valid, int $status = 78): void
{
    if (!$valid) {
        throw new RuntimeException('Unverified static selection or missing locked development tool.', $status);
    }
}

function digest(string $path): string
{
    requireInput(realpath($path) === $path && is_file($path) && is_readable($path));
    return hash_file('sha256', $path);
}

try {
    [, $action, $target, $expected] = $argv;
    $root = '/app/src';
    $static = "$root/dev/tests/static";
    $base = "$static/testsuite/Magento/Test";
    $source = "$root/$target";
    $xml = "$static/phpunit.xml.dist";
    $bootstrap = "$static/framework/bootstrap.php";
    $blacklist = "$base/Php/_files/blacklist/strict_type.txt";
    $list = "$base/_files/changed_files_m2t.added.txt";
    $pattern = "$base/_files/changed_files*.added.*";
    requireInput(getcwd() === $static && realpath(dirname($list)) === dirname($list));
    requireInput(digest($xml) . ':' . digest($source) === $expected);
    $inputs = [$bootstrap, "$static/framework/autoload.php", "$base/Php/LiveCodeTest.php", $blacklist];
    $hashes = array_map('digest', $inputs);
    requireInput(is_readable("$root/vendor/squizlabs/php_codesniffer/autoload.php"));
    $lock = json_decode(file_get_contents("$root/composer.lock"), true, flags: JSON_THROW_ON_ERROR);
    $packages = array_column(array_merge($lock['packages'], $lock['packages-dev']), 'name');
    foreach (['phpunit/phpunit', 'squizlabs/php_codesniffer'] as $package) {
        requireInput(in_array($package, $packages, true));
    }
    if ($action === 'prepare') {
        requireInput(glob($pattern) === [], 64);
        $stream = fopen($list, 'xb');
        requireInput(fwrite($stream, "$target\n") === strlen($target) + 1 && fclose($stream));
    }
    requireInput(glob($pattern) === [$list] && digest($list) === hash('sha256', "$target\n"), 64);
    // Keep bootstrap globals separate from the selection and output digest.
    ob_start();
    (static function (string $path): void { require $path; })($bootstrap);
    requireInput(BP === $root && class_exists(\PHP_CodeSniffer\Config::class));
    $config = simplexml_load_file($xml, options: LIBXML_NONET);
    foreach ($config->xpath('/phpunit/extensions/*') as $extension) {
        requireInput(class_exists((string)$extension['class']));
    }
    $added = AddedFiles::getAddedFilesList($base);
    requireInput($added === [$source] && pathinfo($source, PATHINFO_EXTENSION) === 'php', 64);
    $excluded = Files::init()->readLists($blacklist);
    requireInput(!in_array($source, $excluded, true), 64);
    ob_end_clean();
    echo hash('sha256', implode(':', $hashes));
} catch (Throwable $error) {
    fwrite(STDERR, "Static input check failed: " . $error->getMessage() . "\n");
    exit($error instanceof RuntimeException && $error->getCode() === 64 ? 64 : 78);
}
