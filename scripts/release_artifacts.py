"""Run-bound, encrypted build artifacts and GitHub readback."""
from datetime import datetime
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import urllib.request
import zipfile

from distribution import parse, require, sha256

REPO = 'rocker-code/m2t'
FIXTURE = REPO + '-magento-fixture'
INPUTS = ('package', 'images')
LIMITS = {'package': 16 * 1024**2, 'images': 4 * 1024**3}
HEX = '[0-9a-f]{64}'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def fingerprint(value):
    return sha256(canonical(value))


def timestamp(text):
    date = datetime.fromisoformat(text)
    require(date.tzinfo is not None)
    return int(date.timestamp())


def read(path, *, binary=False, paged=False, accept=None, token=None, timeout=90, limit=None):
    if token is None:
        token = os.environ['GH_TOKEN']
    url = f'https://api.github.com/repos/{REPO}/{path}'
    request = urllib.request.Request(url)
    # Never forward authorization on the storage redirect.
    request.add_unredirected_header('Authorization', 'Bearer ' + token)
    if accept or binary:
        request.add_header('Accept', accept or 'application/octet-stream')
    response = urllib.request.urlopen(request, timeout=timeout)
    if binary:
        return response
    with response:
        require(paged or 'rel="next"' not in response.headers.get('Link', ''))
        data = response.read() if limit is None else response.read(limit + 1)
        require(limit is None or len(data) <= limit)
        return parse(data)


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def metadata(role, number, run, revision, attempt):
    require(type(number) is int and number > 0)
    obj = read(f'actions/artifacts/{number}')
    require(obj['id'] == number and obj['name'] == f'{role}-{run}-{attempt}'
            and obj['workflow_run']['id'] == run and obj['workflow_run']['head_sha'] == revision
            and obj['expired'] is False and timestamp(obj['expires_at']) > time.time()
            and re.fullmatch('sha256:' + HEX, obj['digest']) and 0 < obj['size_in_bytes'] <= LIMITS[role])
    return {k: obj[k] for k in ('id', 'size_in_bytes', 'digest', 'expires_at')}


def payload(role):
    require(role in INPUTS)
    return Path(role + '.gpg')


def artifact(role, number, ctx, attempt):
    path = payload(role)
    return dict(metadata(role, number, ctx['run'], ctx['revision'], attempt),
                ciphertext=file_hash(path), size=path.stat().st_size)


def build_record(ctx, attempt, pair, ids):
    items = {role: artifact(role, ids[role], ctx, attempt) for role in INPUTS}
    return dict(context=ctx, builder=attempt, pair=pair, artifacts=items)


def validate_build(build, digest, ctx, attempt):
    require(fingerprint(build) == digest and build['context'] == ctx
            and 0 < build['builder'] <= attempt and build['pair']['revision'] == ctx['revision']
            and set(build['artifacts']) == set(INPUTS)
            and len({item['id'] for item in build['artifacts'].values()}) == len(INPUTS))
    for role, item in build['artifacts'].items():
        live = metadata(role, item['id'], ctx['run'], ctx['revision'], build['builder'])
        require(live.items() <= item.items())


def recover(role, item):
    path = payload(role)
    with tempfile.TemporaryFile() as tmp:
        with read(f"actions/artifacts/{item['id']}/zip", binary=True, accept='application/vnd.github+json') as response:
            while chunk := response.read(1024**2):
                require(tmp.tell() + len(chunk) <= item['size_in_bytes'] <= LIMITS[role])
                tmp.write(chunk)
        require(tmp.tell() == item['size_in_bytes'])
        tmp.seek(0)
        require('sha256:' + hashlib.file_digest(tmp, 'sha256').hexdigest() == item['digest'])
        with zipfile.ZipFile(tmp) as archive:
            member, = archive.infolist()
            require(member.filename == path.name and 0 < member.file_size == item['size'] <= LIMITS[role])
            with path.open('xb') as output, archive.open(member) as source:
                shutil.copyfileobj(source, output)
    require(file_hash(path) == item['ciphertext'])
