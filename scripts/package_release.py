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


def archive(pair, files):
    manifest = dist.distribution(pair, files)
    try:
        compatibility.matrix(files[LIB + 'compatibility.json'])
    except (KeyError, project.Problem):
        raise ValueError('invalid_matrix: ' + compatibility.MATRIX_GUIDANCE) from None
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


def build(repo, destination, version, revision, runner, search):
    pair = dist.identity(version, revision, runner, search)
    data = archive(pair, sources(repo, pair))
    files, _ = dist.verify(data, pair, dist.sha256(data))
    dist.require(files == sources(repo, pair))
    dist.require(files['LICENSE'].startswith(b'MIT License\n') and files['NOTICE'].strip())
    path = Path(destination) / f'm2t-{version}.tar.gz'
    path.write_bytes(data)
    return path
