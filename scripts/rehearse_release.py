"""Read-only environment exercise. No registry, fixture, or publisher imports."""
import os
from pathlib import Path
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from distribution import parse, require, sha256
from release_artifacts import REPO, artifact, metadata, payload, read, recover
from release_gate import authorities, challenge, decision, environment, get_policy
from release_qualification import canonical, fingerprint

NAME = 'release-rehearsal'


def checkpoint(data, build):
    return canonical(dict(build=fingerprint(build), sources=sha256(b'sources:' + data),
                          immutable=sha256(b'images:' + data)))


def simulate(data, build, decision_id, guard, interrupt, attempt):
    # Only files in this job and synthetic Actions artifacts represent state.
    # No URL, token or publication transport can be supplied to this simulator.
    effects = []
    original = build['producer']
    expected = checkpoint(data, build)
    if interrupt and original < attempt:
        name = f"checkpoint-{build['run']}-{original}"
        result = read(f"actions/runs/{build['run']}/artifacts?name={name}")
        require(result['total_count'] == 1)
        saved, = result['artifacts']
        item = metadata('checkpoint', saved['id'], build['run'], build['revision'], original)
        recover('checkpoint', dict(item, size=len(expected), ciphertext=sha256(expected)))
        require(payload('checkpoint').read_bytes() == expected)
        effects.append('verified previous sources and immutable')
    else:
        for stage in ('sources', 'immutable'):
            require(guard() == decision_id)
            effects.append(stage)
        if interrupt:
            payload('checkpoint').write_bytes(expected)
            return effects + ['interrupted']
    for stage in ('consumer', 'release', 'aliases'):
        require(guard() == decision_id)
        effects.append(stage)
    return effects


def run(stage):
    env = os.environ
    require(env['GITHUB_EVENT_NAME'] == 'workflow_dispatch' and env['GITHUB_REPOSITORY'] == REPO
            and env['GITHUB_REF'] == 'refs/heads/main' and env['GITHUB_REF_PROTECTED'] == 'true')
    run_id, attempt = int(env['GITHUB_RUN_ID']), int(env['GITHUB_RUN_ATTEMPT'])
    if stage == 'create':
        payload('synthetic').write_bytes(secrets.token_bytes(1024))
        return
    if stage == 'seal':
        build = dict(run=run_id, revision=env['GITHUB_SHA'], producer=attempt)
        build['artifact'] = artifact('synthetic', int(env['SYNTHETIC_ID']), build, attempt)
        with open(env['GITHUB_OUTPUT'], 'a') as output:
            print('build=' + canonical(build).decode(), file=output)
        return
    reviewer = dict(id=int(env['REVIEWER_ID']), login=env['REVIEWER_LOGIN'])
    number = int(env['ENVIRONMENT_ID'])
    build = parse(env['BUILD'].encode())
    item = build['artifact']
    require(build['run'] == run_id and build['revision'] == env['GITHUB_SHA']
            and 0 < build['producer'] <= attempt and item['size'] == 1024)
    require(metadata('synthetic', item['id'], run_id, build['revision'], build['producer']).items() <= item.items())
    recover('synthetic', item)
    data = payload('synthetic').read_bytes()
    digest = sha256(data)
    interrupt = env['INTERRUPT'] == 'true'

    def check():
        policy = environment(get_policy, NAME, number, reviewer['id'], True)
        actors = authorities(get_policy, run_id, attempt, env['GITHUB_SHA'], reviewer, 'workflow_dispatch')
        require(actors['initiator'] == actors['reviewer'])
        return actors, fingerprint([policy, digest, build, interrupt])

    actors, candidate = check()
    if stage == 'summary':
        request = challenge(read(f'actions/runs/{run_id}/approvals'), candidate, run_id, attempt, actors)
        with open(env['GITHUB_OUTPUT'], 'a') as output:
            print('request=' + canonical(request).decode(), file=output)
            print(f'attempt={attempt}', file=output)
        print(f"Simulation {run_id}/{attempt} SHA {env['GITHUB_SHA']} bytes {digest}. "
              f"Comment exactly: {request['code']}")
        return
    require(stage == 'approve')
    request = parse(env['REQUEST'].encode())

    def guard():
        current, actual = check()
        return decision(request, actual, run_id, attempt, current, number, NAME)

    effects = simulate(data, build, guard(), guard, interrupt, attempt)
    if 'interrupted' in effects:
        with open(env['GITHUB_OUTPUT'], 'a') as output:
            print('checkpoint=true', file=output)
    print(f'Simulated {run_id}/{attempt} bytes {digest}: ' + ', '.join(effects))


if __name__ == '__main__':
    try:
        run(sys.argv[1])
    except Exception:
        sys.exit('Rehearsal stopped; verify authorization and review history.')
