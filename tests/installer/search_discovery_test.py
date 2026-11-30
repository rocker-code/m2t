"""Search selection and package discovery without a remote registry write."""

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / 'skills/m2t-integration-tests'
spec = importlib.util.spec_from_file_location('search_runtime', SKILL / 'scripts/lib/search_runtime.py')
search = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(search)
PINNED = search.MINIMUM + '@sha256:' + 'a' * 64
IMAGE_ID = 'sha256:' + 'b' * 64


class SearchDiscoveryTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.version_dir = Path(scratch.name)
        self.skill = self.version_dir / 'skills/m2t-integration-tests'
        shutil.copytree(SKILL / 'search', self.skill / 'search')
        self.version, self.tree, self.checksum = search.recipe_inputs(self.skill / 'search')
        self.image = {
            'Os': 'linux', 'Architecture': 'amd64', 'Id': IMAGE_ID, 'RepoDigests': [PINNED],
            'Config': {'Labels': {
                'org.opencontainers.image.source': search.SOURCE,
                'org.opencontainers.image.version': self.version,
                'm2t.kind': 'opensearch-minimum',
                'm2t.opensearch.upstream.sha512': self.checksum,
                'm2t.search.recipe-tree': self.tree,
            }},
        }

    def test_profile_precedence(self):
        cases = (
            ({}, 'linux/amd64', 'minimum', '128m', 2),
            ({'M2T_SEARCH_PROFILE': 'auto'}, 'linux/x86_64', 'minimum', '128m', 2),
            ({'M2T_SEARCH_PROFILE': 'full'}, 'linux/amd64', 'full', '256m', 2),
            ({'M2T_SEARCH_PROFILE': 'full', 'M2T_SEARCH_HEAP': '1G'}, 'linux/amd64', 'full', '1G', 2),
            ({'M2T_SEARCH_PROFILE': 'auto'}, 'linux/arm64', 'stock', '512m', None),
            ({'M2T_SEARCH_PROFILE': 'full'}, 'linux/unknown', 'stock', '512m', None),
            ({'M2T_SEARCH_PROFILE': '', 'M2T_SEARCH_HEAP': '', 'M2T_SEARCH_IMAGE': ''},
             'linux/amd64', 'minimum', '128m', 2),
            ({'M2T_SEARCH_PROFILE': 'ignored', 'M2T_SEARCH_IMAGE': 'custom:latest'},
             None, 'custom', '512m', None),
        )
        for environment, platform, profile, heap, cpus in cases:
            with self.subTest(environment=environment, platform=platform):
                settings = search.request(environment, platform)
                self.assertEqual((settings['profile'], settings['heap'], settings['cpus']), (profile, heap, cpus))

    def test_legacy_heap_override_does_not_change_other_settings(self):
        legacy = {'jvm_options': '-XX:+Foo -Xms512m -Xmx512m', 'heap': '512m',
                  'cpus': None, 'reference': search.STOCK, 'image_id': IMAGE_ID}
        with mock.patch.object(search, 'docker') as docker:
            unchanged = search.resolve(self.skill, legacy=legacy, environment={})
            overridden = search.resolve(self.skill, legacy=legacy, environment={'M2T_SEARCH_HEAP': '142m'})
            docker.assert_not_called()
        self.assertEqual(unchanged, {**legacy, 'profile': 'legacy'})
        self.assertEqual(overridden, {**legacy, 'profile': 'legacy', 'heap': '142m',
                                      'jvm_options': '-XX:+Foo -Xms142m -Xmx142m'})

    def test_non_amd64_daemon_never_discovers_or_pulls_minimum(self):
        with mock.patch.object(search, 'docker', return_value='linux/arm64') as docker, \
                mock.patch.object(search, 'minimum') as minimum, \
                mock.patch.object(search, 'local_or_pull', return_value=self.image) as stock:
            resolved = search.resolve(self.skill, environment={})
            self.assertEqual(resolved['profile'], 'stock')
            docker.assert_called_once_with('version', '--format', '{{.Server.Os}}/{{.Server.Arch}}', timeout=15)
            minimum.assert_not_called()
            stock.assert_called_once_with(search.STOCK, allow_pull=True)

    def test_explicit_image_ignores_invalid_selector_and_uses_stock_jvm_contract(self):
        with mock.patch.object(search, 'docker') as docker, \
                mock.patch.object(search, 'local_or_pull', return_value=self.image):
            resolved = search.resolve(self.skill, environment={'M2T_SEARCH_IMAGE': 'custom:3',
                                                               'M2T_SEARCH_PROFILE': 'invalid',
                                                               'M2T_SEARCH_HEAP': '799m'})
            docker.assert_not_called()
        self.assertEqual(resolved['reference'], 'custom:3')
        self.assertEqual(resolved['jvm_options'], '-Xms799m -Xmx799m')
        self.assertIsNone(resolved['cpus'])

    def test_invalid_effective_settings_fail_before_any_docker_call(self):
        with mock.patch.object(search, 'docker') as docker:
            for environment in ({'M2T_SEARCH_PROFILE': 'invalid'}, {'M2T_SEARCH_HEAP': '128m -Xmx2g'}):
                with self.assertRaisesRegex(ValueError, 'M2T_SEARCH_(PROFILE|HEAP)'):
                    search.resolve(self.skill, environment=environment)
            docker.assert_not_called()

    def test_clone_build_is_keyed_to_exact_recipe_contents(self):
        relative = SKILL.relative_to(ROOT) / 'search'
        committed = subprocess.check_output(['git', 'rev-parse', f'HEAD:{relative}'], cwd=ROOT, text=True).strip()
        self.assertEqual(self.tree, committed)
        ref = 'm2t-opensearch:' + self.tree
        with mock.patch.object(search, 'inspect_image', side_effect=[RuntimeError(), self.image]), \
                mock.patch.object(search, 'docker') as docker:
            self.assertEqual(search.minimum(self.skill, ROOT)[0], ref)
            docker.assert_called_once_with('build', '--quiet', '--platform', 'linux/amd64',
                                           '--label', 'm2t.search.recipe-tree=' + self.tree,
                                           '-t', ref, str(self.skill / 'search'))
        with (self.skill / 'search/opensearch.yml').open('a') as config:
            config.write('# different bytes\n')
        self.assertNotEqual(search.recipe_inputs(self.skill / 'search')[1], self.tree)

    def test_installed_package_and_skill_only_discovery_are_distinct(self):
        with mock.patch.object(search, 'local_or_pull', return_value=self.image) as pull, \
                mock.patch.object(search, 'inspect_image', return_value=self.image) as inspect:
            self.assertEqual(search.minimum(self.skill, None)[0], PINNED)
            pull.assert_called_once_with(search.MINIMUM + ':' + self.version, allow_pull=True)
            inspect.assert_called_once_with(PINNED)
        (self.version_dir / 'manifest.json').write_text(json.dumps({'search': {'recipe': self.version, 'image': PINNED}}))
        with mock.patch.object(search, 'local_or_pull', return_value=self.image) as pull:
            with self.assertRaisesRegex(ValueError, 'cannot verify Minimum'):
                search.minimum(self.skill, None)
            pull.assert_not_called()
            (self.version_dir / 'search-image').write_text(PINNED + '\n')
            self.assertEqual(search.minimum(self.skill, None)[0], PINNED)
            pull.assert_called_once_with(PINNED, allow_pull=True)

    def test_minimum_mismatch_or_unavailability_never_silently_falls_back(self):
        self.image['Config']['Labels']['m2t.search.recipe-tree'] = 'bad'
        with mock.patch.object(search, 'docker', return_value='linux/amd64'), \
                mock.patch.object(search, 'local_or_pull', side_effect=[RuntimeError(), self.image]) as fetch, \
                mock.patch.object(search, 'inspect_image', return_value=self.image):
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'cannot verify Minimum'):
                    search.resolve(self.skill, environment={})
            self.assertEqual(fetch.call_args_list, [mock.call(search.MINIMUM + ':' + self.version, allow_pull=True)] * 2)


if __name__ == '__main__':
    unittest.main()
