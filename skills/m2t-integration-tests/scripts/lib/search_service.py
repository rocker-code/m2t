"""Plan and attest the search service under the selected v2 execution lock."""

import argparse
import os
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from database_provision import atomic_json, read_private
from database_sql import empty_schema_identity
from environment import checked_record, digest, private_directory, record_for
from search_ownership import (
    DATA, GENERATION_LABEL, POLICY_LABEL, PROFILE_LABEL, RUNTIME_LABEL, inspect, labels_for, legacy_request, observe,
    private_network,
)
from search_runtime import docker, inspect_image, resolve

PROFILE = ('minimum', 'full', 'stock', 'custom', 'legacy')


def select(expected, skill, source, pending=None, *, bootstrapping=False):
    before = observe(expected)
    network = before['network_id'] if before else (private_network(expected) or {}).get('Id')
    if pending and pending['original'] and network != pending['original']['network_id']:
        raise ValueError('private network changed during the selected search transition')
    inherit = not (os.environ.get('M2T_SEARCH_IMAGE') or os.environ.get('M2T_SEARCH_PROFILE'))
    original = pending['original'] if pending else before
    legacy = legacy_request(original) if inherit else None
    settings = resolve(skill, source, legacy=legacy)
    stable = {key: settings[key] for key in ('profile', 'reference', 'image_id', 'heap', 'jvm_options')}
    if stable['profile'] not in PROFILE:
        raise ValueError('unknown search profile')
    stable['identity'] = digest(settings)
    stable['manifest_identity'] = settings['manifest_identity']
    if legacy is not None:
        stable['cpus'] = (legacy['resources'].get('NanoCpus') or 0) / 1e9 or None
        stable['legacy_resources'] = legacy['resources']
    else:
        stable['cpus'] = settings['cpus']
    current_generation = (before['backing'] or {}).get('generation') if before else None
    prior_generation = current_generation or (before['container_id'] if before else None)
    if pending:
        prior_goal = pending['goal']
        stable['generation'] = prior_goal['generation'] if prior_goal['identity'] == stable['identity'] else (
            digest({'scope': expected['digest'], 'runtime': stable['identity'], 'previous': prior_goal['generation']})[:32]
        )
        action = 'replace'
    elif bootstrapping:
        # The attempt generation must not depend on whether Compose managed
        # to create a container before the previous invocation stopped.
        stable['generation'] = new_generation(expected, stable['identity'])
        action = 'new'
    elif before and legacy is not None and before['jvm_options'] == stable['jvm_options']:
        stable['generation'] = current_generation
        if current_generation is None:
            stable['legacy_backing'] = digest([before['container_id'], before['mounts']])
        action = 'keep'
    elif before and current_generation and before['runtime'] == stable['identity'] and current_matches(before, stable):
        stable['generation'] = current_generation
        action = 'keep'
    else:
        stable['generation'] = new_generation(expected, stable['identity'], prior_generation)
        action = 'replace' if before else 'new'
    return {'expected': expected, 'desired': stable, 'before': before, 'action': action, 'network_id': network,
            'transition': pending['id'] if pending else (secrets.token_hex(16) if action == 'replace' else None)}


def new_generation(expected, runtime, previous=None):
    return digest({'scope': expected['digest'], 'runtime': runtime, 'previous': previous})[:32]


def current_matches(current, wanted):
    return (
        all(current[key] == wanted[key] for key in ('reference', 'image_id', 'jvm_options')) and
        (current['resources'].get('NanoCpus') or 0) == (wanted['cpus'] or 0) * 1e9
    )


def load_transition(path, expected):
    try:
        pending = json.loads(read_private(path))
    except FileNotFoundError:
        return None
    if (pending['version'] != 1 or pending['environment'] != expected['digest']
            or pending['phase'] not in ('reserved', 'removing', 'replacing')
            or not re.fullmatch(r'[a-f0-9]{32}', pending['id'])):
        raise ValueError('search transition journal does not match the selected scope')
    return pending


def load_bootstrap(path, expected):
    try:
        saved = json.loads(read_private(path))
    except FileNotFoundError:
        return None
    if (not isinstance(saved, dict) or set(saved) != {'version', 'environment', 'database', 'generation'}
            or saved['version'] != 1 or saved['environment'] != expected['digest']
            or not re.fullmatch(r'[a-f0-9]{32}', saved['generation'])):
        raise ValueError('search bootstrap receipt does not match the selected scope')
    return saved


