"""Build the host archive exclusively from regular files at the release tag."""
import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

import distribution as dist

LIB = dist.PREFIX + 'scripts/lib/'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / LIB))
import compatibility
import project


def image_plan(data):
    try:
        rows = compatibility.matrix(data).values()
    except project.Problem:
        raise ValueError('invalid_matrix: ' + compatibility.MATRIX_GUIDANCE) from None
    policy = dist.parse(data)
    dist.require(policy['revision'] == 1 and policy['variants'] == {
        'runner': dist.RUNNERS, 'composer': {'composer210': '2.10'},
        'db': {'mariadb118': '11.8', 'mariadb123': '12.3'}, 'amqp': {'rabbitmq43': '4.3'},
        'cache': {'valkey81': '8.1', 'valkey9': '9'}, 'search': {'opensearch3': '3'}})
    selected = {name for row in rows for name in (row['runner'], *row['services'].values())}
    dist.require(selected == dist.RUNNERS.keys() | dist.UPSTREAM.keys() | {'opensearch3'})
    return sorted(selected)


def sources(repo, pair):
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args])

    tag = 'refs/tags/v' + pair['version']
    revision = pair['revision']
    if git('rev-parse', '--verify', tag + '^{commit}').decode().strip() != revision:
        raise ValueError('tag does not identify the release revision')
    tree = git('ls-tree', '-rz', revision, '--', 'LICENSE', 'NOTICE', 'scripts/install.py',
               dist.GIT_GUIDE, dist.PREFIX)
    entries = {}
    for entry in tree.rstrip(b'\0').split(b'\0'):
        metadata, path = entry.decode().split('\t', 1)
        mode, kind, oid = metadata.split()
        name = 'install.py' if path == 'scripts/install.py' else path
        if name not in dist.MODES or kind != 'blob' or mode != '100%03o' % dist.MODES[name]:
            raise ValueError('unreviewed package path, type or mode')
        entries[name] = oid
    if entries.keys() != dist.MODES.keys():
        raise ValueError('missing reviewed files')
    return {name: git('cat-file', 'blob', oid) for name, oid in entries.items()}


def archive(pair, files, runners):
    dist.require(files.keys() == dist.MODES.keys())
    image_plan(files[LIB + 'compatibility.json'])
    catalog = json.dumps(dist.catalog(pair, runners), sort_keys=True).encode() + b'\n'
    files = {**files, dist.CATALOG: catalog}
    manifest = dist.distribution(pair, files)
    output = io.BytesIO()
    members = {**files, 'distribution.json': json.dumps(manifest, sort_keys=True).encode() + b'\n'}
    with tarfile.open(fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as tar:
        for name, data in sorted(members.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = dist.MODES.get(name, 0o644)
            tar.addfile(info, io.BytesIO(data))
    dist.require(output.tell() <= dist.MAX_EXPANDED)
    data = gzip.compress(output.getvalue(), mtime=0)
    dist.require(len(data) <= dist.MAX_PACKAGE)
    return data


def build(repo, destination, version, revision, runners, search):
    pair = dist.identity(version, revision, runners['php84'], search)
    data = archive(pair, sources(repo, pair), runners)
    files, _ = dist.verify(data, pair, dist.sha256(data))
    dist.require(dist.verified_catalog(pair, files) == dist.catalog(pair, runners))
    del files[dist.CATALOG]
    dist.require(files == sources(repo, pair))
    dist.require(files['LICENSE'].startswith(b'MIT License\n') and files['NOTICE'].strip())
    path = Path(destination) / f'm2t-{version}.tar.gz'
    path.write_bytes(data)
    return path


if __name__ == '__main__':
    policy = subprocess.check_output(['git', 'show', sys.argv[1] + ':' + LIB + 'compatibility.json'])
    inputs = {**dist.UPSTREAM, **dist.RUNNERS, 'opensearch3': '3'}
    for variant in image_plan(policy):
        print(variant, inputs[variant])
