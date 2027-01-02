"""Exercise actual POSIX bootstraps and installed CLI with isolated API/Docker stubs."""
import copy
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tarfile
import unittest
from unittest.mock import patch
from package_test import dist, package, resources, runners, VERSION, RUNNER, SEARCH

ROOT = Path(__file__).resolve().parents[2]
REVISION = 'a' * 40
TREE = 'b' * 40
RECIPE_PATH = 'skills/m2t-integration-tests/search/recipe-version'
RECIPE = (ROOT / RECIPE_PATH).read_text().strip()
POLICY = package.LIB + 'compatibility.json'
ORIGINAL = Path(__file__).parent / 'fixtures/0.4.3'
ORIGINAL_CATALOG = json.loads((ORIGINAL / 'image-catalog.json').read_bytes())
SETUP = 'skills/m2t-setup/SKILL.md'

PROBE = b'''import pathlib, os, sys
pathlib.Path(os.environ["HOME"], "ran").write_text(sys.argv[2])
'''


class PublicRelease(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.log = self.root / 'requests'
        self.ran = self.home / 'ran'
        self.active = self.home / 'data/m2t/active'
        self.cli = self.home / '.local/bin/m2t'
        self.env = dict(PATH=f'{self.bin}:/usr/bin:/bin', HOME=str(self.home),
                        XDG_DATA_HOME=str(self.home / 'data'), XDG_CONFIG_HOME=str(self.home / 'config'),
                        TMPDIR=str(self.root), FIXTURE=str(self.root))
        self.stub('curl', r'''
import json, os, pathlib, sys
root = pathlib.Path(__file__).resolve().parents[1]
args = sys.argv[1:]
url = args[-1]
with (root / 'requests').open('a') as log:
    print(url, file=log)
if args == ['-fsSL', url] and url in ('https://m2t.run/install.sh', 'https://m2t.run/update.sh'):
    path = root / url.split('/')[-1]
    if path.name == 'update.sh':
        first = pathlib.Path.home() / 'update-seen'
        if first.exists() and (root / 'empty-repeat').exists():
            print('SENSITIVE_RESPONSE', file=sys.stderr)
            sys.exit(22)
        first.touch()
        if (root / 'update-stream').exists():
            path = root / 'update-stream'
    sys.stdout.buffer.write(path.read_bytes())
    sys.exit()
assert args[0].startswith('-q') and '-L' not in args and '--location' not in args
assert not any('authorization' in arg.lower() for arg in args)
if url.startswith('https://m2t.run/'):
    path = url.split('/')[-1]
    assert path in ('install.sh', 'update.sh')
    assert args[args.index('--proto')+1] == '=https'
    assert args[args.index('--max-filesize')+1] == '131072'
    assert not any(key.startswith(('GH_', 'GITHUB_', 'COMPOSER_', 'M2T_')) for key in os.environ)
    code = (root / 'http').read_text() if (root / 'http').exists() else '200'
else:
    routes = json.loads((root / 'routes').read_text())
    path, code = routes[url]
    assert args[args.index('--proto')+1] == '=https'
    assert args[args.index('-H')+1] == ('Accept: application/octet-stream' if
        '/releases/assets/' in url or 'githubusercontent.com/' in url else 'Accept: application/vnd.github+json')
if os.environ.get('FAIL_URL') == url:
    print('SENSITIVE_RESPONSE', file=sys.stderr)
    print('SENSITIVE_RESPONSE')
    sys.exit(28)
out = pathlib.Path(args[args.index('-o') + 1])
out.write_bytes((root / path).read_bytes())
print(code, end='')
''')
        self.routes = {}
        self.files = resources()
        self.files['install.py'] = PROBE
        self.release()

    def stub(self, name, code):
        path = self.bin / name
        path.write_text('#!/usr/bin/env python3\n' + code)
        path.chmod(0o755)

    def route(self, url, body, code='200'):
        path = 'body-' + dist.sha256(url.encode())
        self.routes[url] = (path, code)
        (self.root / path).write_bytes(body if isinstance(body, bytes) else json.dumps(body).encode())

    def release(self, version=VERSION, revision=REVISION, runner=RUNNER, asset_id=10, annotated=False,
                search=SEARCH):
        self.pair = dist.identity(version, revision, runner, search)
        tag = 'v' + version
        self.tag_url = dist.API + '/git/ref/tags/' + tag
        obj = dict(type='commit', sha=revision)
        if annotated:
            self.route(dist.API + '/git/tags/' + TREE, dict(sha=TREE, tag=tag, object=obj))
            obj = dict(type='tag', sha=TREE)
        self.route(self.tag_url, dict(ref='refs/tags/' + tag, object=obj))
        self.release_url = dist.API + '/releases/tags/' + tag
        self.meta = dict(tag_name=tag, prerelease='-' in version, draft=False, published_at='2026-12-24T00:00:00Z',
                         target_commitish='main', id=asset_id, url=dist.API + '/releases/' + str(asset_id))
        if (version, revision) in dist.PREVIOUS_RELEASES:
            # Simulate the published eager entry point without requiring tag history in CI.
            files = {name: self.files[name] for name in dist.PREVIOUS_MODES}
            files['install.py'] = files['install.py'].replace(b'    verify_recipe(package)', b'''
    run(['docker', 'info'], 'check Docker')
    run(['docker', 'compose', 'version'], 'check Compose')
    for kind in ('runner', 'search'):
        run(['docker', 'pull', '--platform', 'linux/amd64', package[kind]], 'public ' + kind + ' pull failed; retry')
''')
            self.repack(self.tar(files, dist.distribution(self.pair, files)))
        elif (version, revision) == (ORIGINAL_CATALOG['version'], ORIGINAL_CATALOG['revision']):
            # Use the published metadata even in a shallow clone. The current producer
            # must never assemble revision-1 packages.
            files = {name: data for name, data in self.files.items() if name != SETUP}
            files[POLICY] = (ORIGINAL / 'compatibility.json').read_bytes()
            files[dist.CATALOG] = (ORIGINAL / 'image-catalog.json').read_bytes()
            # Freeze the sorted v0.4.3 PACKAGE_MODES digest independently of
            # the producer. Simulate its installed reader in shallow CI.
            modes = {name: dist.PACKAGE_MODES[name] for name in files}
            self.assertEqual(dist.sha256(json.dumps(modes, sort_keys=True).encode()),
                             '82f7073a0d2e679c4f287ad41484fbdd7ca12bf78ab223a8983b1c607e3a47f5')
            files['distribution.py'] += b'\nPACKAGE_MODES = FIRST_CATALOG_MODES\n'
            self.repack(self.tar(files, dist.distribution(self.pair, files)))
        else:
            self.repack(package.archive(self.pair, self.files, runners(runner)))

    def original_release(self):
        images = ORIGINAL_CATALOG['images']
        self.release(ORIGINAL_CATALOG['version'], ORIGINAL_CATALOG['revision'],
                     images['php84']['ref'], asset_id=20, search=images['opensearch3']['ref'])

    def tar(self, files, manifest):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode='w:gz') as dest:
            for name, data in {**files, 'distribution.json': json.dumps(manifest).encode()}.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = dist.PACKAGE_MODES.get(name, 0o644)
                dest.addfile(info, io.BytesIO(data))
        return output.getvalue()

    def repack(self, data):
        self.data = data
        self.record = dist.approval(self.pair, len(data), dist.sha256(data))
        self.assets()

    def assets(self):
        self.meta['assets'] = []
        for name, data in ((self.record['package']['name'], self.data),
                           ('m2t-release.json', json.dumps(self.record).encode())):
            number = self.meta['id'] + len(self.meta['assets'])
            url = dist.API + '/releases/assets/' + str(number)
            self.route(url, data)
            self.meta['assets'].append(dict(name=name, id=number, url=url, size=len(data),
                state='uploaded', digest='sha256:' + dist.sha256(data),
                browser_download_url=f"{dist.RELEASES}/download/{self.meta['tag_name']}/{name}"))
        self.save()

    def save(self):
        self.route(self.release_url, self.meta)
        if '-' not in self.meta['tag_name']:
            self.route(dist.API + '/releases/latest', self.meta)

    def invoke(self, mode='install', *args, shell='sh', **extra):
        (self.root / 'routes').write_text(json.dumps(self.routes))
        return subprocess.run([shell, ROOT / f'scripts/{mode}.sh', *args], env=dict(self.env, **extra),
                              cwd=self.root, capture_output=True, timeout=30)

    def success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def rejected(self, *args, **extra):
        result = self.invoke('update', *args, **extra)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.ran.exists())
        self.assertFalse(os.path.lexists(self.active))
        self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)
        self.assertNotIn(b'Traceback', result.stderr)
        self.assertLess(len(result.stderr + result.stdout), 300)
        return result


