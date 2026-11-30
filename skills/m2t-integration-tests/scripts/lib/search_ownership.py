"""Read-only ownership and backing facts for one locked v2 search selection."""

import json
import re

from search_runtime import docker, inspect_image, DIGEST

DATA = '/usr/share/opensearch/data'
POLICY_LABEL = 'm2t.search.policy'
GENERATION_LABEL = 'm2t.search.generation'
PROFILE_LABEL = 'm2t.search.profile'
RUNTIME_LABEL = 'm2t.search.runtime'
SERVICES = {
    'integration': {'runner', 'search', 'amqp'},
    'graphql': {'runner', 'http', 'search', 'amqp', 'valkey'},
}


def inspect(kind, identifier):
    data = json.loads(docker(kind, 'inspect', '--', identifier, timeout=15))
    if not isinstance(data, list) or len(data) != 1:
        raise ValueError('ambiguous search resource inspection')
    return data[0]


def labels_for(expected):
    project = expected['name']
    identity = expected['identity']
    wanted = {
        'm2t.instance': project, 'm2t.environment': expected['digest'],
        'm2t.worktree': identity['worktree'], 'com.docker.compose.project': project,
    }
    if identity['scope'] == 'graphql':
        wanted.update({'m2t.scope': 'graphql', 'm2t.sandbox-id': identity['job'] or 'local'})
    return wanted


def verify_labels(actual, wanted):
    if any(actual.get(key) != value for key, value in wanted.items()):
        raise ValueError('search resource has conflicting ownership labels')


def candidates(project):
    name = '/' + project + '-search-1'
    selected = set(docker('ps', '-aq', '--no-trunc', '--filter',
                          'label=com.docker.compose.project=' + project,
                          '--filter', 'label=com.docker.compose.service=search', timeout=15).splitlines())
    selected.update(docker('ps', '-aq', '--no-trunc', '--filter', 'name=^' + name + '$', timeout=15).splitlines())
    if len(selected) > 1:
        raise ValueError('ambiguous search containers in the selected project')
    return next(iter(selected), None)


def private_network(expected, search_id=None):
    project = expected['name']
    name = project + '_default'
    listed = docker('network', 'ls', '--no-trunc', '--format', '{{.ID}} {{.Name}}',
                    '--filter', 'name=^' + name + '$', timeout=15).splitlines()
    if not listed and search_id is None:
        return None
    if len(listed) != 1:
        raise ValueError('selected private search network is missing or ambiguous')
    identifier, listed_name = listed[0].split(' ', 1)
    network = inspect('network', identifier)
    wanted = labels_for(expected)
    verify_labels(network.get('Labels') or {}, {**wanted, 'com.docker.compose.network': 'default'})
    if (listed_name != name or network.get('Name') != name or network.get('Id') != identifier
            or network.get('Driver') != 'bridge' or network.get('Scope') != 'local'
            or network.get('Internal') is not (expected['identity']['scope'] == 'graphql')
            or network.get('Ingress') or network.get('Options')):
        raise ValueError('search network identity or driver is incompatible')
    for peer, endpoint in (network.get('Containers') or {}).items():
        if peer == search_id:
            continue
        other = inspect('container', peer)
        other_labels = other['Config'].get('Labels') or {}
        verify_labels(other_labels, wanted)
        service = other_labels.get('com.docker.compose.service')
        attached = other['NetworkSettings']['Networks'].get(name) or {}
        if (other['Id'] != peer or service not in SERVICES[expected['identity']['scope']] - {'search'}
                or other.get('Name') != f'/{project}-{service}-1'
                or attached.get('NetworkID') != identifier or not endpoint.get('EndpointID')
                or attached.get('EndpointID') != endpoint['EndpointID']):
            raise ValueError('search network has an unexpected peer')
    return network


def verify_network(expected, container):
    identifier = container['Id']
    host = container['HostConfig']
    settings = container['NetworkSettings']
    name = expected['name'] + '_default'
    networks = settings['Networks']
    if (host.get('PortBindings') or host.get('PublishAllPorts')
            or any((settings.get('Ports') or {}).values()) or host.get('NetworkMode') != name
            or set(networks) != {name} or host.get('Links')):
        raise ValueError('search is attached outside its private network or publishes a host port')
    network = private_network(expected, identifier)
    endpoint = networks[name]
    # A never-started Compose container has a declared network but no endpoint.
    pending_endpoint = container['State'].get('Status') == 'created' and not endpoint.get('NetworkID')
    if not pending_endpoint and endpoint.get('NetworkID') != network['Id']:
        raise ValueError('search network identity or driver is incompatible')
    attached = network.get('Containers') or {}
    if container['State']['Running'] and (identifier not in attached or not endpoint.get('EndpointID')
            or endpoint['EndpointID'] != attached[identifier].get('EndpointID')):
        raise ValueError('running search endpoint identity cannot be verified')
    return network['Id']


