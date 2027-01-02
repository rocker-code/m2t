"""Read the upstream main matrix once and retain only public observations."""
from functools import partial
from pathlib import Path
import re
import signal
import sys
import time
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests/live'))
import matrix_gate as gate
from matrix_images import distribution, require, revision
from release_artifacts import REPO, read, timestamp

WORKFLOW = 'runner-image.yml'
LATEST = f'actions/workflows/{WORKFLOW}/runs?branch=main&event=push&per_page=1'
MAIN = 'git/ref/heads/main'
FRESH_SECONDS = 7 * 24 * 60 * 60


class Cell(NamedTuple):
    state: str = 'unavailable'
    patch: str = ''
    versions: tuple = ()


class Snapshot(NamedTuple):
    sha: str
    run: int
    date: str
    cells: dict

    @property
    def url(self):
        return gate.RUNS + str(self.run) if self.run else ''


class Superseded(SystemExit):
    """An obsolete checkout must not overwrite a newer Pages deployment."""


class Deadline(BaseException):
    """Interrupt even per-cell exception recovery when the build budget runs out."""


def current(fetch, sha, now):
    ref = fetch(MAIN)
    require(ref['ref'] == 'refs/heads/main' and ref['object']['type'] == 'commit')
    if ref['object']['sha'] != sha:
        raise Superseded('Pages checkout superseded by a newer main revision')
    meta, = fetch(LATEST, paged=True)['workflow_runs']
    require(meta['repository']['full_name'] == meta['head_repository']['full_name'] == REPO
            and meta['path'] == '.github/workflows/' + WORKFLOW and meta['event'] == 'push'
            and meta['head_branch'] == 'main' and meta['head_sha'] == sha
            and all(type(meta[k]) is int and meta[k] > 0 for k in ('id', 'run_attempt'))
            and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', meta['created_at'])
            and timestamp(meta['created_at']) <= now)
    return meta['id'], meta['run_attempt'], meta['created_at']


def project(status, record, now):
    if record is None:
        return Cell(status)
    age = now - timestamp(record['timestamp'])
    if age < 0:
        return Cell()
    if status == 'passed' and age >= FRESH_SECONDS:
        status = 'stale'
    runtime = record['runtime']
    if runtime is None:
        return Cell(status)
    versions = [(k, runtime[k]) for k in ('profile', 'php', 'composer', 'phpunit')]
    versions.extend(sorted(runtime['services'].items()))
    if 'functional' in runtime:
        versions.extend((k, runtime['functional'][k]) for k in (
            'mftf', 'codeception', 'webdriverModule', 'phpWebdriver', 'browserVersion', 'driverVersion'))
    return Cell(status, record['magento'], tuple(versions))


def collect(token):
    # Pages is a single-process Linux build. Bound the entire read, including
    # redirects and slow streams, separately from individual socket timeouts.
    def expired(*_):
        raise Deadline()

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(90)
    try:
        require(token)
        now = time.time()
        sha = revision()
        require(re.fullmatch('[0-9a-f]{40}', sha))
        fetch = partial(read, token=token, timeout=10, limit=2 * 1024 * 1024)
        run, attempt, created = current(fetch, sha, now)
        context = dict(schema=1, sha=sha, runId=run, event='push', upstream=distribution.UPSTREAM)
        results = gate.results(context, attempt, fetch=fetch, now=now)
        require(current(fetch, sha, now) == (run, attempt, created))
        cells = {gate.CELLS[name]: project(status, record, now)
                 for name, (status, record) in results.items()}
        return Snapshot(sha, run, created[:10], cells)
    except (Deadline, Exception):
        # Never include remote payloads, storage URLs or diagnostics in output.
        return Snapshot('', 0, '', {})
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
