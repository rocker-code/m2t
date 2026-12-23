#!/usr/bin/env bash
# Only on an exclusive disposable executor. Start with one seeded demo, an
# unseeded dump fixture and private GraphQL (same token) and integration controls.
# For root switching alone: DEMO --switch-root SEEDED PEER --disposable.
# The unconfigured demo must have identical committed src and shop/web trees.
set -euo pipefail
: "${XDG_STATE_HOME:?private test state}" "${M2T_RUNNER_IMAGE:?candidate}"
api() {
  local project=$1 id=$2
  shift 2
  m2t --worktree "$project" e2e "$@" --sandbox-id "$id" --json </dev/null
}
url() {
  api "$@" | jq -er 'select(.state=="ready" and .exit_code==0) | .graphql_url'
}
product() {
  curl -q --noproxy '*' -fsS --max-time 30 -H 'Content-Type: application/json' \
    --data '{"query":"{products(filter:{sku:{eq:\"demo-70\"}}){items{sku}}}"}' "$1" |
    jq -e --argjson n "$2" 'has("errors")==false and (.data.products.items|length)==$n'
}
demo=$(realpath -e "$1")
seeded=$3
if [[ $2 == --switch-root ]]; then
  [[ $# == 5 && $5 == --disposable ]]
  peer=$4
  [[ $(git -C "$demo" rev-parse HEAD:src) == "$(git -C "$demo" rev-parse HEAD:shop/web)" ]]
else
  [[ $# == 6 && $6 == --disposable ]]
  control_project=$(realpath -e "$2")
  control=$4 peer=$5
  [[ $demo != "$control_project" ]]
  other=$(url "$control_project" "$control" status)
fi
[[ $peer != "$seeded" ]]
first=$(url "$demo" "$seeded" status)
product "$first" 1
api "$demo" "$peer" status | jq -e '.state=="stopped"'
trap 'api "$demo" "$peer" down --yes' EXIT
second=$(url "$demo" "$peer" up --adapter demo)
[[ $first != "$second" ]]
product "$second" 0
if [[ $2 == --switch-root ]]; then
  python3 -B tests/live/e2e-recovery.py "$demo" "$peer" --disposable --retire-after-switch
  trap - EXIT
  if curl -q --noproxy '*' -s --max-time 5 "$second" >/dev/null; then exit 1; fi
  [[ $(url "$demo" "$seeded" status) == "$first" ]]
  product "$first" 1
  exit 0
fi
[[ $first != "$other" && $second != "$other" ]]
echo "distinct endpoints: $first $second $other"
python3 -B - "$demo" "$control_project" "$seeded" "$control" "$peer" <<'PY'
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, "skills/m2t-integration-tests/scripts/lib")
import environment
demo, control_project = map(Path, sys.argv[1:3])
seeded, control, peer = sys.argv[3:]
records = [environment.identity(*args) for args in (
    (demo,"e2e",seeded),(demo,"e2e",peer),(control_project,"e2e",control),
    (control_project,"graphql",control),(control_project,"integration",""))]
for field in ("account","database","name"):
    assert len({r[field] for r in records}) == len(records)
def docker(*args):
    return subprocess.check_output(["docker",*args],text=True).strip()
apps = set()
for i,r in enumerate(records):
    name = r["name"]
    app = name + "-runner-1"
    assert docker("inspect","-f","{{.State.Running}}",app) == "true"
    ids = docker("ps","-aq","--filter","label=com.docker.compose.project="+name).split()
    for cid in ids:
        if i<3 and docker("inspect","-f","{{.Name}}",cid)=="/"+name+"-relay-1":
            continue
        assert not json.loads(docker("inspect","-f","{{json .HostConfig.PortBindings}}",cid))
    if i>=3:
        continue
    apps.add(docker("inspect","-f",'{{range .Mounts}}{{if eq .Destination "/app"}}{{.Name}}{{end}}{{end}}',app))
    networks = json.loads(docker("inspect","-f","{{json .NetworkSettings.Networks}}",name+"-http-1"))
    db_ip, = [v["IPAddress"] for k,v in networks.items() if k!=name+"_default"]
    assert db_ip
    docker("exec",records[3]["name"]+"-runner-1","php","-r",
           'exit(@fsockopen($argv[1],8080,$errno,$msg,2) ? 1 : 0);',db_ip)
    # No default IPv4 route to external networks. Verify an actual scoped
    # connection first, then require permission denial on the neighbor.
    docker("exec",app,"bash","-ec",'''
        ! grep -qE '^[^[:space:]]+[[:space:]]+00000000[[:space:]]' /proc/net/route
        source /m2t/bin/m2t-phase-lib.sh
        m2t_phase_sql -e "SELECT COUNT(*) FROM store" >/dev/null
        if msg=$(m2t_phase_sql -e "SELECT COUNT(*) FROM $1.store" 2>&1); then exit 1; fi
        [[ $msg == *"denied"* ]]
    ''',"test",records[(i+1)%3]["database"])
    print(name,"restricted database and HTTP confirmed")
assert len(apps)==3 and "" not in apps
PY
code=0
m2t --worktree "$demo" down --yes || code=$?
[[ $code == 73 ]]
api "$demo" "$peer" down --dry-run | jq -e '.preview.database'
api "$demo" "$peer" down --yes | jq -e '.state=="stopped"'
api "$demo" "$peer" down --yes | jq -e '.state=="stopped"'
trap - EXIT
if curl -q --noproxy '*' -s --max-time 5 "$second" >/dev/null; then exit 1; fi
[[ $(url "$demo" "$seeded" status) == "$first" ]]
[[ $(url "$control_project" "$control" status) == "$other" ]]
product "$first" 1
