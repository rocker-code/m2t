"""Shared v1 package contract. Embedded in the two standalone bootstraps."""
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile

RUNNER = 'ghcr.io/rocker-code/m2t-runner'
SEARCH = 'ghcr.io/rocker-code/m2t-opensearch'
RUNNERS = {'php83': '8.3', 'php84': '8.4', 'php85': '8.5'}
# Linux amd64 child manifests, in order: MariaDB 11.8/12.3, RabbitMQ 4.3, Valkey 8.1/9.
UPSTREAM = {
    'mariadb118': 'docker.io/library/mariadb@sha256:8ae188b3e7aef0a748fdaa35dbb6274e3c5ebbc0b21a33aca97077f8d52143a5',
    'mariadb123': 'docker.io/library/mariadb@sha256:535cf0cf5ce7a526af8f544d8ec92f75c4ca349e40fa9ef6a3d69cee7d7c098c',
    'rabbitmq43': 'docker.io/library/rabbitmq@sha256:451a0eacfb93aae9bbebd496d85e80d5be87b8027cefa2e97f43bee8bcec4ea6',
    'valkey81': 'docker.io/valkey/valkey@sha256:ce8f4e1029f3b689aa2c296ff4627f0ed7f84e5cf0e31468f4295745ae2d730c',
    'valkey9': 'docker.io/valkey/valkey@sha256:22f273e7b88e7ff2abfac232b271e59fba00108419728a68208be93ca47cb268',
}
PREFIX = 'skills/m2t-integration-tests/'
SETUP = 'skills/m2t-setup/'
VERSION = r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
RECIPE = r'[0-9]+\.[0-9]+\.[0-9]+-m2t\.[0-9]+'
MAX_PACKAGE = 8 * 1024 * 1024
MAX_EXPANDED = 32 * 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LIBRARIES = """
autoload_inventory.php batch_manifest.sh cli.sh cmd_batch.sh cmd_db_sql.sh cmd_doctor.sh
cmd_down.sh cmd_exec.sh cmd_gc.sh cmd_git.sh cmd_graphql.sh cmd_hooks.sh cmd_reset.sh cmd_runs.sh
cmd_status.sh cmd_test.sh cmd_unit.sh common.sh composer_credentials.py database_lifecycle.py
database_operation.py database_provision.py database_sql.py dependency_build.sh
dependency_revision.py dependency_store.py diagnostics_v2.py e2e.py e2e_inputs.py e2e_runtime.py
environment.py environment_lifecycle.py image.sh instance.sh integration_operation.py
lifecycle_cli.py lifecycle_gc.py selected_cleanup.py lock.sh logs.py output_capture.sh php_runtime.py php_runtime.sh
project.py run_registry.sh runtime_environment.py search_ownership.py search_runtime.py
search_service.py shared_database.py vendor.sh worktree.sh
""".split()
RESOURCES = """
SKILL.md batches.md scripts/compose/e2e.yaml scripts/compose/graphql.yaml
scripts/compose/instance.yaml scripts/compose/shared-database.yaml
scripts/templates/env.php.template search/Dockerfile search/archive.sha512
search/opensearch.yml search/recipe-version
""".split()
GIT_GUIDE = 'docs/git/README.md'
MODES = {'LICENSE': 0o644, 'NOTICE': 0o644, GIT_GUIDE: 0o644,
         'install.py': 0o755, PREFIX + 'scripts/m2t': 0o755}
MODES.update({PREFIX + name: 0o644 for name in RESOURCES})
MODES.update({PREFIX + 'scripts/lib/' + name: 0o644 for name in LIBRARIES})
# Published v1 archives with the preceding inventory remain installable.
PREVIOUS_MODES = MODES.copy()
PREVIOUS_RELEASES = {
    ('0.3.0-rc.4', '11eb08a24b0470edf9af65883657ec349f0b8e6b'),
    ('0.4.2', 'f706134e7838f7228e6c2fa62e83190cb9de1cab'),
}
MODES.update({PREFIX + name: 0o644 for name in (
    'compatibility.md', 'scripts/lib/compatibility.py', 'scripts/lib/compatibility.json',
    'scripts/lib/image_catalog.py', 'scripts/lib/project_images.py')})
