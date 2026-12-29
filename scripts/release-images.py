#!/usr/bin/env python3
"""Publish/check the OCI pair for runner-image.yml. Never promote an unproved pair."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distribution as dist
import package_release

RUNNER = dist.RUNNER
SEARCH = dist.SEARCH
SOURCE = 'https://github.com/rocker-code/m2t'
RECIPE = Path('skills/m2t-integration-tests/search')
LAYOUTS = Path('release-images')
DIGEST = r'sha256:[0-9a-f]{64}'
REVISION = r'[0-9a-f]{40}'
VERSION = dist.VERSION


def version_key(value):
    match = re.fullmatch(VERSION, value)
    if not dist.valid_version(value):
        raise ValueError('release version is not an image-compatible semantic version')
    major, minor, patch, suffix = match.groups()
    prerelease = []
    for piece in suffix.split('.') if suffix else ():
        if piece.isdecimal():
            if len(piece) > 1 and piece.startswith('0'):
                raise ValueError('invalid numeric prerelease identifier')
            prerelease.append((0, int(piece)))
        else:
            prerelease.append((1, piece))
    return int(major), int(minor), int(patch), suffix is None, tuple(prerelease)


def output(name, value):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as handle:
        print(f'{name}={value}', file=handle)


def current_release():
    ref = os.environ.get('GITHUB_REF', '')
    if (os.environ.get('GITHUB_EVENT_NAME') != 'push'
            or os.environ.get('GITHUB_REPOSITORY') != 'rocker-code/m2t'
            or not ref.startswith('refs/tags/v')):
        raise ValueError('release stages require a version-tag push in rocker-code/m2t')
    version = ref.removeprefix('refs/tags/v')
    version_key(version)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if not re.fullmatch(REVISION, revision):
        raise ValueError('release checkout has no full revision')
    return version, revision


def inspect(ref, field, *, missing_ok=False):
    result = subprocess.run(
        ['docker', 'buildx', 'imagetools', 'inspect', '--format', '{{json .' + field + '}}', ref],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if missing_ok and result.returncode and result.stderr.strip() == f'ERROR: {ref}: not found':
        return None
    if result.returncode:
        raise ValueError(f'cannot resolve OCI {field} for {ref}; check registry access')
    return json.loads(result.stdout)


def digest_reference(repository, manifest):
    digest = manifest.get('digest')
    if not isinstance(digest, str) or not re.fullmatch(DIGEST, digest):
        raise ValueError(f'invalid OCI digest for {repository}')
    return repository + '@' + digest


def resolve(tag):
    info = inspect(tag, 'Manifest', missing_ok=True)
    return digest_reference(tag.rsplit(':', 1)[0], info) if info else None


def image_labels(ref):
    config = inspect(ref, 'Image')
    if config.get('os') != 'linux' or config.get('architecture') != 'amd64':
        raise ValueError(f'published image is not Linux amd64: {ref}')
    return config.get('config', {}).get('Labels') or {}


def check_labels(ref, wanted):
    labels = image_labels(ref)
    if any(labels.get(name) != value for name, value in wanted.items()):
        raise ValueError(f'conflicting content at immutable release coordinate: {ref}')
    return labels


def stage(kind, existing, context, dockerfile, labels, tag):
    # The preparation job has read-only registry access. Retain the entire
    # index, including attestations, across jobs and retries. Never rebuild
    # on recovery: even an identical recipe can yield a different digest.
    layout = LAYOUTS / kind
    if existing:
        subprocess.run(['skopeo', 'copy', '--all', '--preserve-digests',
                        'docker://' + existing, f'oci:{layout}'], check=True)
    else:
        # BuildKit derives statement subjects from the name, even for local OCI output.
        options = [option for name, value in labels.items() for option in ('--label', f'{name}={value}')]
        if kind in dist.RUNNERS:
            options.extend(['--build-arg', 'PHP_MINOR=' + dist.RUNNERS[kind]])
        subprocess.run(
            ['docker', 'buildx', 'build', '--platform', 'linux/amd64',
             '--file', str(dockerfile), '--tag', tag, '--output', f'type=oci,dest={layout},tar=false',
             '--provenance=mode=max', '--sbom=true', *options, str(context)],
            check=True,
        )


def attach(ref, tags, guard):
    # Preserve the original OCI index (including attached SBOM and provenance).
    # A known missing tag can be created, but a conflicting one is never written.
    for tag in tags:
        existing = resolve(tag)
        if existing is None:
            guard()
            subprocess.run(['docker', 'buildx', 'imagetools', 'create', '-t', tag, ref], check=True)
        elif existing != ref:
            raise ValueError(f'conflicting immutable tag: {tag}')
        if resolve(tag) != ref:
            raise ValueError(f'published tag did not retain exact digest: {tag}')


def amd64_attestation(data):
    if not isinstance(data, dict):
        return {}
    # Buildx flattens the result for a single platform. A platform map must
    # explicitly contain amd64, even if the expected predicate appears elsewhere.
    if any('/' in key for key in data):
        data = data.get('linux/amd64')
    return data if isinstance(data, dict) else {}


def has_slsa_provenance(predicate):
    if not isinstance(predicate, dict):
        return False
    # BuildKit can emit either SLSA v0.2 or v1.
    if 'buildDefinition' in predicate or 'runDetails' in predicate:
        definition = predicate.get('buildDefinition')
        details = predicate.get('runDetails')
        if not isinstance(definition, dict) or not isinstance(details, dict):
            return False
    else:
        definition = details = predicate
    build_type = definition.get('buildType')
    builder = details.get('builder')
    return (isinstance(build_type, str) and bool(build_type)
            and isinstance(builder, dict) and isinstance(builder.get('id'), str))


def runtime_descriptor(manifest):
    children = manifest.get('manifests', [])
    runtime = [child for child in children
               if child.get('platform') == {'architecture': 'amd64', 'os': 'linux'}]
    if len(runtime) != 1 or len(children) < 2:
        raise ValueError('Minimum publication requires one Linux amd64 manifest and attestations')
    runtime_digest = runtime[0]['digest']
    for child in children:
        metadata = child.get('annotations', {})
        # A nested index can introduce platforms not covered by this check.
        if child.get('mediaType') not in ('application/vnd.oci.image.manifest.v1+json',
                                         'application/vnd.docker.distribution.manifest.v2+json'):
            raise ValueError('unexpected or unbound Minimum manifest in index')
        if child in runtime:
            if 'vnd.docker.reference.digest' in metadata or 'com.docker.reference.digest' in metadata:
                raise ValueError('unexpected or unbound Minimum manifest in index')
            continue
        if (metadata.get('vnd.docker.reference.type') != 'attestation-manifest'
                or metadata.get('vnd.docker.reference.digest') != runtime_digest
                or metadata.get('com.docker.reference.digest', runtime_digest) != runtime_digest):
            raise ValueError('unexpected or unbound Minimum manifest in index')
    return runtime[0]


def check_attestations(sbom, provenance):
    packages = sbom.get('packages') if isinstance(sbom, dict) else None
    if (not isinstance(packages, list) or not packages
            or not all(isinstance(package, dict) and isinstance(package.get('SPDXID'), str)
                       and package['SPDXID'].startswith('SPDXRef-') for package in packages)
            or not has_slsa_provenance(provenance.get('SLSA'))):
        raise ValueError('image SBOM or provenance unavailable')


def check_subjects(statement, runtime_digest):
    subjects = statement.get('subject')
    if not isinstance(subjects, list) or not subjects:
        raise ValueError('missing attestation subjects')
    for subject in subjects:
        if (not isinstance(subject, dict) or not isinstance(subject.get('name'), str)
                or not subject['name'].strip() or not isinstance(subject.get('digest'), dict)
                or subject['digest'].get('sha256') != runtime_digest.removeprefix('sha256:')):
            raise ValueError('attestation subject does not identify the runtime manifest')


def search_manifest(root):
    ref = digest_reference(SEARCH, runtime_descriptor(inspect(root, 'Manifest')))
    sbom = amd64_attestation(inspect(root, 'SBOM')).get('SPDX')
    provenance = amd64_attestation(inspect(root, 'Provenance'))
    check_attestations(sbom, provenance)
    return ref, sbom, provenance


class Image(NamedTuple):
    index: str
    runtime: str
    labels: dict
    config_digest: str
    sbom: dict
    provenance: dict


def local_image(kind, repository):
    """Check the exact OCI graph that will be copied."""
    layout = LAYOUTS / kind

    def blob(descriptor, *, layer=False):
        digest = descriptor['digest']
        if not re.fullmatch(DIGEST, digest):
            raise ValueError('invalid local image digest')
        path = layout / 'blobs' / 'sha256' / digest[7:]
        if path.is_symlink() or descriptor.get('size') != path.stat().st_size:
            raise ValueError('local image blob checksum mismatch or invalid size')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != digest[7:]:
                raise ValueError('local image blob checksum mismatch')
        if not layer:
            return dist.parse(path.read_bytes())

    root, = dist.parse((layout / 'index.json').read_bytes())['manifests']
    index = blob(root)
    runtime = runtime_descriptor(index)
    manifest = blob(runtime)
    config = blob(manifest['config'])
    if config.get('os') != 'linux' or config.get('architecture') != 'amd64':
        raise ValueError('local image is not Linux amd64')
    for layer in manifest['layers']:
        blob(layer, layer=True)
    sbom, provenance = None, {}
    for child in index['manifests']:
        if child == runtime:
            continue
        attestation = blob(child)
        blob(attestation['config'])
        for layer in attestation['layers']:
            statement = blob(layer)
            if statement['predicateType'] == 'https://spdx.dev/Document':
                check_subjects(statement, runtime['digest'])
                if sbom is not None:
                    raise ValueError('ambiguous SBOM')
                sbom = statement['predicate']
            elif statement['predicateType'].startswith('https://slsa.dev/provenance/'):
                check_subjects(statement, runtime['digest'])
                if provenance:
                    raise ValueError('ambiguous provenance')
                provenance['SLSA'] = statement['predicate']
            else:
                raise ValueError('unreviewed attestation')
    check_attestations(sbom, provenance)
    return Image(digest_reference(repository, root), digest_reference(repository, runtime),
                 config['config']['Labels'], manifest['config']['digest'], sbom, provenance)


def runner_tags(name, version, revision):
    prefix = '' if name == 'php84' else name + '-'
    return [f'{RUNNER}:{prefix}{version}', f'{RUNNER}:{prefix}sha-{revision[:7]}']


def runner_labels(name, version, revision, recipe, search):
    return {'org.opencontainers.image.source': SOURCE,
            'org.opencontainers.image.version': version,
            'org.opencontainers.image.revision': revision,
            'm2t.kind': 'runner', 'm2t.variant': name,
            'm2t.search.recipe': recipe, 'm2t.search.image': search}


def smoke(kind, image, revision):
    # Import the verified runtime from this layout, never a mutable registry tag.
    tag = f'm2t-smoke:{kind}-{revision}-{image.config_digest[7:23]}'
    subprocess.run(['skopeo', '--override-os', 'linux', '--override-arch', 'amd64', 'copy',
                    f'oci:{LAYOUTS / kind}', 'docker-daemon:' + tag], check=True)
    try:
        # Docker's containerd store exposes a manifest ID, while the classic
        # store exposes the config ID. Compare the imported config in both.
        imported = dist.parse(subprocess.check_output(['skopeo', 'inspect', '--raw', 'docker-daemon:' + tag]))
        dist.require(imported['config']['digest'] == image.config_digest)
        command = (['tests/search-image-smoke.sh', tag] if kind == 'search' else
                   ['tests/image-smoke.sh', tag, dist.RUNNERS[kind]])
        subprocess.run(command, check=True)
    finally:
        subprocess.run(['docker', 'image', 'rm', tag], check=True)


def prepare():
    version, revision = current_release()
    LAYOUTS.mkdir()
    recipe_version = (RECIPE / 'recipe-version').read_text().strip()
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-m2t\.[0-9]+', recipe_version):
        raise ValueError('invalid Minimum recipe version')
    source_tree = subprocess.check_output(['git', 'rev-parse', f'{revision}:{RECIPE}'], text=True).strip()
    upstream_sha = (RECIPE / 'archive.sha512').read_text().split()[0]
    if not re.fullmatch(REVISION, source_tree) or not re.fullmatch(r'[0-9a-f]{128}', upstream_sha):
        raise ValueError('invalid Minimum recipe inputs')
    search_labels = {
        'org.opencontainers.image.source': SOURCE,
        'org.opencontainers.image.version': recipe_version,
        'm2t.kind': 'opensearch-minimum',
        'm2t.opensearch.upstream.sha512': upstream_sha,
        'm2t.search.recipe-tree': source_tree,
    }
    search_tag = f'{SEARCH}:{recipe_version}'
    previous = resolve(search_tag)
    stage('search', previous, RECIPE, RECIPE / 'Dockerfile',
          dict(search_labels, **{'org.opencontainers.image.revision': revision}), search_tag)
    search = local_image('search', SEARCH)
    if (previous and previous != search.index) or not search_labels.items() <= search.labels.items():
        raise ValueError('conflicting Minimum candidate')
    built_revision = search.labels.get('org.opencontainers.image.revision', '')
    if not re.fullmatch(REVISION, built_revision):
        raise ValueError('Minimum image has no source revision')
    built_tree = subprocess.check_output(['git', 'rev-parse', f'{built_revision}:{RECIPE}'], text=True).strip()
    if built_tree != source_tree:
        raise ValueError('Minimum image source revision does not match its recipe tree')

    policy = subprocess.check_output(['git', 'show', revision + ':' + package_release.LIB + 'compatibility.json'])
    plan = package_release.image_plan(policy)
    smoke('search', search, revision)
    variants = {}
    for name in plan:
        if name in dist.UPSTREAM:
            image_labels(dist.UPSTREAM[name])
        if name not in dist.RUNNERS:
            continue
        labels = runner_labels(name, version, revision, recipe_version, search.runtime)
        tags = runner_tags(name, version, revision)
        existing = {ref for tag in tags if (ref := resolve(tag))}
        if len(existing) > 1:
            raise ValueError('immutable runner tags disagree')
        stage(name, next(iter(existing), None), Path('.'), Path('runner/Dockerfile'), labels, tags[0])
        runner = local_image(name, RUNNER)
        if (existing and runner.index not in existing) or not labels.items() <= runner.labels.items():
            raise ValueError('conflicting runner candidate')
        smoke(name, runner, revision)
        variants[name] = dict(index=runner.index, runtime=runner.runtime, config=runner.config_digest,
                              smoke=True, attestations=True)

    evidence = Path('release-evidence')
    evidence.mkdir(exist_ok=True)
    refs = {name: item['index'] for name, item in variants.items()}
    archive = package_release.build('.', evidence, version, revision, refs, search.runtime)
    pair = {'revision': revision, 'runner': refs['php84'], 'search': search.runtime, 'search_index': search.index,
            'package_sha256': dist.sha256(archive.read_bytes())}
    pair.update(recipe=recipe_version, runner_runtime=variants['php84']['runtime'], runner_config=variants['php84']['config'],
                variants=variants, search_smoke=True, upstream_sha512=upstream_sha,
                search_config=search.config_digest, search_revision=built_revision, recipe_tree=source_tree)
    (evidence / 'pair.json').write_text(json.dumps(pair, sort_keys=True) + '\n')


def candidate(runner, search, checksum):
    version, revision = current_release()
    pair = dist.identity(version, revision, runner, search)
    archive = Path('release-evidence') / f'm2t-{version}.tar.gz'
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > dist.MAX_PACKAGE:
        raise ValueError('missing or invalid release archive')
    data = archive.read_bytes()
    if dist.sha256(data) != checksum:
        raise ValueError('candidate checksum mismatch')
    return data, pair


def checked_package(data, pair, approved):
    files, manifest = dist.verify(data, pair, approved['package_sha256'])
    variants = approved['variants']
    refs = {name: item['index'] for name, item in variants.items()}
    dist.require(dist.verified_catalog(pair, files) == dist.catalog(pair, refs)
                 and manifest['recipe'] == approved['recipe']
                 and files[dist.PREFIX + 'search/archive.sha512'].decode().split()[0] == approved['upstream_sha512']
                 and approved['search_smoke'] is True
                 and variants['php84']['runtime'] == approved['runner_runtime']
                 and variants['php84']['config'] == approved['runner_config'])
    for item in variants.values():
        dist.require(item.keys() == {'index', 'runtime', 'config', 'smoke', 'attestations'}
                     and item['smoke'] is True and item['attestations'] is True)


def minimum_labels(pair):
    return {'org.opencontainers.image.source': SOURCE, 'm2t.kind': 'opensearch-minimum',
            'org.opencontainers.image.revision': pair['search_revision'],
            'org.opencontainers.image.version': pair['recipe'],
            'm2t.opensearch.upstream.sha512': pair['upstream_sha512'],
            'm2t.search.recipe-tree': pair['recipe_tree']}


def publish(approved, guard):
    version, revision = current_release()
    runner, search, index = approved['runner'], approved['search'], approved['search_index']
    checksum = approved['package_sha256']
    data, pair = candidate(runner, search, checksum)
    checked_package(data, pair, approved)
    staged = local_image('search', SEARCH)
    if (staged.index != index or staged.runtime != search
            or staged.config_digest != approved['search_config']
            or not minimum_labels(approved).items() <= staged.labels.items()):
        raise ValueError('staged images differ from recorded digests')

    images = [('search', index, [f"{SEARCH}:{approved['recipe']}"])]
    for name in dist.RUNNERS:
        item = approved['variants'][name]
        local = local_image(name, RUNNER)
        labels = runner_labels(name, version, revision, approved['recipe'], search)
        if (local.index != item['index'] or local.runtime != item['runtime']
                or local.config_digest != item['config'] or not labels.items() <= local.labels.items()):
            raise ValueError('staged images differ from recorded digests')
        images.append((name, local.index, runner_tags(name, version, revision)))
    for ref in dist.UPSTREAM.values():
        image_labels(ref)
    # Check the entire coordinate set under the publication lock before any write.
    for _, ref, tags in images:
        if any(resolve(tag) not in (None, ref) for tag in tags):
            raise ValueError('conflicting immutable tag')
    for kind, ref, tags in images:
        if all(resolve(tag) is None for tag in tags):
            guard()
            subprocess.run(['skopeo', 'copy', '--all', '--preserve-digests',
                            f'oci:{LAYOUTS / kind}', 'docker://' + ref], check=True)
        if kind == 'search' and search_manifest(ref)[0] != search:
            raise ValueError('published Minimum runtime mismatch')
        attach(ref, tags, guard)


def immutable(pair):
    version, revision = current_release()
    for name in ('php84', 'php83', 'php85'):
        runner = pair['variants'][name]['index']
        if any(resolve(tag) != runner for tag in runner_tags(name, version, revision)):
            raise ValueError('candidate lost its verified immutable runner tags')
        check_labels(runner, runner_labels(name, version, revision, pair['recipe'], pair['search']))
    index = pair['search_index']
    dist.require(resolve(f"{SEARCH}:{pair['recipe']}") == index and search_manifest(index)[0] == pair['search'])
    check_labels(pair['search'], minimum_labels(pair))


def anonymous(pair):
    with tempfile.TemporaryDirectory() as config:
        for ref in [*(item['index'] for item in pair['variants'].values()), pair['search'], *dist.UPSTREAM.values()]:
            docker = ['docker', '--config', config]
            subprocess.run([*docker, 'pull', '--platform', 'linux/amd64', ref], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            platform = subprocess.check_output([*docker, 'image', 'inspect', '--format',
                                                '{{.Os}}/{{.Architecture}}', ref], text=True, stderr=subprocess.DEVNULL)
            dist.require(platform.strip() == 'linux/amd64')


def assets(pair):
    checksum = pair['package_sha256']
    data, identity = candidate(pair['runner'], pair['search'], checksum)
    checked_package(data, identity, pair)
    record = dist.approval(identity, len(data), checksum)
    return {record['package']['name']: data, 'm2t-release.json': json.dumps(record, sort_keys=True).encode() + b'\n'}


def public():
    # Run on a fresh host with an empty HOME and no credentials. Check the
    # sealed candidate before executing the downloaded installer and pulls.
    build = dist.parse(os.environ['BUILD'].encode())
    from release_artifacts import fingerprint
    dist.require(fingerprint(build) == os.environ['BUILD_DIGEST'])
    expected = build['pair']
    version = build['context']['tag'].removeprefix('v')
    data, identity, checksum, paths = dist.resolve(version)
    dist.require(identity == dist.identity(version, expected['revision'], expected['runner'], expected['search'])
                 and checksum == expected['package_sha256'])
    record = dist.approval(identity, len(data), checksum)
    dist.require(dist.download(paths[1], 16384, binary=True) == json.dumps(record, sort_keys=True).encode() + b'\n')
    checked_package(data, identity, expected)
    anonymous(expected)
    return dist.activate(data, identity, checksum, 'install')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action')
    parser.add_argument('inputs', nargs='*')
    args = parser.parse_args()
    try:
        if args.action == 'public':
            return public()
        if args.action == 'install-candidate':
            data, pair = candidate(*args.inputs)
            return dist.activate(data, pair, args.inputs[2], 'install')
        import release_workflow
        release_workflow.run(sys.modules[__name__], args.action)
    except Exception:
        print('m2t release: verification failed; publication incomplete', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