class SelectionTest(PublicRelease):
    def test_release_coordinates_bind_policy_and_catalog_before_dispatch(self):
        self.original_release()
        original = self.data
        for case in ('version', 'commit', 'new policy', 'catalog', 'type', 'fixture', 'variant'):
            with self.subTest(case=case):
                self.original_release()
                files, manifest = dist.verify(original, self.pair, dist.sha256(original))
                policy, catalog = dist.parse(files[POLICY]), dist.parse(files[dist.CATALOG])
                if case in ('version', 'commit'):
                    # Keep tag, approval, manifest and catalog mutually consistent.
                    if case == 'version':
                        catalog['version'] = VERSION
                    else:
                        catalog['revision'] = REVISION
                    self.release(catalog['version'], catalog['revision'], self.pair['runner'],
                                 search=self.pair['search'])
                    manifest.update(self.pair)
                elif case == 'new policy':
                    policy = dist.parse(self.files[POLICY])
                    catalog['matrix_revision'] = 2
                elif case == 'catalog':
                    catalog['matrix_revision'] = 2
                elif case == 'type':
                    catalog['matrix_revision'] = True
                elif case == 'fixture':
                    policy['profiles'][1].update(versions=['2.4.8-p4'], fixture='2.4.8-p4')
                else:
                    policy['variants']['composer']['composer210'] = '2.11'
                for name, value in ((POLICY, policy), (dist.CATALOG, catalog)):
                    files[name] = json.dumps(value).encode()
                    manifest['files'][name].update(size=len(files[name]), sha256=dist.sha256(files[name]))
                self.repack(self.tar(files, manifest))
                self.assertIn(b'release verification failed', self.rejected().stderr)

    def test_inconsistent_catalog_rejected_before_dispatch(self):
        original = self.data
        for case in ('swap', 'missing', 'reference'):
            files, manifest = dist.verify(original, self.pair, dist.sha256(original))
            name = package.LIB + 'compatibility.json'
            policy = dist.parse(files[name])
            rows = policy['profiles']
            if case == 'swap':
                rows[0]['runner'], rows[1]['runner'] = rows[1]['runner'], rows[0]['runner']
                files[name] = json.dumps(policy).encode()
            elif case == 'missing':
                rows.pop()
                files[name] = json.dumps(policy).encode()
            else:
                name = dist.CATALOG
                files[name] = files[name].replace(b'ghcr.io', b'example')
            manifest['files'][name].update(size=len(files[name]), sha256=dist.sha256(files[name]))
            self.repack(self.tar(files, manifest))
            self.assertIn(b'release verification failed', self.rejected().stderr)

    def test_display_selection_stops_before_package_transfer(self):
        package_asset, record = self.meta['assets']
        (self.root / 'routes').write_text(json.dumps(self.routes))
        with patch.dict(os.environ, self.env, clear=True):
            pair, package_info, paths = dist.select_release(None)
            self.assertEqual(pair, self.pair)
            requests = [dist.API + '/releases/latest', self.tag_url, record['url']]
            self.assertEqual(self.log.read_text().splitlines(), requests)
            self.log.write_text('')
            self.assertEqual(dist.resolve(None), (self.data, pair, package_info[2], paths))
            self.assertEqual(self.log.read_text().splitlines(), requests + [package_asset['url']])

            self.record['revision'] = '0' * 40
            self.assets()
            (self.root / 'routes').write_text(json.dumps(self.routes))
            with self.assertRaises(ValueError):
                dist.select_release(None)

    def test_default_stable_and_exact_prerelease(self):
        self.files['install.py'] = PROBE.replace(b'sys.argv[2]', b'"rc-" + sys.argv[2]')
        self.release('1.3.0-rc.1', 'd' * 40, asset_id=20, annotated=True)
        for mode in ('install', 'update'):
            for version, expected in ((None, mode), (VERSION, mode), ('1.3.0-rc.1', 'rc-' + mode)):
                args = ['--version', version] if version else []
                self.log.write_text('')
                self.success(self.invoke(mode, *args, shell='dash'))
                self.assertEqual(self.ran.read_text(), expected)
                requests = self.log.read_text().splitlines()
                endpoint = '/releases/tags/v' + version if version else '/releases/latest'
                self.assertEqual(requests[0], dist.API + endpoint)
                self.assertEqual(requests.count(requests[0]), 1)
                self.assertEqual(len(requests), 5 if expected.startswith('rc-') else 4)
                self.assertNotIn('main', self.log.read_text())

    def test_unusable_release_and_conflicting_approval(self):
        stable = copy.deepcopy(self.meta)
        for changes in (dict(draft=True), dict(prerelease=True), dict(published_at=None),
                        dict(assets=[]), dict(assets=stable['assets'][:1]),
                        dict(assets=stable['assets']*2), dict(target_commitish='0'*40)):
            self.meta = dict(stable, **changes)
            self.save()
            self.rejected()
        self.meta = stable
        self.meta['tag_name'] = 'v1.2.1'
        self.save()
        self.rejected('--version', VERSION)
        self.release()
        self.record['revision'] = '0' * 40
        self.assets()
        self.rejected()
        self.release()
        self.route(self.tag_url, dict(ref='refs/tags/v1.2.0', object=dict(type='tree', sha=TREE)))
        self.rejected()

    def test_latest_cannot_be_prerelease_even_if_flag_is_false(self):
        self.release('1.3.0-rc.1')
        self.meta['prerelease'] = False
        self.route(dist.API + '/releases/latest', self.meta)
        self.save()
        self.rejected()
        self.rejected('--version', '1.3.0-rc.1')


class VerificationTest(PublicRelease):
    def test_crossed_skill_inventories_rejected_even_with_updated_manifest(self):
        for historical in (False, True):
            if historical:
                self.original_release()
            files, manifest = dist.verify(self.data, self.pair, dist.sha256(self.data))
            if historical:
                files[SETUP] = self.files[SETUP]
                manifest['files'][SETUP] = dict(size=len(files[SETUP]), mode=0o644, sha256=dist.sha256(files[SETUP]))
            else:
                del files[SETUP], manifest['files'][SETUP]
            self.repack(self.tar(files, manifest))
            self.assertIn(b'release verification failed', self.rejected().stderr)

    def test_asset_origins_redirects_and_bytes(self):
        asset = self.meta['assets'][0]
        url = asset['url']
        for changes in (dict(url='https://example.invalid/'), dict(browser_download_url='http://github.com'),
                        dict(size=dist.MAX_PACKAGE + 1), dict(id=99), dict(digest=None), dict(state='open')):
            original = asset.copy()
            asset.update(changes)
            self.save()
            self.rejected()
            asset.update(original)
        self.save()
        for redirect in ('http://objects.githubusercontent.com/file',
                         'https://release-assets.githubusercontent.com.bad.invalid/file',
                         'https://objects.githubusercontent.com@bad.invalid/file'):
            self.route(url, b'', '302\n' + redirect)
            self.rejected()
            self.assertNotIn(redirect, self.log.read_text())
        for body in (self.data[:-1], self.data + b'X', b'X' + self.data[1:]):
            self.route(url, body)
            self.rejected()
        redirect = 'https://release-assets.githubusercontent.com/file?sig=SENSITIVE_RESPONSE'
        self.route(url, b'', '302\n' + redirect)
        self.route(redirect, b'', '302\n' + redirect)
        self.rejected()
        self.route(redirect, self.data)
        result = self.invoke()
        self.success(result)
        self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)

    def test_untrusted_archive_never_runs_or_extracts(self):
        original = self.data
        outside = self.root / 'escape'
        for case in ('../escape', str(outside), 'unexpected', 'symlink', 'hardlink', 'device',
                     'missing', 'duplicate', 'setuid', 'executable', 'changed', 'manifest',
                     'duplicate-key', 'too-large', 'setup-link'):
            with self.subTest(case=case):
                output = io.BytesIO()
                with tarfile.open(fileobj=io.BytesIO(original)) as src, \
                        tarfile.open(fileobj=output, mode='w:gz') as dest:
                    for info in src:
                        data = src.extractfile(info).read()
                        if info.name == 'distribution.json':
                            if case == 'duplicate-key':
                                data = b'{"schema":1,' + data[1:]
                            elif case == 'manifest':
                                data = data.replace(REVISION.encode(), b'0' * 40)
                        if info.name == SETUP and case == 'setup-link':
                            info.type, info.linkname, data = tarfile.SYMTYPE, str(outside), b''
                        if info.name == dist.PREFIX + 'SKILL.md':
                            if case == 'missing':
                                continue
                            if case == 'duplicate':
                                dest.addfile(info, io.BytesIO(data))
                            if case in ('symlink', 'hardlink', 'device'):
                                info.type = dict(symlink=tarfile.SYMTYPE, hardlink=tarfile.LNKTYPE,
                                                 device=tarfile.CHRTYPE)[case]
                                info.linkname = str(outside)
                                data = b''
                            if case in ('setuid', 'executable'):
                                info.mode = 0o4755 if case == 'setuid' else 0o755
                            if case in ('../escape', str(outside), 'unexpected'):
                                info.name = case
                            if case == 'changed':
                                data += b'X'
                            if case == 'too-large':
                                data = bytes(dist.MAX_FILE + 1)
                        info.size = len(data)
                        dest.addfile(info, io.BytesIO(data))
                self.repack(output.getvalue())
                self.rejected()
                self.assertFalse(outside.exists())
                self.assertEqual(list(self.home.iterdir()), [])
                self.assertFalse(list(self.root.glob('m2t-*')))
        self.repack(gzip.compress(bytes(dist.MAX_EXPANDED + 1)))
        self.rejected()


class TransferTest(PublicRelease):
    def test_constant_requests(self):
        for size in (1, dist.MAX_FILE):
            self.files[dist.PREFIX + 'SKILL.md'] = b'A' * size
            self.release()
            self.log.write_text('')
            self.success(self.invoke())
            self.assertEqual(len(self.log.read_text().splitlines()), 4)
            self.assertNotRegex(self.log.read_text(), r'git/(trees|blobs)')

    def test_transport_errors_and_sensitive_responses(self):
        for url in (dist.API + '/releases/latest', self.tag_url, *(a['url'] for a in self.meta['assets'])):
            self.assertIn(b'retry later', self.rejected(FAIL_URL=url).stderr)
            for code in ('403', '429', '500', '200'):
                self.route(url, b'SENSITIVE_RESPONSE', code)
                self.assertIn(b'retry', self.rejected().stderr)
                self.release()


