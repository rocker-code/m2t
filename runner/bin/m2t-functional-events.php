<?php
declare(strict_types=1);

use Codeception\Events;
use Facebook\WebDriver\WebDriverBy;

/** A subscriber in the private actor project. Never perform test actions here. */
final class M2tObservation extends Codeception\Extension
{
    public static $events = [
        Events::TEST_START => 'start', Events::STEP_BEFORE => 'before', Events::STEP_AFTER => 'step',
        Events::TEST_SUCCESS => 'success', Events::TEST_FAIL => 'failure', Events::TEST_END => 'end',
    ];

    private ?array $anchor = null;

    private function save(array $entry): void
    {
        $entry['job'] = getenv('M2T_API_JOB');
        $entry['execution'] = getenv('M2T_EXECUTION');
        if (!file_put_contents(PROJECT_ROOT.'/events.jsonl', json_encode($entry, JSON_THROW_ON_ERROR)."\n", FILE_APPEND)) {
            throw new RuntimeException('Cannot capture Functional event');
        }
    }

    public function start($event): void
    {
        $test = $event->getTest();
        $this->save(['event'=>'start', 'identity'=>$test->getSignature(),
            'generated'=>hash_file('sha256', $test->getFileName())]);
    }

    public function before($event): void
    {
        $step = $event->getStep();
        if ($step->getAction() !== 'click' || getenv('M2T_API_TARGET') !== 'M2tStorefrontProductTest') {
            return;
        }
        // The native locator also accepts image alt, title and partial matches.
        // Observe its actual choice before navigation; the driver independently
        // records the element ID on the successful click request.
        $module = $this->getModule('\\Magento\\FunctionalTestingFramework\\Module\\MagentoWebDriver');
        $driver = $module->webDriver;
        $anchor = $module->_findClickable($driver, $step->getArguments()[0]);
        $text = $anchor?->getText();
        $url = $anchor?->getDomProperty('href');
        if (!$anchor || !$anchor->isDisplayed() || $anchor->getTagName() !== 'a'
            || $text !== 'Joust Duffle Bag' || $url !== 'http://m2t.test:8080/joust-duffle-bag.html') {
            throw new RuntimeException('Expected the visible product link');
        }
        $this->anchor = ['session'=>hash('sha256', $driver->getSessionID()),
            'element'=>hash('sha256', $anchor->getID()), 'text'=>$text, 'href'=>$url];
    }

    public function step($event): void
    {
        $step = $event->getStep();
        $driver = $this->getModule('\\Magento\\FunctionalTestingFramework\\Module\\MagentoWebDriver')->webDriver;
        $args = $step->getArguments();
        $entry = ['event'=>$step->getAction(), 'args'=>$args, 'failed'=>$step->hasFailed(),
            'url'=>$driver->getCurrentURL(), 'session'=>hash('sha256', $driver->getSessionID()),
            'windows'=>count($driver->getWindowHandles())];
        if ($entry['event'] === 'click' && $this->anchor !== null) {
            $entry['anchor'] = $this->anchor;
        }
        if ($entry['event'] === 'see') {
            $visible = [];
            foreach ($driver->findElements(WebDriverBy::cssSelector($args[1])) as $element) {
                if ($element->isDisplayed()) {
                    $visible[] = trim($element->getText());
                }
            }
            $entry['visible'] = count($visible);
            $entry['matched'] = count(array_filter($visible, fn($v) => str_contains($v, $args[0])));
            $entry['exact'] = in_array($args[0], $visible, true);
        }
        $this->save($entry);
    }

    public function failure($event): void
    {
        $this->save(['event'=>'failure', 'assertion'=>$event->getFail() instanceof PHPUnit\Framework\AssertionFailedError]);
    }

    public function success(): void
    {
        $this->save(['event'=>'success']);
    }

    public function end($event): void
    {
        $test = $event->getTest();
        $this->save(['event'=>'end', 'identity'=>$test->getSignature(), 'assertions'=>$test->numberOfAssertionsPerformed()]);
    }
}
