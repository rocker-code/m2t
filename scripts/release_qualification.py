"""Private release qualification. Never print findings on the Actions console."""
from datetime import datetime
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import time
import urllib.request

from distribution import RUNNER, SEARCH, parse, sha256, require

EVIDENCE = Path('release-evidence')
CHUNK = 8 * 1024**2
LIMIT = 1024**3
DATE = rb'\d{4}-\d\d-\d\d {1,2}\d\d:\d\d:\d\d'
VOLATILE = {
    'var/log/apt/history.log': rb'^((?:Start|End)-Date: )' + DATE + rb'(?=\r?$)',
    'var/log/apt/term.log': rb'^(Log (?:started|ended): )' + DATE + rb'(?=\r?$)',
    'var/log/dpkg.log': rb'^()' + DATE + rb'(?= (?:startup|status|install|upgrade|configure|remove|purge|trigproc) )',
    'var/log/alternatives.log': rb'^(update-alternatives )' + DATE + rb'(?=: )',
    # Only the creation day of the two locked, non-login image accounts.
    'etc/shadow': rb'^((?:m2t|opensearch):!:)\d{5}(?=:0:99999:7:::$)',
}


def content_digest(path, stream, size):
    pattern = VOLATILE.get(str(path))
    if not pattern or size > CHUNK:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
    data = stream.read()
    if b'\0' in data:
        return sha256(data)
    # Keep matched fields distinct from literal content, including a literal
    # placeholder added by a package. Never drop a line, filename or binary.
    parts = re.split(pattern, data, flags=re.MULTILINE)
    if len(parts) == 1:
        return sha256(data)
    return fingerprint([sha256(part) for part in parts])


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def fingerprint(value):
    return sha256(canonical(value))


def timestamp(text):
    date = datetime.fromisoformat(text)
    require(date.tzinfo is not None)
    return int(date.timestamp())


def download(url, limit):
    require(url.startswith('https://'))
    with urllib.request.urlopen(url, timeout=90) as response:
        require(response.url.startswith('https://'))
        content = response.read(limit + 1)
    require(0 < len(content) <= limit)
    return content


def signed_baseline(data, signature, key, expected):
    require(sha256(data) == expected)
    with tempfile.TemporaryDirectory() as tmp:
        pub, sig = Path(tmp, 'anchor.pem'), Path(tmp, 'signature')
        pub.write_text(key)
        sig.write_bytes(base64.b64decode(signature, validate=True))
        subprocess.run(['openssl', 'dgst', '-sha256', '-verify', pub, '-signature', sig],
                       input=data, check=True, capture_output=True)
    policy = parse(data)
    require(policy['schema'] == 1 and policy['expires'] > time.time())
    return policy


def layers(kind, image):
    """Fingerprint *every* layer, including whiteouts and overwritten content."""
    require(kind in ('runner', 'search'))
    root = Path('release-images', kind, 'blobs', 'sha256')
    require(all(not p.is_symlink() for p in (root, *root.parents, EVIDENCE)))
    # Descriptors select existing files; only local directory entries supply paths.
    blobs = {}
    for path in root.iterdir():
        require(not path.is_symlink() and path.is_file() and re.fullmatch('[0-9a-f]{64}', path.name))
        blobs['sha256:' + path.name] = path

    def blob(digest):
        require(isinstance(digest, str) and re.fullmatch('sha256:[0-9a-f]{64}', digest)
                and digest in blobs)
        return blobs[digest]

    repository = RUNNER if kind == 'runner' else SEARCH
    require(isinstance(image.runtime, str) and image.runtime.startswith(repository + '@'))
    manifest = parse(blob(image.runtime.removeprefix(repository + '@')).read_bytes())
    inventory, visible = [], {}
    for descriptor in manifest['layers']:
        archive = blob(descriptor['digest'])
        rows = []
        with tarfile.open(archive, 'r|*') as layer:
            for entry in layer:
                path = Path(entry.name)
                require(not path.is_absolute() and '..' not in path.parts)
                checksum = None
                if entry.isfile():
                    checksum = content_digest(path, layer.extractfile(entry), entry.size)
                rows.append([str(path), entry.mode, entry.uid, entry.gid, entry.type.hex(), entry.linkname, checksum])
                if path.name.startswith('.wh.'):
                    target = path.parent if path.name == '.wh..wh..opq' else path.with_name(path.name[4:])
                    visible = {p: v for p, v in visible.items() if not Path(p).is_relative_to(target)}
                elif not entry.isdir():
                    visible[str(path)] = checksum
        # The manifest retains compressed digests. Risk comparison deliberately
        # ignores tar/gzip timestamps, but includes deleted and overwritten bytes.
        inventory.append(fingerprint(rows))
        evidence = EVIDENCE / f'{kind}-{archive.name}.json'
        require(not evidence.is_symlink())
        evidence.write_bytes(canonical(rows))
    require(inventory)
    return inventory, visible


