import importlib.util
from pathlib import Path
import tempfile
import unittest
import json
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('benchmark', Path(__file__).with_name('run.py'))
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class ReportsTest(unittest.TestCase):
    def test_real_report_parser_rejects_invalid_clocks_and_preserves_raw_evidence(self):
        for seconds, child_status in [('-0.356', 2), ('invalid', 2), ('0.356', 0), ('0.356', 2)]:
            with self.subTest(seconds=seconds, status=child_status), tempfile.TemporaryDirectory() as directory:
                out = Path(directory) / 'reports'
                raw = ('phase\tseconds\texit_code\nprerequisites\t' + seconds + '\t0\n' +
                       ''.join(f'{phase}\t0.001\t0\n' for phase in
                               ('image', 'vendor', 'lock_wait', 'services', 'snapshot',
                                'platform', 'database', 'install_config', 'phpunit')))

                def process(args, **kwargs):
                    Path(args[args.index('--timings') + 1]).write_text(raw)
                    Path(args[args.index('--junit') + 1]).write_text(
                        '<testsuite><testcase/><testcase/></testsuite>')
                    return Mock(stdout=['native output\n'], wait=Mock(return_value=child_status))

                def command(*args):
                    if args[:2] == ('docker', 'ps'):
                        return 'runner\ndb'
                    if args[:2] == ('docker', 'inspect'):
                        if args[3] == '{{.Config.WorkingDir}}':
                            return '/app' if args[-1] == 'runner' else '/db'
                        if 'com.docker.compose.service' in args[3]:
                            return args[-1]
                        return '{}'
                    if args[:2] == ('docker', 'exec'):
                        return json.dumps({'seconds': 0.001, 'cleanup': 'enabled', 'completed': True,
                                           'opcache_cli': '1', 'opcache_enabled': True})
                    return 'synthetic-sha'

                with patch.object(benchmark.sys, 'argv', ['run.py', directory, str(out)]), \
                     patch.object(benchmark, 'prepare', return_value='scenario.php'), \
                     patch.object(benchmark, 'command', side_effect=command), \
                     patch.object(benchmark.subprocess, 'Popen', side_effect=process), \
                     patch.object(benchmark.subprocess, 'run'), \
                     patch.dict(benchmark.os.environ, {'M2T_OPCACHE_CLI': '1', 'GITHUB_STEP_SUMMARY': ''}):
                    if seconds in ('-0.356', 'invalid'):
                        with self.assertRaises(ValueError):
                            benchmark.main()
                    elif child_status:
                        with self.assertRaisesRegex(RuntimeError, 'M2T exited with 2'):
                            benchmark.main()
                    else:
                        self.assertEqual(benchmark.main(), 0)
                self.assertEqual((out / 'first.tsv').read_text(), raw)
                self.assertEqual((out / 'first.log').read_text(), 'native output\n')
                result = json.loads((out / 'runs.json').read_text())[0]
                self.assertEqual(result['exit_code'], child_status)
                if seconds == '0.356':
                    self.assertEqual(result['prerequisites'], 0.356)
                else:
                    self.assertNotIn('prerequisites', result)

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
