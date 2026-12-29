"""Read-only checks shared by the production workflow and the rehearsal."""
import os
from pathlib import Path
import re
import secrets
import time

from distribution import parse, require
from release_artifacts import HEX, REPO, read
from release_qualification import fingerprint

ROLES = {'release', 'release-policy', 'release-build', 'release-qualify', 'release-source', 'release-images',
         'release-consumer', 'release-complete', 'release-aliases'}
ADMIN = dict(actor_id=5, actor_type='RepositoryRole', bypass_mode='always')


def rules(get):
    for number, target, pattern, required, exceptions in [
            (30749646, 'branch', '~ALL', {'creation'}, [ADMIN]),
            (30649001, 'tag', '~ALL', {'creation'}, [ADMIN]),
            (28426808, 'branch', '~DEFAULT_BRANCH',
             {'deletion', 'non_fast_forward', 'pull_request', 'required_status_checks'}, []),
            (30648951, 'tag', 'refs/tags/v*', {'update', 'deletion'}, [])]:
        obj = get(f'rulesets/{number}')
        require(obj['id'] == number and obj['target'] == target and obj['enforcement'] == 'active'
                and obj['conditions'] == {'ref_name': {'include': [pattern], 'exclude': []}}
                and obj.get('bypass_actors') == exceptions and required <= {r['type'] for r in obj['rules']})


def inspect_reader(get, source_id):
    # No fallback to the workflow writer. An omitted list is not an empty one.
    reader = get('/user')
    require(reader['type'] == 'User' and type(reader['id']) is int and reader['id'] > 0)
    rules(get)
    source = get(f'rulesets/{int(source_id)}')
    require(source['target'] == 'branch' and source['enforcement'] == 'active'
            and source['conditions'] == {'ref_name': {'include': ['refs/heads/release-sources'], 'exclude': []}}
            and {'deletion', 'non_fast_forward'} <= {r['type'] for r in source['rules']}
            and source.get('bypass_actors') == [])
    return reader['id']


def reader_proof(get, proof, source_id):
    require(proof['evidence'].strip() and proof['expires'] > time.time() and proof['read_only'] is True)
    require(inspect_reader(get, source_id) == proof['id'])


def environment(get, name, expected, reviewer, rehearsal=False):
    path = 'environments/' + name
    env = get(path)
    require(env['id'] == expected and env['name'] == name and env['can_admins_bypass'] is False)
    require(env['deployment_branch_policy'] == dict(protected_branches=False, custom_branch_policies=True))
    selection = get(path + '/deployment-branch-policies')
    rule, = selection['branch_policies']
    kind, pattern = ('branch', 'main') if rehearsal else ('tag', 'v*')
    require(selection['total_count'] == 1 and (rule['type'], rule['name']) == (kind, pattern))
    protection = [r for r in env['protection_rules'] if r['type'] != 'branch_policy']
    if reviewer is None:
        require(not protection)
    else:
        approval, = protection
        require(approval['type'] == 'required_reviewers' and approval['prevent_self_review'] is False)
        user, = approval['reviewers']
        require(user['type'] == 'User' and user['reviewer']['id'] == reviewer)
    return fingerprint([env, selection])


def authorities(get, run, attempt, revision, reviewer, event):
    current = get(f'actions/runs/{run}/attempts/{attempt}')
    require(current['id'] == run and current['run_attempt'] == attempt and current['event'] == event
            and current['head_sha'] == revision and current['repository']['full_name'] == REPO)
    initiator, requester = current['actor'], current['triggering_actor']
    require(initiator['id'] == int(os.environ['GITHUB_ACTOR_ID'])
            and initiator['login'] == os.environ['GITHUB_ACTOR']
            and requester['login'] == os.environ['REQUESTER'])
    for user in (initiator, requester, reviewer):
        require(type(user['id']) is int and user['id'] > 0 and re.fullmatch('[a-zA-Z0-9-]+', user['login']))
        permission = get(f"collaborators/{user['login']}/permission")
        record = permission['user']
        require(record['type'] == 'User' and record['id'] == user['id'] and record['login'] == user['login']
                and permission['permission'] == 'admin')
    return dict(initiator=initiator['id'], requester=requester['id'], reviewer=reviewer['id'])


