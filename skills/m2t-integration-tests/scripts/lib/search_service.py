"""Guard and attest one Minimum service while its existing scope lock is held."""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
from environment import checked_record, digest, private_directory, record_for
from environment_lifecycle import application
from search_ownership import observe
from search_runtime import docker, inspect_image, preflight, resolve


def require_empty_application(expected):
    # A deleted search container does not make the remaining application safe
    # to reinitialize: include stopped containers and orphaned scoped storage.
    project = expected['name']
    if application(expected) or any(name.startswith(project + '_') for name in
                                   docker('volume', 'ls', '--format', '{{.Name}}', timeout=15).splitlines()):
        raise ValueError('existing application backing without a compatible search container')
    for command in (('ps', '-aq'), ('volume', 'ls', '-q'), ('network', 'ls', '-q')):
        if docker(*command, '--filter', 'label=m2t.environment=' + expected['digest'], timeout=15):
            raise ValueError('unexpected application resources without a compatible search container')


def checked_image(desired):
    image = inspect_image(desired['reference'])
    if image['Id'] != desired['image_id']:
        raise ValueError('resolved Minimum search image changed')
    return image


def prepare(expected, project, skill, source):
    desired = resolve(skill, source)
    before = observe(expected, desired, checked_image(desired))
    if before is None:
        if any(path.name != 'ownership.json' for path in project.iterdir()):
            raise ValueError('existing environment record without a compatible search container')
        require_empty_application(expected)
    elif any(os.path.lexists(project / name) for name in (
        'lifecycle-deletion.json', 'database-deletion.json',
    )):
        raise ValueError('selected environment has incomplete prior lifecycle or search work')
    return {'environment': expected['digest'], 'desired': desired, 'before': before}


def check(expected, plan, *, ready=False):
    desired = plan['desired']
    current = observe(expected, desired, checked_image(desired), ready=ready)
    if plan['before'] is not None and current != plan['before']:
        raise ValueError('selected search container, backing or network changed')
    if current is None:
        if ready:
            raise ValueError('selected search container is missing after startup')
        require_empty_application(expected)
    else:
        return {
            **desired,
            'container_id': current['container_id'],
            'network_id': current['network_id'],
            'backing_identity': digest(current['backing']),
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=('preflight', 'prepare', 'start', 'check', 'identity'))
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--skill', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    args = parser.parse_args()
    expected = None
    try:
        if args.operation == 'preflight':
            preflight(os.environ)
            return 0
        selection = json.load(sys.stdin)
        expected = record_for(selection['identity'])
        if expected != {key: value for key, value in selection.items() if key != 'path'}:
            raise ValueError('selected environment identity cannot be recomputed')
        project = args.state / 'environments-v2' / expected['name']
        checked_record(project / 'ownership.json', expected)
        private_directory(project)
        path = args.directory / 'search-plan.json'
        if args.operation == 'prepare':
            plan = prepare(expected, project, args.skill, args.source)
            path.write_text(json.dumps(plan))
            print(plan['desired']['reference'], plan['desired']['heap'], sep='\t')
            return 0
        plan = json.loads(path.read_text())
        if plan['environment'] != expected['digest']:
            raise ValueError('search plan no longer matches the selected scope')
        if args.operation == 'identity':
            checked_image(plan['desired'])
            # Batch preparation can be fresh; use only effective settings and
            # immutable image here so that creating the service does not change
            # the identity between batch admission and result publication.
            print(json.dumps(plan['desired'], sort_keys=True))
        elif args.operation == 'start':
            check(expected, plan)
        else:
            print(json.dumps(check(expected, plan, ready=True), sort_keys=True))
        return 0
    except BlockingIOError:
        print('m2t: selected sandbox still has active or unverifiable application work', file=sys.stderr)
        return 73
    except (subprocess.TimeoutExpired, RuntimeError):
        print('m2t: Docker search inspection failed; check the Docker server and preserve the selection', file=sys.stderr)
        return 69
    except (KeyError, TypeError, OSError, ValueError) as error:
        detail = str(error) if type(error) is ValueError else 'search evidence unavailable'
        print(f'm2t: {detail}', file=sys.stderr)
        if expected:
            identity = expected['identity']
            command = ['m2t', '--worktree', identity['worktree'], 'down', '--scope', identity['scope']]
            if identity['job']:
                command += ['--sandbox-id', identity['job']]
            print(f'm2t: preserve {expected["name"]}; use a fresh selection or preview with '
                  f'{shlex.join(command + ["--dry-run"])} before recreating the owned disposable sandbox',
                  file=sys.stderr)
        return 78


if __name__ == '__main__':
    raise SystemExit(main())
