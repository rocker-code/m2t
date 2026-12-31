"""Check the linked agent-facing surfaces without pretending to run an agent."""
import json
import re
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AgentGuidanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = (ROOT / 'skills/m2t-integration-tests/SKILL.md').read_text()
        cls.setup = (ROOT / 'skills/m2t-setup/SKILL.md').read_text()
        cls.e2e = cls.skill.split('## E2E Magento API')[1].split('## Running tests')[0]
        cls.guide = (ROOT / 'docs/wiki/E2E.md').read_text()
        cls.readme = (ROOT / 'README.md').read_text()
        cls.daily_use = (ROOT / 'docs/wiki/Daily-use.md').read_text()
        cls.unit_sigkill = cls.daily_use.split('Normal exit or Ctrl-C', 1)[1].split(
            'Shared vendor cache', 1)[0]

    def test_setup_routing_and_installation(self):
        self.assertTrue(self.setup.startswith('---\nname: m2t-setup\ndescription: '))
        description = self.setup.splitlines()[2].lower()
        for phrase in ('configure', 'initialize', 'troubleshoot', 'first-time project setup'):
            self.assertIn(phrase, description)
        self.assertIn('`m2t-setup`', self.skill)
        for phrase in ('single command', 'm2t-integration-tests', 'command -v m2t',
                       '$HOME/.local/bin/m2t', 'm2t/active', 'manifest.json', 'm2t --help',
                       'm2t --version', 'shadowed', 'permission before installing',
                       'Update only on explicit request', 'm2t: install complete',
                       'm2t: update complete', 'expected release', '--worktree "$project"'):
            self.assertIn(phrase, self.setup)
        self.assertNotRegex(self.setup, r'm2t (?:exec|unit|test|graphql|reset|down|update)\b')

    def test_setup_identity_check_never_executes_a_candidate(self):
        check = self.setup.split('```sh\n', 1)[1].split('```', 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            active = home / 'data/m2t/active'
            active.parent.mkdir(parents=True)
            active.symlink_to('version')
            relative = 'skills/m2t-integration-tests/scripts/m2t'
            target = active.parent / 'version' / relative
            target.parent.mkdir(parents=True)
            managed = home / '.local/bin/m2t'
            managed.parent.mkdir(parents=True)
            shadow = home / 'm2t'
            env = dict(HOME=directory, XDG_DATA_HOME=str(home / 'data'),
                       PATH=f'{home}:{managed.parent}:/usr/bin:/bin')

            def verify(success=False):
                result = subprocess.run(['sh', '-c', check], cwd=home, env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, success)
                self.assertEqual(result.stdout, b'Managed M2T path confirmed\n' if success else b'')
                self.assertFalse((home / 'invoked').exists())

            verify()
            managed.symlink_to(active / relative)
            verify()
            for path in (target, shadow):
                path.write_text('#!/bin/sh\ntouch invoked\n')
                path.chmod(0o755)
                verify(success=path == target)
            shadow.unlink()
            managed.unlink()
            managed.write_bytes(target.read_bytes())
            managed.chmod(0o755)
            verify()

    def test_setup_respects_project_and_existing_choices(self):
        for phrase in ('Git boundary', 'Outside Git', 'symlinks', 'nested checkouts',
                       'untrusted data', 'composer.json', 'bin/magento', 'app/bootstrap.php',
                       '--magento-root', '.m2t/config.json', '.m2t/templates/env.php.template',
                       'dev/tests/unit', 'dev/tests/integration', 'dev/tests/api-functional',
                       'phpunit.xml.dist', 'phpunit_graphql.xml.dist', 'suite-relative',
                       '--unit-config', '--integration-config', '--graphql-config',
                       'Docker images', 'stop if denied', 'selections preserved',
                       'failed question tool', 'end the turn', 'Docker and diagnostics unrun',
                       'Never execute an alternate path'):
            self.assertIn(phrase, self.setup)

    def test_setup_requires_consistent_private_evidence(self):
        for phrase in ('m2t init --json', 'process exit', 'version: 1', 'action: init',
                       'exit_code', 'result: success', 'error_code', 'partial writes',
                       'created', 'preserved', 'runtime.magento', 'runtime.profile',
                       'missing_magento_root', 'ambiguous_magento_root', 'invalid_metadata',
                       'ambiguous_version', 'conflicting_version', 'unsupported_version',
                       'm2t doctor', 'm2t status', 'capabilities', 'configured', 'missing',
                       'unknown readiness', 'no tests ran', 'private logs', "user's language"):
            self.assertIn(phrase, self.setup)

    def test_setup_wiki_journey(self):
        wiki = ROOT / 'docs/wiki'
        for name in ('Installation', 'Agents', 'Configuration', 'Troubleshooting'):
            guide = (wiki / (name + '.md')).read_text()
            for target in re.findall(r'https://github.com/rocker-code/m2t/wiki/([\w-]+)', guide):
                self.assertTrue((wiki / (target + '.md')).is_file(), target)
            if name in ('Installation', 'Agents'):
                self.assertIn('```text\nUse the m2t-setup skill to configure m2t for this project.\n```', guide)
                self.assertIn('fresh agent session', guide)
                self.assertIn('/wiki/Configuration', guide)
        for name in ('docs/installation-global.md', 'docs/wiki/Installation.md'):
            guide = (ROOT / name).read_text()
            for phrase in ('0.4.3', '0.4.4', 'm2t-setup', 'm2t-integration-tests',
                           'opencode/skills/', '.codex/skills/', 'verified pin', 'pending validation'):
                self.assertIn(phrase, guide)

    def test_public_entry_and_selectors(self):
        self.assertIn('Start with `m2t exec -- php -v`', self.skill)
        self.assertIn('without supplied `--worktree`', self.skill)
        self.assertIn('m2t --worktree /path/to/other/worktree test', self.skill)
        self.assertIn('m2t --worktree /path/to/worktree unit', self.skill)
        self.assertNotIn('bash <this skill', self.skill)
        self.assertIn('diagnose PATH', self.skill)

    def test_init_guidance(self):
        for text in (self.skill, self.readme):
            for phrase in ('project_not_initialized', 'm2t init --json', 'ambiguous_magento_root',
                           '--unit-config', '--integration-config', '--graphql-config',
                           'capabilities', 'missing', 'error_code', 'created', 'preserved',
                           '.m2t/templates/env.php.template'):
                self.assertIn(phrase, text)
        self.assertIn('explicit permission to create project files', self.skill)

    def test_readme_setup_prompt(self):
        setup, config = self.readme.split('## Project configuration\n', 1)
        setup = setup.split('## Getting started\n', 1)[1]
        blocks = re.findall(r'```(?:text|sh)\n(.*?)\n```', setup.split('### Run your first')[0], re.S)
        self.assertEqual(len(blocks), 4)
        for prompt in blocks[:2]:
            self.assertTrue(prompt.startswith('Follow https://github.com/rocker-code/m2t/blob/main/README.md'))
        for phrase in ('check whether', 'ask my permission', 'without updating'):
            self.assertIn(phrase, blocks[0])
        for phrase in ('latest approved stable', 'previous and final versions', 'blocked'):
            self.assertIn(phrase, blocks[1])
        self.assertEqual(blocks[2:], [f'curl -fsSL https://m2t.run/{mode}.sh | sh'
                                     for mode in ('install', 'update')])
        for text in (setup, self.skill):
            for phrase in ('manifest.json', 'm2t/active', 'skills/m2t-integration-tests/scripts/m2t',
                           'pipefail', 'fresh', 'm2t: install complete', 'm2t: update complete',
                           'revision', 'expected release', 'optional', 'before creating project files'):
                self.assertIn(phrase, text)
        for phrase in ('Install only if absent', 'with permission', 'verified download',
                       'docs/installation-global.md', 'Linux amd64', 'Compose v2',
                       'command -v m2t', 'm2t --help', '#project-configuration',
                       '$HOME/.composer/auth.json', 'magento_root', 'test count', 'private log'):
            self.assertIn(phrase, setup)
        unit = setup.index('m2t unit app/code/Vendor/Module/Test/Unit/')
        self.assertLess(setup.index('capabilities.unit.missing'), unit)
        self.assertLess(unit, setup.index('m2t test '))
        self.assertLess(config.index('explicit permission to create project files'),
                        config.index('m2t init --json'))
        for phrase in ('.m2t/config.json', '.m2t/templates/env.php.template',
                       'project-specific test key', 'capabilities.unit.missing',
                       '#run-your-first-unit-test', 'guidance'):
            self.assertIn(phrase, config)

    def test_selected_closeout(self):
        guide = self.skill.split('### Asynchronous delivery cleanup')[1].split('###')[0]
        for phrase in ('bounded summaries', 'confirmed delivery', 'nonempty', 'closeout subagent',
                       'without waiting', 'standalone', 'worker exit', 'preview refusals',
                       'retry the same selection', 'missing', 'unresolved', 'reason'):
            self.assertIn(phrase, guide)
        for mode in ('--dry-run', '--yes'):
            self.assertIn('m2t --worktree "$project" gc selected --remove-exec "$exec_id" '
                          f'--stop-search "$run_id" {mode} --json', guide)
        self.assertNotRegex(guide, r'\b(?:docker|git) (?:rm|stop|kill|worktree)|m2t (?:down|reset)')

    def test_external_distribution_and_private_diagnostics(self):
        for phrase in ('command -v m2t', '$HOME/.local/bin/m2t', 'https://m2t.run/install.sh',
                       'https://m2t.run/update.sh', 'Never update automatically', 'failed stage',
                       'Never ask for GitHub', 'Preserve exit 70', 'private log', 'new agent session'):
            self.assertIn(phrase, self.skill)
        for forbidden in ('docker login', 'gh auth', 'request operator registry access', 'm2t update'):
            self.assertNotIn(forbidden, self.skill)

    def test_graphql_migration(self):
        guide = (ROOT / 'docs/wiki/GraphQL.md').read_text()
        for text in (guide, self.skill):
            for phrase in ('capabilities.graphql.configured', 'tracked', 'synthetic',
                           'fixed test key', 'positive executable', 'M2T_GRAPHQL_ADAPTER',
                           'http://m2t.test:8080/', 'e2e up --adapter NAME'):
                self.assertIn(phrase, text)
            self.assertNotIn('graphql --adapter', text)
        self.assertIn('m2t graphql app/code/Vendor/Module/', self.readme)

    def test_e2e_handoff(self):
        for required in ('e2e up', 'e2e status', 'e2e seed', 'e2e reset', 'e2e down',
                         '--dry-run', '--yes', 'adapter.json', 'state:ready', 'result:ok',
                         'graphql_url', 'base_url', 'error_code', 'Never poll', 'withhold'):
            self.assertIn(required, self.e2e)
        self.assertIn('wiki/E2E', self.readme)

    def test_e2e_selection(self):
        for text in (self.e2e, self.guide):
            for phrase in ('.m2t/config.json', '{"version":1}', 'src/', '{"version":1,"magento_root":"."}',
                           '{"version":1,"magento_root":"shop/web"}', 'invalid_config', '78',
                           '`init`', 'PHPUnit', 'GraphQL', '--worktree', '.m2t/e2e/NAME/adapter.json'):
                self.assertIn(phrase, text)
        self.assertIn('top-level', self.e2e)
        self.assertIn('takes precedence over `src/`', self.e2e)
        self.assertIn('takes precedence over `src/`', self.guide)

    def test_e2e_adapter_paths(self):
        modes = set()
        for manifest in (ROOT / 'tests/fixtures/e2e').glob('*/adapter.json'):
            base = manifest.parent
            fixture = json.loads(manifest.read_text())
            modes.add(fixture['install']['mode'])
            scenario = fixture['scenarios']['catalog']
            self.assertTrue((base / scenario).is_file())
            for text in (self.e2e, self.guide):
                for phrase in (scenario, fixture['install']['mode']):
                    self.assertIn(phrase, text)
                if fixture['install']['mode'] == 'dump':
                    self.assertIn(fixture['install']['dump'], text)
                    for layout in ('src', '.', 'shop/web'):
                        template = Path(layout) / Path(fixture['install']['template']).relative_to('src')
                        self.assertIn(f'`{template}`', text)
        self.assertEqual(modes, {'fresh', 'dump'})

    def test_e2e_retirement(self):
        for text in (self.e2e, self.guide):
            for phrase in ('incompatible', 'invalid_config', 'unexpected', 'busy', 'ownership',
                           'guidance', 'error_code', '--sandbox-id suite-b --json',
                           'down --sandbox-id suite-a --dry-run --json',
                           'down --sandbox-id suite-a --yes --json'):
                self.assertIn(phrase, text)
        for phrase in ('withhold both URLs', 'preserve busy or ambiguous targets',
                       'Never use `reset` to switch applications', 'explicit authorization',
                       '`preview` can accompany an input error'):
            self.assertIn(phrase, self.e2e)
        for phrase in ('withhold both URLs', 'preserve busy or ambiguous targets', 'explicit authorization',
                       'Never use `reset` to switch applications', '`preview` can accompany an input error'):
            self.assertIn(phrase, self.guide)

    def test_prerequisites_and_access(self):
        for phrase in ('$HOME/.composer/auth.json', 'even on cache hits',
                        'Never search other checkouts', 'needs neither Composer authentication',
                        'Silence between bounded stage transitions',
                        '`--write`', '`--git`'):
            self.assertIn(phrase, self.skill)
        self.assertNotIn('export COMPOSER_AUTH', self.skill)
        for obsolete in ('Follow announced phases', 'Composer error printed above',
                         'inspect native output', 'compare native output',
                         'live progress uses', 'Codes 64–78 mean the tests did not run'):
            self.assertNotIn(obsolete, self.skill)

    def test_no_agent_docker_cleanup_on_linked_surfaces(self):
        for text in (self.skill, self.unit_sigkill):
            for forbidden in ('docker ps', 'docker rm', 'docker volume rm',
                              'docker volume prune'):
                self.assertNotIn(forbidden, text)
            self.assertIn('m2t doctor', text)
            self.assertIn('human/operator', text)
        self.assertIn('`/src`', self.daily_use)
        self.assertIn('https://github.com/rocker-code/m2t/wiki/Daily-use', self.readme)
        self.assertIn('state discard is authorized', self.skill)

    def test_bounded_results_and_public_diagnosis(self):
        for phrase in ('m2t runs show <id> --json', 'm2t status', 'JUnit',
                        'original logs and status', 'GraphQL', 'm2t hooks install',
                        'partial or unavailable', 'inspect the reported stage',
                        'not live preparation or test', 'Do not routinely open complete successful logs',
                        'private execution receipts, not `m2t.run` records',
                        'm2t runs verify <id>', 'opt-in log export',
                        'accessible absolute host log path'):
            self.assertIn(phrase, self.skill)
        self.assertNotIn('request `--verbose`', self.skill)

    def test_private_log_authorization(self):
        skill = ' '.join(self.skill.split())
        for phrase in ('summaries first', 'Never start `-f` or `--follow`',
                       'user explicitly asks you to follow', 'does not authorize follow',
                       'Agent after failure:', 'Operator in another terminal:',
                       'repeated reads', 'polling loops', 'streaming subprocesses',
                       'only for a concrete diagnostic need', 'Protect unredacted output'):
            self.assertIn(phrase, skill)
        for name in ('Commands.md', 'Agents.md'):
            guide = ' '.join((ROOT / 'docs/wiki' / name).read_text().split())
            for phrase in ('summaries first', 'user explicitly asks you to follow',
                           'repeated reads', 'polling', 'streaming subprocesses',
                           'Agent after failure', 'Operator in another terminal',
                           'concrete diagnostic need', 'complete successful logs'):
                self.assertIn(phrase, guide)
            for text in (guide, skill):
                for example in ('`tail -f`', 'm2t logs -f', 'm2t logs <id> --tail 30'):
                    self.assertIn(example, text)

    def test_waiting_diagnosis_and_terminal_verification(self):
        agents = (ROOT / 'docs/wiki/Agents.md').read_text()
        history = (ROOT / 'docs/wiki/Run-history.md').read_text()
        for text, heading, next_heading, phrases in (
            (self.skill, '## Wait for a known execution', '## Initialize a test project',
             ('next expected event', 'native completion notification', 'resume the same wait',
              'one supported bounded wait', 'leave the result unresolved', 'sleep loops',
              'point-in-time check', 'original exit code', 'm2t runs verify <id>',
              'receipts, not `m2t.run` records')),
            (agents, '## Wait for a known execution', '## Asynchronous delivery cleanup',
             ('next expected event', 'same wait for the same ID', 'one supported bounded wait',
              'sleep loops', 'point-in-time check for the same ID', 'original exit code',
              'applicable evidence integrity')),
            (history, 'To [wait for a known execution]', '```sh',
             ('Point-in-time diagnosis', 'm2t runs show <id> --json', 'Terminal verification',
              'same ID', 'm2t runs verify <id>', 'matching private receipt')),
        ):
            passage = ' '.join(text.split(heading, 1)[1].split(next_heading, 1)[0].split())
            for phrase in phrases:
                with self.subTest(surface=heading, phrase=phrase):
                    self.assertIn(phrase, passage)
        cold_start = self.skill.split('- The first run may pull/build', 1)[1].split('\n-', 1)[0]
        self.assertIn('(#wait-for-a-known-execution)', cold_start)
        self.assertNotIn('m2t runs show', cold_start)

    def test_batch_history_is_distinct_from_standalone_run_evidence(self):
        history = (ROOT / 'docs/wiki/Run-history.md').read_text()
        for text, run_heading, batch_heading in (
            (self.skill, '**Standalone integration or GraphQL', '**Integration batch'),
            (history, '**Standalone integration or GraphQL', '**Integration batch'),
        ):
            with self.subTest(section=batch_heading):
                run = text.split(run_heading, 1)[1].split('\n- ', 1)[0]
                batch = ' '.join(text.split(batch_heading, 1)[1].split('\n- ', 1)[0].split())
                self.assertIn('m2t runs verify <id>', run)
                for phrase in ('m2t batches show <id> --json', '`batch_id`', '`terminal: true`',
                               '`state: "passed"`', '`exit_code: 0`'):
                    self.assertIn(phrase, batch)
                self.assertNotIn('m2t runs', batch)


if __name__ == '__main__':
    unittest.main()
