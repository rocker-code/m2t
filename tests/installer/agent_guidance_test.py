"""Check the linked agent-facing surfaces without pretending to run an agent."""
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AgentGuidanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = (ROOT / 'skills/m2t-integration-tests/SKILL.md').read_text()
        cls.e2e = cls.skill.split('## E2E Magento API')[1].split('## Running tests')[0]
        cls.guide = (ROOT / 'docs/wiki/E2E.md').read_text()
        cls.readme = (ROOT / 'README.md').read_text()
        cls.daily_use = (ROOT / 'docs/wiki/Uso-diario.md').read_text()
        cls.unit_sigkill = cls.daily_use.split('Na saída normal ou Ctrl-C', 1)[1].split(
            'Cache compartilhado de vendor', 1)[0]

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
        self.assertIn('tem precedência sobre `src/`', self.guide)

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
        for phrase in ('retenha as duas URLs', 'propriedade incerta', 'autorização explícita',
                       'Nunca use `reset` para mudar de aplicação', '`preview` pode acompanhar um erro'):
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
            self.assertIn('human/operator' if text == self.skill else 'operador humano', text)
        self.assertIn('`/src`', self.daily_use)
        self.assertIn('https://github.com/rocker-code/m2t/wiki/Uso-diario', self.readme)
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
        for name in ('Comandos.md', 'Agentes.md'):
            guide = ' '.join((ROOT / 'docs/wiki' / name).read_text().split())
            for phrase in ('primeiro o resumo', 'pedido explícito do usuário para o agente',
                           'leituras repetidas', 'polling', 'subprocessos de streaming',
                           'Diagnóstico pelo agente após falha', 'Operador em outro terminal',
                           'necessidade concreta de diagnóstico', 'completos após sucesso'):
                self.assertIn(phrase, guide)
            for text in (guide, skill):
                for example in ('`tail -f`', 'm2t logs -f', 'm2t logs <id> --tail 30'):
                    self.assertIn(example, text)

    def test_waiting_diagnosis_and_terminal_verification(self):
        agents = (ROOT / 'docs/wiki/Agentes.md').read_text()
        history = (ROOT / 'docs/wiki/Historico-de-execucoes.md').read_text()
        for text, heading, next_heading, phrases in (
            (self.skill, '## Wait for a known execution', '## Initialize a test project',
             ('next expected event', 'native completion notification', 'resume the same wait',
              'one supported bounded wait', 'leave the result unresolved', 'sleep loops',
              'point-in-time check', 'original exit code', 'm2t runs verify <id>',
              'receipts, not `m2t.run` records')),
            (agents, '## Espera e retomada de uma execução', '## Encerramento assíncrono',
             ('próximo evento esperado', 'mesma espera com o mesmo ID', 'uma única espera limitada',
              'ciclos de `sleep`', 'consulta pontual pelo mesmo ID', 'código de saída original',
              'integridade aplicável')),
            (history, 'Para [aguardar uma execução conhecida]', '```sh',
             ('Diagnóstico pontual', 'm2t runs show <id> --json', 'Verificação terminal',
              'mesmo ID', 'm2t runs verify <id>', 'recibo privado correspondente')),
        ):
            passage = ' '.join(text.split(heading, 1)[1].split(next_heading, 1)[0].split())
            for phrase in phrases:
                with self.subTest(surface=heading, phrase=phrase):
                    self.assertIn(phrase, passage)
        cold_start = self.skill.split('- The first run may pull/build', 1)[1].split('\n-', 1)[0]
        self.assertIn('(#wait-for-a-known-execution)', cold_start)
        self.assertNotIn('m2t runs show', cold_start)

    def test_batch_history_is_distinct_from_standalone_run_evidence(self):
        history = (ROOT / 'docs/wiki/Historico-de-execucoes.md').read_text()
        for text, run_heading, batch_heading in (
            (self.skill, '**Standalone integration or GraphQL', '**Integration batch'),
            (history, '**Integração individual ou GraphQL', '**Lote de integração'),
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
