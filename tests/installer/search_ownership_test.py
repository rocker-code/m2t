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
