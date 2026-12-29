"""Append-only source publication and recoverable GitHub Release completion."""
import base64
from pathlib import Path
import re
import subprocess
import tempfile
from typing import NamedTuple
import urllib.error
import urllib.request

from distribution import parse, require, sha256, valid_version
from release_artifacts import REPO, HEX, read
from release_qualification import CHUNK, LIMIT, canonical, download

BRANCH = 'release-sources'
SOURCE_REF = f'git/ref/heads/{BRANCH}'
SOURCE_REMOTE = f'https://github.com/{REPO}.git'
SOURCE_PROTOCOL = 'https'


def write(path, method, data, token):
    upload = isinstance(data, bytes)
    host = 'uploads' if upload else 'api'
    url = f'https://{host}.github.com/repos/{REPO}/{path}'
    request = urllib.request.Request(url, data=data if upload else canonical(data), method=method)
    request.add_unredirected_header('Authorization', 'Bearer ' + token)
    request.add_header('Content-Type', 'application/octet-stream' if upload else 'application/json')
    with urllib.request.urlopen(request, timeout=120) as response:
        require(response.url == url)
        return parse(response.read())


def verify_sources(root, fetch):
    listing = fetch('index.json')
    require(len(listing) <= CHUNK and sha256(listing) == root)
    index = parse(listing)
    require(index)
    total = len(listing)
    keys = {'index.json'}
    for name, item in index.items():
        require(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}', name))
        total += item['size']
        require(0 < item['size'] and total <= LIMIT)
        content = bytearray()
        for key in item['chunks']:
            require(re.fullmatch(HEX, key))
            block = fetch(key)
            require(0 < len(block) <= CHUNK and sha256(block) == key)
            content.extend(block)
            keys.add(key)
            require(len(keys) <= 501)  # 500 distinct chunks plus the index.
        require(len(content) == item['size'] and sha256(content) == item['sha256'])
    return keys


def anonymous(root, commit):
    require(re.fullmatch('[0-9a-f]{40}', commit) and re.fullmatch(HEX, root))
    url = f'https://raw.githubusercontent.com/{REPO}/{commit}/{root}/'
    verify_sources(root, lambda name: download(url + name, CHUNK))


def append_sources(parent, tree, pointer, record, root, files, directory, guard, token):
    """Build one direct child without a checkout, filters, or repository hooks."""
    with tempfile.TemporaryDirectory() as home:
        repo = Path(home, 'objects.git')
        env = dict(PATH='/usr/bin:/bin', HOME=home, GIT_CONFIG_NOSYSTEM='1',
                   GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL=SOURCE_PROTOCOL,
                   GIT_AUTHOR_NAME='github-actions[bot]', GIT_COMMITTER_NAME='github-actions[bot]',
                   GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com',
                   GIT_COMMITTER_EMAIL='41898282+github-actions[bot]@users.noreply.github.com')

        def git(*args, data=b'', extra=None):
            result = subprocess.run(['git', *args], cwd=repo, input=data, capture_output=True,
                                    env={**env, **(extra or {})}, check=True)
            return result.stdout.rstrip(b'\n')

        repo.mkdir()
        git('clone', '--bare', '--template=', '--no-local', '--no-tags', '--single-branch',
            '--branch', BRANCH, '--depth=1', '--filter=blob:none', SOURCE_REMOTE, '.')
        require(git('rev-parse', 'refs/heads/' + BRANCH).decode() == parent
                and git('rev-parse', 'HEAD^{tree}').decode() == tree)
        entries = git('ls-tree', '-z', 'HEAD')

        def blob(name, content):
            oid = git('hash-object', '-w', '--stdin', data=content)
            return b'100644 blob ' + oid + b'\t' + name.encode() + b'\0'

        entries += blob(pointer, record)
        if files:
            children = bytearray()
            for name in sorted(files):
                content = (directory / name).read_bytes()
                require(sha256(content) == (root if name == 'index.json' else name))
                children.extend(blob(name, content))
            subtree = git('mktree', '-z', data=children)
            entries += b'040000 tree ' + subtree + b'\t' + root.encode() + b'\0'
        new = git('mktree', '-z', '--missing', data=entries).decode()
        commit = git('commit-tree', new, '-p', parent, '-m', 'Corresponding sources ' + root).decode()

        # Reject even branch deletion or rewind between clone and advertisement.
        # Git's ordinary (non-force) push checks the advertised old OID again
        # under the remote ref lock. No credential is put in argv or on disk.
        hooks = repo / 'hooks'
        hooks.mkdir(exist_ok=True)
        hook = hooks / 'pre-push'
        hook.write_text("""#!/bin/sh
read -r local_ref new remote_ref old || exit 1
test "$remote_ref" = "$EXPECTED_REF" && test "$old" = "$EXPECTED_PARENT" &&
    test "$new" = "$EXPECTED_COMMIT" && ! read -r extra
""")
        hook.chmod(0o700)
        require(token)
        basic = base64.b64encode(('x-access-token:' + token).encode()).decode()
        ref = 'refs/heads/' + BRANCH
        guard()
        git('push', 'origin', f'{commit}:{ref}', extra=dict(
            EXPECTED_REF=ref, EXPECTED_PARENT=parent, EXPECTED_COMMIT=commit,
            GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='http.https://github.com/.extraHeader',
            GIT_CONFIG_VALUE_0='Authorization: Basic ' + basic,
            GIT_CONFIG_KEY_1='http.followRedirects', GIT_CONFIG_VALUE_1='false'))
        return commit


