"""Recoverable GitHub Release completion and stable channel promotion."""
import re
import urllib.error
import urllib.request

from distribution import parse, require, sha256
from release_artifacts import REPO, canonical, read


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
        require(assets(number, expected) == missing)
        put(f'releases/{number}/assets?name={name}', 'POST', expected[name])
        missing.remove(name)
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
