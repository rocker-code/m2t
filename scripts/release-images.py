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
    # index, including attestations, across review and retries. Never rebuild
    # after approval: even an identical recipe can yield a different digest.
    layout = LAYOUTS / kind
    if existing:
        subprocess.run(['skopeo', 'copy', '--all', '--preserve-digests',
                        'docker://' + existing, f'oci:{layout}'], check=True)
    else:
        # BuildKit derives statement subjects from the name, even for local OCI output.
        options = [option for name, value in labels.items() for option in ('--label', f'{name}={value}')]
        subprocess.run(
            ['docker', 'buildx', 'build', '--platform', 'linux/amd64',
             '--file', str(dockerfile), '--tag', tag, '--output', f'type=oci,dest={layout},tar=false',
             '--provenance=mode=max', '--sbom=true', *options, str(context)],
            check=True,
        )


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
    """Check the exact OCI graph that will be scanned, reviewed and copied."""
    layout = LAYOUTS / kind

    def blob(descriptor, *, layer=False):
        digest = descriptor['digest']
        if not re.fullmatch(DIGEST, digest):
            raise ValueError('invalid local image digest')
        path = layout / 'blobs' / 'sha256' / digest[7:]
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
                sbom = statement['predicate']
            elif statement['predicateType'].startswith('https://slsa.dev/provenance/'):
                check_subjects(statement, runtime['digest'])
                provenance['SLSA'] = statement['predicate']
    check_attestations(sbom, provenance)
    return Image(digest_reference(repository, root), digest_reference(repository, runtime),
                 config['config']['Labels'], manifest['config']['digest'], sbom, provenance)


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

    runner_labels = {
        'org.opencontainers.image.source': SOURCE,
        'org.opencontainers.image.version': version,
        'org.opencontainers.image.revision': revision,
        'm2t.kind': 'runner',
        'm2t.search.recipe': recipe_version,
        'm2t.search.image': search.runtime,
    }
    runner_tags = [f'{RUNNER}:{version}', f'{RUNNER}:sha-{revision[:7]}']
    existing = {ref for tag in runner_tags if (ref := resolve(tag))}
    if len(existing) > 1:
        raise ValueError('immutable runner tags disagree')
    stage('runner', next(iter(existing), None), Path('.'), Path('runner/Dockerfile'), runner_labels, runner_tags[0])
    runner = local_image('runner', RUNNER)
    if (existing and runner.index not in existing) or not runner_labels.items() <= runner.labels.items():
        raise ValueError('conflicting runner candidate')

    evidence = Path('release-evidence')
    evidence.mkdir(exist_ok=True)
    for kind, image in (('search', search), ('runner', runner)):
        (evidence / f'{kind}.spdx.json').write_text(json.dumps(image.sbom, indent=2) + '\n')
        (evidence / f'{kind}.provenance.json').write_text(json.dumps(image.provenance, indent=2) + '\n')
        output(kind + '_id', image.config_digest)
    archive = package_release.build('.', evidence, version, revision, runner.index, search.runtime)
    pair = {'revision': revision, 'runner': runner.index, 'search': search.runtime, 'search_index': search.index,
            'package_sha256': dist.sha256(archive.read_bytes())}
    receipt = proof(revision, runner.index, search.runtime, pair['package_sha256'])
    pair['review_id'] = review_id(receipt, search.index)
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


def review_id(receipt, search_index):
    if not re.fullmatch(re.escape(SEARCH) + '@' + DIGEST, search_index):
        raise ValueError('invalid Minimum index')
    return dist.sha256(('m2t-composition-v2\n' + receipt + '\n' + search_index).encode())


def require_review(receipt, search_index, review, scan):
    if scan != 'success' or review != review_id(receipt, search_index):
        raise ValueError('missing successful scans or exact composition review')


def publish():
    version, revision = current_release()
    runner = os.environ['RELEASE_RUNNER']
    search = os.environ['RELEASE_SEARCH']
    index = os.environ['RELEASE_SEARCH_INDEX']
    checksum = os.environ['RELEASE_PACKAGE_SHA256']
    require_review(proof(revision, runner, search, checksum), index,
                   os.environ.get('COMPOSITION_REVIEW'), os.environ.get('SCAN_RESULT'))
    data, pair = candidate(runner, search, checksum)
    _, manifest = dist.verify(data, pair, checksum)
    staged = local_image('search', SEARCH)
    if (staged.index != index or staged.runtime != search
            or local_image('runner', RUNNER).index != runner):
        raise ValueError('staged images differ from reviewed digests')

    # Recheck *both* coordinates under the publication lock before any write.
    images = [('search', index, [f"{SEARCH}:{manifest['recipe']}"]),
              ('runner', runner, [f'{RUNNER}:{version}', f'{RUNNER}:sha-{revision[:7]}'])]
    for _, ref, tags in images:
        if any(resolve(tag) not in (None, ref) for tag in tags):
            raise ValueError('conflicting immutable tag')
    for kind, ref, tags in images:
        if all(resolve(tag) is None for tag in tags):
            subprocess.run(['skopeo', 'copy', '--all', '--preserve-digests',
                            f'oci:{LAYOUTS / kind}', 'docker://' + ref], check=True)
        if kind == 'search' and search_manifest(ref)[0] != search:
            raise ValueError('published Minimum runtime mismatch')
        attach(ref, tags)


def promote(runner, search, checksum, receipt, review, scan, search_index):
    version, revision = current_release()
    if receipt != proof(revision, runner, search, checksum):
        raise ValueError('exact read-only consumer proof missing or mismatched')
    require_review(receipt, search_index, review, scan)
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

    major, minor, _, stable, _ = version_key(version)
    aliases = [f'{RUNNER}:{major}.{minor}', f'{RUNNER}:latest'] if stable else []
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
    actions.add_parser('prepare')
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
        if args.action == 'prepare':
            prepare()
        elif args.action == 'publish':
            publish()
        elif args.action == 'install-candidate':
            data, pair = candidate(args.runner, args.search, args.checksum)
            return dist.activate(data, pair, args.checksum, 'install')
        elif args.action == 'proof':
            output('receipt', proof(args.revision, args.runner, args.search, args.checksum))
        else:
            handoff(*promote(args.runner, args.search, args.checksum, args.receipt,
                             os.environ.get('COMPOSITION_REVIEW'), os.environ.get('SCAN_RESULT'),
                             os.environ['RELEASE_SEARCH_INDEX']))
    except (ValueError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as error:
        print(f'm2t release: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
