"""Stage entry points. Only the producer can build; consumers recover by immutable ID."""
import os
from pathlib import Path
import re
import shutil
import subprocess

from distribution import parse, require
import release_artifacts as artifacts
import release_delivery as delivery
import release_gate as gate
from release_artifacts import canonical, fingerprint


def value(name):
    return parse(os.environ[name].encode())


def report(message):
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as output:
        print(message, file=output)


def recover(manifest, role):
    artifacts.recover(role, manifest['artifacts'][role])
    subprocess.run(['bash', 'scripts/release-evidence.sh', 'recover', role], check=True,
                   env=dict(PATH=os.environ['PATH'], GITHUB_REF=os.environ['GITHUB_REF'],
                            PRIVATE_KEY=os.environ.pop(role.upper() + '_KEY')))


def observe(proof, manifest, attempt):
    pair = manifest['pair']
    require(all(proof[k] == pair[k] for k in ('revision', 'runner', 'search')))
    require(proof['search_image'] == pair['search_config'] and proof['passing_search_cases']
            and fingerprint([artifacts.FIXTURE, proof['fixture']]) == manifest['context']['fixture']
            and proof['sandbox'] == f"release-{manifest['context']['run']}-{attempt}"
            and re.fullmatch(artifacts.HEX, proof['junit']) and proof['run_id'] and proof['search_container'])
    return fingerprint(proof)


def receipt(manifest, attempt, observations):
    require(re.fullmatch(artifacts.HEX, observations))
    return fingerprint([fingerprint(manifest), attempt, observations])


def tools(build=False):
    pins = value('M2T_RELEASE_TOOLS')
    if build:
        require(artifacts.file_hash(Path(shutil.which('skopeo'))) == pins['skopeo'])
    plugins = parse(subprocess.check_output(['docker', 'info', '--format', '{{json .ClientInfo.Plugins}}']))
    buildx, = [p for p in plugins if p['Name'] == 'buildx']
    require(artifacts.file_hash(Path(buildx['Path'])) == pins['buildx'])


def run(images, action):
    env = os.environ
    version, revision = images.current_release()
    run_id, attempt = int(env['GITHUB_RUN_ID']), int(env['GITHUB_RUN_ATTEMPT'])

    def live():
        require(images.current_release() == (version, revision))
        return gate.context(version, revision, run_id)

    ctx = live()
    if action == 'preflight':
        images.output('context', fingerprint(ctx))
        return
    if action in ('prepare', 'seal-build'):
        require(fingerprint(ctx) == env['EXPECTED_CONTEXT'])
        if action == 'prepare':
            gate.allow_build(run_id, attempt)
            tools(True)
            builder = value('M2T_RELEASE_TOOLS')['buildkit']
            require(re.fullmatch('moby/buildkit@sha256:' + artifacts.HEX, builder))
            subprocess.run(['docker', 'buildx', 'create', '--use', '--driver', 'docker-container',
                            '--driver-opt', 'image=' + builder], check=True)
            images.prepare()
        else:
            ids = {k: int(env[k.upper() + '_ID']) for k in artifacts.INPUTS}
            pair = parse(Path('release-evidence/pair.json').read_bytes())
            build = artifacts.build_record(ctx, attempt, pair, ids)
            images.output('build', canonical(build).decode())
            images.output('digest', fingerprint(build))
        return

    manifest, digest = value('BUILD'), env['BUILD_DIGEST']
    artifacts.validate_build(manifest, digest, ctx, attempt)
    pair = manifest['pair']

    def guard():
        artifacts.validate_build(manifest, digest, ctx, attempt)
        if action in ('complete', 'promote'):
            require(receipt(manifest, attempt, env['OBSERVATIONS']) == env['RECEIPT'])
            images.immutable(pair)
        require(live() == ctx)

    def put(path, method, data):
        guard()
        return delivery.write(path, method, data, env['GH_TOKEN'])

    if action == 'receipt':
        observation = observe(parse(Path('consumer-evidence/proof.json').read_bytes()), manifest, attempt)
        images.output('observations', observation)
        images.output('receipt', receipt(manifest, attempt, observation))
        images.output('attempt', attempt)
        return
    tools(action == 'publish')
    if action == 'publish':
        recover(manifest, 'package')
        recover(manifest, 'images')
        images.publish(pair, guard)
        images.immutable(pair)
        report(f"v{version} · pacote `{pair['package_sha256']}` · runner `{pair['runner']}` · Minimum `{pair['search']}` verificados.")
        return
    if action == 'consumer':
        images.immutable(pair)
        recover(manifest, 'package')
        images.assets(pair)
        require(re.fullmatch('[0-9a-f]{40}', env['M2T_FIXTURE_REVISION'])
                and fingerprint([artifacts.FIXTURE, env['M2T_FIXTURE_REVISION']]) == ctx['fixture'])
        with open(env['GITHUB_ENV'], 'a') as out:
            for key in ('revision', 'runner', 'search', 'package_sha256'):
                print(f'RELEASE_{key.upper()}={pair[key]}', file=out)
        return
    guard()
    if action == 'complete':
        recover(manifest, 'package')
        number = delivery.complete(images, version, revision, pair['runner'], images.assets(pair), put)
        images.output('number', number)
        report(f'Release {number} e dois assets verificados.')
    elif action == 'promote':
        delivery.promote(images, version, pair['runner'], int(env['RELEASE_ID']), guard)
        report('Política de canais verificada.')
    else:
        raise ValueError('unknown stage')
