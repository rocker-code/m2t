import importlib.util
from pathlib import Path
import tempfile
import unittest
import json
import io
import os
import shutil
import subprocess
from contextlib import contextmanager
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('benchmark', Path(__file__).with_name('run.py'))
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


PHASES = sorted(benchmark.REQUIRED_PHASES)
POLICY = benchmark.load_policy(Path(__file__).with_name('budget.json'))


def timing(seconds='20', failing=None):
    return 'phase\tseconds\texit_code\n' + ''.join(
        f'{phase}\t{seconds if phase == "phpunit" else "0.001"}\t'
        f'{2 if phase == failing else 0}\n' for phase in PHASES)


@contextmanager
def synthetic(directory, seconds='20', status=0, raw=None, xml=None, bootstrap=None):
    """Only native CLI/Docker observations are mocked; parser/policy/finalizer are real."""
    out = Path(directory) / 'reports'
    processes = []

    def process(args, **kwargs):
        name = 'first' if not processes else 'repeat'
        processes.append(args)
        content = raw if raw is not None else timing('4' if name == 'first' else seconds)
        Path(args[args.index('--timings') + 1]).write_text(content)
        Path(args[args.index('--junit') + 1]).write_text(xml or
            '<testsuite tests="2" assertions="2"><testcase time="0.1"/><testcase time="0.2"/></testsuite>')
        return Mock(stdout=['native output\n'], wait=Mock(return_value=status))

    def command(*args):
        if args[:2] == ('git', '-C'):
            return POLICY['fixture_sha']
        if args[:2] == ('docker', 'ps'):
            return 'runner\ndb'
        if args[:2] == ('docker', 'inspect'):
            if args[3] == '{{.Config.WorkingDir}}':
                return '/app' if args[-1] == 'runner' else '/db'
            if 'com.docker.compose.service' in args[3]:
                return args[-1]
            return '{}'
        if args[:2] == ('docker', 'exec'):
            return json.dumps(bootstrap if bootstrap is not None else {
                'seconds': 0.001, 'cleanup': 'enabled', 'completed': True,
                'opcache_cli': '1', 'opcache_enabled': True})
        return ''

    with patch.object(benchmark.sys, 'argv', ['run.py', str(Path(directory) / 'source'), str(out)]), \
         patch.object(benchmark, 'prepare', return_value=(POLICY['scenario'], 'm2t-benchmark.xml', 'fixture.xml')) as prepare, \
         patch.object(benchmark, 'command', side_effect=command), \
         patch.object(benchmark.subprocess, 'Popen', side_effect=process), \
         patch.object(benchmark.subprocess, 'run'), \
         patch.dict(benchmark.os.environ, {'M2T_OPCACHE_CLI': '1', 'GITHUB_STEP_SUMMARY': ''}):
        yield out, processes, prepare


