"""POSIX entry and operator transfer checks, no network or user credentials."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ('README.md', 'docs/README.quickstart.md', 'docs/installation-global.md', 'docs/wiki/Instalacao.md')
COMMAND = runpy.run_path(str(ROOT / 'scripts/smoke-public.py'))['COMMAND']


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
printf 200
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

    def test_initial_transfer(self):
        for mode in ('install', 'update'):
            command = COMMAND.replace('MODE', mode)
            for guide in GUIDES:
                text = (ROOT / guide).read_text()
                self.assertIn('```sh\n' + command + '\n```', text)
                self.assertIn('--version 1.3.0-rc.1', text)
                self.assertIn('pendente de validação', text)
                self.assertNotIn('gh auth', text)
            marker = f'# m2t-{mode}-complete'
            for shell in ('sh', 'dash'):
                result = subprocess.run([shell, '-c', command], capture_output=True,
                                        env=dict(self.env, BODY='exit 17\n' + marker, STATUS='0'))
                self.assertEqual(result.returncode, 17)
                for body, status in (('', 0), ('touch "$HOME/ran"\n', 0),
                                     ('touch "$HOME/ran"\n' + marker, 22)):
                    result = subprocess.run([shell, '-c', command], capture_output=True,
                                            env=dict(self.env, BODY=body, STATUS=str(status)))
                    self.assertEqual(result.returncode, status or 1)
                    self.assertFalse((self.root / 'ran').exists())
                    self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))
