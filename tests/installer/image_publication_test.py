"""Guard tag-only publication and exercise digest conflicts without registry writes."""

import hashlib
import importlib.util
from copy import deepcopy
import json
import os
import shutil
from pathlib import Path
import subprocess
import urllib.request
import io
import zipfile
from contextlib import chdir, redirect_stderr, redirect_stdout
from email.message import Message
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
from package_test import resources, runners

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("release_images", ROOT / "scripts/release-images.py")
release = importlib.util.module_from_spec(loader)
loader.loader.exec_module(release)
import release_artifacts as artifacts
import release_gate as gate
import release_workflow as workflow
import release_delivery as delivery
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


def variant_evidence():
    return dict(variants={name: dict(index=ref, runtime=ref, config=CHECKSUM, smoke=True, attestations=True)
                          for name, ref in runners(RUNNER).items()},
                search_smoke=True, search_revision='b'*40, recipe_tree=SHA,
                upstream_sha512=(ROOT/release.RECIPE/'archive.sha512').read_text().split()[0])


def staged_images(pair, version):
    staged = {'search': mock.Mock(index=SEARCH_INDEX, runtime=SEARCH, config_digest=CHECKSUM,
                                  labels=release.minimum_labels(pair))}
    for name, ref in runners(RUNNER).items():
        staged[name] = mock.Mock(index=ref, runtime=ref, config_digest=CHECKSUM,
                                 labels=release.runner_labels(name, version, SHA, pair['recipe'], SEARCH))
    return staged


def archive_bytes(**members):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return data.getvalue()


class PlanTest(TestCase):
    def test_shared_policy(self):
        package = release.package_release
        data = package.compatibility.POLICY.read_bytes()
        plan = package.image_plan(data)
        self.assertEqual(len(plan), 9)
        self.assertEqual(plan.count('opensearch3'), 1)
        self.assertEqual(set(plan) - {'opensearch3', 'php83', 'php84', 'php85'}, set(release.dist.UPSTREAM))
        for bad in (data.replace(b'8.3', b'8.2'), data.replace(b'php85', b'php84'),
                    data.replace(b'2.10', b'2.11'), data.replace(b'"revision": 1', b'"revision": 2')):
            with self.assertRaises(ValueError):
                package.image_plan(bad)


class DownloadTest(TestCase):
    api = f'https://api.github.com/repos/{artifacts.REPO}/'
    storage = 'https://storage.invalid/download?signature=private'

    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(mock.patch.dict(os.environ, GH_TOKEN='dummy', clear=True))
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.enterContext(redirect_stderr(self.output))
        # Keep urllib's request and redirect processing; replace only the transport.
        self.enterContext(mock.patch.object(urllib.request.HTTPSHandler, 'https_open', self.respond))
        self.enterContext(mock.patch.object(urllib.request.HTTPHandler, 'http_open', side_effect=AssertionError))
        self.enterContext(mock.patch.object(urllib.request, '_opener', urllib.request.build_opener()))
        self.pending = []

    def respond(self, request):
        self.assertEqual(request.get_method(), 'GET')
        url, response = self.pending.pop(0)
        self.assertTrue(request.full_url == url)
        auth = request.get_header('Authorization')
        if url == self.storage:
            self.assertIsNone(auth)
        else:
            self.assertTrue(auth == 'Bearer dummy')
            accept = request.get_header('Accept')
            if url.endswith('/zip'):
                if accept == 'application/octet-stream':
                    raise urllib.error.HTTPError(url, 415, 'Unsupported Media Type', {}, None)
                self.assertEqual(accept, 'application/vnd.github+json')
            elif url.startswith(self.api + 'releases/assets/'):
                self.assertEqual(accept, 'application/octet-stream')
            else:
                self.assertNotEqual(accept, 'application/octet-stream')
        return response

    def expect(self, url, data=b'', *, location=None):
        headers = Message()
        if location:
            headers['Location'] = location
        response = urllib.response.addinfourl(io.BytesIO(data), headers, url, 302 if location else 200)
        response.msg = 'Found' if location else 'OK'
        self.pending.append((url, response))
        return response

    def test_actions_zip_redirect(self):
        for number, role in [(17, 'package'), (29, 'images')]:
            with self.subTest(role=role):
                self.pending.clear()
                name = role + '.gpg'
                content = role.encode() * 200000
                raw = archive_bytes(**{name: content})
                item = dict(id=number, size_in_bytes=len(raw), digest='sha256:' + release.dist.sha256(raw),
                            size=len(content), ciphertext=release.dist.sha256(content))
                redirect = self.expect(self.api + f'actions/artifacts/{number}/zip', location=self.storage)
                stream = self.expect(self.storage, raw)
                with mock.patch.object(stream, 'read', wraps=stream.read) as read:
                    artifacts.recover(role, item)
                self.assertFalse(self.pending)
                self.assertTrue(redirect.closed and stream.closed)
                self.assertGreater(read.call_count, 1)
                for call in read.call_args_list:
                    self.assertTrue(0 < call.args[0] < len(raw))
                self.assertTrue(Path(name).read_bytes() == content)
                self.assertFalse(self.output.getvalue())

    def test_metadata_pagination(self):
        path = 'releases?per_page=100&page=1'
        for paged in (False, True):
            response = self.expect(self.api + path, b'[{"id": 7}]')
            response.headers['Link'] = '<https://api.github.com/page2>; rel="next"'
            if paged:
                self.assertEqual(artifacts.read(path, paged=True), [{'id': 7}])
            else:
                with self.assertRaises(ValueError):
                    artifacts.read(path)
            self.assertTrue(response.closed)

    def test_release_asset_readback(self):
        data = b'\xff\x00archive'
        expected = {'archive': data}
        listing = artifacts.canonical([dict(id=8, name='archive', size=len(data), state='uploaded',
                                           digest='sha256:' + release.dist.sha256(data))])
        url = self.api + 'releases/assets/8'
        for redirected in (False, True):
            self.expect(self.api + 'releases/7/assets?per_page=100', listing)
            if redirected:
                self.expect(url, location=self.storage)
            stream = self.expect(self.storage if redirected else url, data)
            self.assertEqual(delivery.assets(7, expected), set())
            self.assertTrue(stream.closed)

        # A draft still needs another upload, but the existing bytes contradict its metadata.
        draft = dict(id=7, draft=True, target_commitish=SHA, tag_name='v' + RC)
        self.expect(self.api + 'releases?per_page=100&page=1', artifacts.canonical([draft]))
        self.expect(self.api + 'releases/7/assets?per_page=100', listing)
        stream = self.expect(url, b'\xff\x00changed')
        put = mock.Mock()
        with self.assertRaises(ValueError):
            delivery.complete(release, RC, SHA, RUNNER, dict(expected, missing=b'pending'), put)
        put.assert_not_called()
        self.assertTrue(stream.closed)
        self.assertFalse(self.pending)
        self.assertFalse(self.output.getvalue())


class ReleaseScenario(TestCase):
    """No network, registry or real credentials in simulated deliveries."""
    def setUp(self):
        self.effects = []
        self.enterContext(mock.patch.dict(os.environ, {}, clear=True))
        self.enterContext(mock.patch.object(urllib.request.OpenerDirector, 'open',
                                            side_effect=AssertionError('unexpected HTTP')))
        self.enterContext(mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('unexpected CLI')))
        self.artifact = dict(id=4, expired=False, digest='sha256:' + CHECKSUM,
                             workflow_run=dict(id=123, head_sha=SHA), size_in_bytes=50)
        self.remote = {}

    def transport(self, path, method='GET', data=None, **kwargs):
        if method != 'GET':
            self.effects.append((method, path, data))
        return self.remote[path]


