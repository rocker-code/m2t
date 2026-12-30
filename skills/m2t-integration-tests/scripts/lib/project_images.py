"""Select and prepare verified images without starting a project runtime."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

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
            return installed(root, roles)
        return source(root, roles)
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
    docker(['pull', '--quiet', '--platform', PLATFORM, '--', ref], 900, 'download_failed',
           f'Cannot download {role}. Check Docker and network access, then retry m2t init.')
    return inspect(ref), 'pulled'


def prepare(selection, suites, counts, root=ROOT):
    """Return verified role records. Update progress only after verification."""
    planned = targets(selection, suites, root)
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


def resolve_and_prepare(project, app, suites, root=ROOT):
    selection = compatibility.resolve_root(project, app)
    counts = dict(pulled=0, built=0, reused=0)
    return selection, prepare(selection, suites, counts, root), counts
