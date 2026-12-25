#!/usr/bin/env python3
"""Check the documented channel on a disposable machine with an empty Docker store."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distribution as dist

COMMAND = '''(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/MODE.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-MODE-complete' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)'''


def environment(home):
    # No inherited token, registry helper, daemon override, Git or user config.
    tools = home / 'tools'
    tools.mkdir()
    for name in 'bash cat curl dirname docker flock git mktemp python3 readlink realpath rm sh sha256sum tail timeout'.split():
        source = shutil.which(name)
        if not source:
            raise ValueError('missing prerequisite')
        (tools / name).symlink_to(Path(source).absolute())
    docker = home / 'docker'
    docker.mkdir()
    (docker / 'config.json').write_text('{"auths":{}}')
    return dict(HOME=str(home), PATH=str(tools), DOCKER_CONFIG=str(docker), TMPDIR=str(home),
                XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
                XDG_CACHE_HOME=str(home / 'cache'), XDG_STATE_HOME=str(home / 'state'))


def smoke(home, pinned, events):
    env = environment(home)

    def run(*args, environment=env):
        return subprocess.run(args, env=environment, cwd=home, capture_output=True, timeout=2400)

    store = run('docker', 'image', 'ls', '-a', '-q')
    events.append(dict(command='docker image ls -a -q', status=store.returncode, empty=not store.stdout.strip()))
    dist.require(store.returncode == 0 and not store.stdout.strip())
    active = home / 'data/m2t/active'
    cli = home / '.local/bin/m2t'
    skills = ['config/opencode/' + dist.PREFIX.rstrip('/'), '.codex/' + dist.PREFIX.rstrip('/')]
    stable = None
    for mode, version in (('install', None), ('install', pinned), ('update', None), ('update', None)):
        command = COMMAND.replace('MODE', mode)
        if version:
            command = command.replace('sh "$d/script"', 'sh "$d/script" --version ' + version)
        event = dict(command=command, script=f'https://m2t.run/{mode}.sh')
        events.append(event)
        result = run('sh', '-c', command)
        event['status'] = result.returncode
        dist.require(result.returncode == 0)
        urls = re.findall(r'^m2t: source (' + re.escape(dist.API) + r'/releases/(?:assets/)?[0-9]+)$',
                          result.stdout.decode(), flags=re.MULTILINE)
        dist.require(len(urls) == 3)
        manifest = dist.parse((active / 'manifest.json').read_bytes())
        pair = dist.identity(manifest['version'], manifest['revision'], manifest['image'], manifest['search']['image'])
        checksum = manifest['package_sha256']
        dist.require(re.fullmatch('[0-9a-f]{64}', checksum))
        event.update(pair, sha256=checksum, sources=urls)
        current = (pair, checksum, os.readlink(active))
        if version:
            dist.require(pair['version'] == version)
        elif stable is None:
            dist.require('-' not in pair['version'] and pinned != pair['version'])
            stable = current
        else:
            # A no-op update could otherwise pass twice on an older stable pin.
            dist.require(current == stable)
        dist.require(cli.resolve() == (active / dist.PREFIX / 'scripts/m2t').resolve())
        result = run('m2t', '--help', environment=dict(env, PATH=str(cli.parent) + os.pathsep + env['PATH']))
        event.update(help_command='m2t --help', help_status=result.returncode)
        dist.require(result.returncode == 0 and b'Usage: m2t' in result.stdout)
        for name in skills:
            path = home / name
            dist.require(path.resolve() == (active / dist.PREFIX).resolve() and (path / 'SKILL.md').is_file())
        event['skills'] = ['$HOME/' + name for name in skills]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True, help='another approved version to select explicitly')
    version = parser.parse_args().version
    if not dist.valid_version(version):
        sys.exit('m2t: invalid version')
    events = []
    try:
        with tempfile.TemporaryDirectory(prefix='m2t-smoke-') as directory:
            smoke(Path(directory).resolve(), version, events)
    except Exception:
        print('m2t: smoke failed; check prerequisites, empty Docker store and channel availability', file=sys.stderr)
        return 1
    finally:
        print(json.dumps(events, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
