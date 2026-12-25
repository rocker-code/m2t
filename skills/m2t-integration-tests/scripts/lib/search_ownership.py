"""Read-only ownership and backing facts for one locked v2 search selection."""

import json

from environment import digest
from search_runtime import docker, jvm_options

DATA = '/usr/share/opensearch/data'
SERVICES = {
    'integration': {'runner', 'search', 'amqp'},
    'graphql': {'runner', 'http', 'search', 'amqp', 'valkey'},
    'e2e': {'runner', 'http', 'relay', 'search', 'amqp', 'valkey'},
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
    if identity['scope'] in ('graphql', 'e2e'):
        wanted.update({'m2t.scope': identity['scope'], 'm2t.sandbox-id': identity['job'] or 'local'})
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


def private_network(expected, search_id=None, *, runner=None):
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
            or network.get('Internal') is not (expected['identity']['scope'] in ('graphql', 'e2e'))
            or network.get('Ingress') or network.get('Options')):
        raise ValueError('search network identity or driver is incompatible')
    peers = {}
    for peer, endpoint in (network.get('Containers') or {}).items():
        if peer == search_id:
            continue
        other = inspect('container', peer)
        other_labels = other['Config'].get('Labels') or {}
        verify_labels(other_labels, wanted)
        service = other_labels.get('com.docker.compose.service')
        peers[service] = peer
        attached = other['NetworkSettings']['Networks'].get(name) or {}
        if (other['Id'] != peer or service not in SERVICES[expected['identity']['scope']] - {'search'}
                or other.get('Name') != f'/{project}-{service}-1'
                or attached.get('NetworkID') != identifier or not endpoint.get('EndpointID')
                or attached.get('EndpointID') != endpoint['EndpointID']):
            raise ValueError('search network has an unexpected peer')
    if runner and (peers.get('runner') != runner or set(peers) != {'runner', 'amqp'}):
        raise ValueError('missing dedicated integration peers')
    return network


def verify_network(expected, container, *, original=None, runner=None):
    identifier = container['Id']
    host = container['HostConfig']
    settings = container['NetworkSettings']
    name = expected['name'] + '_default'
    networks = settings['Networks']
    if (host.get('PortBindings') or host.get('PublishAllPorts')
            or any((settings.get('Ports') or {}).values()) or host.get('NetworkMode') != name
            or set(networks) != {name} or host.get('Links')):
        raise ValueError('search is attached outside its private network or publishes a host port')
    network = private_network(expected, identifier, runner=runner)
    endpoint = networks[name]
    # A never-started Compose container has a declared network but no endpoint.
    pending_endpoint = container['State'].get('Status') == 'created' and not endpoint.get('NetworkID')
    if (original and expected['identity']['scope'] == 'integration'
            and container['State'].get('Status') == 'exited' and container['State']['Running'] is False
            and original['container_id'] == identifier and original['network_id'] == network['Id']
            and not endpoint.get('EndpointID') and identifier not in (network.get('Containers') or {})):
        pending_endpoint = not endpoint.get('NetworkID')
    if not pending_endpoint and endpoint.get('NetworkID') != network['Id']:
        raise ValueError('search network identity or driver is incompatible')
    attached = network.get('Containers') or {}
    if container['State']['Running'] and (identifier not in attached or not endpoint.get('EndpointID')
            or endpoint['EndpointID'] != attached[identifier].get('EndpointID')):
        raise ValueError('running search endpoint identity cannot be verified')
    return network['Id']


def volume_backing(expected, wanted, identifier, mounts):
    if len(mounts) != 1:
        raise ValueError('search does not have the expected dedicated Minimum data mount')
    mount = mounts[0]
    name = expected['name'] + '_search'
    if (mount.get('Type') != 'volume' or mount.get('Destination') != DATA
            or mount.get('RW') is not True or mount.get('Driver') != 'local' or mount.get('Name') != name):
        raise ValueError('search data is not on compatible dedicated backing')
    volume = inspect('volume', name)
    verify_labels(volume.get('Labels') or {}, {
        **wanted, 'com.docker.compose.volume': 'search', 'm2t.search.storage': 'minimum-v1',
    })
    if (volume.get('Name') != name or volume.get('Driver') != 'local'
            or volume.get('Scope') != 'local' or volume.get('Options')
            or not volume.get('CreatedAt') or not mount.get('Source')
            or volume.get('Mountpoint') != mount['Source']):
        raise ValueError('foreign or nonlocal search backing')
    references = docker('ps', '-aq', '--no-trunc', '--filter', 'volume=' + name, timeout=15).splitlines()
    if set(references) != {identifier}:
        raise ValueError('search backing is not exclusively referenced by the selected container')
    return volume


def observe(expected, desired, image, *, ready=False, original=None, runner=None):
    project = expected['name']
    identifier = candidates(project)
    if identifier is None:
        return None
    container = inspect('container', identifier)
    config = container['Config']
    wanted = labels_for(expected)
    verify_labels(config.get('Labels') or {}, {**wanted, 'com.docker.compose.service': 'search'})
    if container.get('Name') != f'/{project}-search-1' or container.get('Id') != identifier:
        raise ValueError('search container name or immutable identity mismatch')
    if container['Image'] != desired['image_id'] or config.get('Image') != desired['reference']:
        raise ValueError('search image is legacy or differs from the packaged Minimum')
    if any(config.get(key) != image['Config'].get(key) for key in ('Cmd', 'Entrypoint', 'User')):
        raise ValueError('search process startup does not match the verified image')
    options = [item for item in config.get('Env', []) if item.startswith('OPENSEARCH_JAVA_OPTS=')]
    if options != ['OPENSEARCH_JAVA_OPTS=' + jvm_options(desired['heap'])]:
        raise ValueError('existing search JVM settings differ from the requested Minimum settings')
    host = container['HostConfig']
    if host.get('NanoCpus') != 2_000_000_000 or any(host.get(key) for key in (
        'Tmpfs', 'CpuPeriod', 'CpuQuota', 'CpuShares', 'CpusetCpus', 'Memory', 'MemorySwap',
    )):
        raise ValueError('existing search has incompatible resource settings or mounts')
    state = container['State']
    if (state.get('Paused') or state.get('Restarting') or state.get('Dead')
            or state.get('Status') not in ('created', 'exited', 'running')):
        raise BlockingIOError('search process state is ambiguous')
    if ready and (not state['Running'] or state.get('Health', {}).get('Status') != 'healthy'):
        raise ValueError('search did not pass its Compose healthcheck')
    observation = {
        'container_id': identifier,
        'network_id': verify_network(expected, container, original=original, runner=runner),
        'backing': volume_backing(expected, wanted, identifier, container['Mounts']),
    }
    if original and (original['container_id'] != identifier or original['network_id'] != observation['network_id']
                     or original['backing_identity'] != digest(observation['backing'])):
        raise ValueError('integration search identity changed')
    return observation
