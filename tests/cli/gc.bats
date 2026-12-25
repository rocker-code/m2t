#!/usr/bin/env bats
# tasks.md 6.5: m2t gc argument handling (removal itself is verified live).

bats_require_minimum_version 1.5.0
load helpers

setup() {
  common_setup
  load_libs
  eid=exec-20261225T120000Z-1234abcd
  rid=run-20261225T120000Z-1234abcd
}

@test "selected validates the complete request before discovery or scratch" {
  stub_docker 'exit 99'
  export TMPDIR=$BATS_TEST_TMPDIR/missing
  for extra in '--idle 1d' '--runs-older-than 2d' '--yes' '--dry-run' '--json --json' \
    "--remove-exec $eid" "--stop-search $eid" "--remove-exec $rid" '--stop-search' \
    '--remove-exec abc123' '--stop-search run-20261225T120000Z-1234ABCd' '--all' '--dry'; do
    run -64 "$M2T_BIN" gc selected --remove-exec "$eid" --yes $extra
  done
  run -64 "$M2T_BIN" gc selected --yes
  run -64 "$M2T_BIN" gc selected --stop-search "$rid"
  run -78 --separate-stderr "$M2T_BIN" --worktree "$TMPDIR" gc selected --stop-search "$rid" --remove-exec "$eid" --dry-run --json
  [[ $output == *'"mode": "preview"'*"$rid"*'"preserved"'*"$eid"*'"unproven"'* ]]
  [[ $output$stderr != *"$TMPDIR"* ]]
  [ ! -e "$XDG_STATE_HOME" ] && [ ! -e "$TMPDIR" ] && [ ! -e "$DOCKER_LOG" ]
}

selected_helper() {
  local root=$BATS_TEST_TMPDIR/project state digest
  make_worktree "$root"
  cd "$root"
  m2t_lock_environment tool "$root" '' 1
  m2t_unlock_environment
  state=$(m2t_state_dir)
  digest=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["digest"])' <<<"$M2T_ENVIRONMENT")
  export token=$(printf '%032d' 1) cid=$(printf '%064d' 2) image=sha256:$(printf '%064d' 3)
  export namespace=$(printf %s "$state" | sha256sum | cut -c1-32)
  dir=$state/executions/$eid
  (umask 077
    mkdir -p "$dir"
    touch "$state/locks/$token.lock" "$dir/output.log"
    printf '%s\0' "$eid" "$root" 12345 >"$dir/selection"
    printf '%s\n' exec-tool "$eid" "$digest" "$namespace" daemon "$token" "$image" >"$dir/helper"
    printf %s "$cid" >"$dir/helper.cid"
    printf 'execution=%s\nstatus=125\nphase=exec tool\nduration=1ms\nlog=%s/output.log\n' "$eid" "$dir" >"$dir/result")
  stub_docker '
    case $1 in
      info) echo "${server:-daemon}" ;;
      ps) [[ ${broken:-0} == 0 ]] || { echo sensitive >&2; exit 1; }
          [[ ! -e "$BATS_TEST_TMPDIR/absent" ]] || exit 0
          echo "$cid"
          if [[ $* == *invocation* && ${collision:-0} == 1 ]]; then printf "%064d\n" 4; fi ;;
      container) cat <<JSON
[{"Id":"$cid","Name":"/m2t-exec-$token","Image":"$image","Config":{"Labels":{"m2t.kind":"exec-tool","m2t.namespace":"$namespace","m2t.invocation":"$token"}},"HostConfig":{"AutoRemove":true,"NetworkMode":"none"},"State":{"Running":false,"Pid":0,"Status":"created","Paused":${paused:-false},"Restarting":false,"Dead":false}}]
JSON
        ;;
      rm) [[ $* == "rm $cid" ]] || exit 1
          touch "$BATS_TEST_TMPDIR/absent" ;;
      *) exit 99 ;;
    esac'
}

