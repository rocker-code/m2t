"""Exercise real tag, package and approval bytes without registry access."""
import hashlib
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import distribution as dist
import package_release as package

VERSION = '1.2.0'
RUNNER = dist.RUNNER + '@sha256:' + 'c' * 64
SEARCH = dist.SEARCH + '@sha256:' + 'f' * 64


def source(name):
    return 'scripts/' + name if name in ('install.py', 'distribution.py') else name


def runners(default):
    return {'php83': dist.RUNNER + '@sha256:' + '8'*64, 'php84': default,
            'php85': dist.RUNNER + '@sha256:' + '9'*64}


def resources():
    return {name: (ROOT / source(name)).read_bytes() for name in dist.MODES}


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git('init', '-q')
        for name in dist.MODES:
            path = self.root / source(name)
            path.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy(ROOT / source(name), path)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.root, '-c', 'user.name=Test',
                                        '-c', 'user.email=test@example.invalid', *args], text=True).strip()

    def tag(self):
        self.git('add', '-f', '.')
        self.git('commit', '-qm', 'fixture')
        self.git('tag', 'v' + VERSION)
        self.revision = self.git('rev-parse', 'HEAD')

    def build(self):
        return package.build(self.root, self.root, VERSION, self.revision, runners(RUNNER), SEARCH)

    def test_catalog_integrity(self):
        self.tag()
        data = self.build().read_bytes()
        pair = dist.identity(VERSION, self.revision, RUNNER, SEARCH)
        files, manifest = dist.verify(data, pair, dist.sha256(data))
        raw = files[dist.CATALOG]
        self.assertEqual(manifest['files'][dist.CATALOG], dict(mode=0o644, size=len(raw), sha256=dist.sha256(raw)))
        catalog = dist.verified_catalog(pair, files)
        self.assertEqual(catalog['matrix_revision'], 2)
        self.assertEqual(len(catalog['images']), 9)
        self.assertEqual(catalog['images']['opensearch3']['ref'], SEARCH)
        self.assertEqual(catalog['images']['php84']['ref'], RUNNER)
        for bad in (b'{', b'{"schema":2,' + raw[1:], raw.replace(b'"ref":', b'"ref":"","ref":'),
                    raw.replace(b'php83', b'unknown'), raw.replace(b'linux/amd64', b'linux/arm64'),
                    raw.replace(b'"schema": 2', b'"schema": 2.0'), raw.replace(b'm2t-runner', b'other'),
                    raw.replace(self.revision.encode(), b'0'*40), raw.replace(RUNNER.encode(), b''),
                    raw.replace(SEARCH.encode(), (dist.SEARCH+'@sha256:'+'0'*64).encode()),
                    raw.replace(dist.UPSTREAM['valkey9'].encode(), dist.UPSTREAM['valkey81'].encode())):
            with self.assertRaises((ValueError, KeyError)):
                dist.distribution(pair, {**files, dist.CATALOG: bad})
        with self.assertRaises(ValueError):
            dist.verify(data + b'x', pair, dist.sha256(data))
        name = package.LIB + 'compatibility.json'
        for change in ('swap', 'missing', 'duplicate', 'type'):
            policy = dist.parse(files[name])
            rows = policy['profiles']
            if change == 'swap':
                rows[0]['runner'], rows[1]['runner'] = rows[1]['runner'], rows[0]['runner']
            elif change == 'missing':
                rows.pop()
            elif change == 'duplicate':
                rows[0]['id'] = rows[1]['id']
            else:
                policy['revision'] = True
            data = json.dumps(policy).encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                dist.verified_catalog(pair, {**files, name: data})
            with self.assertRaises(ValueError):
                package.image_plan(data)

    def test_corrupt_tagged_policy_blocks_output_even_with_valid_working_copy(self):
        path = self.root / package.LIB / 'compatibility.json'
        original = path.read_bytes()
        def corrupt(change):
            policy = json.loads(original)
            change(policy['profiles'][-1])
            return json.dumps(policy).encode()

        for data in (b'{', b'{"schema":1,' + original[1:],
                     corrupt(lambda row: row['services'].update(cache='php83')),
                     corrupt(lambda row: row.update(base='2.4.8', fixture='2.4.8-p4')),
                     corrupt(lambda row: row.update(base='2.4.9-p1')),
                     corrupt(lambda row: row.update(fixture='2.4.8-p4')),
                     corrupt(lambda row: row.update(versions=['2.4.9'])),
                     original.replace(b'"revision": 2', b'"revision": 1')):
            path.write_bytes(data)
            self.tag()
            path.write_bytes(original)
            with self.assertRaisesRegex(ValueError, 'invalid_matrix'):
                self.build()
            self.assertFalse(list(self.root.glob('*.tar.gz')))
            self.git('tag', '-d', 'v' + VERSION)

    def test_previous_inventory_is_limited_to_published_revisions(self):
        files = {name: (ROOT / source(name)).read_bytes() for name in dist.PREVIOUS_MODES}
        for version, revision in dist.PREVIOUS_RELEASES:
            pair = dist.identity(version, revision, RUNNER, SEARCH)
            self.assertEqual(dist.distribution(pair, files)['files'].keys(), files.keys())
            with self.assertRaises(ValueError):
                dist.distribution(dict(pair, revision='a' * 40), files)

    def test_isolated_resolver_parity(self):
        self.tag()
        unpacked = self.root / 'unpacked'
        with tarfile.open(self.build(), 'r:gz') as tar:
            tar.extractall(unpacked, filter='data')
        app = self.root / 'application'
        for name in ('bin/magento', 'app/bootstrap.php'):
            (app / name).parent.mkdir(parents=True)
            (app / name).touch()
        (app / '.git').mkdir()

        def resolve(base):
            code = """
import json, sys
sys.path.insert(0, sys.argv[1])
import compatibility, project
try:
    print(json.dumps(compatibility.resolve(sys.argv[2])))
except project.Problem as error:
    print(json.dumps(dict(code=error.code, guidance=str(error))))
"""
            return json.loads(subprocess.check_output(
                [sys.executable, '-IB', '-c', code, base / package.LIB, app], cwd=app))

        for version in ('2.4.7-p10', '2.4.8-p5', '2.4.9', '2.4.7-p9', '2.4.8-p4', '2.4.9-p1',
                        '2.4.6-p9', '2.4.8-p01', 'invalid'):
            (app / 'composer.json').write_text(json.dumps(dict(name='magento/magento2ce', version=version)))
            expected = resolve(ROOT)
            self.assertEqual(resolve(unpacked), expected)
            if version in ('invalid', '2.4.8-p01', '2.4.6-p9'):
                self.assertTrue(expected['guidance'])
                self.assertEqual(expected['code'], 'unsupported_version' if version == '2.4.6-p9' else 'invalid_metadata')
            else:
                self.assertEqual(expected['magento'], version)
                self.assertEqual((expected['schema'], expected['revision']), (2, 2))

    def test_tagged_resources_and_manifest(self):
        self.assertEqual({k: v for k, v in dist.MODES.items() if k.startswith('skills/m2t-setup/')},
                         {'skills/m2t-setup/SKILL.md': 0o644})
        tracked = subprocess.check_output(['git', 'ls-files', '--', dist.PREFIX], cwd=ROOT,
                                          text=True).splitlines()
        self.assertEqual(set(tracked), {name for name in dist.MODES if name.startswith(dist.PREFIX)})
        self.tag()
        (self.root / 'scripts/install.py').write_text('uncommitted change')
        path = self.build()
        self.assertEqual(path.name, 'm2t-1.2.0.tar.gz')
        self.assertEqual(path.read_bytes(), self.build().read_bytes())
        with tarfile.open(path, 'r:gz') as tar:
            self.assertCountEqual(tar.getnames(), [*dist.PACKAGE_MODES, 'distribution.json'])
            self.assertTrue(all(m.isfile() for m in tar))
            manifest = json.load(tar.extractfile('distribution.json'))
            files = manifest.pop('files')
            self.assertEqual(manifest, dict(schema=1, version=VERSION, revision=self.revision,
                                           runner=RUNNER, search=SEARCH, recipe=(
                                               ROOT / dist.PREFIX / 'search/recipe-version').read_text().strip()))
            self.assertEqual(files.keys(), dist.PACKAGE_MODES.keys())
            for name, expected in resources().items():
                self.assertEqual(tar.extractfile(name).read(), expected)
                mode = int(self.git('ls-tree', self.revision, '--', source(name)).split()[0], 8) & 0o777
                self.assertEqual(tar.getmember(name).mode, mode)
                self.assertEqual(files[name], dict(size=len(expected), mode=mode,
                                                   sha256=hashlib.sha256(expected).hexdigest()))
        self.revision = '0' * 40
        with self.assertRaisesRegex(ValueError, 'tag'):
            self.build()

    def test_packaged_git_entry_and_guide(self):
        self.tag()
        unpacked = self.root / 'unpacked'
        with tarfile.open(self.build(), 'r:gz') as tar:
            tar.extractall(unpacked, filter='data')
        cli = unpacked / dist.PREFIX / 'scripts/m2t'
        help_text = subprocess.check_output([cli, '--help'], text=True)
        self.assertIn('git <subcommand> [args...]', help_text)
        self.assertIn('static [--testsuite', help_text)
        self.assertIn('rest <test-path>', help_text)
        self.assertIn('soap <test-path>', help_text)
        soap = subprocess.check_output([cli, 'soap', '--help'], text=True)
        self.assertIn('testCreateGroupSoap', soap)
        self.assertEqual(soap, subprocess.check_output([ROOT / 'bin/m2t', 'soap', '--help'], text=True))
        self.assertIn('testCreateGroupDuplicateGroupRest', subprocess.check_output([cli, 'rest', '--help'], text=True))
        lifecycle = cli.parent / 'lib/lifecycle_cli.py'
        self.assertIn('dispose-rest', subprocess.check_output([sys.executable, '-I', lifecycle, '--help'], text=True))
        self.assertIn('dispose-soap', subprocess.check_output([sys.executable, '-I', lifecycle, '--help'], text=True))
        static = subprocess.check_output([cli, 'static', '--help'], text=True)
        self.assertIn('LiveCodeTest::testStrictTypes', static)
        self.assertIn('PHP Coding Standard Verification', static)
        result = subprocess.run([cli, 'git'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 64)
        self.assertIn('git requires a direct subcommand', result.stderr)
        self.assertTrue((unpacked / dist.GIT_GUIDE).is_file())
        skill = (unpacked / dist.PREFIX / 'SKILL.md').read_text()
        self.assertIn(f'https://github.com/rocker-code/m2t/blob/main/{dist.GIT_GUIDE}', skill)

    def test_private_and_unrelated_tree_entries_are_never_copied(self):
        marker = b'SYNTHETIC_PRIVATE_FIXTURE_98c9'
        for name in ('runner/bin/m2t-run', 'tests/fixtures/private', 'skills/else/SKILL.md',
                     'db/dump.sql', '.composer/auth.json', '.env', 'scripts/__pycache__/file.pyc'):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(marker)
        self.tag()
        (self.root / dist.PREFIX / 'untracked').write_bytes(marker)
        path = self.build()
        self.assertNotIn(marker, gzip.decompress(path.read_bytes()))
        with tarfile.open(path, 'r:gz') as tar:
            self.assertCountEqual(tar.getnames(), [*dist.PACKAGE_MODES, 'distribution.json'])

    def test_new_skill_file_fails_review_even_when_ignored_locally(self):
        for name in ('extra.md', '__pycache__/a.pyc', 'private.fixture', 'dump.sql', 'auth.json'):
            with self.subTest(name=name):
                path = self.root / dist.PREFIX / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text('SYNTHETIC_CREDENTIAL')
                self.tag()
                with self.assertRaisesRegex(ValueError, 'unreviewed'):
                    self.build()
                self.assertFalse(list(self.root.glob('*.tar.gz')))
                self.git('tag', '-d', 'v' + VERSION)
                path.unlink()

    def test_reviewed_name_cannot_be_a_link(self):
        path = self.root / dist.PREFIX / 'SKILL.md'
        path.unlink()
        path.symlink_to('../../private')
        self.tag()
        with self.assertRaisesRegex(ValueError, 'unreviewed'):
            self.build()
        self.assertFalse(list(self.root.glob('*.tar.gz')))

    def test_setup_tree_must_contain_only_the_reviewed_regular_file(self):
        guide = self.root / 'skills/m2t-setup/SKILL.md'
        guide.chmod(0o755)
        self.tag()
        with self.assertRaisesRegex(ValueError, 'unreviewed'):
            self.build()
        self.git('tag', '-d', 'v' + VERSION)
        guide.chmod(0o644)
        (guide.parent / 'extra').write_text('unreviewed')
        self.tag()
        with self.assertRaisesRegex(ValueError, 'unreviewed'):
            self.build()

    def test_approval_round_trip(self):
        self.tag()
        pair = dist.identity(VERSION, self.revision, RUNNER, SEARCH)
        data = self.build().read_bytes()
        size, checksum = len(data), hashlib.sha256(data).hexdigest()
        record = dist.approval(pair, size, checksum)

        def verify(value):
            return dist.approved_pair(json.dumps(value).encode(), VERSION, self.revision, size, checksum)

        self.assertEqual(verify(record), pair)
        self.assertEqual(record['package']['name'], 'm2t-1.2.0.tar.gz')
        for change in (dict(schema=2), dict(schema=True), dict(revision='0' * 40),
                       dict(tag='v1.2.1'), dict(runner=SEARCH), dict(search=RUNNER),
                       dict(private='SENTINEL'), dict(package=dict(record['package'], size=size+1)),
                       dict(package=dict(record['package'], sha256='a' * 64))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(dict(record, **change))
        with self.assertRaises(ValueError):
            dist.parse(b'{"schema": 1, "schema": 1}')