def terms(component):
    for field in ('binary', 'source', 'version', 'source_version', 'license', 'notice', 'modifications'):
        require(isinstance(component[field], str) and component[field].strip())
    require(not re.search(r'unknown|noassertion|^none$|unresolved', component['license'], re.I))
    require(component['redistribution'] is True and component['privacy'] is True)
    required = {'source', 'notice', 'build', 'instructions'}
    if component['modifications'] != 'none':
        required.add('patch')
    require(required <= component['materials'].keys())
    for files in component['materials'].values():
        require(isinstance(files, list) and files)


def risk_record(image, results, scanner, inventory, components):
    def stable(value):
        if isinstance(value, list):
            return sorted((stable(v) for v in value), key=canonical)
        if isinstance(value, dict):
            return {k: stable(v) for k, v in value.items()
                    if k not in ('SPDXID', 'Layer', 'LastModifiedDate', 'PublishedDate', 'CreatedAt')}
        return value

    packages = [p for p in image.sbom['packages'] if p.get('primaryPackagePurpose') != 'CONTAINER']
    require(packages)
    reports = [dict(r, Target='image') if r.get('Class') == 'os-pkgs' else r for r in results]
    slsa = image.provenance['SLSA']
    builder = slsa.get('runDetails', slsa)['builder']['id']
    inputs = slsa.get('buildDefinition', {}).get('resolvedDependencies', slsa.get('materials'))
    require(isinstance(builder, str) and inputs and all(i['uri'] and i['digest'] for i in inputs))
    return dict(layers=inventory, packages=stable(packages), builder=builder, inputs=stable(inputs),
                build_type=slsa.get('buildDefinition', slsa)['buildType'], results=stable(reports),
                scanner=scanner['Version'], schema=scanner['VulnerabilityDB']['Version'], components=components)


def reconcile(image, report, scanner, inventory, visible, coverage, now):
    db = scanner['VulnerabilityDB']
    require(scanner['Version'] == '0.70.0' and db['Version'] == coverage['database_schema'])
    issued, scanned = timestamp(db['UpdatedAt']), timestamp(report['CreatedAt'])
    require(now - 86400 < issued <= scanned <= now and scanned > now - 21600)
    require(report['Metadata']['ImageID'] == image.config_digest)
    results = report['Results']
    require(any(r.get('Packages') for r in results) and any(r.get('Licenses') for r in results))
    for result in results:
        for item in result.get('Licenses', []):
            require(item['Name'].strip() and item['Name'].strip().lower() not in ('unknown', 'noassertion', 'none')
                    and item.get('Category', '').lower() != 'unknown')
    # A disposition covers one exact reviewed inventory, including copied files
    # outside package managers, scan targets, fixes and SPDX package metadata.
    risk = risk_record(image, results, scanner, inventory, coverage['components'])
    if not risk['builder'].strip():
        # BuildKit sometimes emits an empty builder.id. Only accept an explicit
        # signed attribution for the exact toolchain, never infer it from a tag.
        require(coverage['builder_evidence'].strip())
        risk.update(builder=coverage['builder_evidence'], tools=coverage['toolchain'])
    key = fingerprint(risk)
    if key not in coverage['decisions']:
        raise ValueError(f'new inventory or risk {key}: privately review layers, reports and materials')
    decision = coverage['decisions'][key]
    require(decision['decision'] == 'allow' and decision['expires'] > now)
    require(all(decision[k].strip() for k in ('owner', 'rationale', 'evidence')))
    represented = {}
    for component in coverage['components']:
        terms(component)
        require(visible.get(component['notice']) and visible[component['notice']] == component['notice_sha256'])
        represented[component['binary'], component['version']] = component
    for package in image.sbom['packages']:
        if package.get('primaryPackagePurpose') != 'CONTAINER':
            require((package['name'], package['versionInfo']) in represented)
    for result in results:
        for package in result.get('Packages', []):
            component = represented.get((package['Name'], package['Version']))
            require(component is not None)
            if package.get('SrcName'):
                require(package['SrcName'] == component['source'])
            if package.get('SrcVersion'):
                require(package['SrcVersion'] == component['source_version'])
    require(represented)
    return min(decision['expires'], issued + 86400, scanned + 21600), key


