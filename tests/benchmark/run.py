#!/usr/bin/env python3
"""Measure the M2T lifecycle twice and enforce its versioned operational budget."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from budget import (ConfigurationError, METRIC, SCENARIO, WARNING, duration,
                    evaluate, load_policy, validate_configuration)

REQUIRED_PHASES = {'image', 'vendor', 'lock_wait', 'services', 'snapshot', 'platform',
                   'database', 'install_config', 'phpunit'}
RESULT_FIELDS = {'exit_code', 'wall_seconds', 'tests', 'failed', 'skipped', 'case_seconds',
                 'bootstrap_seconds', 'cleanup', 'opcache_cli'}


def phase_rows(path):
    with path.open() as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        if reader.fieldnames != ['phase', 'seconds', 'exit_code']:
            raise ValueError('Invalid timing header')
        rows = list(reader)
    names = [row['phase'] for row in rows]
    if any(not name for name in names) or len(names) != len(set(names)):
        raise ValueError('Missing or duplicate phase')
    if RESULT_FIELDS.intersection(names):
        raise ValueError('Phase name collides with native result fields')
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError('Incomplete timing row')
    for row in rows:
        if not row['exit_code'].isdigit():
            raise ValueError('Invalid phase status')
    return rows


def timing_result(path):
    rows = phase_rows(path)
    values = {row['phase']: duration(row['seconds']) for row in rows}
    if not REQUIRED_PHASES <= values.keys():
        raise ValueError('Missing phase measurements')
    if any(int(row['exit_code']) != 0 for row in rows):
        raise ValueError('Nonzero phase status')
    return values


def command_failure(out, name):
    """Use independently readable native phase statuses, never guess from exit number."""
    try:
        rows = phase_rows(out / f'{name}.tsv')
        failing = [row['phase'] for row in rows if int(row['exit_code']) != 0]
        if failing:
            phase = failing[0]
            if phase in REQUIRED_PHASES | {'prerequisites'}:
                return ('functional_failure' if phase == 'phpunit' else 'infrastructure_failure',
                        f'{name}:native_phase_failed:{phase}')
    except (OSError, ValueError):
        pass
    try:
        if junit_result(out / f'{name}.xml')['failed']:
            return 'functional_failure', f'{name}:junit_failure'
    except (OSError, ValueError, ET.ParseError):
        pass
    return 'command_failure', f'{name}:native_status_unattributed'


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def prepare(checkout, target, revision, fixture):
    """Materialize only the pinned Git tree, excluding local files and edits."""
    repo = Path(__file__).resolve().parents[2]
    command('git', '-c', 'core.hooksPath=/dev/null', 'clone', '-q', '--no-hardlinks',
            '--no-checkout', '--', str(checkout), str(target))
    command('git', '-C', str(target), '-c', 'core.hooksPath=/dev/null', 'checkout', '-q', '--detach', revision)
    if command('git', '-C', str(target), 'rev-parse', 'HEAD') != revision:
        raise ConfigurationError('Disposable checkout revision mismatch')
    result = json.loads(command(str(repo / 'bin/m2t'), '--worktree', str(target), 'init', '--json'))
    if not result['capabilities']['integration']['configured']:
        raise ConfigurationError('Incomplete benchmark integration inputs')
    inputs = json.loads(command(sys.executable, '-IB', str(repo / 'skills/m2t-integration-tests/scripts/lib/project.py'),
                                'paths', str(target)))
    integration = target / result['magento_root'] / 'dev/tests/integration'
    source = target / inputs['integration']['phpunit']
    tree = ET.parse(source)
    bootstrap = tree.getroot().get('bootstrap')
    if not bootstrap:
        raise ValueError('A bootstrap is required to measure initialization')
    # The wrapper lives alongside the original XML; preserve its relative bootstrap semantics.
    original = (source.parent / bootstrap).resolve(strict=True)
    if not original.is_file() or not original.is_relative_to(integration.resolve()):
        raise ConfigurationError('Unsafe benchmark bootstrap')
    original_relative = os.path.relpath(original, source.parent)
    literal = original_relative.replace('\\', '\\\\').replace("'", "\\'")
    wrapper = source.parent / 'm2t-benchmark-bootstrap.php'
    config = source.parent / 'm2t-benchmark.xml'
    scenario = integration / 'testsuite/M2tBenchmark/EnvironmentTest.php'
    for path in (wrapper, config, scenario):
        if path.resolve() != path or path.exists() or path.is_symlink():
            raise ConfigurationError('Benchmark instrumentation path is occupied or unsafe')
    wrapper.write_text("""<?php
