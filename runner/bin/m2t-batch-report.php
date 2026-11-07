<?php
declare(strict_types=1);

// Batch-only parser. No external entities, network, DTDs or unbounded inputs.
// Preserve the native suites/cases rather than manufacturing summary cases.
function report(string $xml): array
{
    if ($xml === '' || strlen($xml) > 8388608 || preg_match('/<!\s*(DOCTYPE|ENTITY)/i', $xml)) {
        throw new RuntimeException('missing, oversized or DTD-bearing JUnit');
    }
    libxml_use_internal_errors(true);
    $document = new DOMDocument();
    $document->resolveExternals = false;
    $document->substituteEntities = false;
    if (!$document->loadXML($xml, LIBXML_NONET) || $document->doctype !== null
        || !in_array($document->documentElement?->tagName, ['testsuite', 'testsuites'], true)) {
        throw new RuntimeException('malformed JUnit');
    }
    $xpath = new DOMXPath($document);
    $leaves = $xpath->query('//testsuite[not(testsuite)]');
    if ($leaves === false || $leaves->length === 0) {
        throw new RuntimeException('JUnit has no leaf suites');
    }
    $counts = array_fill_keys(['tests', 'assertions', 'failures', 'errors', 'skipped'], 0);
    $files = [];
    $unknown = false;
    foreach ($leaves as $suite) {
        foreach ($counts as $key => $_) {
            $value = $suite->getAttribute($key);
            if (!preg_match('/^(0|[1-9][0-9]{0,8})$/D', $value)) {
                throw new RuntimeException('invalid JUnit counter');
            }
            $counts[$key] += (int) $value;
        }
        $cases = $xpath->query('.//testcase', $suite);
        if ($cases->length !== (int) $suite->getAttribute('tests')) {
            throw new RuntimeException('JUnit testcase count mismatch');
        }
        foreach (['failure' => 'failures', 'error' => 'errors', 'skipped' => 'skipped'] as $node => $counter) {
            if ($xpath->query('.//testcase[' . $node . ']', $suite)->length !== (int) $suite->getAttribute($counter)) {
                throw new RuntimeException('JUnit outcome count mismatch');
            }
        }
        foreach ($cases as $case) {
            // A concrete suite file owns inherited tests (the case can name
            // the abstract parent's definition). Never guess from class names.
            $file = $suite->getAttribute('file') ?: $case->getAttribute('file');
            if ($file === '') {
                $unknown = true;
                continue;
            }
            if (str_starts_with($file, '/app/src/')) {
                $file = substr($file, 9);
            }
            if ($file === '' || str_starts_with($file, '/') || preg_match('/[\x00-\x1f\x7f]/', $file)
                || str_contains($file, '\\') || preg_match('~(^|/)(\.{1,2}|)(/|$)~', $file)
                || !str_ends_with($file, '.php')) {
                throw new RuntimeException('unsafe JUnit file');
            }
            $files[$file] = true;
        }
    }
    $paths = array_keys($files);
    sort($paths, SORT_STRING);
    return [$document, $counts, $paths, $unknown];
}

try {
    if (($argv[1] ?? '') === 'receipt') {
        $tuple = file_get_contents('/m2t/out/run.tuple');
        if (!preg_match('/^v1\trun-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}\t[1-9][0-9]*\t[0-9]+\n?$/D', $tuple)) {
            throw new RuntimeException('missing or invalid run tuple');
        }
        $config = $argv[2];
        $options = [];
        $files = [];
        $arguments = array_slice($argv, 3);
        while ($arguments !== []) {
            $argument = array_shift($arguments);
            if (in_array($argument, ['--filter', '--group', '--exclude-group'], true)) {
                if ($arguments === []) {
                    throw new RuntimeException('missing selection option');
                }
                $options[] = $argument;
                $options[] = array_shift($arguments);
            } elseif (str_starts_with($argument, '/app/src/') && is_file($argument)) {
                $files[] = substr($argument, 9);
            } else {
                throw new RuntimeException('unsupported selection argument');
            }
        }
        sort($files, SORT_STRING);
        $receipt = ['schema' => 'm2t.selection-receipt', 'schema_version' => 1,
            'tuple' => rtrim($tuple, "\n"), 'config' => $config,
            'config_digest' => hash_file('sha256', '/app/src/dev/tests/integration/' . $config),
            'filter_digest' => hash('sha256', implode("\0", $options) . "\0"), 'submitted' => $files];
        $temporary = '/m2t/out/selection.json.tmp';
        file_put_contents($temporary, json_encode($receipt, JSON_THROW_ON_ERROR) . "\n");
        rename($temporary, '/m2t/out/selection.json');
    } elseif (($argv[1] ?? '') === 'analyze') {
        [, $counts, $files, $unknown] = report(stream_get_contents(STDIN, 8388609));
        echo json_encode(['counts' => $counts, 'reported' => $files, 'unknown' => $unknown], JSON_THROW_ON_ERROR), "\n";
    } elseif (($argv[1] ?? '') === 'aggregate') {
        $aggregate = new DOMDocument('1.0', 'UTF-8');
        $root = $aggregate->appendChild($aggregate->createElement('testsuites'));
        foreach (array_slice($argv, 2) as $path) {
            if (!preg_match('~^attempts/[1-9][0-9]*/groups/[a-z][a-z0-9-]{0,63}/junit\.xml$~D', $path)) {
                throw new RuntimeException('unsafe aggregate input');
            }
            $xml = @file_get_contents('/batch/' . $path, false, null, 0, 8388609);
            if ($xml === false) {
                throw new RuntimeException('aggregate input unavailable');
            }
            [$document] = report($xml);
            $source = $document->documentElement;
            if ($source->tagName === 'testsuite') {
                $root->appendChild($aggregate->importNode($source, true));
            } else {
                foreach ($source->childNodes as $node) {
                    if ($node instanceof DOMElement && $node->tagName === 'testsuite') {
                        $root->appendChild($aggregate->importNode($node, true));
                    }
                }
            }
        }
        echo $aggregate->saveXML();
    } else {
        throw new RuntimeException('unsupported report operation');
    }
} catch (Throwable $error) {
    fwrite(STDERR, 'm2t batch report: ' . $error->getMessage() . "\n");
    exit(69);
}