def volume_backing(expected, wanted, identifier, mounts, generation, image):
    if not mounts and generation is None:
        return None  # The legacy Full distribution keeps data in its container layer.
    if len(mounts) != 1:
        raise ValueError('search storage has unclassified mounts')
    mount = mounts[0]
    if (mount.get('Type') != 'volume' or mount.get('Destination') != DATA
            or mount.get('RW') is not True or mount.get('Driver') != 'local'):
        raise ValueError('search data is not on compatible dedicated backing')
    name = mount['Name']
    volume = inspect('volume', name)
    labels = volume.get('Labels') or {}
    if (volume.get('Name') != name or volume.get('Driver') != 'local'
            or volume.get('Scope') != 'local' or volume.get('Options')
            or volume.get('Mountpoint') != mount.get('Source')):
        raise ValueError('foreign or nonlocal search backing')
    if generation is not None:
        if name != expected['name'] + '_search':
            raise ValueError('managed search uses unexpected backing')
        verify_labels(labels, {**wanted, 'com.docker.compose.volume': 'search', GENERATION_LABEL: generation})
    elif (not re.fullmatch(r'[a-f0-9]{64}', name) or 'com.docker.volume.anonymous' not in labels
            or set(labels) != {'com.docker.volume.anonymous'} or DATA not in (image['Config'].get('Volumes') or {})):
        raise ValueError('legacy search storage is not a verified image-owned anonymous mount')
    references = docker('ps', '-aq', '--no-trunc', '--filter', 'volume=' + name, timeout=15).splitlines()
    if set(references) != {identifier}:
        raise ValueError('search backing is not exclusively referenced by the selected container')
    return {'name': name, 'created': volume.get('CreatedAt'), 'driver': volume['Driver'],
            'mountpoint': volume['Mountpoint'], 'generation': generation}


def observe(expected):
    project = expected['name']
    identifier = candidates(project)
    if identifier is None:
        return None
    container = inspect('container', identifier)
    config = container['Config']
    labels = config.get('Labels') or {}
    wanted = labels_for(expected)
    verify_labels(labels, {**wanted, 'com.docker.compose.service': 'search'})
    if container.get('Name') != f'/{project}-search-1' or container.get('Id') != identifier:
        raise ValueError('search container name or immutable identity mismatch')
    network = verify_network(expected, container)
    image_id = container['Image']
    reference = config.get('Image')
    if not isinstance(reference, str) or not reference or not re.fullmatch(DIGEST, image_id):
        raise ValueError('missing search image reference or immutable ID')
    image = inspect_image(image_id)
    if (image['Id'] != image_id or config.get('Cmd') != image['Config'].get('Cmd')
            or config.get('Entrypoint') != image['Config'].get('Entrypoint')
            or config.get('User') != image['Config'].get('User')):
        raise ValueError('search process startup does not match the inspected image')
    if container['HostConfig'].get('Tmpfs'):
        raise ValueError('search has a foreign tmpfs mount')
    state = container['State']
    if state.get('Paused') or state.get('Restarting') or state.get('Dead'):
        raise ValueError('search process state is ambiguous')
    policy = labels.get(POLICY_LABEL)
    generation = labels.get(GENERATION_LABEL)
    runtime = labels.get(RUNTIME_LABEL)
    profile = labels.get(PROFILE_LABEL)
    if (policy, generation) != (None, None) and (policy != '1' or not re.fullmatch(r'[a-f0-9]{32}', generation or '')):
        raise ValueError('unknown or incomplete managed search provenance')
    if policy and (not re.fullmatch(r'[a-f0-9]{64}', runtime or '') or profile not in
                   ('minimum', 'full', 'stock', 'custom', 'legacy')):
        raise ValueError('managed search is missing verified runtime and profile labels')
    backing = volume_backing(expected, wanted, identifier, container.get('Mounts', []), generation, image)
    options = [value.removeprefix('OPENSEARCH_JAVA_OPTS=') for value in config.get('Env', [])
               if value.startswith('OPENSEARCH_JAVA_OPTS=')]
    if len(options) != 1:
        raise ValueError('search JVM options are missing or ambiguous')
    minimum = re.findall(r'(?:^| )-Xms([0-9]+[kKmMgGtT]?)(?= |$)', options[0])
    maximum = re.findall(r'(?:^| )-Xmx([0-9]+[kKmMgGtT]?)(?= |$)', options[0])
    if not minimum or minimum != maximum or len(minimum) != 1:
        raise ValueError('search JVM heap flags cannot be verified')
    return {
        'container_id': identifier, 'network_id': network, 'backing': backing,
        'mounts': container['Mounts'], 'policy': policy, 'image_id': image_id,
        'runtime': runtime, 'profile': profile,
        'reference': reference, 'heap': minimum[0], 'jvm_options': options[0],
        'resources': {name: container['HostConfig'].get(name) for name in
                      ('NanoCpus', 'CpuPeriod', 'CpuQuota', 'CpuShares', 'CpusetCpus', 'Memory', 'MemorySwap', 'Ulimits')},
        'manifest_identity': sorted(image.get('RepoDigests') or []),
    }


def legacy_request(observation):
    if observation is None or (observation['policy'] is not None and observation.get('profile') != 'legacy'):
        return None
    # Check the actual literal local reference without pulling it. A retagged
    # reference must not authorize adopting the former image's storage.
    image = inspect_image(observation['reference'])
    if image['Id'] != observation['image_id']:
        raise ValueError('legacy search tag no longer identifies its running image; select a compatible exact image')
    return {key: observation[key] for key in
            ('image_id', 'reference', 'heap', 'jvm_options', 'resources', 'manifest_identity')}
