#!/usr/bin/env bash
# Render every maintained topology without starting/provisioning any resource.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
: >"$scratch/database.env"
printf 'fixture-only-not-a-real-secret\n' >"$scratch/password"
export M2T_INSTANCE=m2t-ci M2T_WORKTREE="$root" M2T_VENDOR_KEY=ci M2T_VENDOR_VOLUME=m2t-vendor-ci
export M2T_ENVIRONMENT_DIGEST=ci M2T_DB_ENV_FILE="$scratch/database.env"
export M2T_RUNNER_IMAGE="${1:-m2t-runner:dev}"
export M2T_RUNNER_IMAGE_ID=ci M2T_SHARED_DB_NETWORK=m2t-ci-database-network
export M2T_SHARED_DB_ID=ci M2T_SHARED_DB_CONFIG=ci M2T_SHARED_DB_IMAGE=mariadb:11.4
export M2T_SHARED_DB_PROJECT=m2t-ci-database M2T_SHARED_DB_PASSWORD_FILE="$scratch/password"
for template in instance graphql shared-database; do
  docker compose -p m2t-ci -f "$root/skills/m2t-integration-tests/scripts/compose/$template.yaml" \
    config >"$scratch/$template.yaml"
  if grep -q 'ports:' "$scratch/$template.yaml"; then
    echo "template $template publishes a host port" >&2
    exit 1
  fi
done
echo 'Compose instance/GraphQL/shared-database render and no-host-ports: PASS'

# Exercise the exact generated overlay, rather than duplicating its fields
# in a hand-rendered test profile.
python3 - "$root" "$scratch" <<'PY'
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
root, scratch = map(Path, sys.argv[1:])
skill = root / 'skills/m2t-integration-tests'
sys.path.insert(0, str(skill / 'scripts/lib'))
from search_service import overlay

for template, scope in (('instance', 'integration'), ('graphql', 'graphql')):
    expected = {'name': os.environ['M2T_INSTANCE'], 'digest': os.environ['M2T_ENVIRONMENT_DIGEST'],
                'identity': {'scope': scope, 'job': '', 'worktree': os.environ['M2T_WORKTREE']}}
    for profile, heap, cpus, flags in (
        ('minimum', '128m', 2, ' -XX:ActiveProcessorCount=2'),
        ('full', '256m', 2, ''),
        ('custom', '644m', None, ''),
    ):
        desired = {'profile': profile, 'identity': 'a' * 64, 'generation': 'b' * 32,
                   'reference': 'local.example/search:' + profile, 'cpus': cpus,
                   'jvm_options': f'-Xms{heap} -Xmx{heap}' + flags}
        override = scratch / 'search-overlay.json'
        override.write_text(json.dumps(overlay({'expected': expected, 'desired': desired})))
        rendered = json.loads(subprocess.check_output(
            ['docker', 'compose', '-p', expected['name'], '-f', str(skill / f'scripts/compose/{template}.yaml'),
             '-f', str(override), 'config', '--format', 'json'], text=True))
        search = rendered['services']['search']
        assert search['image'] == desired['reference']
        assert search['environment']['OPENSEARCH_JAVA_OPTS'] == desired['jvm_options']
        assert float(search.get('cpus') or 0) == (cpus or 0) and search.get('entrypoint') is None
        assert search['pull_policy'] == 'never'
        assert not search.get('ports') and set(search['networks']) == {'default'}
        assert [mount['source'] for mount in search['volumes']] == ['search']
        assert 'search' not in {mount.get('source') for mount in rendered['services']['runner']['volumes']}
        assert rendered['volumes']['search']['labels']['m2t.search.generation'] == desired['generation']
print('Resolved Minimum, Full and custom overlays: integration and GraphQL PASS')
PY
