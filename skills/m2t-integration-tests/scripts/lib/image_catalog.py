"""Read verified installed metadata and verify runtime image identities."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import search_runtime as runtime

BROWSER = 'docker.io/selenium/standalone-chromium@sha256:261c996ee21706823719c9950ba7653752bd8eda9098a155802d4698bd9a412c'
BROWSER_CONFIG = 'sha256:a3a4136e66fa3ca23ce5f67ae89bf788c81a7bd42930bfd293b904fa8cdd705b'
BROWSER_VERSION = '156.0.8078.149'


def requirements(selection, suites):
    roles = {'runner': selection['runner']}
    functional = any(suite in suites for suite in ('graphql', 'rest', 'soap', 'functional'))
    if 'integration' in suites or functional:
        for role in ('db', 'search', 'amqp'):
            roles[role] = selection['services'][role]
    if functional:
        roles['cache'] = selection['services']['cache']
    return roles


def regular(package, name):
    path = package / name
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.resolve() != path
            or not 0 < info.st_size <= 2 * 1024 * 1024):
        raise ValueError('invalid installed file')
    return path.read_bytes()


def metadata(package):
    raw = regular(package, 'manifest.json')
    if regular(package, 'manifest.sha256') != (hashlib.sha256(raw).hexdigest() + '\n').encode():
        raise ValueError('invalid manifest checksum')
    manifest = json.loads(raw)

    def checked(name):
        data = regular(package, name)
        if manifest['files'][name] != dict(size=len(data), mode=0o644, sha256=hashlib.sha256(data).hexdigest()):
            raise ValueError('invalid installed inventory')
        return data

    # Use this release's verifier, never one from PATH, another active version or a checkout.
    checked('distribution.py')
    dist = runpy.run_path(str(package / 'distribution.py'))
    pair = dist['identity'](manifest['version'], manifest['revision'], manifest['image'], manifest['search']['image'])
    if (dist['parse'](raw) != manifest or not re.fullmatch('[0-9a-f]{64}', manifest['package_sha256'])
            or package.name != pair['revision'] + '-' + pair['runner'].split(':')[-1]
            or manifest['files'].keys() != dist['PACKAGE_MODES'].keys()):
        raise ValueError('invalid installed identity')
    for kind in ('runner', 'search'):
        if regular(package, kind + '-image') != (pair[kind] + '\n').encode():
            raise ValueError('invalid installed pair')
    prefix = dist['PREFIX']
    checked(prefix + 'scripts/lib/image_catalog.py')
    files = {name: checked(name) for name in (dist['CATALOG'], prefix + 'scripts/lib/compatibility.json')}
    images = dist['verified_catalog'](pair, files)['images']
    for name in runtime.RECIPE_FILES:
        checked(prefix + 'search/' + name)
    recipe = runtime.recipe_inputs(package / prefix / 'search')
    if manifest['search']['recipe'] != recipe[0]:
        raise ValueError('invalid installed recipe')
    return pair, images, recipe


def read(package, image_id):
    """Return {ref, platform} without contacting Docker."""
    try:
        return metadata(package)[1][image_id]
    except (ValueError, TypeError, AttributeError, KeyError, OSError, IndexError) as error:
        raise ValueError('invalid installed image metadata; restore a verified M2T version') from error


def minimum_labels(inputs):
    recipe, tree, checksum = inputs
    return {
        'm2t.kind': 'opensearch-minimum', 'org.opencontainers.image.version': recipe,
        'm2t.search.recipe-tree': tree, 'm2t.opensearch.upstream.sha512': checksum,
        'm2t.opensearch.upstream.version': recipe.split('-')[0],
    }


def release_labels(pair, inputs, image_id):
    if image_id in ('php83', 'php84', 'php85'):
        return {
            'm2t.kind': 'runner', 'm2t.variant': image_id,
            'org.opencontainers.image.version': pair['version'],
            'org.opencontainers.image.revision': pair['revision'],
            'm2t.search.image': pair['search'], 'm2t.search.recipe': inputs[0],
        }
    return minimum_labels(inputs) if image_id == 'opensearch3' else {}


def aliases(ref):
    # Docker familiar names omit the default registry and official library.
    return {ref, ref.removeprefix('docker.io/'), ref.removeprefix('docker.io/library/')}


def verify(image, ref, wanted):
    if ref == BROWSER:
        # Classic Docker reports the config ID; the containerd image store
        # reports the exact platform manifest which binds that config.
        manifest = ref.split('@')[1]
        if image['Id'] != BROWSER_CONFIG and not (
                image['Id'] == manifest and image.get('Descriptor', {}).get('digest') == manifest):
            raise ValueError('unexpected browser image')
    if (not re.fullmatch(runtime.DIGEST, image['Id'])
            or image['Os'] != 'linux' or image['Architecture'] != 'amd64'):
        raise ValueError('unexpected image platform or ID')
    if '@' in ref and (not isinstance(image['RepoDigests'], list)
                       or not aliases(ref).intersection(image['RepoDigests'])):
        raise ValueError('unexpected repository digest')
    if wanted:
        labels = image['Config']['Labels']
        if (not re.fullmatch('[a-f0-9]{40}', labels['org.opencontainers.image.revision'])
                or labels['org.opencontainers.image.source'] != runtime.SOURCE
                or any(labels.get(k) != v for k, v in wanted.items())):
            raise ValueError('unexpected image identity')


def acquire(package, image_id):
    try:
        pair, images, inputs = metadata(package)
        ref = images[image_id]['ref']
        image = runtime.local_or_pull(ref, allow_pull=True)
        verify(image, ref, release_labels(pair, inputs, image_id))
        return ref, image
    except (RuntimeError, OSError, ValueError, TypeError, KeyError, AttributeError,
            IndexError, subprocess.TimeoutExpired) as error:
        raise ValueError('image verification failed; check Docker and network access or restore a verified M2T version') from error


if __name__ == '__main__':
    try:
        root = Path(sys.argv[1])
        if sys.argv[2] == '--runner':
            reference, inspected = acquire(root, 'php84')
            print(reference, inspected['Id'])
        elif sys.argv[2] == '--version':
            print(metadata(root)[0]['version'])
        else:
            print(json.dumps(read(root, sys.argv[2])))
    except Exception:
        sys.exit(78)