class ArtifactTest(ReleaseScenario):
    def setUp(self):
        super().setUp()
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))

    def test_frozen_run_artifacts_and_reused_minimum(self):
        ctx = dict(run=123, revision=SHA)
        ids = {}
        for number, role in enumerate(artifacts.INPUTS, 1):
            ids[role] = number
            Path(role+'.gpg').write_bytes(b'sealed')
            raw = archive_bytes(**{role+'.gpg': b'sealed'})
            path = f'actions/artifacts/{number}'
            self.remote[path] = dict(self.artifact, id=number, name=f'{role}-123-1',
                                     digest='sha256:'+release.dist.sha256(raw), size_in_bytes=len(raw),
                                     expires_at='2099-01-01T00:00:00Z')
            self.remote[path+'/zip'] = io.BytesIO(raw)
        pair = dict(revision=SHA, search_revision='b'*40, search_index=SEARCH_INDEX,
                    search=SEARCH)
        with mock.patch.object(artifacts, 'read', self.transport):
            m = artifacts.build_record(ctx, 1, pair, ids)
            digest = artifacts.fingerprint(m)
            artifacts.validate_build(m, digest, ctx, 2)
            Path('images.gpg').unlink()
            artifacts.recover('images', m['artifacts']['images'])
            self.assertEqual(Path('images.gpg').read_bytes(), b'sealed')
            for obj, change in [(pair, dict(search_revision=SHA)), (pair, dict(search_index=SEARCH)),
                                (m, dict(builder=2)), (self.remote['actions/artifacts/1'], dict(expired=True)),
                                (self.remote['actions/artifacts/2'], dict(id=3))]:
                with mock.patch.dict(obj, change), self.assertRaises(ValueError):
                    artifacts.validate_build(m, digest, ctx, 2)
            self.remote['actions/artifacts/2/zip'] = io.BytesIO(b'swapped')
            with self.assertRaises(ValueError):
                artifacts.recover('images', m['artifacts']['images'])

            with self.assertRaises(ValueError):
                artifacts.validate_build(m, digest, dict(ctx, run=456), 2)
            with mock.patch.dict(self.remote['actions/artifacts/1'], name='images-123-1'), self.assertRaises(ValueError):
                artifacts.validate_build(m, digest, ctx, 2)
            for change in [dict(name='package-123-2'), dict(expires_at='2000-01-01T00:00:00Z'),
                           dict(workflow_run=dict(id=456, head_sha=SHA)),
                           dict(workflow_run=dict(id=123, head_sha='b'*40))]:
                with mock.patch.dict(self.remote['actions/artifacts/1'], change), self.assertRaises(ValueError):
                    artifacts.validate_build(m, digest, ctx, 2)
            for ids in [dict(package=1), dict(package=1, images=1), dict(package=2, images=1)]:
                items = {role: dict(m['artifacts'][role], id=n) for role, n in ids.items()}
                invalid = dict(m, artifacts=items)
                with self.assertRaises(ValueError):
                    artifacts.validate_build(invalid, artifacts.fingerprint(invalid), ctx, 2)

    def test_invalid_download_stops_before_decryption_and_publication(self):
        ctx = dict(run=123, revision=SHA)
        os.environ.update(GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='2', PATH='', GITHUB_REF='refs/tags/v1.0.0')
        self.enterContext(mock.patch.object(release, 'current_release', return_value=('1.0.0', SHA)))
        self.enterContext(mock.patch.object(gate, 'context', return_value=ctx))
        self.enterContext(mock.patch.object(workflow, 'tools'))
        self.enterContext(mock.patch.object(artifacts, 'metadata', return_value={}))
        decrypt = self.enterContext(mock.patch.object(subprocess, 'run'))
        publish = self.enterContext(mock.patch.object(release, 'publish'))
        raw = archive_bytes(**{'package.gpg': b'sealed'})
        for case, data in [
            ('missing', self.enterContext(urllib.error.HTTPError('artifact', 404, 'absent', {}, None))),
            ('truncated', raw[:-1]),
            ('digest', raw),
            ('name', archive_bytes(**{'images.gpg': b'sealed'})),
            ('extra', archive_bytes(**{'package.gpg': b'sealed', 'extra': b''})),
            ('size', archive_bytes(**{'package.gpg': b'short'})),
            ('ciphertext', archive_bytes(**{'package.gpg': b'tamper'})),
        ]:
            with self.subTest(case=case):
                # Seal the modified archive so member and ciphertext failures reach their own checks.
                sealed = raw if case in ('missing', 'truncated') else data
                digest = CHECKSUM if case == 'digest' else release.dist.sha256(sealed)
                package = dict(id=1, size_in_bytes=len(sealed), digest='sha256:' + digest,
                               size=6, ciphertext=release.dist.sha256(b'sealed'))
                build = dict(context=ctx, builder=1, pair=dict(revision=SHA),
                             artifacts=dict(package=package, images=dict(id=2)))
                os.environ.update(BUILD=json.dumps(build), BUILD_DIGEST=artifacts.fingerprint(build), PACKAGE_KEY='dummy')
                response = data if case == 'missing' else io.BytesIO(data)
                with mock.patch.object(artifacts, 'read', side_effect=[response]) as read, \
                        self.assertRaises(urllib.error.HTTPError if case == 'missing' else ValueError):
                    workflow.run(release, 'publish')
                self.assertEqual(read.call_count, 1)
                decrypt.assert_not_called()
                publish.assert_not_called()


