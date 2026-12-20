#!/usr/bin/env python3
"""User-scoped m2t distribution. Only GitHub CLI's existing credentials are used."""
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import subprocess
import tempfile

REPO = 'rocker-code/m2t'
PREFIX = 'skills/m2t-integration-tests/'
IMAGE = 'ghcr.io/rocker-code/m2t-runner'
SEARCH_IMAGE = 'ghcr.io/rocker-code/m2t-opensearch'
SEARCH_RECIPE = 'search/recipe-version'
REQUIRED = {'SKILL.md', 'scripts/m2t', 'scripts/compose/instance.yaml',
            'scripts/lib/project.py', 'scripts/templates/env.php.template',
            'scripts/compose/graphql.yaml', 'scripts/compose/e2e.yaml',
            'scripts/lib/e2e.py', 'scripts/lib/e2e_inputs.py', 'scripts/lib/e2e_runtime.py'} | {
    'scripts/lib/' + name + '.sh' for name in
    'common cli worktree lock image vendor instance run_registry cmd_runs batch_manifest cmd_batch cmd_test cmd_unit cmd_exec cmd_hooks cmd_graphql cmd_down cmd_reset cmd_status cmd_gc'.split()
}


def run(*args):
    # Never echo process arguments or captured credential-bearing responses on error.
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f'{args[0]} {args[1]} failed; check existing GitHub/GHCR access and retry')
    return result.stdout


def api(path):
    return json.loads(run('gh', 'api', 'repos/' + REPO + '/' + path))


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def payload(revision):
    tree = api('git/trees/' + revision + '?recursive=1')
    if tree.get('truncated') is not False or tree.get('sha') != revision:
        # GitHub's tree SHA differs from commit SHA: validate the tree via the commit below.
        commit = api('git/commits/' + revision)
        if tree.get('truncated') is not False or tree.get('sha') != commit.get('tree', {}).get('sha'):
            raise RuntimeError('incomplete or unexpected Git tree')
    files = {}
    for item in tree['tree']:
        name = item['path']
        if not name.startswith(PREFIX):
            continue
        relative = name[len(PREFIX):]
        if item['type'] == 'tree':
            continue
        if (not relative or PurePosixPath(relative).as_posix() != relative
                or any(part in ('', '.', '..') for part in relative.split('/'))
                or item['type'] != 'blob' or item['mode'] not in ('100644', '100755')):
            raise RuntimeError('unsafe skill resource: ' + name)
        if relative in files:
            raise RuntimeError('duplicate skill resource')
        files[relative] = item
    if not REQUIRED <= files.keys():
        raise RuntimeError('package is missing required skill resources')
    return files


def runner(revision=None):
    tag = IMAGE + (':sha-' + revision[:7] if revision else ':latest')
    print('m2t: pulling runner ' + tag, flush=True)
    if subprocess.run(['docker', 'pull', tag]).returncode:
        raise RuntimeError('docker pull failed; check GHCR access/publication and retry')
    details = json.loads(run('docker', 'image', 'inspect', tag))[0]
    labels = details.get('Config', {}).get('Labels') or {}
    image_revision = labels.get('org.opencontainers.image.revision')
    if not isinstance(image_revision, str) or not re.fullmatch(r'[0-9a-f]{40}', image_revision):
        raise RuntimeError('runner has no valid package revision')
    if revision is not None and image_revision != revision:
        raise RuntimeError('runner revision does not match package; wait for publication and retry')
    digests = sorted(d for d in details.get('RepoDigests', [])
                     if re.fullmatch(re.escape(IMAGE) + r'@sha256:[0-9a-f]{64}', d))
    if not digests:
        raise RuntimeError('runner has no immutable GHCR digest')
    return image_revision, digests[0], labels


