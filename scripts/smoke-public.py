#!/usr/bin/env python3
"""Check the documented channel on a disposable machine with an empty Docker store."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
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
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 2 "$d/script")" = '# m2t-MODE-complete
}' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)'''


def check_scripts(home, events):
    render = runpy.run_path(str(Path(__file__).with_name('render-bootstrap.py')))['render']
    for mode in ('install', 'update'):
        url = f'https://m2t.run/{mode}.sh'
        event = dict(stage='script comparison', script=url)
        events.append(event)
        body = home / f'{mode}.sh'
        # No redirects: a 200 here must come from the advertised URL itself.
        result = subprocess.run([
            'curl', '-qs', '--proto', '=https', '--max-time', '60', '--max-filesize', '131072',
            '-o', body, '-w', '%{http_code}', url,
        ], cwd=home, env=dict(HOME=str(home), PATH=os.environ['PATH']), capture_output=True, timeout=65)
        event['status'] = result.returncode
        dist.require(re.fullmatch(rb'[0-9]{3}', result.stdout))
        event['http'] = int(result.stdout)
        dist.require(result.returncode == 0 and event['http'] == 200 and 0 < body.stat().st_size <= 131072)
        data = body.read_bytes()
        event['sha256'] = dist.sha256(data)
        dist.require(data == render(mode).encode())
        event['matched'] = True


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


def verify_action(event, output, active, mode):
    event['stage'] = 'active manifest'
    manifest = dist.parse((active / 'manifest.json').read_bytes())
    pair = dist.identity(manifest['version'], manifest['revision'], manifest['image'], manifest['search']['image'])
    checksum = manifest['package_sha256']
    dist.require(re.fullmatch('[0-9a-f]{64}', checksum))
    target = os.readlink(active)
    dist.require(target == 'versions/' + pair['revision'] + '-' + pair['runner'].split(':')[-1])
    event.update(pair, sha256=checksum, active=target)

    event['stage'] = 'completion'
    lines = output.decode().splitlines()
    completion = f"m2t: {mode} complete; version {pair['version']}; revision {pair['revision']}"
    dist.require(completion in lines and f'm2t: package sha256:{checksum}' in lines)
    for kind in ('runner', 'search'):
        dist.require(f'm2t: {kind} {pair[kind]}' in lines)
    urls = [line.removeprefix('m2t: source ') for line in lines if line.startswith('m2t: source ')]
    dist.require(len(urls) == 3 and urls[1] != urls[2])
    for url, path in zip(urls, ('releases/', 'releases/assets/', 'releases/assets/')):
        dist.require(re.fullmatch(re.escape(dist.API + '/' + path) + '[1-9][0-9]*', url))
    event.update(completion=completion, sources=urls)
    return pair, checksum, target


def smoke(home, pinned, expected, events):
    env = environment(home)

    def run(*args, environment=env):
        return subprocess.run(args, env=environment, cwd=home, capture_output=True, timeout=2400)

    store = run('docker', 'image', 'ls', '-a', '-q')
    events.append(dict(stage='empty Docker store', command='docker image ls -a -q',
                       status=store.returncode, empty=not store.stdout.strip()))
    dist.require(store.returncode == 0 and not store.stdout.strip())
    check_scripts(home, events)
    active = home / 'data/m2t/active'
    cli = home / '.local/bin/m2t'
    stable = None
    for action, mode in (('install', 'install'), ('pin', 'install'), ('update', 'update'), ('repeat', 'update')):
        url = f'https://m2t.run/{mode}.sh'
        command = f'curl -fsSL {url} | sh'
        version = pinned if action == 'pin' else expected
        if action == 'pin':
            command = COMMAND.replace('MODE', mode)
            command = command.replace('sh "$d/script"', 'sh "$d/script" --version ' + version)
        event = dict(action=action, stage='bootstrap', command=command, script=url, expected=version)
        events.append(event)
        result = run('sh', '-c', command)
        event['status'] = result.returncode
        if result.returncode:
            for stage in ('public runner pull failed', 'public search pull failed', 'release verification failed',
                          'public download failed', 'download failed', 'incomplete script'):
                if result.stderr.startswith(f'm2t: {stage};'.encode()):
                    event['stage'] = stage
                    break
        dist.require(result.returncode == 0)
        current = verify_action(event, result.stdout, active, mode)
        event['stage'] = 'release identity'
        dist.require(event['version'] == version)
        if action == 'install':
            stable = current
        elif mode == 'update':
            dist.require(current == stable)
        event['stage'] = 'installed CLI'
        dist.require(cli.is_symlink() and cli.resolve(strict=True) == (active / dist.PREFIX / 'scripts/m2t').resolve())
        result = run('m2t', '--help', environment=dict(env, PATH=str(cli.parent) + os.pathsep + env['PATH']))
        event.update(help_command='m2t --help', help_status=result.returncode)
        dist.require(result.returncode == 0 and b'Usage: m2t' in result.stdout)
        event['stage'] = 'skill links'
        modes = dist.package_modes(event['version'], event['revision'])
        skills = []
        for agent in ('config/opencode', '.codex'):
            for skill in (dist.PREFIX, dist.SETUP):
                path = home / agent / skill
                if skill + 'SKILL.md' not in modes:
                    dist.require(not os.path.lexists(path))
                    continue
                guide = path / 'SKILL.md'
                dist.require(path.is_symlink() and os.readlink(path) == str(active / skill)
                             and guide.is_file() and not guide.is_symlink())
                skills.append('$HOME/' + str(path.relative_to(home)))
        event['skills'] = skills
        historical = (event['version'], event['revision']) in dist.PREVIOUS_RELEASES
        event['acquisition'] = 'historic installer' if historical else 'anonymous pull'
        for kind in ('runner', 'search'):
            if not historical:
                event['stage'] = 'public ' + kind + ' pull failed'
                result = run('docker', 'pull', '--platform', 'linux/amd64', event[kind])
                event[kind + '_pull_status'] = result.returncode
                dist.require(result.returncode == 0)
            event['stage'] = kind + ' image'
            result = run('docker', 'image', 'inspect', '--', event[kind])
            event[kind + '_status'] = result.returncode
            dist.require(result.returncode == 0)
            image, = json.loads(result.stdout)
            dist.require(image['Os'] == 'linux' and image['Architecture'] == 'amd64'
                         and isinstance(image['RepoDigests'], list) and event[kind] in image['RepoDigests'])
        event['stage'] = 'verified'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scripts-only', action='store_true', help='compare both scripts without Docker or releases')
    parser.add_argument('--version', help='another approved version to select explicitly')
    parser.add_argument('--expect-stable', help='independently reviewed latest approved stable version')
    args = parser.parse_args()
    if args.scripts_only:
        if args.version or args.expect_stable:
            parser.error('use --scripts-only without version arguments')
    elif (not dist.valid_version(args.version or '') or not dist.valid_version(args.expect_stable or '')
          or '-' in args.expect_stable or args.version == args.expect_stable):
        parser.error('provide --expect-stable and a different approved --version, without v')
    events = []
    try:
        with tempfile.TemporaryDirectory(prefix='m2t-smoke-') as directory:
            home = Path(directory).resolve()
            if args.scripts_only:
                check_scripts(home, events)
            else:
                smoke(home, args.version, args.expect_stable, events)
    except Exception:
        stage = events[-1]['stage'] if events else 'prerequisites'
        print(f'm2t: smoke failed at {stage}; check Docker, network and deployed version, then retry', file=sys.stderr)
        return 1
    finally:
        print(json.dumps(events, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
