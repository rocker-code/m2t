#!/bin/sh
# Keep every action inside a complete function: a truncated definition cannot execute.
m2t_bootstrap() (
    set -eu
    umask 077
    for prerequisite in gh python3 mktemp; do
        command -v "$prerequisite" >/dev/null 2>&1 || {
            echo "m2t: missing prerequisite: $prerequisite" >&2; exit 1;
        }
    done
    tmp=$(mktemp -d) || exit 1
    trap 'rm -rf "$tmp"' 0
    trap 'exit 1' HUP INT TERM
    echo 'm2t: downloading verified installer; package follows the latest runner'
    revision=$(gh api repos/rocker-code/m2t/commits/main --jq .sha) || exit 1
    gh api "repos/rocker-code/m2t/contents/scripts/install.py?ref=$revision" > "$tmp/installer.json" || exit 1
    python3 - "$tmp" "$revision" <<'PY'
import base64, hashlib, json, pathlib, re, sys
root, revision = pathlib.Path(sys.argv[1]), sys.argv[2]
if not re.fullmatch(r'[0-9a-f]{40}', revision):
    raise SystemExit('m2t: invalid main revision')
metadata = json.loads((root / 'installer.json').read_text())
if metadata.get('type') != 'file' or metadata.get('path') != 'scripts/install.py' or metadata.get('encoding') != 'base64':
    raise SystemExit('m2t: invalid installer metadata')
content = base64.b64decode(''.join(metadata['content'].split()), validate=True)
blob = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
if blob != metadata.get('sha') or len(content) != metadata.get('size'):
    raise SystemExit('m2t: incomplete or corrupted installer')
(root / 'install.py').write_bytes(content)
PY
    python3 "$tmp/install.py" --latest --mode install
)
m2t_bootstrap
