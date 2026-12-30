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
export M2T_MINIMUM_IMAGE=m2t-opensearch:ci M2T_MINIMUM_HEAP=128m
export M2T_RUNNER_IMAGE_ID=ci M2T_SHARED_DB_NETWORK=m2t-ci-database-network
export M2T_AMQP_IMAGE=rabbitmq:4.3 M2T_VALKEY_IMAGE=valkey/valkey:9
export M2T_SANDBOX_ID=example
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

python3 - "$root" <<'PYCODE'
import json
import os
from pathlib import Path
import subprocess
import sys

compose = Path(sys.argv[1]) / 'skills/m2t-integration-tests/scripts/compose'
for template in ('instance', 'graphql', 'e2e'):
    for heap in ('128m', '192m'):
        rendered = json.loads(subprocess.check_output(
            ['docker', 'compose', '-p', 'm2t-ci', '-f', str(compose / (template + '.yaml')),
             'config', '--format', 'json'], text=True, env=dict(os.environ, M2T_MINIMUM_HEAP=heap)))
        search = rendered['services']['search']
        if template != 'e2e':
            services = rendered['services']
            assert set(services) == {'runner', 'search', 'amqp'} | ({'valkey'} if template == 'graphql' else set())
            assert services['amqp']['image'] == os.environ['M2T_AMQP_IMAGE']
            if template == 'graphql':
                assert services['valkey']['image'] == os.environ['M2T_VALKEY_IMAGE']
        assert search['image'] == os.environ['M2T_MINIMUM_IMAGE']
        assert search['environment']['OPENSEARCH_JAVA_OPTS'] == f'-Xms{heap} -Xmx{heap} -XX:ActiveProcessorCount=2'
        assert float(search['cpus']) == 2 and search.get('entrypoint') is None
        assert search['pull_policy'] == 'never'
        assert not search.get('ports') and set(search['networks']) == {'default'}
        assert [(mount['source'], mount['target']) for mount in search['volumes']] == [
            ('search', '/usr/share/opensearch/data')]
        assert 'search' not in {mount.get('source') for mount in rendered['services']['runner']['volumes']}
        assert rendered['volumes']['search']['labels']['m2t.search.storage'] == 'minimum-v1'
services = rendered['services']
assert rendered['networks']['default']['internal'] is True
assert [k for k,v in services.items() if v.get('ports')] == ['relay']
relay = services['relay']
assert set(relay['networks']) == {'default', 'publication'} and not relay.get('volumes')
assert len(relay['ports']) == 1 and relay['ports'][0]['host_ip'] == '127.0.0.1'
assert relay['ports'][0]['target'] == 8080 and not relay['ports'][0].get('published')
for role in ('http', 'runner'):
    assert set(services[role]['networks']) == {'default', 'database'}
    assert {v['target'] for v in services[role]['volumes']} == {'/app', '/app/src/vendor'}
    assert all(v['type'] == 'volume' for v in services[role]['volumes'])
for role in ('search', 'amqp', 'valkey'):
    assert set(services[role]['networks']) == {'default'}
print('Minimum settings and E2E loopback topology: PASS')
PYCODE
