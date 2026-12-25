#!/usr/bin/env bash
# Workflow artifacts can be downloaded by repository readers. Keep the private
# reports sealed. Only the approved publication job needs the OCI layouts.
set -euo pipefail
umask 077

key=${M2T_EVIDENCE_PASSPHRASE:-}
unset M2T_EVIDENCE_PASSPHRASE
if [[ ${#key} -lt 32 || $key == *$'\n'* || $key == *$'\r'* ]]; then
    echo 'm2t: configure a dedicated release evidence passphrase before publishing' >&2
    exit 1
fi
[[ ${GITHUB_REPOSITORY:-} == rocker-code/m2t && ${GITHUB_EVENT_NAME:-} == push &&
   ${GITHUB_REF:-} =~ ^refs/tags/v([0-9][0-9A-Za-z.-]*)$ ]] || exit 1
package="m2t-${BASH_REMATCH[1]}.tar.gz"
command -v gpg >/dev/null
[[ ${1:-} != check ]] || exit 0

private=$(mktemp -d)
trap 'rm -rf -- "$private"' EXIT
crypt() {
    gpg --no-options --homedir "$private" --batch --no-symkey-cache \
        --pinentry-mode loopback --passphrase-fd 3 "$@" 3<<<"$key"
}

seal() {
    local source=$1 file
    shift
    for file in "$@"; do
        [[ -f $source/$file && ! -L $source/$file && -s $source/$file ]] || exit 1
    done
    tar -C "$source" -czf - -- "$@" |
        crypt --symmetric --cipher-algo AES256 --output "$source.tar.gz.gpg"
}

case ${1:-} in
    seal-release)
        seal release-evidence "$package" pair.json {runner,search}.spdx.json \
            {runner,search}.provenance.json {runner,search}-scan.json ;;
    seal-images)
        tar -C release-images -cf - -- runner search |
            crypt --symmetric --cipher-algo AES256 --compress-algo none --output release-images.tar.gpg ;;
    images)
        crypt --output "$private/images.tar" --decrypt secure-input/release-images.tar.gpg
        mkdir release-images
        tar -C release-images -xf "$private/images.tar" -- runner search ;;
    seal-consumer)
        seal consumer-evidence proof.json phases.tsv ;;
    candidate)
        # Finish decryption and authentication before consuming any plaintext.
        crypt --output "$private/evidence.tar.gz" --decrypt secure-input/release-evidence.tar.gz.gpg
        mkdir release-evidence
        tar -xOzf "$private/evidence.tar.gz" -- "$package" > "release-evidence/$package" ;;
    *) exit 64 ;;
esac