class SourcePlan(NamedTuple):
    parent: str
    tree: str
    pointer: str
    record: bytes
    files: set
    additional: int


def source_preflight(pair):
    """Read-only; repeat under the publication lock instead of trusting an old plan."""
    root = pair['sources']
    directory = Path('recipient')
    files = verify_sources(root, lambda name: (directory / name).read_bytes())
    parent = read(SOURCE_REF)['object']['sha']
    require(re.fullmatch('[0-9a-f]{40}', parent) and valid_version(pair['version']))
    tree = read('git/commits/' + parent)['tree']['sha']
    current = read('git/trees/' + tree)
    require(current['truncated'] is False)
    inventory = {node['path'] for node in current['tree']}
    pointer = f"v{pair['version']}.json"
    record = canonical({k: pair[k] for k in ('version', 'revision', 'sources')})
    limit = pair['repository_limit']
    require(type(limit) is int and limit > 0)
    if pointer in inventory:
        require(root in inventory)
        require(download(f'https://raw.githubusercontent.com/{REPO}/{parent}/{pointer}', CHUNK) == record)
        anonymous(root, parent)
        return SourcePlan(parent, tree, pointer, record, set(), 0)
    if root in inventory:
        anonymous(root, parent)
        files = set()
    additional = len(record) + sum((directory / k).stat().st_size for k in files)
    used_kib = read('')['size']
    require(type(used_kib) is int and used_kib >= 0 and used_kib * 1024 + additional <= limit)
    return SourcePlan(parent, tree, pointer, record, files, additional)


def sources(pair, guard, token):
    plan = source_preflight(pair)
    if not plan.additional:
        return plan.parent
    commit = append_sources(plan.parent, plan.tree, plan.pointer, plan.record, pair['sources'],
                            plan.files, Path('recipient'), guard, token)
    require(read(SOURCE_REF)['object']['sha'] == commit)
    require(download(f'https://raw.githubusercontent.com/{REPO}/{commit}/{plan.pointer}', CHUNK) == plan.record)
    anonymous(pair['sources'], commit)
    return commit


def latest():
    try:
        result = read('releases/latest')
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        exc.close()
        return None
    require(result['draft'] is False and result['prerelease'] is False and result['tag_name'].startswith('v'))
    # Download counters, asset timestamps and other mutable fields can change
    # during our own verification. Compare only the public channel identity.
    return {key: result[key] for key in ('id', 'tag_name')}


