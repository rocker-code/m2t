"""Authorization derives from the original upstream protected creation event."""
import os
from pathlib import Path
import re

from distribution import parse, require, valid_version
from release_artifacts import HEX, REPO, fingerprint, read


def context(version, revision, run):
    env = os.environ
    tag = 'v' + version
    ref = 'refs/tags/' + tag
    require(valid_version(version) and tag != 'v0.3.0' and run > 0
            and env.get('M2T_RELEASE_MODE') == 'tag-v1'
            and env['GITHUB_EVENT_NAME'] == 'push' and env['GITHUB_REPOSITORY'] == REPO
            and env['GITHUB_REF_PROTECTED'] == 'true' and env['GITHUB_REF'] == ref
            and env['GITHUB_SHA'] == env['GITHUB_WORKFLOW_SHA'] == revision
            and env['GITHUB_WORKFLOW_REF'] == f'{REPO}/.github/workflows/runner-image.yml@{ref}')
    event = parse(Path(env['GITHUB_EVENT_PATH']).read_bytes())
    require(event['repository']['full_name'] == REPO and event['ref'] == ref
            and event['created'] is True and event['deleted'] is False and event['forced'] is False
            and event['before'] == '0' * 40)
    live = read('git/ref/tags/' + tag)
    obj = live['object']
    target = obj['sha']
    require(live['ref'] == ref and event['after'] in (target, revision))
    for depth in range(5):
        oid = obj['sha']
        require(re.fullmatch('[0-9a-f]{40}', oid))
        if obj['type'] == 'commit':
            require(oid == revision)
            break
        require(obj['type'] == 'tag' and depth < 4)
        annotated = read('git/tags/' + oid)
        require(annotated['sha'] == oid and (depth or annotated['tag'] == tag))
        obj = annotated['object']
    fixture = env['M2T_FIXTURE_DIGEST']
    require(re.fullmatch(HEX, fixture))
    return dict(schema=1, repository=REPO, workflow=env['GITHUB_WORKFLOW_REF'], run=run,
                revision=revision, tag=tag, target=target, fixture=fixture,
                tools=fingerprint(parse(env['M2T_RELEASE_TOOLS'].encode())))


def allow_build(run, attempt):
    # A rerun of all jobs must never replace a successful producer, even if
    # its artifacts were deleted. Retry from publish or prove-consumer instead.
    for previous in range(1, attempt):
        result = read(f'actions/runs/{run}/attempts/{previous}/jobs?per_page=100')
        jobs = result['jobs']
        require(len(jobs) == result['total_count'] and jobs)
        require(all(job['name'] != 'build' or job['conclusion'] in ('failure', 'cancelled', 'skipped', 'timed_out')
                    for job in jobs))
