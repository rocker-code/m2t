"""Search selection and package discovery without a remote registry write."""

import importlib.util
import json
import os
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

    def test_minimum_defaults_and_equal_heap_override(self):
        for platform in ('linux/amd64', 'linux/x86_64'):
            for environment, heap in (({}, '128m'), ({'M2T_SEARCH_HEAP': ''}, '128m'),
                                      ({'M2T_SEARCH_HEAP': '1G'}, '1G')):
                with self.subTest(platform=platform, environment=environment), \
                        mock.patch.dict(os.environ, environment, clear=True), \
                        mock.patch.object(search, 'docker', return_value=platform), \
                        mock.patch.object(search, 'minimum', return_value=(PINNED, self.image)):
                    result = search.resolve(self.skill)
                    self.assertEqual(result['reference'], PINNED)
                    self.assertEqual((result['heap'], result['cpus']), (heap, 2))
                    self.assertEqual(search.jvm_options(heap), f'-Xms{heap} -Xmx{heap} -XX:ActiveProcessorCount=2')

    def test_unsupported_daemon_never_discovers_or_pulls_minimum(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(search, 'docker', return_value='linux/arm64') as docker, \
                mock.patch.object(search, 'minimum') as minimum:
            with self.assertRaisesRegex(ValueError, 'requires a Linux amd64 Docker server'):
                search.resolve(self.skill)
            docker.assert_called_once_with('version', '--format', '{{.Server.Os}}/{{.Server.Arch}}', timeout=15)
            minimum.assert_not_called()

    def test_invalid_effective_settings_fail_before_any_docker_call(self):
        with mock.patch.object(search, 'docker') as docker:
            for key, value in (('M2T_SEARCH_PROFILE', 'auto'), ('M2T_SEARCH_IMAGE', 'custom:3'),
                               ('M2T_SEARCH_HEAP', '128m -Xmx2g'), ('M2T_SEARCH_HEAP', '0')):
                with mock.patch.dict(os.environ, {key: value}, clear=True), self.assertRaisesRegex(ValueError, key):
                    search.resolve(self.skill)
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

    def test_installed_cli_resolves_scripts_dotdot_before_looking_for_the_manifest(self):
        (self.skill / 'scripts').mkdir()
        (self.version_dir / 'manifest.json').write_text(json.dumps({'search': {'recipe': self.version, 'image': PINNED}}))
        (self.version_dir / 'search-image').write_text(PINNED + '\n')
        index = search.MINIMUM + '@sha256:' + 'c' * 64
        with mock.patch.object(search, 'local_or_pull', side_effect=lambda ref, **_: {
                **self.image, 'RepoDigests': [PINNED if ref == PINNED else index],
        }) as pull, mock.patch.object(search, 'inspect_image', return_value=self.image):
            reference, image = search.minimum(self.skill / 'scripts/..', None)
            self.assertEqual((reference, image['Id']), (PINNED, IMAGE_ID))
            pull.assert_called_once_with(PINNED, allow_pull=True)

    def test_minimum_mismatch_or_unavailability_never_silently_falls_back(self):
        self.image['Config']['Labels']['m2t.search.recipe-tree'] = 'bad'
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(search, 'docker', return_value='linux/amd64'), \
                mock.patch.object(search, 'local_or_pull', side_effect=[RuntimeError(), self.image]) as fetch, \
                mock.patch.object(search, 'inspect_image', return_value=self.image):
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'cannot verify Minimum'):
                    search.resolve(self.skill)
            self.assertEqual(fetch.call_args_list, [mock.call(search.MINIMUM + ':' + self.version, allow_pull=True)] * 2)


if __name__ == '__main__':
    unittest.main()