def comparison(coverage, key):
    """Compare the active signed disposition and components to the previous approved set."""
    def components(rows):
        grouped = {}
        for row in rows:
            grouped.setdefault(row['binary'], []).append(fingerprint(row))
        return {name: sorted(values) for name, values in grouped.items()}

    def delta(old, new):
        return dict(added=len(new.keys() - old.keys()), removed=len(old.keys() - new.keys()),
                    changed=sum(old[k] != new[k] for k in old.keys() & new.keys()))

    previous = coverage['previous']
    return dict(components=delta(components(previous['components']), components(coverage['components'])),
                decisions=delta(previous['decisions'], {key: coverage['decisions'][key]}))


def bundle(policy, fetch=download):
    """Only signed, checksum-pinned recipient files may enter the public tree."""
    retention = policy['retention']
    require(retention['owner'].strip() and retention['until'] >= policy['expires'] + 3 * 366 * 86400)
    # Logical size is independent of how many chunks are already published.
    capacity = LIMIT
    names = {name for kind in ('runner', 'search') for c in policy[kind]['components']
             for files in c['materials'].values() for name in files}
    require(names and names == policy['files'].keys())
    destination = Path('recipient')
    destination.mkdir()
    index = {}
    for name in sorted(names):
        require(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}', name))
        item = policy['files'][name]
        require(item['public'] is True and 0 < item['size'] <= capacity)
        content = fetch(item['url'], item['size'])
        require(len(content) == item['size'] and sha256(content) == item['sha256'])
        chunks = []
        for offset in range(0, len(content), CHUNK):
            block = content[offset:offset + CHUNK]
            key = sha256(block)
            (destination / key).write_bytes(block)
            chunks.append(key)
        capacity -= len(content)
        index[name] = dict(size=len(content), sha256=sha256(content), chunks=chunks)
    listing = canonical(index)
    require(len(listing) <= min(capacity, CHUNK) and len(list(destination.iterdir())) <= 500)
    (destination / 'index.json').write_bytes(listing)
    return sha256(listing)


def qualify(release, expected, tools):
    env = os.environ
    policy = signed_baseline(download(env['BASELINE_URL'], 32 * 1024**2), env['BASELINE_SIGNATURE'],
                             env['BASELINE_KEY'], expected)
    (EVIDENCE / 'baseline.json').write_bytes(canonical(policy))
    pair = parse((EVIDENCE / 'pair.json').read_bytes())
    data, identity = release.candidate(pair['runner'], pair['search'], pair['package_sha256'])
    _, package = release.dist.verify(data, identity, pair['package_sha256'])
    require(fingerprint(package['files']) == policy['package_inventory'])
    expiry = policy['expires']
    changes = {}
    for kind, repository in [('runner', release.RUNNER), ('search', release.SEARCH)]:
        image = release.local_image(kind, repository)
        require(policy[kind].get('toolchain', tools) == tools)
        require(image.index == pair['runner' if kind == 'runner' else 'search_index']
                and image.runtime == pair['runner_runtime' if kind == 'runner' else 'search']
                and image.config_digest == pair[kind + '_config'])
        (EVIDENCE / f'{kind}.spdx.json').write_bytes(canonical(image.sbom))
        (EVIDENCE / f'{kind}.provenance.json').write_bytes(canonical(image.provenance))
        deadline, key = reconcile(image, parse((EVIDENCE / f'{kind}-scan.json').read_bytes()),
                                  parse((EVIDENCE / f'{kind}-db.json').read_bytes()),
                                  *layers(kind, image), policy[kind], int(time.time()))
        expiry = min(expiry, deadline)
        changes[kind] = comparison(policy[kind], key)
    pair.update(version=identity['version'], expires=expiry, sources=bundle(policy),
                repository_limit=policy['retention']['repository_limit'],
                evidence=fingerprint({p.name: sha256(p.read_bytes()) for p in EVIDENCE.glob('*.json')}),
                changes=changes, components=sum(
        len(policy[k]['components']) for k in ('runner', 'search')))
    return pair
