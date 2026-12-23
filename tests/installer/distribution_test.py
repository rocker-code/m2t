"""Exercise actual POSIX bootstraps and installed CLI with isolated API/Docker stubs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
REVISION = 'a' * 40
TREE = 'b' * 40
DIGEST = 'ghcr.io/rocker-code/m2t-runner@sha256:' + 'c' * 64
SEARCH_DIGEST = 'ghcr.io/rocker-code/m2t-opensearch@sha256:' + 'f' * 64
RECIPE_PATH = 'skills/m2t-integration-tests/search/recipe-version'
RECIPE = (ROOT / RECIPE_PATH).read_text().strip()


def blob(content):
    return hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()


class DistributionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.fixture = self.root / 'fixture.json'
        files, blobs = [], {}
        for path in (ROOT / 'skills/m2t-integration-tests').rglob('*'):
            if not path.is_file():
                continue
            content = path.read_bytes()
            sha = blob(content)
            files.append({'path': path.relative_to(ROOT).as_posix(), 'sha': sha,
                          'mode': '100755' if os.access(path, os.X_OK) else '100644',
                          'type': 'blob', 'size': len(content)})
            blobs[sha] = {'sha': sha, 'size': len(content), 'encoding': 'base64',
                          'content': base64.b64encode(content).decode()}
        installer = (ROOT / 'scripts/install.py').read_bytes()
        self.data = {'tree': {'sha': TREE, 'truncated': False, 'tree': files},
                     'blobs': blobs, 'installer': {'type': 'file', 'path': 'scripts/install.py',
                     'sha': blob(installer), 'encoding': 'base64', 'size': len(installer),
                     'content': base64.b64encode(installer).decode()}}
        self.recipe_item = next(item for item in files if item['path'] == RECIPE_PATH)
        files.remove(self.recipe_item)  # Legacy package fixture unless enabled explicitly.
        self.save()
        self.log = self.root / 'calls'
        stub = '''#!/usr/bin/env python3
import json, os, pathlib, sys, time
args = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as log: log.write(pathlib.Path(sys.argv[0]).name + ' ' + ' '.join(args) + '\\n')
data = json.loads(pathlib.Path(os.environ['FIXTURE']).read_text())
if pathlib.Path(sys.argv[0]).name == 'gh':
    if args[0] == 'auth': sys.exit(0)
    if os.environ.get('FAIL_GH'): sys.exit(1)
    path = args[1]
    if path.endswith('/commits/main'): print(os.environ.get('REVISION', 'a'*40))
    elif '/contents/scripts/install.py' in path: print(json.dumps(data['installer']))
    elif '/git/trees/' in path: print(json.dumps(data['tree']))
    elif '/git/commits/' in path: print(json.dumps({'tree': {'sha': 'b'*40}}))
    elif '/git/blobs/' in path: print(json.dumps(data['blobs'][path.split('/')[-1]]))
    else: sys.exit(2)
else:
    if args[0] == 'pull':
        if os.environ.get('FAIL_PULL'): sys.exit(1)
        time.sleep(float(os.environ.get('PULL_DELAY', '0')))
    elif args[:2] == ['image', 'inspect']:
        labels = {'org.opencontainers.image.revision': os.environ.get('LABEL', 'a'*40)}
        labels.update(json.loads(os.environ.get('SEARCH_LABELS', '{}')))
        print(json.dumps([{'Id': 'sha256:test', 'Config': {'Labels': labels}, 'RepoDigests': [os.environ.get('DIGEST', 'ghcr.io/rocker-code/m2t-runner@sha256:'+'c'*64)]}]))
'''
        for tool in ('gh', 'docker'):
            path = self.bin / tool
            path.write_text(stub)
            path.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home),
                        XDG_DATA_HOME=str(self.home / 'data'), XDG_CONFIG_HOME=str(self.home / 'config'),
                        FIXTURE=str(self.fixture), CALLS=str(self.log), PATH=str(self.bin) + ':' + os.environ['PATH'])
        self.active = self.home / 'data/m2t/active'
        self.cli = self.home / '.local/bin/m2t'

    def save(self):
        self.fixture.write_text(json.dumps(self.data))

    def invoke(self, mode='install', shell='sh', **env):
        return subprocess.run([shell], input=(ROOT / f'scripts/{mode}.sh').read_bytes(),
                              env=dict(self.env, **env), stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def success(self, result):
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())

    def test_both_shells_reinstall_update_and_installed_cli(self):
        for shell in ('sh', 'dash'):
            for mode in ('install', 'update'):
                result = self.invoke(mode, shell, M2T_RUNNER_IMAGE='custom:runtime')
                self.success(result)
                self.assertIn(b'export PATH=', result.stdout)
                self.assertIn(DIGEST.encode(), result.stdout)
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
            self.assertIn(b'e2e status', destination.read_bytes())
            for phrase in (b'withhold both URLs', b'`preview` can accompany an input error',
                           b'preserve busy or ambiguous targets', b'Never use `reset` to switch applications',
                           b'down --sandbox-id suite-a --yes --json', b'--sandbox-id suite-b --json'):
                self.assertIn(phrase, destination.read_bytes())
            self.assertIn(b'explicit permission', destination.read_bytes())
            self.assertIn(b'only two generated files', destination.read_bytes())
            self.assertIn(b'--integration-config custom.xml', destination.read_bytes())
            for payload in ('lib/e2e.py', 'lib/e2e_inputs.py', 'lib/e2e_runtime.py', 'compose/e2e.yaml',
                            'lib/project.py', 'templates/env.php.template'):
                self.assertTrue((destination.parent / 'scripts' / payload).is_file())
        # Filesystem delivery does not prove that a fresh agent discovers or invokes the skill.
        self.assertEqual(self.log.read_text().count('docker pull '), 4)
        self.assertEqual(self.log.read_text().count('docker pull ghcr.io/rocker-code/m2t-runner:latest'), 4)
        self.assertNotIn('docker pull ghcr.io/rocker-code/m2t-runner:sha-', self.log.read_text())
        self.assertFalse((self.active / 'runner').exists())
        script = '''M2T_HOME="$1/scripts"; M2T_SOURCE=; source "$M2T_HOME/lib/image.sh";
        m2t_die() { exit 90; }; m2t_ensure_runner_image; printf '%s' "$M2T_RUNNER_IMAGE"'''
        for override in ('', 'custom:runtime'):
            environment = dict(self.env, M2T_RUNNER_IMAGE=override)
            result = subprocess.run(['bash', '-c', script, '-', str(self.active / 'skills/m2t-integration-tests')],
                                    env=environment, capture_output=True)
            self.success(result)
            self.assertEqual(result.stdout.decode(), override or DIGEST)

    def test_installed_init_and_update_require_resources(self):
        self.success(self.invoke())
        working = self.root / 'isolated'
        app = working / 'backend/magento'
        suite = app / 'dev/tests/integration'
        for name in ('bin/magento', 'app/bootstrap.php', 'composer.json'):
            (app / name).parent.mkdir(parents=True, exist_ok=True)
            (app / name).touch()
        suite.mkdir(parents=True)
        (suite / 'custom.xml').write_text('<phpunit bootstrap="custom.php"/>')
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
        self.assertEqual(self.log.read_bytes(), before)
        files = self.data['tree']['tree']
        for suffix in ('/lib/project.py', '/templates/env.php.template'):
            self.data['tree']['tree'] = [f for f in files if not f['path'].endswith(suffix)]
            self.save()
            self.assertNotEqual(self.invoke('update').returncode, 0)

    def test_new_package_pins_search_atomically_without_pulling_it(self):
        self.success(self.invoke())
        old = self.active.resolve()
        self.assertFalse((old / 'search-image').exists())
        self.data['tree']['tree'].append(self.recipe_item)
        self.save()
        runner = 'ghcr.io/rocker-code/m2t-runner@sha256:' + 'e' * 64
        labels = {'m2t.search.image': SEARCH_DIGEST, 'm2t.search.recipe': RECIPE}
        result = self.invoke('update', DIGEST=runner, SEARCH_LABELS=json.dumps(labels),
                             M2T_RUNNER_IMAGE='other:runtime')
        self.success(result)
        self.assertNotEqual(self.active.resolve(), old)
        self.assertEqual((self.active / 'runner-image').read_text(), runner + '\n')
        self.assertEqual((self.active / 'search-image').read_text(), SEARCH_DIGEST + '\n')
        manifest = json.loads((self.active / 'manifest.json').read_text())
        self.assertEqual(manifest['search'], {'image': SEARCH_DIGEST, 'recipe': RECIPE})
        self.assertNotIn('docker pull ' + SEARCH_DIGEST, self.log.read_text())
        self.assertNotIn('docker pull other:runtime', self.log.read_text())

        (self.active / 'search-image').write_text('tampered')
        result = self.invoke('update', DIGEST=runner, SEARCH_LABELS=json.dumps(labels))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'immutable search metadata changed', result.stderr)

    def test_missing_bad_and_mismatched_search_metadata_leave_legacy_active(self):
        self.success(self.invoke())
        old = self.active.resolve()
        self.data['tree']['tree'].append(self.recipe_item)
        self.save()
        cases = (
            ({}, b'runner search recipe does not match package'),
            ({'m2t.search.recipe': '99.0.0-m2t.1', 'm2t.search.image': SEARCH_DIGEST},
             b'runner search recipe does not match package'),
            ({'m2t.search.recipe': RECIPE}, b'no valid immutable search image'),
            ({'m2t.search.recipe': RECIPE, 'm2t.search.image': 'ghcr.io/rocker-code/m2t-opensearch:latest'},
             b'no valid immutable search image'),
            ({'m2t.search.recipe': RECIPE, 'm2t.search.image': DIGEST},
             b'no valid immutable search image'),
        )
        for labels, diagnostic in cases:
            with self.subTest(labels=labels):
                result = self.invoke('update', SEARCH_LABELS=json.dumps(labels))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)
                self.assertEqual(self.active.resolve(), old)
                self.assertEqual((old / 'runner-image').read_text().strip(), DIGEST)
                self.assertFalse((old / 'search-image').exists())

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

    def test_failed_update_preserves_prior_version_and_digest(self):
        self.success(self.invoke())
        old = self.active.resolve()
        for failure in ({'FAIL_PULL': '1'}, {'LABEL': ''}, {'LABEL': 'invalid'},
                        {'DIGEST': 'foreign@sha256:'+'c'*64}):
            self.assertNotEqual(self.invoke('update', **failure).returncode, 0)
            self.assertEqual(self.active.resolve(), old)
            self.assertEqual((old / 'runner-image').read_text().strip(), DIGEST)
        new_digest = 'ghcr.io/rocker-code/m2t-runner@sha256:' + 'e'*64
        self.success(self.invoke('update', DIGEST=new_digest))
        self.assertNotEqual(old, self.active.resolve())
        self.assertTrue((old / 'skills/m2t-integration-tests/scripts/m2t').exists())
        self.assertEqual((old / 'runner-image').read_text().strip(), DIGEST)

    def test_latest_selects_package_revision_not_unreleased_main(self):
        published = 'd' * 40
        self.success(self.invoke(LABEL=published))
        manifest = json.loads((self.active / 'manifest.json').read_text())
        self.assertEqual(manifest['revision'], published)
        self.assertEqual(manifest['image'], DIGEST)
        calls = self.log.read_text()
        self.assertIn('contents/scripts/install.py?ref=' + REVISION, calls)
        self.assertIn('/git/trees/' + published + '?recursive=1', calls)
        self.assertNotIn('/git/trees/' + REVISION, calls)

    def test_unavailable_latest_never_falls_back_to_sha_or_changes_active(self):
        self.success(self.invoke())
        before = os.readlink(self.active)
        self.log.write_text('')
        self.assertNotEqual(self.invoke('update', FAIL_PULL='1').returncode, 0)
        calls = self.log.read_text()
        self.assertIn('docker pull ghcr.io/rocker-code/m2t-runner:latest', calls)
        self.assertNotIn('docker pull ghcr.io/rocker-code/m2t-runner:sha-', calls)
        self.assertEqual(os.readlink(self.active), before)

    def test_explicit_revision_still_rejects_a_different_image_revision(self):
        self.success(self.invoke())
        old = self.active.resolve()
        result = subprocess.run(
            ['python3', str(ROOT / 'scripts/install.py'), '--revision', REVISION, '--mode', 'update'],
            env=dict(self.env, LABEL='d' * 40), capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'runner revision does not match package', result.stderr)
        self.assertEqual(self.active.resolve(), old)

    def test_api_truncation_corruption_and_unsafe_resources(self):
        original = json.loads(json.dumps(self.data))
        mutations = [lambda: self.data['tree'].update(truncated=True),
                     lambda: self.data['tree']['tree'].pop(),
                     lambda: self.data['tree']['tree'][0].update(mode='120000'),
                     lambda: self.data['tree']['tree'][0].update(path='skills/m2t-integration-tests/../escape'),
                     lambda: self.data['blobs'][self.data['tree']['tree'][0]['sha']].update(content='YQ==')]
        for mutate in mutations:
            self.data = json.loads(json.dumps(original))
            mutate()
            # Remove a mandatory resource rather than relying on filesystem iteration order.
            if len(self.data['tree']['tree']) != len(original['tree']['tree']):
                self.data['tree']['tree'] = [item for item in self.data['tree']['tree'] if not item['path'].endswith('/SKILL.md')]
            self.save()
            self.assertNotEqual(self.invoke().returncode, 0)
            self.assertFalse(os.path.lexists(self.active))

    def test_bootstrap_truncation_or_corrupt_installer_has_no_mutations(self):
        for shell in ('sh', 'dash'):
            code = (ROOT / 'scripts/install.sh').read_bytes()
            result = subprocess.run([shell], input=code[:code.index(b'    python3 -')],
                                    env=self.env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.log.exists())
        self.assertNotEqual(self.invoke(FAIL_GH='1').returncode, 0)
        self.assertFalse(self.active.parent.exists())
        self.data['installer']['content'] = 'YQ=='
        self.save()
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(self.active.parent.exists())

    def test_tampered_existing_version_is_preserved_and_rejected(self):
        self.success(self.invoke())
        resource = self.active / 'skills/m2t-integration-tests/SKILL.md'
        resource.write_text('foreign modification')
        self.assertNotEqual(self.invoke('update').returncode, 0)
        self.assertEqual(resource.read_text(), 'foreign modification')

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
        processes = [subprocess.Popen(['sh'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=dict(self.env, PULL_DELAY='0.15')) for _ in range(2)]
        for process in processes:
            process.stdin.write((ROOT / 'scripts/update.sh').read_bytes())
            process.stdin.close()
            process.stdin = None
        for process in processes:
            stdout, stderr = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, (stdout + stderr).decode())
        self.assertEqual(len(list((self.active.parent / 'versions').iterdir())), 1)
        self.assertFalse(list(self.active.parent.glob('.stage-*')))
        self.success(subprocess.run([str(self.cli), '--help'], env=self.env, capture_output=True))

    def test_failure_during_link_setup_rolls_back_created_links(self):
        broken = self.home / '.codex/skills'
        broken.parent.mkdir()
        broken.write_text('foreign parent')
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(os.path.lexists(self.cli))
        self.assertFalse(os.path.lexists(self.active))
        self.assertEqual(broken.read_text(), 'foreign parent')


if __name__ == '__main__':
    unittest.main()