def bootstrap_backing(expected, generation, current):
    volume = named_backing(expected, {generation})
    if current and (not volume or not current['backing'] or current['backing']['name'] != volume['Name']
                    or current['backing']['generation'] != generation
                    or new_generation(expected, current['runtime']) != generation):
        raise ValueError('search container does not belong to the incomplete bootstrap')
    if volume:
        references = set(docker('ps', '-aq', '--no-trunc', '--filter', 'volume=' + volume['Name'],
                                timeout=15).splitlines())
        if references != ({current['container_id']} if current else set()):
            raise ValueError('managed search bootstrap volume is externally referenced')
    return volume


def bootstrap(plan, state, path, current, *, admit=False, start=False):
    expected = plan['expected']
    saved = load_bootstrap(path, expected)
    receipt = {'version': 1, 'environment': expected['digest'],
               'database': empty_schema_identity(state, expected),
               'generation': plan['desired']['generation']}
    if saved is None:
        if not admit or current:
            raise ValueError('missing scoped search bootstrap authority')
        project = expected['name']
        volumes = docker('volume', 'ls', '--format', '{{.Name}}', timeout=15).splitlines()
        if any(name.startswith(project + '_') for name in volumes):
            raise ValueError('previous application backing without search proof; preserve the selected scope')
        atomic_json(path, receipt)
        return
    if saved['database'] != receipt['database']:
        raise ValueError('scoped search bootstrap no longer matches the owned empty database')

    old_generation = saved['generation']
    volume = bootstrap_backing(expected, old_generation, current)
    if saved == receipt:
        if current:
            attest(plan)
        return
    if admit:
        plan['bootstrap_redirect'] = {'generation': old_generation, 'volume': volume}
        return
    if (not start or current != plan['before']
            or plan.get('bootstrap_redirect') != {'generation': old_generation, 'volume': volume}):
        raise ValueError('search bootstrap changed after redirect planning')

    # A bootstrap receipt precedes all application backing and is retired
    # before Magento can install or publish a baseline. The live empty-schema
    # proof above, under the same scope lock, also rules out installed state.
    # Keep the old receipt durable until the exact partial backing is gone.
    # A crash between Docker operations leaves the remaining old resources
    # attributable to that receipt; a crash after the write retries the goal.
    remove_search(expected, current, volume, {old_generation})
    if observe(expected) or named_backing(expected, {old_generation}):
        raise ValueError('search bootstrap backing still present after removal')
    atomic_json(path, receipt)


def retire(path):
    path.unlink()
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def named_backing(expected, allowed_generations):
    name = expected['name'] + '_search'
    names = docker('volume', 'ls', '--format', '{{.Name}}', timeout=15).splitlines()
    if name not in names:
        return None
    volume = inspect('volume', name)
    labels = volume.get('Labels') or {}
    if (volume.get('Name') != name or volume.get('Driver') != 'local' or volume.get('Scope') != 'local'
            or volume.get('Options') or labels.get(GENERATION_LABEL) not in allowed_generations
            or labels.get('com.docker.compose.volume') != 'search'
            or any(labels.get(key) != value for key, value in labels_for(expected).items())):
        raise ValueError('unexpected or foreign managed search volume; preserve it')
    return volume


def graphql_state_backing(expected):
    name = expected['name'] + '_state'
    backing = inspect('volume', name)
    wanted = {**labels_for(expected), 'com.docker.compose.volume': 'state'}
    if (backing.get('Name') != name or backing.get('Driver') != 'local' or backing.get('Scope') != 'local'
            or backing.get('Options') or not backing.get('CreatedAt') or not backing.get('Mountpoint')
            or any((backing.get('Labels') or {}).get(key) != value for key, value in wanted.items())):
        raise ValueError('GraphQL proof backing cannot be verified')
    return digest(backing)


def unchanged_reservation(expected, pending, current):
    if (not pending or pending['phase'] != 'reserved' or not current
            or current != pending['original'] or current != pending['before']
            or not pending.get('application_state')
            or pending['application_state'] != graphql_state_backing(expected)):
        raise ValueError('search reservation has possible effects; retain the original proof and backing')
    generation = (current['backing'] or {}).get('generation')
    named_backing(expected, {generation} if generation else set())
    return pending


