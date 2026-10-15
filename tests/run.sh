#!/usr/bin/env bash
# Builds the runner and test images and runs the bats suites inside the test image.
# Usage: tests/run.sh [bats args...]   (default: every suite under tests/runner and tests/cli)
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
docker build -q -f "$root/runner/Dockerfile" -t m2t-runner:dev "$root" >/dev/null
docker build -q -f "$root/tests/Dockerfile" -t m2t-test:dev "$root/tests" >/dev/null
if [[ $# -eq 0 ]]; then
  set -- tests/runner tests/cli
fi
exec docker run --rm -v "$root":/code:ro m2t-test:dev bats "$@"
