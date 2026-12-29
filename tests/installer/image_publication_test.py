"""Guard tag-only publication and exercise digest conflicts without registry writes."""

import hashlib
import base64
import importlib.util
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import time
import tarfile
import urllib.request
import io
import zipfile
from contextlib import chdir
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
from package_test import resources

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("release_images", ROOT / "scripts/release-images.py")
release = importlib.util.module_from_spec(loader)
loader.loader.exec_module(release)
import release_qualification as qualify
import release_artifacts as artifacts
import release_gate as gate
import release_workflow as workflow
import release_delivery as delivery
import rehearse_release as rehearsal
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


class ReleaseScenario(TestCase):
    """No network, registry or real credentials in simulated deliveries."""
    def setUp(self):
        self.effects = []
        self.enterContext(mock.patch.dict(os.environ, {}, clear=True))
        self.enterContext(mock.patch.object(urllib.request.OpenerDirector, 'open',
                                            side_effect=AssertionError('unexpected HTTP')))
        self.enterContext(mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('unexpected CLI')))
        self.policy = dict(environment=42, reviewer=17, fixture=SHA, baseline=CHECKSUM)
        self.review = dict(state='approved', comment='code', user={'id': 17},
                           environments=[{'id': 42, 'name': 'release'}])
        self.artifact = dict(id=4, expired=False, digest='sha256:' + CHECKSUM,
                             workflow_run=dict(id=123, head_sha=SHA), size_in_bytes=50)
        self.exception = dict(owner='maintainer', rationale='vendor review', evidence='private:123',
                              expires=int(time.time()) + 7200, decision='allow')
        self.remote = {}

    def transport(self, path, method='GET', data=None, **kwargs):
        if method != 'GET':
            self.effects.append((method, path, data))
        return self.remote[path]


