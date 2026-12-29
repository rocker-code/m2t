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


def fixture_config(fixture, revision, test_path):
    """Read-only admission, including inputs Git would normally ignore."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/m2t-integration-tests/scripts/lib'))
    import project
    import compatibility
    root = Path(fixture).resolve(strict=True)
    git = ('git', '--no-optional-locks', '-C', str(root))
    require(re.fullmatch('[a-f0-9]{40}', revision)
            and read_command('cannot check fixture root', *git, 'rev-parse', '--show-toplevel') == str(root)
            and read_command('cannot check fixture HEAD', *git, 'rev-parse', 'HEAD') == revision,
            'fixture revision mismatch')
    require(not read_command('cannot check fixture cleanliness', *git, 'status', '--porcelain',
                             '--untracked-files=all', '--ignored=matching'), 'fixture checkout is dirty')
    try:
        require(project.locate(root) == (root, True), 'fixture requires committed initialization')
        config = project.resolve(root, True)
        project.suite_inputs(root, config, 'graphql', '')
        app = Path(config['magento_root'])
        require(compatibility.resolve_root(root, app)['magento'] == '2.4.9', 'fixture must be Magento 2.4.9')
        inputs = [project.CONFIG, *project.input_paths(config, 'graphql').values(),
                  str(app / 'composer.lock'), str(app / project.relative(test_path))]
        require(all(project.present(root, name) for name in inputs), 'missing fixture input')
        read_command('fixture inputs must be tracked', *git, '--literal-pathspecs',
                     'ls-files', '--error-unmatch', '--', *inputs)
        return config['graphql']['phpunit']
    except (OSError, project.Problem):
        require(False, 'invalid initialized fixture inputs')


def installed_pair(revision, runner, search, checksum):
    # The release proof always uses a private HOME with XDG_DATA_HOME=$HOME/data.
    base = Path.home() / 'data/m2t'
    root = base / 'active'
    expected = revision + '-' + runner.split(':')[-1]
    require(root.is_symlink() and str(root.readlink()) == 'versions/' + expected
            and root.resolve().parent == base / 'versions', 'installed version mismatch')
    manifest = json.loads((root / 'manifest.json').read_bytes())
    catalog = json.loads((root / 'skills/m2t-integration-tests/scripts/lib/image-catalog.json').read_bytes())
    require((manifest['revision'], manifest['image'], manifest['search']['image'], manifest['package_sha256'])
            == (revision, runner, search, checksum), 'installed manifest does not match the release pair')
    require((catalog['revision'], catalog['images']['php84']['ref'], catalog['images']['opensearch3']['ref'])
            == (revision, runner, search), 'installed catalog does not match the release pair')
    for name, ref in [('runner', runner), ('search', search)]:
        require((root / (name + '-image')).read_text() == ref + '\n', 'installed digest mismatch')


def verify(m2t, report, revision, runner, search, fixture, fixture_revision, sandbox, test_path, config):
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
    require(run['selection']['adapter'] is None and run['selection']['config'] == config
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
    published = read_command('cannot inspect the published search digest',
                             'docker', 'image', 'inspect', '--format', '{{.Id}}', search)
    require(published == image, 'search container image ID does not match the published digest')

    runner_id = read_command('cannot locate the GraphQL runner', 'docker', 'ps', '--no-trunc', '-q',
                             '--filter', 'label=com.docker.compose.project=' + instance,
                             '--filter', 'label=com.docker.compose.service=runner')
    require(re.fullmatch('[a-f0-9]{64}', runner_id), 'expected one running GraphQL runner')
    live, = read_command('cannot inspect the GraphQL runner', 'docker', 'container', 'inspect',
                         runner_id, decode=json.loads)
    expected['com.docker.compose.service'] = 'runner'
    require(live['Id'] == runner_id and live['State']['Running'] is True
            and expected.items() <= live['Config']['Labels'].items(), 'runner ownership mismatch')
    published_runner = read_command('cannot inspect the published runner digest',
                                    'docker', 'image', 'inspect', '--format', '{{.Id}}', runner)
    require(re.fullmatch(r'sha256:[a-f0-9]{64}', published_runner)
            and live['Image'] == environment['runner_image_id'] == published_runner,
            'runner container image ID does not match the published digest')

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
        'runner_image': published_runner, 'runner_container': runner_id,
        'fixture': fixture_revision, 'config': config, 'passing_search_cases': passing,
        'run_id': run_id, 'search_container': cid, 'junit': junit_hash, 'sandbox': sandbox,
    }


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'fixture':
            print(fixture_config(*sys.argv[2:]))
        elif sys.argv[1] == 'installed':
            installed_pair(*sys.argv[2:])
        else:
            print(json.dumps(verify(*sys.argv[1:]), indent=2))
    except (IndexError, KeyError, OSError, TypeError, ValueError):
        require(False, 'GraphQL or Docker evidence has an unexpected format')
