"""Fail-closed inspection of owned search backing."""

import sys
from pathlib import Path
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'skills/m2t-integration-tests/scripts/lib'))
import search_ownership as ownership

CID = 'a' * 64
IMAGE = 'sha256:' + 'b' * 64
PROJECT = 'm2t-v2-owned'
EXPECTED = {
    'name': PROJECT, 'digest': 'd' * 64,
    'identity': {'worktree': '/disposable/checkout', 'scope': 'graphql', 'job': 'selected'},
}


class SearchOwnershipTest(unittest.TestCase):
    def test_e2e_publisher_is_local_to_its_scope_and_job(self):
        expected = dict(EXPECTED, identity=dict(EXPECTED['identity'], scope='e2e'))
        labels = ownership.labels_for(expected)
        self.assertEqual(labels['m2t.scope'], 'e2e')
        self.assertEqual(labels['m2t.sandbox-id'], 'selected')
        self.assertIn('relay', ownership.SERVICES['e2e'])
        with self.assertRaises(ValueError):
            ownership.verify_labels(ownership.labels_for(EXPECTED), labels)

    def setUp(self):
        self.labels = ownership.labels_for(EXPECTED)
        self.name = PROJECT + '_search'
        self.source = '/docker/volumes/' + self.name + '/_data'
        self.volume = {
            'Name': self.name, 'Mountpoint': self.source, 'Driver': 'local', 'Scope': 'local',
            'Options': {}, 'CreatedAt': 'timestamp',
            'Labels': {**self.labels, 'com.docker.compose.volume': 'search', 'm2t.search.storage': 'minimum-v1'},
        }
        self.mount = {'Type': 'volume', 'Destination': ownership.DATA, 'RW': True,
                      'Driver': 'local', 'Name': self.name, 'Source': self.source}

    def observation(self, mount=None):
        return ownership.volume_backing(
            EXPECTED, self.labels, CID, [mount or self.mount])

    def test_managed_backing_requires_exclusive_reference(self):
        with mock.patch.object(ownership, 'inspect', return_value=self.volume), \
                mock.patch.object(ownership, 'docker', return_value=CID) as refs:
            self.assertEqual(self.observation(), self.volume)
            refs.return_value = CID + '\n' + 'e' * 64
            with self.assertRaisesRegex(ValueError, 'not exclusively referenced'):
                self.observation()

    def test_bind_and_labeled_foreign_volumes_are_not_adopted(self):
        with mock.patch.object(ownership, 'inspect', return_value=self.volume), \
                mock.patch.object(ownership, 'docker', return_value=CID):
            with self.assertRaisesRegex(ValueError, 'not on compatible dedicated backing'):
                self.observation(dict(self.mount, Type='bind'))
            self.volume['Labels']['m2t.sandbox-id'] = 'neighbor'
            with self.assertRaisesRegex(ValueError, 'conflicting ownership labels'):
                self.observation()

    def test_existing_network_without_search_checks_exact_peers_and_config(self):
        network_id = '9' * 64
        name = PROJECT + '_default'
        network = {
            'Id': network_id, 'Name': name, 'Internal': True, 'Scope': 'local', 'Driver': 'bridge',
            'Labels': {**self.labels, 'com.docker.compose.network': 'default'},
            'Containers': {CID: {'EndpointID': 'endpoint'}}
        }
        runner = {
            'Id': CID, 'Name': f'/{PROJECT}-runner-1',
            'Config': {'Labels': {**self.labels, 'com.docker.compose.service': 'runner'}},
            'NetworkSettings': {'Networks': {name: {'NetworkID': network_id, 'EndpointID': 'endpoint'}}}
        }
        with mock.patch.object(ownership, 'docker', return_value=network_id + ' ' + name) as listing, \
             mock.patch.object(ownership, 'inspect', side_effect=lambda kind, _: network if kind == 'network' else runner):
            self.assertEqual(ownership.private_network(EXPECTED)['Id'], network_id)
            network['Internal'] = False
            with self.assertRaisesRegex(ValueError, 'network identity or driver'):
                ownership.private_network(EXPECTED)
            network['Internal'] = True
            runner['Config']['Labels']['m2t.sandbox-id'] = 'other'
            with self.assertRaisesRegex(ValueError, 'conflicting ownership labels'):
                ownership.private_network(EXPECTED)
            listing.return_value = (network_id + ' ' + name + '\n') * 2
            with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
                ownership.private_network(EXPECTED)

    def test_same_tag_and_labels_cannot_mask_different_actual_image(self):
        reference = 'm2t-opensearch:recipe'
        container = {
            'Id': CID, 'Name': f'/{PROJECT}-search-1', 'Image': 'sha256:' + 'e' * 64,
            'Config': {'Labels': {**self.labels, 'com.docker.compose.service': 'search'}, 'Image': reference},
            'State': {'Running': False, 'Status': 'exited'},
        }
        with mock.patch.object(ownership, 'candidates', return_value=CID), \
                mock.patch.object(ownership, 'inspect', return_value=container):
            with self.assertRaisesRegex(ValueError, 'legacy or differs'):
                ownership.observe(EXPECTED, {'reference': reference, 'image_id': IMAGE}, {})

    def test_missing_endpoint_requires_same_exited_integration_service_and_network(self):
        expected = dict(EXPECTED, identity=dict(EXPECTED['identity'], scope='integration'))
        network = {'Id': '8' * 64, 'Containers': {}}
        name = PROJECT + '_default'
        endpoint = {'NetworkID': '', 'EndpointID': ''}
        container = {'Id': CID, 'State': {'Status': 'exited', 'Running': False},
                     'HostConfig': {'NetworkMode': name}, 'NetworkSettings': {'Networks': {name: endpoint}}}
        original = {'container_id': CID, 'network_id': network['Id']}
        with mock.patch.object(ownership, 'private_network', return_value=network):
            self.assertEqual(ownership.verify_network(expected, container, original=original), network['Id'])
            for owner, proof in ((EXPECTED, original), (expected, None), (expected, dict(original, network_id='x')),
                                 (expected, dict(original, container_id='x'))):
                with self.assertRaises(ValueError):
                    ownership.verify_network(owner, container, original=proof)
            endpoint['NetworkID'] = 'different'
            with self.assertRaises(ValueError):
                ownership.verify_network(expected, container, original=original)
            endpoint['NetworkID'] = network['Id']
            container['State'] = {'Status': 'running', 'Running': True}
            with self.assertRaises(ValueError):
                ownership.verify_network(expected, container, original=original)

    def test_same_name_recreated_backing_blocks_resume(self):
        expected = dict(EXPECTED, identity=dict(EXPECTED['identity'], scope='integration'))
        desired = {'reference': 'local:minimum', 'image_id': IMAGE, 'heap': '128m'}
        original = {'container_id': CID, 'network_id': '8' * 64,
                    'backing_identity': ownership.digest(self.volume)}
        container = {
            'Id': CID, 'Name': f'/{PROJECT}-search-1', 'Image': IMAGE, 'Mounts': [self.mount],
            'Config': {'Labels': {**ownership.labels_for(expected), 'com.docker.compose.service': 'search'},
                       'Image': desired['reference'], 'Env': ['OPENSEARCH_JAVA_OPTS=' + ownership.jvm_options('128m')]},
            'State': {'Status': 'exited', 'Running': False}, 'HostConfig': {'NanoCpus': 2_000_000_000},
        }
        with mock.patch.object(ownership, 'candidates', return_value=CID), \
                mock.patch.object(ownership, 'inspect', return_value=container), \
                mock.patch.object(ownership, 'verify_network', return_value=original['network_id']), \
                mock.patch.object(ownership, 'volume_backing', return_value=self.volume):
            ownership.observe(expected, desired, {'Config': {}}, original=original)
            self.volume['CreatedAt'] = 'later'
            with self.assertRaisesRegex(ValueError, 'identity changed'):
                ownership.observe(expected, desired, {'Config': {}}, original=original)


if __name__ == '__main__':
    unittest.main()