class QualificationTest(ReleaseScenario):
    def setUp(self):
        super().setUp()
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.component = dict(binary='php', version='8', source='php-src', source_version='8',
                              license='MIT', notice='LICENSE', notice_sha256=CHECKSUM,
                              modifications='custom', privacy=True, redistribution=True,
                              materials={k: [k] for k in ('notice', 'source', 'patch', 'build', 'instructions')})
        self.now = int(time.time())
        self.iso = datetime.fromtimestamp(self.now, timezone.utc).isoformat()
        self.scanner = dict(Version='0.70.0', VulnerabilityDB=dict(Version=2, UpdatedAt=self.iso))
        self.report = dict(CreatedAt=self.iso, Metadata=dict(ImageID=CHECKSUM),
                           Results=[dict(Packages=[dict(Name='php', Version='8')], Licenses=[dict(Name='MIT')],
                                         Vulnerabilities=[dict(Severity='LOW', FixedVersion='9')])])
        self.image = mock.Mock(config_digest=CHECKSUM, sbom=dict(packages=[dict(name='php', versionInfo='8')]),
                               provenance=dict(SLSA=dict(builder=dict(id='trusted'), buildType='buildkit',
                                                         materials=[dict(uri='base', digest={'sha256': CHECKSUM})])))
        self.coverage = dict(database_schema=2, components=[self.component], decisions={})

    def assess(self):
        return qualify.reconcile(self.image, self.report, self.scanner, ['layer'], {'LICENSE': CHECKSUM},
                                 self.coverage, self.now)[0]

    def test_only_known_clock_fields_are_volatile(self):
        def digest(path, data):
            return qualify.content_digest(Path(path), io.BytesIO(data), len(data))
        for path, row in [('var/log/apt/history.log', b'Start-Date: 2026-12-29  00:32:32\n'),
                          ('var/log/apt/term.log', b'Log ended: 2026-12-29  00:32:32\n'),
                          ('var/log/dpkg.log', b'2026-12-29 00:32:32 install fixture 1.0\n'),
                          ('var/log/alternatives.log', b'update-alternatives 2026-12-29 00:32:32: link foo\n'),
                          ('etc/shadow', b'm2t:!:20532:0:99999:7:::\n')]:
            newer = row.replace(b'32', b'33')
            self.assertEqual(digest(path,row),digest(path,newer))
            self.assertNotEqual(digest(path,row),digest(path,newer+b'new content'))
            self.assertNotEqual(digest(path,row+b'\0'),digest(path,newer+b'\0'))
            self.assertNotEqual(digest('usr/bin/program',row),digest('usr/bin/program',newer))

    def test_aggregate_comparison_never_prints_component_or_decision_data(self):
        self.coverage.update(previous=dict(components=[dict(self.component, version='7'),
                                                      dict(self.component,binary='PRIVATE_FIXTURE')],
                                           decisions={'old':self.exception}),
                             decisions={'new':self.exception})
        changes = qualify.comparison(self.coverage,'new')
        self.assertEqual(changes['components'],dict(added=0,changed=1,removed=1))
        self.assertEqual(changes['decisions'],dict(added=1,changed=0,removed=1))
        result = workflow.change_summary(dict(runner=changes,search=changes))
        self.assertIn('runner | 0 / 1 / 1 | 1 / 0 / 1',result)
        for private in ('php','PRIVATE_FIXTURE',self.exception['rationale'],self.exception['owner']):
            self.assertNotIn(private,result)

    def test_only_enumerated_regular_oci_blobs_can_supply_layers_and_evidence(self):
        blobs = Path('release-images/runner/blobs/sha256')
        blobs.mkdir(parents=True)
        qualify.EVIDENCE.mkdir()
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as layer:
            item = tarfile.TarInfo('LICENSE')
            item.size = 3
            layer.addfile(item, io.BytesIO(b'MIT'))
        key = qualify.sha256(stream.getvalue())
        archive = blobs / key
        archive.write_bytes(stream.getvalue())
        manifest = blobs / ('1' * 64)
        self.image.runtime = RUNNER
        valid = 'sha256:' + key
        for bad in ('sha256:../outside', 'sha256:/outside', 'sha512:' + key, valid + '\n',
                    valid[:-1], valid.upper(), 'sha256:' + '0'*64, None):
            with self.subTest(digest=bad):
                self.image.runtime = release.RUNNER + '@' + bad if bad else bad
                with self.assertRaises(ValueError):
                    qualify.layers('runner', self.image)
                self.image.runtime = RUNNER
                manifest.write_bytes(qualify.canonical(dict(layers=[dict(digest=bad)])))
                with self.assertRaises(ValueError):
                    qualify.layers('runner', self.image)
        manifest.write_bytes(qualify.canonical(dict(layers=[dict(digest=valid)])))
        for path in (manifest, archive, blobs):
            saved = path.rename('saved')
            path.symlink_to(saved.absolute())
            with self.assertRaises(ValueError):
                qualify.layers('runner', self.image)
            path.unlink()
            saved.rename(path)
        evidence = qualify.EVIDENCE / f'runner-{key}.json'
        evidence.symlink_to(Path('outside').absolute())
        with self.assertRaises(ValueError):
            qualify.layers('runner', self.image)
        self.assertFalse(Path('outside').exists())
        evidence.unlink()
        inventory, visible = qualify.layers('runner', self.image)
        self.assertEqual(visible, {'LICENSE': qualify.sha256(b'MIT')})
        self.assertEqual(inventory, [qualify.sha256(evidence.read_bytes())])

    def test_whiteouts_hide_notices_but_cannot_hide_modified_history(self):
        blobs = Path('release-images/runner/blobs/sha256')
        blobs.mkdir(parents=True)
        qualify.EVIDENCE.mkdir()
        self.image.runtime = RUNNER

        def inventory(content, mtime):
            descriptors = []
            for name, data in [('LICENSE', content), ('.wh.LICENSE', b'')]:
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w') as layer:
                    item = tarfile.TarInfo(name)
                    item.size, item.mtime = len(data), mtime
                    layer.addfile(item, io.BytesIO(data))
                key = qualify.sha256(stream.getvalue())
                (blobs/key).write_bytes(stream.getvalue())
                descriptors.append(dict(digest='sha256:'+key))
            (blobs/RUNNER.split(':')[-1]).write_text(json.dumps(dict(layers=descriptors)))
            return qualify.layers('runner',self.image)

        original, visible = inventory(b'old',1)
        self.assertNotIn('LICENSE', visible)
        self.assertEqual(original, inventory(b'old',2)[0])
        self.assertNotEqual(original, inventory(b'new',2)[0])

    def test_independent_risk_and_freshness(self):
        with self.assertRaisesRegex(ValueError, 'new inventory'):
            self.assess()
        key = qualify.fingerprint(qualify.risk_record(self.image, self.report['Results'], self.scanner,
                                                      ['layer'], [self.component]))
        self.coverage['decisions'][key] = self.exception
        self.assertGreater(self.assess(), self.now)
        self.report['Results'][0]['Packages'][0]['Layer'] = {'Digest': 'different-build'}
        self.image.sbom['packages'].append(dict(primaryPackagePurpose='CONTAINER', versionInfo='1.2.3'))
        self.assertGreater(self.assess(), self.now)
        for target, change in [(self.exception, dict(expires=self.now)), (self.component, dict(license='unknown')),
                               (self.report['Metadata'], dict(ImageID=OTHER)),
                               (self.report, dict(CreatedAt='2020-01-01T00:00:00Z')),
                               (self.report['Results'][0]['Vulnerabilities'][0], dict(FixedVersion='10')),
                               (self.scanner, dict(Version='other'))]:
            with self.subTest(change=change), mock.patch.dict(target, change), self.assertRaises(ValueError):
                self.assess()
        with self.assertRaises(ValueError):
            qualify.signed_baseline(b'{}', 'bogus', '', CHECKSUM)

    def test_recipient_materials_and_capacity(self):
        qualify.terms(self.component)
        with mock.patch.dict(self.component['materials'], patch=[]), self.assertRaises(ValueError):
            qualify.terms(self.component)
        files = {k: dict(public=True, size=3, sha256=qualify.sha256(b'abc'), url=k)
                 for k in self.component['materials']}
        policy = dict(expires=self.now+500, runner=self.coverage, search=self.coverage, files=files,
                      retention=dict(until=self.now+10**9, owner='alice', repository_limit=10000))
        with mock.patch.object(qualify, 'CHUNK', 2048):
            digest = qualify.bundle(policy, lambda url, size: b'abc')
        self.assertEqual(qualify.sha256(Path('recipient/index.json').read_bytes()), digest)
        Path('recipient').rename('previous')
        with mock.patch.object(qualify, 'LIMIT', 15), self.assertRaises(ValueError):
            qualify.bundle(policy, lambda url, size: b'abc')  # Index also counts.

    def test_frozen_run_artifacts_and_reused_minimum(self):
        ctx = dict(run=123, revision=SHA)
        ids = {}
        for number, role in enumerate(artifacts.ROLES, 1):
            ids[role] = number
            Path(role+'.gpg').write_bytes(b'sealed')
            data = io.BytesIO()
            with zipfile.ZipFile(data, 'w') as z:
                z.writestr(role+'.gpg', b'sealed')
            raw = data.getvalue()
            path = f'actions/artifacts/{number}'
            self.remote[path] = dict(self.artifact, id=number, name=f'{role}-123-1',
                                     digest='sha256:'+qualify.sha256(raw), size_in_bytes=len(raw),
                                     expires_at='2099-01-01T00:00:00Z')
            self.remote[path+'/zip'] = io.BytesIO(raw)
        pair = dict(revision=SHA, search_revision='b'*40, search_index=SEARCH_INDEX,
                    search=SEARCH, expires=self.now+1000)
        with mock.patch.object(artifacts, 'read', self.transport):
            build = artifacts.build_record(ctx,1,dict(pair),ids)
            m = artifacts.freeze(ctx, 1, pair, ids, build)
            digest = qualify.fingerprint(m)
            artifacts.validate(m, digest, ctx, 2)
            Path('images.gpg').unlink()
            artifacts.recover('images', m['artifacts']['images'])
            self.assertEqual(Path('images.gpg').read_bytes(), b'sealed')
            for obj, change in [(pair, dict(search_revision=SHA)), (pair, dict(search_index=SEARCH)),
                                (m, dict(producer=2)), (self.remote['actions/artifacts/1'], dict(expired=True)),
                                (self.remote['actions/artifacts/2'], dict(id=3))]:
                with mock.patch.dict(obj, change), self.assertRaises(ValueError):
                    artifacts.validate(m, digest, ctx, 2)
            self.remote['actions/artifacts/2/zip'] = io.BytesIO(b'swapped')
            with self.assertRaises(ValueError):
                artifacts.recover('images', m['artifacts']['images'])

    def test_corrected_baseline_reuses_build_but_cannot_reuse_decision(self):
        ctx = dict(run=123,revision=SHA,baseline=CHECKSUM,policy='original')
        updated = dict(ctx,baseline='0'*64,policy='new')
        policy = dict(tools={'buildkit':'pinned'},anchor='signer')
        identity = artifacts.build_context(ctx,policy)
        pair = dict(revision=SHA,runner=RUNNER,search=SEARCH,package_sha256=CHECKSUM)
        ids = dict(package=1,images=2,sources=3,diagnostics=4)
        def metadata(role,number,run,revision,attempt):
            self.assertEqual(attempt,1 if role in artifacts.INPUTS else 2)
            return dict(id=number,expires_at='2099-01-01T00:00:00Z')
        with mock.patch.object(artifacts,'metadata',side_effect=metadata):
            for role in ids:
                Path(role+'.gpg').write_bytes(role.encode())
            build = artifacts.build_record(identity,1,pair,ids)
            checksum = qualify.fingerprint(build)
            new_identity = artifacts.build_context(updated,policy)
            artifacts.validate_build(build,checksum,new_identity,2)
            fresh = artifacts.freeze(updated,2,dict(pair,expires=self.now+500),ids,build)
            self.assertEqual((fresh['builder'],fresh['producer']),(1,2))
            self.assertEqual(fresh['artifacts']['images'],build['artifacts']['images'])
            with self.assertRaises(ValueError):
                artifacts.validate(fresh,qualify.fingerprint(fresh),ctx,2)
            with self.assertRaises(ValueError):
                artifacts.freeze(updated,2,dict(pair,runner=OTHER,expires=self.now+500),ids,build)
            with self.assertRaises(ValueError):
                artifacts.validate_build(build,checksum,dict(new_identity,run=555),2)


