"""Offline step checks: python3 tests/ci/consumer_test.py (PyYAML, Bash, jq)."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((ROOT / 'examples/github-actions/m2t.yml').read_text())
JOB = WORKFLOW['jobs']['unit']
CHECKOUT, CREATE, INSTALL, AUTH, UNIT, CLEAN = JOB['steps']
SECRET = json.dumps({'http-basic': {'example.org': {'password': 'sentinel-$(id)'}}})

# Supply only the network and installed-program boundaries. The runner below
# executes the YAML's own Bash, including the download and completion checks.
CURL = r'''#!/bin/bash
set -eu
touch requested
while [[ $1 != -o ]]; do shift; done
echo -n 200
[[ $MODE != truncated ]] || exit 0
cat > "$2" <<'SCRIPT'
{
set -eu
test "$1" = --version
test "$2" = "$M2T_VERSION"
test -z "${COMPOSER_AUTH_JSON+x}"
if [ "$MODE" = unavailable ]; then exit 17; fi
active="$HOME/.local/share/m2t/active"
cli="$active/skills/m2t-integration-tests/scripts/m2t"
mkdir -p "$(dirname "$cli")" "$HOME/.local/bin"
cat > "$cli" <<'CLI'
#!/bin/bash
set -eu
[[ $1 != --help ]] || exit 0
[[ $* == 'unit app/code/Vendor/Module/Test/Unit' ]]
[[ -z ${COMPOSER_AUTH_JSON+x} && ! -e db/dump.sql ]]
touch tested
if [[ $MODE == assertion ]]; then echo 'Assertion failed'; exit 9; fi
echo '3 passed'
CLI
chmod +x "$cli"
ln -s "$cli" "$HOME/.local/bin/m2t"
revision=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
echo "{\"version\":\"$2\",\"revision\":\"$revision\"}" > "$active/manifest.json"
if [ "$MODE" = mismatch ]; then revision=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb; fi
if [ "$MODE" != silent ]; then echo "m2t: install complete; version $2; revision $revision"; fi
# m2t-install-complete
}
SCRIPT
'''


class ConsumerTest(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(WORKFLOW['on'], {'push': {'branches': ['main']}})
        self.assertEqual(WORKFLOW['permissions'], {'contents': 'read'})
        self.assertEqual(set(WORKFLOW['jobs']), {'unit'})
        self.assertNotIn('permissions', JOB)
        self.assertEqual(JOB['defaults']['run']['shell'], 'bash')
        self.assertEqual(CHECKOUT, {'uses': 'actions/checkout@v6', 'with': {'persist-credentials': False}})
        self.assertEqual(AUTH['env'], {'COMPOSER_AUTH_JSON': '${{ secrets.COMPOSER_AUTH_JSON }}'})
        self.assertEqual(str(WORKFLOW).count('secrets.'), 1)
        self.assertNotIn('continue-on-error', str(WORKFLOW))
        self.assertEqual(CLEAN['if'], 'always()')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        curl = self.root / 'curl'
        curl.write_text(CURL)
        curl.chmod(0o700)
        self.foreign = self.root / 'm2t.0123456789'
        self.foreign.mkdir()
        (self.foreign / 'keep').touch()
        self.env = dict(PATH=f'{self.root}:/usr/bin:/bin', RUNNER_TEMP=tmp.name,
                        GITHUB_ENV=str(self.root / 'env'), GITHUB_PATH=str(self.root / 'path'),
                        MODE='success')

    def step(self, step, code=0, **extra):
        result = subprocess.run(['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', step['run']],
                                env={**self.env, **step.get('env', {}), **extra}, cwd=self.root,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)
        output = result.stdout + result.stderr
        self.assertNotIn('sentinel', output)
        self.assertEqual(result.returncode, code, output)
        return output

    def create(self):
        for name in ('env', 'path', 'tested'):
            (self.root / name).unlink(missing_ok=True)
        self.step(CREATE)
        self.env.update(line.split('=', 1) for line in (self.root / 'env').read_text().splitlines())
        self.home = Path(self.env['HOME'])
        self.assertEqual(self.home.parent, self.root)
        self.assertEqual(self.home.stat().st_mode & 0o777, 0o700)

    def install(self, mode='success', code=0):
        self.create()
        self.step(INSTALL, code, MODE=mode, M2T_VERSION='0.0.0-fixture')
        if not code:
            self.env['PATH'] = (self.root / 'path').read_text().strip() + ':' + self.env['PATH']

    def cleanup(self):
        self.step(CLEAN)
        self.assertFalse(self.home.exists())
        self.assertTrue((self.foreign / 'keep').exists())

    def test_required_pin(self):
        self.create()
        self.step(INSTALL, 1, M2T_VERSION='')
        self.assertFalse((self.root / 'requested').exists())
        self.cleanup()

    def test_install_failures(self):
        for mode, code in [('unavailable', 17), ('silent', 1), ('mismatch', 1), ('truncated', 1)]:
            with self.subTest(mode=mode):
                self.install(mode, code)
                self.assertFalse((self.root / 'path').exists())
                self.cleanup()

    def test_invalid_credentials(self):
        for raw in ('', '{sentinel', '[]'):
            with self.subTest(raw=raw):
                self.install()
                self.assertIn('COMPOSER_AUTH_JSON', self.step(AUTH, 1, COMPOSER_AUTH_JSON=raw))
                self.assertFalse((self.home / '.composer/auth.json').exists())
                self.cleanup()

    def test_unit_and_cleanup(self):
        for mode, code, summary in [('success', 0, '3 passed'), ('assertion', 9, 'Assertion failed')]:
            with self.subTest(mode=mode):
                self.install()
                self.step(AUTH, COMPOSER_AUTH_JSON=SECRET)
                auth = self.home / '.composer/auth.json'
                self.assertEqual(auth.read_text(), SECRET)
                self.assertEqual(auth.parent.stat().st_mode & 0o777, 0o700)
                self.assertEqual(auth.stat().st_mode & 0o777, 0o600)
                self.assertIn(summary, self.step(UNIT, code, MODE=mode))
                self.assertTrue((self.root / 'tested').exists())
                self.cleanup()

    def test_cleanup_refuses_foreign_home_after_failure(self):
        self.install()
        self.step(AUTH, COMPOSER_AUTH_JSON=SECRET)
        self.step(UNIT, 9, MODE='assertion')
        self.assertIn('Refusing', self.step(CLEAN, 1, HOME=str(self.foreign)))
        self.cleanup()


if __name__ == '__main__':
    unittest.main()
