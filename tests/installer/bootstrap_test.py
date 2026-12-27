"""POSIX entry and operator transfer checks, no network or user credentials."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ('docs/README.quickstart.md', 'docs/installation-global.md', 'docs/wiki/Instalacao.md')
COMMAND = runpy.run_path(str(ROOT / 'scripts/smoke-public.py'))['COMMAND']
README = (ROOT / 'README.md').read_text()


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(PATH=f'{self.root}:/usr/bin:/bin', HOME=str(self.root), TMPDIR=str(self.root))
        curl = self.root / 'curl'
        curl.write_text('''#!/bin/sh
touch "$HOME/requested"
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

    def checked_readme_command(self, mode):
        start = f'**{mode.title()}**\n\n```sh\n'
        command = README.split(start, 1)[1].split('\n```', 1)[0]
        # Only the outer parentheses and the opening braces need special separators.
        lines = COMMAND.splitlines()[1:-1]
        one_line = '(' + '; '.join(line.strip() for line in lines).replace('{; ', '{ ') + ')'
        self.assertEqual(command, one_line.replace('MODE', mode))
        return command

    def test_documented_transfers(self):
        warning = README.index('Public installer pending validation')
        self.assertIn('latest approved stable release', README)
        self.assertIn('Updates are manual', README)
        self.assertIn('--version 1.3.0-rc.1', README)
        self.assertNotIn('gh auth', README)
        for mode in ('install', 'update'):
            command = COMMAND.replace('MODE', mode)
            self.assertLess(warning, README.index(f'https://m2t.run/{mode}.sh'))
            self.assertEqual(README.count(f'https://m2t.run/{mode}.sh'), 1)
            self.checked_readme_command(mode)
            for guide in GUIDES:
                text = (ROOT / guide).read_text()
                self.assertIn('```sh\n' + command + '\n```', text)
                self.assertIn('--version 1.3.0-rc.1', text)
                self.assertIn('pendente de validação', text)
                self.assertNotIn('gh auth', text)

    def test_initial_transfer(self):
        for mode in ('install', 'update'):
            other = 'update' if mode == 'install' else 'install'
            script = 'touch "$HOME/ran"\n'
            complete = script + f'# m2t-{mode}-complete'
            cases = (
                # Response body, curl status, HTTP code, expected exit, executed
                (complete, 0, 200, 0, True),
                (script + f'exit 17\n# m2t-{mode}-complete', 0, 200, 17, True),
                (complete, 22, 200, 22, False),
                ('', 0, 200, 1, False),
                (script, 0, 200, 1, False),
                (script + f'# m2t-{other}-complete', 0, 200, 1, False),
                (complete, 0, 206, 1, False),
            )
            for command in (COMMAND.replace('MODE', mode), self.checked_readme_command(mode)):
                for shell in ('sh', 'dash'):
                    for body, status, code, expected, executed in cases:
                        with self.subTest(mode=mode, shell=shell, multiline='\n' in command,
                                          body=body, status=status, code=code):
                            ran = self.root / 'ran'
                            ran.unlink(missing_ok=True)
                            env = dict(self.env, BODY=body, STATUS=str(status), HTTP_CODE=str(code))
                            result = subprocess.run([shell, '-c', command], env=env, capture_output=True)
                            self.assertEqual(result.returncode, expected, result.stderr)
                            self.assertEqual(ran.exists(), executed)
                            self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))