def cancel(plan, path):
    expected = plan['expected']
    pending = unchanged_reservation(expected, load_transition(path, expected), observe(expected))
    if plan['action'] != 'cancel' or pending['id'] != plan['transition']:
        raise ValueError('search reservation cancellation does not match the selected plan')
    retire(path)
    return {**plan, 'action': 'keep', 'transition': None}


def replace(plan, path, *, mutate):
    expected, before, wanted = plan['expected'], plan['before'], plan['desired']
    pending = load_transition(path, expected)
    if plan['action'] != 'replace' or (pending and pending['id'] != plan['transition']):
        raise ValueError('replacement lacks selected transition authority')
    current = observe(expected)
    network = current['network_id'] if current else (private_network(expected) or {}).get('Id')
    if network != plan.get('network_id'):
        raise ValueError('private search network changed after preparation')
    if current != before or inspect_image(wanted['reference'])['Id'] != wanted['image_id']:
        raise ValueError('search identity changed after preparation; preserve the selected sandbox')
    if pending:
        goal = pending['goal']
        if current and current not in (pending['original'], pending['before']) and not (
            current_matches(current, goal) and current['runtime'] == goal['identity'] and current['backing']
            and current['backing']['generation'] == goal['generation']
        ):
            raise ValueError('search replacement no longer matches recorded container authority')
    elif not current:
        raise ValueError('search transition has no old container or journal')

    generations = {wanted['generation']}
    if pending:
        generations.update(pending['authorized_generations'])
    if current and current['backing'] and current['backing']['generation']:
        generations.add(current['backing']['generation'])
    volume = named_backing(expected, generations)
    if volume is not None:
        references = set(docker('ps', '-aq', '--no-trunc', '--filter',
                                'volume=' + volume['Name'], timeout=15).splitlines())
        allowed = {current['container_id']} if current and current['backing'] and (
            current['backing']['name'] == volume['Name']) else set()
        if references != allowed:
            raise ValueError('search backing is still referenced outside this transition')
    application_state = None
    if expected['identity']['scope'] == 'graphql':
        application_state = graphql_state_backing(expected)
        if pending and pending.get('application_state') != application_state:
            raise ValueError('GraphQL proof backing changed during search replacement')
    receipt = {
        'version': 1, 'environment': expected['digest'], 'id': plan['transition'],
        'original': pending['original'] if pending else current, 'before': current, 'goal': wanted,
        'authorized_generations': sorted(
            {wanted['generation']} | ({volume['Labels'][GENERATION_LABEL]} if volume else set())
        ),
        'application_state': application_state,
        # A retry never makes a previously mutating journal cancellable.
        'phase': 'removing' if mutate else pending['phase'] if pending else 'reserved',
    }
    atomic_json(path, receipt)
    if not mutate:
        return
    remove_search(expected, current, volume, generations)
    atomic_json(path, {**receipt, 'phase': 'replacing'})


def remove_search(expected, current, volume, generations):
    if current:
        if observe(expected) != current:
            raise ValueError('search changed before container removal')
        docker('stop', '--time', '30', current['container_id'], timeout=45)
        if observe(expected) != current:
            raise ValueError('search identity changed during stop; preserve it')
        docker('rm', current['container_id'], timeout=15)
    if volume is not None:
        if named_backing(expected, generations) != volume or docker(
            'ps', '-aq', '--no-trunc', '--filter', 'volume=' + volume['Name'], timeout=15
        ):
            raise ValueError('search backing changed or gained a reference; preserve it')
        docker('volume', 'rm', volume['Name'], timeout=30)


def overlay(plan):
    expected, wanted = plan['expected'], plan['desired']
    labels = {key: value.replace('$', '$$') for key, value in labels_for(expected).items()
              if key != 'com.docker.compose.project'}
    labels[GENERATION_LABEL] = wanted['generation']
    service = {
        'image': wanted['reference'].replace('$', '$$'),
        'pull_policy': 'never',
        'environment': {'OPENSEARCH_JAVA_OPTS': wanted['jvm_options']},
        'labels': {**labels, POLICY_LABEL: '1', PROFILE_LABEL: wanted['profile'], RUNTIME_LABEL: wanted['identity']},
        'volumes': [{'type': 'volume', 'source': 'search', 'target': DATA}],
    }
    if wanted['cpus']:
        service['cpus'] = wanted['cpus']
    resources = wanted.get('legacy_resources', {})
    for observed, field in (('CpuPeriod', 'cpu_period'), ('CpuQuota', 'cpu_quota'), ('CpuShares', 'cpu_shares'),
                            ('CpusetCpus', 'cpuset'), ('Memory', 'mem_limit'), ('MemorySwap', 'memswap_limit')):
        if resources.get(observed):
            service[field] = resources[observed]
    if resources.get('Ulimits'):
        service['ulimits'] = {item['Name']: {'soft': item['Soft'], 'hard': item['Hard']}
                              for item in resources['Ulimits']}
    return {'services': {'search': service}, 'volumes': {'search': {'labels': labels}}}


