"""Fail-closed inspection of owned search backing and moving legacy tags."""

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
GENERATION = 'c' * 32
PROJECT = 'm2t-v2-owned'
EXPECTED = {
    'name': PROJECT, 'digest': 'd' * 64,
    'identity': {'worktree': '/disposable/checkout', 'scope': 'graphql', 'job': 'selected'},
}


class SearchOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.labels = ownership.labels_for(EXPECTED)
        self.name = PROJECT + '_search'
        self.source = '/docker/volumes/' + self.name + '/_data'
        self.volume = {
            'Name': self.name, 'Mountpoint': self.source, 'Driver': 'local', 'Scope': 'local',
            'Options': {}, 'CreatedAt': 'timestamp',
            'Labels': {**self.labels, 'com.docker.compose.volume': 'search', ownership.GENERATION_LABEL: GENERATION},
        }
        self.mount = {'Type': 'volume', 'Destination': ownership.DATA, 'RW': True,
                      'Driver': 'local', 'Name': self.name, 'Source': self.source}
        self.image = {'Id': IMAGE, 'Config': {'Volumes': None}}

    def observation(self, mount=None):
        return ownership.volume_backing(
            EXPECTED, self.labels, CID, [mount or self.mount], GENERATION, self.image)

    def test_managed_backing_requires_exclusive_reference(self):
        with mock.patch.object(ownership, 'inspect', return_value=self.volume), \
                mock.patch.object(ownership, 'docker', return_value=CID) as refs:
            self.assertEqual(self.observation()['generation'], GENERATION)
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

    def test_same_literal_tag_with_moved_content_cannot_adopt(self):
        existing = {
            'reference': 'opensearchproject/opensearch:3', 'policy': None, 'image_id': IMAGE,
            'heap': '512m', 'jvm_options': '-Xms512m -Xmx512m',
            'resources': {}, 'manifest_identity': [],
        }
        with mock.patch.object(ownership, 'inspect_image', return_value=self.image) as inspect:
            self.assertEqual(ownership.legacy_request(existing)['reference'], existing['reference'])
            inspect.assert_called_once_with(existing['reference'])
            inspect.return_value = {'Id': 'sha256:' + 'e' * 64}
            with self.assertRaisesRegex(ValueError, 'no longer identifies'):
                ownership.legacy_request(existing)


if __name__ == '__main__':
    unittest.main()