MODES['distribution.py'] = 0o644
CATALOG = PREFIX + 'scripts/lib/image-catalog.json'
# This release already has the full catalog, with an exact-version policy.
FIRST_CATALOG = ('0.4.3', 'bbb322105900cb0480b5aab035828d6e147677a6')
FIRST_CATALOG_MODES = {**MODES, CATALOG: 0o644}
MODES[SETUP + 'SKILL.md'] = 0o644
PACKAGE_MODES = {**MODES, CATALOG: 0o644}


def package_modes(version, revision):
    if (version, revision) in PREVIOUS_RELEASES:
        return PREVIOUS_MODES
    if (version, revision) == FIRST_CATALOG:
        return FIRST_CATALOG_MODES
    return PACKAGE_MODES


def require(condition):
    if not condition:
        raise ValueError('inconsistent distribution')


def valid_version(version):
    match = re.fullmatch(VERSION, version)
    return bool(match and len(version) <= 128 and all(
        not (p.isdecimal() and len(p) > 1 and p.startswith('0'))
        for p in (match[4] or '').split('.')))


def identity(version, revision, runner, search):
    require(valid_version(version) and re.fullmatch('[0-9a-f]{40}', revision))
    for repository, reference in ((RUNNER, runner), (SEARCH, search)):
        require(re.fullmatch(re.escape(repository) + '@sha256:[0-9a-f]{64}', reference))
    return dict(schema=1, version=version, revision=revision, runner=runner, search=search)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def parse(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique)


def approval(pair, size, checksum):
    require(type(size) is int and 0 < size <= MAX_PACKAGE and re.fullmatch('[0-9a-f]{64}', checksum))
    version = pair['version']
    return dict(schema=1, tag='v' + version, revision=pair['revision'],
                runner=pair['runner'], search=pair['search'],
                package=dict(name=f'm2t-{version}.tar.gz', size=size, sha256=checksum))


def approved_pair(data, version, revision, size, checksum):
    record = parse(data)
    pair = identity(version, revision, record['runner'], record['search'])
    require(type(record['schema']) is int and type(record['package']['size']) is int)
    require(record == approval(pair, size, checksum))
    return pair


def catalog(pair, runners):
    require(isinstance(runners, dict) and runners.keys() == RUNNERS.keys()
            and runners['php84'] == pair['runner'] and len(set(runners.values())) == len(RUNNERS))
    for ref in runners.values():
        identity(pair['version'], pair['revision'], ref, pair['search'])
    refs = {**runners, **UPSTREAM, 'opensearch3': pair['search']}
    revision = 1 if (pair['version'], pair['revision']) == FIRST_CATALOG else 2
    return dict(schema=2, version=pair['version'], revision=pair['revision'], matrix_revision=revision,
                images={name: dict(ref=ref, platform='linux/amd64') for name, ref in refs.items()})


def verified_policy(data, revision=2):
    # The producer always uses revision 2. Only the bootstrap verifies older packages.
    variants = {
        'runner': RUNNERS, 'composer': {'composer210': '2.10'},
        'db': {'mariadb118': '11.8', 'mariadb123': '12.3'}, 'amqp': {'rabbitmq43': '4.3'},
        'cache': {'valkey81': '8.1', 'valkey9': '9'}, 'search': {'opensearch3': '3'}}
    profiles = [
        dict(id=name, fixture=fixture, runner=runner, composer='composer210',
             **({'versions': [fixture]} if revision == 1 else {'base': base}),
             services=dict(db=db, search='opensearch3', amqp='rabbitmq43', cache=cache))
        for name, base, fixture, runner, db, cache in (
            ('m247', '2.4.7', '2.4.7-p10', 'php83', 'mariadb118', 'valkey81'),
            ('m248', '2.4.8', '2.4.8-p5', 'php84', 'mariadb118', 'valkey81'),
            ('m249', '2.4.9', '2.4.9', 'php85', 'mariadb123', 'valkey9'))]
    expected = dict(schema=revision, revision=revision, variants=variants, profiles=profiles)
    require(json.dumps(parse(data), sort_keys=True) == json.dumps(expected, sort_keys=True))


def verified_catalog(pair, files):
    actual = parse(files[CATALOG])
    expected = catalog(pair, {name: actual['images'][name]['ref'] for name in RUNNERS})
    require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True))
    verified_policy(files[PREFIX + 'scripts/lib/compatibility.json'], expected['matrix_revision'])
    return expected


