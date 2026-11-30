#!/usr/bin/env bash
# Runs only on a clean, disposable read-only release consumer.
set -euo pipefail
umask 077
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
fixture=$(realpath -- "${1:?fixture checkout required}")
revision=${RELEASE_REVISION:?}
runner=${RELEASE_RUNNER:?}
search=${RELEASE_SEARCH:?}
fixture_revision=4262823d4b9887d59a69fcae0de34fdaa92cf97c
test_path=dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php
sandbox="release-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}"

fail() {
    printf 'm2t consumer proof: %s\n' "$1" >&2
    exit "${2:-1}"
}

[[ $(git -C "$root" rev-parse HEAD 2>/dev/null) == "$revision" ]] || fail 'release checkout revision mismatch'
[[ $(git -C "$fixture" rev-parse HEAD 2>/dev/null) == "$fixture_revision" ]] || fail 'fixture revision mismatch'
fixture_status=$(git -C "$fixture" status --short --untracked-files=all 2>/dev/null) || fail 'cannot check fixture cleanliness'
[[ -z $fixture_status ]] || fail 'fixture checkout is dirty'
[[ -s $fixture/docker/db/dump.sql &&
   -s $fixture/src/app/etc/env.php.template &&
   -s $fixture/src/composer.lock &&
   -s $fixture/src/$test_path ]] || fail 'required fixture inputs are missing'
[[ $(docker version --format '{{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null) =~ ^linux/(amd64|x86_64)$ ]] \
    || fail 'Docker server is unavailable or is not Linux amd64'
for ref in "$runner" "$search"; do
    if docker image inspect "$ref" >/dev/null 2>&1; then
        echo "released images already present: consumer proof requires a clean Docker store" >&2
        exit 78
    fi
done

home=$(mktemp -d "${RUNNER_TEMP:?}/m2t-consumer.XXXXXXXX")
trap 'rm -f -- "$home/.composer/auth.json" "$home/docker/config.json"' EXIT
export HOME="$home" XDG_DATA_HOME="$home/data" XDG_CONFIG_HOME="$home/config" XDG_STATE_HOME="$home/state"
export DOCKER_CONFIG="$home/docker" GH_CONFIG_DIR="$home/gh"
mkdir -p "$home/.composer" "$DOCKER_CONFIG/cli-plugins"
# Use the Compose version proven on this hosted fixture. Compose 2.38.2
# misreports the explicitly disabled runner healthcheck during up --wait.
compose="$DOCKER_CONFIG/cli-plugins/docker-compose"
curl --fail --silent --show-error --location --proto '=https' \
    https://github.com/docker/compose/releases/download/v5.0.2/docker-compose-linux-x86_64 \
    -o "$compose"
printf '%s  %s\n' 2d880f723d3da7c779c54fdaea91a842fca8af55d1397f1ed8d7cbab3dd7af67 "$compose" \
    | sha256sum --check --status || fail 'Compose checksum mismatch'
chmod 700 "$compose"
[[ $(docker compose version --short 2>/dev/null) == 5.0.2 ]] || fail 'pinned Compose version is unavailable'
printf '%s' "${COMPOSER_AUTH:?read-only fixture Composer access is required}" > "$home/.composer/auth.json"
unset COMPOSER_AUTH M2T_RUNNER_IMAGE M2T_SEARCH_IMAGE M2T_SEARCH_PROFILE M2T_SEARCH_HEAP
printf '%s' "${GH_TOKEN:?read-only GitHub/GHCR token is required}" \
    | docker login ghcr.io --username "${GITHUB_ACTOR:?}" --password-stdin
python3 "$root/scripts/install.py" --revision "$revision" --mode install
install="$XDG_DATA_HOME/m2t/active"
[[ $(cat "$install/runner-image" 2>/dev/null) == "$runner" ]] || fail 'installed runner digest mismatch'
[[ $(cat "$install/search-image" 2>/dev/null) == "$search" ]] || fail 'installed search digest mismatch'
python3 -c '
import json
from pathlib import Path
import sys
manifest = json.loads(Path(sys.argv[1]).read_text())
sys.exit((manifest["revision"], manifest["image"], manifest["search"]["image"]) != tuple(sys.argv[2:]))
' "$install/manifest.json" "$revision" "$runner" "$search" 2>/dev/null || fail 'installed manifest does not match the release pair'

mkdir -p "$root/consumer-evidence"
cd "$home"  # Keep the installed entrypoint independent of the release checkout.
m2t="$home/.local/bin/m2t"
"$m2t" --worktree "$fixture" graphql --adapter rancho --sandbox-id "$sandbox" --tag "workflow_run=$sandbox" \
    --junit "$home/native.xml" --timings "$home/phases.tsv" "$test_path" --filter testSearch \
    || fail 'installed CLI GraphQL search failed' "$?"
proof=$(python3 "$root/scripts/verify-consumer-search.py" "$m2t" "$home/native.xml" \
    "$revision" "$runner" "$search" "$fixture" "$fixture_revision" "$sandbox" "$test_path")
printf '%s\n' "$proof" >"$root/consumer-evidence/proof.json" || fail 'cannot write consumer proof'
[[ -s $home/phases.tsv ]] || fail 'GraphQL timings were not exported'
cp "$home/phases.tsv" "$root/consumer-evidence/phases.tsv" 2>/dev/null || fail 'cannot copy GraphQL timings'
python3 "$root/scripts/release-images.py" proof "$revision" "$runner" "$search" || fail 'cannot emit promotion receipt'