def paired_search(stage, files, labels):
    image = labels.get('m2t.search.image')
    recipe = labels.get('m2t.search.recipe')
    if SEARCH_RECIPE not in files:
        if image is not None or recipe is not None:
            raise RuntimeError('runner search metadata has no matching package recipe')
        return None
    expected = (stage / PREFIX / SEARCH_RECIPE).read_text(encoding='ascii')
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-m2t\.[0-9]+\n', expected):
        raise RuntimeError('invalid search recipe in package')
    if recipe != expected.rstrip('\n'):
        raise RuntimeError('runner search recipe does not match package')
    if not isinstance(image, str) or not re.fullmatch(re.escape(SEARCH_IMAGE) + r'@sha256:[0-9a-f]{64}', image):
        raise RuntimeError('runner has no valid immutable search image')
    return {'recipe': recipe, 'image': image}


def check_link(path, target):
    if os.path.lexists(path) and (not path.is_symlink() or os.readlink(path) != str(target)):
        raise RuntimeError(f'conflicting destination: {path}; inspect and move/remove this legacy entry manually, then retry')


def validate_version(version, manifest):
    if version.is_symlink() or not version.is_dir():
        raise RuntimeError('conflicting version directory: ' + str(version))
    if (version / 'manifest.json').is_symlink() or json.loads((version / 'manifest.json').read_text()) != manifest:
        raise RuntimeError('conflicting version manifest: ' + str(version))
    expected = set(manifest['files']) | {'manifest.json', 'runner-image'}
    if 'search' in manifest:
        expected.add('search-image')
    official_dirs = {parent for name in expected for parent in PurePosixPath(name).parents}
    actual = set()
    for path in version.rglob('*'):
        if path.is_symlink():
            raise RuntimeError('link in immutable version: ' + str(path))
        relative = PurePosixPath(path.relative_to(version).as_posix())
        if path.is_dir():
            cache_directory = (relative.as_posix().startswith(PREFIX)
                               and relative.name == '__pycache__'
                               and relative.parent in official_dirs)
            if relative not in official_dirs and not cache_directory:
                raise RuntimeError('unexpected directory in immutable version: ' + str(relative))
            continue
        if path.is_file():
            # Only untracked, regular Python bytecode caches inside package directories
            # may survive reuse. Official resources are always checked against the manifest.
            if (relative.as_posix() not in expected
                    and relative.as_posix().startswith(PREFIX)
                    and relative.parent.name == '__pycache__'
                    and relative.parent.parent in official_dirs
                    and relative.name.endswith('.pyc')):
                continue
            actual.add(relative.as_posix())
        else:
            raise RuntimeError('non-regular resource in immutable version: ' + str(relative))
    if actual != expected:
        raise RuntimeError('immutable version contains unexpected/missing files')
    for name, identity in manifest['files'].items():
        path = version / name
        if blob(path.read_bytes()) != identity['sha'] or (path.stat().st_mode & 0o777) != identity['mode']:
            raise RuntimeError('immutable version content changed: ' + name)
    if (version / 'runner-image').read_text() != manifest['image'] + '\n':
        raise RuntimeError('immutable runner metadata changed')
    if 'search' in manifest and (version / 'search-image').read_text() != manifest['search']['image'] + '\n':
        raise RuntimeError('immutable search metadata changed')


