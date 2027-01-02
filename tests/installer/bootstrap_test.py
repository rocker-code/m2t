"""POSIX entry and operator transfer checks, no network or user credentials."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ('docs/README.quickstart.md', 'docs/installation-global.md', 'docs/wiki/Installation.md')
COMMAND = runpy.run_path(str(ROOT / 'scripts/smoke-public.py'))['COMMAND']
README = (ROOT / 'README.md').read_text()
PIN = '--version 0.3.0-rc.4'


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(PATH=f'{self.root}:/usr/bin:/bin', HOME=str(self.root), TMPDIR=str(self.root))
        curl = self.root / 'curl'
        curl.write_text('''#!/bin/sh
touch "$HOME/requested"
if [ "$1" = -fsSL ]; then
    printf '%s' "$BODY"
    [ "$STATUS" = 0 ] || echo "HTTP $HTTP_CODE" >&2
    exit "$STATUS"
fi
while [ "$1" != -o ]; do shift; done
printf '%s' "$BODY" > "$2"
printf '%s' "$HTTP_CODE"
exit "$STATUS"
''')
        curl.chmod(0o755)

    def test_generated_scripts_and_arguments(self):
        render = runpy.run_path(str(ROOT / 'scripts/render-bootstrap.py'))['render']
        for mode in ('install', 'update'):
            path = ROOT / f'scripts/{mode}.sh'
            self.assertEqual(path.read_text(), render(mode))
            for shell in ('sh', 'dash'):
                for args in (['--version'], ['--version', ''], ['--version', 'v1.2.3'],
                             ['--version', '1.0.0-01'], ['--version', '1.2.3'] * 2,
                             ['--latest'], ['--mode', 'install'], ['--candidate', 'test']):
                    result = subprocess.run([shell, path, *args], env=self.env, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b'--version', result.stderr)
                    self.assertFalse((self.root / 'requested').exists())

    def test_documented_transfers(self):
        warning = README.index('An empty download')
        self.assertIn('#anonymous-installation-and-update', README)
        self.assertIn('latest approved stable release', README)
        self.assertIn('Updates are manual', README)
        self.assertIn(PIN, README)
        self.assertNotIn('gh auth', README)
        for mode in ('install', 'update'):
            command = COMMAND.replace('MODE', mode)
            self.assertLess(warning, README.index(f'https://m2t.run/{mode}.sh'))
            self.assertEqual(README.count(f'https://m2t.run/{mode}.sh'), 1)
            self.assertIn('```sh\n' + command + '\n```', (ROOT / GUIDES[1]).read_text())
            pipe = f'curl -fsSL https://m2t.run/{mode}.sh | sh'
            self.assertIn('```sh\n' + pipe + '\n```', README)
            for guide in GUIDES:
                text = (ROOT / guide).read_text()
                self.assertIn('```sh\n' + pipe + '\n```', text)
                self.assertIn(PIN, text)
                self.assertIn('latest approved stable release', text)
                self.assertIn('#anonymous-installation-and-update', text)
                self.assertIn('m2t: ' + mode + ' complete', text)
                self.assertNotIn('gh auth', text)

    def test_initial_transfer(self):
        # Observe dispatch before any Python (including release selection) can run.
        python = self.root / 'python3'
        python.write_text('''#!/bin/sh
printf '%s' "$*" > "$HOME/ran"
exit 17
''')
        python.chmod(0o755)
        destinations = ('.local/bin/m2t', '.local/share/m2t/active',
                        '.config/opencode/skills/m2t-integration-tests', '.codex/skills/m2t-integration-tests',
                        '.config/opencode/skills/m2t-setup', '.codex/skills/m2t-setup')
        for name in destinations:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to('previous')
        ran = self.root / 'ran'
        for mode in ('install', 'update'):
            other = 'update' if mode == 'install' else 'install'
            script = (ROOT / f'scripts/{mode}.sh').read_text()
            wrong = (ROOT / f'scripts/{other}.sh').read_text()
            checked = COMMAND.replace('MODE', mode)
            pin = checked.replace('sh "$d/script"', f'sh "$d/script" {PIN}')
            cuts = [len(script) // 2, *range(script.rindex('m2t_bootstrap'), len(script))]
            for shell in ('sh', 'dash'):
                pipe = f'curl -fsSL https://m2t.run/{mode}.sh | {shell}'
                cases = [(pipe, '', 22, 404, 0), (pipe, '', 0, 200, 0),
                         (checked, '', 0, 200, 1), (checked, script, 22, 200, 22),
                         (checked, script, 0, 206, 1), (checked, wrong, 0, 200, 1),
                         (checked, script[:-1], 0, 200, 1), (pipe, script, 0, 200, 17),
                         (checked, script, 0, 200, 17), (pin, script, 0, 200, 17)]
                cases.extend((pipe, script[:cut], 0, 200, 2) for cut in cuts)
                for command, body, status, code, expected in cases:
                    with self.subTest(mode=mode, shell=shell, size=len(body), status=status, code=code):
                        ran.unlink(missing_ok=True)
                        env = dict(self.env, BODY=body, STATUS=str(status), HTTP_CODE=str(code))
                        result = subprocess.run([shell, '-c', command], env=env, capture_output=True)
                        self.assertEqual(result.returncode, expected, result.stderr)
                        if expected == 17:
                            suffix = f' {PIN}' if command == pin else ''
                            self.assertEqual(ran.read_text(), f'-IB - {mode}' + suffix)
                        else:
                            self.assertFalse(ran.exists())
                            if body or status:
                                self.assertTrue(result.stderr)
                        for name in destinations:
                            self.assertEqual((self.root / name).readlink(), Path('previous'))
                        self.assertFalse(list(self.root.glob('tmp.*')))