class ImagePublicationTest(TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.tests = self.workflow.split("\n  preflight:\n")[0]
        import re
        self.jobs = dict(re.findall(r'^  ([\w-]+):\n((?:    .*\n|\n)+)', self.workflow.split('jobs:\n')[1], re.M))
        self.prepare = self.jobs['prepare']
        self.build = self.jobs['build']
        self.consumer = self.jobs['prove-consumer']

    def test_main_pr_and_manual_validation_remain_available(self):
        for trigger in ("branches: [main]", "tags: ['v*']", "  pull_request:", "  workflow_dispatch:"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, self.tests)
        self.assertIn("run: tests/run.sh", self.tests)
        self.assertNotIn('contents: write', self.tests)
        self.assertNotIn('upload-artifact', self.tests)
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

    def test_signed_baseline_anchor_and_independent_digest(self):
        with TemporaryDirectory() as tmp:
            key = Path(tmp, 'test.pem')
            subprocess.run(['openssl','genpkey','-algorithm','RSA','-out',key],check=True,capture_output=True)
            public = subprocess.check_output(['openssl','pkey','-in',key,'-pubout']).decode()
            data = qualify.canonical(dict(schema=1, expires=int(time.time())+600))
            sig = subprocess.check_output(['openssl','dgst','-sha256','-sign',key],input=data)
            signature = base64.b64encode(sig).decode()
            self.assertEqual(qualify.signed_baseline(data,signature,public,qualify.sha256(data)),json.loads(data))
            with self.assertRaises(ValueError):
                qualify.signed_baseline(data,signature,public,CHECKSUM)
            with self.assertRaises(subprocess.CalledProcessError):
                qualify.signed_baseline(data+b' ',signature,public,qualify.sha256(data+b' '))

    def test_candidate_builds_and_checks_search_read_only(self):
        self.assertIn('docker build --platform linux/amd64 -t m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh --checksum-failure', self.tests)
        for write in ('packages: write', 'push: true', 'docker/login-action', 'secrets.', 'docker push '):
            self.assertNotIn(write, self.tests)

    def test_release_permissions_and_order(self):
        self.assertEqual(self.workflow.count('environment: release\n'), 1)
        self.assertNotIn('M2T_COMPOSITION_REVIEW', self.workflow)
        self.assertEqual(self.workflow.count('uses: actions/checkout'), self.workflow.count('persist-credentials: false'))
        self.assertEqual(self.workflow.count('packages: write'), 2)
        self.assertEqual(self.workflow.count('contents: write'), 2)
        for name, job in self.jobs.items():
            if name == 'test':
                continue
            with self.subTest(job=name):
                for condition in ("github.repository == 'rocker-code/m2t'", "github.event_name == 'push'",
                                  "startsWith(github.ref, 'refs/tags/v')", 'github.ref_protected',
                                  "vars.M2T_RELEASE_MODE == 'combined-v1'"):
                    self.assertIn(condition, job)
                self.assertEqual('contents: write' in job, name in ('source', 'complete'))
                self.assertEqual('packages: write' in job, name in ('publish', 'promote'))
                if ': write' in job:
                    for condition in ("needs.approve.result == 'success'", 'needs.approve.outputs.attempt == github.run_attempt',
                                      'needs.approve.outputs.digest == needs.prepare.outputs.digest'):
                        self.assertIn(condition, job)
                if name in ('complete','promote'):
                    self.assertIn("needs.prove-consumer.result == 'success'", job)
                    self.assertIn('needs.prove-consumer.outputs.attempt == github.run_attempt', job)
                if name != 'prove-consumer':
                    self.assertNotIn('COMPOSER_AUTH', job)
                    self.assertNotIn('BENCHMARK_TOKEN', job)
        self.assertIn("needs.source.result == 'success'", self.jobs['publish'])
        self.assertIn("needs.publish.result == 'success'", self.consumer)
        self.assertIn("needs.complete.result == 'success'", self.jobs['promote'])
        self.assertNotIn('continue-on-error', self.workflow)
        self.assertIn('--scanners vuln,license', self.prepare)
        self.assertNotIn('_KEY: ${{ secrets.', self.build)
        self.assertEqual(self.workflow.count('path: diagnostics.gpg'), 3)
        for role in ('images','package'):
            self.assertLess(self.build.index('path: '+role+'.gpg'),self.build.index('release-images.py seal-build'))
        self.assertIn('needs: [build]',self.prepare)
        self.assertLess(self.prepare.index('restore-build'),self.prepare.index('release-images.py qualify'))
        self.assertNotIn('release-images.py prepare',self.prepare)
        self.assertNotIn('path: release-evidence/', self.workflow)

    def test_consumer_invokes_official_installer_and_correlates_running_container(self):
        smoke = (ROOT / "scripts/smoke-released-search.sh").read_text()
        self.assertIn('packages: read', self.consumer)
        self.assertIn('smoke-released-search.sh release-fixture', self.consumer)
        self.assertIn('repository: rocker-code/m2t-magento-fixture', self.consumer)
        self.assertIn('secrets.M2T_FIXTURE_REVISION', self.consumer)
        self.assertLess(self.consumer.index('::add-mask::'),self.consumer.index('actions/checkout'))
        self.assertLess(self.consumer.index('smoke-released-search.sh'), self.consumer.index('release-images.py receipt'))
        self.assertIn('install-candidate "$runner" "$search" "$checksum"', smoke)
        self.assertIn('manifest["package_sha256"]', smoke)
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

    def test_publication_rechecks_both_images_and_tags_before_first_write(self):
        candidate, pair = self.candidate('1.2.3')
        staged = {'search': mock.Mock(index=SEARCH_INDEX, runtime=SEARCH, config_digest=CHECKSUM),
                  'runner': mock.Mock(index=RUNNER, runtime=RUNNER, config_digest=CHECKSUM)}
        with mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                mock.patch.object(release, 'candidate', return_value=candidate), \
                mock.patch.object(release, 'local_image', side_effect=lambda kind, repo: staged[kind]), \
                mock.patch.object(release, 'resolve', return_value=None) as resolve, \
                mock.patch.object(release, 'search_manifest', return_value=(SEARCH, {}, {})), \
                mock.patch.object(release, 'attach') as attach, \
                mock.patch.object(release.subprocess, 'run') as write:
            with mock.patch.object(staged['runner'], 'index', OTHER):
                with self.assertRaisesRegex(ValueError, 'staged images'):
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
                for kind, ref in [('search', SEARCH_INDEX), ('runner', RUNNER)]])
            self.assertEqual([call.args[0] for call in attach.call_args_list], [SEARCH_INDEX, RUNNER])

    def test_payload_keys_isolate_package_images_and_diagnostics(self):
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
        for kind in ('runner','search'):
            (root/'release-images'/kind).mkdir(parents=True)
            (root/'release-images'/kind/'index.json').write_text('PRIVATE_FIXTURE')
        for role, directory in [('package', evidence), ('images', root/'release-images')]:
            if role == 'package':
                self.assertEqual(run('seal','diagnostics','images'), 0)
                self.assertNotIn(b'PRIVATE_FIXTURE', (root/'diagnostics.gpg').read_bytes())
            self.assertEqual(run('seal', role, role), 0)
            sealed = root/(role+'.gpg')
            self.assertNotIn(b'PRIVATE_FIXTURE', sealed.read_bytes())
            directory.rename(root/role)
            self.assertNotEqual(run('recover', role, 'package' if role == 'images' else 'images'), 0)
            self.assertFalse(directory.exists())
            self.assertEqual(run('recover', role, role), 0)
        self.assertEqual(list(evidence.iterdir()), [evidence/package])
        self.assertEqual((evidence/package).read_bytes(), archive)
        self.assertEqual((root/'release-images/runner/index.json').read_text(), 'PRIVATE_FIXTURE')

    def test_wrong_search_recipe_or_digest_cannot_match_labels(self):
        labels = {'m2t.search.image': SEARCH, 'm2t.search.recipe': '3.10.0-m2t.1'}
        for mismatch in ({'m2t.search.image': RUNNER}, {'m2t.search.recipe': '3.10.0-m2t.2'}):
            with mock.patch.object(release, 'image_labels', return_value=dict(labels, **mismatch)):
                with self.assertRaisesRegex(ValueError, 'conflicting content'):
                    release.check_labels(RUNNER, labels)

    def candidate(self, version):
        identity = release.dist.identity(version, SHA, RUNNER, SEARCH)
        data = release.package_release.archive(identity, resources())
        return (data, identity), dict(identity, search_index=SEARCH_INDEX, package_sha256=qualify.sha256(data),
                                      recipe=(ROOT/release.RECIPE/'recipe-version').read_text().strip(),
                                      runner_runtime=RUNNER, search_config=CHECKSUM, runner_config=CHECKSUM)

    def test_immutable_labels_and_both_tags_required(self):
        _, pair = self.candidate(RC)
        tags = {release.RUNNER+':'+RC: RUNNER, release.RUNNER+':sha-aaaaaaa': RUNNER}
        labels = dict(zip(('org.opencontainers.image.version', 'org.opencontainers.image.revision',
                           'm2t.search.image', 'm2t.search.recipe'), (RC, SHA, SEARCH, pair['recipe'])))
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
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(chdir(root))
        self.user = dict(type='User', id=17, login='alice')
        self.requester = dict(type='User', id=23, login='bob')
        os.environ.update(GITHUB_ACTOR_ID='17', GITHUB_ACTOR='alice', REQUESTER='bob',
                          GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='2', GITHUB_SHA=SHA,
                          GITHUB_REF_PROTECTED='true', GITHUB_EVENT_PATH='event', GITHUB_WORKFLOW_SHA=SHA,
                          GITHUB_STEP_SUMMARY='summary', GITHUB_OUTPUT='outputs',
                          GITHUB_WORKFLOW_REF=gate.REPO+'/.github/workflows/runner-image.yml@refs/tags/v1.0.0')
        Path('event').write_text(json.dumps(dict(created=True, deleted=False, forced=False, sender=self.user)))
        self.remote[''] = dict(default_branch='main')
        self.remote['/user'] = self.user
        self.remote['actions/runs/123/attempts/2'] = dict(id=123, run_attempt=2, head_sha=SHA, event='push',
            actor=self.user, triggering_actor=self.requester, repository=dict(full_name=gate.REPO))
        for user in (self.user, self.requester):
            self.remote[f"collaborators/{user['login']}/permission"] = dict(permission='admin', user=user.copy())
        for number, target, pattern, rules in [
                (30749646, 'branch', '~ALL', ['creation']), (30649001, 'tag', '~ALL', ['creation']),
                (28426808, 'branch', '~DEFAULT_BRANCH', ['deletion','non_fast_forward','pull_request','required_status_checks']),
                (30648951, 'tag', 'refs/tags/v*', ['deletion','update']),
                (10, 'branch', 'refs/heads/release-sources', ['deletion','non_fast_forward'])]:
            self.remote[f'rulesets/{number}'] = dict(id=number, enforcement='active', target=target,
                conditions=dict(ref_name=dict(include=[pattern], exclude=[])),
                rules=[dict(type=k) for k in rules], bypass_actors=[gate.ADMIN.copy()] if pattern == '~ALL' else [])
        self.remote['git/ref/tags/v1.0.0'] = dict(object=dict(type='commit', sha=SHA))
        self.audit = dict(owner='alice', evidence='ticket', expires=self.exception['expires'], rehearsal='run',
                          combined=True, independent=[], reviewed=dict(direct=True, teams=True, apps=True, workflows=True))
        envs = {name: i for i, name in enumerate(sorted(gate.ROLES), 42)}
        self.policy.update(schema=1, expires=self.exception['expires'], reviewer=self.user, source_rule=10,
                           fixture=qualify.fingerprint([artifacts.FIXTURE,SHA]),
                           reader=dict(id=17,evidence='preflight',expires=self.exception['expires'],read_only=True),
                           environments=envs, access=self.audit)
        for name, number in envs.items():
            approval = dict(type='required_reviewers', prevent_self_review=False,
                            reviewers=[dict(type='User', reviewer=self.user)])
            path = 'environments/'+name
            self.remote[path] = dict(name=name, id=number, can_admins_bypass=False,
                deployment_branch_policy=dict(protected_branches=False, custom_branch_policies=True),
                protection_rules=[approval] if name == 'release' else [])
            self.remote[path+'/deployment-branch-policies'] = dict(total_count=1, branch_policies=[dict(type='tag', name='v*')])
        self.remote['actions/variables/M2T_RELEASE_MODE'] = dict(value='combined-v1')
        self.remote['actions/variables/M2T_RELEASE_POLICY'] = dict(value=json.dumps(self.policy))
        self.history = self.remote['actions/runs/123/approvals'] = []
        self.enterContext(mock.patch.object(gate, 'get_policy', self.transport))
        self.enterContext(mock.patch.object(gate, 'read', self.transport))
        self.enterContext(mock.patch.object(artifacts, 'read', self.transport))
        self.ctx, _, self.actors = self.live()

    def live(self):
        return gate.policy_check('1.0.0', SHA, 123, 2)

    def test_creation_rules_and_no_bypass(self):
        for number in (30749646, 30649001):
            rule = self.remote[f'rulesets/{number}']
            for change in [dict(enforcement='disabled'), dict(bypass_actors=[gate.ADMIN, gate.ADMIN]),
                           dict(bypass_actors=[dict(gate.ADMIN, actor_id=4)]),
                           dict(conditions=dict(ref_name=dict(include=['~ALL'], exclude=['foo'])))]:
                with mock.patch.dict(rule, change), self.assertRaises(ValueError):
                    self.live()
        for number in (28426808, 30648951):
            with mock.patch.dict(self.remote[f'rulesets/{number}'], bypass_actors=[gate.ADMIN]), self.assertRaises(ValueError):
                self.live()

    def test_production_reader_must_prove_visibility_even_for_empty_bypass(self):
        for number in (30749646,30649001,28426808,30648951,10):
            rule = self.remote[f'rulesets/{number}']
            with mock.patch.dict(rule):
                del rule['bypass_actors']
                with self.assertRaises(ValueError):
                    self.live()
        with mock.patch.dict(self.remote['/user'], id=77), self.assertRaises(ValueError):
            self.live()
        for change in (dict(expires=0),dict(evidence=''),dict(read_only=False)):
            with self.assertRaises(ValueError):
                gate.reader_proof(self.transport,dict(self.policy['reader'],**change),10)

    def test_admin_only_and_live_policy(self):
        for path, change in [
                ('collaborators/alice/permission', dict(permission='write')),
                ('collaborators/bob/permission', dict(permission='maintain')),
                ('collaborators/bob/permission', dict(user=self.user)),
                ('environments/release', dict(can_admins_bypass=True)),
                ('environments/release', dict(protection_rules=[])),
                ('environments/release/deployment-branch-policies', dict(branch_policies=[dict(type='branch', name='v*')])),
                ('actions/variables/M2T_RELEASE_MODE', dict(value='off')),
                ('git/ref/tags/v1.0.0', dict(object=dict(type='commit', sha='f'*40)))]:
            with self.subTest(path=path), mock.patch.dict(self.remote[path], change), self.assertRaises(ValueError):
                self.live()
        for change in [dict(independent=['Example Publishing App']), dict(reviewed=dict(direct=True))]:
            with mock.patch.dict(self.audit, change), self.assertRaises(ValueError):
                gate.access(self.audit)
        del self.remote['collaborators/bob/permission']
        with self.assertRaises(KeyError):
            self.live()
        self.assertEqual(self.effects, [])

    def test_exact_new_approval_and_retry(self):
        request = gate.challenge([self.review], CHECKSUM, 123, 2, self.actors)
        vote = dict(self.review, comment=request['code'])
        args = (request, CHECKSUM, 123, 2, self.actors, 42)
        self.assertIsNone(gate.decide([self.review], *args))
        self.assertTrue(gate.decide([vote, self.review], *args))
        for change in [dict(comment='stale'), dict(user=self.requester), dict(state='rejected'),
                       dict(environments=[dict(id=43, name='release')])]:
            with self.assertRaises(ValueError):
                gate.decide([self.review, dict(vote, **change)], *args)
        for history in [[vote, vote, self.review], [vote]]:
            with self.assertRaises(ValueError):
                gate.decide(history, *args)
        with self.assertRaises(ValueError):
            gate.decide([self.review, vote], request, CHECKSUM, 123, 3, self.actors, 42)

    def test_summary_to_revocation_between_writes(self):
        pair = dict(revision=SHA, package_sha256=CHECKSUM, runner=RUNNER, search_index=SEARCH_INDEX,
                    search=SEARCH, sources=CHECKSUM, components=50)
        zero = dict(added=0,changed=0,removed=0)
        pair['changes'] = {k:dict(components=zero,decisions=zero) for k in ('runner','search')}
        manifest = dict(pair=pair, context=self.ctx, builder=1, producer=1, expires=self.exception['expires'])
        os.environ.update(MANIFEST=json.dumps(manifest), DIGEST=qualify.fingerprint(manifest), GH_TOKEN='fake')
        self.enterContext(mock.patch.object(artifacts, 'validate'))
        self.enterContext(mock.patch.object(release, 'current_release', return_value=('1.0.0', SHA)))
        workflow.run(release, 'summary')
        request = json.loads(Path('outputs').read_text().splitlines()[0].split('=', 1)[1])
        self.assertNotIn('alice', Path('summary').read_text())
        self.assertIn(request['code'], Path('summary').read_text())
        self.history.append(dict(self.review, comment=request['code']))
        os.environ['REQUEST'] = json.dumps(request)
        workflow.run(release, 'approve')
        os.environ['DECISION'] = dict(line.split('=',1) for line in Path('outputs').read_text().splitlines())['decision']

        def two_writes(images, version, revision, runner, expected, put):
            put('releases','POST',{})
            self.remote['collaborators/bob/permission']['permission'] = 'read'
            put('releases/1','PATCH',{})

        os.environ.update(SOURCE_COMMIT=SHA, PROOF='{}', RECEIPT='fake-proof')
        with mock.patch.object(workflow,'recover'), mock.patch.object(delivery,'complete',two_writes), \
                mock.patch.object(delivery,'anonymous'), mock.patch.object(workflow,'tools'), \
                mock.patch.object(workflow,'receipt',return_value='fake-proof'), \
                mock.patch.object(release,'immutable'), mock.patch.object(release,'assets'), \
                mock.patch.object(delivery,'write') as write, self.assertRaises(ValueError):
            workflow.run(release, 'complete')
        write.assert_called_once_with('releases','POST',{},'fake')

    def rehearsal_artifact(self, role, number):
        path = artifacts.payload(role)
        archive = io.BytesIO()
        with zipfile.ZipFile(archive,'w') as zipped:
            zipped.write(path, path.name)
        value = archive.getvalue()
        key = f'actions/artifacts/{number}'
        self.remote[key] = dict(self.artifact,id=number,name=f'{role}-123-2',
                                size_in_bytes=len(value),digest='sha256:'+qualify.sha256(value),
                                expires_at='2099-01-01T00:00:00Z')
        self.remote[key+'/zip'] = value

    def rehearsal_job(self, stage):
        def transport(path, **options):
            value = self.transport(path, **options)
            return io.BytesIO(value) if options.get('binary') else value
        if stage in ('summary','approve'):
            artifacts.payload('synthetic').unlink(missing_ok=True)
            artifacts.payload('checkpoint').unlink(missing_ok=True)
        Path('outputs').write_text('')
        with mock.patch.object(artifacts,'read',transport), mock.patch('sys.stdout',new_callable=io.StringIO) as log:
            rehearsal.run(stage)
        values = dict(line.split('=',1) for line in Path('outputs').read_text().splitlines())
        if stage=='seal':
            os.environ['BUILD']=values['build']
        if stage=='summary':
            os.environ['REQUEST']=values['request']
            self.history.append(dict(self.review, comment=json.loads(values['request'])['code'],
                                     environments=[dict(id=42, name='release-rehearsal')]))
        return log.getvalue()

    def setup_rehearsal(self, interrupt):
        yaml = (ROOT/'.github/workflows/rehearse-release.yml').read_text()
        self.assertIn('\npermissions: {}\n', yaml)
        for job in ('stage', 'summary', 'approve'):
            self.assertIn(f'\n  {job}:\n    permissions:\n      contents: read\n      actions: read\n', yaml)
        for forbidden in (': write', 'secrets.M2T_', 'release-images.py', 'docker ', 'secrets.COMPOSER_AUTH'):
            self.assertNotIn(forbidden, yaml)
        os.environ.update(GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REPOSITORY=gate.REPO, SYNTHETIC_ID='8',
                          INTERRUPT=interrupt,
                          GITHUB_REF='refs/heads/main', REVIEWER_ID='17', REVIEWER_LOGIN='alice', ENVIRONMENT_ID='42')
        self.remote['actions/runs/123/attempts/2']['event'] = 'workflow_dispatch'
        self.remote['environments/release-rehearsal'] = dict(self.remote['environments/release'], name='release-rehearsal')
        self.remote['environments/release-rehearsal/deployment-branch-policies'] = dict(
            total_count=1, branch_policies=[dict(type='branch', name='main')])
        self.enterContext(mock.patch.object(rehearsal,'get_policy',self.transport))
        self.enterContext(mock.patch.object(rehearsal,'read',self.transport))
        self.rehearsal_job('create')
        data = artifacts.payload('synthetic').read_bytes()
        self.rehearsal_artifact('synthetic',8)
        self.rehearsal_job('seal')
        self.rehearsal_job('summary')
        return data

    def test_read_only_rehearsal(self):
        original = self.setup_rehearsal('false')
        self.assertIn('sources, immutable, consumer, release, aliases',self.rehearsal_job('approve'))
        self.assertEqual(artifacts.payload('synthetic').read_bytes(),original)
        self.history[0]['state'] = 'rejected'
        with self.assertRaises(ValueError):
            self.rehearsal_job('approve')
        self.remote['actions/artifacts/8/zip'] = b'substitution'
        with self.assertRaises(ValueError):
            self.rehearsal_job('summary')
        self.assertFalse(self.effects)

    def test_interrupted_rehearsal_reuses_original_artifact_after_fresh_vote(self):
        original = self.setup_rehearsal('true')
        self.assertIn('sources, immutable, interrupted',self.rehearsal_job('approve'))
        self.rehearsal_artifact('checkpoint',9)
        self.remote['actions/runs/123/artifacts?name=checkpoint-123-2'] = dict(total_count=1,artifacts=[dict(id=9)])
        os.environ['GITHUB_RUN_ATTEMPT']='3'
        self.remote['actions/runs/123/attempts/3']=dict(self.remote['actions/runs/123/attempts/2'],run_attempt=3)
        with self.assertRaises(ValueError):
            self.rehearsal_job('approve')
        self.rehearsal_job('summary')
        self.assertNotEqual(self.history[0]['comment'],self.history[1]['comment'])
        self.assertIn('verified previous sources and immutable, consumer, release, aliases',self.rehearsal_job('approve'))
        self.assertEqual(artifacts.payload('synthetic').read_bytes(),original)
        self.remote['actions/artifacts/9/zip']=b'substitution'
        with self.assertRaises(ValueError):
            self.rehearsal_job('approve')
        self.assertFalse(self.effects)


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
                                    digest='sha256:'+qualify.sha256(data), state='uploaded'))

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

    def test_live_observations_and_proof_binding(self):
        pair = dict(revision=SHA,runner=RUNNER,search=SEARCH,search_config=CHECKSUM)
        manifest = dict(pair=pair,context=dict(run=123,revision=SHA,fixture=qualify.fingerprint([artifacts.FIXTURE,SHA])))
        proof = dict(pair,fixture=SHA,search_image=CHECKSUM,sandbox='release-123-2',passing_search_cases=['testSearch'],
                     junit=CHECKSUM,run_id='run-id',search_container='container')
        evidence = dict(observations=workflow.observe(proof,manifest,2),artifact=self.artifact)
        for change in [dict(fixture='f'*40),dict(search_image=OTHER),dict(passing_search_cases=[]),dict(sandbox='release-123-1')]:
            with mock.patch.dict(proof,change),self.assertRaises(ValueError):
                workflow.observe(proof,manifest,2)
        with mock.patch.object(artifacts,'metadata',return_value=self.artifact):
            original = workflow.receipt(manifest,2,'decision',evidence)
            self.assertNotEqual(original,workflow.receipt(manifest,3,'decision',evidence))
            self.assertNotEqual(original,workflow.receipt(manifest,2,'other',evidence))


