"""Validate and summarize the installed CLI's native GraphQL release evidence."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def require(condition, message):
    if not condition:
        raise SystemExit(f'm2t consumer proof: {message}')


def read_command(message, *args, timeout=30, decode=str.strip):
    try:
        result = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                check=True, timeout=timeout)
        return decode(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        require(False, message)


def verify(m2t, report, revision, runner, search, fixture, fixture_revision, sandbox, test_path):
    runs = read_command('cannot find the GraphQL run', m2t, 'runs', '--json', '--limit', '2',
                        '--tag', f'workflow_run={sandbox}', decode=json.loads)['runs']
    require(len(runs) == 1, 'expected exactly one GraphQL run for this proof')
    run_id = runs[0]['run_id']
    require(re.fullmatch(r'run-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}', run_id), 'invalid GraphQL run ID')
    run = read_command('cannot read the GraphQL run', m2t, 'runs', 'show', run_id, '--json', decode=json.loads)
    read_command('GraphQL run integrity verification failed', m2t, 'runs', 'verify', run_id)
    require(run['schema'] == 'm2t.run' and run['schema_version'] == 1 and run['run_id'] == run_id
            and run['kind'] == 'graphql' and run['terminal'] is True and run['state'] == 'passed'
            and run['exit_code'] == 0, 'run is not a successful terminal GraphQL result')
    code = run['code']
    require(code['worktree'] == fixture and code['head'] == fixture_revision and code['identity'] == 'clean'
            and code['fingerprint'] and code['fingerprint'] == code['fingerprint_after_snapshot'],
            'GraphQL run does not match the clean fixture checkout')
    instance = run['process']['instance']
    require(instance and run['process']['sandbox_id'] == sandbox and run['tags']['workflow_run'] == sandbox,
            'GraphQL run does not match the proof sandbox')
    require(run['selection']['adapter'] == 'rancho'
            and run['selection']['args'] == [test_path, '--filter', 'testSearch'],
            'GraphQL run does not match the native search selection')
    environment = run['environment']
    require(environment['runner_image'] == runner, 'GraphQL run does not match the published runner digest')
    evidence = environment.get('search') or {}
    require(evidence.get('reference') == search, 'GraphQL run does not match the published search digest')
    cid = evidence.get('container_id') or ''
    require(re.fullmatch(r'[a-f0-9]{64}', cid), 'GraphQL run has no full search container ID')

    containers = read_command('cannot inspect the recorded search container', 'docker', 'container', 'inspect',
                              cid, decode=json.loads)
    require(len(containers) == 1 and containers[0]['Id'] == cid, 'search container ID mismatch')
    container = containers[0]
    labels = container['Config']['Labels'] or {}
    expected = {
        'm2t.scope': 'graphql', 'm2t.sandbox-id': sandbox, 'm2t.worktree': fixture,
        'm2t.instance': instance, 'com.docker.compose.project': instance, 'com.docker.compose.service': 'search',
    }
    require(all(labels.get(key) == value for key, value in expected.items()),
            'search container labels do not match the GraphQL run')
    state = container['State']
    require(state['Running'] is True and state['Status'] == 'running'
            and (state.get('Health') or {}).get('Status') == 'healthy',
            'recorded search container is not running and healthy')
    image = container['Image']
    require(re.fullmatch(r'sha256:[a-f0-9]{64}', image) and evidence.get('image_id') == image,
            'search container image ID does not match the GraphQL run')
    read_command('cannot pull the published Linux amd64 search digest',
                 'docker', 'pull', '--platform', 'linux/amd64', search, timeout=180)
    published = read_command('cannot inspect the published search digest',
                             'docker', 'image', 'inspect', '--format', '{{.Id}}', search)
    require(published == image, 'search container image ID does not match the published digest')

    try:
        junit = Path(report).read_bytes()
        tests = ET.fromstring(junit).findall('.//testcase')
    except (OSError, ET.ParseError):
        require(False, 'native JUnit export is missing or invalid')
    junit_hash = hashlib.sha256(junit).hexdigest()
    require(any(artifact['name'] == 'junit.xml' and artifact['status'] == 'present'
                and artifact['partial'] is False and artifact['sha256'] == junit_hash
                for artifact in run['artifacts']), 'native JUnit export does not match the verified run')
    require(tests and all(test.find('error') is None and test.find('failure') is None for test in tests),
            'native JUnit has no tests or contains failures')
    passing = [test.get('name') for test in tests
               if (test.get('name') or '').startswith('testSearch') and test.find('skipped') is None]
    require(passing, 'native JUnit has no passing search case')
    return {
        'revision': revision, 'runner': runner, 'search': search, 'search_image': image,
        'fixture': fixture_revision, 'passing_search_cases': passing,
        'run_id': run_id, 'search_container': cid,
    }


if __name__ == '__main__':
    try:
        print(json.dumps(verify(*sys.argv[1:]), indent=2))
    except (IndexError, KeyError, TypeError, ValueError):
        require(False, 'GraphQL or Docker evidence has an unexpected format')
