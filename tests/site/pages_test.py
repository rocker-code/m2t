"""Run the Pages build against the installer's anonymous GitHub fixture."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests/installer'))
from distribution_test import PublicRelease, dist

LATEST = dist.API + '/releases/latest'


class WorkflowTest(unittest.TestCase):
    def test_main_push_and_hourly_refresh_package_before_upload(self):
        workflow = (ROOT / '.github/workflows/pages.yml').read_text()
        triggers = workflow.split('on:\n', 1)[1].split('\nconcurrency:')[0]
        self.assertRegex(triggers, r"^  push:\n    branches: \[main\]\n  schedule:\n    - cron: '\d+ \* \* \* \*'\n$")
        package, deploy = workflow.split('  deploy:')
        self.assertIn("if: ${{ github.ref == 'refs/heads/main' }}", package)
        self.assertIn('needs: package', deploy)
        self.assertIn('permissions:\n      contents: read\n    steps:', package)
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
        for original in (ROOT / 'site').rglob('index.html'):
            page = self.root / original.relative_to(ROOT)
            if tag:
                html = page.read_text()
                self.assertEqual(html.count('/releases/tag/'), 1)
                self.assertIn(f'href="{dist.RELEASES}/tag/{tag}"', html)
                self.assertIn(f'>{tag}</a>', html)
                self.assertNotIn('SENSITIVE_RESPONSE', html)
            else:
                self.assertEqual(page.read_bytes(), original.read_bytes())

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