def install(revision, mode):
    if revision is not None and not re.fullmatch('[0-9a-f]{40}', revision):
        raise RuntimeError('invalid package revision')
    for tool in ('gh', 'bash', 'docker', 'readlink', 'flock', 'sha256sum', 'realpath', 'timeout'):
        if not shutil.which(tool):
            raise RuntimeError('missing prerequisite: ' + tool)
    run('gh', 'auth', 'status')
    run('docker', 'info')
    run('docker', 'compose', 'version')
    home = Path.home()
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    if not data.is_absolute() or not config.is_absolute():
        raise RuntimeError('XDG paths must be absolute')
    root = data / 'm2t'
    if root.is_symlink():
        raise RuntimeError('installation root must not be a symlink: ' + str(root))
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    lock_path = root / 'install.lock'
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        print('m2t: waiting for installation lock', flush=True)
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = root / 'active'
        versions = root / 'versions'
        if os.path.lexists(versions) and (versions.is_symlink() or not versions.is_dir()):
            raise RuntimeError('conflicting versions directory')
        versions.mkdir(exist_ok=True)
        if os.path.lexists(active):
            if not active.is_symlink():
                raise RuntimeError('conflicting active destination: ' + str(active))
            old = os.readlink(active)
            if not re.fullmatch(r'versions/[0-9a-f]{40}-[0-9a-f]{64}', old) or not (root / old / 'manifest.json').is_file():
                raise RuntimeError('unmanaged active destination: ' + str(active))
        links = {
            home / '.local/bin/m2t': active / 'skills/m2t-integration-tests/scripts/m2t',
            config / 'opencode/skills/m2t-integration-tests': active / 'skills/m2t-integration-tests',
            home / '.codex/skills/m2t-integration-tests': active / 'skills/m2t-integration-tests',
        }
        for path, target in links.items():
            check_link(path, target)
        revision, digest, labels = runner(revision)
        print('m2t: verifying complete package ' + revision, flush=True)
        files = payload(revision)
        manifest = {'revision': revision, 'image': digest, 'files': {
            PREFIX + name: {'sha': item['sha'], 'mode': 0o755 if item['mode'] == '100755' else 0o644}
            for name, item in files.items()}}
        version = versions / (revision + '-' + digest.split(':')[-1])
        with tempfile.TemporaryDirectory(prefix='.stage-', dir=root) as temporary:
            stage = Path(temporary)
            for name, item in files.items():
                resource = api('git/blobs/' + item['sha'])
                if resource.get('encoding') != 'base64':
                    raise RuntimeError('invalid blob encoding: ' + name)
                content = base64.b64decode(''.join(resource['content'].split()), validate=True)
                if blob(content) != item['sha'] or len(content) != item['size']:
                    raise RuntimeError('corrupted/incomplete blob: ' + name)
                path = stage / PREFIX / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                path.chmod(manifest['files'][PREFIX + name]['mode'])
            search = paired_search(stage, files, labels)
            if search is not None:
                manifest['search'] = search
                (stage / 'search-image').write_text(search['image'] + '\n')
            (stage / 'manifest.json').write_text(json.dumps(manifest, sort_keys=True) + '\n')
            (stage / 'runner-image').write_text(digest + '\n')
            validate_version(stage, manifest)
            run(str(stage / PREFIX / 'scripts/m2t'), '--help')
            if os.path.lexists(version):
                validate_version(version, manifest)
            else:
                os.rename(stage, version)
                stage.mkdir()  # TemporaryDirectory still owns an empty staging path.
        created = []
        # Unique owned path: a killed updater must not block a future activation.
        pointer = root / ('.active-' + secrets.token_hex(12))
        try:
            for path, target in links.items():
                check_link(path, target)
                path.parent.mkdir(parents=True, exist_ok=True)
                if not os.path.lexists(path):
                    path.symlink_to(target)
                    created.append(path)
            # Recheck all destinations before the single activation point.
            for path, target in links.items():
                check_link(path, target)
            if os.path.lexists(pointer):
                raise RuntimeError('conflicting activation staging link: ' + str(pointer))
            pointer.symlink_to('versions/' + version.name)
            os.replace(pointer, active)
        except BaseException:
            if pointer.is_symlink() and os.readlink(pointer) == 'versions/' + version.name:
                pointer.unlink()
            for path in created:
                if path.is_symlink() and os.readlink(path) == str(links[path]):
                    path.unlink()
            raise
        print(f'm2t: {mode} complete; package {revision}\nm2t: runner {digest}')
        if 'search' in manifest:
            print('m2t: search ' + manifest['search']['image'])
        print('m2t: command ' + str(home / '.local/bin/m2t'))
        if str(home / '.local/bin') not in os.environ.get('PATH', '').split(os.pathsep):
            print('m2t: add to your shell: export PATH="$HOME/.local/bin:$PATH"')
        print('m2t: start a new OpenCode/Codex session to discover the global skill')
        print('m2t: M2T_RUNNER_IMAGE remains a runtime override; it was not saved or changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    channel = parser.add_mutually_exclusive_group(required=True)
    channel.add_argument('--revision')
    channel.add_argument('--latest', action='store_true',
                         help='pull latest and install the package at its exact image revision')
    parser.add_argument('--mode', choices=('install', 'update'), required=True)
    args = parser.parse_args()
    try:
        install(args.revision, args.mode)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, 'm2t: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