def discover(tag):
    matches = []
    for page in range(1, 101):
        # Drafts require contents:write, so this check lives in the Release job.
        rows = read(f'releases?per_page=100&page={page}', paged=True)
        matches.extend(r for r in rows if r['tag_name'] == tag)
        if len(rows) < 100:
            require(len(matches) <= 1)
            return matches[0] if matches else None
    raise ValueError('ambiguous release inventory')


def assets(release_id, expected):
    missing = set(expected)
    for item in read(f'releases/{release_id}/assets?per_page=100'):
        name = item['name']
        require(name in missing)
        missing.remove(name)
        data = expected[name]
        require(item['state'] == 'uploaded' and item['size'] == len(data)
                and item['digest'] == 'sha256:' + sha256(data))
        with read(f"releases/assets/{item['id']}", binary=True) as stream:
            require(stream.read(len(data) + 1) == data)
    return missing


def channels(images, version, runner):
    major, minor, _, stable, _ = images.version_key(version)
    if not stable:
        return {}, None, False
    aliases = {tag: images.resolve(images.RUNNER + ':' + tag) for tag in (f'{major}.{minor}', 'latest')}
    frozen = False
    for tag, ref in aliases.items():
        if not ref or ref == runner:
            continue
        other = images.image_labels(ref)['org.opencontainers.image.version']
        key = images.version_key(other)
        require(key[3] and other != version and (tag == 'latest' or key[:2] == (major, minor)))
        frozen |= key > images.version_key(version)
    current = latest()
    if current:
        key = images.version_key(current['tag_name'][1:])
        require(key[3])
        frozen |= key > images.version_key(version)
    return aliases, current, not frozen


def check_target(record, revision):
    require(record is not None)
    target = record['target_commitish']
    require(isinstance(target, str) and target.strip())
    if re.fullmatch('[a-fA-F0-9]{40}', target):
        require(target.lower() == revision)


def complete(images, version, revision, runner, expected, put):
    tag = 'v' + version
    prerelease = not images.version_key(version)[3]
    record = discover(tag)
    aliases, current, eligible = channels(images, version, runner)
    if current and current['tag_name'] == tag:
        require(record and current['id'] == record['id'] and not record['draft'])
    if not record:
        record = put('releases', 'POST', dict(tag_name=tag, target_commitish=revision, draft=True,
                                              prerelease=prerelease, make_latest='false'))
        require(record['draft'] is True and record['tag_name'] == tag)
    check_target(record, revision)
    number = record['id']

    def unchanged():
        again = discover(tag)
        check_target(again, revision)
        require(all(record[k] == again[k] for k in ('id', 'draft', 'body', 'name', 'target_commitish')))

    missing = assets(number, expected)
    if not record['draft']:
        require(not missing and record['prerelease'] is prerelease)
    for name in sorted(missing):
        unchanged()
        put(f'releases/{number}/assets?name={name}', 'POST', expected[name])
    require(not assets(number, expected))
    unchanged()
    require(channels(images, version, runner) == (aliases, current, eligible))
    if record['draft'] or (eligible and (not current or current['id'] != number)):
        put(f'releases/{number}', 'PATCH', dict(draft=False, prerelease=prerelease,
                                                make_latest='true' if eligible else 'false'))
    final = discover(tag)
    check_target(final, revision)
    require(final and all(final[k] == record[k] for k in ('id', 'body', 'name'))
            and final['draft'] is False and final['prerelease'] is prerelease and not assets(number, expected))
    if not prerelease:
        after = latest()
        require((after and after['id'] == number) if eligible else after == current)
    return number


def promote(images, version, runner, number, guard):
    aliases, current, eligible = channels(images, version, runner)
    if not eligible:
        return
    require(current and current['id'] == number and current['tag_name'] == 'v' + version)
    for tag, ref in aliases.items():
        if ref == runner:
            continue
        require(channels(images, version, runner) == (aliases, current, True))
        target = images.RUNNER + ':' + tag
        guard()
        images.subprocess.run(['docker', 'buildx', 'imagetools', 'create', '-t', target, runner], check=True)
        if images.resolve(target) != runner:
            raise ValueError('alias does not resolve to verified runner: ' + target)
        aliases[tag] = runner
    require(channels(images, version, runner) == (aliases, current, True))
