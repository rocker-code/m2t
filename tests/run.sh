#!/usr/bin/env bash
# Builds the runner and test images and runs the bats suites inside the test image.
# Usage: tests/run.sh [bats args...]   (default: every suite under tests/runner and tests/cli)
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
if [[ -z ${VALIDATED_RUNNER:-} ]]; then
  VALIDATED_RUNNER=m2t-runner:dev
  docker build -q -f "$root/runner/Dockerfile" -t "$VALIDATED_RUNNER" "$root" >/dev/null
fi
test_image="m2t-test:${VALIDATED_RUNNER##*:}"
docker build -q --build-arg RUNNER_IMAGE="$VALIDATED_RUNNER" -f "$root/tests/Dockerfile" -t "$test_image" "$root/tests" >/dev/null
docker run --rm -v "$root":/code:ro "$test_image" bash -c '
  set -e
  command -v python3 >/dev/null
  export HOME=$(mktemp -d)
  trap '\''rm -rf -- "$HOME"'\'' EXIT
  mkdir -p "$HOME/.composer"
  readonly M2T_HOME=/code/skills/m2t-integration-tests/scripts
  source /code/skills/m2t-integration-tests/scripts/lib/common.sh
  source /code/skills/m2t-integration-tests/scripts/lib/vendor.sh
  printf "{}" >"$HOME/.composer/auth.json"
  m2t_vendor_preflight
  printf "invalid" >"$HOME/.composer/auth.json"
  if (m2t_vendor_preflight) >/dev/null 2>&1; then exit 1; fi
'
if [[ $# -eq 0 ]]; then
  set -- tests/runner tests/cli
fi
exec docker run --rm -v "$root":/code:ro "$test_image" bats "$@"
