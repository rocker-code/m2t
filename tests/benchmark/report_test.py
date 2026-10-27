import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('benchmark', Path(__file__).with_name('run.py'))
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class ReportsTest(unittest.TestCase):
    def test_junit_aggregates_cases_once_and_exposes_failures_and_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'junit.xml'
            report.write_text('''<testsuites><testsuite time="9"><testsuite time="9">
              <testcase time="1.25"/><testcase time="2.5"><failure/></testcase>
              <testcase time="0"><skipped/></testcase></testsuite></testsuite></testsuites>''')
            self.assertEqual(benchmark.junit_result(report), {
                'tests': 3, 'failed': 1, 'skipped': 1, 'case_seconds': 3.75,
            })

    def test_opcache_verification_uses_the_measured_process(self):
        benchmark.validate_opcache({'opcache_cli': '0', 'opcache_enabled': False}, '0')
        benchmark.validate_opcache({'opcache_cli': '1', 'opcache_enabled': True}, '1')
        for bootstrap, requested in [
            ({'opcache_cli': '0', 'opcache_enabled': False}, '1'),
            ({'opcache_cli': '1', 'opcache_enabled': False}, '1'),
            ({'opcache_cli': '1', 'opcache_enabled': True}, '0'),
            ({}, '0'),
        ]:
            with self.subTest(bootstrap=bootstrap, requested=requested):
                with self.assertRaises(RuntimeError):
                    benchmark.validate_opcache(bootstrap, requested)

    def test_missing_phases_are_unavailable_and_not_reported_as_zero(self):
        text = benchmark.summarize([{'exit_code': 69, 'wall_seconds': 3.2}])
        self.assertIn('indisponível', text)
        self.assertIn('exit=69', text)
        self.assertIn('não devem ser somadas', text)

    def test_benchmark_copy_preserves_cleanup_and_original_bootstrap(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            integration = target / 'src/dev/tests/integration'
            integration.mkdir(parents=True)
            source = integration / 'phpunit-rancho.xml.dist'
            original = '<phpunit bootstrap="framework/bootstrap.php"><php><const name="TESTS_CLEANUP" value="enabled"/></php></phpunit>'
            source.write_text(original)
            fixture = target / 'test.php'
            fixture.write_text('<?php // fixed test')
            scenario = benchmark.prepare(target, fixture)
            self.assertEqual(source.read_text(), original)
            self.assertEqual((target / 'src' / scenario).read_text(), fixture.read_text())
            self.assertIn('value="enabled"', (integration / 'm2t-benchmark.xml').read_text())
            self.assertIn("'/framework/bootstrap.php'", (integration / 'm2t-benchmark-bootstrap.php').read_text())