@test "selected rechecks mutable facts and reports failure separately from absence" {
  touch "$BATS_TEST_TMPDIR/.git"
  selected_helper
  run -0 "$M2T_BIN" gc selected --remove-exec "$eid" --dry-run
  [ "$output" = "preview $eid remove-exec would_remove verified" ]
  export paused=true
  run -73 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  [[ $output == *'preserved active' ]]
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --stop-search "$rid" --yes
  [[ $output == *'preserved active'*'preserved unproven'* ]]
  unset paused
  export server=other
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  unset server
  export collision=1
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  unset collision
  export broken=1
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  [[ $output == *'failed inspection_failed' && $output != *sensitive* ]]
  unset broken
  ! grep -q '^rm ' "$DOCKER_LOG"
  run -0 "$M2T_BIN" --worktree "$PWD" gc selected --remove-exec "$eid" --yes
  [[ $output == *'removed verified' ]]
  run -0 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  [[ $output == *'absent not_found' ]]
  [ "$(grep -c '^rm ' "$DOCKER_LOG")" = 1 ]
}

@test "selected refuses a different root and unsafe incomplete or redirected private evidence" {
  selected_helper
  run -78 "$M2T_BIN" --worktree "$HOME" gc selected --remove-exec "$eid" --yes
  for file in selection result helper helper.cid; do
    mv "$dir/$file" "$dir/other"
    ln -s other "$dir/$file"
    run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
    mv -T "$dir/other" "$dir/$file"
  done
  chmod 644 "$dir/result"
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  chmod 600 "$dir/result"
  printf 'status=0\n' >>"$dir/result"
  run -78 "$M2T_BIN" gc selected --remove-exec "$eid" --yes
  [ ! -e "$DOCKER_LOG" ]
}

@test "selected binds final search evidence and never escalates an unconfirmed stop" {
  selected_helper
  python3 -B - "$M2T_HOME/lib" "$(m2t_state_dir)" "$rid" "$eid" <<'PY'
import hashlib, json, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import selected_cleanup as gc
state, rid, eid = Path(sys.argv[2]), sys.argv[3], sys.argv[4]
root = Path.cwd()
os.umask(0o077)
env = gc.environment.identity(root, "integration", "")
owner = state / "environments-v2" / env["name"]
run = state / "runs" / rid
owner.mkdir()
run.mkdir(parents=True)
for lock in (state / "locks" / (env["name"] + ".lock"), run / "lock", run / "update.lock"):
    lock.touch()
image = "sha256:" + "a" * 64
cid = "b" * 64
search = dict(container_id=cid, network_id="c"*64, backing_identity="d"*64, image_id=image, cpus=2)
use = dict(environment=env["digest"], daemon="daemon", started="before", search=search, run=rid)
host = dict(version=2, state="ready", token="e"*64, environment=env,
            infrastructure=gc.environment.digest(dict(version=2, state=str(state), daemon="daemon")))
operation = dict(version=1, state="published", status=0, invocation=rid, owner=host["token"],
                 environment=env["digest"], runtime="f"*64, image=image, nonce="1"*64)
for name, value in (("ownership", env), ("database", host), ("database-operation", operation)):
    (owner / (name + ".json")).write_text(json.dumps(value))
checksum = hashlib.sha256(b"ok").hexdigest()
artifacts = [dict(name=name, status="present", bytes=2, sha256=checksum, partial=False)
             for name in ("output.log", "junit.xml", "timings.tsv")]
for item in artifacts:
    (run / item["name"]).write_bytes(b"ok")
record = dict(schema="m2t.run", schema_version=1, run_id=rid, kind="integration", state="passed",
              terminal=True, exit_code=0, verification=dict(source="final-record"), artifacts=artifacts,
              times=dict(created_at="2026-12-25T12:00:00.000Z"), code=dict(worktree=str(root)),
              process=dict(instance=env["name"]), environment=dict(search=search, runner_image_id=image))

def publish(**changes):
    raw = json.dumps({**record, **changes}).encode()
    (run / "run.json").write_bytes(raw)
    (run / "SHA256SUMS").write_text(hashlib.sha256(raw).hexdigest() + "  run.json\n" +
                                    "".join(checksum + "  " + item["name"] + "\n" for item in artifacts))

def apply():
    return gc.main(gc.environment.selection, "0", "", "--stop-search", rid, "--yes")

with patch.object(gc, "observe", return_value=True) as observe, patch.object(gc, "docker") as action:
    publish()
    assert apply() == 78  # no publication
    (owner / "search-use.json").write_text(json.dumps(use))
    for change in (dict(terminal=False), dict(kind="graphql"), dict(exit_code=1), dict(state="running")):
        publish(**change)
        assert apply() == 78
    publish()
    (run / "output.log").write_bytes(b"no")
    assert apply() == 78
    (run / "output.log").write_bytes(b"ok")
    (run / "run.json").write_bytes((run / "run.json").read_bytes() + b" ")
    assert apply() == 78
    publish()
    observe.assert_not_called()
    action.assert_not_called()
    assert gc.main(gc.environment.selection, "0", "", "--remove-exec", eid, "--stop-search", rid,
                   "--dry-run", "--json") == 0
    action.assert_not_called()
    action.side_effect = subprocess.TimeoutExpired("stop", 30)
    assert apply() == 78
    action.assert_called_once_with("stop", "--signal", "TERM", "--timeout", "-1", cid, timeout=30)
    action.side_effect = None
    assert apply() == 78  # process still live despite a successful stop response
    observe.return_value = False
    assert apply() == 0 and action.call_count == 2
PY
}