def access(audit):
    require(audit['owner'].strip() and audit['evidence'].strip() and audit['expires'] > time.time()
            and audit['rehearsal'].strip() and audit['combined'] is True and audit['independent'] == []
            and audit['reviewed'] == dict(direct=True, teams=True, apps=True, workflows=True))


def get_policy(path):
    return read(path, policy=True)


def policy_check(version, revision, run, attempt):
    env = os.environ
    tag = 'v' + version
    require(tag != 'v0.3.0' and env['GITHUB_REF_PROTECTED'] == 'true' and
            env['GITHUB_SHA'] == env['GITHUB_WORKFLOW_SHA'] == revision and
            env['GITHUB_WORKFLOW_REF'] == f'{REPO}/.github/workflows/runner-image.yml@refs/tags/{tag}')
    event = parse(Path(env['GITHUB_EVENT_PATH']).read_bytes())
    require(event['created'] is True and event['deleted'] is False and event['forced'] is False)
    get = get_policy
    require(get('actions/variables/M2T_RELEASE_MODE')['value'] == 'combined-v1')
    policy = parse(get('actions/variables/M2T_RELEASE_POLICY')['value'].encode())
    require(policy['schema'] == 1 and policy['expires'] > time.time()
            and re.fullmatch(HEX, policy['fixture'])
            and re.fullmatch(HEX, policy['baseline']) and policy['environments'].keys() == ROLES)
    access(policy['access'])
    actors = authorities(get, run, attempt, revision, policy['reviewer'], 'push')
    require(event['sender']['id'] == actors['initiator'] and get('')['default_branch'] == 'main')
    reader_proof(get, policy['reader'], policy['source_rule'])
    ref = get('git/ref/tags/' + tag)['object']
    if ref['type'] == 'tag':
        ref = get('git/tags/' + ref['sha'])['object']
    require(ref['type'] == 'commit' and ref['sha'] == revision)
    policy['live'] = {name: environment(get, name, number, actors['reviewer'] if name == 'release' else None)
                      for name, number in policy['environments'].items()}
    ctx = dict(schema=1, repository=REPO, workflow=env['GITHUB_WORKFLOW_REF'], run=run, revision=revision,
               tag=tag, fixture=policy['fixture'], baseline=policy['baseline'],
               policy=fingerprint(policy), initiator=actors['initiator'])
    return ctx, policy, actors


def challenge(history, digest, run, attempt, actors):
    nonce = secrets.token_hex(24)
    return dict(before=sorted(map(fingerprint, history)), attempt=attempt, digest=digest, run=run,
                actors=actors, code='approve-' + fingerprint([digest, run, attempt, actors, nonce])[:32])


def decide(history, request, digest, run, attempt, actors, number, name='release'):
    require((request['digest'], request['run'], request['attempt'], request['actors'])
            == (digest, run, attempt, actors))
    remaining = list(history)
    for old in request['before']:
        remaining.pop([fingerprint(row) for row in remaining].index(old))
    if not remaining:
        return None
    vote, = remaining
    target, = vote['environments']
    require(target['id'] == number and target['name'] == name
            and vote['state'] == 'approved' and vote['user']['id'] == actors['reviewer']
            and vote['comment'] == request['code'])
    return fingerprint([request, vote])


def decision(request, digest, run, attempt, actors, number, name='release'):
    for retry in range(4):
        if retry:
            time.sleep(3)
        result = decide(read(f'actions/runs/{run}/approvals'), request, digest, run, attempt,
                        actors, number, name)
        if result:
            return result
    raise ValueError('no new review')


if __name__ == '__main__':
    import sys
    try:
        source_id, = sys.argv[1:]
        print('Rules and bypass lists verified for reader ID:', inspect_reader(get_policy, source_id))
    except Exception:
        sys.exit('Reader visibility unproven. Keep release automation disabled.')
