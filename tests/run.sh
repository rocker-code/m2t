#!/usr/bin/env bash
# Builds the runner and test images and runs the bats suites inside the test image.
# Usage: tests/run.sh [bats args...]   (default: every suite under tests/runner and tests/cli)
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
docker build -q -f "$root/runner/Dockerfile" -t m2t-runner:dev "$root" >/dev/null
docker build -q -f "$root/tests/Dockerfile" -t m2t-test:dev "$root/tests" >/dev/null
docker run --rm -v "$root":/code:ro m2t-test:dev bash -c '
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
exec docker run --rm -v "$root":/code:ro m2t-test:dev bats "$@"
