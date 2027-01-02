<?php
declare(strict_types=1);

use Magento\FunctionalTestingFramework\Config\MftfApplicationConfig;
use Magento\FunctionalTestingFramework\Util\ModuleResolver;
use Symfony\Component\Yaml\Yaml;

function check(bool $ok): void
{
    if (!$ok) {
        throw new RuntimeException('Invalid Functional generation or evidence at ' . debug_backtrace(0, 1)[0]['line']);
    }
}

function fresh(string $path, int $since): string
{
    $info = lstat($path);
    check(is_file($path) && !is_link($path) && $info['nlink'] === 1 && $info['uid'] === posix_geteuid()
        && $info['mtime'] >= $since && $info['size'] > 0 && $info['size'] <= 2097152);
    return file_get_contents($path);
}

function verifyCase(string $name, string $xml, string $case): array
{
    $test = simplexml_load_string($xml, options: LIBXML_NONET)->test;
    check((string)$test['name'] === $name);
    $args = [(string)$test->amOnPage['url'], (string)$test->click['selector'],
        (string)$test->see['userInput'], (string)$test->see['selector']];
    // Ignore comments and whitespace, never literals. MFTF's only permitted
    // lifecycle hooks set the success flag and unlink this Cest on success.
    $body = '';
    foreach (token_get_all($case, TOKEN_PARSE) as $token) {
        if (!is_array($token)) {
            $body .= $token;
        } elseif (!in_array($token[0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT, T_OPEN_TAG], true)) {
            $body .= $token[1];
        }
    }
    check(preg_match('/^namespaceMagento\\\\AcceptanceTest\\\\_default\\\\Backend;(?:use[A-Za-z0-9_\\\\]+;)+/', $body, $prefix) === 1);
    $expected = 'class'.$name.'Cest{private$isSuccess=false;'
        .'publicfunction_after(AcceptanceTester$I){if($this->isSuccess){unlink(__FILE__);}}'
        .'publicfunction'.$name.'(AcceptanceTester$I){'
        .'$I->amOnPage("'.$args[0].'");$I->click("'.$args[1].'");$I->see("'.$args[2].'","'.$args[3].'");}'
        .'publicfunction_passed(AcceptanceTester$I){$this->isSuccess=true;}}';
    check(substr($body, strlen($prefix[0])) === $expected);
    return $args;
}

function configure(): void
{
    $root = 'dev/tests/acceptance/';
    $path = $root.'tests/functional.suite.yml';
    $suite = Yaml::parseFile($path);
    $module = '\\Magento\\FunctionalTestingFramework\\Module\\MagentoWebDriver';
    check(in_array($module, $suite['modules']['enabled'], true));
    $driver = &$suite['modules']['config'][$module];
    $driver['path'] = '';
    $driver['host'] = '127.0.0.1';
    $driver['port'] = 9515;
    $driver['protocol'] = 'http';
    $driver['browser'] = 'chrome';
    // The guest subset uses server-rendered links. Bound the module's
    // additional jQuery wait on script-free pages independently of transport.
    $driver['pageload_timeout'] = 8;
    $driver['url'] = 'http://m2t.test:8080/';
    $driver['capabilities'] = ['goog:chromeOptions' => json_decode(file_get_contents('/m2t/bin/m2t-functional.json'), true, flags: JSON_THROW_ON_ERROR)];
    file_put_contents($path, Yaml::dump($suite, 12));
    $path = $root.'codeception.yml';
    $config = Yaml::parseFile($path);
    $config['extensions']['enabled'][] = 'M2tObservation';
    file_put_contents($path, Yaml::dump($config, 12));
    copy('/m2t/bin/m2t-functional-events.php', 'app/etc/NonComposerComponentRegistration.php');
}

