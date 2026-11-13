"""Check the linked agent-facing surfaces without pretending to run an agent."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AgentGuidanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = (ROOT / 'skills/m2t-integration-tests/SKILL.md').read_text()
        cls.readme = (ROOT / 'README.md').read_text()
        cls.unit_sigkill = cls.readme.split('Na saída normal ou Ctrl-C', 1)[1].split(
            'Cache compartilhado de vendor', 1)[0]

    def test_public_entry_and_selectors(self):
        self.assertIn('Start with `m2t exec -- php -v`', self.skill)
        self.assertIn('without supplied `--worktree`', self.skill)
        self.assertIn('m2t --worktree /path/to/other/worktree test', self.skill)
        self.assertIn('m2t --worktree /path/to/worktree unit', self.skill)
        self.assertNotIn('bash <this skill', self.skill)
        self.assertIn('diagnose PATH', self.skill)

    def test_prerequisites_and_access(self):
        for phrase in ('$HOME/.composer/auth.json', 'even on cache hits',
                       'Never search other checkouts', 'needs neither Composer authentication',
                       'Follow announced phases', '`--write`', '`--git`'):
            self.assertIn(phrase, self.skill)
        self.assertNotIn('export COMPOSER_AUTH', self.skill)

    def test_no_agent_docker_cleanup_on_linked_surfaces(self):
        for text in (self.skill, self.unit_sigkill):
            for forbidden in ('docker ps', 'docker rm', 'docker volume rm',
                              'docker volume prune'):
                self.assertNotIn(forbidden, text)
            self.assertIn('m2t doctor', text)
            self.assertIn('human/operator' if text == self.skill else 'operador humano', text)
        self.assertIn('`/src`', self.readme)
        self.assertIn('state discard is authorized', self.skill)

    def test_native_results_and_public_diagnosis(self):
        for phrase in ('m2t runs show <id> --json', 'm2t status', 'JUnit',
                       'original logs and status', 'GraphQL', 'm2t hooks install',
                       'Codes 64–78 mean the tests did not run'):
            self.assertIn(phrase, self.skill)


if __name__ == '__main__':
    unittest.main()
