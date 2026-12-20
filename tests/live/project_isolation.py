#!/usr/bin/env python3
"""Concurrent installed CLI jobs. Use the same environment as project_initialization.py."""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
from project_graphql import initialize
from project_initialization import clean, install, shared, snapshot
import database_provision as db
import environment
import runtime_environment

HOLD = r"""<?php
final class HoldTest extends PHPUnit\Framework\TestCase {
    function testHeldRequest(): void {
        $db = new PDO('mysql:host='.getenv('M2T_DB_HOST').';dbname='.getenv('M2T_DB_NAME'),
                      getenv('M2T_DB_USER'), getenv('M2T_DB_PASSWORD'));
        $db->exec('INSERT INTO setup_module VALUES (2)');
        file_put_contents('/m2t/out/held', 'ready');
        $deadline = time() + 300;
        while (!file_exists('/m2t/out/release') && time() < $deadline) usleep(100000);
        self::assertFileExists('/m2t/out/release');
        self::assertSame(2, (int)$db->query('SELECT COUNT(*) FROM setup_module')->fetchColumn());
        $response = json_decode(file_get_contents(TESTS_BASE_URL.'graphql'), true);
        self::assertSame(getenv('M2T_DB_NAME'), $response['data']['storeConfig']['store_code']);
    }
}
"""


def endpoint(owner, neighbor, control):
    http = owner["name"] + "-http-1"
    assert not shared.docker("port", http)
    runner = owner["name"] + "-runner-1"
    response = shared.docker("exec", runner, "curl", "-fsS", "--max-time", "5", "http://m2t.test:8080/graphql")
    assert json.loads(response)["data"]["storeConfig"]["store_code"] == owner["database"]
    shared.docker("exec", runner, "bash", "-ec", """
        source /m2t/bin/m2t-phase-lib.sh
        [[ $(m2t_phase_sql -e 'SELECT DATABASE()') == "$1" ]]
        for db in "$2" "$3"; do
          if msg=$(m2t_phase_sql -e "USE $db" 2>&1); then exit 1; fi
          [[ $msg == *denied* ]]
        done
    """, "test", owner["database"], neighbor["database"], control["database"])
    return shared.docker("inspect", "-f", "{{.Id}}", http)