class ReportsTest(unittest.TestCase):
    def test_actual_main_uses_only_repeat_phpunit_and_emits_actionable_result(self):
        for seconds, expected in [('29.999', 'passed'), ('30.000', 'passed'),
                                  ('30.001', 'performance_regression'), ('31', 'performance_regression')]:
            with self.subTest(seconds=seconds), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, seconds=seconds) as (out, processes, _):
                    self.assertEqual(benchmark.main(), int(expected != 'passed'))
                result = json.loads((out / 'budget.json').read_text())
                self.assertEqual(result['outcome'], expected)
                self.assertEqual(result['measured_seconds'], float(seconds))
                self.assertEqual(result['limit_seconds'], 30)
                self.assertEqual(result['child_statuses'], {'first': 0, 'repeat': 0})
                self.assertEqual(len(processes), 2)
                self.assertIn(POLICY['scenario'], (out / 'summary.md').read_text())
                self.assertIn(POLICY['configured_runner'], (out / 'summary.md').read_text())
                self.assertIn('best-effort', result['warning'].lower())
                if seconds == '31':
                    self.assertEqual(result['difference_seconds'], 1)
                    self.assertIn('+1.000 s', (out / 'summary.md').read_text())

    def test_invalid_timing_families_fail_without_mutating_raw_reports(self):
        valid = timing()
        variants = [valid.replace('phase\tseconds\texit_code', 'wrong\theader\tstatus'),
                    valid.replace('phpunit\t20\t0\n', ''), valid + 'phpunit\t20\t0\n',
                    valid.replace('phpunit\t20\t0', 'phpunit\t20'),
                    valid.replace('phpunit\t20\t0', 'phpunit\t20\tunknown'),
                    valid.replace('phpunit\t20\t0', 'phpunit\t20\t2')]
        variants += [timing(value) for value in ['-0.001', 'NaN', 'Infinity', 'invalid', '3_0', '']]
        for raw in variants:
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, raw=raw) as (out, _, _):
                    self.assertEqual(benchmark.main(), 1)
                self.assertEqual((out / 'first.tsv').read_text(), raw)
                result = json.loads((out / 'budget.json').read_text())
                self.assertEqual(result['outcome'], 'invalid_measurement')
                self.assertIsNone(result['measured_seconds'])
                self.assertIsNone(result['difference_seconds'])

    def test_missing_reports_and_incomplete_junit_or_bootstrap_never_pass(self):
        xmls = ['<broken', '<testsuite/>',
                '<testsuite tests="3"><testcase time="0"/><testcase time="0"/></testsuite>',
                '<testsuite><testcase time="0"><skipped/></testcase><testcase time="0"/></testsuite>',
                '<testsuite><testcase time="0"><failure/></testcase><testcase time="0"/></testsuite>',
                '<testsuite><testcase time="NaN"/><testcase time="0"/></testsuite>',
                '<testsuite><testcase/><testcase time="0"/></testsuite>']
        for xml in xmls:
            with self.subTest(xml=xml), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, xml=xml) as (out, _, _):
                    self.assertEqual(benchmark.main(), 1)
                self.assertEqual(json.loads((out / 'budget.json').read_text())['outcome'], 'invalid_measurement')
        base = {'seconds': 0.01, 'completed': True, 'cleanup': 'enabled',
                'opcache_cli': '1', 'opcache_enabled': True}
        for key, value in [('seconds', -1), ('seconds', float('inf')), ('completed', False),
                           ('cleanup', 'disabled'), ('opcache_cli', '0'), ('opcache_enabled', False)]:
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, bootstrap=dict(base, **{key: value})) as (out, _, _):
                    self.assertEqual(benchmark.main(), 1)
                self.assertEqual(json.loads((out / 'budget.json').read_text())['outcome'], 'invalid_measurement')
        for missing in ('first.tsv', 'first.xml'):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as directory:
                original = benchmark.timing_result if missing.endswith('tsv') else benchmark.junit_result
                def read(path):
                    path.unlink()
                    return original(path)
                function = 'timing_result' if missing.endswith('tsv') else 'junit_result'
                with synthetic(directory) as (out, _, _), patch.object(benchmark, function, side_effect=read):
                    self.assertEqual(benchmark.main(), 1)
                self.assertEqual(json.loads((out / 'budget.json').read_text())['outcome'], 'invalid_measurement')

    def test_native_failure_precedes_broken_or_slow_reports(self):
        for seconds, phase, status, outcome in [
            ('31', 'phpunit', 2, 'functional_failure'),
            ('invalid', 'phpunit', 2, 'functional_failure'),
            ('invalid', 'database', 69, 'infrastructure_failure'),
            ('invalid', None, 76, 'command_failure')]:
            with self.subTest(seconds=seconds, phase=phase), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, status=status, raw=timing(seconds, phase)) as (out, _, _):
                    self.assertEqual(benchmark.main(), 1)
                budget = json.loads((out / 'budget.json').read_text())
                self.assertEqual(budget['outcome'], outcome)
                self.assertEqual(budget['child_statuses'], {'first': status})
                self.assertEqual(json.loads((out / 'runs.json').read_text())[0]['exit_code'], status)
                self.assertIsNone(budget['measured_seconds'])
                self.assertFalse((out / 'repeat.log').exists())
                if seconds == 'invalid':
                    self.assertTrue(budget['diagnostics'])

    def test_early_prepare_evaluator_and_artifact_write_failures_preserve_evidence(self):
        for failure in ('prepare', 'evaluate', 'write'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory) as (out, _, prepare):
                    original = Path.write_text
                    def write(path, *args, **kwargs):
                        if path.name == 'budget.json':
                            raise OSError('synthetic unavailable storage')
                        return original(path, *args, **kwargs)
                    if failure == 'prepare':
                        prepare.side_effect = OSError('synthetic early failure')
                    with patch.object(benchmark, 'evaluate', side_effect=RuntimeError('synthetic')) if failure == 'evaluate' else \
                         patch.object(Path, 'write_text', write) if failure == 'write' else patch.object(benchmark.time, 'monotonic', wraps=benchmark.time.monotonic):
                        self.assertEqual(benchmark.main(), 1)
                self.assertTrue((out / 'metadata.json').exists())
                self.assertTrue((out / 'runs.json').exists())
                self.assertIn('infrastructure_failure', (out / 'summary.md').read_text())
                if failure == 'prepare':
                    self.assertEqual(json.loads((out / 'runs.json').read_text()), [])
                    self.assertIsNone(json.loads((out / 'budget.json').read_text())['measured_seconds'])
                else:
                    self.assertTrue((out / 'first.tsv').exists())
                    self.assertTrue((out / 'repeat.log').exists())

    def test_configuration_mismatch_fails_before_preparation_or_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            with synthetic(directory) as (out, processes, prepare), \
                 patch.dict(benchmark.os.environ, {'M2T_OPCACHE_CLI': '0'}):
                self.assertEqual(benchmark.main(), 1)
            prepare.assert_not_called()
            self.assertEqual(processes, [])
            result = json.loads((out / 'budget.json').read_text())
            self.assertEqual(result['outcome'], 'invalid_configuration')
            self.assertEqual(result['child_statuses'], {})

    def test_native_status_survives_log_sink_failure(self):
        class BrokenLog(io.StringIO):
            def write(self, value):
                raise OSError('synthetic log storage failure')

        original = Path.open
        def open_path(path, *args, **kwargs):
            return BrokenLog() if path.suffix == '.log' else original(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            with synthetic(directory, status=2, raw=timing('invalid', 'phpunit')) as (out, _, _), \
                 patch.object(Path, 'open', open_path):
                self.assertEqual(benchmark.main(), 1)
            result = json.loads((out / 'budget.json').read_text())
            self.assertEqual(result['outcome'], 'functional_failure')
            self.assertEqual(result['child_statuses'], {'first': 2})
            self.assertIn('artifact_write_failed:first.log', result['diagnostics'])

    def test_missing_optional_runner_diagnostics_does_not_invalidate_metric(self):
        with tempfile.TemporaryDirectory() as directory:
            with synthetic(directory) as (out, _, _):
                original = benchmark.command.side_effect
                def command(*args):
                    if args[:4] == ('docker', 'exec', 'runner', 'php'):
                        raise OSError('optional PHP diagnostic unavailable')
                    return original(*args)
                with patch.object(benchmark, 'command', side_effect=command):
                    self.assertEqual(benchmark.main(), 0)
            result = json.loads((out / 'budget.json').read_text())
            self.assertEqual(result['outcome'], 'passed')
            self.assertNotIn('php', result['configuration'])
            self.assertIn('optional_metadata_unavailable:php:OSError', result['diagnostics'])

    def test_phase_names_cannot_overwrite_native_status_or_diagnostic_fields(self):
        for field, status in [('exit_code', 76), ('wall_seconds', 0), ('tests', 0)]:
            with self.subTest(field=field, status=status), tempfile.TemporaryDirectory() as directory:
                with synthetic(directory, status=status, raw=timing() + f'{field}\t0\t0\n') as (out, _, _):
                    self.assertEqual(benchmark.main(), 1)
                result = json.loads((out / 'runs.json').read_text())[0]
                self.assertEqual(result['exit_code'], status)
                self.assertIs(type(result['exit_code']), int)
                budget = json.loads((out / 'budget.json').read_text())
                self.assertEqual(budget['child_statuses'], {'first': status})
                self.assertEqual(budget['outcome'], 'command_failure' if status else 'invalid_measurement')

    def test_workflow_always_uploads_and_cleans_without_bypassing_failure(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/benchmark.yml').read_text()
        self.assertEqual(workflow.count('if: always()'), 2)
        self.assertIn('Remove job-owned Composer credentials', workflow)
        self.assertIn('run: python3 tests/benchmark/run.py benchmark-fixture benchmark-results', workflow)
        self.assertNotIn('bin/m2t --worktree benchmark-fixture down', workflow)
        self.assertIn('default: ' + POLICY['fixture_sha'], workflow)
        self.assertIn('runs-on: ' + POLICY['configured_runner'], workflow)
        self.assertNotIn('continue-on-error', workflow)
        self.assertNotIn('|| true', workflow)

    def test_real_report_parser_rejects_invalid_clocks_and_preserves_raw_evidence(self):
        for seconds, child_status in [('-0.356', 2), ('invalid', 2), ('0.356', 0), ('0.356', 2)]:
            with self.subTest(seconds=seconds, status=child_status), tempfile.TemporaryDirectory() as directory:
                out = Path(directory) / 'reports'
                raw = ('phase\tseconds\texit_code\nprerequisites\t' + seconds + '\t0\n' +
                       ''.join(f'{phase}\t0.001\t0\n' for phase in
                               ('image', 'vendor', 'lock_wait', 'services', 'snapshot',
                                'platform', 'database', 'install_config', 'phpunit')))

                with synthetic(directory, raw=raw, status=child_status):
                    self.assertEqual(benchmark.main(), 1 if child_status or seconds in ('-0.356', 'invalid') else 0)
                self.assertEqual((out / 'first.tsv').read_text(), raw)
                self.assertEqual((out / 'first.log').read_text(), 'native output\n')
                result = json.loads((out / 'runs.json').read_text())[0]
                self.assertEqual(result['exit_code'], child_status)
                if seconds == '0.356':
                    self.assertEqual(result['prerequisites'], 0.356)
                else:
                    self.assertNotIn('prerequisites', result)
                budget = json.loads((out / 'budget.json').read_text())
                self.assertEqual(budget['outcome'], 'command_failure' if child_status else
                                 ('invalid_measurement' if seconds in ('-0.356', 'invalid') else 'passed'))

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
        self.assertIn('unavailable', text)
        self.assertIn('exit=69', text)
        self.assertIn('must not be added together', text)

    def test_benchmark_copy_preserves_cleanup_and_original_bootstrap(self):
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / 'original'
            target = Path(directory) / 'copy'
            app = checkout / 'shop/web'
            integration = app / 'dev/tests/integration'
            integration.mkdir(parents=True)
            for marker in ('composer.json', 'bin/magento', 'app/bootstrap.php',
                           'dev/tests/integration/framework/bootstrap.php',
                           'dev/tests/integration/etc/install-config-mysql.php.dist'):
                (app / marker).parent.mkdir(parents=True, exist_ok=True)
                (app / marker).write_text('<?php return [];')
            (app / 'composer.json').write_text('{"name":"magento/magento2ce","version":"2.4.8-p5"}')
            docker = Path(directory) / 'docker'
            shutil.copyfile(Path(__file__).parents[1] / 'cli/init-docker.py', docker)
            docker.chmod(0o755)
            self.enterContext(patch.dict(os.environ, HOME=directory, PATH=directory + os.pathsep + os.environ['PATH']))
            cli = Path(__file__).resolve().parents[2] / 'bin/m2t'
            subprocess.run([cli, '--worktree', checkout, 'init', '--json'], check=True, capture_output=True)
            (checkout / '.m2t/config.json').write_text(json.dumps({
                'version': 1, 'magento_root': 'shop/web', 'integration': {'phpunit': 'custom/selected.xml'}}))
            source = integration / 'custom/selected.xml'
            source.parent.mkdir()
            original = '<phpunit bootstrap="../framework/bootstrap.php"><php><const name="TESTS_CLEANUP" value="enabled"/></php></phpunit>'
            source.write_text(original)
            subprocess.run(['git', 'init', '-q', checkout], check=True)
            subprocess.run(['git', '-C', checkout, 'add', '.'], check=True)
            subprocess.run(['git', '-C', checkout, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            'commit', '-qm', 'fixture'], check=True)
            revision = benchmark.command('git', '-C', checkout, 'rev-parse', 'HEAD')
            fixture = Path(directory) / 'test.php'
            fixture.write_text('<?php // fixed test')
            scenario, config, selected = benchmark.prepare(checkout, target, revision, fixture)
            self.assertEqual(benchmark.command('git', '-C', checkout, 'status', '--porcelain'), '')
            self.assertEqual(benchmark.command('git', '-C', target, 'rev-parse', 'HEAD'), revision)
            self.assertEqual(selected, 'shop/web/dev/tests/integration/custom/selected.xml')
            self.assertEqual(config, 'custom/m2t-benchmark.xml')
            self.assertEqual(source.read_text(), original)
            self.assertEqual((target / 'shop/web' / scenario).read_text(), fixture.read_text())
            copy = target / 'shop/web/dev/tests/integration/custom'
            self.assertIn('value="enabled"', (copy / 'm2t-benchmark.xml').read_text())
            self.assertIn("'/../framework/bootstrap.php'", (copy / 'm2t-benchmark-bootstrap.php').read_text())
            # The same pinned application before adoption gets initialized in the clone only.
            subprocess.run(['git', '-C', checkout, 'rm', '-qr', '.m2t'], check=True)
            (integration / 'phpunit.xml.dist').write_text('<phpunit bootstrap="framework/bootstrap.php"/>')
            subprocess.run(['git', '-C', checkout, 'add', '.'], check=True)
            subprocess.run(['git', '-C', checkout, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            'commit', '-qm', 'stock'], check=True)
            revision = benchmark.command('git', '-C', checkout, 'rev-parse', 'HEAD')
            stock = Path(directory) / 'stock'
            _, config, selected = benchmark.prepare(checkout, stock, revision, fixture)
            self.assertTrue((stock / '.m2t/config.json').is_file())
            self.assertFalse((checkout / '.m2t/config.json').exists())
            self.assertEqual(benchmark.command('git', '-C', checkout, 'status', '--porcelain'), '')
            self.assertEqual(selected, 'shop/web/dev/tests/integration/phpunit.xml.dist')
            self.assertEqual(config, 'm2t-benchmark.xml')
            self.assertEqual((stock / selected).read_bytes(), (checkout / selected).read_bytes())
            for name in (config, 'm2t-benchmark-bootstrap.php'):
                self.assertTrue((stock / selected).with_name(name).is_file())
                self.assertFalse((integration / name).exists())