class DistributionTest(PublicRelease):
    def setUp(self):
        super().setUp()
        self.files = resources()
        self.release()
        self.stub('docker', r'''
import json, os, pathlib, sys
root = pathlib.Path(__file__).resolve().parents[1]
args = sys.argv[1:]
with (root / 'requests').open('a') as log:
    print('docker', *args, file=log)
if args[0] == '--config':
    assert not list(pathlib.Path(args[1]).iterdir())
    args = args[2:]
    if args[:3] == ['image', 'inspect', '--format']:
        print('linux/amd64')
        sys.exit()
if args == ['info'] or args == ['compose', 'version'] or args[:2] == ['volume', 'ls']:
    sys.exit()
if args[0] == 'version':
    print('linux/amd64' if 'Arch' in args[-1] else '27.0')
    sys.exit()
if args[0] == 'run' and args[-2:] == ['php', '-v']:
    print('PHP 8.4')
    sys.exit()
if args[0] == 'run' and args[-2:] == ['git', 'status']:
    sys.exit()
if args == ['image', 'ls', '-a', '-q']:
    home = pathlib.Path(os.environ['HOME'])
    assert not (home / '.composer').exists()
    assert not any(key.startswith(('GH_', 'GITHUB_', 'COMPOSER_', 'M2T_')) for key in os.environ)
    assert json.loads((pathlib.Path(os.environ['DOCKER_CONFIG']) / 'config.json').read_text()) == {'auths': {}}
    assert not list(pathlib.Path(os.environ['PATH']).glob('docker-credential-*'))
    if (root / 'cached').exists():
        print('SENSITIVE_RESPONSE')
    sys.exit()
if args[0] == 'pull':
    if os.environ.get('FAIL_PULL') in ('1', args[-1]) or (root / 'fail-pull').exists():
        print('SENSITIVE_RESPONSE docker login', file=sys.stderr)
        sys.exit(1)
    (root / args[-1].split(':')[-1]).touch()
    sys.exit()
if args[:2] == ['image', 'inspect']:
    if os.environ.get('DAEMON_DOWN'):
        sys.exit('Cannot connect to Docker: SENSITIVE_RESPONSE')
    if os.environ.get('COLD') and not (root / args[-1].split(':')[-1]).exists():
        print('Error response from daemon: No such image: ' + args[-1], file=sys.stderr)
        sys.exit(1)
    if args[-1] == 'custom:runtime' or '-f' in args:
        print('sha256:' + '3' * 64)
    else:
        print(json.dumps([json.loads((root / 'images').read_text())[args[-1]]]))
    sys.exit()
sys.exit(2)
''')

    def release(self, *args, **kwargs):
        super().release(*args, **kwargs)
        p = self.pair
        self.images = {}
        for ref in (p['runner'], p['search']):
            runner = ref == p['runner']
            labels = {'org.opencontainers.image.source': 'https://github.com/rocker-code/m2t',
                      'org.opencontainers.image.revision': p['revision'] if runner else '9' * 40,
                      'org.opencontainers.image.version': p['version'] if runner else RECIPE,
                      'm2t.kind': 'runner' if runner else 'opensearch-minimum'}
            if runner:
                labels.update({'m2t.variant': 'php84', 'm2t.search.image': p['search'], 'm2t.search.recipe': RECIPE})
            else:
                recipe = dist.PREFIX + 'search'
                tree = subprocess.check_output(['git', 'rev-parse', 'HEAD:' + recipe], cwd=ROOT, text=True)
                labels.update({'m2t.search.recipe-tree': tree.strip(),
                               'm2t.opensearch.upstream.version': RECIPE.split('-')[0],
                               'm2t.opensearch.upstream.sha512': self.files[recipe + '/archive.sha512'].decode().split()[0]})
            self.images[ref] = dict(Os='linux', Architecture='amd64', Id=ref.split('@')[1],
                                    RepoDigests=[ref], Config=dict(Labels=labels))
        for name, ref in runners(p['runner']).items():
            image = json.loads(json.dumps(self.images[p['runner']]))
            image.update(Id=ref.split('@')[1], RepoDigests=[ref])
            image['Config']['Labels']['m2t.variant'] = name
            self.images[ref] = image
        for ref in dist.UPSTREAM.values():
            self.images[ref] = dict(Os='linux', Architecture='amd64', Id=ref.split('@')[1],
                                    RepoDigests=[ref.removeprefix('docker.io/').removeprefix('library/')])
        self.save_images()

    def save_images(self):
        (self.root / 'images').write_text(json.dumps(self.images))

    def check_skills(self, *, setup=True, default=False):
        active = self.home / '.local/share/m2t/active' if default else self.active
        for agent in ('.codex', '.config/opencode' if default else 'config/opencode'):
            for skill in (dist.PREFIX, dist.SETUP):
                link = self.home / agent / skill
                if skill == dist.SETUP and not setup:
                    self.assertFalse(os.path.lexists(link))
                    continue
                self.assertEqual(os.readlink(link), str(active / skill))
                self.assertEqual(link.resolve(strict=True), active.resolve() / skill)
                self.assertEqual((link / 'SKILL.md').read_bytes(), (ROOT / skill / 'SKILL.md').read_bytes())

    def test_both_shells_reinstall_update_and_installed_cli(self):
        for shell in ('sh', 'dash'):
            for mode in ('install', 'update'):
                result = self.invoke(mode, shell=shell, M2T_RUNNER_IMAGE='custom:runtime')
                self.success(result)
                self.check_skills()
                self.assertIn(b'export PATH=', result.stdout)
                for text in (VERSION, REVISION, RUNNER, SEARCH, str(self.cli), 'new OpenCode/Codex'):
                    self.assertIn(text.encode(), result.stdout)
        self.assertEqual(len(list((self.active.parent / 'versions').iterdir())), 1)
        for project in ('project-a', 'project-b'):
            working = self.root / project
            working.mkdir()
            sentinel = working / 'composer.json'
            sentinel.write_text('untouched')
            cli = subprocess.run([str(self.cli), '--help'], cwd=working, env=self.env,
                                 capture_output=True)
            self.success(cli)
            self.assertEqual(sentinel.read_text(), 'untouched')
        self.assertTrue((self.home / '.codex/skills/m2t-integration-tests/SKILL.md').is_file())
        self.assertTrue((self.home / 'config/opencode/skills/m2t-integration-tests/SKILL.md').is_file())
        expected_skill = (ROOT / 'skills/m2t-integration-tests/SKILL.md').read_bytes()
        for destination in (self.home / '.codex/skills/m2t-integration-tests/SKILL.md',
                            self.home / 'config/opencode/skills/m2t-integration-tests/SKILL.md'):
            self.assertEqual(destination.read_bytes(), expected_skill)
            self.assertIn(b'm2t exec -- php -v', destination.read_bytes())
            self.assertIn(b'user explicitly asks you to follow', destination.read_bytes())
            self.assertIn(b'm2t logs <id> --tail 30', destination.read_bytes())
            self.assertIn(b'e2e status', destination.read_bytes())
            for phrase in (b'withhold both URLs', b'`preview` can accompany an input error',
                           b'preserve busy or ambiguous targets', b'Never use `reset` to switch applications',
                           b'down --sandbox-id suite-a --yes --json', b'--sandbox-id suite-b --json'):
                self.assertIn(phrase, destination.read_bytes())
            self.assertIn(b'explicit permission', destination.read_bytes())
            self.assertIn(b'only two generated files', destination.read_bytes())
            self.assertIn(b'--integration-config custom.xml', destination.read_bytes())
            for phrase in (b'https://m2t.run/install.sh', b'https://m2t.run/update.sh',
                           b'diagnose PATH', b'Never update automatically', b'$HOME/.composer/auth.json',
                           b'Never search other checkouts', b'Preserve exit 70', b'manifest.json',
                           b'ask permission', b'without updating', b'pipefail', b'm2t --help',
                           b'm2t: install complete', b'm2t: update complete'):
                self.assertIn(phrase, destination.read_bytes())
            for payload in ('lib/e2e.py', 'lib/e2e_inputs.py', 'lib/e2e_runtime.py', 'compose/e2e.yaml',
                            'lib/project.py', 'lib/logs.py', 'templates/env.php.template'):
                self.assertTrue((destination.parent / 'scripts' / payload).is_file())
        state = self.home / '.local/state/m2t'
        state.mkdir(parents=True, mode=0o700)
        (state / 'executions').mkdir(mode=0o700)
        execution = state / 'executions/unit-20260101T000000Z-1234abcd'
        execution.mkdir(mode=0o700)
        log = execution / 'output.log'
        log.write_bytes(b'first\nlast\n')
        log.chmod(0o600)
        result = subprocess.run([str(self.cli), 'logs', execution.name, '--tail', '1'],
                                cwd=working, env=self.env, capture_output=True, timeout=5)
        self.success(result)
        self.assertEqual(result.stdout, b'last\n')
        self.assertIn(str(log).encode(), result.stderr)
        # Filesystem delivery does not prove that a fresh agent discovers or invokes the skill.
        calls = [line for line in self.log.read_text().splitlines() if line.startswith('docker ')]
        self.assertEqual(calls, [])
        self.assertFalse((self.active / 'runner').exists())
        script = '''M2T_HOME="$1/scripts"; M2T_SOURCE=; source "$M2T_HOME/lib/image.sh";
        m2t_die() { exit 90; }; m2t_ensure_runner_image; printf '%s' "$M2T_RUNNER_IMAGE"'''
        for override in ('', 'custom:runtime'):
            environment = dict(self.env, M2T_RUNNER_IMAGE=override)
            result = subprocess.run(['bash', '-c', script, '-', str(self.active / 'skills/m2t-integration-tests')],
                                    env=environment, capture_output=True)
            self.success(result)
            self.assertEqual(result.stdout.decode(), override or RUNNER)

    def test_no_docker_installed(self):
        (self.bin / 'docker').unlink()
        for tool in 'sh bash cat dirname python3 readlink flock sha256sum realpath timeout'.split():
            (self.bin / tool).symlink_to(shutil.which(tool))
        for mode in ('install', 'install', 'update'):
            self.success(self.invoke(mode, PATH=str(self.bin)))

    def test_original_catalog_install_upgrade_and_rollback(self):
        self.original_release()
        pin = ('--version', '0.4.3')

        def check_active(revision):
            active = self.active.resolve()
            self.assertEqual(self.cli.resolve(), active / dist.PREFIX / 'scripts/m2t')
            for agent in ('.codex', 'config/opencode'):
                self.assertEqual((self.home / agent / dist.PREFIX).resolve(), active / dist.PREFIX)
            self.assertEqual(dist.parse((active / POLICY).read_bytes())['revision'], revision)
            self.assertEqual(dist.parse((active / dist.CATALOG).read_bytes())['matrix_revision'], revision)
            self.success(self.tool('--help'))
            self.check_skills(setup=revision == 2)
            version = self.tool('--version')
            self.success(version)
            self.assertIn(b'0.4.3' if revision == 1 else VERSION.encode(), version.stdout)
            return active

        self.success(self.invoke())
        old = check_active(1)
        for mode, args in (('install', pin), ('update', ()), ('update', pin)):
            self.success(self.invoke(mode, *args))
            self.assertEqual(check_active(1), old)
        self.release()
        self.success(self.invoke('update'))
        new = check_active(2)
        self.assertNotEqual(new, old)
        self.success(self.invoke('update'))
        self.assertEqual(check_active(2), new)
        self.success(self.invoke('update', *pin))
        self.assertEqual(check_active(1), old)
        self.success(self.invoke('update'))
        self.assertEqual(check_active(2), new)
        self.success(self.invoke('update', *pin))
        self.assertEqual(check_active(1), old)
        self.assertEqual((old / POLICY).read_bytes(), (ORIGINAL / 'compatibility.json').read_bytes())
        (old / POLICY).write_bytes(b'{}')
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.assertEqual(self.active.resolve(), old)
        self.assertEqual((old / POLICY).read_bytes(), b'{}')
        self.assertNotIn('docker ', self.log.read_text())

    def test_functional_upgrade_repeat_and_rollback(self):
        from package_test import source
        pin = '0.4.4'
        revision = 'cc00703de880b79204e1ea2d31c24622fd7ec130'
        candidate = self.files
        # A full clone can exercise the original tracked installer and CLI.
        # In shallow CI keep the inventory and activation contract covered.
        if subprocess.run(['git', 'cat-file', '-e', revision], cwd=ROOT, stderr=subprocess.DEVNULL).returncode == 0:
            self.files = {name: subprocess.check_output(['git', 'show', revision + ':' + source(name)], cwd=ROOT)
                          for name in candidate}
        self.release(pin, revision, asset_id=20)
        self.success(self.invoke('install', '--version', pin))
        old = self.active.resolve()
        self.files = candidate
        self.release()
        self.success(self.invoke('update'))
        active = self.active.resolve()
        self.assertNotEqual(old, active)
        self.assertEqual(json.loads((old / 'manifest.json').read_text())['files'].keys(),
                         json.loads((active / 'manifest.json').read_text())['files'].keys())
        self.success(self.invoke('update'))
        self.assertEqual(self.active.resolve(), active)
        help_result = self.tool('functional', '--help')
        self.success(help_result)
        self.assertIn(b'M2tStorefrontProductTest', help_result.stdout)
        refused = self.tool('functional', 'unknown', '--filter', 'secret')
        self.assertEqual((refused.returncode, refused.stdout), (64, b''))
        self.assertLess(len(refused.stderr), 256)
        self.assertNotIn(b'secret', refused.stderr)
        self.success(self.invoke('update', '--version', pin))
        self.assertEqual(self.active.resolve(), old)
        self.assertNotIn('docker ', self.log.read_text())

    def test_historic_pin_upgrade_and_rollback(self):
        pin = '0.3.0-rc.4'
        old_runner = dist.RUNNER + '@sha256:' + '6'*64
        self.release(pin, dict(dist.PREVIOUS_RELEASES)[pin], old_runner, asset_id=20)
        self.success(self.invoke('install', '--version', pin))
        old = self.active.resolve()
        self.assertFalse((old / dist.CATALOG).exists())
        self.assertEqual(self.pulls(), [old_runner, SEARCH])
        paths = [self.home / name for name in ('.cache/m2t/vendor', '.local/state/m2t/sandbox',
                                               '.local/bin/other', 'project/.m2t/config.json')]
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('keep')
        self.log.write_text('')
        self.success(self.invoke('update'))
        current = self.active.resolve()
        self.assertNotEqual(old, current)
        self.assertNotIn('docker ', self.log.read_text())
        self.success(self.tool('--help'))
        for agent in ('.codex', 'config/opencode'):
            self.assertEqual((self.home / agent / dist.PREFIX).resolve(), current / dist.PREFIX)
        for path in paths:
            self.assertEqual(path.read_text(), 'keep')
        failed = self.invoke('update', '--version', pin, FAIL_PULL=SEARCH)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(b'public search pull failed', failed.stderr)
        self.assertEqual(self.active.resolve(), current)
        self.check_skills()
        self.success(self.invoke('update', '--version', pin))
        self.assertEqual(self.active.resolve(), old)
        self.check_skills(setup=False)
        self.success(self.tool('--help'))

    def pulls(self):
        return [line.split()[-1] for line in self.log.read_text().splitlines() if line.startswith('docker pull ')]

    def tool(self, *args, **extra):
        return subprocess.run([self.cli, *args], cwd=self.root, env=dict(self.env, **extra),
                              capture_output=True, timeout=15)

    def minimum(self, **extra):
        lib = self.active.resolve() / package.LIB
        return subprocess.run(['python3', '-IB', '-c', '''
import pathlib, sys
lib = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(lib))
import search_runtime
try:
    print(search_runtime.minimum(lib.parent / '..', None)[0])
except ValueError as error:
    sys.exit(str(error))
''', lib], env=dict(self.env, **extra), capture_output=True)

    def test_installed_reader_and_tampered_resources(self):
        self.success(self.invoke())
        root = self.active.resolve()
        reader = root / package.LIB / 'image_catalog.py'

        def read(name):
            return subprocess.run(['python3', '-IB', reader, root, name], env=self.env, capture_output=True)

        for name, expected in dist.catalog(self.pair, runners(RUNNER))['images'].items():
            self.assertEqual(json.loads(read(name).stdout), expected)
        self.assertEqual(read('unknown').returncode, 78)
        for name in ('runner-image', 'search-image', 'manifest.sha256', 'manifest.json', dist.CATALOG,
                     package.LIB + 'compatibility.json', RECIPE_PATH, dist.PREFIX + 'search/opensearch.yml'):
            path = root / name
            backup = self.root / 'backup'
            path.rename(backup)
            for kind in ('missing', 'link', 'modified'):
                if kind == 'link':
                    path.symlink_to(backup)
                if kind == 'modified':
                    path.unlink()
                    path.write_bytes(backup.read_bytes() + b' ')
                with self.subTest(name=name, kind=kind):
                    self.assertEqual(read('php84').returncode, 78)
                    self.assertNotEqual(self.minimum().returncode, 0)
            backup.replace(path)
        self.assertNotIn('docker ', self.log.read_text())

    def test_standalone_tool_after_read_only_commands(self):
        self.success(self.invoke())
        self.success(self.tool('--help'))
        self.assertEqual(self.tool('--version').stdout.strip(), VERSION.encode())
        doctor = self.tool('doctor')
        self.assertIn(b'docker', doctor.stdout.lower())
        self.assertEqual(self.pulls(), [])
        for _ in range(2):
            self.success(self.tool('exec', '--', 'php', '-v', COLD='1'))
            self.assertEqual(self.pulls(), [RUNNER])
        self.assertNotIn(SEARCH, self.log.read_text())

    def test_project_resolves_after_update(self):
        project = self.root / 'project'
        subprocess.run(['git', 'init', '-q', project], check=True)
        (self.home / '.composer').mkdir()
        (self.home / '.composer/auth.json').write_text('{}')
        self.success(self.invoke())

        def use():
            self.success(self.tool('--worktree', project, 'git', 'status', COLD='1'))
            self.success(self.minimum(COLD='1'))

        use()
        self.assertEqual(self.pulls(), [RUNNER, SEARCH])
        self.log.write_text('')
        # Isolate an unrelated-only catalog change. A second installation may use
        # the same warm pair; an existing immutable directory must reject new bytes.
        variants = dict(runners(RUNNER), php85=dist.RUNNER + '@sha256:' + '6'*64)
        self.repack(package.archive(self.pair, self.files, variants))
        self.assertNotEqual(self.invoke('update').returncode, 0)
        other = self.root / 'other'
        other.mkdir()
        env = dict(self.env, HOME=str(other), XDG_DATA_HOME=str(other / 'data'),
                   XDG_CONFIG_HOME=str(other / 'config'))
        with patch.object(self, 'env', env), patch.object(self, 'cli', other / '.local/bin/m2t'), \
                patch.object(self, 'active', other / 'data/m2t/active'):
            (other / '.composer').mkdir()
            self.success(self.invoke('update'))
            use()
            self.assertEqual(self.pulls(), [])
            self.assertNotIn(variants['php85'], self.log.read_text())
        # The next release's required pair is already cached by another project.
        runner = dist.RUNNER + '@sha256:' + '7'*64
        self.release('1.2.1', 'd'*40, runner)
        (self.root / runner.split(':')[-1]).touch()
        self.success(self.invoke('update'))
        use()
        self.assertEqual(self.pulls(), [])
        self.assertIn('docker image inspect -- ' + runner, self.log.read_text())
        self.assertNotIn(variants['php85'], self.log.read_text())
        (self.root / SEARCH.split(':')[-1]).unlink()
        use()
        self.assertEqual(self.pulls(), [SEARCH])
        changed = dist.RUNNER + '@sha256:' + '5'*64
        self.release('1.2.2', 'b'*40, changed)
        self.success(self.invoke('update'))
        use()
        self.assertEqual(self.pulls(), [SEARCH, changed])
        self.assertNotRegex(self.log.read_text(), r'prune|docker (image rm|rmi)|:main')

    def test_only_the_paired_runtime_and_compatible_recipe_are_accepted(self):
        self.success(self.invoke())
        index = dist.SEARCH + '@sha256:' + '4' * 64
        for ref, key, wrong in (
                (RUNNER, 'Id', 'invalid'), (RUNNER, 'm2t.variant', 'php85'),
                (RUNNER, 'org.opencontainers.image.revision', '1'*40),
                (SEARCH, 'm2t.opensearch.upstream.version', 'invalid'),
                (RUNNER, 'Architecture', 'arm64'), (SEARCH, 'Os', 'other'),
                (SEARCH, 'RepoDigests', [index]), (RUNNER, 'RepoDigests', [SEARCH]),
                (RUNNER, 'm2t.search.image', index), (RUNNER, 'm2t.search.recipe', 'wrong'),
                (RUNNER, 'org.opencontainers.image.version', '0.1.0'), (SEARCH, 'm2t.kind', 'runner'),
                (RUNNER, 'org.opencontainers.image.source', 'unrelated'),
                (SEARCH, 'm2t.search.recipe-tree', '7'*40), (SEARCH, 'm2t.opensearch.upstream.sha512', '0'*128)):
            with self.subTest(field=key):
                image = self.images[ref]
                obj = image if key in image else image['Config']['Labels']
                original, obj[key] = obj[key], wrong
                self.save_images()
                self.log.write_text('')
                result = self.tool('exec', '--', 'php', '-v') if ref == RUNNER else self.minimum()
                self.assertNotEqual(result.returncode, 0)
                self.assertNotRegex(self.log.read_text(), r'docker (run|pull) ')
                obj[key] = original
        self.assertNotEqual(self.minimum(COLD='1').returncode, 0)
        self.assertIn('docker pull ', self.log.read_text())

    def test_managed_runner_cannot_fall_back_to_a_tag(self):
        self.success(self.invoke())
        version = self.active.resolve()
        runner = version / 'runner-image'
        script = '''M2T_HOME="$1/scripts"; M2T_SOURCE=; M2T_EX_CONFIG=78
        source "$M2T_HOME/lib/image.sh"
        m2t_die() { echo "$2" >&2; exit "$1"; }
        m2t_ensure_runner_image; printf '%s' "$M2T_RUNNER_IMAGE"'''

        def check(skill):
            return subprocess.run(['bash', '-c', script, '-', str(skill)], env=self.env, capture_output=True)

        self.log.write_text('')
        runner.unlink()
        for value in (None, dist.RUNNER + ':main', dist.RUNNER + '@sha256:' + '7'*64):
            if value:
                runner.write_text(value + '\n')
            result = check(version / dist.PREFIX)
            self.assertEqual(result.returncode, 78)
            self.assertIn(b'restore a verified', result.stderr)
        self.assertEqual(self.log.read_text(), '')
        standalone = self.root / 'standalone' / dist.PREFIX
        shutil.copytree(version / dist.PREFIX, standalone)
        self.assertEqual(check(standalone).stdout.decode(), dist.RUNNER + ':main')

    def test_release_job_anonymous_exact_version_and_denied_access(self):
        from release_artifacts import fingerprint
        for version, revision in ((VERSION, REVISION), ('1.3.0-rc.1', 'd' * 40)):
            self.release(version, revision)
            # The delivery job compares exact public bytes as well as schema.
            record = json.dumps(self.record, sort_keys=True).encode() + b'\n'
            asset = self.meta['assets'][1]
            asset.update(size=len(record), digest='sha256:' + dist.sha256(record))
            self.route(asset['url'], record)
            self.save()
            (self.root / 'routes').write_text(json.dumps(self.routes))
            variants = {name: dict(index=ref, runtime=ref, config=ref.split('@')[1], smoke=True, attestations=True)
                        for name, ref in runners(RUNNER).items()}
            pair = dict(self.pair, package_sha256=dist.sha256(self.data), variants=variants, recipe=RECIPE,
                        runner_runtime=RUNNER, runner_config=variants['php84']['config'], search_smoke=True,
                        upstream_sha512=self.files[dist.PREFIX + 'search/archive.sha512'].decode().split()[0])
            build = dict(context=dict(tag='v'+version), pair=pair)
            env = dict(self.env, BUILD=json.dumps(build), BUILD_DIGEST=fingerprint(build))
            for failure in [{}, {'FAIL_PULL': SEARCH}, {'FAIL_PULL': RUNNER},
                            {'FAIL_PULL': variants['php85']['index']}, {'FAIL_PULL': dist.UPSTREAM['valkey9']},
                            *({'FAIL_URL': item['url']} for item in self.meta['assets'])]:
                self.log.write_text('')
                result = subprocess.run(['python3', '-IB', ROOT / 'scripts/release-images.py', 'public'],
                                        env=dict(env, **failure), cwd=self.root, capture_output=True)
                self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)
                if failure:
                    self.assertNotEqual(result.returncode, 0)
                else:
                    self.success(result)
                    log = self.log.read_text()
                    self.assertIn(self.release_url, log)
                    self.assertNotIn('releases/latest', log)
                    for ref in (*runners(RUNNER).values(), SEARCH, *dist.UPSTREAM.values()):
                        self.assertIn(' pull --platform linux/amd64 ' + ref, log)

    def test_read_only_candidate_uses_same_installer_without_network_selection(self):
        subprocess.run(['git', 'init', '-q', self.root], check=True)
        subprocess.run(['git', '-C', self.root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        'commit', '-qm', 'fixture', '--allow-empty'], check=True)
        revision = subprocess.check_output(['git', '-C', self.root, 'rev-parse', 'HEAD'], text=True).strip()
        self.release(revision=revision)
        evidence = self.root / 'release-evidence'
        evidence.mkdir()
        archive = evidence / f'm2t-{VERSION}.tar.gz'
        archive.write_bytes(self.data)
        checksum = dist.sha256(self.data)
        env = dict(self.env, GITHUB_REPOSITORY='rocker-code/m2t', GITHUB_EVENT_NAME='push',
                   GITHUB_REF='refs/tags/v' + VERSION)
        command = ['python3', '-IB', ROOT / 'scripts/release-images.py', 'install-candidate',
                   RUNNER, SEARCH, checksum]
        self.success(subprocess.run(command, cwd=self.root, env=env, capture_output=True))
        self.assertFalse(self.log.exists())
        self.success(self.tool('exec', '--', 'php', '-v', COLD='1'))
        self.success(self.minimum(COLD='1'))
        self.assertEqual(self.pulls(), [RUNNER, SEARCH])
        self.assertEqual(json.loads((self.active / 'manifest.json').read_bytes())['package_sha256'], checksum)
        archive.write_bytes(self.data + b'changed')
        self.assertNotEqual(subprocess.run(command, cwd=self.root, env=env, capture_output=True).returncode, 0)

    def test_public_scripts_without_docker_or_releases(self):
        (self.bin / 'docker').unlink()
        for mode in ('install', 'update'):
            shutil.copy(ROOT / f'scripts/{mode}.sh', self.root)

        def check():
            return subprocess.run(['python3', '-IB', ROOT / 'scripts/smoke-public.py', '--scripts-only'],
                                  env=dict(self.env, GH_TOKEN='SENSITIVE_RESPONSE'),
                                  cwd=self.root, capture_output=True)

        result = check()
        self.success(result)
        self.assertEqual(self.log.read_text().splitlines(),
                         ['https://m2t.run/install.sh', 'https://m2t.run/update.sh'])
        for event in json.loads(result.stdout):
            self.assertEqual(event['http'], 200)
            self.assertTrue(event['matched'])
            self.assertEqual(event['sha256'], dist.sha256((self.root / event['script'].split('/')[-1]).read_bytes()))
        update = self.root / 'update.sh'
        original = update.read_bytes()
        for code, body in [('302', original), ('404', original), ('200', b'<html>SENSITIVE_RESPONSE'),
                           ('200', (self.root / 'install.sh').read_bytes()), ('200', original + b'\n')]:
            with self.subTest(code=code, size=len(body)):
                update.write_bytes(body)
                (self.root / 'http').write_text(code)
                failed = check()
                self.assertNotEqual(failed.returncode, 0)
                self.assertIn(b'script comparison', failed.stderr)
                self.assertNotIn(b'SENSITIVE_RESPONSE', failed.stdout + failed.stderr)
                self.assertNotIn('matched', json.loads(failed.stdout)[-1])

    def test_anonymous_smoke_with_simulated_endpoints(self):
        for mode in ('install', 'update'):
            shutil.copy(ROOT / f'scripts/{mode}.sh', self.root)
        self.stub('docker-credential-pass', 'raise SystemExit(1)')
        first = self.images.copy()
        other = dist.RUNNER + '@sha256:' + '6' * 64
        self.release('1.3.0-rc.1', '1' * 40, other, asset_id=20)
        self.images.update(first)
        self.save_images()
        (self.root / 'routes').write_text(json.dumps(self.routes))
        env = dict(self.env, GH_TOKEN='SENSITIVE_RESPONSE', M2T_RUNNER_IMAGE='other',
                   COMPOSER_AUTH='SENSITIVE_RESPONSE', DOCKER_CONFIG='/unwanted')

        def check():
            return subprocess.run(['python3', '-IB', ROOT / 'scripts/smoke-public.py',
                                   '--expect-stable', VERSION, '--version', '1.3.0-rc.1'],
                                  env=env, cwd=self.root, capture_output=True)

        (self.root / 'cached').touch()
        rejected = check()
        self.assertNotEqual(rejected.returncode, 0)
        self.assertNotIn(b'SENSITIVE_RESPONSE', rejected.stdout + rejected.stderr)
        self.assertNotIn('https:', self.log.read_text())
        (self.root / 'cached').unlink()
        result = check()
        self.success(result)
        self.assertNotRegex(result.stdout + result.stderr, b'SENSITIVE_RESPONSE|signature|token|private')
        store, install, update, *events = json.loads(result.stdout)
        self.assertTrue(install['matched'] and update['matched'])
        self.assertTrue(store['empty'])
        self.assertEqual([e['version'] for e in events], [VERSION, '1.3.0-rc.1', VERSION, VERSION])
        for e, mode in zip(events, ['install', 'install', 'update', 'update']):
            self.assertEqual(e['script'], f'https://m2t.run/{mode}.sh')
            self.assertIn(e['script'], e['command'])
            if e['action'] == 'pin':
                self.assertIn('sh "$d/script" --version 1.3.0-rc.1', e['command'])
            else:
                self.assertEqual(e['command'], f'curl -fsSL https://m2t.run/{mode}.sh | sh')
            self.assertEqual(e['stage'], 'verified')
            self.assertEqual(e['completion'], f"m2t: {mode} complete; version {e['version']}; revision {e['revision']}")
            self.assertEqual((e['runner_status'], e['search_status']), (0, 0))
            self.assertEqual(e['acquisition'], 'anonymous pull')
            self.assertEqual((e['runner_pull_status'], e['search_pull_status']), (0, 0))
            self.assertEqual((e['status'], e['help_status']), (0, 0))
            self.assertEqual(e['help_command'], 'm2t --help')
            self.assertEqual(len(e['sources']), 3)
            self.assertCountEqual(e['skills'], [f'$HOME/{base}/skills/{skill}'
                                  for base in ('.codex', 'config/opencode')
                                  for skill in ('m2t-setup', 'm2t-integration-tests')])
            self.assertEqual(e['search'], SEARCH)
            self.assertEqual(e['runner'], RUNNER if e['version'] == VERSION else other)
            self.assertRegex(e['revision'], '^[a-f0-9]{40}$')
            self.assertRegex(e['sha256'], '^[a-f0-9]{64}$')

        (self.root / 'fail-pull').touch()
        failed = check()
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(b'public runner pull failed', failed.stderr)
        denied = json.loads(failed.stdout)[-1]
        self.assertEqual((denied['status'], denied['help_status'], denied['runner_pull_status']), (0, 0, 1))
        self.assertNotRegex(failed.stdout + failed.stderr, b'SENSITIVE_RESPONSE|login')

    def test_smoke_keeps_historical_acquisition_in_installer(self):
        pin = '0.3.0-rc.4'
        for mode in ('install', 'update'):
            shutil.copy(ROOT / f'scripts/{mode}.sh', self.root)
        first = self.images.copy()
        old_runner = dist.RUNNER + '@sha256:' + '6'*64
        self.release(pin, dict(dist.PREVIOUS_RELEASES)[pin], old_runner, asset_id=20)
        self.images.update(first)
        self.save_images()
        (self.root / 'routes').write_text(json.dumps(self.routes))
        result = subprocess.run(['python3', '-IB', ROOT / 'scripts/smoke-public.py',
                                 '--expect-stable', VERSION, '--version', pin],
                                env=self.env, cwd=self.root, capture_output=True)
        self.success(result)
        self.assertEqual(json.loads(result.stdout)[4]['acquisition'], 'historic installer')
        self.assertEqual([len(e['skills']) for e in json.loads(result.stdout)[3:]], [4, 2, 4, 4])
        self.assertEqual(self.pulls(), [RUNNER, SEARCH, old_runner, SEARCH, RUNNER, SEARCH, RUNNER, SEARCH])

    def test_smoke_requires_a_distinct_pin_and_return_to_original_stable(self):
        shutil.copy(ROOT / 'scripts/install.sh', self.root)
        shutil.copy(ROOT / 'scripts/update.sh', self.root)
        first = self.images.copy()
        self.release('1.2.1', 'b'*40, dist.RUNNER + '@sha256:' + '1'*64, asset_id=20)
        self.images.update(first)
        self.save_images()
        (self.root / 'routes').write_text(json.dumps(self.routes))
        source = (ROOT / 'scripts/update.sh').read_text()

        def check(pin, update, expected='1.2.1'):
            (self.root / 'update-stream').write_text(update)
            return subprocess.run(['python3', '-IB', ROOT / 'scripts/smoke-public.py', '--version', pin,
                                   '--expect-stable', expected],
                                  env=self.env, cwd=self.root, capture_output=True)

        self.assertNotEqual(check('1.2.1', source).returncode, 0)
        wrong = check(VERSION, source, expected='1.2.2')
        self.assertNotEqual(wrong.returncode, 0)
        self.assertEqual(json.loads(wrong.stdout)[-1]['action'], 'install')
        stale = source.replace('m2t_bootstrap "$@"', 'm2t_bootstrap --version ' + VERSION)
        failed = check(VERSION, stale)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual([e['version'] for e in json.loads(failed.stdout)[3:]], ['1.2.1', VERSION, VERSION])
        self.assertIn(b'release identity', failed.stderr)
        wrong_mode = check(VERSION, (ROOT / 'scripts/install.sh').read_text())
        self.assertNotEqual(wrong_mode.returncode, 0)
        self.assertIn(b'completion', wrong_mode.stderr)
        for damage in ('', 'link.symlink_to(active / PREFIX)'):
            # Alter a served update stream only after its installer completed.
            injection = f"""
        active = Path(os.environ['XDG_DATA_HOME']) / 'm2t/active'
        link = Path(os.environ['HOME']) / '.codex' / SETUP
        link.unlink()
        {damage}
"""
            broken = check(VERSION, source.replace('        # Log only canonical', injection + '        # Log only canonical'))
            self.assertNotEqual(broken.returncode, 0)
            self.assertEqual(json.loads(broken.stdout)[-1]['stage'], 'skill links')
        self.success(check(VERSION, source))
        (self.root / 'empty-repeat').touch()
        empty = check(VERSION, source)
        self.assertNotEqual(empty.returncode, 0)
        last = json.loads(empty.stdout)[-1]
        self.assertEqual((last['action'], last['stage'], last['status']), ('repeat', 'completion', 0))
        self.assertNotRegex(empty.stdout + empty.stderr, b'SENSITIVE_RESPONSE|Traceback')
        self.assertIn(b'retry', empty.stderr)

    def test_source_candidate_tracks_dirty_inputs_and_returns_immutable_id(self):
        import project_images
        work = self.root / 'checkout'
        for name in ('runner/Dockerfile', '.dockerignore', 'LICENSE', 'NOTICE',
                     'scripts/distribution.py', package.LIB + 'common.sh'):
            (work / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, work / name)
        subprocess.run(['git', 'init', '-q', work], check=True)
        subprocess.run(['git', '-C', work, '-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
                        'commit', '--allow-empty', '-qm', 'fixture'], check=True)
        docker = self.bin / 'docker'
        shutil.copyfile(ROOT / 'tests/cli/init-docker.py', docker)
        counts = dict(built=0, pulled=0, reused=0)

        def prepare():
            with patch.dict(os.environ, self.env):
                record = project_images.prepare({'runner': 'php83'}, {'unit'}, counts, work)['runner']
            self.assertEqual(record['ref'], record['id'])
            self.assertRegex(record['id'], '^sha256:[0-9a-f]{64}$')
            return record

        first = prepare()
        self.assertEqual(first, prepare())
        (work / 'runner/Dockerfile').write_text('# changed')
        self.assertNotEqual(first, prepare())
        self.assertEqual(counts, dict(built=2, reused=1, pulled=0))

    def test_init_verifies_only_selected_images_and_retries(self):
        self.success(self.invoke())
        working = self.root / 'store'
        subprocess.run(['git', 'init', '-q', working], check=True)
        for name, text in {
            'bin/magento': '', 'app/bootstrap.php': '', 'composer.json': '{}',
            'dev/tests/api-functional/phpunit_graphql.xml.dist': '<phpunit/>',
            'dev/tests/api-functional/config/install-config-mysql.php.dist': '<?php return [];',
            'db/dump.sql': 'fixture',
        }.items():
            (working / name).parent.mkdir(parents=True, exist_ok=True)
            (working / name).write_text(text)

        def init(version, error=None, **env):
            lock = dict(packages=[dict(name='magento/product-community-edition', version=version)])
            (working / 'composer.lock').write_text(json.dumps(lock))
            self.log.write_text('')
            result = self.tool('--worktree', working, 'init', '--json', COLD='1', **env)
            self.assertEqual(result.stderr, b'')
            self.assertNotIn(b'SENSITIVE', result.stdout)
            data = json.loads(result.stdout)
            self.assertEqual((data['error_code'], result.returncode, data['exit_code']),
                             (error, 78 if error else 0, 78 if error else 0))
            self.assertNotRegex(self.log.read_text(), r'docker (run|build|create|start|rm|system) ')
            return data['runtime']

        refs = runners(RUNNER)
        old = '2.4.7-p10'
        init(old, 'docker_unavailable', DAEMON_DOWN='1')
        self.assertEqual(self.pulls(), [])
        partial = init(old, 'download_failed', FAIL_PULL=SEARCH)
        self.assertEqual(partial, dict(profile='m247', magento=old, pulled=2, reused=0, built=0))
        self.assertEqual(self.pulls(), [refs['php83'], dist.UPSTREAM['mariadb118'], SEARCH])
        self.assertFalse((working / '.m2t').exists())
        self.assertEqual(init(old)['reused'], 2)
        self.assertEqual(self.pulls(), [SEARCH, dist.UPSTREAM['rabbitmq43'], dist.UPSTREAM['valkey81']])
        config = (working / '.m2t/config.json').read_bytes()
        self.assertEqual(init(old, FAIL_PULL='1')['reused'], 5)
        self.assertEqual(self.pulls(), [])
        self.assertEqual(init('2.4.8-p5')['reused'], 4)
        self.assertEqual(self.pulls(), [RUNNER])
        self.assertEqual(init('2.4.9')['reused'], 2)
        self.assertEqual(self.pulls(), [refs['php85'], dist.UPSTREAM['mariadb123'], dist.UPSTREAM['valkey9']])
        import project_images
        from project import Problem

        def suite(name='graphql', **env):
            with patch.dict(os.environ, {**self.env, **env}):
                return project_images.suite_images(working, '.', name, self.active.resolve())

        normal = suite()
        legacy = suite(M2T_RELEASE_PAIR_RUNNER=RUNNER)
        self.assertEqual(normal['images']['runner']['ref'], refs['php85'])
        self.assertEqual(legacy['images']['runner']['ref'], RUNNER)
        self.assertEqual(legacy['versions']['runner'], '8.4')
        self.assertEqual(normal['versions']['runner'], '8.5')
        self.assertEqual(suite(), normal)
        self.assertEqual(suite(M2T_RUNNER_IMAGE=refs['php85']), normal)
        self.assertEqual(suite(M2T_RUNNER_IMAGE=normal['images']['runner']['id']), normal)
        self.assertEqual(list(suite('unit')['images']), ['runner'])
        import image_catalog
        ref = image_catalog.BROWSER
        self.assertNotIn(ref, self.log.read_text())
        self.images[ref] = dict(Os='linux', Architecture='amd64', Id=image_catalog.BROWSER_CONFIG, RepoDigests=[ref])
        self.save_images()
        lock_file = working / 'composer.lock'
        lock = json.loads(lock_file.read_bytes())
        lock['packages-dev'] = [dict(name=name, version='1.2.3') for name in (
            'magento/magento2-functional-testing-framework', 'codeception/codeception',
            'codeception/module-webdriver', 'php-webdriver/webdriver')]
        lock_file.write_text(json.dumps(lock))
        self.log.write_text('')
        guest = suite('functional', COLD='1')
        self.assertEqual(guest['images']['browser']['id'], image_catalog.BROWSER_CONFIG)
        self.assertEqual(guest, suite('functional', COLD='1', FAIL_PULL='1'))
        pulls = [line for line in self.log.read_text().splitlines() if ' pull ' in line]
        self.assertEqual(len(pulls), 1)
        self.assertTrue(pulls[0].startswith('docker --config '))
        self.assertTrue(pulls[0].endswith(' pull --quiet --platform linux/amd64 -- ' + ref))
        for field, wrong in (('Id', 'sha256:' + '0'*64), ('RepoDigests', []), ('Architecture', 'arm64')):
            with patch.dict(self.images[ref], {field: wrong}):
                self.save_images()
                with self.assertRaises(Problem):
                    suite('functional')
        self.save_images()
        verifier = self.active.resolve() / package.LIB / 'image_catalog.py'
        original = verifier.read_bytes()
        verifier.write_bytes(original + b'\n')
        with self.assertRaises(Problem):
            suite('functional')
        verifier.write_bytes(original)
        for name, env in [('unit', dict(M2T_RELEASE_PAIR_RUNNER=RUNNER)),
                          ('graphql', dict(M2T_RELEASE_PAIR_RUNNER=refs['php85'])),
                          ('graphql', dict(M2T_RUNNER_IMAGE=RUNNER))]:
            with self.assertRaises(Problem):
                suite(name, **env)
        (self.root / SEARCH.split(':')[-1]).unlink()
        self.assertEqual(init('2.4.9')['pulled'], 1)
        self.assertEqual(self.pulls(), [SEARCH])
        for name, field, wrong in ((refs['php85'], 'Architecture', 'arm64'),
                                   (refs['php85'], 'Config', self.images[RUNNER]['Config']),
                                   (dist.UPSTREAM['valkey9'], 'RepoDigests', []),
                                   (SEARCH, 'RepoDigests', [RUNNER])):
            previous = self.images[name][field]
            self.images[name][field] = wrong
            self.save_images()
            init('2.4.9', 'image_mismatch')
            self.assertEqual(self.pulls(), [])
            self.images[name][field] = previous
        self.save_images()
        changed = dist.RUNNER + '@sha256:' + '7'*64
        self.release('1.2.1', 'd'*40, changed)
        self.success(self.invoke('update'))
        self.assertEqual(init('2.4.8-p5')['pulled'], 1)
        self.assertEqual(self.pulls(), [changed])
        self.assertEqual(suite('unit')['images']['runner']['ref'], changed)
        with self.assertRaises(Problem):
            suite(M2T_RELEASE_PAIR_RUNNER=changed)
        for pin, profile, runner in (('2.4.8-p4', 'm248', 'php84'), ('2.4.8-p6', 'm248', 'php84'),
                                     ('2.4.7-p9', 'm247', 'php83'), ('2.4.9-p1', 'm249', 'php85')):
            self.assertEqual(init(pin), dict(magento=pin, profile=profile, reused=5, pulled=0, built=0))
            # Invoke the installed suite reader in isolation, without checkout imports.
            for name in ('unit', 'integration', 'graphql'):
                output = subprocess.check_output(
                    ['python3', '-IB', self.active.resolve() / package.LIB / 'project_images.py',
                     working, '.', name], cwd=working, env=self.env)
                runtime = json.loads(output.splitlines()[0])
                selected = runtime['selection']
                self.assertEqual((selected['magento'], selected['profile'], selected['revision']), (pin, profile, 2))
                self.assertEqual(runtime['images']['runner']['ref'], runners(changed)[runner])
            self.assertEqual(self.pulls(), [])
        with self.assertRaises(Problem) as error:
            suite(M2T_RELEASE_PAIR_RUNNER=changed)
        self.assertEqual(error.exception.code, 'invalid_release_pair')
        (self.active.resolve() / dist.CATALOG).write_text('{}')
        init('2.4.8-p5', 'invalid_catalog')
        self.assertNotIn('docker ', self.log.read_text())
        self.assertEqual((working / '.m2t/config.json').read_bytes(), config)

    def test_installed_init_and_update_require_resources(self):
        self.success(self.invoke())
        working = self.root / 'isolated'
        subprocess.run(['git', 'init', '-q', working], check=True)
        app = working / 'backend/magento'
        suite = app / 'dev/tests/integration'
        for name in ('bin/magento', 'app/bootstrap.php', 'composer.json'):
            (app / name).parent.mkdir(parents=True, exist_ok=True)
            (app / name).touch()
        suite.mkdir(parents=True)
        (suite / 'custom.xml').write_text('<phpunit bootstrap="custom.php"/>')
        (app / 'composer.json').write_text('{"name":"magento/magento2ce","version":"2.4.8-p5"}')
        before = self.log.read_bytes()
        result = subprocess.run([self.cli, '--worktree', working, 'init', '--magento-root',
                                 'backend/magento', '--integration-config', 'custom.xml', '--json'],
                                cwd=self.root, env=self.env, capture_output=True)
        self.success(result)
        init = json.loads(result.stdout)
        self.assertEqual(init['magento_root'], 'backend/magento')
        self.assertEqual(init['created'], ['.m2t/templates/env.php.template', '.m2t/config.json'])
        self.assertEqual(init['preserved'], ['backend/magento/dev/tests/integration/custom.xml'])
        self.assertFalse(init['capabilities']['integration']['configured'])
        self.assertEqual(json.loads((working / '.m2t/config.json').read_text())['integration']['phpunit'],
                         'custom.xml')
        self.assertTrue((working / '.m2t/templates/env.php.template').is_file())
        self.assertEqual(self.log.read_bytes(), before + f'docker image inspect -- {RUNNER}\n'.encode())

    def test_foreign_destinations_preserved(self):
        for kind in ('file', 'directory', 'symlink'):
            self.cli.parent.mkdir(parents=True, exist_ok=True)
            if kind == 'file': self.cli.write_text('foreign')
            elif kind == 'directory': self.cli.mkdir()
            else: self.cli.symlink_to('/foreign')
            result = self.invoke()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'conflicting destination', result.stderr)
            self.assertFalse(os.path.lexists(self.active))
            if kind == 'directory': self.cli.rmdir()
            else: self.cli.unlink()

    def test_public_pull_vs_private_composer_failure(self):
        self.success(self.invoke())
        result = self.tool('exec', '--', 'php', '-v', FAIL_PULL=RUNNER, COLD='1')
        self.assertEqual(result.returncode, 78)
        self.assertIn('docker pull ', self.log.read_text())
        self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)
        self.assertNotRegex(result.stdout + result.stderr, b'login|Composer|auth.json')
        self.success(self.invoke())
        project = self.root / 'project'
        subprocess.run(['git', 'init', '-q', project], check=True)
        for name, text in (('.m2t/config.json', '{"version":1}'), ('src/bin/magento', ''),
                           ('src/app/bootstrap.php', ''), ('src/composer.json', '{}'), ('src/composer.lock', '{}'),
                           ('src/dev/tests/integration/phpunit.xml.dist', '<phpunit/>'),
                           ('src/dev/tests/integration/etc/install-config-mysql.php.dist', '<?php return [];')):
            path = project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        before = self.log.read_bytes()
        result = subprocess.run([self.cli, '--worktree', project, 'test', 'app/code/Fixture/Test.php'],
                                env=self.env, capture_output=True, cwd=project)
        self.assertEqual(result.returncode, 70, result.stderr)
        self.assertEqual(self.log.read_bytes(), before)
        self.assertLess(len(result.stdout + result.stderr), 2048)
        self.assertNotRegex(result.stdout + result.stderr, b'login|auth.json|token')
        log, = (self.home / '.local/state/m2t/runs').glob('run-*/output.log')
        self.assertIn(b'$HOME/.composer/auth.json', log.read_bytes())
        self.assertNotIn(b'login', log.read_bytes())

    def test_switch_and_repeat_preserve_prior_version_for_two_worktrees(self):
        self.success(self.invoke())
        old = self.active.resolve()
        a, b = self.root / 'a', self.root / 'b'
        subprocess.run(['git', 'init', '-q', a], check=True)
        subprocess.run(['git', '-C', a, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        'commit', '-qm', 'fixture', '--allow-empty'], check=True)
        subprocess.run(['git', '-C', a, 'worktree', 'add', '-q', '--detach', b], check=True)
        previous = self.cli.resolve()
        revision = 'd' * 40
        runner = dist.RUNNER + '@sha256:' + 'e' * 64
        self.release('1.2.1', revision, runner)
        for _ in range(2):
            self.success(self.invoke('update'))
            version = self.active.resolve()
            self.assertEqual(version.name, revision + '-' + 'e'*64)
            self.assertCountEqual(version.parent.iterdir(), [old, version])
            self.assertEqual((old / 'runner-image').read_text().strip(), RUNNER)
            self.assertEqual((version / 'runner-image').read_text().strip(), runner)
            catalog = dist.parse((version / dist.CATALOG).read_bytes())
            self.assertEqual(catalog, dist.catalog(self.pair, runners(runner)))
            self.assertEqual((version / 'search-image').read_text().strip(), SEARCH)
            manifest = json.loads((version / 'manifest.json').read_bytes())
            self.assertEqual(manifest['search'], dict(image=SEARCH, recipe=RECIPE))
            self.assertEqual(manifest['package_sha256'], dist.sha256(self.data))
            self.assertEqual(self.cli.resolve(), version / dist.PREFIX / 'scripts/m2t')
            for agent in ('.codex', 'config/opencode'):
                self.assertEqual((self.home / agent / dist.PREFIX).resolve(), version / dist.PREFIX)
            for worktree in (a, b):
                for cli in (previous, self.cli):
                    self.success(subprocess.run([cli, '--help'], cwd=worktree, env=self.env, capture_output=True))
                self.assertEqual(subprocess.check_output(['git', '-C', worktree, 'status', '--porcelain']), b'')

    def test_default_paths_and_invalid_xdg(self):
        self.assertNotEqual(self.invoke(XDG_DATA_HOME='relative').returncode, 0)
        self.assertNotEqual(self.invoke(XDG_CONFIG_HOME='relative').returncode, 0)
        self.success(self.invoke(XDG_DATA_HOME='', XDG_CONFIG_HOME=''))
        self.assertTrue((self.home / '.local/share/m2t/active').is_symlink())
        self.assertTrue((self.home / '.config/opencode' / dist.PREFIX / 'SKILL.md').is_file())
        self.check_skills(default=True)

    def test_setup_collisions_preserve_single_skill_installation_and_foreign_entries(self):
        self.original_release()
        self.success(self.invoke())
        old = self.active.resolve()
        self.release()
        for agent in ('config/opencode', '.codex'):
            path = self.home / agent / dist.SETUP
            for kind in ('file', 'directory', 'symlink'):
                if kind == 'file':
                    path.write_text('keep')
                elif kind == 'directory':
                    path.mkdir()
                else:
                    path.symlink_to('foreign')
                before = path.lstat()
                self.assertIn(b'conflicting destination', self.invoke('update').stderr)
                self.assertEqual(self.active.resolve(), old)
                self.success(self.tool('--help'))
                self.success(self.invoke('update', '--version', '0.4.3'))
                after = path.lstat()  # readlink may update the access time.
                self.assertTrue(os.path.samestat(before, after))
                self.assertEqual((after.st_mode, after.st_ctime_ns), (before.st_mode, before.st_ctime_ns))
                if kind == 'file':
                    self.assertEqual(path.read_text(), 'keep')
                if kind == 'symlink':
                    self.assertEqual(os.readlink(path), 'foreign')
                if kind == 'directory':
                    path.rmdir()
                else:
                    path.unlink()
        self.success(self.invoke('update'))
        self.check_skills()

    def test_rollback_cleanup_retries_and_never_retires_a_newer_activation(self):
        self.success(self.invoke())
        self.original_release()
        pin = ('update', '--version', '0.4.3')
        script = (ROOT / 'scripts/update.sh').read_text()
        interrupted = script.replace('                link.unlink()', '                link.unlink(); raise KeyboardInterrupt')
        (self.root / 'routes').write_text(json.dumps(self.routes))
        result = subprocess.run(['sh', '-s', '--', *pin[1:]], input=interrupted.encode(),
                                env=self.env, cwd=self.root, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'retry the verified pin', result.stderr)
        self.success(self.tool('--help'))
        self.assertTrue((self.home / '.codex' / dist.SETUP).is_symlink())
        self.success(self.invoke(*pin))
        self.check_skills(setup=False)
        pair, checksum = self.pair, dist.sha256(self.data)
        self.release()
        self.success(self.invoke('update'))
        with patch.dict(os.environ, self.env), self.assertRaises(ValueError):
            dist.retire_setup_links(pair, checksum)
        self.check_skills()

    def test_rehashed_inventory_cannot_hide_a_missing_setup_skill(self):
        self.success(self.invoke())
        old = self.active.resolve()
        path = old / 'manifest.json'
        manifest = dist.parse(path.read_bytes())
        del manifest['files'][SETUP]
        (old / SETUP).unlink()
        (old / dist.SETUP).rmdir()
        path.write_text(json.dumps(manifest, sort_keys=True) + '\n')
        (old / 'manifest.sha256').write_text(dist.sha256(path.read_bytes()) + '\n')
        self.release('1.2.1', 'd'*40)
        self.assertIn(b'active manifest mismatch', self.invoke('update').stderr)
        self.assertEqual(self.active.resolve(), old)

    def test_tampered_existing_version_is_preserved_and_rejected(self):
        self.success(self.invoke())
        resource = self.active / 'skills/m2t-integration-tests/SKILL.md'
        original = resource.read_bytes()
        resource.chmod(0o755)
        self.assertNotEqual(self.invoke('update').returncode, 0)
        resource.chmod(0o644)
        resource.write_text('foreign modification')
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.release('1.2.1', 'd'*40, dist.RUNNER + '@sha256:' + 'e'*64)
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.release()
        self.assertEqual(resource.read_text(), 'foreign modification')
        resource.write_bytes(original)
        for name in ('search-image', 'runner-image', 'manifest.json'):
            file = self.active / name
            data = file.read_bytes()
            file.write_bytes(b'tampered')
            self.assertNotEqual(self.invoke('update').returncode, 0)
            self.assertEqual(file.read_bytes(), b'tampered')
            file.write_bytes(data)
        self.success(self.invoke('update'))

    def test_failed_candidate_and_manual_rollback(self):
        self.success(self.invoke())
        links = [self.active, self.cli, self.home / '.codex' / dist.PREFIX,
                 self.home / 'config/opencode' / dist.PREFIX]
        old = self.active.resolve()

        def snapshot():
            return ([os.readlink(p) for p in links],
                    {p: p.read_bytes() for p in old.rglob('*') if p.is_file()})

        before = snapshot()
        next_runner = dist.RUNNER + '@sha256:' + '7'*64
        self.release('1.2.1', '2'*40, next_runner)

        shutil.copy(ROOT / 'scripts/update.sh', self.root)
        (self.root / 'routes').write_text(json.dumps(self.routes))
        asset = self.root / self.routes[self.meta['assets'][0]['url']][0]
        asset.write_bytes(b'SENSITIVE_RESPONSE')
        for failure, message in (({}, b'release verification failed'), ({'FAIL_URL': self.tag_url}, b'public download failed')):
            result = subprocess.run(['sh', '-c', 'curl -fsSL https://m2t.run/update.sh | sh'],
                                    env=dict(self.env, **failure), cwd=self.root, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertIn(b'retry', result.stderr)
            self.assertNotRegex(result.stdout + result.stderr, b'SENSITIVE_RESPONSE|Traceback|login')
            self.assertEqual(snapshot(), before)
            self.success(self.tool('--help'))
            for link in links[2:]:
                self.assertEqual(link.resolve(), old / dist.PREFIX)
            asset.write_bytes(self.data)

        def fail(**env):
            result = self.invoke('update', **env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(snapshot(), before)
            self.assertNotRegex(result.stdout + result.stderr, b'SENSITIVE_RESPONSE|Traceback|login')
            return result.stderr

        fail(FAIL_URL=dist.API + '/releases/latest')
        cli = dist.PREFIX + 'scripts/m2t'
        original = self.files[cli]
        self.files[cli] = b'#!/bin/sh\nkill -TERM "$PPID"\n'
        self.repack(package.archive(self.pair, self.files, runners(next_runner)))
        self.assertIn(b'interrupted', fail())
        self.files[cli] = b'#!/bin/sh\necho SENSITIVE_RESPONSE >&2\nexit 1\n'
        self.repack(package.archive(self.pair, self.files, runners(self.pair['runner'])))
        self.assertIn(b'help check failed', fail())
        self.files[cli] = original
        self.repack(package.archive(self.pair, self.files, runners(self.pair['runner'])))
        self.success(self.invoke('update'))
        newer = self.active.resolve()
        self.assertNotEqual(newer, old)
        pointer = self.active.parent / 'restore'
        pointer.symlink_to(before[0][0])
        subprocess.run(['mv', '-T', pointer, self.active], check=True)
        self.assertEqual(snapshot(), before)
        self.assertTrue(newer.exists())
        self.success(subprocess.run([self.cli, '--help'], env=self.env, capture_output=True))
        self.success(self.invoke('update'))
        self.assertEqual(self.active.resolve(), newer)

    def test_upgrade_rejects_damaged_manifest_and_validates_legacy_files(self):
        self.success(self.invoke())
        old = self.active.resolve()
        path = old / 'manifest.json'
        original = json.loads(path.read_bytes())
        skill = old / dist.PREFIX / 'SKILL.md'
        text = skill.read_bytes()
        self.release('1.2.1', 'd'*40, dist.RUNNER + '@sha256:' + 'e'*64)

        def reject(manifest, *, rehash=False):
            path.write_text(json.dumps(manifest, sort_keys=True) + '\n')
            if rehash:
                (old / 'manifest.sha256').write_text(dist.sha256(path.read_bytes()) + '\n')
            self.assertNotEqual(self.invoke('update').returncode, 0)
            self.assertEqual(self.active.resolve(), old)

        reject(dict(original, version='1.9.0'))
        reject(dict(original, package_sha256='0'*64))
        reject(dict(original, version='1.2.0-01'), rehash=True)
        reject(dict(original, package_sha256='invalid'), rehash=True)
        damaged = original.copy()
        del damaged['package_sha256']
        reject(damaged, rehash=True)
        skill.write_bytes(b'changed')
        reject(damaged)
        del damaged['version']
        reject(damaged)
        skill.write_bytes(text)

        # Recreate the pre-channel Git blob inventory, without new package files.
        (old / SETUP).unlink()
        (old / dist.SETUP).rmdir()
        for name in ('LICENSE', 'NOTICE', 'install.py', 'distribution.py', 'manifest.sha256', dist.GIT_GUIDE):
            (old / name).unlink()
        (old / dist.GIT_GUIDE).parent.rmdir()
        (old / 'docs').rmdir()
        legacy = {k: original[k] for k in ('revision', 'image', 'search')}
        legacy['files'] = {}
        for name, info in original['files'].items():
            if name.startswith(dist.PREFIX):
                sha = subprocess.check_output(['git', 'hash-object', old / name], text=True).strip()
                legacy['files'][name] = dict(sha=sha, mode=info['mode'])
        skill.write_bytes(b'changed')
        reject(legacy)
        skill.write_bytes(text)
        self.success(self.invoke('update'))
        self.assertNotEqual(self.active.resolve(), old)
        self.assertEqual(skill.read_bytes(), text)

    def test_regular_python_cache_is_preserved_but_symlinks_and_unknown_files_fail(self):
        self.success(self.invoke())
        version = self.active.resolve()
        cache = self.active / 'skills/m2t-integration-tests/__pycache__/transient.cpython-314.pyc'
        cache.parent.mkdir()
        cache.write_bytes(b'regenerable bytecode')
        self.success(self.invoke('update'))
        self.assertEqual(self.active.resolve(), version)
        self.assertEqual(cache.read_bytes(), b'regenerable bytecode')
        cache.unlink()
        target = self.root / 'foreign.pyc'
        target.write_bytes(b'foreign')
        cache.symlink_to(target)
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.assertTrue(cache.is_symlink())
        self.assertEqual(target.read_bytes(), b'foreign')
        cache.unlink()
        unknown = cache.parent / 'foreign.txt'
        unknown.write_text('preserve')
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.assertEqual(unknown.read_text(), 'preserve')
        self.assertEqual(self.active.resolve(), version)

    def test_concurrent_updates_serialize(self):
        self.active.parent.mkdir(parents=True)
        (self.active.parent / '.active-interrupted').symlink_to('versions/missing')
        (self.root / 'routes').write_text(json.dumps(self.routes))
        processes = [subprocess.Popen(['sh'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=self.env) for _ in range(2)]
        for process in processes:
            process.stdin.write((ROOT / 'scripts/update.sh').read_bytes())
            process.stdin.close()
            process.stdin = None
        for process in processes:
            stdout, stderr = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, (stdout + stderr).decode())
        self.assertEqual(len(list((self.active.parent / 'versions').iterdir())), 1)
        self.assertFalse(list(self.active.parent.glob('.stage-*')))
        self.check_skills()
        self.assertNotIn('docker ', self.log.read_text())
        self.success(subprocess.run([str(self.cli), '--help'], env=self.env, capture_output=True))

    def test_failure_during_link_setup_rolls_back_created_links(self):
        broken = self.home / '.codex/skills'
        broken.parent.mkdir()
        broken.write_text('foreign parent')
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(os.path.lexists(self.cli))
        self.assertFalse(os.path.lexists(self.active))
        self.assertEqual(broken.read_text(), 'foreign parent')
        broken.unlink()
        self.success(self.invoke())

    def test_failure_after_first_setup_link_preserves_old_release(self):
        self.original_release()
        self.success(self.invoke())
        old = self.active.resolve()
        self.files['install.py'] = self.files['install.py'].replace(
            b'                created.append(path)', b'''                created.append(path)
                if path.name == 'm2t-setup' and os.environ.get('INTERRUPT'):
                    raise Failure('simulated interruption')''')
        self.release()
        self.assertIn(b'simulated interruption', self.invoke('update', INTERRUPT='1').stderr)
        self.assertEqual(self.active.resolve(), old)
        self.check_skills(setup=False)
        self.success(self.tool('--version'))
        self.success(self.invoke('update'))
        self.check_skills()


if __name__ == '__main__':
    unittest.main()