$started = hrtime(true);
$completed = false;
try {
    require __DIR__ . '/ORIGINAL';
    $completed = true;
} finally {
    file_put_contents('/m2t/out/benchmark-bootstrap.json', json_encode([
        'seconds' => (hrtime(true) - $started) / 1e9,
        'completed' => $completed,
        'cleanup' => defined('TESTS_CLEANUP') ? TESTS_CLEANUP : null,
        'opcache_cli' => ini_get('opcache.enable_cli'),
        'opcache_enabled' => function_exists('opcache_get_status')
            && (opcache_get_status(false)['opcache_enabled'] ?? false),
    ], JSON_THROW_ON_ERROR));
}
""".replace('ORIGINAL', literal))
    tree.getroot().set('bootstrap', wrapper.name)
    tree.write(config, encoding='UTF-8', xml_declaration=True)
    scenario.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(fixture, scenario)
    return SCENARIO, config.relative_to(integration).as_posix(), source.relative_to(target).as_posix()


def junit_result(path):
    root = ET.parse(path).getroot()
    if root.tag not in ('testsuite', 'testsuites'):
        raise ValueError('Invalid JUnit root')
    cases = list(root.iter('testcase'))
    # Check aggregate counts when emitted, without summing nested suites twice.
    for suite in root.iter():
        if suite.tag not in ('testsuite', 'testsuites'):
            continue
        descendants = list(suite.iter('testcase'))
        counts = {'tests': len(descendants),
                  'failures': len(list(suite.iter('failure'))),
                  'errors': len(list(suite.iter('error'))),
                  'skipped': len(list(suite.iter('skipped')))}
        for key, count in counts.items():
            if key in suite.attrib and suite.get(key) != str(count):
                raise ValueError('JUnit aggregate count mismatch')
        if 'time' in suite.attrib:
            duration(suite.get('time'))
    case_seconds = sum(float(duration(case.get('time'))) for case in cases)
    duration(case_seconds)
    return {
        'tests': len(cases),
        'failed': len(list(root.iter('failure'))) + len(list(root.iter('error'))),
        'skipped': len(list(root.iter('skipped'))),
        'case_seconds': case_seconds,
    }


def validate_opcache(bootstrap, requested):
    enabled = requested == '1'
    if str(bootstrap.get('opcache_cli')) != requested or bootstrap.get('opcache_enabled') is not enabled:
        raise RuntimeError('Measured PHPUnit process did not use the requested OPcache mode')


def summarize(runs):
    lines = ['## M2T: cenário fixo, duas execuções', '',
             'Primeira: instância nova. Segunda: mesmos containers e vendor; cleanup do projeto preservado.', '',
             '| Etapa (s) | Primeira | Segunda |', '|---|---:|---:|']
    phases = [('wall_seconds', 'Total do comando'), ('image', 'Imagem do runner'),
              ('vendor', 'Vendor'), ('lock_wait', 'Espera pelo lock'), ('services', 'Serviços saudáveis'),
              ('snapshot', 'Cópia da worktree'), ('platform', 'Validação de plataforma'),
              ('database', 'Provisionamento do banco'), ('install_config', 'Configuração de instalação'),
              ('phpunit', 'PHPUnit total'), ('bootstrap_seconds', '↳ Bootstrap: cleanup, instalação e inicialização'),
              ('case_seconds', '↳ Soma dos tempos dos casos (JUnit)')]
    for key, label in phases:
        values = [f'{r[key]:.3f}' if key in r else 'indisponível' for r in runs]
        values += ['—'] * (2 - len(values))
        lines.append(f'| {label} | {values[0]} | {values[1]} |')
    lines += ['', '**Bootstrap e JUnit são partes do PHPUnit total; as linhas não devem ser somadas.**',
              'O bootstrap inclui instalação quando ela ocorre; não mede instalação isoladamente.',
              'O limite versionado compara apenas a fase PHPUnit da segunda execução válida.', '']
    for index, run in enumerate(runs, 1):
        lines.append(f"- Execução {index}: exit={run['exit_code']}; testes={run.get('tests', '?')}; "
                     f"falhas={run.get('failed', '?')}; pulados={run.get('skipped', '?')}; cleanup={run.get('cleanup', '?')}; "
                     f"OPcache CLI={run.get('opcache_cli', '?')}.")
    return '\n'.join(lines) + '\n'


def budget_summary(result):
    def seconds(key, signed=False):
        value = result[key]
        return 'unavailable' if value is None else (f'{value:+.3f} s' if signed else f'{value:.3f} s')
    return ('\n## Performance budget\n\n'
            f"- Outcome: {result['outcome']}; reason: {result['reason']}\n"
            f"- Scenario: {result['scenario']}; metric: {result['metric']}\n"
            f"- Measured: {seconds('measured_seconds')}; limit: {seconds('limit_seconds')}; "
            f"difference (observed − limit): {seconds('difference_seconds', True)}\n"
            f"- Policy: {result['policy_id']}; config SHA-256: {result['config_sha256']}\n"
            f"- Configured runner: {result['configured_runner']}; available configuration: "
            f"`{json.dumps(result['configuration'], sort_keys=True)}`\n"
            f"- {WARNING}\n")


def main():
    checkout = Path(sys.argv[1]).resolve()
    disposable = None
    out = Path(sys.argv[2]).resolve()
    if out.is_relative_to(checkout):
        print('Benchmark reports must be outside the fixture checkout.', file=sys.stderr)
        return 1
    repo = Path(__file__).resolve().parents[2]
    cli = str(repo / 'bin/m2t')
    requested_opcache = os.environ.get('M2T_OPCACHE_CLI', '1')
    metadata = {'scenario': SCENARIO, 'requested_opcache_cli': requested_opcache}
    runs = []
    policy = None
    result_budget = {
        'schema': 'm2t-benchmark-budget/v1', 'policy_id': None, 'config_sha256': None,
        'outcome': 'infrastructure_failure', 'reason': 'preparation_failed',
        'scenario': SCENARIO, 'metric': METRIC, 'measured_seconds': None,
        'limit_seconds': None, 'difference_seconds': None,
        'configured_runner': None, 'child_statuses': {}, 'configuration': {},
        'warning': WARNING, 'diagnostics': [],
    }
    artifact_errors = []
    stage = 'preparation'

    def optional_metadata(key, observation):
        try:
            metadata[key] = observation()
        except Exception as error:
            result_budget['diagnostics'].append(f'optional_metadata_unavailable:{key}:{type(error).__name__}')

    try:
        out.mkdir(parents=True, exist_ok=True)
        policy = load_policy(repo / 'tests/benchmark/budget.json')
        result_budget.update({key: policy[key] for key in
                              ('policy_id', 'config_sha256', 'configured_runner')})
        result_budget['limit_seconds'] = float(policy['limit_seconds'])
        # Reject known mismatches before prepare mutates the disposable fixture or launches M2T.
        metadata['target_sha'] = command('git', '-C', str(checkout), 'rev-parse', 'HEAD')
        validate_configuration(policy, repo / 'tests/benchmark/EnvironmentTest.php',
                               metadata['target_sha'], requested_opcache)
        disposable = tempfile.TemporaryDirectory(prefix='m2t-benchmark-', dir=out.parent)
        target = Path(disposable.name).resolve() / 'project'
        scenario, config, metadata['integration_xml'] = prepare(
            checkout, target, metadata['target_sha'], repo / 'tests/benchmark/EnvironmentTest.php')
        if scenario != policy['scenario']:
            raise ConfigurationError('Prepared scenario differs from policy')
        optional_metadata('m2t_sha', lambda: command('git', '-C', str(repo), 'rev-parse', 'HEAD'))
        metadata['cpu_count'] = os.cpu_count()
        optional_metadata('meminfo', lambda: Path('/proc/meminfo').read_text())
        repeat_seconds = None
        for name in ('first', 'repeat'):
            stage = 'preparation'
            # Avoid accepting a report left by the previous run if bootstrap never executes.
            ids = command('docker', 'ps', '-q', '--filter', f'label=m2t.worktree={target}')
            for container in ids.splitlines():
                if command('docker', 'inspect', '-f', '{{.Config.WorkingDir}}', container) == '/app':
                    subprocess.run(['docker', 'exec', container, 'rm', '-f',
                                    '/m2t/out/benchmark-bootstrap.json'], check=True)
            args = [cli, '--worktree', str(target), 'test', '--config', config,
                    '--junit', str(out / f'{name}.xml'), '--timings', str(out / f'{name}.tsv'), scenario]
            started = time.monotonic()
            with (out / f'{name}.log').open('w') as log:
                process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in process.stdout:
                    # Drain/wait even when an output sink fails, so the native status survives.
                    try:
                        print(line, end='', flush=True)
                    except OSError:
                        artifact_errors.append('console_output')
                    try:
                        log.write(line)
                    except OSError:
                        artifact_errors.append(f'{name}.log')
                status = process.wait()
                # Record before log close/report parsing/probes can fail.
                result = {'exit_code': status, 'wall_seconds': time.monotonic() - started}
                runs.append(result)
                result_budget['child_statuses'][name] = status
            if status != 0:
                outcome, reason = command_failure(out, name)
                result_budget.update(outcome=outcome, reason=reason)
                # Retain a failed process's available bootstrap before workflow teardown.
                # Export errors are secondary to the exact native command failure.
                try:
                    containers = command('docker', 'ps', '-q', '--filter', f'label=m2t.worktree={target}').splitlines()
                    runner = next(c for c in containers if command('docker', 'inspect', '-f',
                                  '{{.Config.WorkingDir}}', c) == '/app')
                    raw_bootstrap = command('docker', 'exec', runner, 'cat', '/m2t/out/benchmark-bootstrap.json')
                    (out / f'{name}-bootstrap.json').write_text(raw_bootstrap)
                except Exception as error:
                    result_budget['diagnostics'].append(f'{name}:bootstrap_export:{type(error).__name__}')
            stage = 'measurement'
            try:
                timings = timing_result(out / f'{name}.tsv')
                result.update({key: float(value) for key, value in timings.items()})
                result.update(junit_result(out / f'{name}.xml'))
            except (OSError, ValueError, ET.ParseError) as error:
                if status:
                    result_budget['diagnostics'].append(f'{name}:invalid_reports:{type(error).__name__}')
                    break
                raise ValueError(f'{name}: invalid measurement reports') from error
            if status:
                break
            stage = 'probe'
            containers = command('docker', 'ps', '-q', '--filter', f'label=m2t.worktree={target}').splitlines()
            runner = next(c for c in containers if command('docker', 'inspect', '-f',
                          '{{.Config.WorkingDir}}', c) == '/app')
            raw_bootstrap = command('docker', 'exec', runner, 'cat', '/m2t/out/benchmark-bootstrap.json')
            (out / f'{name}-bootstrap.json').write_text(raw_bootstrap)
            stage = 'measurement'
            bootstrap = json.loads(raw_bootstrap)
            result['bootstrap_seconds'] = float(duration(bootstrap['seconds']))
            result['cleanup'] = bootstrap['cleanup']
            result['opcache_cli'] = bootstrap.get('opcache_cli')
            try:
                validate_opcache(bootstrap, requested_opcache)
            except RuntimeError as error:
                raise ValueError('Invalid measured OPcache mode') from error
            if (bootstrap['completed'] is not True or bootstrap['cleanup'] != 'enabled'
                    or result['tests'] != 2 or result['failed'] or result['skipped']):
                raise ValueError(f'{name}: incomplete or failed benchmark scenario')
            if name == 'repeat':
                repeat_seconds = timings['phpunit']
            stage = 'probe'
            optional_metadata('runner_image', lambda: command('docker', 'inspect', '-f', '{{.Image}}', runner))
            optional_metadata('php', lambda: json.loads(command('docker', 'exec', runner, 'php', '-r',
                'echo json_encode(["version"=>PHP_VERSION,"opcache_loaded"=>extension_loaded("Zend OPcache"),'
                '"opcache_cli"=>ini_get("opcache.enable_cli"),"memory_limit"=>ini_get("memory_limit"),'
                '"opcache_memory_mb"=>ini_get("opcache.memory_consumption"),'
                '"opcache_validate_timestamps"=>ini_get("opcache.validate_timestamps"),'
                '"opcache_revalidate_freq"=>ini_get("opcache.revalidate_freq"),'
                '"opcache_file_update_protection"=>ini_get("opcache.file_update_protection"),'
                '"opcache_blacklist_filename"=>ini_get("opcache.blacklist_filename"),'
                '"opcache_save_comments"=>ini_get("opcache.save_comments"),'
                '"opcache_jit"=>ini_get("opcache.jit"),"opcache_jit_buffer_size"=>ini_get("opcache.jit_buffer_size")]);')))
            def db_tmpfs():
                db = next(c for c in containers if command('docker', 'inspect', '-f',
                          '{{index .Config.Labels "com.docker.compose.service"}}', c) == 'db')
                return json.loads(command('docker', 'inspect', '-f', '{{json .HostConfig.Tmpfs}}', db))
            optional_metadata('db_tmpfs', db_tmpfs)
            optional_metadata(name + '_memory_snapshot', lambda: command('docker', 'stats', '--no-stream', '--format',
                              '{{.Name}}\t{{.MemUsage}}', *containers))
        else:
            try:
                result_budget.update(evaluate(policy, repeat_seconds))
            except Exception as error:
                raise RuntimeError('Evaluator failed') from error
    except ConfigurationError:
        result_budget.update(outcome='invalid_configuration', reason='policy_or_workload_mismatch')
    except (ValueError, KeyError, ET.ParseError) as error:
        if runs and runs[-1]['exit_code'] != 0:
            name = 'repeat' if len(runs) == 2 else 'first'
            outcome, reason = command_failure(out, name)
            result_budget.update(outcome=outcome, reason=reason)
        elif stage == 'measurement':
            result_budget.update(outcome='invalid_measurement', reason='invalid_required_evidence')
        else:
            result_budget.update(outcome='infrastructure_failure', reason='preparation_or_probe_failed')
        result_budget['diagnostics'].append(type(error).__name__)
    except Exception as error:
        # Do not print arbitrary exception text/commands that could contain credentials.
        if runs and runs[-1]['exit_code'] != 0:
            name = 'repeat' if len(runs) == 2 else 'first'
            outcome, reason = command_failure(out, name)
            result_budget.update(outcome=outcome, reason=reason)
        else:
            result_budget.update(outcome='infrastructure_failure', reason='preparation_probe_or_evaluator_failed')
        result_budget['diagnostics'].append(type(error).__name__)
    finally:
        if disposable is not None:
            try:
                if (target / '.m2t/config.json').is_file() and runs:
                    subprocess.run([cli, '--worktree', str(target), 'down', '--yes'], check=True, timeout=180)
            except (OSError, subprocess.SubprocessError):
                artifact_errors.append('benchmark_cleanup')
            finally:
                disposable.cleanup()
        # Reuse available diagnostics, but do not dump host memory/environment into the summary.
        result_budget['configuration'] = {key: metadata[key] for key in
            ('m2t_sha', 'target_sha', 'requested_opcache_cli', 'cpu_count', 'runner_image', 'php', 'db_tmpfs')
            if key in metadata}
        # Each write is independent. Storage failures must never turn the wrapper green.
        def write(name, content):
            try:
                (out / name).write_text(content)
            except OSError:
                artifact_errors.append(name)
                print(f'Cannot write benchmark artifact: {name}', file=sys.stderr)

        write('metadata.json', json.dumps(metadata, indent=2) + '\n')
        write('runs.json', json.dumps(runs, indent=2) + '\n')
        if artifact_errors and result_budget['outcome'] in ('passed', 'performance_regression'):
            result_budget.update(outcome='infrastructure_failure', reason='artifact_write_failed')
        write('budget.json', json.dumps(result_budget, indent=2) + '\n')
        if artifact_errors and result_budget['outcome'] in ('passed', 'performance_regression'):
            result_budget.update(outcome='infrastructure_failure', reason='artifact_write_failed')
        summary = summarize(runs) + budget_summary(result_budget)
        write('summary.md', summary)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            try:
                with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
                    stream.write(summary)
            except OSError:
                artifact_errors.append('step_summary')
        if artifact_errors:
            if result_budget['outcome'] in ('passed', 'performance_regression'):
                result_budget.update(outcome='infrastructure_failure', reason='artifact_write_failed')
            result_budget['diagnostics'].append('artifact_write_failed:' + ','.join(artifact_errors))
            write('budget.json', json.dumps(result_budget, indent=2) + '\n')
            write('summary.md', summarize(runs) + budget_summary(result_budget))
    return 0 if result_budget['outcome'] == 'passed' and not artifact_errors else 1


if __name__ == '__main__':
    sys.exit(main())
