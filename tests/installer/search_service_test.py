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
                search.bootstrap(plan, Path('/state'), self.journal, admit=True)
            self.assertFalse(self.journal.exists())
            docker.assert_not_called()
        with mock.patch.object(search, 'empty_schema_identity', return_value='owned-empty') as proof, \
             mock.patch.object(search, 'docker', return_value=EXPECTED['name'] + '_state') as docker:
            with self.assertRaisesRegex(ValueError, 'previous application backing'):
                search.bootstrap(plan, Path('/state'), self.journal, admit=True)
            self.assertFalse(self.journal.exists())
            docker.return_value = ''
            search.bootstrap(plan, Path('/state'), self.journal, admit=True)
            search.bootstrap(plan, Path('/state'), self.journal, admit=False)
            proof.return_value = 'different-empty'
            with self.assertRaisesRegex(ValueError, 'no longer matches'):
                search.bootstrap(plan, Path('/state'), self.journal, admit=False)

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
