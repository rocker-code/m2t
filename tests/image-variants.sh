#!/usr/bin/env bash
# Read-only validation; keep local tags distinct across revisions and dirty inputs.
set -euo pipefail
cd "$(dirname "$0")/.."
M2T_SOURCE=$PWD
source skills/m2t-integration-tests/scripts/lib/image.sh
revision=$(git rev-parse HEAD)
plan=$(python3 -B scripts/package_release.py "$revision")
inputs=$(m2t_runner_source_hash)
recipe=skills/m2t-integration-tests/search
while read -r name value; do
  case $name in
    php*)
      tag="m2t-runner:$name-$revision-$inputs"
      docker build --platform linux/amd64 --build-arg PHP_MINOR="$value" -f runner/Dockerfile -t "$tag" .
      if [[ ${1:-} == --ci ]]; then
        alias_tag="$name-ci"
        if [[ $name == php84 ]]; then alias_tag=dev; fi
        docker tag "$tag" "m2t-runner:$alias_tag"
      fi
      tests/image-smoke.sh "$tag" "$value"
      if [[ $name == php84 ]]; then
        echo "VALIDATED_RUNNER=$tag" >> "${GITHUB_ENV:-/dev/stdout}"
      fi ;;
    opensearch3)
      tree=$(git rev-parse "$revision:$recipe")
      tag="m2t-opensearch:$name-$revision-$tree"
      docker build --platform linux/amd64 -t "$tag" "$recipe"
      if [[ ${1:-} == --ci ]]; then docker tag "$tag" m2t-opensearch:ci; fi
      tests/search-image-smoke.sh "$tag"
      tests/search-image-smoke.sh --checksum-failure ;;
    *)
      docker buildx imagetools inspect --format '{{json .Image}}' "$value" |
        python3 -c 'import json, sys; image=json.load(sys.stdin); sys.exit((image["os"],image["architecture"]) != ("linux","amd64"))' ;;
  esac
done <<<"$plan"
