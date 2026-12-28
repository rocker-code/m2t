"""Guard tag-only publication and exercise digest conflicts without registry writes."""

import hashlib
import importlib.util
from itertools import product
import json
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
from package_test import resources

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("release_images", ROOT / "scripts/release-images.py")
release = importlib.util.module_from_spec(loader)
loader.loader.exec_module(release)
loader = importlib.util.spec_from_file_location("verify_consumer_search", ROOT / "scripts/verify-consumer-search.py")
consumer_search = importlib.util.module_from_spec(loader)
loader.loader.exec_module(consumer_search)
SHA = 'a' * 40
RUNNER = release.RUNNER + '@sha256:' + '1' * 64
SEARCH = release.SEARCH + '@sha256:' + '2' * 64
OTHER = release.RUNNER + '@sha256:' + '3' * 64
SEARCH_INDEX = release.SEARCH + '@sha256:' + '4' * 64
CHECKSUM = '5' * 64
RC = '0.3.0-rc.3'
STABLE = '0.3.0'
MINOR = release.RUNNER + ':0.3'
LATEST = release.RUNNER + ':latest'
MANIFEST_TYPE = 'application/vnd.oci.image.manifest.v1+json'


class ImagePublicationTest(TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.tests, tagged = self.workflow.split("\n  prepare:\n", 1)
        self.prepare, tagged = tagged.split("\n  publish:\n", 1)
        self.publish, tagged = tagged.split("\n  prove-consumer:\n", 1)
        self.consumer, self.promote = tagged.split("\n  promote:\n", 1)

    def test_main_pr_and_manual_validation_remain_available(self):
        for trigger in ("branches: [main]", "tags: ['v*']", "  pull_request:", "  workflow_dispatch:"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, self.tests)
        self.assertIn("run: tests/run.sh", self.tests)
        self.assertNotIn('contents: write', self.workflow)
        self.assertNotRegex(self.workflow, r'gh release|create-release|action-gh-release')
        self.assertEqual(self.workflow.count('packages: write'), 2)
        self.assertNotIn('upload-artifact', self.tests)
        self.assertNotIn('operator-handoff', self.consumer)
        self.assertIn('path: operator-handoff/', self.promote)
        self.assertNotIn('consumer-evidence', self.promote)
        for event, ref in (('push', 'refs/heads/main'), ('workflow_dispatch', 'refs/tags/v1.2.0'),
                           ('pull_request', 'refs/tags/v1.2.0')):
            with mock.patch.dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_REF=ref,
                                 GITHUB_REPOSITORY='rocker-code/m2t'), \
                    mock.patch.object(release.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    release.publish()
                with self.assertRaises(ValueError):
                    release.prepare()
                run.assert_not_called()

    def test_candidate_builds_and_checks_search_read_only(self):
        self.assertIn('docker build --platform linux/amd64 -t m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh --checksum-failure', self.tests)
        for write in ('packages: write', 'push: true', 'docker/login-action', 'secrets.', 'docker push '):
            self.assertNotIn(write, self.tests)

    def test_release_permissions_and_order(self):
        gate = ("    if: github.repository == 'rocker-code/m2t' && github.event_name == 'push'"
                " && startsWith(github.ref, 'refs/tags/v')\n")
        for job in (self.prepare, self.publish, self.consumer, self.promote):
            self.assertIn(gate, job)
        self.assertIn("    needs: test\n", self.prepare)
        self.assertIn("    needs: prepare\n", self.publish)
        self.assertIn("packages: read", self.prepare)
        self.assertNotIn("packages: write", self.prepare)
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
        self.assertIn('package_sha256: ${{ steps.pair.outputs.package_sha256 }}', self.prepare)
        self.assertIn('RELEASE_PACKAGE_SHA256: ${{ needs.publish.outputs.package_sha256 }}', self.consumer)
        self.assertIn('artifact: ${{ steps.candidate.outputs.artifact-id }}', self.prepare)
        self.assertIn('artifact: ${{ needs.prepare.outputs.artifact }}', self.publish)
        self.assertIn('artifact-ids: ${{ needs.prepare.outputs.artifact }},${{ needs.prepare.outputs.images }}', self.publish)
        for job in (self.consumer, self.promote):
            self.assertIn('artifact-ids: ${{ needs.publish.outputs.artifact }}', job)
            self.assertIn('RELEASE_PACKAGE_SHA256: ${{ needs.publish.outputs.package_sha256 }}', job)
        self.assertIn('actions/download-artifact@v4', self.consumer)
        self.assertIn('install-candidate "$runner" "$search" "$checksum"', smoke)
        self.assertIn('manifest["package_sha256"]', smoke)
        self.assertEqual(smoke.count('verify-consumer-search.py" fixture'), 2)
        self.assertIn('--junit "$home/native.xml"', smoke)
        self.assertLess(smoke.index('installed manifest'), smoke.index('"$m2t" --worktree'))
        self.assertIn('unset COMPOSER_AUTH M2T_RUNNER_IMAGE M2T_SEARCH_IMAGE', smoke)
        self.assertIn('m2t="$home/.local/bin/m2t"', smoke)
        self.assertIn('"$m2t" --worktree "$fixture" graphql', smoke)
        self.assertLess(smoke.index('verify-consumer-search.py'), smoke.index('proof "$revision" "$runner" "$search"'))
        self.assertIn('proof "$revision" "$runner" "$search" "$checksum"', smoke)

    def test_conflicting_immutable_tag_causes_no_write(self):
        tag = release.RUNNER + ':1.2.3'
        with mock.patch.object(release, 'resolve', return_value=OTHER), \
                mock.patch.object(release.subprocess, 'run') as write:
            with self.assertRaisesRegex(ValueError, 'conflicting immutable tag'):
                release.attach(RUNNER, [tag])
            write.assert_not_called()

    def test_preparation_only_writes_local_layouts(self):
        self.assertIn('release-images.py prepare', self.prepare)
        self.assertNotIn('release-images.py publish', self.prepare)
        with mock.patch.object(release.subprocess, 'run') as run:
            for kind, tag in [('runner', release.RUNNER + ':1.2.3'), ('search', release.SEARCH + ':3.10.0-m2t.1')]:
                release.stage(kind, None, '.', 'Dockerfile', {}, tag)
                build = run.call_args.args[0]
                self.assertIn(f'type=oci,dest=release-images/{kind},tar=false', build)
                self.assertEqual(build[build.index('--tag') + 1], tag)
                self.assertNotIn('push', ' '.join(build))
                self.assertNotIn('--load', build)
            release.stage('search', SEARCH_INDEX, '.', 'Dockerfile', {}, release.SEARCH + ':3.10.0-m2t.1')
            run.assert_called_with(['skopeo', 'copy', '--all', '--preserve-digests',
                                    'docker://' + SEARCH_INDEX, 'oci:release-images/search'], check=True)

    def test_no_publication_without_exact_review_and_scans(self):
        self.assertIn('EXPECTED_REVIEW: ${{ needs.prepare.outputs.review_id }}', self.publish)
        self.assertIn('COMPOSITION_REVIEW: ${{ vars.M2T_COMPOSITION_REVIEW }}', self.publish)
        self.assertIn('SCAN_RESULT: ${{ needs.prepare.outputs.scan }}', self.publish)
        self.assertLess(self.publish.index('"$COMPOSITION_REVIEW" != "$EXPECTED_REVIEW"'),
                        self.publish.index('docker/login-action'))
        env = dict(RELEASE_RUNNER=RUNNER, RELEASE_SEARCH=SEARCH, RELEASE_SEARCH_INDEX=SEARCH_INDEX,
                   RELEASE_PACKAGE_SHA256=CHECKSUM, SCAN_RESULT='success')
        review = release.review_id(release.proof(SHA, RUNNER, SEARCH, CHECKSUM), SEARCH_INDEX)
        for change in ({'COMPOSITION_REVIEW': ''}, {'COMPOSITION_REVIEW': '0'*64},
                       {'SCAN_RESULT': 'skipped'}, {'SCAN_RESULT': 'failure'},
                       {'RELEASE_SEARCH_INDEX': SEARCH}, {'RELEASE_SEARCH': SEARCH_INDEX},
                       {'RELEASE_RUNNER': OTHER}, {'RELEASE_PACKAGE_SHA256': '9'*64}):
            with self.subTest(change=change), \
                    mock.patch.dict(os.environ, {**env, 'COMPOSITION_REVIEW': review, **change}), \
                    mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                    mock.patch.object(release, 'resolve') as resolve, \
                    mock.patch.object(release, 'attach') as attach, \
                    mock.patch.object(release.subprocess, 'run') as write:
                with self.assertRaisesRegex(ValueError, 'scans or exact composition review'):
                    release.publish()
                resolve.assert_not_called()
                attach.assert_not_called()
                write.assert_not_called()

    def test_publication_rechecks_both_images_and_tags_before_first_write(self):
        candidate, args = self.candidate('1.2.3')
        env = dict(RELEASE_RUNNER=RUNNER, RELEASE_SEARCH=SEARCH, RELEASE_SEARCH_INDEX=SEARCH_INDEX,
                   RELEASE_PACKAGE_SHA256=args[2], COMPOSITION_REVIEW=args[4], SCAN_RESULT='success')
        staged = {'search': mock.Mock(index=SEARCH_INDEX, runtime=SEARCH), 'runner': mock.Mock(index=RUNNER)}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                mock.patch.object(release, 'candidate', return_value=candidate), \
                mock.patch.object(release, 'local_image', side_effect=lambda kind, repo: staged[kind]), \
                mock.patch.object(release, 'resolve', return_value=None) as resolve, \
                mock.patch.object(release, 'search_manifest', return_value=(SEARCH, {}, {})), \
                mock.patch.object(release, 'attach') as attach, \
                mock.patch.object(release.subprocess, 'run') as write:
            with mock.patch.object(staged['runner'], 'index', OTHER):
                with self.assertRaisesRegex(ValueError, 'staged images'):
                    release.publish()
            resolve.side_effect = [None, None, OTHER]
            with self.assertRaisesRegex(ValueError, 'conflicting immutable'):
                release.publish()
            write.assert_not_called()
            attach.assert_not_called()
            resolve.side_effect = None
            release.publish()
            self.assertEqual(write.call_args_list, [
                mock.call(['skopeo', 'copy', '--all', '--preserve-digests',
                           'oci:release-images/' + kind, 'docker://' + ref], check=True)
                for kind, ref in [('search', SEARCH_INDEX), ('runner', RUNNER)]])
            self.assertEqual([call.args[0] for call in attach.call_args_list], [SEARCH_INDEX, RUNNER])

    def test_private_evidence_is_encrypted_and_only_the_package_is_restored(self):
        self.assertLess(self.prepare.index('release-evidence.sh check'), self.prepare.index('docker/login-action'))
        self.assertNotIn('M2T_EVIDENCE_PASSPHRASE', self.tests)
        self.assertEqual(self.workflow.count('release-evidence.sh candidate'), 3)
        self.assertEqual(self.workflow.count('path: secure-input'), 3)
        self.assertIn('path: release-images.tar.gpg', self.prepare)
        self.assertIn('release-evidence.sh images', self.publish)
        self.assertNotIn('release-evidence.sh images', self.consumer + self.promote)
        for job, group in ((self.prepare, 'release'), (self.consumer, 'consumer')):
            self.assertLess(job.index('release-evidence.sh seal-' + group), job.index('actions/upload-artifact'))
            upload = job.split('actions/upload-artifact')[1]
            self.assertIn(f'path: {group}-evidence.tar.gz.gpg\n', upload)
            self.assertNotIn(f'path: {group}-evidence/', upload)

        root = Path(self.enterContext(TemporaryDirectory()))
        key = secrets.token_hex(32)
        env = dict(PATH='/usr/bin:/bin', HOME=str(root), GITHUB_REPOSITORY='rocker-code/m2t',
                   GITHUB_EVENT_NAME='push', GITHUB_REF='refs/tags/v1.2.3')

        def run(action, password=key):
            result = subprocess.run(['bash', ROOT / 'scripts/release-evidence.sh', action],
                                    env=dict(env, M2T_EVIDENCE_PASSPHRASE=password), cwd=root, capture_output=True)
            self.assertNotIn(key.encode(), result.stdout + result.stderr)
            self.assertNotIn(b'PRIVATE_FIXTURE', result.stdout + result.stderr)
            return result.returncode

        self.assertNotEqual(run('check', ''), 0)
        self.assertEqual(run('check'), 0)
        package = 'm2t-1.2.3.tar.gz'
        archive = self.candidate('1.2.3')[0][0]
        for group, files in (('release', [package, 'pair.json', 'search.spdx.json', 'search.provenance.json',
                                          'runner.spdx.json', 'runner.provenance.json',
                                          'runner-scan.json', 'search-scan.json']),
                             ('consumer', ['proof.json', 'phases.tsv'])):
            directory = root / (group + '-evidence')
            directory.mkdir()
            for name in files:
                (directory / name).write_bytes(archive if name == package else b'PRIVATE_FIXTURE')
            self.assertEqual(run('seal-' + group), 0)
            sealed = root / (group + '-evidence.tar.gz.gpg')
            self.assertGreater(sealed.stat().st_size, 0)
            self.assertNotIn(b'PRIVATE_FIXTURE', sealed.read_bytes())
            directory.rename(root / (group + '-original'))
        (root / 'secure-input').mkdir()
        sealed = root / 'release-evidence.tar.gz.gpg'
        sealed.rename(root / 'secure-input' / sealed.name)
        self.assertNotEqual(run('candidate', secrets.token_hex(32)), 0)
        recovered = root / 'release-evidence'
        self.assertFalse(recovered.exists())
        self.assertEqual(run('candidate'), 0)
        self.assertEqual(list(recovered.iterdir()), [recovered / package])
        self.assertEqual((recovered / package).read_bytes(), archive)
        layouts = root / 'release-images'
        for kind in ('runner', 'search'):
            (layouts / kind).mkdir(parents=True)
            (layouts / kind / 'index.json').write_text('PRIVATE_FIXTURE:' + kind)
        self.assertEqual(run('seal-images'), 0)
        sealed = root / 'release-images.tar.gpg'
        self.assertNotIn(b'PRIVATE_FIXTURE', sealed.read_bytes())
        sealed.rename(root / 'secure-input' / sealed.name)
        layouts.rename(root / 'original-images')
        self.assertNotEqual(run('images', secrets.token_hex(32)), 0)
        self.assertFalse(layouts.exists())
        self.assertEqual(run('images'), 0)
        for kind in ('runner', 'search'):
            self.assertEqual((layouts / kind / 'index.json').read_text(), 'PRIVATE_FIXTURE:' + kind)

    def test_wrong_search_recipe_or_digest_cannot_match_labels(self):
        labels = {'m2t.search.image': SEARCH, 'm2t.search.recipe': '3.10.0-m2t.1'}
        for mismatch in ({'m2t.search.image': RUNNER}, {'m2t.search.recipe': '3.10.0-m2t.2'}):
            with mock.patch.object(release, 'image_labels', return_value=dict(labels, **mismatch)):
                with self.assertRaisesRegex(ValueError, 'conflicting content'):
                    release.check_labels(RUNNER, labels)

    def test_missing_and_mismatched_consumer_proof_leave_aliases_untouched(self):
        receipts = ('', release.proof(SHA, OTHER, SEARCH, CHECKSUM),
                    release.proof('b'*40, RUNNER, SEARCH, CHECKSUM),
                    release.proof(SHA, RUNNER, SEARCH_INDEX, CHECKSUM),
                    release.proof(SHA, RUNNER, SEARCH, '9'*64))
        for version, receipt in product((STABLE, RC), receipts):
            with self.subTest(version=version, receipt=receipt), \
                    mock.patch.object(release, 'current_release', return_value=(version, SHA)), \
                    mock.patch.object(release, 'resolve') as resolve, \
                    mock.patch.object(release.subprocess, 'run') as write:
                with self.assertRaisesRegex(ValueError, 'proof missing or mismatched'):
                    release.promote(RUNNER, SEARCH, CHECKSUM, receipt, release.review_id(receipt, SEARCH_INDEX),
                                    'success', SEARCH_INDEX)
                resolve.assert_not_called()
                write.assert_not_called()

    def test_candidate_review_and_scans_required_before_registry_access(self):
        self.assertIn('for kind in runner search', self.prepare)
        self.assertIn('--scanners vuln,license', self.prepare)
        self.assertIn('.Metadata.ImageID == $id', self.prepare)
        self.assertIn('scan: ${{ steps.scan.outcome }}', self.prepare)
        self.assertIn('SCAN_RESULT: ${{ needs.publish.outputs.scan }}', self.promote)
        self.assertIn('COMPOSITION_REVIEW: ${{ vars.M2T_COMPOSITION_REVIEW }}', self.promote)
        receipt = release.proof(SHA, RUNNER, SEARCH, CHECKSUM)
        review = release.review_id(receipt, SEARCH_INDEX)
        cases = (('', 'success'), (receipt, 'success'), (review, 'skipped'),
                 (review, 'failure'), (review, ''), (review, 'success'))
        for version, (approval, scan) in product((STABLE, RC), cases):
            with self.subTest(version=version, approval=approval, scan=scan), \
                    mock.patch.object(release, 'current_release', return_value=(version, SHA)), \
                    mock.patch.object(release, 'candidate', return_value=(b'changed bytes', {})), \
                    mock.patch.object(release, 'resolve') as resolve, \
                    mock.patch.object(release.subprocess, 'run') as write:
                error = 'inconsistent distribution' if (approval, scan) == (review, 'success') else 'scans or exact'
                with self.assertRaisesRegex(ValueError, error):
                    release.promote(RUNNER, SEARCH, CHECKSUM, receipt, approval, scan, SEARCH_INDEX)
                resolve.assert_not_called()
                write.assert_not_called()

    def candidate(self, version):
        pair = release.dist.identity(version, SHA, RUNNER, SEARCH)
        data = release.package_release.archive(pair, resources())
        checksum = hashlib.sha256(data).hexdigest()
        receipt = release.proof(SHA, RUNNER, SEARCH, checksum)
        return (data, pair), (RUNNER, SEARCH, checksum, receipt,
                              release.review_id(receipt, SEARCH_INDEX), 'success', SEARCH_INDEX)

    def promotion(self, version, latest='0.2.2'):
        candidate, args = self.candidate(version)
        self.immutable = [release.RUNNER + ':' + version, release.RUNNER + ':sha-aaaaaaa']
        self.tags = {**dict.fromkeys(self.immutable, RUNNER), LATEST: OTHER}
        recipe = (ROOT / release.RECIPE / 'recipe-version').read_text().strip()
        self.labels = {'org.opencontainers.image.version': version, 'org.opencontainers.image.revision': SHA,
                       'm2t.search.image': SEARCH, 'm2t.search.recipe': recipe}
        images = {RUNNER: self.labels, OTHER: {'org.opencontainers.image.version': latest}}
        self.enterContext(mock.patch.object(release, 'current_release', return_value=(version, SHA)))
        self.enterContext(mock.patch.object(release, 'candidate', return_value=candidate))
        self.enterContext(mock.patch.object(release, 'image_labels', side_effect=images.__getitem__))
        self.resolve = self.enterContext(mock.patch.object(release, 'resolve', side_effect=self.tags.get))
        self.write = self.enterContext(mock.patch.object(release.subprocess, 'run'))
        self.write.side_effect = lambda cmd, check: self.tags.update({cmd[-2]: cmd[-1]})
        return candidate, args

    def test_prerelease_requires_both_immutable_tags_and_all_labels(self):
        _, args = self.promotion(RC)
        for mapping, keys, error in ((self.tags, self.immutable, 'immutable runner tags'),
                                     (self.labels, list(self.labels), 'conflicting content')):
            for key in keys:
                with self.subTest(key=key), mock.patch.dict(mapping, {key: OTHER}):
                    with self.assertRaisesRegex(ValueError, error):
                        release.promote(*args)
        self.write.assert_not_called()

    def test_conflicting_stable_latest_blocks_both_writes(self):
        for latest in (STABLE, '0.3.1'):
            with self.subTest(latest=latest):
                _, args = self.promotion(STABLE, latest)
                with self.assertRaisesRegex(ValueError, 'newer or conflicting alias'):
                    release.promote(*args)
                self.write.assert_not_called()

    def test_stable_creates_minor_advances_latest_and_retries_without_writes(self):
        _, args = self.promotion(STABLE)
        result = release.promote(*args)
        self.assertEqual(self.write.call_args_list, [
            mock.call(['docker', 'buildx', 'imagetools', 'create', '-t', alias, RUNNER], check=True)
            for alias in (MINOR, LATEST)])
        self.write.reset_mock()
        self.assertEqual(release.promote(*args), result)
        self.write.assert_not_called()

    def test_stable_requires_alias_readback(self):
        _, args = self.promotion(STABLE)
        self.write.side_effect = None
        for alias in (MINOR, LATEST):
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, 'alias does not resolve.*' + alias):
                release.promote(*args)
            self.tags[alias] = RUNNER

    def test_only_proved_archive_and_public_record_in_handoff(self):
        for version in (STABLE, RC, '0.3.0-beta.1'):
            with self.subTest(version=version):
                self.check_handoff(version)

    def check_handoff(self, version):
        candidate, args = self.promotion(version)
        if version == STABLE:
            self.tags.update({MINOR: RUNNER, LATEST: RUNNER})
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / 'consumer-evidence').mkdir()
        (root / 'consumer-evidence/proof.json').write_text('PRIVATE_FIXTURE')
        with mock.patch.object(release, 'Path', side_effect=lambda name: root / name):
            release.handoff(*release.promote(*args))
        if version != STABLE:
            self.assertEqual(self.resolve.call_args_list, [mock.call(tag) for tag in self.immutable])
        self.write.assert_not_called()
        handoff = root / 'operator-handoff'
        package = f'm2t-{version}.tar.gz'
        self.assertCountEqual([p.name for p in handoff.iterdir()], [package, 'm2t-release.json'])
        self.assertEqual((handoff / package).read_bytes(), candidate[0])
        record = (handoff / 'm2t-release.json').read_bytes()
        self.assertEqual(release.dist.approved_pair(record, version, SHA, len(candidate[0]), args[2]), candidate[1])
        self.assertNotIn(b'PRIVATE_FIXTURE', record)


