"""Read-only checks shared by production and the isolated rehearsal."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import urllib.request
import zipfile

from distribution import parse, require
from release_qualification import fingerprint, timestamp

REPO = 'rocker-code/m2t'
FIXTURE = REPO + '-magento-fixture'
ROLES = ('package', 'images', 'sources', 'diagnostics')
INPUTS = ('package', 'images')
HEX = '[0-9a-f]{64}'


def read(path, *, binary=False, policy=False, paged=False):
    token = os.environ['POLICY_TOKEN' if policy else 'GH_TOKEN']
    url = 'https://api.github.com/user' if policy and path == '/user' else (
        f'https://api.github.com/repos/{REPO}' + ('/' + path if path else ''))
    request = urllib.request.Request(url)
    # Never forward authorization on the storage redirect.
    request.add_unredirected_header('Authorization', 'Bearer ' + token)
    if binary:
        request.add_header('Accept', 'application/octet-stream')
    response = urllib.request.urlopen(request, timeout=90)
    if binary:
        return response
    with response:
        require(paged or 'rel="next"' not in response.headers.get('Link', ''))
        return parse(response.read())


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def metadata(role, number, run, revision, attempt):
    require(type(number) is int and number > 0)
    obj = read(f'actions/artifacts/{number}')
    require(obj['id'] == number and obj['name'] == f'{role}-{run}-{attempt}'
            and obj['workflow_run']['id'] == run and obj['workflow_run']['head_sha'] == revision
            and obj['expired'] is False and timestamp(obj['expires_at']) > time.time()
            and re.fullmatch('sha256:' + HEX, obj['digest']) and obj['size_in_bytes'] > 0)
    return {k: obj[k] for k in ('id', 'size_in_bytes', 'digest', 'expires_at')}


def payload(role):
    return Path(role + ('.bin' if role in ('synthetic', 'checkpoint') else '.gpg'))


def artifact(role, number, ctx, attempt):
    path = payload(role)
    return dict(metadata(role, number, ctx['run'], ctx['revision'], attempt),
                ciphertext=file_hash(path), size=path.stat().st_size)


def build_context(ctx, policy):
    # A corrected baseline can qualify these bytes. A different tag, checkout,
    # toolchain, fixture, signer, workflow or run cannot inherit them.
    return dict({k: v for k, v in ctx.items() if k not in ('baseline', 'policy')},
                build_policy=fingerprint([policy['tools'], policy['anchor']]))


def build_record(ctx, attempt, pair, ids):
    items = {role: artifact(role, ids[role], ctx, attempt) for role in INPUTS}
    return dict(context=ctx, builder=attempt, pair=pair, artifacts=items)


def validate_build(build, digest, ctx, attempt):
    require(fingerprint(build) == digest and build['context'] == ctx
            and 0 < build['builder'] <= attempt and build['pair']['revision'] == ctx['revision']
            and set(build['artifacts']) == set(INPUTS))
    for role, item in build['artifacts'].items():
        live = metadata(role, item['id'], ctx['run'], ctx['revision'], build['builder'])
        require(live.items() <= item.items())


def freeze(ctx, attempt, pair, ids, build):
    require(build['pair'].items() <= pair.items())
    items = dict(build['artifacts'])
    for role in ('sources', 'diagnostics'):
        items[role] = artifact(role, ids[role], ctx, attempt)
    manifest = dict(schema=1, context=ctx, builder=build['builder'], producer=attempt, pair=pair, artifacts=items,
                    expires=min(pair['expires'], *(timestamp(i['expires_at']) for i in items.values())))
    validate(manifest, fingerprint(manifest), ctx, attempt)
    return manifest


def recover(role, item):
    path = payload(role)
    with tempfile.TemporaryFile() as tmp:
        with read(f"actions/artifacts/{item['id']}/zip", binary=True) as response:
            shutil.copyfileobj(response, tmp)
        require(tmp.tell() == item['size_in_bytes'])
        tmp.seek(0)
        require('sha256:' + hashlib.file_digest(tmp, 'sha256').hexdigest() == item['digest'])
        with zipfile.ZipFile(tmp) as archive:
            member, = archive.infolist()
            require(member.filename == path.name and member.file_size == item['size'])
            with path.open('xb') as output, archive.open(member) as source:
                shutil.copyfileobj(source, output)
    require(file_hash(path) == item['ciphertext'])


def validate(manifest, digest, ctx, attempt):
    require(fingerprint(manifest) == digest and manifest['context'] == ctx
            and 0 < manifest['builder'] <= manifest['producer'] <= attempt and manifest['expires'] > time.time()
            and manifest['pair']['revision'] == ctx['revision'])
    items = manifest['artifacts']
    require(set(items) == set(ROLES) and len({i['id'] for i in items.values()}) == len(ROLES))
    for role, item in items.items():
        producer = manifest['builder'] if role in INPUTS else manifest['producer']
        live = metadata(role, item['id'], ctx['run'], ctx['revision'], producer)
        require(live.items() <= item.items())
