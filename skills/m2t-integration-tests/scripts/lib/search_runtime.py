"""Resolve effective search settings without changing sandbox identity or storage."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

STOCK = 'opensearchproject/opensearch:3'
FULL = 'opensearchproject/opensearch@sha256:ffa260e43be96b49144fb7ececbb135c3fd7081567adc781c49ec9232ce1e47f'
MINIMUM = 'ghcr.io/rocker-code/m2t-opensearch'
SOURCE = 'https://github.com/rocker-code/m2t'
DIGEST = r'sha256:[a-f0-9]{64}'
RECIPE = r'[0-9]+\.[0-9]+\.[0-9]+-m2t\.[0-9]+'
RECIPE_FILES = ('Dockerfile', 'archive.sha512', 'opensearch.yml', 'recipe-version')


def request(environment, platform=None, legacy=None):
    image = environment.get('M2T_SEARCH_IMAGE') or ''
    selector = environment.get('M2T_SEARCH_PROFILE') or ''
    heap = environment.get('M2T_SEARCH_HEAP') or ''
    if heap and not re.fullmatch(r'[0-9]+[kKmMgGtT]?', heap):
        raise ValueError('M2T_SEARCH_HEAP must be a JVM size such as 128m or 1g')
    if image:
        # Accept a Docker reference as one opaque argument. Environment and
        # mapping labels are written as JSON, never evaluated as shell text.
        return {'profile': 'custom', 'reference': image, 'heap': heap or '512m', 'cpus': None}
    if selector not in ('', 'auto', 'full'):
        raise ValueError('M2T_SEARCH_PROFILE must be auto or full')
    if not selector and legacy is not None:
        settings = {**legacy, 'profile': 'legacy'}
        if heap and heap != legacy['heap']:
            old = legacy['heap']
            startup = legacy['jvm_options'].split()
            for flag in ('-Xms', '-Xmx'):
                if startup.count(flag + old) != 1:
                    raise ValueError('cannot change heap on an unverified legacy JVM configuration')
                startup[startup.index(flag + old)] = flag + heap
            settings.update(heap=heap, jvm_options=' '.join(startup))
        return settings
    if platform not in ('linux/amd64', 'linux/x86_64'):
        return {'profile': 'stock', 'reference': STOCK, 'heap': heap or '512m', 'cpus': None}
    if selector == 'full':
        return {'profile': 'full', 'reference': FULL, 'heap': heap or '256m', 'cpus': 2}
    return {'profile': 'minimum', 'heap': heap or '128m', 'cpus': 2}


def git_object(kind, data):
    return hashlib.sha1(f'{kind} {len(data)}\0'.encode() + data).digest()


def recipe_inputs(directory):
    # Match the Git tree identity used by the tag release. These are regular
    # tracked 0644 files (also delivered as verified skill blobs).
    tree = b''.join(
        b'100644 ' + name.encode() + b'\0' + git_object('blob', (directory / name).read_bytes())
        for name in RECIPE_FILES
    )
    version = (directory / 'recipe-version').read_text(encoding='ascii').strip()
    checksum = (directory / 'archive.sha512').read_text(encoding='ascii').split()[0]
    if not re.fullmatch(RECIPE, version) or not re.fullmatch(r'[a-f0-9]{128}', checksum):
        raise ValueError('invalid shared OpenSearch recipe inputs')
    return version, git_object('tree', tree).hex(), checksum


def docker(*args, timeout=None):
    result = subprocess.run(['docker', *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, check=False, timeout=timeout)
    if result.returncode:
        raise RuntimeError('Docker search operation failed')
    return result.stdout.strip()


def inspect_image(reference):
    images = json.loads(docker('image', 'inspect', '--', reference, timeout=15))
    if not isinstance(images, list) or len(images) != 1:
        raise ValueError('unverifiable search image')
    image = images[0]
    if not re.fullmatch(DIGEST, image.get('Id', '')):
        raise ValueError('missing immutable search image ID')
    return image


def local_or_pull(reference, *, allow_pull):
    try:
        return inspect_image(reference)
    except RuntimeError:
        if not allow_pull:
            raise
    docker('pull', '--quiet', '--', reference)
    return inspect_image(reference)


def published(reference):
    return isinstance(reference, str) and re.fullmatch(re.escape(MINIMUM) + '@' + DIGEST, reference) is not None


def minimum(skill, source):
    directory = skill / 'search'
    version, tree, checksum = recipe_inputs(directory)
    wanted = {
        'org.opencontainers.image.source': SOURCE,
        'org.opencontainers.image.version': version,
        'm2t.kind': 'opensearch-minimum',
        'm2t.opensearch.upstream.sha512': checksum,
        'm2t.search.recipe-tree': tree,
    }
    try:
        if source:
            reference = 'm2t-opensearch:' + tree
            try:
                image = inspect_image(reference)
            except RuntimeError:
                docker('build', '--quiet', '--platform', 'linux/amd64',
                       '--label', 'm2t.search.recipe-tree=' + tree, '-t', reference, str(directory))
                image = inspect_image(reference)
        elif (skill.parent.parent / 'manifest.json').exists():
            installation = skill.parent.parent
            reference = (installation / 'search-image').read_text(encoding='ascii').strip()
            manifest = json.loads((installation / 'manifest.json').read_text(encoding='utf-8'))
            if not published(reference) or manifest.get('search') != {'recipe': version, 'image': reference}:
                raise ValueError('installed search digest does not match the search recipe')
            image = local_or_pull(reference, allow_pull=True)
        else:
            tag = MINIMUM + ':' + version
            image = local_or_pull(tag, allow_pull=True)
            matches = [ref for ref in image.get('RepoDigests', []) if published(ref)]
            if len(matches) != 1:
                raise ValueError('skill search recipe has no unambiguous GHCR digest')
            reference = matches[0]
            if inspect_image(reference)['Id'] != image['Id']:
                raise ValueError('skill search tag and digest resolve to different content')

        labels = image.get('Config', {}).get('Labels') or {}
        if image.get('Os') != 'linux' or image.get('Architecture') != 'amd64':
            raise ValueError('Minimum image is not Linux amd64')
        if any(labels.get(key) != value for key, value in wanted.items()):
            raise ValueError('OpenSearch image provenance does not match this skill recipe')
        return reference, image
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        raise ValueError('cannot verify Minimum OpenSearch image; install the matching release or select Full') from error


def resolve(skill, source=None, *, legacy=None, environment=None):
    environment = os.environ if environment is None else environment
    settings = request(environment, legacy=legacy)
    # Only stock/managed requests need a platform query. Reject invalid
    # effective settings independently of the daemon's availability.
    if settings['profile'] == 'stock':
        platform = docker('version', '--format', '{{.Server.Os}}/{{.Server.Arch}}', timeout=15).lower()
        if not re.fullmatch(r'[a-z0-9_]+/[a-z0-9_]+', platform):
            raise ValueError('cannot determine Docker server platform')
        settings = request(environment, platform, legacy)
    profile = settings['profile']
    if profile == 'legacy':
        return settings
    if profile == 'minimum':
        reference, image = minimum(skill, source)
    else:
        reference = settings['reference']
        image = local_or_pull(reference, allow_pull=True)
    heap = settings['heap']
    startup = f'-Xms{heap} -Xmx{heap}'
    if profile == 'minimum':
        startup += ' -XX:ActiveProcessorCount=2'
    return {
        **settings,
        'policy': 1,
        'reference': reference,
        'image_id': image['Id'],
        'manifest_identity': sorted(image.get('RepoDigests') or []),
        'jvm_options': startup,
    }