class ConsumerSearchTest(TestCase):
    def setUp(self):
        self.run_id = 'run-20261130T222512Z-b44398b1'
        self.fixture = '/ci/pinned-fixture'
        self.sandbox = 'release-46525057248-1'
        self.test_path = 'dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php'
        self.cid = 'c' * 64
        self.image = 'sha256:' + 'f' * 64
        report = b'<testsuites><testsuite><testcase name="testSearchExample"/></testsuite></testsuites>'
        directory = self.enterContext(TemporaryDirectory())
        self.junit = Path(directory) / 'native.xml'
        self.junit.write_bytes(report)
        self.record = {
            'schema': 'm2t.run', 'schema_version': 1, 'run_id': self.run_id, 'kind': 'graphql',
            'terminal': True, 'state': 'passed', 'exit_code': 0,
            'code': {'worktree': self.fixture, 'head': SHA, 'identity': 'clean',
                     'fingerprint': 'same', 'fingerprint_after_snapshot': 'same'},
            'process': {'instance': 'expected', 'sandbox_id': self.sandbox},
            'tags': {'workflow_run': self.sandbox},
            'selection': {'adapter': None, 'config': 'selected.xml', 'args': [self.test_path, '--filter', 'testSearch']},
            'environment': {'runner_image': RUNNER, 'search': {
                'reference': SEARCH, 'image_id': self.image, 'container_id': self.cid}},
            'artifacts': [{'name': 'junit.xml', 'status': 'present', 'partial': False,
                           'sha256': hashlib.sha256(report).hexdigest()}],
        }
        self.container = {
            'Id': self.cid, 'Image': self.image,
            'State': {'Running': True, 'Status': 'running', 'Health': {'Status': 'healthy'}},
            'Config': {'Image': SEARCH, 'Labels': {
                'm2t.scope': 'graphql', 'm2t.sandbox-id': self.sandbox, 'm2t.worktree': self.fixture,
                'm2t.instance': 'expected', 'com.docker.compose.project': 'expected',
                'com.docker.compose.service': 'search',
            }},
        }
        self.published = self.image
        self.verified = True

    def verify(self):
        with mock.patch.object(consumer_search.subprocess, 'run', side_effect=self.command):
            return consumer_search.verify('m2t', self.junit, SHA, RUNNER, SEARCH, self.fixture, SHA,
                                          self.sandbox, self.test_path, 'selected.xml')

    def test_rejects_wrong_configuration_or_retired_adapter(self):
        for key, value in [('config', 'other.xml'), ('adapter', 'legacy')]:
            with mock.patch.dict(self.record['selection'], {key: value}):
                with self.assertRaisesRegex(SystemExit, 'native search selection'):
                    self.verify()

    def test_fixture_gate_is_read_only_and_requires_clean_initialized_pin(self):
        root = self.junit.parent / 'fixture'
        app = root / 'shop/web'
        for name, data in [('composer.json', '{}'), ('composer.lock', '{}'), ('app/bootstrap.php', '<?php'),
                           ('bin/magento', '<?php'), (self.test_path, '<?php'),
                           ('dev/tests/api-functional/phpunit_graphql.xml.dist', '<phpunit/>'),
                           ('dev/tests/api-functional/config/install-config-mysql.php.dist', '<?php return [];')]:
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        def git(*args):
            return subprocess.check_output(['git', '-C', root, '-c', 'user.name=test',
                                            '-c', 'user.email=test@example.invalid', *args], text=True).strip()
        git('init', '-q')
        git('add', '.')
        git('commit', '-qm', 'stock')
        old = git('rev-parse', 'HEAD')
        with self.assertRaisesRegex(SystemExit, 'initialization'):
            consumer_search.fixture_config(root, old, self.test_path)
        self.assertFalse((root / '.m2t').exists())
        subprocess.run([ROOT / 'bin/m2t', '--worktree', root, 'init', '--json'], capture_output=True, check=True)
        (root / 'db').mkdir()
        (root / 'db/dump.sql').write_text('synthetic')
        git('add', '.')
        git('commit', '-qm', 'initialized')
        revision = git('rev-parse', 'HEAD')
        with self.assertRaisesRegex(SystemExit, 'revision mismatch'):
            consumer_search.fixture_config(root, old, self.test_path)
        self.assertEqual(consumer_search.fixture_config(root, revision, self.test_path),
                         'phpunit_graphql.xml.dist')
        self.assertFalse(git('status', '--porcelain'))
        (root / 'dirty').touch()
        with self.assertRaisesRegex(SystemExit, 'dirty'):
            consumer_search.fixture_config(root, revision, self.test_path)

    def command(self, args, **_):
        responses = {
            ('m2t', 'runs', '--json', '--limit', '2', '--tag', f'workflow_run={self.sandbox}'):
                {'runs': [{'run_id': self.run_id}]},
            ('m2t', 'runs', 'show', self.run_id, '--json'): self.record,
            ('m2t', 'runs', 'verify', self.run_id): '',
            ('docker', 'container', 'inspect', self.cid): [self.container],
            ('docker', 'pull', '--platform', 'linux/amd64', SEARCH): '',
            ('docker', 'image', 'inspect', '--format', '{{.Id}}', SEARCH): self.published,
        }
        if args == ('m2t', 'runs', 'verify', self.run_id) and not self.verified:
            raise subprocess.CalledProcessError(1, args, stderr='private diagnostic')
        result = responses[args]
        return mock.Mock(stdout=result if isinstance(result, str) else json.dumps(result))

    def test_accepts_digest_by_immutable_id_when_inspect_displays_another_image_string(self):
        self.container['Config']['Image'] = self.image
        proof = self.verify()
        self.assertEqual(proof['search_container'], self.cid)
        self.assertEqual(proof['passing_search_cases'], ['testSearchExample'])

    def test_missing_health_has_a_bounded_failure(self):
        del self.container['State']['Health']
        with self.assertRaisesRegex(SystemExit, 'recorded search container is not running and healthy$'):
            self.verify()

    def test_wrong_worktree_has_a_bounded_failure(self):
        self.container['Config']['Labels']['m2t.worktree'] = '/other'
        with self.assertRaisesRegex(SystemExit, 'search container labels do not match the GraphQL run$'):
            self.verify()

    def test_wrong_digest_has_a_bounded_failure(self):
        self.published = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(SystemExit, 'search container image ID does not match the published digest$'):
            self.verify()

    def test_unverified_run_has_a_bounded_failure(self):
        self.verified = False
        with self.assertRaisesRegex(SystemExit, 'GraphQL run integrity verification failed$'):
            self.verify()

    def test_unrelated_junit_has_a_bounded_failure(self):
        self.junit.write_text('<testsuite><testcase name="testSearchSomeOtherRun"/></testsuite>')
        with self.assertRaisesRegex(SystemExit, 'native JUnit export does not match the verified run$'):
            self.verify()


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

    def layout(self, folder, repository, invalid=None, subjects=None):
        blobs = folder / 'blobs/sha256'
        blobs.mkdir(parents=True, exist_ok=True)

        def store(value):
            data = json.dumps(value).encode()
            digest = hashlib.sha256(data).hexdigest()
            (blobs / digest).write_bytes(data)
            return {'digest': 'sha256:' + digest}

        config = store(dict(os='linux', architecture='amd64', config={'Labels': {'test': 'label'}}))
        layer = store(repository)
        runtime = {**self.runtime, **store(dict(config=config, layers=[layer]))}
        subject = {'name': 'pkg:docker/' + repository + '@test?platform=linux%2Famd64',
                   'digest': {'sha256': runtime['digest'][7:]}}
        predicates = []
        for name, uri, predicate in [('SPDX', 'https://spdx.dev/Document', self.sbom['SPDX']),
                                     ('SLSA', 'https://slsa.dev/provenance/v1', self.provenance['SLSA'])]:
            statement = dict(predicateType=uri, predicate=predicate)
            if name == invalid:
                bad = dict(statement)
                if subjects is not None:
                    bad['subject'] = subjects(subject)
                predicates.append(store(bad))  # A later valid statement cannot repair this one.
            predicates.append(store(dict(statement, subject=[subject])))
        attest = {**self.attestation, **store(dict(config=store({}), layers=predicates))}
        attest['annotations'] = {**attest['annotations'], 'vnd.docker.reference.digest': runtime['digest']}
        root = store(dict(manifests=[runtime, attest]))
        (folder / 'index.json').write_text(json.dumps(dict(manifests=[root])))
        return repository + '@' + root['digest'], repository + '@' + runtime['digest'], blobs / layer['digest'][7:]

    def test_staged_layout_requires_intact_layers_and_bound_attestations(self):
        layouts = Path(self.enterContext(TemporaryDirectory()))
        for kind, repository in [('runner', release.RUNNER), ('search', release.SEARCH)]:
            with self.subTest(kind=kind), mock.patch.object(release, 'LAYOUTS', layouts):
                index, runtime, layer = self.layout(layouts / kind, repository)
                image = release.local_image(kind, repository)
                self.assertEqual(image.runtime, runtime)
                self.assertEqual(image.index, index)
                self.assertEqual(image.sbom, self.sbom['SPDX'])
                self.assertEqual(image.provenance, self.provenance)
                layer.write_text('changed')
                with self.assertRaisesRegex(ValueError, 'blob checksum mismatch'):
                    release.local_image(kind, repository)

    def test_invalid_subject_blocks_recovered_pair_before_registry_access(self):
        layouts = Path(self.enterContext(TemporaryDirectory()))
        wrong = {'name': 'other', 'digest': {'sha256': '0' * 64}}
        cases = {'missing': None, 'empty': lambda s: [], 'object': lambda s: s,
                 'unnamed': lambda s: [dict(s, name=' ')], 'malformed': lambda s: [None],
                 'bad digest': lambda s: [dict(s, digest=None)], 'wrong': lambda s: [wrong],
                 'mixed': lambda s: [s, wrong]}
        for kind in ('runner', 'search'):
            for predicate in ('SPDX', 'SLSA'):
                for case, subjects in cases.items():
                    runner, _, _ = self.layout(layouts / 'runner', release.RUNNER,
                                               predicate if kind == 'runner' else None, subjects)
                    index, search, _ = self.layout(layouts / 'search', release.SEARCH,
                                                   predicate if kind == 'search' else None, subjects)
                    review = release.review_id(release.proof(SHA, runner, search, CHECKSUM), index)
                    with self.subTest(kind=kind, predicate=predicate, case=case), \
                            mock.patch.dict(os.environ, RELEASE_RUNNER=runner, RELEASE_SEARCH=search,
                                            RELEASE_SEARCH_INDEX=index, RELEASE_PACKAGE_SHA256=CHECKSUM,
                                            SCAN_RESULT='success', COMPOSITION_REVIEW=review), \
                            mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                            mock.patch.object(release, 'candidate', return_value=(b'', {})), \
                            mock.patch.object(release.dist, 'verify', return_value=(None, {'recipe': 'test'})), \
                            mock.patch.object(release, 'LAYOUTS', layouts), \
                            mock.patch.object(release.subprocess, 'run') as registry:
                        with self.assertRaisesRegex(ValueError, 'subject'):
                            release.publish()
                        registry.assert_not_called()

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