if ($argv[1] === 'routes') {
    require_once 'app/bootstrap.php';
    $objects = Magento\Framework\App\Bootstrap::create(BP, $_SERVER)->getObjectManager();
    $deployment = $objects->get(Magento\Framework\App\DeploymentConfig::class);
    $resolver = $objects->get(Magento\Backend\App\Area\FrontNameResolver::class);
    echo json_encode([$deployment->get('backend/frontName'), $resolver->getFrontName()], JSON_THROW_ON_ERROR);
} elseif ($argv[1] === 'status') {
    $data = stream_get_contents(STDIN, 65537);
    exit(strlen($data) <= 65536 && (json_decode($data, true)['value']['ready'] ?? null) === true ? 0 : 69);
} elseif ($argv[1] === 'ready') {
    require_once '/tmp/m2t-functional/vendor/autoload.php';
    $options = json_decode(file_get_contents('/m2t/bin/m2t-functional.json'), true, flags: JSON_THROW_ON_ERROR);
    $driver = Facebook\WebDriver\Remote\RemoteWebDriver::create('http://127.0.0.1:9515',
        ['browserName'=>'chrome', 'goog:chromeOptions'=>$options], 3000, 25000);
    try {
        $driver->get('http://m2t.test:8080/');
        check($driver->getCurrentURL() === 'http://m2t.test:8080/'
            && $driver->findElement(Facebook\WebDriver\WebDriverBy::cssSelector('.page-wrapper'))->isDisplayed()
            && str_contains($driver->executeScript('return navigator.userAgent'), 'HeadlessChrome'));
    } finally {
        $driver->quit();
    }
} elseif ($argv[1] === 'verify') {
    require_once 'vendor/autoload.php';
    $name = $argv[2];
    $module = getcwd().'/app/code/M2t/Selected/Test/Mftf';
    MftfApplicationConfig::create(true, MftfApplicationConfig::GENERATION_PHASE);
    $modules = ModuleResolver::getInstance()->getModulesPath();
    check(count($modules) === 1 && realpath(reset($modules)) === $module);
    $generated = 'dev/tests/acceptance/tests/functional/Magento/_generated';
    $path = "$generated/default/{$name}Cest.php";
    check(glob("$generated/*/*.php") === [$path]);
    $xml = file_get_contents("$module/Test/$name.xml");
    $case = fresh($path, filemtime("$module/Test/$name.xml"));
    $steps = verifyCase($name, $xml, $case);
    configure();
    $proof = ['name'=>$name, 'path'=>realpath($path), 'generated'=>hash('sha256', $case),
        'xml'=>hash('sha256', $xml), 'steps'=>$steps];
    file_put_contents('generation.json', json_encode($proof, JSON_THROW_ON_ERROR));
    echo "m2t: generated {$name}Cest::{$name} {$proof['generated']}\n";
} elseif ($argv[1] === 'before') {
    $proof = json_decode(file_get_contents('generation.json'), true, flags: JSON_THROW_ON_ERROR);
    $path = getcwd().'/dev/tests/acceptance/tests/functional/Magento/_generated/default/'.$argv[2].'Cest.php';
    check($proof['name'] === $argv[2] && $proof['path'] === $path && realpath($path) === $path
        && hash_file('sha256', $path) === $proof['generated']);
    foreach (['events.jsonl', 'dev/tests/acceptance/tests/_output/functional.xml', 'started', 'completed'] as $file) {
        check(!file_exists($file) && !is_link($file));
    }
} elseif ($argv[1] === 'report') {
    $proof = json_decode(file_get_contents('generation.json'), true, flags: JSON_THROW_ON_ERROR);
    $since = filemtime('started');
    // Codeception may emit no events for an empty selection. The host
    // classifies the report first and requires all six events for a verdict.
    $events = file_exists('events.jsonl') || is_link('events.jsonl') ? fresh('events.jsonl', $since) : '';
    $report = fresh('dev/tests/acceptance/tests/_output/functional.xml', $since);
    check(trim(fresh('completed', $since)) === $argv[2]);
    echo json_encode($proof, JSON_THROW_ON_ERROR), "\n", base64_encode($events), "\n", $report;
} elseif ($argv[1] !== 'library') {
    exit(78);
}
