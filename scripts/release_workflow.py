"""Stage entry points. Only the producer can build; consumers recover by immutable ID."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import traceback

from distribution import parse, require, sha256
import release_artifacts as artifacts
import release_delivery as delivery
import release_gate as gate
from release_qualification import canonical, fingerprint, qualify, EVIDENCE


def value(name):
    return parse(os.environ[name].encode())


def report(message):
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as output:
        print(message, file=output)


def change_summary(changes):
    lines = ['Imagem | Componentes (+ / alterados / −) | Decisões (+ / alteradas / −)', '---|---|---']
    for kind in ('runner', 'search'):
        columns = [kind]
        for section in ('components', 'decisions'):
            counts = [changes[kind][section][k] for k in ('added', 'changed', 'removed')]
            require(all(type(n) is int and n >= 0 for n in counts))
            columns.append(' / '.join(map(str, counts)))
        lines.append(' | '.join(columns))
    return '\n'.join(lines)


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


def receipt(manifest, attempt, decision, proof):
    item = proof['artifact']
    ctx = manifest['context']
    meta = artifacts.metadata('proof', item['id'], ctx['run'], ctx['revision'], attempt)
    require(meta.items() <= item.items() and re.fullmatch(artifacts.HEX, proof['observations']))
    return fingerprint([fingerprint(manifest), attempt, decision, proof])


def tools(policy, build=False):
    pins = policy['tools']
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
        return gate.policy_check(version, revision, run_id, attempt)

    ctx, policy, actors = live()
    if action == 'preflight':
        images.output('policy', ctx['policy'])
        return
    if action in ('prepare', 'seal-build'):
        require(ctx['policy'] == env['EXPECTED_POLICY'])
        if action == 'prepare':
            tools(policy, True)
            builder = policy['tools']['buildkit']
            require(re.fullmatch('moby/buildkit@sha256:' + artifacts.HEX, builder))
            subprocess.run(['docker', 'buildx', 'create', '--use', '--driver', 'docker-container',
                            '--driver-opt', 'image=' + builder], check=True)
            images.prepare()
        else:
            ids = {k: int(env[k.upper() + '_ID']) for k in artifacts.INPUTS}
            pair = parse((EVIDENCE / 'pair.json').read_bytes())
            build = artifacts.build_record(artifacts.build_context(ctx, policy), attempt, pair, ids)
            images.output('build', canonical(build).decode())
            images.output('digest', fingerprint(build))
        return
    if action in ('restore-build', 'qualify', 'freeze'):
        build = value('BUILD')
        artifacts.validate_build(build, env['BUILD_DIGEST'], artifacts.build_context(ctx, policy), attempt)
        stamp = EVIDENCE / 'qualification.json'
        if action == 'restore-build':
            for role in artifacts.INPUTS:
                recover(build, role)
            images.assets(build['pair'])
            (EVIDENCE / 'pair.json').write_bytes(canonical(build['pair']))
            stamp.write_bytes(canonical(ctx))
            return
        require(parse(stamp.read_bytes()) == ctx)
        if action == 'qualify':
            try:
                require(sha256(env['BASELINE_KEY'].encode()) == policy['anchor'])
                pair = qualify(images, ctx['baseline'], policy['tools'])
                delivery.source_preflight(pair)
                (EVIDENCE / 'qualified.json').write_bytes(canonical(pair))
            except Exception as error:
                # Keep the failing check and safe disposition fingerprint, never
                # HTTP exceptions containing private baseline URLs or credentials.
                reason = str(error) if type(error) is ValueError and str(error).startswith('new inventory or risk ') else type(error).__name__
                (EVIDENCE / 'failure.txt').write_text(''.join(traceback.format_tb(error.__traceback__)) + reason)
                raise
        else:
            pair = parse((EVIDENCE / 'qualified.json').read_bytes())
            ids = {k: int(env[k.upper() + '_ID']) for k in ('sources', 'diagnostics')}
            manifest = artifacts.freeze(ctx, attempt, pair, ids, build)
            images.output('manifest', canonical(manifest).decode())
            images.output('digest', fingerprint(manifest))
        return

    manifest, digest = value('MANIFEST'), env['DIGEST']
    artifacts.validate(manifest, digest, ctx, attempt)
    pair = manifest['pair']
    if action == 'summary':
        request = gate.challenge(artifacts.read(f'actions/runs/{run_id}/approvals'), digest, run_id, attempt, actors)
        images.output('request', canonical(request).decode())
        images.output('attempt', attempt)
        channels = 'Latest e aliases elegíveis' if images.version_key(version)[3] else 'pré-release sem aliases'
        report(f"""### v{version} · `{revision}`
Run {run_id}, build {manifest['builder']}, qualificação {manifest['producer']}, aprovação {attempt}. Manifesto `{digest}`.

Pacote `{pair['package_sha256']}` · runner `{pair['runner']}` · Minimum `{pair['search_index']}` / `{pair['search']}`.

Git, OCI, SPDX, SLSA, licenças e scans verificados. {pair['components']} componentes cobertos;
0 mudanças de risco sem decisão. Fontes `{pair['sources']}` antes de GHCR.
Após prova instalada: dois assets, {channels}. Validade Unix: {manifest['expires']}.

{change_summary(pair['changes'])}

Para autorizar estas escritas, use exatamente este comentário em **release**: `{request['code']}`""")
        return

    def approved(current):
        context, config, identities = current
        require(context == ctx and identities == actors and time.time() < manifest['expires'])
        return gate.decision(value('REQUEST'), digest, run_id, attempt, identities, config['environments']['release'])

    decision = approved((ctx, policy, actors))
    if action == 'approve':
        require(live() == (ctx, policy, actors))
        images.output('decision', decision)
        images.output('attempt', attempt)
        images.output('digest', digest)
        return
    require(decision == env['DECISION'])

    def guard():
        artifacts.validate(manifest, digest, ctx, attempt)
        if action in ('complete', 'promote'):
            require(receipt(manifest, attempt, decision, value('PROOF')) == env['RECEIPT'])
        require(approved(live()) == decision and time.time() < manifest['expires'])

    def put(path, method, data):
        guard()
        return delivery.write(path, method, data, env['GH_TOKEN'])

    if action == 'source':
        recover(manifest, 'sources')
        commit = delivery.sources(pair, guard, env['GH_TOKEN'])
        images.output('commit', commit)
        report(f"Fontes verificadas: https://github.com/{artifacts.REPO}/tree/{commit}/{pair['sources']}")
        return
    if action == 'receipt':
        observation = observe(parse(Path('consumer-evidence/proof.json').read_bytes()), manifest, attempt)
        proof = dict(observations=observation,
                     artifact=artifacts.artifact('proof', int(env['PROOF_ID']), ctx, attempt))
        images.output('proof', canonical(proof).decode())
        images.output('receipt', receipt(manifest, attempt, decision, proof))
        images.output('attempt', attempt)
        return
    delivery.anonymous(pair['sources'], env['SOURCE_COMMIT'])
    tools(policy, action == 'publish')
    if action == 'publish':
        recover(manifest, 'package')
        recover(manifest, 'images')
        images.publish(pair, guard)
        images.immutable(pair)
        report('Tags imutáveis e Minimum verificados.')
        return
    images.immutable(pair)
    if action == 'consumer':
        recover(manifest, 'package')
        images.assets(pair)
        require(re.fullmatch('[0-9a-f]{40}', env['M2T_FIXTURE_REVISION'])
                and fingerprint([artifacts.FIXTURE, env['M2T_FIXTURE_REVISION']]) == policy['fixture'])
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
