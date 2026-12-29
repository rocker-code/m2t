#!/usr/bin/env bash
# Ephemeral keyring. Each role receives only its own decryption key.
set -euo pipefail
umask 077
exec 2>/dev/null
private=$(mktemp -d)
trap 'rm -rf -- "$private"' EXIT
export GNUPGHOME="$private"
gpg_args=(--no-options --batch --no-tty --quiet)
mode=${1:?}
role=${2:?}
[[ ${GITHUB_REF:?} =~ ^refs/tags/v([0-9][0-9A-Za-z.-]*)$ ]] || exit 1
package=m2t-${BASH_REMATCH[1]}.tar.gz
case $role in
    package) files=("release-evidence/$package") ;;
    images) files=(release-images/runner release-images/search) ;;
    sources) files=(recipient) ;;
    diagnostics) files=(release-evidence) ;;
    proof) files=(consumer-evidence/proof.json consumer-evidence/phases.tsv) ;;
    *) exit 64 ;;
esac
case $mode in
    seal)
        printf '%s\n' "${PUBLIC_KEY:?}" >"$private/pub"
        unset PUBLIC_KEY
        tar -cf - -- "${files[@]}" |
            gpg "${gpg_args[@]}" --compress-algo none --recipient-file "$private/pub" \
                --encrypt --output "$private/sealed"
        mv "$private/sealed" "$role.gpg" ;;
    recover)
        [[ $role != diagnostics && $role != proof ]] || exit 1
        gpg "${gpg_args[@]}" --import <<<"${PRIVATE_KEY:?}"
        unset PRIVATE_KEY
        gpg "${gpg_args[@]}" --decrypt --output "$private/data" "$role.gpg"
        python3 -IB - "$private/data" "${files[@]}" <<'PY'
import pathlib, shutil, sys, tarfile
seen = set()
with tarfile.open(sys.argv[1], 'r:') as archive:
    for member in archive:
        path = pathlib.Path(member.name)
        if ('..' in path.parts or path.is_absolute() or path in seen or
                not any(path.is_relative_to(root) for root in sys.argv[2:]) or
                not (member.isfile() or member.isdir())):
            sys.exit(1)
        seen.add(path)
        if member.isfile():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as output:
                shutil.copyfileobj(archive.extractfile(member), output)
if not all(pathlib.Path(root).exists() for root in sys.argv[2:]):
    sys.exit(1)
PY
        ;;
    *) exit 64 ;;
esac
