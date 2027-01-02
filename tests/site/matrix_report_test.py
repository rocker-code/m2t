"""Exercise the complete Pages reader without Docker, credentials or network."""
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import zipfile
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/site'))
import matrix_report as report
import matrix_images as producer
import results

gate = report.gate
START = '2026-12-01T00:00:00Z'
STAMP = '2026-12-01T00:01:00Z'
END = '2026-12-01T00:02:00Z'


class Reader(unittest.TestCase):
    def setUp(self):
        sha = producer.revision()
        repo = dict(full_name=gate.REPO)
        self.meta = dict(repository=repo, head_repository=repo, path='.github/workflows/runner-image.yml',
                         id=42, run_attempt=1, head_sha=sha, head_branch='main', event='push',
                         conclusion='failure', created_at=START)
        self.job = dict(run_id=42, run_attempt=1, head_sha=sha, status='completed', conclusion='success',
                        started_at=START, completed_at=END)
        self.jobs = [dict(self.job, name='test')]
        self.items = []
        self.routes = {report.LATEST: dict(workflow_runs=[self.meta]),
                       report.MAIN: dict(ref='refs/heads/main', object=dict(sha=sha, type='commit')),
                       'actions/runs/42/attempts/1/jobs?per_page=100': dict(jobs=self.jobs, total_count=1),
                       'actions/runs/42/artifacts?per_page=100': dict(artifacts=self.items, total_count=1)}
        self.requests = []
        self.now = report.timestamp(END)
        catalog = dict(schema=1, sha=sha, runId=42, event='push', upstream=producer.distribution.UPSTREAM,
                       buildAttempt=1, variants={
                           name: dict(**producer.metadata(name), id='sha256:' + str(i)*64, checksum='f'*64)
                           for i, name in enumerate(producer.OWNED)})
        self.digest = self.upload('matrix-42-1-catalog', 'catalog.json', catalog)
        self.record = dict(schema=1, sha=sha, runId=42, attempt=1, buildAttempt=1, line='2.4.9',
                           suite='unit', status='passed', magento='2.4.9', catalog=self.digest,
                           executed=1, assertions=2, timestamp=STAMP, fixture=gate.FIXTURE, runUrl=gate.RUNS+'42',
                           runtime=dict(profile='m249', php='8.5.14', composer='2.10.3', phpunit='12.5.14',
                                        services={}, images=dict(runner=catalog['variants']['php85']['id'])))

    def upload(self, name, filename, value):
        raw = json.dumps(value).encode()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(filename, raw)
        data = stream.getvalue()
        number = len(self.items)+1
        self.items.append(dict(id=number, name=name, expired=False, size_in_bytes=len(data),
                               created_at=STAMP, expires_at='2027-02-25T00:00:00Z',
                               workflow_run=dict(id=42, head_sha=self.job['head_sha']),
                               digest='sha256:' + hashlib.sha256(data).hexdigest()))
        self.routes[f'actions/artifacts/{number}/zip'] = data
        self.routes['actions/runs/42/artifacts?per_page=100']['total_count'] = number
        return hashlib.sha256(raw).hexdigest()

    def add(self, line='2.4.9', conclusion='success', suite='unit', **changes):
        label = gate.SUITES[suite][0]
        self.jobs.append(dict(self.job, name=f'Magento {line} — {label} Tests', conclusion=conclusion))
        self.routes['actions/runs/42/attempts/1/jobs?per_page=100']['total_count'] = len(self.jobs)
        self.upload(f'magento-v1-42-1-{line}-{suite}', 'result.json',
                    dict(self.record, line=line, suite=suite, **changes))

    def test_static_requires_current_verified_evidence(self):
        self.add(suite='static', assertions=1)
        self.add('2.4.8', 'failure', suite='static', status='error', magento=None,
                 runtime=None, executed=0, assertions=0)
        result = self.collect()
        self.assertEqual(len(result.cells), 21)
        self.assertEqual([result.cells[line, 'static'].state for line in gate.ROWS],
                         ['unavailable', 'error', 'passed'])
        self.now = report.timestamp(STAMP) + report.FRESH_SECONDS
        self.assertEqual(self.collect().cells['2.4.9', 'static'].state, 'stale')
        self.items[1]['expired'] = True
        self.assertEqual(self.collect().cells['2.4.9', 'static'], report.Cell())

    def test_rest_freshness_and_failure_are_per_cell(self):
        self.api_freshness('rest', 6)

    def test_soap_freshness_and_failure_are_per_cell(self):
        self.api_freshness('soap', 4)

    def test_functional_freshness_and_failure_are_per_cell(self):
        self.api_freshness('functional', 1)

    def api_freshness(self, suite, assertions):
        services = dict(db='12.3.4', amqp='4.3.9', cache='9.2.2', search='3.10.0')
        images = {key: 'sha256:' + 'a'*64 for key in services}
        images.update(search='sha256:' + str(producer.OWNED.index('opensearch3'))*64,
                      runner=self.record['runtime']['images']['runner'])
        runtime = dict(self.record['runtime'], services=services, images=images)
        if suite == 'functional':
            from matrix_cell import GUEST_CONFIG, guest_runtime
            runtime['functional'] = guest_runtime('2.4.9', GUEST_CONFIG)
        self.add(suite=suite, assertions=assertions, runtime=runtime)
        self.add('2.4.7', 'failure', suite=suite, status='error', magento=None,
                 runtime=None, executed=0, assertions=0)
        self.add('2.4.8', 'cancelled', suite=suite)
        snapshot = self.collect()
        self.assertEqual([snapshot.cells[line, suite].state for line in gate.ROWS], ['error', 'cancelled', 'passed'])
        if suite == 'functional':
            projected = dict(snapshot.cells['2.4.9', suite].versions)
            self.assertEqual(projected['browserVersion'], '156.0.8078.149')
            self.assertEqual(projected['mftf'], '6.0.1')
            self.assertFalse({'test', 'browserDigest', 'imageId'}.intersection(projected))
        self.now = report.timestamp(STAMP) + report.FRESH_SECONDS
        self.assertEqual(self.collect().cells['2.4.9', suite].state, 'stale')
        self.items[1]['expired'] = True
        self.assertEqual(self.collect().cells['2.4.9', suite], report.Cell())

    def fetch(self, path, **kwargs):
        self.requests.append(path)
        value = self.routes[path]
        return io.BytesIO(value) if kwargs.get('binary') else value

    def collect(self):
        self.requests.clear()
        with patch.object(report, 'read', side_effect=self.fetch), patch.object(report.time, 'time', return_value=self.now):
            return report.collect('SENSITIVE_RESPONSE')

    def test_failed_run_with_valid_peers_and_expiry(self):
        self.add()
        self.add('2.4.8', 'failure', status='error', magento=None, runtime=None, executed=0, assertions=0)
        self.add('2.4.7', 'cancelled')
        result = self.collect()
        self.assertEqual((result.url, result.date), (gate.RUNS+'42', '2026-12-01'))
        self.assertEqual([result.cells[line, 'unit'].state for line in gate.ROWS], ['cancelled', 'error', 'passed'])
        self.assertEqual(dict(result.cells['2.4.9', 'unit'].versions)['php'], '8.5.14')
        self.assertEqual(len(self.requests), 9)
        for secret in ('SENSITIVE_RESPONSE', gate.FIXTURE, 'sha256:', self.digest):
            self.assertNotIn(secret, repr(result))
        self.now = report.timestamp(STAMP) + report.FRESH_SECONDS - 1
        self.assertEqual(self.collect().cells['2.4.9', 'unit'].state, 'passed')
        self.now += 1
        self.assertEqual(self.collect().cells['2.4.9', 'unit'].state, 'stale')
        self.items[1]['expired'] = True
        self.assertEqual(self.collect().cells['2.4.9', 'unit'], report.Cell())
        self.items[1]['expired'] = False
        self.now = report.timestamp(END)
        self.assertEqual(self.collect(), result)

    def test_invalid_cells_are_not_public(self):
        for changes in [dict(status='unknown'), dict(executed=0), dict(magento='2.4.9-p1'),
                        dict(runUrl='https://example.invalid'),
                        dict(runtime=dict(self.record['runtime'], php='<script>SENSITIVE_RESPONSE')),
                        dict(fixture='SENSITIVE_RESPONSE'), dict(timestamp='2026-12-01T00:01:59Z')]:
            with self.subTest(changes=list(changes)):
                del self.jobs[1:], self.items[1:]
                self.add(**changes)
                self.now = report.timestamp(STAMP)
                self.assertEqual(self.collect().cells['2.4.9', 'unit'], report.Cell())

    def test_origin_truncation_and_race(self):
        self.add()
        for changes in [dict(head_repository=dict(full_name='fork')), dict(event='pull_request'),
                        dict(event='workflow_dispatch'), dict(head_branch='v1'), dict(head_sha='a'*40),
                        dict(path='other.yml'), dict(id=True), dict(created_at='invalid')]:
            with patch.dict(self.meta, changes):
                self.assertFalse(self.collect().url)
        for page in self.routes.values():
            if isinstance(page, dict) and 'total_count' in page:
                with patch.dict(page, total_count=101):
                    self.assertFalse(self.collect().url)
        with patch.dict(self.routes[report.MAIN]['object'], sha='1'*40), self.assertRaises(report.Superseded):
            self.collect()
        original = self.fetch

        def changed(path, **kwargs):
            if path == report.LATEST and path in self.requests:
                return dict(workflow_runs=[dict(self.meta, run_attempt=2)])
            return original(path, **kwargs)

        with patch.object(self, 'fetch', changed):
            self.assertFalse(self.collect().url)
        with patch.object(self, 'fetch', side_effect=report.Deadline):
            self.assertFalse(self.collect().url)
        self.assertEqual(self.collect().cells['2.4.9', 'unit'].state, 'passed')

    def test_readme_assets(self):
        self.add()
        self.add('2.4.7', status='<script>SENSITIVE_RESPONSE')
        snapshot = self.collect()
        svg = results.image(snapshot)
        self.assertEqual(svg, results.image(snapshot))
        ElementTree.fromstring(svg)
        for label in (snapshot.sha[:12], snapshot.date, 'Run 42', 'Passed', 'Unavailable'):
            self.assertIn(label, svg)
        html = results.destination(snapshot)
        self.assertEqual(html.count(snapshot.url), 2)
        for private in ('<script', 'SENSITIVE_RESPONSE', gate.FIXTURE, self.digest, 'sha256:'):
            self.assertNotIn(private, svg + html)
        with patch.dict(gate.SUITES, extra=('A & B',)):
            self.assertIn('A &amp; B', results.image(snapshot))
        unavailable = report.collect('')
        self.assertEqual(results.image(unavailable).count('>Unavailable<'), 21)
        self.assertNotIn('refresh', results.destination(unavailable))
        self.assertIn(results.WORKFLOW_URL, results.destination(unavailable))
        readme = (ROOT / 'README.md').read_text()
        for path in ['compatibility.svg', '#compatibility', 'compatibility-run.html']:
            self.assertIn(f'https://m2t.run/{path}', readme)
