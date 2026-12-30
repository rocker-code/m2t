"""Resolve effective search settings without changing sandbox identity or storage."""

import hashlib
import json
import os
import re
import subprocess

MINIMUM = 'ghcr.io/rocker-code/m2t-opensearch'
SOURCE = 'https://github.com/rocker-code/m2t'
DIGEST = r'sha256:[a-f0-9]{64}'
RECIPE = r'[0-9]+\.[0-9]+\.[0-9]+-m2t\.[0-9]+'
RECIPE_FILES = ('Dockerfile', 'archive.sha512', 'opensearch.yml', 'recipe-version')


def preflight(environment):
    for key in ('M2T_SEARCH_IMAGE', 'M2T_SEARCH_PROFILE'):
        if environment.get(key):
            raise ValueError(f'{key} is obsolete; unset it to use packaged OpenSearch Minimum')
    heap = environment.get('M2T_SEARCH_HEAP') or '128m'
    if not re.fullmatch(r'[1-9][0-9]*[kKmMgGtT]?', heap):
        raise ValueError('M2T_SEARCH_HEAP must be a positive JVM size such as 128m or 1g')
    platform = docker('version', '--format', '{{.Server.Os}}/{{.Server.Arch}}', timeout=15).lower()
    if platform not in ('linux/amd64', 'linux/x86_64'):
        raise ValueError('OpenSearch Minimum requires a Linux amd64 Docker server; use a supported Docker context')
    return heap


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


class DockerExecutionError(OSError):
    """Docker could not execute; this is distinct from missing local evidence."""


def docker(*args, timeout=None):
    try:
        result = subprocess.run(['docker', *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, check=False, timeout=timeout)
    except OSError as error:
        raise DockerExecutionError('Docker search operation unavailable') from error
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
    docker('pull', '--quiet', '--platform', 'linux/amd64', '--', reference, timeout=900)
    return inspect_image(reference)


def published(reference):
    return isinstance(reference, str) and re.fullmatch(re.escape(MINIMUM) + '@' + DIGEST, reference) is not None


def minimum(skill, source):
    # The CLI passes scripts/..; resolve it before finding the package metadata.
    skill = skill.resolve()
    installation = skill.parent.parent
    if not source and (os.path.lexists(installation / 'manifest.json')
                       or os.path.lexists(installation / 'search-image')
                       or re.fullmatch('[0-9a-f]{40}-[0-9a-f]{64}', installation.name)):
        from image_catalog import acquire
        try:
            return acquire(installation, 'opensearch3')
        except ValueError as error:
            raise ValueError('cannot verify Minimum OpenSearch image; check Docker access and install the matching M2T release') from error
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
        raise ValueError('cannot verify Minimum OpenSearch image; check Docker access and install the matching M2T release') from error


def resolve(skill, source=None):
    heap = preflight(os.environ)
    if 'M2T_SUITE_RUNTIME' in os.environ:
        selected = json.loads(os.environ['M2T_SUITE_RUNTIME'])['images']['search']
        reference = selected['ref']
        image = inspect_image(reference)
        if image['Id'] != selected['id']:
            raise ValueError('Selected OpenSearch image changed; retry m2t init')
    else:
        reference, image = minimum(skill, source)
    return {
        'reference': reference,
        'image_id': image['Id'],
        'manifests': sorted(ref for ref in (image.get('RepoDigests') or []) if published(ref)),
        'heap': heap,
        'cpus': 2,
    }


def jvm_options(heap):
    return f'-Xms{heap} -Xmx{heap} -XX:ActiveProcessorCount=2'
