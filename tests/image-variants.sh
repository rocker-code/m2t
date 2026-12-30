#!/usr/bin/env bash
# Read-only validation; keep local tags distinct across revisions and dirty inputs.
set -euo pipefail
cd "$(dirname "$0")/.."
plan=$(python3 -B scripts/package_release.py)
matrix=tests/live/matrix_images.py
while read -r name value; do
  case $name in
    php*)
      tag=$(python3 -B "$matrix" build "$name")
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
      tag=$(python3 -B "$matrix" build "$name")
      if [[ ${1:-} == --ci ]]; then docker tag "$tag" m2t-opensearch:ci; fi
      tests/search-image-smoke.sh "$tag"
      tests/search-image-smoke.sh --checksum-failure ;;
    *)
      docker buildx imagetools inspect --format '{{json .Image}}' "$value" |
        python3 -c 'import json, sys; image=json.load(sys.stdin); sys.exit((image["os"],image["architecture"]) != ("linux","amd64"))' ;;
  esac
done <<<"$plan"
if [[ -n ${MATRIX_EXPORT:-} ]]; then
  python3 -B "$matrix" export "$MATRIX_EXPORT"
fi
