<?php
declare(strict_types=1);

use Magento\Framework\App\Utility\Files;
use Magento\TestFramework\Utility\AddedFiles;

final class StaticInputException extends RuntimeException
{
    public function __construct(int $status)
    {
        parent::__construct('Unverified static selection or missing locked development tool.', $status);
    }
}

function requireInput(bool $valid, int $status = 78): void
{
    if (!$valid) {
        throw new StaticInputException($status);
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
    (static function (string $path): void { require_once $path; })($bootstrap);
    requireInput(BP === $root && class_exists(\PHP_CodeSniffer\Config::class));
    $config = simplexml_load_file($xml, options: LIBXML_NONET);
    // PHPUnit 9 registers hooks directly. Later runners can downgrade a
    // failed bootstrap to a warning, even when the test itself passes.
    $legacy = str_starts_with(\PHPUnit\Runner\Version::id(), '9.');
    $interface = $legacy ? \PHPUnit\Runner\Hook::class : \PHPUnit\Runner\Extension\Extension::class;
    $expectedEvents = [];
    foreach ($config->xpath('/phpunit/extensions/*') as $extension) {
        $class = (string)$extension['class'];
        requireInput($extension->getName() === ($legacy ? 'extension' : 'bootstrap'));
        $type = new ReflectionClass($class);
        requireInput($type->isInstantiable() && $type->implementsInterface($interface));
        if (!$legacy) {
            $expectedEvents[] = "Extension Bootstrapped ($class)";
        }
    }
    if ($expectedEvents && $action === 'verify') {
        $events = $argv[4];
        requireInput(is_file($events) && !is_link($events) && filesize($events) <= 2097152);
        $loaded = [];
        foreach (file($events, FILE_IGNORE_NEW_LINES) as $line) {
            if (str_starts_with($line, 'Extension Bootstrapped (')) {
                $loaded[] = $line;
            }
        }
        sort($loaded);
        sort($expectedEvents);
        requireInput($loaded === $expectedEvents);
    }
    $added = AddedFiles::getAddedFilesList($base);
    requireInput($added === [$source] && pathinfo($source, PATHINFO_EXTENSION) === 'php', 64);
    $excluded = Files::init()->readLists($blacklist);
    requireInput(!in_array($source, $excluded, true), 64);
    ob_end_clean();
    echo ($expectedEvents ? 'events:' : 'direct:') . hash('sha256', implode(':', $hashes));
} catch (Throwable $error) {
    fwrite(STDERR, "Static input check failed: " . $error->getMessage() . "\n");
    exit($error instanceof RuntimeException && $error->getCode() === 64 ? 64 : 78);
}
