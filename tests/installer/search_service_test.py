"""Scoped Compose plans and failure ordering without a Magento application."""
from pathlib import Path
import sys
import tempfile
from unittest import TestCase, mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'skills/m2t-integration-tests/scripts/lib'))
import search_service as search

EXPECTED = {'name': 'm2t-v2-sample', 'digest': 'a' * 64,
            'identity': {'worktree': '/one/$checkout', 'scope': 'graphql', 'job': 'slice'}}
WANTED = {'profile': 'minimum', 'reference': 'local-search:verified', 'image_id': 'sha256:' + '1' * 64,
          'heap': '128m', 'cpus': 2, 'identity': '2' * 64, 'generation': '3' * 32,
          'jvm_options': '-Xms128m -Xmx128m -XX:ActiveProcessorCount=2'}


class SearchServiceTest(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.journal = Path(self.tmp.name) / 'transition.json'
        backing = mock.patch.object(search, 'graphql_state_backing', return_value='same-state')
        self.state_backing = backing.start()
        self.addCleanup(backing.stop)
        self.before = {'network_id': '8' * 64, 'reference': 'legacy:3', 'image_id': 'sha256:' + '4' * 64,
                       'container_id': '5' * 64, 'resources': {}, 'backing': None, 'mounts': []}
        self.plan = {'expected': EXPECTED, 'before': self.before, 'desired': WANTED,
                     'transition': '6' * 32, 'action': 'replace', 'network_id': '8' * 64}

    def test_overlay_changes_only_selected_search_and_has_no_network_exposure(self):
        config = search.overlay(self.plan)
        self.assertEqual(set(config['services']), {'search'})
        service = config['services']['search']
        self.assertNotIn('ports', service)
        self.assertNotIn('networks', service)
        self.assertEqual(service['pull_policy'], 'never')
        self.assertEqual(service['cpus'], 2)
        self.assertEqual(service['labels']['m2t.worktree'], '/one/$$checkout')
        self.assertEqual(service['labels']['m2t.sandbox-id'], 'slice')
        self.assertEqual(config['volumes']['search']['labels']['m2t.search.generation'], WANTED['generation'])

    def test_no_mutation_without_journal_then_exact_container_is_removed(self):
        calls = []
        with mock.patch.object(search, 'observe', return_value=self.before), \
             mock.patch.object(search, 'named_backing', return_value=None), \
             mock.patch.object(search, 'inspect_image', return_value={'Id': WANTED['image_id']}), \
             mock.patch.object(search, 'docker', side_effect=lambda *args, **kw: calls.append(args)):
            search.replace(self.plan, self.journal, mutate=False)
            self.assertEqual(calls, [])
            self.assertEqual(search.load_transition(self.journal, EXPECTED)['phase'], 'reserved')
            search.replace(self.plan, self.journal, mutate=True)
        self.assertEqual(calls, [('stop', '--time', '30', self.before['container_id']),
                                 ('rm', self.before['container_id'])])
        receipt = search.load_transition(self.journal, EXPECTED)
        self.assertEqual(receipt['original'], self.before)
        self.assertEqual(receipt['phase'], 'replacing')

    def test_foreign_reference_prevents_recording_or_removing(self):
        with mock.patch.object(search, 'observe', return_value=self.before), \
             mock.patch.object(search, 'named_backing', return_value={'Name': 'sample'}), \
             mock.patch.object(search, 'inspect_image', return_value={'Id': WANTED['image_id']}), \
             mock.patch.object(search, 'docker', return_value='foreign-still-attached') as docker:
            with self.assertRaisesRegex(ValueError, 'still referenced'):
                search.replace(self.plan, self.journal, mutate=True)
            self.assertEqual(docker.call_count, 1)
            self.assertFalse(self.journal.exists())

    def test_legacy_reuse_attests_exact_mount_and_container_id(self):
        self.plan['action'] = 'keep'
        with mock.patch.object(search, 'observe', return_value=self.before) as observe:
            self.assertEqual(search.attest(self.plan), self.before)
            observe.return_value = {**self.before, 'container_id': 'different'}
            with self.assertRaisesRegex(ValueError, 'changed during reuse'):
                search.attest(self.plan)

    def test_missing_search_requires_owned_empty_database_without_stale_backing(self):
        plan = {**self.plan, 'before': None, 'action': 'new'}
        with mock.patch.object(search, 'empty_schema_identity', side_effect=ValueError('installed database')), \
             mock.patch.object(search, 'docker') as docker:
            with self.assertRaisesRegex(ValueError, 'installed database'):
                search.bootstrap(plan, Path('/state'), self.journal, None, admit=True)
            self.assertFalse(self.journal.exists())
            docker.assert_not_called()
        with mock.patch.object(search, 'empty_schema_identity', return_value='owned-empty') as proof, \
             mock.patch.object(search, 'docker', return_value=EXPECTED['name'] + '_state') as docker, \
             mock.patch.object(search, 'named_backing', return_value=None):
            with self.assertRaisesRegex(ValueError, 'previous application backing'):
                search.bootstrap(plan, Path('/state'), self.journal, None, admit=True)
            self.assertFalse(self.journal.exists())
            docker.return_value = ''
            search.bootstrap(plan, Path('/state'), self.journal, None, admit=True)
            search.bootstrap(plan, Path('/state'), self.journal, None, admit=False)
            proof.return_value = 'different-empty'
            with self.assertRaisesRegex(ValueError, 'no longer matches'):
                search.bootstrap(plan, Path('/state'), self.journal, None, admit=False)

    def test_original_state_reservation_can_cancel_but_not_after_mutation_intent(self):
        with mock.patch.object(search, 'observe', return_value=self.before), \
             mock.patch.object(search, 'named_backing', return_value=None), \
             mock.patch.object(search, 'inspect_image', return_value={'Id': WANTED['image_id']}), \
             mock.patch.object(search, 'docker') as docker:
            search.replace(self.plan, self.journal, mutate=False)
            cancel = {**self.plan, 'action': 'cancel'}
            self.state_backing.return_value = 'different-state'
            with self.assertRaisesRegex(ValueError, 'possible effects'):
                search.cancel(cancel, self.journal)
            self.assertTrue(self.journal.exists())
            self.state_backing.return_value = 'same-state'
            self.assertEqual(search.cancel(cancel, self.journal)['action'], 'keep')
            self.assertFalse(self.journal.exists())
            docker.assert_not_called()
            search.replace(self.plan, self.journal, mutate=False)
            pending = search.load_transition(self.journal, EXPECTED)
            search.atomic_json(self.journal, {**pending, 'phase': 'removing'})
            search.replace(self.plan, self.journal, mutate=False)
            self.assertEqual(search.load_transition(self.journal, EXPECTED)['phase'], 'removing')
            with self.assertRaisesRegex(ValueError, 'possible effects'):
                search.cancel(cancel, self.journal)
            self.assertTrue(self.journal.exists())

    def test_missing_container_still_checks_network_before_resolving_images(self):
        with mock.patch.object(search, 'observe', return_value=None), \
             mock.patch.object(search, 'private_network', side_effect=ValueError('foreign peer')), \
             mock.patch.object(search, 'resolve') as resolve:
            with self.assertRaisesRegex(ValueError, 'foreign peer'):
                search.select(EXPECTED, Path('/fixture'), None)
            resolve.assert_not_called()


class BootstrapRedirectTest(TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.receipt = Path(scratch.name) / 'search-bootstrap.json'
        self.state = Path(scratch.name)
        self.old = search.new_generation(EXPECTED, WANTED['identity'])
        self.full = {**WANTED, 'identity': 'b' * 64}
        self.full['generation'] = search.new_generation(EXPECTED, self.full['identity'])
        self.plan = {'expected': EXPECTED, 'before': None, 'desired': self.full, 'action': 'new'}
        self.saved = {'version': 1, 'environment': EXPECTED['digest'],
                      'database': 'owned-empty', 'generation': self.old}
        search.atomic_json(self.receipt, self.saved)
        self.proof = self.patch('empty_schema_identity', return_value='owned-empty')
        self.observe = self.patch('observe', return_value=None)
        self.patch('named_backing', side_effect=self.named_volume)
        self.docker = self.patch('docker', side_effect=self.docker_action)
        self.container = None
        self.volume = None
        self.attached = ''
        self.fail_remove_volume = False

    def patch(self, name, **kwargs):
        patch = mock.patch.object(search, name, **kwargs)
        self.addCleanup(patch.stop)
        return patch.start()

    def named_volume(self, expected, allowed):
        self.assertEqual(expected, EXPECTED)
        if self.volume and self.volume['Labels'][search.GENERATION_LABEL] not in allowed:
            raise ValueError('foreign managed search volume')
        return self.volume

    def docker_action(self, *args, **kwargs):
        if args[0] == 'ps':
            return self.attached
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED), self.saved)
        if args[0] == 'stop':
            self.assertEqual(args[-1], self.container['container_id'])
        elif args[0] == 'rm':
            self.assertEqual(args[-1], self.container['container_id'])
            self.container = self.observe.return_value = None
            self.attached = ''
        elif args[:2] == ('volume', 'rm'):
            self.assertEqual(args[-1], self.volume['Name'])
            if self.fail_remove_volume:
                raise RuntimeError('interrupted before volume removal')
            self.volume = None
        else:
            self.fail(f'Unexpected Docker mutation: {args}')

    def partial(self, *, container):
        self.volume = {'Name': EXPECTED['name'] + '_search', 'CreatedAt': 'original',
                       'Labels': {search.GENERATION_LABEL: self.old}}
        if container:
            self.container = {**WANTED, 'container_id': 'a' * 64, 'runtime': WANTED['identity'],
                              'backing': {'name': self.volume['Name'], 'generation': self.old}}
            self.attached = self.container['container_id']
            self.observe.return_value = self.container

    def plan_redirect(self):
        self.plan['before'] = self.container
        search.bootstrap(self.plan, self.state, self.receipt, self.container, admit=True)
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED), self.saved)

    def start_redirect(self):
        search.bootstrap(self.plan, self.state, self.receipt, self.container, start=True)

    def test_profile_selection_stays_bootstrap_with_a_partial_container(self):
        settings = {**self.full, 'manifest_identity': []}
        with mock.patch.object(search, 'resolve', return_value=settings), \
             mock.patch.object(search, 'private_network', return_value=None):
            absent = search.select(EXPECTED, Path('/fixture'), None, bootstrapping=True)
            self.partial(container=True)
            self.container.update(network_id='8' * 64, policy='1')
            present = search.select(EXPECTED, Path('/fixture'), None, bootstrapping=True)
        self.assertEqual(absent['desired'], present['desired'])
        self.assertEqual(present['action'], 'new')
        self.assertIsNone(present['transition'])

    def test_redirect_before_any_resources_and_retry_without_mutation(self):
        self.plan_redirect()
        self.start_redirect()
        self.start_redirect()
        self.docker.assert_not_called()
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED)['generation'], self.full['generation'])

    def test_owned_partial_container_removed_and_interrupted_volume_removal_retries(self):
        self.partial(container=True)
        self.plan_redirect()
        self.fail_remove_volume = True
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            self.start_redirect()
        self.assertIsNone(self.container)
        self.assertIsNotNone(self.volume)
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED), self.saved)
        self.fail_remove_volume = False
        self.plan_redirect()
        self.start_redirect()
        self.assertIsNone(self.volume)
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED)['generation'], self.full['generation'])

    def test_redirect_refuses_db_drift_or_replaced_or_referenced_backing(self):
        self.partial(container=False)
        self.plan_redirect()
        self.proof.side_effect = ValueError('installed database')
        with self.assertRaisesRegex(ValueError, 'installed database'):
            self.start_redirect()
        self.proof.side_effect = None
        self.volume = {**self.volume, 'CreatedAt': 'replacement'}
        with self.assertRaisesRegex(ValueError, 'changed after redirect planning'):
            self.start_redirect()
        self.attached = 'foreign'
        with self.assertRaisesRegex(ValueError, 'externally referenced'):
            self.plan_redirect()
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED), self.saved)
        self.assertTrue(all(call.args[0] == 'ps' for call in self.docker.call_args_list))

    def test_interruption_after_removal_keeps_receipt_and_can_retry_with_no_backing(self):
        self.partial(container=False)
        self.plan_redirect()
        with mock.patch.object(search, 'atomic_json', side_effect=OSError('interrupted before receipt')):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                self.start_redirect()
        self.assertIsNone(self.volume)
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED), self.saved)
        self.plan_redirect()
        self.start_redirect()
        self.assertEqual(search.load_bootstrap(self.receipt, EXPECTED)['generation'], self.full['generation'])