class SourceBranchTest(TestCase):
    """Only the disposable bare remote may receive a push, never GitHub."""
    ref = 'refs/heads/release-sources'

    def git(self, *args, data=b''):
        return subprocess.check_output(['git', *args], cwd=self.remote, input=data).rstrip(b'\n').decode()

    def setUp(self):
        home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(chdir(home))
        self.enterContext(mock.patch.dict(os.environ, dict(
            HOME=str(home), PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='file',
            GIT_AUTHOR_NAME='Test', GIT_COMMITTER_NAME='Test',
            GIT_AUTHOR_EMAIL='test@example.invalid', GIT_COMMITTER_EMAIL='test@example.invalid'), clear=True))
        self.enterContext(mock.patch.object(urllib.request.OpenerDirector, 'open', side_effect=AssertionError))
        self.enterContext(mock.patch.object(delivery, 'write', side_effect=AssertionError))
        self.remote = home / 'remote.git'
        self.remote.mkdir()
        self.git('init', '--bare', '--initial-branch=release-sources', '--template=')
        self.git('config', 'uploadpack.allowFilter', 'true')
        blob = self.git('hash-object', '-w', '--stdin', data=b'old')
        self.tree = self.git('mktree', data=f'100644 blob {blob}\tprior\n'.encode())
        self.parent = self.git('commit-tree', self.tree, '-m', 'existing branch')
        self.git('update-ref', self.ref, self.parent)
        self.enterContext(mock.patch.object(delivery, 'SOURCE_REMOTE', str(self.remote)))
        self.enterContext(mock.patch.object(delivery, 'SOURCE_PROTOCOL', 'file'))
        self.api = self.enterContext(mock.patch.object(delivery, 'read', side_effect=self.read))
        self.raw = self.enterContext(mock.patch.object(delivery, 'download', side_effect=self.fetch))
        self.guard = mock.Mock()
        self.used_kib = 1
        self.directory = home / 'recipient'
        self.directory.mkdir()
        self.pair = dict(version='1.0.0', revision=SHA, runner=RUNNER, search=SEARCH, repository_limit=10**7)

    def seed(self, size=1):
        listing = {}
        for i in range(size):
            data = f'public-{i}'.encode()
            key = qualify.sha256(data)
            (self.directory/key).write_bytes(data)
            listing[f'source-{i}'] = dict(size=len(data), sha256=key, chunks=[key])
        index = qualify.canonical(listing)
        (self.directory/'index.json').write_bytes(index)
        self.pair['sources'] = qualify.sha256(index)

    def read(self, path):
        if path == 'git/ref/heads/release-sources':
            return dict(object=dict(sha=self.git('rev-parse', self.ref)))
        if path.startswith('git/commits/'):
            return dict(tree=dict(sha=self.git('rev-parse', path.split('/')[-1]+'^{tree}')))
        if path.startswith('git/trees/'):
            names = self.git('ls-tree', '--name-only', path.split('/')[-1]).splitlines()
            return dict(truncated=False, tree=[dict(path=name) for name in names])
        self.assertEqual(path, '')
        return {'size': self.used_kib}

    def fetch(self, url, limit):
        prefix = f'https://raw.githubusercontent.com/{gate.REPO}/'
        self.assertTrue(url.startswith(prefix))
        commit, path = url[len(prefix):].split('/',1)
        return subprocess.check_output(['git','cat-file','blob',commit+':'+path], cwd=self.remote)

    def publish(self):
        return delivery.sources(self.pair, self.guard, 'fake-not-a-token')

    def test_expired_candidate_requalifies_without_space_for_a_second_copy(self):
        content = b'source' * 1024
        coverage = dict(components=[dict(materials=dict(source=['code']))])
        policy = dict(expires=int(time.time())+3600,runner=coverage,search=coverage,
                      retention=dict(owner='reviewer',until=int(time.time())+10**9,repository_limit=8192),
                      files=dict(code=dict(public=True,url='fixture',size=len(content),sha256=qualify.sha256(content))))
        def assemble():
            self.directory.rename('previous-'+str(self.used_kib))
            return qualify.bundle(policy,lambda url,size:content)

        self.pair.update(repository_limit=8192,sources=assemble(),expires=0)
        head = self.publish()
        self.used_kib = 8
        original = self.pair['sources']
        self.pair.update(sources=assemble(),expires=policy['expires'],runner=OTHER)
        self.assertEqual(self.pair['sources'],original)
        self.assertEqual(delivery.source_preflight(self.pair).additional,0)
        self.assertEqual(self.publish(),head)
        self.guard.assert_called_once_with()
        with mock.patch.object(delivery,'download',return_value=b'wrong pointer'), self.assertRaises(ValueError):
            delivery.source_preflight(self.pair)
        self.raw.side_effect = lambda url,limit: self.fetch(url,limit) if url.endswith('.json') else b'bad'
        with self.assertRaises(ValueError):
            delivery.source_preflight(self.pair)
        self.assertEqual(self.git('rev-parse',self.ref),head)

    def test_incremental_capacity_includes_pointer_and_is_rechecked_before_push(self):
        self.seed()
        pointer = len(qualify.canonical({k:self.pair[k] for k in ('version','revision','sources')}))
        size = sum(p.stat().st_size for p in self.directory.iterdir())
        self.pair['repository_limit'] = 1024 + size + pointer - 1
        with self.assertRaises(ValueError):
            delivery.source_preflight(self.pair)
        self.pair['repository_limit'] += 1
        self.assertEqual(delivery.source_preflight(self.pair).additional,size+pointer)
        self.used_kib = 2
        with self.assertRaises(ValueError):
            self.publish()
        self.guard.assert_not_called()
        self.used_kib = 1
        self.publish()
        self.pair.update(version='1.0.1',repository_limit=1024+pointer-1)
        with self.assertRaises(ValueError):
            delivery.source_preflight(self.pair)
        self.pair['repository_limit'] += 1
        self.assertEqual(delivery.source_preflight(self.pair).additional,pointer)
        with mock.patch.object(delivery,'download',return_value=b'bad index'), self.assertRaises(ValueError):
            self.publish()
        self.guard.assert_called_once_with()

    def test_qualification_stops_before_approval_on_insufficient_space(self):
        self.seed()
        ctx = dict(baseline=CHECKSUM)
        policy = dict(anchor=qualify.sha256(b'key'),tools={})
        os.environ.update(GITHUB_RUN_ID='123',GITHUB_RUN_ATTEMPT='2',BUILD='{}',BUILD_DIGEST=CHECKSUM,
                          BASELINE_KEY='key')
        qualify.EVIDENCE.mkdir()
        (qualify.EVIDENCE/'qualification.json').write_bytes(qualify.canonical(ctx))
        with mock.patch.object(release,'current_release',return_value=('1.0.0',SHA)), \
                mock.patch.object(gate,'policy_check',return_value=(ctx,policy,{})), \
                mock.patch.object(artifacts,'validate_build'), mock.patch.object(workflow,'qualify',return_value=self.pair):
            self.pair['repository_limit'] = 1024
            with self.assertRaises(ValueError):
                workflow.run(release,'qualify')
            self.assertFalse((qualify.EVIDENCE/'qualified.json').exists())
            self.pair['repository_limit'] = 4096
            workflow.run(release,'qualify')
            self.assertTrue((qualify.EVIDENCE/'qualified.json').is_file())
        self.assertEqual(self.git('rev-parse',self.ref),self.parent)
        self.guard.assert_not_called()

    def test_full_capacity_one_authorized_push_and_no_duplicate(self):
        self.seed(500)
        with mock.patch.object(subprocess, 'run', wraps=subprocess.run) as run:
            commit = self.publish()
        pushes = [c for c in run.call_args_list if c.args[0][:2] == ['git','push']]
        self.assertEqual(len(pushes), 1)
        self.assertNotIn('fake-not-a-token', str(pushes[0].args))
        self.assertFalse(pushes[0].kwargs['cwd'].exists())
        self.assertEqual(self.api.call_count, 5)
        self.assertEqual(self.raw.call_count, 502)
        self.assertEqual(self.git('rev-parse',commit+'^'),self.parent)
        self.assertEqual(self.git('show',commit+':prior'),'old')
        self.assertEqual(self.publish(),commit)
        self.guard.assert_called_once_with()
        self.pair['runner'] = OTHER
        self.assertEqual(self.publish(),commit)
        self.guard.assert_called_once_with()
        self.pair['revision'] = 'b'*40
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.git('rev-parse', self.ref),commit)

    def test_anonymous_failure_after_push_requires_verified_retry(self):
        self.seed()
        self.raw.side_effect = lambda url, limit: self.fetch(url,limit) if url.endswith('.json') else b'bad'
        with self.assertRaises(ValueError):
            self.publish()
        head = self.git('rev-parse',self.ref)
        self.assertNotEqual(head,self.parent)
        self.raw.side_effect = self.fetch
        self.assertEqual(self.publish(),head)
        self.guard.assert_called_once_with()
        self.pair['version'] = '1.0.1'
        next_head = self.publish()
        self.assertEqual(self.git('diff','--name-only',head,next_head),'v1.0.1.json')

    def test_revocation_and_race_cannot_write(self):
        self.seed()
        self.guard.side_effect = PermissionError
        with self.assertRaises(PermissionError):
            self.publish()
        self.assertEqual(self.git('rev-parse',self.ref), self.parent)
        other = self.git('commit-tree',self.tree,'-p',self.parent,'-m','race')
        self.guard.side_effect = lambda: self.git('update-ref',self.ref,other,self.parent)
        with self.assertRaises(subprocess.CalledProcessError):
            self.publish()
        self.assertEqual(self.git('rev-parse',self.ref),other)
        self.guard.side_effect = lambda: self.git('update-ref','-d',self.ref,other)
        with self.assertRaises(subprocess.CalledProcessError):
            self.publish()
        self.assertEqual(self.git('for-each-ref',self.ref),'')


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
        for kind in ('runner', 'search'):
            for predicate in ('SPDX', 'SLSA'):
                for case, subjects in cases.items():
                    runner, _, _ = self.layout(layouts / 'runner', release.RUNNER,
                                               predicate if kind == 'runner' else None, subjects)
                    index, search, _ = self.layout(layouts / 'search', release.SEARCH,
                                                   predicate if kind == 'search' else None, subjects)
                    pair = dict(runner=runner, search=search, search_index=index, package_sha256=CHECKSUM)
                    with self.subTest(kind=kind, predicate=predicate, case=case), \
                            mock.patch.object(release, 'current_release', return_value=('1.2.3', SHA)), \
                            mock.patch.object(release, 'candidate', return_value=(b'', {})), \
                            mock.patch.object(release.dist, 'verify', return_value=(None, {'recipe': 'test'})), \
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
