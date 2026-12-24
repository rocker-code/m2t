"""Fault injection on one authorized disposable selection, never a normal client.

Run after `up` on a fresh unseeded selection. The caller owns final down
unless it explicitly requests --retire-after-switch on a disposable demo.
"""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/m2t-integration-tests/scripts/lib"))
import database_provision as db
import e2e_inputs
import e2e_runtime as runtime
import environment


def command(*args):
    return ["m2t", "--worktree", str(project), "e2e", *args, "--sandbox-id", job, "--json"]


def result(process, reason=None):
    output, _ = process.communicate(timeout=150)
    reply = json.loads(output)
    assert reply["version"] == 1 and reply["exit_code"] == process.returncode and reply["sandbox_id"] == job
    assert reply["error_code"] == reason, reply
    if reason:
        assert reply["guidance"] and process.returncode and reply["result"] == "error"
        assert reply["base_url"] is None and reply["graphql_url"] is None
    else:
        assert not process.returncode and reply["result"] == "ok"
    print(reply["action"], reply["state"], process.returncode, reason, flush=True)
    return reply


def launch(*args):
    return subprocess.Popen(command(*args), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)


def interrupt(action, *args):
    # Synchronize with a real in-container mutation, not a guessed startup delay.
    since = str(int(time.time()))
    process = launch(action, *args)
    events = subprocess.Popen(["docker", "events", "--since", since,
                              "--filter", "event=exec_start", "--filter", "container=" + ids["runner"],
                              "--format", "{{.Action}}"], stdout=subprocess.PIPE, bufsize=0)
    try:
        while select.select([events.stdout], [], [], 60)[0]:
            event = events.stdout.readline()
            assert event
            if f"m2t-e2e {action} ".encode() in event:
                break
        else:
            raise AssertionError("mutation never reached the selected runner")
        assert result(launch("status"))["state"] == "preparing"
        result(launch("down", "--yes"), "busy")
        process.send_signal(signal.SIGTERM)
        assert result(process, "interrupted")["exit_code"] == 143
    finally:
        events.terminate()
        events.wait(timeout=10)
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=30)
    result(launch("status"), "recovery_required")
    result(launch("seed", "--scenario", "catalog"), "recovery_required")
    assert not runtime.probe(record["port"])
    assert result(launch("reset"))["state"] == "ready"


def timeout(seconds):
    start = time.monotonic()
    result(launch("up", "--adapter", adapter, "--timeout", str(seconds)), "timeout")
    elapsed = time.monotonic() - start
    print("elapsed", round(elapsed, 2), "budget", seconds)
    assert elapsed < seconds + 4


def transient(action):
    runtime.docker("exec", "-w", "/app/src", ids["runner"], "php", "-r", r'''
        require "vendor/autoload.php";
        $redis = new Redis();
        $redis->connect("valkey", 6379);
        $bus = new PhpAmqpLib\Connection\AMQPStreamConnection("amqp",5672,"guest","guest");
        $channel = $bus->channel();
        $file = "var/dirty-e2e";
        if ($argv[1] === "write") {
            if (!file_put_contents($file, "dirty")) exit(1);
            foreach ([0,1,2] as $db) {
                $redis->select($db);
                if (!$redis->set("dirty-e2e", "dirty")) exit(1);
            }
            $channel->queue_declare("dirty-e2e",false,true,false,false);
            $channel->basic_publish(new PhpAmqpLib\Message\AMQPMessage("dirty"),"","dirty-e2e");
        }
        $dirty = $argv[1] !== "clean";
        if (file_exists($file) !== $dirty) exit(2);
        foreach ([0,1,2] as $db) {
            $redis->select($db);
            if (($redis->get("dirty-e2e") === "dirty") !== $dirty) exit(3);
        }
        [, $count] = $channel->queue_declare("dirty-e2e",false,true,false,false);
        if ($count !== (int)$dirty) exit(4);
        if (!$dirty) $channel->queue_delete("dirty-e2e");
        $channel->close();
        $bus->close();
    ''', action)
    print("file, cache, session, queue:", action, flush=True)


def files(*, mutate=False):
    return runtime.docker("exec", ids["runner"], "bash", "-euc", r'''
        cd /app/src
        if [[ $1 == mutate ]]; then
            ref=$(mktemp)
            trap 'rm -f "$ref"' EXIT
            for file in composer.json /m2t/state/schema; do
                [[ -f $file && ! -L $file && -s $file ]]
                before=$(stat -c '%s %y' "$file")
                touch -r "$file" "$ref"
                printf '\0' | dd of="$file" bs=1 count=1 conv=notrunc status=none
                touch -r "$ref" "$file"
                [[ $(stat -c '%s %y' "$file") == "$before" ]]
            done
        fi
        sha256sum composer.json /m2t/state/schema vendor/autoload.php
    ''', "test", "mutate" if mutate else "read").splitlines()