@test "durations parse to seconds" {
  [ "$(m2t_parse_duration 0s)" = 0 ]
  [ "$(m2t_parse_duration 45s)" = 45 ]
  [ "$(m2t_parse_duration 30m)" = 1800 ]
  [ "$(m2t_parse_duration 12h)" = 43200 ]
  [ "$(m2t_parse_duration 2d)" = 172800 ]
}

@test "an invalid duration exits 64" {
  stub_docker 'exit 0'
  run --separate-stderr "$M2T_BIN" gc --idle 3weeks
  [ "$status" -eq 64 ]
  [[ "$stderr" == *"invalid duration '3weeks'"* ]]
}

@test "a busy instance is kept even when its worktree is gone" {
  export GC_FIXTURE_NAME
  GC_FIXTURE_NAME=$(m2t_instance_name /nonexistent/wt)
  stub_docker '
    case "$*" in
      "ps -a --filter label=m2t.instance --format"*) printf "%s\t/nonexistent/wt\tk\n" "$GC_FIXTURE_NAME" ;;
    esac
    exit 0'
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 30' _ "$(m2t_state_dir)/locks/$GC_FIXTURE_NAME.lock" &
  holder=$!
  sleep 0.5
  run --separate-stderr "$M2T_BIN" gc
  kill "$holder"
  [ "$status" -eq 0 ]
  [[ "$stderr" == *"kept $GC_FIXTURE_NAME: a run is in progress"* ]]
  ! grep -q '^rm ' "$DOCKER_LOG"
  ! grep -q '^volume rm' "$DOCKER_LOG"
}

@test "gc retains an active exec vendor cache then removes it after the invocation lock releases" {
  stub_docker '
    case "$*" in
      "volume ls -q --filter label=m2t.kind=exec-vendor") echo m2t-exec-vendor-fixture ;;
      "run --rm --network none -v m2t-exec-vendor-fixture:/v/0:ro alpine:3 du -sb /v")
        printf "0\t/v\n" ;;
    esac
    exit 0'
  lock="$(m2t_state_dir)/locks/exec-vendor-fixture.lock"
  bash -c 'exec 9>>"$1"; flock 9; exec sleep 30' _ "$lock" &
  holder=$!
  sleep 0.3
  run --separate-stderr "$M2T_BIN" gc
  [ "$status" -eq 0 ]
  [[ $stderr == *'kept exec vendor cache fixture'* ]]
  ! grep -q '^volume rm m2t-exec-vendor-fixture' "$DOCKER_LOG"
  kill "$holder"
  wait "$holder" 2>/dev/null || true
  run --separate-stderr "$M2T_BIN" gc
  [ "$status" -eq 0 ]
  [[ $stderr == *'removed exec vendor cache fixture'* ]]
  grep -q '^volume rm m2t-exec-vendor-fixture' "$DOCKER_LOG"
}
