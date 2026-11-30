"""Guard tag-only publication and exercise digest conflicts without registry writes."""

import importlib.util
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("release_images", ROOT / "scripts/release-images.py")
release = importlib.util.module_from_spec(loader)
loader.loader.exec_module(release)
SHA = 'a' * 40
RUNNER = release.RUNNER + '@sha256:' + '1' * 64
SEARCH = release.SEARCH + '@sha256:' + '2' * 64
OTHER = release.RUNNER + '@sha256:' + '3' * 64
SEARCH_INDEX = release.SEARCH + '@sha256:' + '4' * 64
MANIFEST_TYPE = 'application/vnd.oci.image.manifest.v1+json'


class ImagePublicationTest(TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.tests, tagged = self.workflow.split("\n  publish:\n", 1)
        self.publish, tagged = tagged.split("\n  prove-consumer:\n", 1)
        self.consumer, self.promote = tagged.split("\n  promote:\n", 1)

    def test_main_pr_and_manual_validation_remain_available(self):
        for trigger in ("branches: [main]", "tags: ['v*']", "  pull_request:", "  workflow_dispatch:"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, self.tests)
        self.assertIn("run: tests/run.sh", self.tests)

    def test_candidate_builds_and_checks_search_read_only(self):
        self.assertIn('docker build --platform linux/amd64 -t m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh --checksum-failure', self.tests)
        for write in ('packages: write', 'push: true', 'docker/login-action', 'secrets.', 'docker push '):
            self.assertNotIn(write, self.tests)

    def test_release_permissions_and_order(self):
        gate = ("    if: github.repository == 'rocker-code/m2t' && github.event_name == 'push'"
                " && startsWith(github.ref, 'refs/tags/v')\n")
        for job in (self.publish, self.consumer, self.promote):
            self.assertIn(gate, job)
        self.assertIn("    needs: test\n", self.publish)
        self.assertIn("    needs: publish\n", self.consumer)
        self.assertIn("    needs: [publish, prove-consumer]\n", self.promote)
        self.assertIn("packages: write", self.publish)
        self.assertIn("packages: write", self.promote)
        self.assertIn("packages: read", self.consumer)
        self.assertNotIn("packages: write", self.consumer)
        self.assertNotIn("always()", self.promote)
        self.assertNotIn("continue-on-error:", self.consumer)
        self.assertIn("smoke-released-search.sh release-fixture", self.consumer)
        self.assertIn("CONSUMER_RECEIPT: ${{ needs.prove-consumer.outputs.receipt }}", self.promote)

    def test_consumer_invokes_official_installer_and_correlates_running_container(self):
        smoke = (ROOT / "scripts/smoke-released-search.sh").read_text()
        self.assertIn('scripts/install.py" --revision "$revision" --mode install', smoke)
        self.assertIn('unset COMPOSER_AUTH M2T_RUNNER_IMAGE M2T_SEARCH_IMAGE', smoke)
        self.assertIn('"$home/.local/bin/m2t" --worktree "$fixture" graphql', smoke)
        self.assertNotIn('/bin/m2t" graphql', smoke)
        self.assertIn("{{.Config.Image}} {{.State.Health.Status}}", smoke)
        self.assertIn('== "$search healthy"', smoke)
        self.assertIn('docker pull --platform linux/amd64 "$search"', smoke)
        self.assertIn('== "$recorded_image"', smoke)
        self.assertIn('proof "$revision" "$runner" "$search"', smoke)

    def test_conflicting_immutable_tag_causes_no_write(self):
        tag = release.RUNNER + ':1.2.3'
        with mock.patch.object(release, 'resolve', return_value=OTHER), \
                mock.patch.object(release.subprocess, 'run') as write:
            with self.assertRaisesRegex(ValueError, 'conflicting immutable tag'):
                release.attach(RUNNER, [tag])
            write.assert_not_called()

    def test_wrong_search_recipe_or_digest_cannot_match_labels(self):
        labels = {'m2t.search.image': SEARCH, 'm2t.search.recipe': '3.10.0-m2t.1'}
        for mismatch in ({'m2t.search.image': RUNNER}, {'m2t.search.recipe': '3.10.0-m2t.2'}):
            with mock.patch.object(release, 'image_labels', return_value=dict(labels, **mismatch)):
                with self.assertRaisesRegex(ValueError, 'conflicting content'):
                    release.check_labels(RUNNER, labels)

    def test_missing_and_mismatched_consumer_proof_leave_aliases_untouched(self):
        wrong = release.proof(SHA, OTHER, SEARCH)
        for receipt in ('', wrong):
            with self.subTest(receipt=receipt), \
                    mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                    mock.patch.object(release, 'resolve') as resolve, \
                    mock.patch.object(release.subprocess, 'run') as write:
                with self.assertRaisesRegex(ValueError, 'proof missing or mismatched'):
                    release.promote(RUNNER, SEARCH, receipt)
                resolve.assert_not_called()
                write.assert_not_called()

    def test_older_retry_does_not_move_either_alias(self):
        channels = {release.RUNNER + ':1.2.3-rc.2': RUNNER, release.RUNNER + ':sha-aaaaaaa': RUNNER,
                    release.RUNNER + ':latest': OTHER, release.RUNNER + ':1.2': OTHER}
        with mock.patch.object(release, 'current_release', return_value=('1.2.3-rc.2', SHA)), \
                mock.patch.object(release, 'resolve', side_effect=channels.get), \
                mock.patch.object(release, 'check_labels'), \
                mock.patch.object(release, 'image_labels', return_value={'org.opencontainers.image.version': '1.2.3'}), \
                mock.patch.object(release.subprocess, 'run') as write:
            with self.assertRaisesRegex(ValueError, 'newer or conflicting alias'):
                release.promote(RUNNER, SEARCH, release.proof(SHA, RUNNER, SEARCH))
            write.assert_not_called()


class SearchManifestTest(TestCase):
    def setUp(self):
        self.runtime = {
            'mediaType': MANIFEST_TYPE,
            'digest': SEARCH.split('@')[1],
            'platform': {'os': 'linux', 'architecture': 'amd64'},
        }
        self.attestation = {
            'mediaType': MANIFEST_TYPE,
            'digest': 'sha256:' + '5' * 64,
            'platform': {'os': 'unknown', 'architecture': 'unknown'},
            'annotations': {
                'vnd.docker.reference.type': 'attestation-manifest',
                'vnd.docker.reference.digest': self.runtime['digest'],
            },
        }
        self.index = {'manifests': [self.runtime, self.attestation]}
        self.sbom = {'SPDX': {'packages': [{'SPDXID': 'SPDXRef-opensearch', 'name': 'opensearch'}]}}
        self.provenance = {'SLSA': {
            'buildDefinition': {'buildType': 'https://mobyproject.org/buildkit@v1'},
            'runDetails': {'builder': {'id': ''}},
        }}

    def inspect_search(self, sbom, provenance):
        outputs = {'Manifest': self.index, 'SBOM': sbom, 'Provenance': provenance}

        def inspect(ref, field):
            self.assertEqual(ref, SEARCH_INDEX)
            return outputs[field]

        with mock.patch.object(release, 'inspect', side_effect=inspect):
            return release.search_manifest(SEARCH_INDEX)

    def test_flat_buildx_attestations(self):
        self.assertEqual(self.inspect_search(self.sbom, self.provenance),
                         (SEARCH, self.sbom['SPDX'], self.provenance))

    def test_platform_keyed_attestations_with_legacy_slsa(self):
        legacy = {'SLSA': {'buildType': 'https://mobyproject.org/buildkit@v1', 'builder': {'id': ''}}}
        self.assertEqual(self.inspect_search({'linux/amd64': self.sbom}, {'linux/amd64': legacy}),
                         (SEARCH, self.sbom['SPDX'], legacy))

    def test_missing_or_invalid_attestations_are_rejected(self):
        for sbom, provenance in (
            (None, self.provenance),
            ({'SPDX': {'packages': []}}, self.provenance),
            ({'SPDX': {'packages': 'not a package list'}}, self.provenance),
            ({'SPDX': {'packages': [{'unrelated': True}]}}, self.provenance),
            (self.sbom, None),
            (self.sbom, {'linux/amd64': {'unrelated': True}}),
            (self.sbom, {'SLSA': {}}),
            (self.sbom, {'SLSA': {'buildDefinition': {}, 'runDetails': {}}}),
        ):
            with self.subTest(sbom=sbom, provenance=provenance):
                with self.assertRaisesRegex(ValueError, 'SBOM or provenance unavailable'):
                    self.inspect_search(sbom, provenance)

    def test_other_platform_or_flat_fallback_cannot_supply_amd64_evidence(self):
        for sbom, provenance in (
            ({'linux/arm64': self.sbom}, self.provenance),
            (self.sbom, {'linux/arm64': self.provenance}),
            (self.sbom, {'linux/amd64': None, **self.provenance}),
        ):
            with self.subTest(sbom=sbom, provenance=provenance):
                with self.assertRaisesRegex(ValueError, 'SBOM or provenance unavailable'):
                    self.inspect_search(sbom, provenance)

    def test_flat_attestations_cannot_bypass_index_binding(self):
        annotations = self.attestation['annotations']
        for children, message in (
            ([self.runtime], 'requires one Linux amd64 manifest and attestations'),
            ([self.runtime, self.runtime, self.attestation], 'requires one Linux amd64 manifest'),
            ([self.runtime, dict(self.attestation, annotations={})], 'unbound Minimum manifest'),
            ([self.runtime, dict(self.attestation, annotations={
                **annotations, 'vnd.docker.reference.digest': self.attestation['digest'],
            })], 'unbound Minimum manifest'),
            ([self.runtime, dict(self.attestation, annotations={
                **annotations, 'com.docker.reference.digest': self.attestation['digest'],
            })], 'unbound Minimum manifest'),
            ([dict(self.runtime, annotations={
                'com.docker.reference.digest': self.attestation['digest'],
            }), self.attestation], 'unbound Minimum manifest'),
            ([self.runtime, dict(self.attestation, mediaType='application/vnd.oci.image.index.v1+json')],
             'unbound Minimum manifest'),
        ):
            with self.subTest(children=children):
                self.index['manifests'] = children
                with mock.patch.object(release, 'inspect', return_value=self.index) as inspect:
                    with self.assertRaisesRegex(ValueError, message):
                        release.search_manifest(SEARCH_INDEX)
                    inspect.assert_called_once_with(SEARCH_INDEX, 'Manifest')


if __name__ == "__main__":
    main()