def switch_and_retire():
    """Exercise an unconfigured src and a second committed demo at shop/web."""
    config = project / ".m2t/config.json"
    assert adapter == "demo" and not config.exists() and not config.is_symlink()
    assert e2e_inputs.selection(project) == "src"
    before = (path / "e2e.json").read_bytes()
    url = f'http://127.0.0.1:{record["port"]}/graphql'

    @contextlib.contextmanager
    def switched():
        with config.open("x") as writer:
            json.dump({"version": 1, "magento_root": "shop/web"}, writer)
        try:
            assert e2e_inputs.snapshot(project, adapter)[2] == "shop/web"
            yield
        finally:
            config.unlink()

    transient("write")
    with switched():
        for args in (("status",), ("up", "--adapter", adapter), ("seed", "--scenario", "catalog"), ("reset",)):
            rejected = result(launch(*args), "incompatible")
            assert rejected["exit_code"] == 78
            if args[0] == "up":
                print(json.dumps(rejected), flush=True)
        assert result(launch("down"), "usage")["exit_code"] == 64
        assert (path / "e2e.json").read_bytes() == before
        assert runtime.probe(record["port"])
        transient("retained")
    restored = result(launch("up", "--adapter", adapter))
    assert restored["state"] == "ready" and restored["graphql_url"] == url
    print(json.dumps(restored), flush=True)
    transient("retained")
    with switched():
        preview = result(launch("down", "--dry-run"), "incompatible")
        assert preview["preview"]["database"] and preview["preview"]["containers"] == sorted(ids)
        for _ in range(2):
            assert result(launch("down", "--yes"))["state"] == "stopped"
        assert not runtime.probe(record["port"])


project = Path(sys.argv[1]).resolve(strict=True)
job = sys.argv[2]
if not __debug__ or sys.argv[3:] not in (["--disposable"], ["--disposable", "--retire-after-switch"]):
    raise SystemExit("Use assertions and an explicitly authorized disposable selection.")
state = Path(os.environ["XDG_STATE_HOME"]).resolve() / "m2t"
expected = environment.identity(project, "e2e", job)
path = state / "environments-v2" / expected["name"]
environment.checked_record(path / "ownership.json", expected)
record = json.loads(db.read_private(path / "e2e.json"))
adapter = record["adapter"]
assert adapter in ("demo", "rancho") and record["environment"] == expected["digest"]
assert result(launch("status"))["state"] == "ready"
ids = runtime.ids(record["resources"])
if "--retire-after-switch" in sys.argv[3:]:
    switch_and_retire()
    sys.exit(0)
transient("write")
assert result(launch("up", "--adapter", adapter))["state"] == "ready"
transient("retained")
original = files()
changed = files(mutate=True)
assert len(original) == 3 and [a != b for a, b in zip(original, changed)] == [True, True, False]
assert result(launch("reset"))["state"] == "ready"
assert files() == original
print("same size and mtime: application and state bytes restored, vendor preserved", flush=True)
transient("clean")
with (state / "locks" / (expected["name"] + ".lock")).open("rb") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    timeout(1)

# Delay only this job's serving process. Its mapping and backing stay intact.
def server_signal(sig):
    runtime.docker("exec", ids["http"], "sh", "-ec",
                   'pid=$(pgrep -x php); test "$(echo "$pid" | wc -l)" = 1; kill -' + sig + ' "$pid"')


server_signal("STOP")
try:
    timeout(12)
finally:
    server_signal("CONT")
assert result(launch("status"))["state"] == "ready"
interrupt("seed", "--scenario", "catalog")
interrupt("reset")
baseline = path / "installed.tar"
saved = path / "installed.tar.test"
assert not saved.exists()
baseline.rename(saved)
try:
    baseline.write_bytes(b"corrupt")
    result(launch("reset"), "recovery_required")
    result(launch("up", "--adapter", adapter), "recovery_required")
    result(launch("status"), "recovery_required")
    preview = result(launch("down", "--dry-run"), "recovery_required")
    assert preview["state"] == "failed" and preview["preview"]["database"]
    assert sorted(ids) == preview["preview"]["containers"]
    assert baseline.read_bytes() == b"corrupt"
finally:
    saved.replace(baseline)
assert result(launch("status"))["state"] == "ready"
