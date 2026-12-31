#!/usr/bin/env python3
"""Activate the already verified sibling package in a per-user installation."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

PACKAGE = Path(__file__).resolve().parent
PREFIX = 'skills/m2t-integration-tests/'
sys.path.insert(0, str(PACKAGE / PREFIX / 'scripts/lib'))
import search_runtime


class Failure(Exception):
    """Safe local diagnostics only."""


def run(args, message, timeout=30):
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=timeout, check=True)
    except (OSError, subprocess.SubprocessError):
        raise Failure(message) from None
    return result.stdout


def verify_recipe(package):
    recipe, _, _ = search_runtime.recipe_inputs(PACKAGE / PREFIX / 'search')
    if recipe != package['recipe']:
        raise Failure('search recipe mismatch; check the published release and retry')


def check_link(path, target):
    if os.path.lexists(path) and (not path.is_symlink() or os.readlink(path) != str(target)):
        raise Failure(f'conflicting destination: {path}; inspect and move it manually, then retry')


def validate_version(version, files, metadata, *, legacy=False):
    if version.is_symlink() or not version.is_dir():
        raise Failure('conflicting version directory; inspect the installation and retry')
    expected = set(files) | set(metadata)
    official_dirs = {parent for name in expected for parent in PurePosixPath(name).parents}
    actual = set()
    for path in version.rglob('*'):
        relative = path.relative_to(version)
        name = relative.as_posix()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            if relative in official_dirs or (name.startswith(PREFIX) and relative.name == '__pycache__'
                                             and relative.parent in official_dirs):
                continue
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            if (name.startswith(PREFIX) and relative.parent.name == '__pycache__'
                    and relative.parent.parent in official_dirs and relative.suffix == '.pyc'):
                continue
            if name in metadata:
                valid = (stat.S_IMODE(info.st_mode) in ((0o600, 0o644) if legacy else (0o600,))
                         and path.read_bytes() == metadata[name])
            elif name in files:
                item = files[name]
                valid = stat.S_IMODE(info.st_mode) == item['mode'] and item['mode'] in (0o644, 0o755)
                if legacy:
                    valid = (valid and set(item) == {'mode', 'sha'} and name.startswith(PREFIX)
                             and search_runtime.git_object('blob', path.read_bytes()).hex() == item['sha'])
                else:
                    valid = (valid and info.st_size == item['size']
                             and hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256'])
            else:
                valid = False
            if valid:
                actual.add(name)
                continue
        raise Failure('immutable version changed; inspect installed files before retrying')
    if actual != expected:
        raise Failure('incomplete immutable version; inspect installed files before retrying')


def metadata_for(manifest, *, legacy=False):
    data = (json.dumps(manifest, sort_keys=True) + '\n').encode()
    metadata = {'manifest.json': data, 'runner-image': (manifest['image'] + '\n').encode()}
    if 'search' in manifest:
        metadata['search-image'] = (manifest['search']['image'] + '\n').encode()
    if not legacy:
        # Detect accidental edits to the local inventory across different releases.
        metadata['manifest.sha256'] = (hashlib.sha256(data).hexdigest() + '\n').encode()
    return metadata


def check_previous(directory):
    path = directory / 'manifest.json'
    if directory.is_symlink() or path.is_symlink() or not path.is_file():
        raise Failure('unmanaged active destination; inspect it before retrying')
    manifest = json.loads(path.read_bytes())
    message = 'active manifest mismatch; inspect installed files before retrying'
    base = {'revision', 'image', 'files'}
    legacy = set(manifest) in (base, base | {'search'})
    if not legacy and (set(manifest) != base | {'version', 'package_sha256', 'search'}
                       or not valid_version(manifest['version'])  # Provided by the verified bootstrap.
                       or not re.fullmatch('[0-9a-f]{64}', manifest['package_sha256'])):
        raise Failure(message)
    files = manifest['files']
    if (not isinstance(files, dict) or not {PREFIX + 'SKILL.md', PREFIX + 'scripts/m2t'} <= files.keys()
            or not re.fullmatch(r'ghcr\.io/rocker-code/m2t-runner@sha256:[0-9a-f]{64}', manifest['image'])
            or directory.name != manifest['revision'] + '-' + manifest['image'].split(':')[-1]):
        raise Failure(message)
    if not legacy:
        modes = package_modes(manifest['version'], manifest['revision'])
        if files.keys() != modes.keys() or any(files[name]['mode'] != mode for name, mode in modes.items()):
            raise Failure(message)
    if 'search' in manifest:
        search = manifest['search']
        if (set(search) != {'image', 'recipe'} or not search_runtime.published(search['image'])
                or not re.fullmatch(search_runtime.RECIPE, search['recipe'])):
            raise Failure(message)
    validate_version(directory, files, metadata_for(manifest, legacy=legacy), legacy=legacy)


def prepare(root, version, package, checksum):
    files = package['files']
    manifest = dict(revision=package['revision'], version=package['version'], image=package['runner'],
                    package_sha256=checksum, files=files,
                    search=dict(image=package['search'], recipe=package['recipe']))
    metadata = metadata_for(manifest)
    with tempfile.TemporaryDirectory(prefix='.stage-', dir=root) as temporary:
        stage = Path(temporary)
        for name, entry in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PACKAGE / name, path)
            path.chmod(entry['mode'])
        for name, content in metadata.items():
            (stage / name).write_bytes(content)
            (stage / name).chmod(0o600)
        validate_version(stage, files, metadata)
        run([str(stage / PREFIX / 'scripts/m2t'), '--help'],
            'CLI help check failed; verify Bash and the release, then retry')
        if os.path.lexists(version):
            validate_version(version, files, metadata)
        else:
            validate_version(stage, files, metadata)
            os.rename(stage, version)
            stage.mkdir()


def switch(active, version, links):
    created = []
    pointer = active.parent / ('.active-' + secrets.token_hex(12))
    dest = 'versions/' + version.name
    # Keep signal handling outside the link creation/recording window.
    mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGHUP, signal.SIGTERM})
    try:
        for path, target in links.items():
            check_link(path, target)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not os.path.lexists(path):
                path.symlink_to(target)
                created.append(path)
        for path, target in links.items():
            check_link(path, target)
        pointer.symlink_to(dest)
        if signal.sigpending() & {signal.SIGINT, signal.SIGHUP, signal.SIGTERM}:
            interrupt()
        os.replace(pointer, active)
    except BaseException:
        if pointer.is_symlink() and os.readlink(pointer) == dest:
            pointer.unlink()
        for path in created:
            if path.is_symlink() and os.readlink(path) == str(links[path]):
                path.unlink()
        raise
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, mask)


def install(mode, checksum):
    package = json.loads((PACKAGE / 'distribution.json').read_bytes())
    revision, runner = package['revision'], package['runner']
    for tool in ('bash', 'readlink', 'flock', 'sha256sum', 'realpath', 'timeout'):
        if not shutil.which(tool):
            raise Failure('missing prerequisite: ' + tool)
    verify_recipe(package)
    home = Path(os.environ.get('HOME', ''))
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    if not all(p.is_absolute() for p in (home, data, config)):
        raise Failure('HOME and XDG paths must be absolute')
    root = data / 'm2t'
    if root.is_symlink():
        raise Failure('installation root must not be a symlink')
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    fd = os.open(root / 'install.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = root / 'active'
        versions = root / 'versions'
        if versions.is_symlink() or (versions.exists() and not versions.is_dir()):
            raise Failure('conflicting versions directory')
        versions.mkdir(exist_ok=True)
        if os.path.lexists(active):
            old = os.readlink(active) if active.is_symlink() else ''
            if not re.fullmatch(r'versions/[0-9a-f]{40}-[0-9a-f]{64}', old):
                raise Failure('unmanaged active destination; inspect it before retrying')
            check_previous(root / old)
        cli = home / '.local/bin/m2t'
        links = {cli: active / PREFIX / 'scripts/m2t'}
        for skill in (PREFIX, 'skills/m2t-setup/'):
            if skill + 'SKILL.md' in package['files']:
                for agent in (config / 'opencode', home / '.codex'):
                    links[agent / skill] = active / skill
        for path, target in links.items():
            check_link(path, target)
        version = versions / (revision + '-' + runner.split(':')[-1])
        prepare(root, version, package, checksum)
        switch(active, version, links)
        print(f'm2t: {mode} complete; version {package["version"]}; revision {revision}')
        print(f'm2t: package sha256:{checksum}\nm2t: runner {runner}\nm2t: search {package["search"]}')
        print('m2t: command ' + str(cli))
        if str(cli.parent) not in os.environ.get('PATH', '').split(os.pathsep):
            print('m2t: add to your shell: export PATH="$HOME/.local/bin:$PATH"')
        print('m2t: start a new OpenCode/Codex session to discover m2t-setup and m2t-integration-tests')
        print('m2t: run m2t init in a new Magento project; Docker images are checked on use')
        print('m2t: M2T_RUNNER_IMAGE remains a runtime override; it was not saved or changed')


def interrupt(*_):
    raise Failure('installation interrupted; retry when ready')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('install', 'update'), required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupt)
    try:
        install(args.mode, args.sha256)
    except Failure as error:
        sys.exit('m2t: ' + str(error))
    except Exception:
        sys.exit('m2t: installation failed; check destinations, permissions and disk space, then retry')
