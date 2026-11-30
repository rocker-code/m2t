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
        self.before = {'reference': 'legacy:3', 'image_id': 'sha256:' + '4' * 64,
                       'container_id': '5' * 64, 'resources': {}, 'backing': None, 'mounts': []}
        self.plan = {'expected': EXPECTED, 'before': self.before, 'desired': WANTED,
                     'transition': '6' * 32, 'action': 'replace'}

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
