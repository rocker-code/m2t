"""Run the Pages build against the installer's anonymous GitHub fixture."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests/installer'))
from distribution_test import PublicRelease, dist

LATEST = dist.API + '/releases/latest'
SITE = runpy.run_path(str(ROOT / 'scripts/site/render.py'))
from matrix_report import Snapshot


class WorkflowTest(unittest.TestCase):
    def test_main_push_and_hourly_refresh_package_before_upload(self):
        workflow = (ROOT / '.github/workflows/pages.yml').read_text()
        triggers = workflow.split('on:\n', 1)[1].split('\nconcurrency:')[0]
        self.assertRegex(triggers, r"^  push:\n    branches: \[main\]\n  schedule:\n    - cron: '\d+ \* \* \* \*'\n$")
        package, deploy = workflow.split('  deploy:')
        self.assertIn("if: ${{ github.repository == 'rocker-code/m2t' && github.ref == 'refs/heads/main' }}", package)
        self.assertIn('needs: package', deploy)
        self.assertIn('permissions:\n      contents: read\n      actions: read\n    steps:', package)
        self.assertIn('ref: ${{ github.sha }}\n          persist-credentials: false', package)
        self.assertIn('test "$(git rev-parse HEAD)" = "$GITHUB_SHA"', package)
        self.assertNotIn('write', package)
        self.assertNotIn('git push', package)
        self.assertEqual(workflow.count('github.token'), 1)
        self.assertIn('GH_TOKEN: ${{ github.token }}', package)
        self.assertIn('permissions:\n      pages: write\n      id-token: write\n    environment:', deploy)
        steps = ['python3 scripts/render-bootstrap.py', 'git diff --exit-code -- scripts/install.sh scripts/update.sh',
                 'cp scripts/install.sh scripts/update.sh site/', 'python3 scripts/site/render.py --pages',
                 'actions/upload-pages-artifact@', 'path: site/']
        positions = [package.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))


class PagesTest(PublicRelease):
    def setUp(self):
        super().setUp()
        shutil.copytree(ROOT / 'scripts/site', self.root / 'scripts/site')
        shutil.copy(ROOT / 'scripts/distribution.py', self.root / 'scripts')
        shutil.copy(ROOT / 'scripts/release_artifacts.py', self.root / 'scripts')
        for directory in ('tests/live', 'skills/m2t-integration-tests/scripts/lib'):
            (self.root / directory).mkdir(parents=True)
            for path in (ROOT / directory).glob('*.py'):
                shutil.copy(path, self.root / directory)
        (self.root / 'site').mkdir()

    def render(self, **env):
        self.log.write_text('')
        (self.root / 'routes').write_text(json.dumps(self.routes))
        return subprocess.run([sys.executable, '-B', 'scripts/site/render.py', '--pages'],
                              cwd=self.root, env=dict(self.env, **env), capture_output=True, timeout=30)

    def build(self, tag=None, **env):
        result = self.render(**env)
        self.success(result)
        self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)
        requests = self.log.read_text().splitlines()
        self.assertEqual(requests.count(LATEST), 1)
        if tag:
            self.assertEqual(requests, [LATEST, self.tag_url, self.meta['assets'][1]['url']])
        for original, content in SITE['pages'](tag, snapshot=Snapshot('', 0, '', {})):
            page = self.root / original.relative_to(ROOT)
            self.assertEqual(page.read_bytes(), content.encode())
            if tag and page.name == 'index.html':
                html = page.read_text()
                self.assertEqual(html.count('/releases/tag/'), 1)
                self.assertIn(f'href="{dist.RELEASES}/tag/{tag}"', html)
                self.assertIn(f'>{tag}</a>', html)
                self.assertNotIn('SENSITIVE_RESPONSE', html)

    def test_one_collection_recovers_without_leaking_into_release_or_git(self):
        self.stub('git', '''
import os, sys
assert sys.argv[1:] == ['rev-parse', 'HEAD'] and 'GH_TOKEN' not in os.environ
print('a'*40)
''')
        # Keep the release fixture's real curl stub, checking its environment too.
        curl = self.bin / 'curl'
        curl.write_text(curl.read_text().replace('args = sys.argv', "assert 'GH_TOKEN' not in os.environ\nargs = sys.argv"))
        (self.root / 'sitecustomize.py').write_text('''
import io, json, os, urllib.request

def open_fixture(request, timeout):
    assert timeout <= 10 and 'GH_TOKEN' not in os.environ
    assert request.unredirected_hdrs['Authorization'] == 'Bearer SENSITIVE_RESPONSE'
    assert 'Authorization' not in request.headers
    path = request.full_url.split('/repos/rocker-code/m2t/')[1]
    with open('reads', 'a') as log:
        print(path, file=log)
    if os.environ.get('OFFLINE'):
        raise OSError('SENSITIVE_RESPONSE')
    repo = dict(full_name='rocker-code/m2t')
    meta = dict(repository=repo, head_repository=repo, path='.github/workflows/runner-image.yml',
                id=42, run_attempt=1, head_sha='a'*40, head_branch='main', event='push', created_at='2026-01-01T00:00:00Z')
    job = dict(name='Magento 2.4.7 — Unit Tests', run_id=42, head_sha='a'*40, run_attempt=1,
               status='in_progress', conclusion=None)
    data = {'git/ref/heads/main': dict(ref='refs/heads/main', object=dict(sha='a'*40, type='commit')),
            'actions/workflows/runner-image.yml/runs?branch=main&event=push&per_page=1': dict(workflow_runs=[meta]),
            'actions/runs/42/attempts/1/jobs?per_page=100': dict(jobs=[job], total_count=1),
            'actions/runs/42/artifacts?per_page=100': dict(artifacts=[], total_count=0)}
    response = io.BytesIO(json.dumps(data[path]).encode())
    response.headers = {}
    return response

urllib.request.urlopen = open_fixture
''')
        env = dict(GH_TOKEN='SENSITIVE_RESPONSE', PYTHONPATH=str(self.root))
        self.build(self.meta['tag_name'], OFFLINE='1', **env)
        result = self.render(FAIL_URL=LATEST, **env)
        self.success(result)
        self.assertNotIn(b'SENSITIVE_RESPONSE', result.stdout + result.stderr)
        self.assertEqual(len((self.root / 'reads').read_text().splitlines()), 7)
        for path in (self.root / 'site').rglob('*'):
            if path.is_file() and path.name != 'sitemap.xml':
                self.assertIn('42', path.read_text())
                self.assertNotIn('SENSITIVE_RESPONSE', path.read_text())
        html = (self.root / 'site/index.html').read_text()
        self.assertIn('<td>Running</td>', html)
        self.assertNotIn('/releases/tag/', html)
        self.assertIn('>Running<', (self.root / 'site/compatibility.svg').read_text())

    def test_refresh_omission_and_recovery(self):
        self.build(self.meta['tag_name'])
        self.release('1.3.0', revision='e' * 40, asset_id=20)
        self.meta['html_url'] = 'https://example.invalid/SENSITIVE_RESPONSE'
        self.save()
        self.build('v1.3.0')
        self.build(FAIL_URL=LATEST)
        self.route(LATEST, b'SENSITIVE_RESPONSE', '404')
        self.build()
        self.route(LATEST, b'{"tag_name": "SENSITIVE_RESPONSE"')
        self.build()
        self.save()
        self.build('v1.3.0')

    def test_prompt_tracks_approved_stable_without_changing_staged_scripts(self):
        for mode in ('install', 'update'):
            shutil.copy(ROOT / f'scripts/{mode}.sh', self.root / 'site')
        self.original_release()
        self.build('v0.4.3')
        page = self.root / 'site/index.html'
        self.assertNotIn('m2t-setup', page.read_text())
        for version in ('0.4.4', '0.4.10'):
            self.release(version)
            self.build('v' + version)
            self.assertIn('m2t-setup', page.read_text())
            self.build(FAIL_URL=LATEST)
            self.assertNotIn('m2t-setup', page.read_text())
        self.build('v0.4.10')
        self.assertIn('m2t-setup', page.read_text())
        for mode in ('install', 'update'):
            self.assertEqual((self.root / f'site/{mode}.sh').read_bytes(), (ROOT / f'scripts/{mode}.sh').read_bytes())

    def test_ineligible_latest(self):
        assets = self.meta['assets']
        for changes in (dict(draft=True), dict(prerelease=True), dict(published_at=None),
                        dict(tag_name='v1.3.0-rc.1'), dict(tag_name='v1.2.0"><script>'),
                        dict(assets=[]), dict(assets=assets[:1]), dict(assets=assets * 2)):
            with self.subTest(fields=list(changes)):
                self.route(LATEST, dict(self.meta, **changes))
                self.build()
        self.record['revision'] = '0' * 40
        self.assets()
        self.build()

    def test_missing_template_is_fatal_even_without_a_release(self):
        (self.root / 'scripts/site/index.html').unlink()
        result = self.render(FAIL_URL=LATEST)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'index.html', result.stderr)
