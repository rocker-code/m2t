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

[[ $(git -C "$root" rev-parse HEAD) == "$revision" ]]
[[ $(git -C "$fixture" rev-parse HEAD) == "$fixture_revision" ]]
[[ -z $(git -C "$fixture" status --short --untracked-files=all) ]]
[[ -s $fixture/docker/db/dump.sql &&
   -s $fixture/src/app/etc/env.php.template &&
   -s $fixture/src/composer.lock &&
   -s $fixture/src/$test_path ]]
[[ $(docker version --format '{{.Server.Os}}/{{.Server.Arch}}') =~ ^linux/(amd64|x86_64)$ ]]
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
    | sha256sum --check --status
chmod 700 "$compose"
[[ $(docker compose version --short) == 5.0.2 ]]
printf '%s' "${COMPOSER_AUTH:?read-only fixture Composer access is required}" > "$home/.composer/auth.json"
unset COMPOSER_AUTH M2T_RUNNER_IMAGE M2T_SEARCH_IMAGE M2T_SEARCH_PROFILE M2T_SEARCH_HEAP
printf '%s' "${GH_TOKEN:?read-only GitHub/GHCR token is required}" \
    | docker login ghcr.io --username "${GITHUB_ACTOR:?}" --password-stdin
python3 "$root/scripts/install.py" --revision "$revision" --mode install
install="$XDG_DATA_HOME/m2t/active"
[[ $(cat "$install/runner-image") == "$runner" && $(cat "$install/search-image") == "$search" ]]
python3 -c '
import json
from pathlib import Path
import sys
manifest = json.loads(Path(sys.argv[1]).read_text())
assert manifest["revision"] == sys.argv[2]
assert manifest["image"] == sys.argv[3]
assert manifest["search"]["image"] == sys.argv[4]
' "$install/manifest.json" "$revision" "$runner" "$search"

mkdir -p "$root/consumer-evidence"
cd "$home"  # Keep the installed entrypoint independent of the release checkout.
"$home/.local/bin/m2t" --worktree "$fixture" graphql --adapter rancho --sandbox-id "$sandbox" \
    --junit "$home/native.xml" --timings "$home/phases.tsv" "$test_path" --filter testSearch
mapfile -t containers < <(docker ps -aq --filter 'label=m2t.scope=graphql' \
    --filter "label=m2t.sandbox-id=$sandbox" --filter 'label=com.docker.compose.service=search')
(("${#containers[@]}" == 1))
cid=${containers[0]}
[[ $(docker inspect "$cid" --format '{{.Config.Image}} {{.State.Health.Status}}') == "$search healthy" ]]
docker pull --platform linux/amd64 "$search"
recorded_image=$(docker inspect "$cid" --format '{{.Image}}')
[[ $(docker image inspect "$search" --format '{{.Id}}') == "$recorded_image" ]]
python3 - "$home/native.xml" "$revision" "$runner" "$search" "$recorded_image" "$fixture_revision" <<'PY' \
    > "$root/consumer-evidence/proof.json"
import json
import sys
import xml.etree.ElementTree as ET
report, revision, runner, search, image, fixture = sys.argv[1:]
tests = ET.parse(report).findall(".//testcase")
passing = [
    test.get("name") for test in tests
    if all(test.find(tag) is None for tag in ("skipped", "failure", "error"))
]
assert tests and all(test.find("error") is None and test.find("failure") is None for test in tests)
assert any(name and name.startswith("testSearch") for name in passing), passing
print(json.dumps({
    "revision": revision, "runner": runner, "search": search, "search_image": image,
    "fixture": fixture, "passing_search_cases": [name for name in passing if name.startswith("testSearch")],
}, indent=2))
PY
cp "$home/phases.tsv" "$root/consumer-evidence/phases.tsv"
python3 "$root/scripts/release-images.py" proof "$revision" "$runner" "$search"
