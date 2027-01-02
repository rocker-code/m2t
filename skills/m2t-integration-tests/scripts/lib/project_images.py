"""Select and prepare verified images without starting a project runtime."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compatibility
import image_catalog as catalog
from project import Problem
import search_runtime

ROOT = Path(__file__).resolve().parents[4]
PLATFORM = 'linux/amd64'


def runner_inputs(root):
    digest = hashlib.sha256()
    paths = [root / p for p in ('.dockerignore', 'LICENSE', 'NOTICE',
                                'skills/m2t-integration-tests/scripts/lib/common.sh')]
    paths.extend(sorted((root / 'runner').rglob('*')))
    for path in paths:
        if path.is_symlink():
            raise ValueError('unexpected symlink')
        if not path.is_dir():
            digest.update(f'{path.relative_to(root)}\0{path.stat().st_mode}\0'.encode())
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def source(root, roles):
    dist = runpy.run_path(str(root / 'scripts/distribution.py'))
    revision = subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'],
                                       stderr=subprocess.PIPE, timeout=15, text=True).strip()
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('missing source revision')
    targets = {}
    for role, name in roles.items():
        if role in ('runner', 'search'):
            labels = {'org.opencontainers.image.source': search_runtime.SOURCE,
                      'org.opencontainers.image.revision': revision, 'm2t.variant': name}
            if role == 'runner':
                context = root
                inputs = runner_inputs(root)
                minor = dist['RUNNERS'][name]
                args = ['--build-arg', 'PHP_MINOR=' + minor, '-f', root / 'runner/Dockerfile']
                labels.update({'m2t.kind': 'runner', 'm2t.php': minor})
            else:
                context = root / dist['PREFIX'] / 'search'
                recipe = search_runtime.recipe_inputs(context)
                inputs = recipe[1]
                args = []
                labels.update(catalog.minimum_labels(recipe))
            labels['m2t.inputs'] = inputs
            ref = f'm2t-candidate:{name}-{revision}-{inputs}'
            for key, value in labels.items():
                args.extend(['--label', f'{key}={value}'])
            targets[role] = ref, labels, [*args, '-t', ref, context]
        else:
            targets[role] = dist['UPSTREAM'][name], {}, None
    return targets


def installed(root, roles):
    pair, images, inputs = catalog.metadata(root)
    return {role: (images[name]['ref'], catalog.release_labels(pair, inputs, name), None)
            for role, name in roles.items()}


def targets(selection, suites, root=ROOT):
    roles = catalog.requirements(selection, suites)
    try:
        if (root.parent.name == 'versions' or (root / 'manifest.json').exists()
                or not (root / 'runner/Dockerfile').is_file()):
            planned = installed(root, roles)
        else:
            planned = source(root, roles)
        if 'functional' in suites:
            planned['browser'] = catalog.BROWSER, {}, None
        return planned
    except (ValueError, TypeError, AttributeError, KeyError, OSError, IndexError,
            RecursionError, subprocess.SubprocessError) as error:
        raise Problem('invalid_catalog', 'Restore a verified M2T package or source checkout and retry.') from error


def docker(args, timeout, code, guidance, missing=None):
    try:
        result = subprocess.run(['docker', *args], capture_output=True, timeout=timeout,
                                stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Problem(code, guidance) from error
    if result.returncode:
        if missing and result.stderr.decode(errors='replace').strip() in {
                prefix + alias for alias in catalog.aliases(missing)
                for prefix in ('Error response from daemon: No such image: ', 'Error: No such image: ')}:
            return None
        raise Problem(code, guidance)
    return result.stdout


def inspect(ref):
    raw = docker(['image', 'inspect', '--', ref], 30, 'docker_unavailable',
                 'Check Docker Engine access and retry m2t init.', missing=ref)
    if raw is None:
        return None
    images = json.loads(raw)
    if not isinstance(images, list) or len(images) != 1 or not isinstance(images[0], dict):
        raise ValueError('invalid image response')
    return images[0]


def obtain(ref, build, role):
    image = inspect(ref)
    if image is not None:
        return image, 'reused'
    if build:
        output = docker(['build', '--quiet', '--platform', PLATFORM, *build], 1800, 'build_failed',
                        f'Cannot build {role}. Check Docker and source inputs, then retry m2t init.')
        image = inspect(ref)
        if not image or output.strip() != image['Id'].encode():
            raise ValueError('unexpected build result')
        return image, 'built'
    with tempfile.TemporaryDirectory() as config:
        prefix = ['--config', config] if role == 'browser' else []
        docker([*prefix, 'pull', '--quiet', '--platform', PLATFORM, '--', ref], 900, 'download_failed',
               f'Cannot download {role}. Check Docker and network access, then retry m2t init.')
    return inspect(ref), 'pulled'


def prepare(selection, suites, counts, root=ROOT, *, execution=False):
    """Return verified role records. Update progress only after verification."""
    planned = targets(selection, suites, root)
    if execution:
        variables = {'runner': 'M2T_RUNNER_IMAGE', 'db': 'M2T_DB_IMAGE',
                     'amqp': 'M2T_AMQP_IMAGE', 'cache': 'M2T_VALKEY_IMAGE'}
        for role, variable in variables.items():
            override = os.environ.get(variable)
            if role in planned and override and override != planned[role][0]:
                if not re.fullmatch('sha256:[0-9a-f]{64}', override):
                    raise Problem('incompatible_override', f'Unset {variable} or use the exact selected reference.')
                # Resolve only the policy reference. Never fetch an override supplied by the caller.
                local = inspect(planned[role][0])
                if not local or local.get('Id') != override:
                    raise Problem('incompatible_override', f'Unset {variable} or use the verified local image ID.')
    verified = {}
    records = {}
    try:
        directory = Path.home() / '.m2t-image-lock'
        directory.mkdir(mode=0o700, exist_ok=True)
        lock = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(lock)
            if info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise PermissionError()
            fcntl.flock(lock, fcntl.LOCK_EX)
            for role, (ref, labels, build) in planned.items():
                key = ref, PLATFORM
                if key not in verified:
                    image, action = obtain(ref, build, role)
                    catalog.verify(image, ref, labels)
                    verified[key] = image
                    counts[action] += 1
                else:
                    image = verified[key]
                    catalog.verify(image, ref, labels)
                records[role] = dict(ref=image['Id'] if build else ref, platform=PLATFORM, id=image['Id'])
        finally:
            os.close(lock)
    except OSError as error:
        raise Problem('image_lock_failed', 'Check permissions on ~/.m2t-image-lock and retry.') from error
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        raise Problem('image_mismatch', 'Check image digests, platform and labels. Restore verified images and retry.') from error
    return records


def resolve_and_prepare(project, app, suites, root=ROOT, *, execution=False):
    selection = compatibility.resolve_root(project, app)
    if execution and 'M2T_RELEASE_PAIR_RUNNER' in os.environ:
        # B5 proves the installed legacy pair independently of normal m249 runs.
        try:
            if (suites != {'graphql'} or selection['magento'] != '2.4.9'
                    or root.parent.name != 'versions'
                    or os.environ['M2T_RELEASE_PAIR_RUNNER'] != catalog.read(root, 'php84')['ref']):
                raise ValueError
        except ValueError:
            raise Problem('invalid_release_pair', 'Restore the installed release pair or unset M2T_RELEASE_PAIR_RUNNER.') from None
        selection = dict(selection, runner='php84')
    counts = dict(pulled=0, built=0, reused=0)
    return selection, prepare(selection, suites, counts, root, execution=execution), counts


def suite_images(project, app, suite, root=ROOT):
    fingerprints = {}
    paths = {'composer.json': Path(app) / 'composer.json', 'composer.lock': Path(app) / 'composer.lock'}
    if suite in ('graphql', 'functional'):
        for name, key in [('dump.sql', 'M2T_GRAPHQL_DUMP'), ('env.php.template', 'M2T_GRAPHQL_TEMPLATE')]:
            if key in os.environ:
                paths[name] = Path(os.environ[key])
    for name, path in paths.items():
        source_path = project / path
        if source_path.resolve() != source_path or not source_path.is_file():
            raise Problem('invalid_input', f'Restore the regular selected {name} file and retry.')
        h = hashlib.sha256()
        with source_path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(chunk)
        fingerprints[name] = h.hexdigest()
    tools = {}
    if suite == 'functional':
        lock = compatibility.metadata(project, app, 'composer.lock')
        locked = lock.get('packages', []) + lock.get('packages-dev', [])
        packages = {p['name']: p['version'] for p in locked}
        names = ('magento/magento2-functional-testing-framework', 'codeception/codeception',
                 'codeception/module-webdriver', 'php-webdriver/webdriver')
        if len(packages) != len(locked) or any(not re.fullmatch(r'\d+\.\d+\.\d+', packages.get(key, '')) for key in names):
            raise Problem('missing_tools', 'Restore the locked Functional development tools.')
        tools = {'functional': {key: packages[key] for key in names}}
    selection, images, _ = resolve_and_prepare(project, app, {suite}, root, execution=True)
    policy = compatibility.document(compatibility.POLICY.read_bytes())
    row = next(p for p in policy['profiles'] if p['id'] == selection['profile'])
    roles = catalog.requirements(selection, {suite})
    roles['composer'] = row['composer']
    versions = {role: policy['variants'][role][name] for role, name in roles.items()}
    return dict(selection=selection, images=images, versions=versions, **tools,
                package=str(root), inputs=fingerprints, heap=os.environ.get('M2T_SEARCH_HEAP') or '128m')


if __name__ == '__main__':
    try:
        runtime = suite_images(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
        images = runtime['images']
        print(json.dumps(runtime, separators=(',', ':')))
        print(images['runner']['ref'], images['runner']['id'],
              *(images.get(role, {}).get('ref', '') for role in ('db', 'amqp', 'cache')))
    except Problem as error:
        sys.exit(f'm2t: {error}')
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        sys.exit('m2t: Restore the verified compatibility policy and retry.')