def main():
    package, base, state, env, store = install()
    first, second = base / "main", base / "peer"
    initialize(package, base, env, first, "src")
    (first / "src/HoldTest.php").write_text(HOLD)
    git = ["git", "-C", first, "-c", "core.hooksPath=/dev/null"]
    subprocess.run([*git, "add", "src/HoldTest.php"], check=True)
    subprocess.run([*git, "-c", "user.email=test@example.invalid", "-c", "user.name=test",
                    "commit", "-qm", "synchronize concurrent jobs"], check=True)
    subprocess.run([*git, "worktree", "add", "-q", "--detach", second, "HEAD"], check=True)
    owners = [environment.identity(root, "graphql", job, "src")
              for root, job in [(first, "one"), (second, "two")]]
    control = environment.identity(first, "e2e", "one", "src")
    assert len({x["database"] for x in [*owners, control]}) == 3
    assert owners[0]["project_id"] == owners[1]["project_id"]
    before = [snapshot(root) for root in (first, second)]

    def command(owner, *args):
        identity = owner["identity"]
        return [package.cli, "--worktree", identity["worktree"], *args, "--sandbox-id", identity["job"]]

    def launch(owner, name, test):
        args = command(owner, "graphql", "--junit", base / f"{name}.xml", "--timings", base / f"{name}.tsv")
        return subprocess.Popen([*args, test], cwd=base, env=env, start_new_session=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(process, owner, name, expected):
        _, stderr = process.communicate(timeout=200)
        assert process.returncode == expected, (name, process.returncode, stderr[-900:])
        run, = [line.split()[-1] for line in stderr.splitlines() if line.startswith("m2t: run ")]
        directory = state / "runs" / run
        record = json.loads((directory / "run.json").read_text())
        assert record["process"]["sandbox_id"] == owner["identity"]["job"]
        assert record["exit_code"] == expected
        report = base / f"{name}.xml"
        if expected:
            assert record["state"] == "interrupted" and not report.exists()
        else:
            assert record["state"] == "passed" and record["counts"]["tests"] == 1
            assert report.read_bytes() == (directory / "junit.xml").read_bytes()
            assert ET.parse(report).find(".//testcase").get("class") == (
                "HoldTest" if name == "peer" else "EndpointTest")
            assert "phpunit_process" in (base / f"{name}.tsv").read_text()
        return directory

    def down(owner):
        subprocess.run(command(owner, "down", "--scope", "graphql", "--yes"), cwd=base, env=env,
                       check=True, stdout=subprocess.DEVNULL, timeout=180)

    processes = []
    live = owners.copy()
    try:
        for owner, name in zip(owners, ("interrupted", "peer")):
            processes.append(launch(owner, name, "HoldTest.php"))
        deadline = time.monotonic() + 420
        for owner, process in zip(owners, processes):
            runner = owner["name"] + "-runner-1"
            while True:
                # docker cp cannot see the runner's /m2t/out tmpfs. Only exec
                # after admission so the probe cannot disturb idle validation.
                records = (json.loads(p.read_text()) for p in (state / "runs").glob("*/run.json"))
                if any(r["process"]["instance"] == owner["name"] and r["state"] == "running"
                       for r in records) and not subprocess.run(
                        ["docker", "exec", runner, "test", "-s", "/m2t/out/held"], capture_output=True).returncode:
                    break
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("job failed to reach PHPUnit; see private run logs")
                time.sleep(1)
        infra = shared.existing(state)
        admin = db.Admin(infra)
        path = environment.ensure(state, control)
        db.provision(state, control, infra)
        sentinel = db.identifier(control["database"]) + ".sentinel"
        admin.query(f"CREATE TABLE {sentinel} (id INT); INSERT INTO {sentinel} VALUES (42);")
        control_before = snapshot(path)
        a, b = owners
        endpoint(a, b, control)
        peer_http = endpoint(b, a, control)
        # A client attached only to the shared database network must have
        # neither the private alias nor a listening HTTP socket on that NIC.
        network = infra["name"] + "-network"
        addresses = [json.loads(shared.docker("inspect", "-f", "{{json .NetworkSettings.Networks}}",
                                             owner["name"] + "-http-1"))[network]["IPAddress"]
                     for owner in owners]
        assert all(addresses) and len(set(addresses)) == 2
        shared.docker("run", "--rm", "--network", network, env["M2T_RUNNER_IMAGE"],
                      "php", "-r", """
                        if (gethostbyname('m2t.test') !== 'm2t.test') exit(1);
                        foreach (array_slice($argv, 1) as $host)
                          if (@fsockopen($host,8080,$n,$msg,2)) exit(1);
                      """, *addresses)
        os.killpg(processes[0].pid, signal.SIGINT)
        stopped = finish(processes[0], a, "interrupted", 130)
        processes.append(launch(a, "recovery", "EndpointTest.php"))
        recovered = finish(processes[-1], a, "recovery", 0)
        assert "hygiene recovery:" in (recovered / "output.log").read_text()
        assert admin.query("SELECT COUNT(*) FROM " + db.identifier(a["database"]) + ".setup_module") == "1"
        down(a)
        live.remove(a)
        assert endpoint(b, a, control) == peer_http
        shared.docker("exec", b["name"] + "-runner-1", "touch", "/m2t/out/release")
        peer = finish(processes[1], b, "peer", 0)
        assert len({stopped, recovered, peer}) == 3
        down(b)
        live.remove(b)
        assert admin.query(f"SELECT id FROM {sentinel}") == "42" and snapshot(path) == control_before
        assert before == [snapshot(root) for root in (first, second)]
        print("PASS: private DNS, scoped databases, interruption, recovery, reports and E2E control")
    finally:
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
                process.wait(timeout=60)
        for owner in live:
            # An interrupted host can leave HTTP up. Stop only our verified
            # synthetic listener after confirming the runner is idle.
            runtime_environment.assert_quiet(owner)
            http = shared.docker("ps", "-q", "--filter", "label=m2t.environment=" + owner["digest"],
                                 "--filter", "label=com.docker.compose.service=http")
            if http:
                shared.docker("stop", http)
            down(owner)
    clean(state, store)
    package.doCleanups()
    shutil.rmtree(base)


if __name__ == "__main__":
    main()
