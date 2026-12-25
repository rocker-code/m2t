#!/usr/bin/env python3
"""Live selective GC journeys. Integration uses an already initialized, exclusive fixture."""
import argparse
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "bin/m2t"
SCENARIO = "dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php"


def run(*args, env=None, code=0, timeout=90):
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode != code:
        # Print only public summaries, never Docker metadata, commands or private output.
        summary = re.findall(r"^M2T: .*", result.stderr, re.M)
        if "selected" in args:
            summary.append(result.stdout[:800])
        raise AssertionError((Path(args[0]).name, result.returncode, code, summary))
    return result


def docker(*args):
    return run("docker", *args).stdout.strip()


def inspect(cid):
    value, = json.loads(docker("container", "inspect", cid))
    assert value["Id"] == cid
    return value


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected(project, ids, *, preview=False, code=0, env=None, callback=None):
    args = []
    for item in ids:
        args.extend(["--remove-exec" if item.startswith("exec-") else "--stop-search", item])
    result = run(CLI, "--worktree", project, "gc", "selected", *args,
                 "--dry-run" if preview else "--yes", "--json", code=code, env=env)
    value = json.loads(result.stdout)
    print(result.returncode, value, flush=True)
    assert value["mode"] == ("preview" if preview else "apply")
    assert [row["id"] for row in value["results"]] == list(ids)
    assert all(set(row) == {"id", "action", "status", "reason"} for row in value["results"])
    if callback:
        callback((result.returncode, value["results"]))
    return value["results"]


def test(project, report, state):
    result = run(CLI, "--worktree", project, "test", "--junit", report, SCENARIO, timeout=600)
    identifier, = re.findall(r"M2T: passed \| run (run-\S+) \|", result.stderr)
    print("passed", identifier, flush=True)
    directory = state / "runs" / identifier
    record = json.loads((directory / "run.json").read_bytes())
    cases = list(ET.parse(report).iter("testcase"))
    assert sorted(case.get("name") for case in cases) == [
        "testApplicationConfigurationIsAvailable", "testDatabaseIsInstalled"]
    assert all(not list(case) for case in cases)
    assert all(record["counts"][k] == 0 for k in ("errors", "failures", "skipped"))
    assert record["counts"]["tests"] == 2
    log = (directory / "output.log").read_bytes()
    assert b"integration installation reused:" in log and b"integration installation pending:" not in log
    run(CLI, "--worktree", project, "runs", "verify", identifier)
    return record