def distribution(pair, files):
    modes = package_modes(pair['version'], pair['revision'])
    require(files.keys() == modes.keys())
    if CATALOG in modes:
        verified_catalog(pair, files)
    recipe = files[PREFIX + 'search/recipe-version'].decode('ascii')
    require(re.fullmatch(RECIPE + '\n', recipe))
    inventory = {}
    for name, data in files.items():
        require(0 < len(data) <= MAX_FILE)
        inventory[name] = dict(size=len(data), mode=modes[name], sha256=sha256(data))
    return dict(pair, recipe=recipe.strip(), files=inventory)


def verify(data, pair, checksum):
    require(0 < len(data) <= MAX_PACKAGE and sha256(data) == checksum)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        raw = stream.read(MAX_EXPANDED + 1)
    require(len(raw) <= MAX_EXPANDED and len(raw) % 512 == 0)
    # v1 is plain USTAR. Inspect headers directly so long-name, sparse and
    # extended metadata records cannot change the interpretation of a path.
    files = {}
    offset = 0
    modes = {**package_modes(pair['version'], pair['revision']), 'distribution.json': 0o644}
    while raw[offset:offset+512] != bytes(512):
        require(len(files) < len(modes))
        info = tarfile.TarInfo.frombuf(raw[offset:offset+512], 'ascii', 'strict')
        require(info.type == tarfile.REGTYPE and not info.linkname
                and info.name in modes and info.name not in files
                and info.mode == modes[info.name] and 0 < info.size <= MAX_FILE)
        offset += 512
        files[info.name] = raw[offset:offset+info.size]
        offset += (info.size + 511) // 512 * 512
    require(len(raw) >= offset + 1024 and not any(raw[offset:]))
    manifest = parse(files.pop('distribution.json'))
    expected = distribution(pair, files)
    # Compare JSON types too (e.g. true and 1 compare equal in Python).
    require(json.dumps(manifest, sort_keys=True) == json.dumps(expected, sort_keys=True))
    return files, expected


