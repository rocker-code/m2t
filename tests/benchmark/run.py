#!/usr/bin/env python3
"""Measure the M2T lifecycle twice. No performance pass/fail budget yet."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def prepare(target, fixture):
    integration = target / 'src/dev/tests/integration'
    source = next((integration / name for name in ('phpunit-rancho.xml.dist', 'phpunit.xml.dist')
                   if (integration / name).is_file()), None)
    if source is None:
        raise ValueError('No integration PHPUnit configuration found')
    tree = ET.parse(source)
    bootstrap = tree.getroot().get('bootstrap')
    if not bootstrap:
        raise ValueError('A bootstrap is required to measure initialization')
    # The wrapper lives alongside the original XML; preserve its relative bootstrap semantics.
    original = (integration / bootstrap).resolve()
    original_relative = original.relative_to(integration.resolve()).as_posix()
    literal = original_relative.replace('\\', '\\\\').replace("'", "\\'")
    wrapper = integration / 'm2t-benchmark-bootstrap.php'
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
    tree.write(integration / 'm2t-benchmark.xml', encoding='UTF-8', xml_declaration=True)
    scenario = integration / 'testsuite/M2tBenchmark/EnvironmentTest.php'
    scenario.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(fixture, scenario)
    return 'dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php'


def junit_result(path):
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    return {
        'tests': len(cases),
        'failed': len(list(root.iter('failure'))) + len(list(root.iter('error'))),
        'skipped': len(list(root.iter('skipped'))),
        'case_seconds': sum(float(case.get('time', '0')) for case in cases),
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
              'Não há limite de desempenho nesta etapa. Testes, relatórios e medições devem ser válidos.', '']
    for index, run in enumerate(runs, 1):
        lines.append(f"- Execução {index}: exit={run['exit_code']}; testes={run.get('tests', '?')}; "
                     f"falhas={run.get('failed', '?')}; pulados={run.get('skipped', '?')}; cleanup={run.get('cleanup', '?')}; "
                     f"OPcache CLI={run.get('opcache_cli', '?')}.")
    return '\n'.join(lines) + '\n'


def main():
    target = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    repo = Path(__file__).resolve().parents[2]
    cli = str(repo / 'bin/m2t')
    requested_opcache = os.environ.get('M2T_OPCACHE_CLI', '1')
    if requested_opcache not in ('0', '1'):
        raise ValueError('M2T_OPCACHE_CLI must be 0 or 1')
    scenario = prepare(target, repo / 'tests/benchmark/EnvironmentTest.php')
    metadata = {
        'm2t_sha': command('git', '-C', str(repo), 'rev-parse', 'HEAD'),
        'target_sha': command('git', '-C', str(target), 'rev-parse', 'HEAD'),
        'cpu_count': os.cpu_count(),
        'meminfo': Path('/proc/meminfo').read_text(),
        'scenario': scenario,
        'requested_opcache_cli': requested_opcache,
    }
    runs = []
    success = False
    try:
        for name in ('first', 'repeat'):
            # Avoid accepting a report left by the previous run if bootstrap never executes.
            ids = command('docker', 'ps', '-q', '--filter', f'label=m2t.worktree={target}')
            for container in ids.splitlines():
                if command('docker', 'inspect', '-f', '{{.Config.WorkingDir}}', container) == '/app':
                    subprocess.run(['docker', 'exec', container, 'rm', '-f',
                                    '/m2t/out/benchmark-bootstrap.json'], check=True)
            args = [cli, '--worktree', str(target), 'test', '--config', 'm2t-benchmark.xml',
                    '--junit', str(out / f'{name}.xml'), '--timings', str(out / f'{name}.tsv'), scenario]
            started = time.monotonic()
            with (out / f'{name}.log').open('w') as log:
                process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in process.stdout:
                    print(line, end='', flush=True)
                    log.write(line)
                status = process.wait()
            result = {'exit_code': status, 'wall_seconds': time.monotonic() - started}
            runs.append(result)
            timing_file = out / f'{name}.tsv'
            if timing_file.exists():
                with timing_file.open() as stream:
                    for row in csv.DictReader(stream, delimiter='\t'):
                        seconds = float(row['seconds'])
                        if seconds < 0:
                            raise ValueError('Negative duration')
                        result[row['phase']] = seconds
            # Reports are required for a successful measurement, not silently treated as zero.
            if status != 0:
                raise RuntimeError(f'{name}: M2T exited with {status}')
            result.update(junit_result(out / f'{name}.xml'))
            containers = command('docker', 'ps', '-q', '--filter', f'label=m2t.worktree={target}').splitlines()
            runner = next(c for c in containers if command('docker', 'inspect', '-f',
                          '{{.Config.WorkingDir}}', c) == '/app')
            bootstrap = json.loads(command('docker', 'exec', runner, 'cat', '/m2t/out/benchmark-bootstrap.json'))
            (out / f'{name}-bootstrap.json').write_text(json.dumps(bootstrap, indent=2))
            result['bootstrap_seconds'] = bootstrap['seconds']
            result['cleanup'] = bootstrap['cleanup']
            result['opcache_cli'] = bootstrap.get('opcache_cli')
            validate_opcache(bootstrap, requested_opcache)
            if not bootstrap['completed'] or result['tests'] != 2 or result['failed'] or result['skipped']:
                raise RuntimeError(f'{name}: incomplete or failed benchmark scenario')
            required = {'image', 'vendor', 'lock_wait', 'services', 'snapshot', 'platform',
                        'database', 'install_config', 'phpunit'}
            if not required <= result.keys():
                raise RuntimeError(f'{name}: missing phase measurements')
            metadata['runner_image'] = command('docker', 'inspect', '-f', '{{.Image}}', runner)
            metadata['php'] = json.loads(command('docker', 'exec', runner, 'php', '-r',
                'echo json_encode(["version"=>PHP_VERSION,"opcache_loaded"=>extension_loaded("Zend OPcache"),'
                '"opcache_cli"=>ini_get("opcache.enable_cli"),"memory_limit"=>ini_get("memory_limit"),'
                '"opcache_memory_mb"=>ini_get("opcache.memory_consumption"),'
                '"opcache_validate_timestamps"=>ini_get("opcache.validate_timestamps"),'
                '"opcache_revalidate_freq"=>ini_get("opcache.revalidate_freq"),'
                '"opcache_file_update_protection"=>ini_get("opcache.file_update_protection"),'
                '"opcache_blacklist_filename"=>ini_get("opcache.blacklist_filename"),'
                '"opcache_save_comments"=>ini_get("opcache.save_comments"),'
                '"opcache_jit"=>ini_get("opcache.jit"),"opcache_jit_buffer_size"=>ini_get("opcache.jit_buffer_size")]);'))
            db = next(c for c in containers if command('docker', 'inspect', '-f',
                      '{{index .Config.Labels "com.docker.compose.service"}}', c) == 'db')
            metadata['db_tmpfs'] = json.loads(command('docker', 'inspect', '-f', '{{json .HostConfig.Tmpfs}}', db))
            metadata[name + '_memory_snapshot'] = command('docker', 'stats', '--no-stream', '--format',
                                                          '{{.Name}}\t{{.MemUsage}}', *containers)
        success = True
    finally:
        (out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
        (out / 'runs.json').write_text(json.dumps(runs, indent=2) + '\n')
        summary = summarize(runs)
        (out / 'summary.md').write_text(summary)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
                stream.write(summary)
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
