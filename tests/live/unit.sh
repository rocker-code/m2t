#!/usr/bin/env bash
# Real, service-free unit proof against an explicitly disposable Magento checkout.
# Usage: tests/live/unit.sh <pinned-image> <disposable-worktree> <application-relative-test> [filter]
# Requires a valid synthetic $HOME/.composer/auth.json even with a compatible cache.
set -euo pipefail
[[ $# -ge 3 && $# -le 4 ]] || { echo 'usage: unit.sh <image> <disposable-worktree> <application-relative-test> [filter]' >&2; exit 64; }
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
image=$1 wt=$2 path=$3 filter=${4:-}
project=$root/skills/m2t-integration-tests/scripts/lib/project.py
layout=$(python3 -IB "$project" select "$wt" unit '' | cut -f2)
[[ -n $layout && -d $wt/.git && -f $wt/$layout/composer.lock ]] || { echo 'use a standalone initialized disposable Magento clone' >&2; exit 64; }
before=$(git -C "$wt" status --porcelain=v1 --untracked-files=all)
index_before=$(stat -c '%u:%g:%a:%s:%Y' "$wt/.git/index")
test_before=$(stat -c '%u:%g:%a:%s:%Y' "$wt/$layout/$path")
containers_before=$(docker ps -a --filter label=m2t.kind=unit --format '{{.Names}}' | sort)
report=$(mktemp "${TMPDIR:-/tmp/opencode}/m2t-unit-report.XXXXXXXX.xml")
rm -f -- "$report"
trap 'rm -f -- "$report"' EXIT
args=(--junit "$report" "$path")
[[ -z $filter ]] || args+=(--filter "$filter")
M2T_RUNNER_IMAGE=$image "$root/bin/m2t" --worktree "$wt" unit "${args[@]}"
python3 - "$report" <<'PY'
import sys
import xml.etree.ElementTree as ET
cases = ET.parse(sys.argv[1]).getroot().iter('testcase')
count = sum(not any(child.tag in ('skipped', 'incomplete') for child in case) for case in cases)
assert count > 0, 'no executable testcases in JUnit'
print(f'unit smoke: {count} executable test(s)')
PY
[[ $(git -C "$wt" status --porcelain=v1 --untracked-files=all) == "$before" ]]
[[ $(stat -c '%u:%g:%a:%s:%Y' "$wt/.git/index") == "$index_before" ]]
[[ $(stat -c '%u:%g:%a:%s:%Y' "$wt/$layout/$path") == "$test_before" ]]
[[ $(docker ps -a --filter label=m2t.kind=unit --format '{{.Names}}' | sort) == "$containers_before" ]]
echo 'unit smoke: source/index metadata and disposable container inventory unchanged'