def retire_setup_links(pair, checksum):
    # Original single-skill installers have already released the lock. Another
    # update could have won it since, so confirm the selected package again.
    home = Path(os.environ['HOME'])
    root = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share') / 'm2t'
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    require(all(p.is_absolute() for p in (home, root, config)) and not root.is_symlink())
    with os.fdopen(os.open(root / 'install.lock', os.O_RDWR | os.O_NOFOLLOW), 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = root / 'active'
        target = 'versions/' + pair['revision'] + '-' + pair['runner'].split(':')[-1]
        require(os.readlink(active) == target and not (root / 'versions').is_symlink()
                and not (root / target).is_symlink())
        manifest = parse((active / 'manifest.json').read_bytes())
        require(manifest['package_sha256'] == checksum and manifest['image'] == pair['runner']
                and manifest['revision'] == pair['revision'] and manifest['version'] == pair['version'])
        for agent in (config / 'opencode', home / '.codex'):
            link = agent / SETUP
            if link.is_symlink() and os.readlink(link) == str(active / SETUP):
                link.unlink()


def activate(data, pair, checksum, mode):
    files, manifest = verify(data, pair, checksum)
    with tempfile.TemporaryDirectory(prefix='m2t-package-') as directory:
        root = Path(directory)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            path.chmod(manifest['files'][name]['mode'])
        (root / 'distribution.json').write_text(json.dumps(manifest))
        # Stay in the isolated bootstrap process: an interrupted caller must
        # never leave a detached installer that can still switch active.
        sys.argv = [str(root / 'install.py'), '--mode', mode, '--sha256', checksum]
        # The packaged installer also checks the previous local release using
        # the bootstrap's version grammar, without importing from a checkout.
        runpy.run_path(sys.argv[0], run_name='__main__',
                       init_globals={'valid_version': valid_version, 'package_modes': package_modes})
        if SETUP + 'SKILL.md' not in files:
            try:
                retire_setup_links(pair, checksum)
            except (Exception, KeyboardInterrupt):
                sys.exit('m2t: historical installer completed but setup link cleanup was not confirmed; '
                         'check the active version and retry the verified pin or update')
        return 0


API = 'https://api.github.com/repos/rocker-code/m2t'
RELEASES = 'https://github.com/rocker-code/m2t/releases'


class TransferError(Exception):
    pass


def download(path, limit, binary=False):
    url = API + path
    accept = 'application/octet-stream' if binary else 'application/vnd.github+json'
    with tempfile.TemporaryDirectory(prefix='m2t-transfer-') as directory:
        body = Path(directory) / 'response'
        for _ in range(4):
            result = subprocess.run([
                'curl', '-q', '-gs', '--proto', '=https', '--max-time', '90',
                '--max-filesize', str(limit), '-H', 'Accept: ' + accept,
                '-o', body, '-w', '%{http_code}\n%{redirect_url}', url,
            ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=95)
            if result.returncode:
                raise TransferError
            code, _, redirect = result.stdout.decode('ascii').partition('\n')
            if code == '200':
                require(0 < body.stat().st_size <= limit)
                return body.read_bytes()
            if code not in ('301', '302', '303', '307', '308'):
                raise TransferError
            require(binary and re.fullmatch(
                r'https://(?:release-assets|objects)\.githubusercontent\.com/[!-~]+', redirect))
            url = redirect
    raise TransferError


def metadata(path):
    return parse(download(path, MAX_FILE))


def tag_commit(tag):
    ref = metadata('/git/ref/tags/' + tag)
    require(ref['ref'] == 'refs/tags/' + tag)
    obj = ref['object']
    for depth in range(5):
        oid = obj['sha']
        require(re.fullmatch('[0-9a-f]{40}', oid))
        if obj['type'] == 'commit':
            return oid
        require(obj['type'] == 'tag' and depth < 4)
        annotated = metadata('/git/tags/' + oid)
        require(annotated['sha'] == oid and (depth or annotated['tag'] == tag))
        obj = annotated['object']


def asset(release, name, limit):
    item, = [a for a in release['assets'] if a['name'] == name]
    require(type(item['id']) is int and item['id'] > 0 and item['state'] == 'uploaded')
    path = '/releases/assets/' + str(item['id'])
    require(item['url'] == API + path and item['browser_download_url'] == (
        RELEASES + '/download/' + release['tag_name'] + '/' + name))
    require(type(item['size']) is int and 0 < item['size'] <= limit
            and re.fullmatch('sha256:[0-9a-f]{64}', item['digest']))
    return path, item['size'], item['digest'][7:]


def fetch(asset_info):
    path, size, checksum = asset_info
    data = download(path, size, binary=True)
    require(len(data) == size and sha256(data) == checksum)
    return data


def select_release(selector):
    release = metadata('/releases/' + ('tags/v' + selector if selector else 'latest'))
    tag = release['tag_name']
    version = tag[1:]
    require(tag.startswith('v') and valid_version(version))
    require(version == selector if selector else '-' not in version)
    require(release['draft'] is False and release['prerelease'] is ('-' in version)
            and release['published_at'] and type(release['id']) is int and release['id'] > 0
            and release['url'] == API + '/releases/' + str(release['id']))
    revision = tag_commit(tag)
    target = release.get('target_commitish', '')
    if re.fullmatch('[a-fA-F0-9]{40}', target):
        require(target.lower() == revision)
    record = asset(release, 'm2t-release.json', 16384)
    package = asset(release, f'm2t-{version}.tar.gz', MAX_PACKAGE)
    require(record[0] != package[0])
    pair = approved_pair(fetch(record), version, revision, package[1], package[2])
    paths = ('/releases/' + str(release['id']), record[0], package[0])
    return pair, package, paths


def resolve(selector):
    pair, package, paths = select_release(selector)
    return fetch(package), pair, package[2], paths


def main(mode, args):
    if args and (len(args) != 2 or args[0] != '--version' or not valid_version(args[1])):
        sys.exit('m2t: expected no arguments or --version <version> (for example 1.2.0)')
    try:
        data, pair, checksum, paths = resolve(args[1] if args else None)
        activate(data, pair, checksum, mode)
        # Log only canonical GitHub coordinates. Redirect targets can be signed.
        for path in paths:
            print('m2t: source ' + API + path)
        return 0
    except (TransferError, subprocess.TimeoutExpired):
        sys.exit('m2t: public download failed; check network and release availability, then retry later')
    except KeyboardInterrupt:
        sys.exit('m2t: download interrupted; retry when ready')
    except (ValueError, TypeError, KeyError, EOFError, tarfile.TarError, gzip.BadGzipFile):
        sys.exit('m2t: release verification failed; check the published version and retry')
    except Exception:
        sys.exit('m2t: installation failed; check local prerequisites and retry')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2:]))
