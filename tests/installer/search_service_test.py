"""Admission and post-start proof on one selected search environment."""

import sys
from pathlib import Path
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'skills/m2t-integration-tests/scripts/lib'))
import search_service as search

EXPECTED = {'name': 'm2t-v2-selected', 'digest': 'd' * 64}
IMAGE = {'Id': 'sha256:' + 'a' * 64}
DESIRED = {'reference': 'm2t-opensearch:recipe', 'image_id': IMAGE['Id'], 'heap': '128m', 'cpus': 2}
CURRENT = {'container_id': 'b' * 64, 'network_id': 'c' * 64, 'backing': {'Name': 'm2t-v2-selected_search'}}


class SearchServiceTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name)
        (self.project / 'ownership.json').touch()
        for name, kwargs in (
            ('resolve', {'return_value': DESIRED}),
            ('inspect_image', {'return_value': IMAGE}),
            ('observe', {'return_value': None}),
            ('application', {'return_value': []}),
            ('docker', {'return_value': ''}),
        ):
            patch = mock.patch.object(search, name, **kwargs)
            setattr(self, name, patch.start())
            self.addCleanup(patch.stop)

    def prepare(self):
        return search.prepare(EXPECTED, self.project, ROOT, ROOT)

    def test_new_selection_can_start_and_attest_when_it_becomes_ready(self):
        plan = self.prepare()
        self.assertIsNone(search.check(EXPECTED, plan))
        self.observe.return_value = CURRENT
        self.assertEqual(search.check(EXPECTED, plan, ready=True)['container_id'], CURRENT['container_id'])
        self.observe.assert_called_with(EXPECTED, DESIRED, IMAGE, ready=True)
        # Same invocation can retry bounded AMQP readiness after search started.
        self.assertEqual(search.check(EXPECTED, plan)['network_id'], CURRENT['network_id'])

    def test_missing_search_does_not_authorize_adopting_remaining_state(self):
        self.docker.return_value = EXPECTED['name'] + '_search'
        with self.assertRaisesRegex(ValueError, 'backing without a compatible search'):
            self.prepare()
        self.docker.return_value = ''
        for name in ('database.json', 'search-transition.json', 'search-bootstrap.json'):
            with self.subTest(name=name):
                record = self.project / name
                record.symlink_to('missing')
                with self.assertRaisesRegex(ValueError, 'record without a compatible search'):
                    self.prepare()
                record.unlink()

    def test_compatible_search_requires_original_identity_before_start_and_after_ready(self):
        self.observe.return_value = CURRENT
        plan = self.prepare()
        self.observe.return_value = {**CURRENT, 'network_id': 'e' * 64}
        with self.assertRaisesRegex(ValueError, 'container, backing or network changed'):
            search.check(EXPECTED, plan)
        self.observe.return_value = None
        with self.assertRaisesRegex(ValueError, 'container, backing or network changed'):
            search.check(EXPECTED, plan)

    def test_local_image_reference_cannot_move_after_admission(self):
        plan = self.prepare()
        self.inspect_image.return_value = {'Id': 'sha256:' + 'e' * 64}
        with self.assertRaisesRegex(ValueError, 'image changed'):
            search.check(EXPECTED, plan)

    def test_active_or_foreign_application_does_not_pass_fresh_guard(self):
        self.application.side_effect = BlockingIOError('active')
        with self.assertRaises(BlockingIOError):
            self.prepare()
        self.application.side_effect = ValueError('foreign')
        with self.assertRaisesRegex(ValueError, 'foreign'):
            self.prepare()


if __name__ == '__main__':
    unittest.main()
