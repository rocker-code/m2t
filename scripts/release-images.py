#!/usr/bin/env python3
"""Publish/check the OCI pair for runner-image.yml. Never promote an unproved pair."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distribution as dist
import package_release

RUNNER = dist.RUNNER
SEARCH = dist.SEARCH
SOURCE = 'https://github.com/rocker-code/m2t'
RECIPE = Path('skills/m2t-integration-tests/search')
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


def build(repository, context, dockerfile, labels):
    with tempfile.TemporaryDirectory(prefix='m2t-oci-') as directory:
        metadata = Path(directory) / 'metadata.json'
        options = [option for name, value in labels.items() for option in ('--label', f'{name}={value}')]
        subprocess.run(
            ['docker', 'buildx', 'build', '--platform', 'linux/amd64',
             '--file', str(dockerfile), '--metadata-file', str(metadata),
             '--output', f'type=image,name={repository},push-by-digest=true,name-canonical=true,push=true',
             '--provenance=mode=max', '--sbom=true', *options, str(context)],
            check=True,
        )
        digest = json.loads(metadata.read_text())['containerimage.digest']
    return digest_reference(repository, {'digest': digest})


def attach(ref, tags):
    # Preserve the original OCI index (including attached SBOM and provenance).
    # A known missing tag can be created, but a conflicting one is never written.
    for tag in tags:
        existing = resolve(tag)
        if existing is None:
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


def search_manifest(root):
    manifest = inspect(root, 'Manifest')
    children = manifest.get('manifests', [])
    runtime = [child for child in children
               if child.get('platform') == {'architecture': 'amd64', 'os': 'linux'}]
    if len(runtime) != 1 or len(children) < 2:
        raise ValueError('Minimum publication requires one Linux amd64 manifest and attestations')
    ref = digest_reference(SEARCH, runtime[0])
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
    sbom = amd64_attestation(inspect(root, 'SBOM')).get('SPDX')
    packages = sbom.get('packages') if isinstance(sbom, dict) else None
    provenance = amd64_attestation(inspect(root, 'Provenance'))
    if (not isinstance(packages, list) or not packages
            or not all(isinstance(package, dict) and isinstance(package.get('SPDXID'), str)
                       and package['SPDXID'].startswith('SPDXRef-') for package in packages)
            or not has_slsa_provenance(provenance.get('SLSA'))):
        raise ValueError('Minimum SBOM or provenance unavailable')
    return ref, sbom, provenance


def publish():
    version, revision = current_release()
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
    search_root = resolve(search_tag)
    if not search_root:
        search_root = build(SEARCH, RECIPE, RECIPE / 'Dockerfile',
                            dict(search_labels, **{'org.opencontainers.image.revision': revision}))
    search, sbom, provenance = search_manifest(search_root)
    actual = check_labels(search, search_labels)
    built_revision = actual.get('org.opencontainers.image.revision', '')
    if not re.fullmatch(REVISION, built_revision):
        raise ValueError('Minimum image has no source revision')
    built_tree = subprocess.check_output(['git', 'rev-parse', f'{built_revision}:{RECIPE}'], text=True).strip()
    if built_tree != source_tree:
        raise ValueError('Minimum image source revision does not match its recipe tree')
    attach(search_root, [search_tag])

    runner_labels = {
        'org.opencontainers.image.source': SOURCE,
        'org.opencontainers.image.version': version,
        'org.opencontainers.image.revision': revision,
        'm2t.kind': 'runner',
        'm2t.search.recipe': recipe_version,
        'm2t.search.image': search,
    }
    runner_tags = [f'{RUNNER}:{version}', f'{RUNNER}:sha-{revision[:7]}']
    existing = {ref for tag in runner_tags if (ref := resolve(tag))}
    if len(existing) > 1:
        raise ValueError('immutable runner tags disagree')
    runner = next(iter(existing), None) or build(RUNNER, Path('.'), Path('runner/Dockerfile'), runner_labels)
    check_labels(runner, runner_labels)
    attach(runner, runner_tags)

    evidence = Path('release-evidence')
    evidence.mkdir(exist_ok=True)
    (evidence / 'search.spdx.json').write_text(json.dumps(sbom, indent=2) + '\n')
    (evidence / 'search.provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    archive = package_release.build('.', evidence, version, revision, runner, search)
    pair = {'revision': revision, 'runner': runner, 'search': search, 'search_index': search_root,
            'package_sha256': dist.sha256(archive.read_bytes())}
    pair['review_id'] = review_id(proof(revision, runner, search, pair['package_sha256']))
    (evidence / 'pair.json').write_text(json.dumps(pair, sort_keys=True) + '\n')
    for name, value in pair.items():
        output(name, value)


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


def proof(revision, runner, search, checksum):
    if (not re.fullmatch(REVISION, revision)
            or not re.fullmatch(re.escape(RUNNER) + '@' + DIGEST, runner)
            or not re.fullmatch(re.escape(SEARCH) + '@' + DIGEST, search)
            or not re.fullmatch('[0-9a-f]{64}', checksum)):
        raise ValueError('invalid release proof inputs')
    return dist.sha256('\n'.join((revision, runner, search, checksum)).encode())


def review_id(receipt):
    return dist.sha256(('m2t-composition-v1\n' + receipt).encode())


def promote(runner, search, checksum, receipt, review, scan):
    version, revision = current_release()
    if receipt != proof(revision, runner, search, checksum):
        raise ValueError('exact read-only consumer proof missing or mismatched')
    if scan != 'success' or review != review_id(receipt):
        raise ValueError('missing successful scans or exact composition review')
    data, pair = candidate(runner, search, checksum)
    _, manifest = dist.verify(data, pair, checksum)
    tag = f'{RUNNER}:{version}'
    if resolve(tag) != runner or resolve(f'{RUNNER}:sha-{revision[:7]}') != runner:
        raise ValueError('candidate lost its verified immutable runner tags')
    check_labels(runner, {
        'org.opencontainers.image.revision': revision,
        'org.opencontainers.image.version': version,
        'm2t.search.image': search,
        'm2t.search.recipe': manifest['recipe'],
    })

    major, minor, *_ = version_key(version)
    aliases = [f'{RUNNER}:{major}.{minor}', f'{RUNNER}:latest']
    # Resolve both current aliases before changing either. An older release may
    # not rewind latest or its own minor channel on a serialized retry.
    for alias in aliases:
        current = resolve(alias)
        if current and current != runner:
            current_version = image_labels(current).get('org.opencontainers.image.version', '')
            if version_key(current_version) >= version_key(version):
                raise ValueError(f'cannot replace a newer or conflicting alias: {alias}')
    for alias in aliases:
        if resolve(alias) == runner:
            continue
        subprocess.run(['docker', 'buildx', 'imagetools', 'create', '-t', alias, runner], check=True)
        if resolve(alias) != runner:
            raise ValueError(f'alias does not resolve to the verified runner: {alias}')
    return data, dist.approval(pair, len(data), checksum)


def handoff(data, record):
    # Use a fresh directory and the verified bytes still in memory. Never
    # upload the original evidence directory as a public release payload.
    directory = Path('operator-handoff')
    directory.mkdir()
    (directory / record['package']['name']).write_bytes(data)
    (directory / 'm2t-release.json').write_text(json.dumps(record, sort_keys=True) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('publish')
    install = actions.add_parser('install-candidate')
    install.add_argument('runner')
    install.add_argument('search')
    install.add_argument('checksum')
    mark = actions.add_parser('proof')
    mark.add_argument('revision')
    for action in (mark, actions.add_parser('promote')):
        action.add_argument('runner')
        action.add_argument('search')
        action.add_argument('checksum')
    actions.choices['promote'].add_argument('receipt')
    args = parser.parse_args()
    try:
        if args.action == 'publish':
            publish()
        elif args.action == 'install-candidate':
            data, pair = candidate(args.runner, args.search, args.checksum)
            return dist.activate(data, pair, args.checksum, 'install')
        elif args.action == 'proof':
            output('receipt', proof(args.revision, args.runner, args.search, args.checksum))
        else:
            handoff(*promote(args.runner, args.search, args.checksum, args.receipt,
                             os.environ.get('COMPOSITION_REVIEW'), os.environ.get('SCAN_RESULT')))
    except (ValueError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as error:
        print(f'm2t release: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