def search_state(search, *, stopped=False):
    cid = search["container_id"]
    current = inspect(cid)
    state = current["State"]
    name, = current["NetworkSettings"]["Networks"]
    network, = json.loads(docker("network", "inspect", name))
    assert network["Id"] == search["network_id"]
    mount, = current["Mounts"]
    volume, = json.loads(docker("volume", "inspect", mount["Name"]))
    assert hashlib.sha256(json.dumps(volume, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == search["backing_identity"]
    if stopped:
        assert state["Status"] == "exited" and not state["Running"] and state["Pid"] == 0
    else:
        assert state["Running"] and state["Pid"] > 0 and state["Health"]["Status"] == "healthy"
        assert current["NetworkSettings"]["Networks"][name]["NetworkID"] == network["Id"]
        cluster = json.loads(docker("exec", cid, "curl", "-fsS", "http://localhost:9200/"))["cluster_uuid"]
        assert cluster and cluster != "_na_"
        return state["StartedAt"], cluster
    return state["StartedAt"]


def installation(project, state, record):
    owner = state / "environments-v2" / record["process"]["instance"]
    operation = json.loads((owner / "database-operation.json").read_bytes())
    runner = inspect(operation["runtime"])
    source, = [m for m in runner["Mounts"] if m["Destination"] == "/src"]
    assert source["Source"] == str(project) and not source["RW"]
    vendor, = [m for m in runner["Mounts"] if m["Destination"] == "/app/src/vendor"]
    key = record["environment"]["vendor_key"]
    assert key and key in vendor["Name"] and not vendor["RW"]
    namespace = json.loads((owner / "database.json").read_bytes())["infrastructure"]
    db = docker("ps", "--no-trunc", "-q", "--filter", "label=m2t.infrastructure=" + namespace)
    database = inspect(db)
    storage, = [m for m in database["Mounts"] if m["Destination"] == "/var/lib/mysql"]
    sql = "SELECT module, schema_version, data_version FROM setup_module ORDER BY module"
    rows = run(CLI, "--worktree", project, "db:sql", sql).stdout
    assert list(ET.fromstring(rows).iter("row"))
    return (sha(owner / "database.json"), db, database["State"]["StartedAt"], storage,
            hashlib.sha256(rows.encode()).hexdigest(), runner["Id"], vendor, key)


def integration(project):
    state = Path(os.environ["XDG_STATE_HOME"]) / "m2t"
    assert (project / "src" / SCENARIO).read_bytes() == (ROOT / "tests/benchmark/EnvironmentTest.php").read_bytes()
    config = ET.parse(project / "src/dev/tests/integration/phpunit.xml.dist")
    assert [c.get("value") for c in config.iter("const") if c.get("name") == "TESTS_CLEANUP"] == ["disabled"]
    reports = Path(tempfile.mkdtemp(prefix="selected-reports-"))
    report = reports / "first.xml"
    first = test(project, report, state)
    rid = first["run_id"]
    log = state / "runs" / rid / "output.log"
    checksums = sha(log), sha(report)
    search = first["environment"]["search"]
    before = installation(project, state, first)
    started, cluster = search_state(search)
    assert selected(project, [rid], preview=True)[0]["status"] == "would_stop"
    assert search_state(search) == (started, cluster)
    assert selected(project, [rid])[0]["status"] == "stopped"
    assert search_state(search, stopped=True) == started
    assert selected(project, [rid])[0]["status"] == "already_stopped"
    assert search_state(search, stopped=True) == started
    second = test(project, reports / "second.xml", state)
    assert second["run_id"] != rid and second["environment"]["search"] == search
    restarted, after_cluster = search_state(search)
    assert started != restarted and cluster == after_cluster
    assert before == installation(project, state, second)
    assert checksums == (sha(log), sha(report))
    for identifier in (rid, second["run_id"]):
        run(CLI, "--worktree", project, "runs", "verify", identifier)
    stale, = selected(project, [rid], code=78)
    assert stale["status"] == "preserved" and stale["reason"] == "superseded"
    assert search_state(search) == (restarted, cluster)
    print("T3/T2: two tests twice, no skips; same cluster, backing, installed data and vendor;",
          "starts", started, restarted, "first log/report", *checksums)


# Only the labeled one-shot tool is faulted. Preparation, receipts and all
# inspections go through the real public producer and real Docker daemon.
WRAPPER = r"""#!/usr/bin/env bash
set -eu
if [[ $1 == run && " $* " == *" m2t.kind=exec-tool "* ]]; then
  if [[ ${FAULT:-} == launch ]]; then
    "$REAL_DOCKER" create "${@:2}" >"$TRACE/cid"
    exit 125
  fi
  if [[ ${FAULT:-} == hold ]]; then
    echo held >"$TRACE/held"
    timeout 60 cat "$TRACE/release" >/dev/null
  fi
fi
if [[ ${FAULT:-} == launch && $1 == rm && $2 == -f && $3 == "$(cat "$TRACE/cid")" ]]; then
  echo "$3" >"$TRACE/refused"
  exit 1
fi
if [[ ${FAULT:-} == removal && $1 == rm && $2 == "$FAIL_ID" ]]; then
  echo "$2" >>"$TRACE/failed"
  exit 1
fi
if [[ ${FAULT:-} == inspection && $1 == ps ]]; then exit 1; fi
exec "$REAL_DOCKER" "$@"
"""


def fault(kind, **extra):
    return dict(os.environ, PATH=os.environ["TRACE"] + ":" + os.environ["PATH"], FAULT=kind, **extra)


def execute(project, *, residue=False):
    result = run(CLI, "--worktree", project, "exec", "--write", "--", "php", "-r", "exit(0);",
                 code=125 if residue else 0, env=fault("launch") if residue else None)
    identifier, = re.findall(r"M2T: (?:passed|failed) \| execution (exec-\S+) \|", result.stderr)
    directory = Path(os.environ["XDG_STATE_HOME"]) / "m2t/executions" / identifier
    cid = (directory / "helper.cid").read_text().strip()
    assert re.fullmatch("[a-f0-9]{64}", cid)
    if residue:
        assert "exit 125" in result.stderr
        trace = Path(os.environ["TRACE"])
        assert (trace / "cid").read_text().strip() == (trace / "refused").read_text().strip() == cid
        assert inspect(cid)["State"]["Status"] == "created"
        print("real launch residue", identifier, cid, flush=True)
    return identifier, cid


def exists(cid):
    return docker("ps", "-aq", "--no-trunc", "--filter", "id=" + cid) == cid


def helpers(project, ids, cids):
    first, other = cids
    normal, gone = execute(project)
    assert not exists(gone) and selected(project, [normal])[0]["status"] == "absent"
    state = Path(os.environ["XDG_STATE_HOME"]) / "m2t"
    generation, = state.glob("environments-v2/*/php-runtimes/*.json")
    runner = json.loads(generation.read_bytes())["container_id"]
    started = inspect(runner)["State"]["StartedAt"]
    retained = {p: sha(p) for p in (state / "executions" / ids[0]).iterdir()}
    volume, = [m["Name"] for m in inspect(first)["Mounts"] if m["Type"] == "volume"]
    backing = docker("volume", "inspect", volume)

    def snapshot():
        return {p: (p.stat().st_mtime_ns, sha(p) if p.is_file() else None) for p in state.rglob("*")}

    before = snapshot()
    assert selected(project, ids[:1], preview=True)[0]["status"] == "would_remove"
    assert before == snapshot() and all(inspect(cid)["State"]["Status"] == "created" for cid in cids)
    trace = Path(os.environ["TRACE"])
    for name in ("held", "release"):
        os.mkfifo(trace / name)
    with subprocess.Popen([CLI, "--worktree", project, "exec", "--write", "--", "php", "-r", "exit(0);"],
                          env=fault("hold"), stderr=subprocess.PIPE, text=True) as active:
        assert run("timeout", "60", "cat", trace / "held").stdout.strip() == "held"
        try:
            assert selected(project, ids[:1], code=73)[0]["reason"] == "busy"
            assert exists(first)
        finally:
            run("timeout", "10", "bash", "-c", 'echo go >"$1"', "_", trace / "release")
            active.communicate(timeout=90)
        assert active.returncode == 0
    assert selected(project, ids[:1], code=78, env=fault("inspection"))[0]["reason"] == "inspection_failed"
    assert selected(project, ids[:1])[0]["status"] == "removed"
    assert not exists(first) and selected(project, ids[:1])[0]["status"] == "absent"
    assert docker("volume", "inspect", volume) == backing
    assert all(sha(p) == value for p, value in retained.items())
    assert inspect(runner)["State"]["StartedAt"] == started and inspect(runner)["State"]["Running"]
    name = inspect(other)["Name"].lstrip("/")
    assert selected(project, ids[1:])[0]["status"] == "removed"
    replacement = docker("create", "--name", name, "--network", "none", os.environ["M2T_RUNNER_IMAGE"], "true")
    try:
        assert replacement != other and selected(project, ids[1:], code=78)[0]["reason"] == "conflict"
        assert inspect(replacement)["State"]["Status"] == "created"
    finally:
        docker("rm", replacement)
    print("T1/T2: private receipts, no preview writes, busy, replacement, inspection, removal and repeat OK")


def worker(channel, project, ids, failed):
    preview = selected(project, ids, preview=True)
    allowed = [row["id"] for row in preview if row["status"] == "would_remove"]
    channel.send("held")
    assert channel.poll(30) and channel.recv() == "continue"
    selected(project, allowed, code=78, env=fault("removal", FAIL_ID=failed), callback=channel.send)


def handoff(project, ids, cids):
    def dispatch(confirmed, targets):
        if not confirmed or not targets:
            return None
        receiver, sender = multiprocessing.Pipe()
        process = multiprocessing.Process(target=worker, args=(sender, project, targets, cids[1]))
        process.start()
        return process, receiver

    assert dispatch(False, ids) is None and dispatch(True, []) is None
    delivery = {"result": "confirmed"}
    process, channel = dispatch(delivery["result"] == "confirmed", ids)
    try:
        assert channel.poll(90) and channel.recv() == "held"
        assert process.is_alive() and all(exists(cid) for cid in cids)
        print("next task started before closeout completion", flush=True)
        channel.send("continue")
        assert channel.poll(90)
        code, results = channel.recv()
        process.join(10)
        assert process.exitcode == 0 and code == 78 and delivery == {"result": "confirmed"}
        assert [row["status"] for row in results] == ["removed", "failed"]
        outstanding = [row["id"] for row in results if row["status"] == "failed"]
        assert outstanding == ids[1:] and not exists(cids[0]) and exists(cids[1])
        assert (Path(os.environ["TRACE"]) / "failed").read_text().splitlines() == cids[1:]
        print("T4 callback", code, "outstanding", outstanding)
        assert [row["status"] for row in selected(project, ids)] == ["absent", "removed"]
        assert not any(exists(cid) for cid in cids)
    finally:
        if process.is_alive():
            process.terminate()
            process.join(10)


def disposable(journey):
    base = Path(tempfile.mkdtemp(prefix="m2t-selected-")).resolve()
    project = base / "project"
    project.mkdir()
    (project / "composer.json").write_text('{"name":"fixture/selected","require":{}}')
    (base / "home").mkdir()
    (base / "docker").write_text(WRAPPER)
    (base / "docker").chmod(0o700)
    os.environ.update(HOME=str(base / "home"), XDG_STATE_HOME=str(base / "state"),
                      TRACE=str(base), REAL_DOCKER=shutil.which("docker"),
                      M2T_RUNNER_IMAGE=os.environ.get("M2T_RUNNER_IMAGE", "m2t-runner:dev"))
    try:
        items = [execute(project, residue=True) for _ in range(2)]
        journey(project, [i for i, _ in items], [cid for _, cid in items])
        # Retire only the test's own private tool generation and released scratch.
        run(CLI, "--worktree", project, "down", "--yes")
        state = base / "state/m2t"
        namespace = hashlib.sha256(os.fsencode(state)).hexdigest()[:32]
        for receipt in (state / "exec-receipts").iterdir():
            header, *entries = receipt.read_text().splitlines()
            assert header == receipt.name + "\t" + namespace
            for entry in entries:
                role, volume, _ = entry.split("\t")
                data, = json.loads(docker("volume", "inspect", volume))
                expected = {"m2t.kind": "exec", "m2t.namespace": namespace,
                            "m2t.invocation": receipt.name, "m2t.role": role}
                assert all(data["Labels"][k] == v for k, v in expected.items())
                assert not docker("ps", "-aq", "--filter", "volume=" + volume)
                docker("volume", "rm", volume)
    except BaseException:
        print("private test resources retained for diagnosis:", base, flush=True)
        raise
    shutil.rmtree(base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("journey", choices=("helpers", "integration", "handoff"))
    parser.add_argument("--worktree", type=Path)
    args = parser.parse_args()
    if args.journey == "integration":
        if not args.worktree:
            parser.error("integration needs an exclusive, initialized --worktree")
        integration(args.worktree.resolve(strict=True))
    else:
        disposable(helpers if args.journey == "helpers" else handoff)