def attest(plan):
    current = observe(plan['expected'])
    if not current:
        raise ValueError('search container missing after Compose startup')
    if plan.get('network_id') and current['network_id'] != plan['network_id']:
        raise ValueError('private search network changed during startup')
    if plan['action'] == 'keep':
        if current != plan['before']:
            raise ValueError('search container, image, network or mounts changed during reuse')
    elif not current_matches(current, plan['desired']) or not current['backing'] or (
        current['runtime'] != plan['desired']['identity'] or
        current['backing']['generation'] != plan['desired']['generation']
    ):
        raise ValueError('running search does not match the resolved image, JVM settings or backing')
    return current


def ready(plan, timeout):
    current = attest(plan)
    end = time.monotonic() + timeout
    while True:
        state = inspect('container', current['container_id'])['State']
        if state['Running'] and state.get('Health', {}).get('Status') == 'healthy':
            return attest(plan)
        if time.monotonic() >= end or not state['Running']:
            raise TimeoutError('search did not pass its existing healthcheck')
        time.sleep(min(1, max(0, end - time.monotonic())))


def safe_reference(ref):
    if not isinstance(ref, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/@-]{0,255}', ref):
        return False
    return '://' not in ref and 'token' not in ref.lower() and 'secret' not in ref.lower()


def evidence(plan, current=None):
    wanted = plan['desired']
    report = {key: wanted[key] for key in ('profile', 'image_id', 'heap', 'cpus', 'identity', 'generation')}
    report['reference'] = wanted['reference'] if safe_reference(wanted['reference']) else None
    report['manifests'] = [ref for ref in wanted['manifest_identity'] if safe_reference(ref)]
    if 'legacy_backing' in wanted:
        report['backing_identity'] = wanted['legacy_backing']
    if current:
        report['backing_identity'] = digest([current['container_id'], current['backing'], current['mounts']])
        report['container_id'] = current['container_id']
        report['network_id'] = current['network_id']
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=('plan', 'identity', 'transition-id', 'reserve', 'replace', 'cancel', 'pre-start', 'start', 'check', 'finish'))
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--skill', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--timeout', type=int)
    args = parser.parse_args()
    try:
        selection = json.load(sys.stdin)
        expected = record_for(selection['identity'])
        if expected != {key: value for key, value in selection.items() if key != 'path'}:
            raise ValueError('selected environment identity cannot be recomputed')
        project = args.state / 'environments-v2' / expected['name']
        if not project.is_dir() or project.is_symlink():
            raise ValueError('selected environment has no private ownership record')
        private_directory(project)
        checked_record(project / 'ownership.json', expected)
        plan_path = args.directory / 'search-plan.json'
        transition_path = project / 'search-transition.json'
        bootstrap_path = project / 'search-bootstrap.json'
        if args.operation in ('plan', 'identity'):
            pending = load_transition(transition_path, expected)
            receipt = load_bootstrap(bootstrap_path, expected)
            if pending and receipt:
                raise ValueError('conflicting search bootstrap and replacement authority')
            plan = select(expected, args.skill, args.source, pending, bootstrapping=receipt is not None)
            if args.operation == 'identity':
                report = evidence(plan)
                if pending:
                    report['pending_transition'] = pending['id']
                print(json.dumps(report, sort_keys=True))
                return 0
            if expected['identity']['scope'] == 'graphql' and pending and pending['phase'] == 'reserved':
                original = select(expected, args.skill, args.source)
                if original['action'] == 'keep':
                    unchanged_reservation(expected, pending, original['before'])
                    plan = {**original, 'action': 'cancel', 'transition': pending['id']}
            if plan['action'] == 'new':
                bootstrap(plan, args.state, bootstrap_path, plan['before'], admit=True)
            plan_path.write_text(json.dumps(plan))
            if plan['action'] in ('new', 'replace'):
                (args.directory / 'search-compose.json').write_text(json.dumps(overlay(plan)))
            print(plan['action'])
        else:
            plan = json.loads(plan_path.read_text())
            if plan['expected'] != expected:
                raise ValueError('search plan no longer matches the selected scope')
            if args.operation == 'transition-id':
                if plan['action'] not in ('replace', 'cancel'):
                    raise ValueError('selected search does not have a transition')
                print(plan['transition'])
            elif args.operation in ('reserve', 'replace'):
                replace(plan, transition_path, mutate=args.operation == 'replace')
            elif args.operation == 'cancel':
                plan_path.write_text(json.dumps(cancel(plan, transition_path)))
            elif args.operation == 'finish':
                pending = load_transition(transition_path, expected)
                if not pending or pending['phase'] != 'replacing' or (
                        pending['id'] != plan['transition'] or pending['goal'] != plan['desired']
                    ):
                    raise ValueError('search materialization does not match the pending replacement')
                ready(plan, args.timeout)
                retire(transition_path)
            elif args.operation in ('pre-start', 'start'):
                current = observe(expected)
                network = current['network_id'] if current else (private_network(expected) or {}).get('Id')
                if network != plan['network_id'] and not (plan['action'] == 'new' and plan['network_id'] is None):
                    raise ValueError('private search network changed before Compose startup')
                if args.operation == 'pre-start':
                    if current != plan['before']:
                        raise ValueError('search changed before preparing the scoped runner')
                    if plan['action'] == 'cancel':
                        unchanged_reservation(expected, load_transition(transition_path, expected), current)
                    return 0
                if plan['action'] == 'new':
                    if inspect_image(plan['desired']['reference'])['Id'] != plan['desired']['image_id']:
                        raise ValueError('resolved search image changed before Compose startup')
                    bootstrap(plan, args.state, bootstrap_path, current, start=True)
                    if network != plan['network_id']:
                        plan['network_id'] = network
                        plan_path.write_text(json.dumps(plan))
                if plan['action'] == 'replace':
                    pending = load_transition(transition_path, expected)
                    if not pending or pending['phase'] != 'replacing' or (
                        pending['id'] != plan['transition'] or pending['goal'] != plan['desired']
                    ):
                        raise ValueError('replacement was not authorized by the scoped transition')
                    if current and (not current_matches(current, plan['desired']) or
                                    current['runtime'] != plan['desired']['identity'] or not current['backing'] or
                                    current['backing']['generation'] != plan['desired']['generation']):
                        raise ValueError('old search remains attached; preserve it')
                    named_backing(expected, {plan['desired']['generation']})
                if plan['action'] == 'keep':
                    current = attest(plan)
                    state = inspect('container', current['container_id'])['State']
                    if not state['Running']:
                        docker('start', current['container_id'], timeout=args.timeout)
                    ready(plan, args.timeout)
                elif plan['action'] == 'replace' and inspect_image(plan['desired']['reference'])['Id'] != plan['desired']['image_id']:
                    raise ValueError('resolved search image changed before Compose startup')
            else:
                current = ready(plan, args.timeout)
                if plan['action'] == 'new':
                    # Retire this authority before handing control to Magento.
                    bootstrap(plan, args.state, bootstrap_path, current)
                    retire(bootstrap_path)
                print(json.dumps(evidence(plan, current), sort_keys=True))
        return 0
    except BlockingIOError:
        print("m2t: selected sandbox still has active database or application work", file=sys.stderr)
        return 73
    except (TimeoutError, subprocess.TimeoutExpired):
        print('m2t: search did not become healthy; use M2T_SEARCH_PROFILE=full or a compatible M2T_SEARCH_IMAGE', file=sys.stderr)
        return 69
    except (KeyError, TypeError, OSError, ValueError, RuntimeError) as error:
        detail = str(error) if type(error) is ValueError and not isinstance(error, json.JSONDecodeError) else 'search evidence unavailable'
        print(f'm2t: {detail}; preserve the selected sandbox and verify OpenSearch configuration', file=sys.stderr)
        return 78


if __name__ == '__main__':
    raise SystemExit(main())