class ImagePublicationTest(TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.tests = self.workflow.split("\n  native:\n")[0]
        import re
        self.jobs = dict(re.findall(r'^  ([\w-]+):\n((?:    .*\n|\n)+)', self.workflow.split('jobs:\n')[1], re.M))
        self.build = self.jobs['build']
        self.consumer = self.jobs['prove-consumer']

    def test_three_overlapping_tags_share_one_queue_without_replacement(self):
        block = self.workflow.split('\nconcurrency:\n', 1)[1].split('\njobs:', 1)[0]
        policy = dict(line.strip().split(': ', 1) for line in block.splitlines()
                      if line.strip() and not line.strip().startswith('#'))
        self.assertEqual(policy['group'], "${{ github.event_name == 'push' && startsWith(github.ref, "
                         "'refs/tags/v') && 'm2t-release' || format('validation-run-{0}', github.run_id) }}")
        self.assertNotIn('cancel-in-progress', policy)
        # GitHub's default single pending slot replaces the middle push.
        tags = ['v1.0.0', 'v1.1.0', 'v1.2.0']
        pending = []
        for tag in tags[1:]:
            if policy.get('queue', 'single') == 'single':
                pending.clear()
            pending.append(tag)
        self.assertEqual([tags[0], *pending], tags)
        self.assertEqual(policy['queue'], 'max')
        self.assertIn('group: test-${{ github.event_name }}-${{ github.ref }}', self.jobs['test'])
        self.assertIn("cancel-in-progress: ${{ !startsWith(github.ref, 'refs/tags/') }}", self.jobs['test'])

    def test_main_pr_and_manual_validation_remain_available(self):
        for trigger in ("branches: [main]", "tags: ['v*']", "  pull_request:", "  workflow_dispatch:"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, self.tests)
        self.assertIn("run: tests/run.sh", self.tests)
        self.assertNotIn('contents: write', self.tests)
        self.assertEqual(self.tests.count('upload-artifact@'), 5)
        self.assertEqual(self.tests.count("if: env.TRUSTED == 'true'"), 5)
        self.assertEqual(self.tests.count("path: ${{ runner.temp }}/variants/"), 5)
        self.assertIn('persist-credentials: false', self.tests)
        self.assertNotIn('pull_request_target', self.workflow)
        for event, ref in (('push', 'refs/heads/main'), ('workflow_dispatch', 'refs/tags/v1.2.0'),
                           ('pull_request', 'refs/tags/v1.2.0')):
            with mock.patch.dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_REF=ref,
                                 GITHUB_REPOSITORY='rocker-code/m2t'), \
                    mock.patch.object(release.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    release.current_release()
                with self.assertRaises(ValueError):
                    release.prepare()
                run.assert_not_called()

    def test_candidate_builds_and_checks_search_read_only(self):
        self.assertIn('bash tests/image-variants.sh', self.tests)
        variants = (ROOT / 'tests/image-variants.sh').read_text()
        producer = (ROOT / 'tests/live/matrix_images.py').read_text()
        self.assertIn('images.source(ROOT, {role: name})', producer)
        self.assertIn('["docker", "build", "--platform", images.PLATFORM, *args]', producer)
        self.assertIn('tests/search-image-smoke.sh "$tag"', variants)
        self.assertIn('tests/search-image-smoke.sh --checksum-failure', variants)
        self.assertIn('tests/image-smoke.sh "$tag" "$value"', variants)
        for write in ('packages: write', 'push: true', 'docker/login-action', 'secrets.', 'docker push '):
            self.assertNotIn(write, self.tests)
            self.assertNotIn(write, variants)

    def test_contribution_scan_uses_existing_builds_even_after_failure(self):
        job = self.jobs["test"]
        self.assertIn("permissions:\n      contents: read\n    steps:", job)
        self.assertEqual(job.count("run: tests/run.sh"), 1)
        self.assertEqual(job.count("bash tests/image-variants.sh --ci"), 1)
        variants = (ROOT / 'tests/image-variants.sh').read_text()
        self.assertEqual(variants.count('python3 -B "$matrix" build "$name"'), 2)
        self.assertIn('docker tag "$tag" m2t-opensearch:ci', variants)
        self.assertIn('docker tag "$tag" "m2t-runner:$alias_tag"', variants)
        self.assertEqual(job.lower().count("trivy"), 2)
        before, step = job.split("      - name: Trivy contribution checks\n")
        self.assertNotIn("upload-artifact@", before)
        self.assertEqual(step.count("upload-artifact@"), 5)
        step, uploads = step.split("      - uses: actions/upload-artifact@", 1)
        self.assertEqual(uploads.count("if: env.TRUSTED == 'true'"), 5)
        self.assertIn("bash tests/image-variants.sh --ci", before)
        self.assertIn('tests/search-image-smoke.sh "$tag"', variants)
        guard, command = step.strip().splitlines()
        self.assertEqual(command.strip(), "run: python3 -B scripts/trivy_check.py")
        # Pin the whole expression before exercising its truth table; no fork
        # condition or implicit success() can exclude a contribution.
        self.assertEqual(guard, "if: ${{ !cancelled() && (github.event_name == 'pull_request' || "
                         "(github.event_name == 'push' && github.ref == 'refs/heads/main')) }}")
        for event, ref, expected in (("pull_request", "refs/pull/1/merge", True),
                                     ("pull_request", "refs/pull/2/merge", True),
                                     ("push", "refs/heads/main", True),
                                     ("push", "refs/tags/v1.0.0", False),
                                     ("workflow_dispatch", "refs/heads/main", False),
                                     ("workflow_dispatch", "refs/tags/v1.0.0", False)):
            expression = guard.removeprefix("if: ${{ ").removesuffix(" }}")
            expression = expression.replace("github.event_name", repr(event)).replace("github.ref", repr(ref))
            expression = expression.replace("&&", "and").replace("||", "or")
            for cancelled in (True, False):
                self.assertEqual(eval(expression.replace("!cancelled()", str(not cancelled)),
                                      {"__builtins__": {}}), expected and not cancelled)

    def test_release_permissions_and_order(self):
        self.assertEqual(self.workflow.count('uses: actions/checkout'), self.workflow.count('persist-credentials: false'))
        self.assertNotIn('continue-on-error', self.workflow)
        self.assertEqual(self.workflow.split('\n  preflight:')[1].count('upload-artifact@'), 2)
        for obsolete in ('M2T_POLICY_READER', 'BASELINE', 'DIAGNOSTICS', 'release-sources', 'combined-v1'):
            self.assertNotIn(obsolete, self.workflow)
        edges = {'preflight': ['test', 'compatibility'], 'build': ['preflight'], 'publish': ['build'],
                 'prove-consumer': ['build', 'publish'], 'complete': ['build', 'prove-consumer'],
                 'promote': ['build', 'prove-consumer', 'complete'], 'public': ['build', 'promote']}
        self.assertEqual(set(self.jobs), {'test', 'native', 'compatibility', *edges})
        self.assertIn('needs: [test, native]\n    if: always()', self.jobs['compatibility'])
        self.assertIn("test '${{ needs.native.result }}' = success", self.jobs['compatibility'])
        self.assertIn('python3 -B tests/live/matrix_gate.py', self.jobs['compatibility'])
        for name, needs in edges.items():
            job = self.jobs[name]
            self.assertNotIn("trivy", job.lower())
            self.assertIn('needs: [' + ', '.join(needs) + ']', job)
            conditions = job.split('if: >-', 1)[1].split('    runs-on:', 1)[0].split('    environment:')[0]
            expected = ["github.repository == 'rocker-code/m2t'", "github.event_name == 'push'",
                        'github.event.created', '!github.event.deleted', '!github.event.forced', 'github.ref_protected',
                        "startsWith(github.ref, 'refs/tags/v')", "github.ref != 'refs/tags/v0.3.0'",
                        "vars.M2T_RELEASE_MODE == 'tag-v1'", *(f"needs.{n}.result == 'success'" for n in needs)]
            if 'prove-consumer' in needs:
                expected += ['needs.prove-consumer.outputs.attempt == github.run_attempt',
                             "needs.prove-consumer.outputs.receipt != ''"]
            self.assertEqual([c.strip() for c in conditions.split('&&')], expected)
            self.assertEqual('contents: write' in job, name == 'complete')
            self.assertEqual('packages: write' in job, name in ('publish', 'promote'))
            self.assertEqual('secrets.M2T_IMAGES_KEY' in job, name == 'publish')
            self.assertEqual('secrets.M2T_PACKAGE_KEY' in job, name in ('publish','complete','prove-consumer'))
            for secret in ('COMPOSER_AUTH', 'M2T_BENCHMARK_TOKEN', 'M2T_FIXTURE_REVISION'):
                self.assertEqual('secrets.' + secret in job, name == 'prove-consumer')
            if 'build' in needs:
                self.assertIn('BUILD: ${{ needs.build.outputs.build }}', job)
                self.assertIn('BUILD_DIGEST: ${{ needs.build.outputs.digest }}', job)
        for role in ('images','package'):
            self.assertLess(self.build.index('path: '+role+'.gpg'),self.build.index('release-images.py seal-build'))
        self.assertNotIn('path: release-evidence/', self.workflow)
        public = self.jobs['public']
        self.assertIn('env -i HOME=', public)
        self.assertIn('release-images.py public', public)
        self.assertNotIn('docker login', public)
        rehearsal = (ROOT / '.github/workflows/rehearse-release.yml').read_text()
        for job in (self.tests, public, rehearsal):
            for forbidden in ('secrets.', ': write', 'github.token', 'environment:'):
                self.assertNotIn(forbidden, job)
            self.assertIn('persist-credentials: false', job)

    def test_failed_validation_or_build_blocks_all_writers(self):
        # Evaluate the success dependencies in the checked workflow graph.
        import re
        for failed in ('test', 'preflight', 'build', 'publish', 'prove-consumer'):
            outcomes = {}
            for name, job in self.jobs.items():
                dependencies = re.findall(r"needs\.([\w-]+)\.result == 'success'", job)
                outcomes[name] = name != failed and all(outcomes[d] for d in dependencies)
            for writer in ('complete', 'promote', 'public'):
                self.assertFalse(outcomes[writer])
            self.assertEqual(outcomes['publish'], failed == 'prove-consumer')

    def test_minimum_reuse_requires_same_tree_checksum_and_index(self):
        recipe = (ROOT / release.RECIPE / 'recipe-version').read_text().strip()
        checksum = (ROOT / release.RECIPE / 'archive.sha512').read_text().split()[0]
        labels = {'org.opencontainers.image.source': release.SOURCE,
                  'org.opencontainers.image.version': recipe, 'org.opencontainers.image.revision': 'b'*40,
                  'm2t.kind': 'opensearch-minimum', 'm2t.opensearch.upstream.sha512': checksum,
                  'm2t.search.recipe-tree': SHA}
        search = mock.Mock(index=SEARCH_INDEX, runtime=SEARCH, labels=labels)
        self.enterContext(mock.patch.object(release, 'current_release', return_value=('1.0.0', SHA)))
        self.enterContext(mock.patch.object(release, 'RECIPE', ROOT / release.RECIPE))
        self.enterContext(mock.patch.object(release, 'resolve', side_effect=lambda t: SEARCH_INDEX if t.startswith(release.SEARCH) else None))
        self.enterContext(mock.patch.object(release, 'local_image', return_value=search))
        stage = self.enterContext(mock.patch.object(release, 'stage'))
        tree = self.enterContext(mock.patch.object(subprocess, 'check_output', return_value=SHA))
        for change in ({'m2t.opensearch.upstream.sha512': '0'*128}, {'m2t.search.recipe-tree': 'c'*40}):
            with chdir(self.enterContext(TemporaryDirectory())), mock.patch.dict(labels, change), self.assertRaisesRegex(ValueError, 'Minimum'):
                release.prepare()
        with chdir(self.enterContext(TemporaryDirectory())), mock.patch.object(search, 'index', OTHER), self.assertRaisesRegex(ValueError, 'Minimum'):
            release.prepare()
        tree.side_effect = [SHA, 'c'*40]
        with chdir(self.enterContext(TemporaryDirectory())), self.assertRaisesRegex(ValueError, 'recipe tree'):
            release.prepare()
        tree.side_effect = None
        stage.reset_mock()
        self.enterContext(mock.patch.object(release, 'smoke'))
        self.enterContext(mock.patch.object(release, 'image_labels'))
        tree.side_effect = [SHA, SHA, release.package_release.compatibility.POLICY.read_bytes()]
        with chdir(self.enterContext(TemporaryDirectory())), self.assertRaisesRegex(ValueError, 'runner candidate'):
            release.prepare()  # the search-only fixture cannot double as a runner
        self.assertEqual(stage.call_args_list[0].args[:2], ('search', SEARCH_INDEX))
        self.assertEqual(stage.call_args_list[1].args[:2], ('php83', None))

    def test_private_fixture_checkout_for_non_root_runner(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        env = dict(PATH=os.environ['PATH'], HOME=str(root), GIT_CONFIG_NOSYSTEM='1',
                   GIT_ALLOW_PROTOCOL='file', FIXTURE_TOKEN='dummy-fixture-token')

        def git(directory, *args):
            return subprocess.check_output(['git', '-C', directory, *args], env=env, text=True).strip()

        source = root / 'source'
        config = Path('.m2t/config.json')
        (source / config).parent.mkdir(parents=True)
        (source / config).write_text('{}')
        (source / 'bin').mkdir()
        (source / 'bin/magento').touch(mode=0o755)
        external = root / 'external'
        external.touch(mode=0o600)
        (source / 'link').symlink_to(external)
        git(source, 'init', '-q')
        git(source, 'add', '.')
        git(source, 'config', 'user.name', 'test')
        git(source, 'config', 'user.email', 'test@example.invalid')
        git(source, 'commit', '-qm', 'pinned')
        env['M2T_FIXTURE_REVISION'] = git(source, 'rev-parse', 'HEAD')
        git(source, 'commit', '--allow-empty', '-qm', 'newer tip')
        git(source, 'config', '--global', f'url.{source.as_uri()}.insteadOf',
            'https://github.com/rocker-code/m2t-magento-fixture.git')

        step = self.consumer.split('Fetch the pinned fixture privately\n', 1)[1].split('\n      - ', 1)[0]
        script = step.split('run: |\n', 1)[1]
        result = subprocess.run(['bash', '-c', script], cwd=root, env=env, capture_output=True, check=True)
        self.assertEqual((result.stdout, result.stderr), (b'', b''))
        project = root / self.consumer.split('scripts/smoke-released-search.sh ', 1)[1].split()[0]
        for path, mode in [(project, 0o755), (project / config.parent, 0o755), (project / config, 0o644),
                           (project / 'bin/magento', 0o755), (project.parent, 0o700),
                           (project / '.git', 0o700), (external, 0o600)]:
            self.assertEqual(oct(path.stat().st_mode & 0o7777), oct(mode), path)
        self.assertEqual((project / 'link').readlink(), external)
        self.assertEqual(git(project, 'rev-parse', 'HEAD'), env['M2T_FIXTURE_REVISION'])
        self.assertEqual(git(project, 'rev-parse', '--abbrev-ref', 'HEAD'), 'HEAD')
        self.assertFalse(git(project, 'status', '--porcelain'))
        self.assertNotRegex(git(project, 'config', '--local', '--list'),
                            r'(?i)extraheader|authorization|dummy-fixture-token')

    def test_consumer_invokes_official_installer_and_correlates_running_container(self):
        smoke = (ROOT / "scripts/smoke-released-search.sh").read_text()
        self.assertIn('packages: read', self.consumer)
        self.assertIn('scripts/smoke-released-search.sh release-fixture/project >/dev/null 2>&1\n', self.consumer)
        self.assertIn('https://github.com/rocker-code/m2t-magento-fixture.git', self.consumer)
        self.assertIn('secrets.M2T_FIXTURE_REVISION', self.consumer)
        self.assertLess(self.consumer.index('::add-mask::'),self.consumer.index('actions/checkout'))
        self.assertLess(self.consumer.index('smoke-released-search.sh'), self.consumer.index('release-images.py receipt'))
        self.assertRegex(self.consumer.split('release-images.py receipt', 1)[1],
                         r'\n      - if: always\(\)\n        run: rm -rf -- .* release-fixture ')
        self.assertIn('install-candidate "$runner" "$search" "$checksum"', smoke)
        self.assertLess(smoke.index('install-candidate'), smoke.rindex('require_cold_pair'))
        self.assertLess(smoke.rindex('require_cold_pair'), smoke.index('"$m2t" --worktree'))
        self.assertEqual(smoke.count('verify-consumer-search.py" installed'), 2)
        self.assertEqual(smoke.count('verify-consumer-search.py" fixture'), 2)
        self.assertIn('--junit "$home/native.xml"', smoke)
        self.assertLess(smoke.index('installed manifest'), smoke.index('"$m2t" --worktree'))
        self.assertIn('unset COMPOSER_AUTH M2T_RUNNER_IMAGE M2T_SEARCH_IMAGE', smoke)
        self.assertIn('m2t="$home/.local/bin/m2t"', smoke)
        self.assertIn('"$m2t" --worktree "$fixture" graphql', smoke)

    def test_conflicting_immutable_tag_causes_no_write(self):
        tag = release.RUNNER + ':1.2.3'
        with mock.patch.object(release, 'resolve', return_value=OTHER), \
                mock.patch.object(release.subprocess, 'run') as write:
            with self.assertRaisesRegex(ValueError, 'conflicting immutable tag'):
                release.attach(RUNNER, [tag], self.fail)
            write.assert_not_called()

    def test_preparation_only_writes_local_layouts(self):
        self.assertIn('release-images.py prepare', self.build)
        self.assertNotIn('release-images.py publish', self.build)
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

    def test_preparation_smokes_each_layout_before_packaging(self):
        _, pair = self.candidate('1.2.3')
        staged = staged_images(pair, '1.2.3')
        self.enterContext(mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)))
        self.enterContext(mock.patch.object(release, 'RECIPE', ROOT / release.RECIPE))
        self.enterContext(mock.patch.object(release, 'resolve', side_effect=lambda tag:
                                            SEARCH_INDEX if tag.startswith(release.SEARCH) else None))
        self.enterContext(mock.patch.object(release, 'image_labels'))
        self.enterContext(mock.patch.object(release, 'local_image', side_effect=lambda name, repo: staged[name]))
        for fail in (True, False):
            with chdir(self.enterContext(TemporaryDirectory())), \
                    mock.patch.object(subprocess, 'check_output', side_effect=[
                        SHA, SHA, release.package_release.compatibility.POLICY.read_bytes()]), \
                    mock.patch.object(release, 'stage') as stage, mock.patch.object(release, 'smoke') as smoke, \
                    mock.patch.object(release.package_release, 'build') as package:
                if fail:
                    smoke.side_effect = [None, None, None, ValueError('wrong minor')]
                    with self.assertRaisesRegex(ValueError, 'wrong minor'):
                        release.prepare()
                    package.assert_not_called()
                    self.assertFalse(Path('release-evidence/pair.json').exists())
                else:
                    package.return_value.read_bytes.return_value = b'archive'
                    release.prepare()
                    self.assertEqual(package.call_args.args[4], runners(RUNNER))
                    frozen = json.loads(Path('release-evidence/pair.json').read_bytes())
                    self.assertEqual(frozen['variants'], pair['variants'])
                self.assertEqual([c.args[0] for c in stage.call_args_list], ['search', *release.dist.RUNNERS])
                self.assertEqual([c.args[0] for c in smoke.call_args_list], ['search', *release.dist.RUNNERS])

    def test_publication_rechecks_both_images_and_tags_before_first_write(self):
        candidate, pair = self.candidate('1.2.3')
        staged = staged_images(pair, '1.2.3')
        self.enterContext(mock.patch.object(release, 'image_labels'))
        with mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                mock.patch.object(release, 'candidate', return_value=candidate), \
                mock.patch.object(release, 'local_image', side_effect=lambda kind, repo: staged[kind]), \
                mock.patch.object(release, 'resolve', return_value=None) as resolve, \
                mock.patch.object(release, 'search_manifest', return_value=(SEARCH, {}, {})), \
                mock.patch.object(release, 'attach') as attach, \
                mock.patch.object(release.subprocess, 'run') as write:
            for name in ('php84', 'php85'):
                with mock.patch.object(staged[name], 'index', OTHER), self.assertRaisesRegex(ValueError, 'staged images'):
                    release.publish(pair, mock.Mock())
            for change in [dict(smoke=False), dict(attestations=False), dict(index=OTHER)]:
                with mock.patch.dict(pair['variants']['php83'], change), self.assertRaises(ValueError):
                    release.publish(pair, mock.Mock())
            with mock.patch.dict(staged['php85'].labels, {'org.opencontainers.image.revision': 'c'*40}), \
                    self.assertRaises(ValueError):
                release.publish(pair, mock.Mock())
            resolve.side_effect = [None, None, OTHER]
            with self.assertRaisesRegex(ValueError, 'conflicting immutable'):
                release.publish(pair, mock.Mock())
            write.assert_not_called()
            attach.assert_not_called()
            resolve.side_effect = None
            release.publish(pair, mock.Mock())
            self.assertEqual(write.call_args_list, [
                mock.call(['skopeo', 'copy', '--all', '--preserve-digests',
                           'oci:release-images/' + kind, 'docker://' + ref], check=True)
                for kind, ref in [('search', SEARCH_INDEX), *runners(RUNNER).items()]])
            self.assertEqual([call.args[0] for call in attach.call_args_list], [SEARCH_INDEX, *runners(RUNNER).values()])

    def test_payload_keys_isolate_package_and_images(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        env = dict(PATH='/usr/bin:/bin', HOME=str(root), GITHUB_REF='refs/tags/v1.2.3')
        def gpg(*args):
            return subprocess.check_output(['gpg', '--batch', '--homedir', str(root), '--armor', *args],
                                           stderr=subprocess.DEVNULL, env=env).decode()
        for name in ('package', 'images'):
            gpg('--passphrase', '', '--quick-generate-key', name+'@example.invalid', 'rsa2048', 'encr', '1d')
        def run(mode, role, key):
            exported = gpg('--export' if mode == 'seal' else '--export-secret-keys', key+'@example.invalid')
            result = subprocess.run(['bash', ROOT/'scripts/release-evidence.sh', mode, role],
                                    env={**env, ('PUBLIC_KEY' if mode == 'seal' else 'PRIVATE_KEY'): exported},
                                    cwd=root, capture_output=True)
            self.assertEqual(result.stdout + result.stderr, b'')
            return result.returncode
        evidence = root/'release-evidence'
        evidence.mkdir()
        (evidence/'diagnostic').write_text('PRIVATE_FIXTURE')
        package = 'm2t-1.2.3.tar.gz'
        archive = self.candidate('1.2.3')[0][0]
        (evidence/package).write_bytes(archive)
        for kind in (*release.dist.RUNNERS, 'search'):
            (root/'release-images'/kind).mkdir(parents=True)
            (root/'release-images'/kind/'index.json').write_text('PRIVATE_FIXTURE')
        for role, directory in [('package', evidence), ('images', root/'release-images')]:
            self.assertEqual(run('seal', role, role), 0)
            sealed = root/(role+'.gpg')
            self.assertNotIn(b'PRIVATE_FIXTURE', sealed.read_bytes())
            directory.rename(root/role)
            self.assertNotEqual(run('recover', role, 'package' if role == 'images' else 'images'), 0)
            self.assertFalse(directory.exists())
            self.assertEqual(run('recover', role, role), 0)
        self.assertEqual(list(evidence.iterdir()), [evidence/package])
        self.assertEqual((evidence/package).read_bytes(), archive)
        for kind in release.dist.RUNNERS:
            self.assertEqual((root/'release-images'/kind/'index.json').read_text(), 'PRIVATE_FIXTURE')

    def test_wrong_search_recipe_or_digest_cannot_match_labels(self):
        labels = {'m2t.search.image': SEARCH, 'm2t.search.recipe': '3.10.0-m2t.1'}
        for mismatch in ({'m2t.search.image': RUNNER}, {'m2t.search.recipe': '3.10.0-m2t.2'}):
            with mock.patch.object(release, 'image_labels', return_value=dict(labels, **mismatch)):
                with self.assertRaisesRegex(ValueError, 'conflicting content'):
                    release.check_labels(RUNNER, labels)

    def candidate(self, version):
        identity = release.dist.identity(version, SHA, RUNNER, SEARCH)
        data = release.package_release.archive(identity, resources(), runners(RUNNER))
        return (data, identity), dict(identity, search_index=SEARCH_INDEX, package_sha256=release.dist.sha256(data),
                                      recipe=(ROOT/release.RECIPE/'recipe-version').read_text().strip(),
                                      runner_runtime=RUNNER, search_config=CHECKSUM, runner_config=CHECKSUM,
                                      **variant_evidence())

    def test_anonymous_pulls_require_every_platform(self):
        pair = variant_evidence() | {'search': SEARCH}
        with mock.patch.object(subprocess, 'run') as pull, \
                mock.patch.object(subprocess, 'check_output', return_value='linux/amd64') as platform:
            release.anonymous(pair)
            self.assertCountEqual([call.args[0][-1] for call in pull.call_args_list],
                                  [SEARCH, *runners(RUNNER).values(), *release.dist.UPSTREAM.values()])
            platform.return_value = 'linux/arm64'
            with self.assertRaises(ValueError):
                release.anonymous(pair)

    def test_immutable_labels_and_both_tags_required(self):
        _, pair = self.candidate(RC)
        tags = {release.RUNNER+':'+RC: RUNNER, release.RUNNER+':sha-aaaaaaa': RUNNER}
        labels = release.runner_labels('php84', RC, SHA, pair['recipe'], SEARCH)
        with mock.patch.object(release, 'current_release', return_value=(RC, SHA)), \
                mock.patch.object(release, 'resolve', side_effect=tags.get), \
                mock.patch.object(release, 'image_labels', return_value=labels):
            for mapping in (tags, labels):
                for key in mapping:
                    with mock.patch.dict(mapping, {key: OTHER}), self.assertRaises(ValueError):
                        release.immutable(pair)

    def test_only_proved_archive_and_public_record(self):
        for version in (STABLE, RC):
            candidate, pair = self.candidate(version)
            with mock.patch.object(release, 'candidate', return_value=candidate):
                result = release.assets(pair)
                self.assertEqual(set(result), {f'm2t-{version}.tar.gz','m2t-release.json'})
                self.assertEqual(result[f'm2t-{version}.tar.gz'], candidate[0])
                self.assertEqual(release.dist.approved_pair(result['m2t-release.json'], version, SHA,
                                                             len(candidate[0]), pair['package_sha256']), candidate[1])
                with mock.patch.dict(pair, package_sha256='0'*64), self.assertRaises(ValueError):
                    release.assets(pair)


class AuthorityTest(ReleaseScenario):
    def setUp(self):
        super().setUp()
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        ref = 'refs/tags/v1.0.0'
        os.environ.update(GITHUB_EVENT_PATH='event', GITHUB_REF=ref, GITHUB_REPOSITORY=gate.REPO,
                          GITHUB_SHA=SHA, GITHUB_WORKFLOW_SHA=SHA, GITHUB_REF_PROTECTED='true',
                          GITHUB_EVENT_NAME='push', GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1',
                          GITHUB_WORKFLOW_REF=f'{gate.REPO}/.github/workflows/runner-image.yml@{ref}',
                          M2T_RELEASE_MODE='tag-v1', M2T_RELEASE_TOOLS='{}',
                          M2T_FIXTURE_DIGEST=artifacts.fingerprint([artifacts.FIXTURE, SHA]))
        self.event = dict(repository=dict(full_name=gate.REPO), ref=ref, created=True, deleted=False,
                          forced=False, before='0'*40, after=SHA)
        Path('event').write_text(json.dumps(self.event))
        self.ref = dict(ref=ref, object=dict(type='commit', sha=SHA))
        self.remote['git/ref/tags/v1.0.0'] = self.ref
        self.enterContext(mock.patch.object(gate, 'read', self.transport))
        self.enterContext(mock.patch.object(subprocess, 'check_output', return_value=SHA))

    def test_creation_only_and_fork_to_main(self):
        gate.context('1.0.0', SHA, 123)
        for change in [dict(GITHUB_REPOSITORY='fork/m2t', GITHUB_REF='refs/heads/topic'),
                       dict(GITHUB_REPOSITORY='fork/m2t'), dict(GITHUB_EVENT_NAME='pull_request'),
                       dict(GITHUB_REF='refs/heads/main'), dict(GITHUB_EVENT_NAME='workflow_dispatch'),
                       dict(GITHUB_REF_PROTECTED='false'), dict(GITHUB_WORKFLOW_SHA='b'*40),
                       dict(GITHUB_WORKFLOW_REF='other'), dict(GITHUB_SHA='c'*40),
                       dict(M2T_RELEASE_MODE='combined-v1'), dict(M2T_RELEASE_MODE=''),
                       dict(GITHUB_REF='refs/tags/v0.3.0'), dict(GITHUB_REF='refs/tags/v01.0.0')]:
            with self.subTest(change=change), mock.patch.dict(os.environ, change), self.assertRaises(ValueError):
                workflow.run(release, 'publish')
        for change in [dict(created=False), dict(deleted=True), dict(forced=True), dict(after='b'*40),
                       dict(before=SHA), dict(ref='refs/heads/main'), dict(repository=dict(full_name='fork/m2t'))]:
            Path('event').write_text(json.dumps(dict(self.event, **change)))
            with self.assertRaises(ValueError):
                workflow.run(release, 'publish')
        self.assertFalse(self.effects)

    def test_annotated_tag_and_movement_between_copies(self):
        oid = 'b'*40
        self.remote['git/tags/'+oid] = dict(sha=oid, tag='v1.0.0', object=self.ref['object'])
        self.ref['object'] = dict(type='tag', sha=oid)
        ctx = gate.context('1.0.0', SHA, 123)
        self.assertEqual(ctx['target'], oid)
        manifest = dict(context=ctx, builder=1, pair=dict(revision=SHA),
                        artifacts=dict(package=dict(id=1), images=dict(id=2)))
        os.environ.update(BUILD=json.dumps(manifest), BUILD_DIGEST=artifacts.fingerprint(manifest))
        def publish(pair, guard):
            guard()
            self.effects.append('first copy')
            self.remote['git/tags/'+oid]['object']['sha'] = 'c'*40
            guard()
            self.fail('second copy after moved tag')
        with mock.patch.object(artifacts, 'metadata', return_value={}), mock.patch.object(workflow, 'tools'), \
                mock.patch.object(workflow, 'recover'), mock.patch.object(release, 'publish', publish), \
                self.assertRaises(ValueError):
            workflow.run(release, 'publish')
        self.assertEqual(self.effects, ['first copy'])

    def test_successful_producer_cannot_be_replaced_on_rerun(self):
        job = dict(name='build', conclusion='failure')
        self.remote['actions/runs/123/attempts/1/jobs?per_page=100'] = dict(total_count=1, jobs=[job])
        gate.allow_build(123, 2)
        job['conclusion'] = 'success'
        with self.assertRaises(ValueError):
            gate.allow_build(123, 2)


class DeliveryTest(ReleaseScenario):
    def setUp(self):
        super().setUp()
        self.data = {'m2t-1.0.0.tar.gz': b'archive', 'm2t-release.json': b'approval'}
        self.rows = []
        self.latest = None
        self.assets = []
        self.tags = {}
        self.enterContext(mock.patch.object(delivery,'read',self.read))
        self.resolve = self.enterContext(mock.patch.object(release,'resolve',side_effect=self.tags.get))
        self.enterContext(mock.patch.object(release,'image_labels',
                                           return_value={'org.opencontainers.image.version': '0.2.0'}))
        self.copy = self.enterContext(mock.patch.object(subprocess,'run',side_effect=self.alias))

    def read(self,path,**kwargs):
        if path == 'releases/latest':
            if self.latest is None:
                raise urllib.error.HTTPError(path,404,'absent',{},None)
            return dict({'draft':False,'prerelease':False},**deepcopy(self.latest))
        if path.startswith('releases?'):
            return deepcopy(self.rows)
        if path.startswith('releases/assets/'):
            return io.BytesIO(self.data[self.assets[int(path.split('/')[-1])]['name']])
        if path.startswith('releases/1/assets?'):
            return self.assets
        return self.remote[path]

    def put(self,path,method,data):
        self.effects.append((path,method,data))
        if path == 'releases':
            self.rows.append(dict(data, id=1, name='Notes', body='preserve me'))
            return deepcopy(self.rows[0])
        if method == 'PATCH':
            self.rows[0].update(data)
            if data['make_latest']=='true':
                self.latest = self.rows[0]
        else:
            self.assets.append(dict(id=len(self.assets), name=path.split('=')[1], size=len(data),
                                    digest='sha256:'+release.dist.sha256(data), state='uploaded'))

    def alias(self,cmd,check):
        self.tags[cmd[-2]] = cmd[-1]

    def finish(self,version='1.0.0'):
        number = delivery.complete(release,version,SHA,RUNNER,self.data,self.put)
        delivery.promote(release,version,RUNNER,number,lambda: None)

    def test_stable_release_aliases_and_repeat(self):
        self.tags[LATEST] = OTHER
        self.finish()
        self.assertEqual(self.tags, {release.RUNNER+':1.0':RUNNER,LATEST:RUNNER})
        self.assertEqual(self.latest['body'],'preserve me')
        self.assertEqual(self.latest['make_latest'],'true')
        self.assertEqual(self.copy.call_count,2)
        self.assertEqual(len(self.effects),4)
        self.finish()
        self.assertEqual((self.copy.call_count,len(self.effects)),(2,4))

    def test_latest_download_count_can_change_during_readback(self):
        self.finish()
        self.latest['assets'] = [{'download_count':1}]
        def read(path, **kwargs):
            self.latest['assets'][0]['download_count'] += 1
            return self.read(path, **kwargs)
        with mock.patch.object(delivery,'read',read):
            self.finish()
        self.assertGreater(self.latest['assets'][0]['download_count'],2)
        self.assertEqual(len(self.effects),4)

    def test_draft_wrong_revision_or_target_drift(self):
        self.rows.append(dict(tag_name='v1.0.0',id=1,draft=True,body='notes',name='draft',target_commitish='B'*40))
        with self.assertRaises(ValueError):
            self.finish()
        self.assertEqual(self.effects,[])
        self.rows[0]['target_commitish']=SHA.upper()
        def change_after_upload(path,method,data):
            self.put(path,method,data)
            self.rows[0]['target_commitish']='b'*40
        with self.assertRaises(ValueError):
            delivery.complete(release,'1.0.0',SHA,RUNNER,self.data,change_after_upload)
        self.assertEqual(len(self.effects),1)
        self.assertIsNone(self.latest)

    def test_prerelease_never_reads_channels(self):
        with mock.patch.object(delivery,'latest',side_effect=AssertionError):
            self.finish(RC)
        self.resolve.assert_not_called()
        self.assertEqual(self.rows[0]['make_latest'],'false')
        self.assertTrue(self.rows[0]['prerelease'])

    def test_newer_either_channel_freezes_both(self):
        self.latest = dict(id=3,tag_name='v1.10.0')
        self.finish('1.2.0')
        self.assertEqual(self.latest['id'],3)
        self.assertEqual(self.rows[0]['make_latest'],'false')
        self.copy.assert_not_called()
        self.latest = None
        self.tags[LATEST] = OTHER
        with mock.patch.object(release,'image_labels',return_value={'org.opencontainers.image.version':'1.11.0'}):
            self.finish('1.2.0')
        self.copy.assert_not_called()

    def test_alias_conflict_and_missing_readback(self):
        self.tags[LATEST] = OTHER
        with mock.patch.object(release,'image_labels',return_value={'org.opencontainers.image.version':'1.0.0'}), \
                self.assertRaises(ValueError):
            self.finish()
        self.assertFalse(self.effects)
        self.copy.side_effect = None
        with self.assertRaisesRegex(ValueError,'alias does not resolve'):
            self.finish()
        self.copy.side_effect = self.alias
        self.finish()
        self.assertEqual(len(self.effects),4)

    def test_interrupted_draft_and_conflict(self):
        def stop(path,method,data):
            if len(self.assets)==1:
                raise OSError
            return self.put(path,method,data)
        with self.assertRaises(OSError):
            delivery.complete(release,'1.0.0',SHA,RUNNER,self.data,stop)
        self.assertTrue(self.rows[0]['draft'])
        for change in [dict(digest='wrong'),dict(name='extra')]:
            with mock.patch.dict(self.assets[0],change), self.assertRaises(ValueError):
                self.finish()
        self.assertIsNone(self.latest)
        self.finish()
        self.assertEqual(len(self.assets),2)
        self.assertEqual(len(self.rows),1)

    def test_retry_from_immutable_images_requires_fresh_consumer(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        ctx = dict(run=123, revision=SHA, fixture=artifacts.fingerprint([artifacts.FIXTURE, SHA]))
        pair = dict(revision=SHA, runner=RUNNER, search=SEARCH, search_index=SEARCH_INDEX,
                    search_config=CHECKSUM, runner_runtime=RUNNER, runner_config=CHECKSUM,
                    **variant_evidence(),
                    recipe=(ROOT/release.RECIPE/'recipe-version').read_text().strip())
        identity = release.dist.identity('1.0.0', SHA, RUNNER, SEARCH)
        archive = release.package_release.archive(identity, resources(), runners(identity['runner']))
        pair['package_sha256'] = release.dist.sha256(archive)
        Path('release-evidence').mkdir()
        Path('release-evidence/m2t-1.0.0.tar.gz').write_bytes(archive)
        Path('release-evidence/pair.json').write_text(json.dumps(pair))
        Path('consumer-evidence').mkdir()
        os.environ.update(GITHUB_ENV='env', GITHUB_STEP_SUMMARY='summary', GITHUB_RUN_ID='123',
                          GITHUB_RUN_ATTEMPT='1', EXPECTED_CONTEXT=artifacts.fingerprint(ctx),
                          PACKAGE_ID='1', IMAGES_ID='2', M2T_FIXTURE_REVISION=SHA, GH_TOKEN='private-token')
        self.enterContext(mock.patch.object(release, 'current_release', return_value=('1.0.0', SHA)))
        self.enterContext(mock.patch.object(gate, 'context', return_value=ctx))
        self.enterContext(mock.patch.object(workflow, 'tools'))
        recovered = self.enterContext(mock.patch.object(workflow, 'recover'))
        self.enterContext(mock.patch.object(artifacts, 'metadata', side_effect=lambda role, n, *args: dict(id=n)))
        for role in artifacts.INPUTS:
            Path(role+'.gpg').write_bytes(role.encode())
        self.enterContext(mock.patch.object(release, 'output', side_effect=lambda k,v: os.environ.update({k.upper():str(v)})))
        self.enterContext(mock.patch.object(delivery, 'write', side_effect=lambda p,m,d,t: self.put(p,m,d)))
        self.enterContext(mock.patch.object(release, 'search_manifest', return_value=(SEARCH, {}, {})))
        self.enterContext(mock.patch.object(release, 'immutable'))
        layouts = staged_images(pair, '1.0.0')
        anonymous = self.enterContext(mock.patch.object(release, 'anonymous'))
        self.enterContext(mock.patch.object(release, 'local_image', side_effect=lambda kind, repo: layouts[kind]))
        self.data = release.assets(pair)
        workflow.run(release, 'seal-build')
        os.environ['BUILD_DIGEST'] = os.environ['DIGEST']
        original = workflow.value('BUILD')
        self.assertEqual(original['builder'], 1)
        self.assertEqual({k: v['id'] for k, v in original['artifacts'].items()}, {'package': 1, 'images': 2})
        prepare = self.enterContext(mock.patch.object(release, 'prepare'))

        def stage(action, *roles):
            start = recovered.call_count
            workflow.run(release, action)
            self.assertEqual(recovered.call_args_list[start:], [mock.call(original, role) for role in roles])

        self.tags[release.SEARCH+':'+pair['recipe']] = SEARCH_INDEX
        stage('publish', 'package', 'images')
        self.assertEqual(self.copy.call_count, 9)  # three runner indexes plus two tags each
        stage('consumer', 'package')
        proof = dict(pair, fixture=SHA, search_image=CHECKSUM, runner_image=CHECKSUM, runner_container='runner',
                     sandbox='release-123-1',
                     passing_search_cases=[], junit=CHECKSUM, run_id='private-id', search_container='container')
        path = Path('consumer-evidence/proof.json')
        path.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            workflow.run(release, 'receipt')
        self.assertNotIn('RECEIPT', os.environ)
        self.assertFalse(self.effects)
        self.assertNotIn(LATEST, self.tags)
        os.environ['GITHUB_RUN_ATTEMPT'] = '2'
        with mock.patch.dict(self.tags, {release.RUNNER+':1.0.0': OTHER}), self.assertRaises(ValueError):
            workflow.run(release, 'publish')
        stage('publish', 'package', 'images')
        self.assertEqual(self.copy.call_count, 9)
        self.assertTrue(all(call.args[0]['builder'] == 1 for call in recovered.call_args_list))
        stage('consumer', 'package')
        path.write_text(json.dumps(dict(proof, passing_search_cases=['testSearch'], sandbox='release-123-2')))
        workflow.run(release, 'receipt')
        with mock.patch.dict(os.environ, GITHUB_RUN_ATTEMPT='3'):
            for action in ('complete', 'promote'):
                with self.assertRaises(ValueError):
                    workflow.run(release, action)
        self.assertFalse(self.effects)
        with mock.patch.object(release, 'anonymous', side_effect=ValueError), self.assertRaises(ValueError):
            workflow.run(release, 'complete')
        self.assertFalse(self.effects)
        stage('complete', 'package')
        anonymous.assert_called_once_with(pair)
        os.environ['RELEASE_ID'] = os.environ['NUMBER']
        stage('promote')
        prepare.assert_not_called()
        self.assertEqual(len(self.effects), 4)  # one draft, two uploads and publication
        self.assertEqual(self.copy.call_count, 11)  # only the two default channel aliases added
        self.assertEqual(len(self.assets), 2)
        self.assertEqual(self.tags[LATEST], RUNNER)
        self.assertEqual(self.latest['body'], 'preserve me')
        for secret in ('private-token', 'private-id', 'testSearch', 'container'):
            self.assertNotIn(secret, Path('summary').read_text() + os.environ['OBSERVATIONS'])

    def test_live_observations_and_proof_binding(self):
        pair = dict(revision=SHA,runner=RUNNER,search=SEARCH,search_config=CHECKSUM,runner_config=CHECKSUM,
                    runner_runtime=release.RUNNER + '@sha256:' + '6'*64)
        manifest = dict(pair=pair,context=dict(run=123,revision=SHA,fixture=artifacts.fingerprint([artifacts.FIXTURE,SHA])))
        proof = dict(pair,fixture=SHA,search_image=CHECKSUM,sandbox='release-123-2',passing_search_cases=['testSearch'],
                     junit=CHECKSUM,run_id='run-id',search_container='container',
                     runner_image=CHECKSUM,runner_container='runner')
        evidence = workflow.observe(proof, manifest, 2)
        with mock.patch.dict(proof, runner_image=RUNNER.split('@')[1], search_image=SEARCH.split('@')[1]):
            self.assertNotEqual(evidence, workflow.observe(proof, manifest, 2))
        for change in [dict(fixture='f'*40),dict(search_image=OTHER),dict(runner_image=OTHER),
                       dict(passing_search_cases=[]),dict(sandbox='release-123-1')]:
            with mock.patch.dict(proof,change),self.assertRaises(ValueError):
                workflow.observe(proof,manifest,2)
        original = workflow.receipt(manifest, 2, evidence)
        self.assertNotEqual(original, workflow.receipt(manifest, 3, evidence))
        self.assertNotEqual(original, workflow.receipt(dict(manifest, builder=2), 2, evidence))


class ConsumerSearchTest(TestCase):
    def setUp(self):
        self.run_id = 'run-20261130T222512Z-b44398b1'
        self.fixture = '/ci/pinned-fixture'
        self.sandbox = 'release-46525057248-1'
        self.test_path = 'dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php'
        self.cid = 'c' * 64
        self.image = 'sha256:' + 'f' * 64
        self.runner_image = 'sha256:' + 'a' * 64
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
            'environment': {'runner_image': RUNNER, 'runner_image_id': self.runner_image, 'search': {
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
        self.runner = deepcopy(self.container)
        self.runner.update(Id='d'*64, Image=self.runner_image)
        self.runner['Config']['Labels']['com.docker.compose.service'] = 'runner'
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
        for name, data in [('composer.json', '{"name":"magento/magento2ce","version":"2.4.9"}'),
                           ('composer.lock', '{"packages":[]}'), ('app/bootstrap.php', '<?php'),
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
        docker = root.parent / 'docker'
        shutil.copyfile(ROOT / 'tests/cli/init-docker.py', docker)
        docker.chmod(0o755)
        env = dict(os.environ, HOME=str(root.parent), PATH=str(root.parent) + os.pathsep + os.environ['PATH'])
        subprocess.run([ROOT / 'bin/m2t', '--worktree', root, 'init', '--json'], env=env,
                       capture_output=True, check=True)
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
        if args[:3] == ('docker', 'image', 'inspect') and args[-1] not in getattr(self, 'store', {RUNNER, SEARCH}):
            raise subprocess.CalledProcessError(1, args)
        responses = {
            ('m2t', 'runs', '--json', '--limit', '2', '--tag', f'workflow_run={self.sandbox}'):
                {'runs': [{'run_id': self.run_id}]},
            ('m2t', 'runs', 'show', self.run_id, '--json'): self.record,
            ('m2t', 'runs', 'verify', self.run_id): '',
            ('docker', 'container', 'inspect', self.cid): [self.container],
            ('docker', 'image', 'inspect', '--format', '{{.Id}}', SEARCH): self.published,
            ('docker', 'ps', '--no-trunc', '-q', '--filter', 'label=com.docker.compose.project=expected',
             '--filter', 'label=com.docker.compose.service=runner'): self.runner['Id'],
            ('docker', 'container', 'inspect', self.runner['Id']): [self.runner],
            ('docker', 'image', 'inspect', '--format', '{{.Id}}', RUNNER): self.runner_image,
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
        with mock.patch.dict(self.runner, Image=self.image), self.assertRaisesRegex(SystemExit, 'runner container image ID'):
            self.verify()
        self.published = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(SystemExit, 'search container image ID does not match the published digest$'):
            self.verify()

    def test_installed_pair_before_or_after_acquisition(self):
        self.enterContext(mock.patch.object(Path, 'home', return_value=self.junit.parent))
        base = self.junit.parent / 'data/m2t'
        root = base / 'versions' / (SHA + '-' + RUNNER.split(':')[-1])
        root.mkdir(parents=True)
        (base/'active').symlink_to(root.relative_to(base))
        files = {root/'runner-image': RUNNER + '\n', root/'search-image': SEARCH + '\n',
                 root/'manifest.json': json.dumps(dict(revision=SHA, image=RUNNER,
                                                       search=dict(image=SEARCH), package_sha256=CHECKSUM)),
                 root/release.dist.CATALOG: json.dumps(release.dist.catalog(
                     release.dist.identity(RC, SHA, RUNNER, SEARCH), runners(RUNNER)))}
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        for acquire_at_init in (True, False):
            with self.subTest(deferred=acquire_at_init):
                self.store = set() if acquire_at_init else {RUNNER, SEARCH}
                consumer_search.installed_pair(SHA, RUNNER, SEARCH, CHECKSUM)
                if acquire_at_init:
                    with self.assertRaisesRegex(SystemExit, 'cannot inspect the published search digest'):
                        self.verify()
                    self.store.update([RUNNER, SEARCH])
                self.assertEqual(self.verify()['runner_image'], self.runner_image)
        (root/'runner-image').write_text(OTHER + '\n')
        with self.assertRaisesRegex(SystemExit, 'installed digest mismatch'):
            consumer_search.installed_pair(SHA, RUNNER, SEARCH, CHECKSUM)
        (base/'active').unlink()
        (base/'active').symlink_to(self.junit.parent)
        with self.assertRaisesRegex(SystemExit, 'installed version mismatch'):
            consumer_search.installed_pair(SHA, RUNNER, SEARCH, CHECKSUM)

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
            return {'digest': 'sha256:' + digest, 'size': len(data)}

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
        real_image = release.local_image
        for kind in ('php83', 'php84', 'php85', 'search'):
            for predicate in ('SPDX', 'SLSA'):
                for case, subjects in cases.items():
                    self.layout(layouts / kind, SEARCH if kind == 'search' else RUNNER, predicate, subjects)
                    pair = dict(runner=RUNNER, search=SEARCH, search_index=SEARCH_INDEX, package_sha256=CHECKSUM,
                                recipe='test', search_config=CHECKSUM, **variant_evidence())
                    staged = staged_images(pair, '1.2.3')
                    def load(name, repo):
                        return real_image(name, repo) if name == kind else staged[name]
                    with self.subTest(kind=kind, predicate=predicate, case=case), \
                            mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                            mock.patch.object(release, 'candidate', return_value=(b'', {})), \
                            mock.patch.object(release, 'checked_package'), \
                            mock.patch.object(release, 'local_image', side_effect=load), \
                            mock.patch.object(release, 'LAYOUTS', layouts), \
                            mock.patch.object(release.subprocess, 'run') as registry:
                        with self.assertRaisesRegex(ValueError, 'subject'):
                            release.publish(pair, mock.Mock())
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
