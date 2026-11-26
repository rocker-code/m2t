#!/usr/bin/env python3
"""Only private disposable projects/resources; no consumer or installed state."""

import json
import hashlib
import os
from pathlib import Path
import pty
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "skills/m2t-integration-tests/scripts/lib"))
from database_provision import read_private
import shared_database as shared


def main():
    image = shared.resolve_image(os.environ.get("M2T_TEST_RUNNER_IMAGE", "m2t-runner:issue45-runtime"))
    base = Path(tempfile.mkdtemp(prefix="m2t-php-runtime-test-", dir="/tmp/opencode"))
    root = base / "project"
    root.mkdir()
    (root / "composer.json").write_text("{}")
    (root / "current.txt").write_text("first")
    (root / ".env").write_text("excluded fixture runtime secret")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    scratch = base / "scratch"
    scratch.mkdir()
    env = dict(os.environ, XDG_STATE_HOME=str(base / "state"), HOME=str(base / "home"),
               TMPDIR=str(scratch), M2T_RUNNER_IMAGE=image)
    command = [str(ROOT / "bin/m2t"), "--worktree", str(root), "exec", "--"]
    records = base / "state/m2t/environments-v2"
    failed = True
    def host_tree():
        return {
            p.relative_to(root).as_posix(): (
                p.stat().st_mode, p.stat().st_uid, p.stat().st_gid,
                hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,
            )
            for p in root.rglob("*")
        }

    def execute(php, status=0, stdin=""):
        result = subprocess.run([*command, "php", "-r", php], input=stdin,
                                capture_output=True, text=True, env=env)
        if result.returncode != status:
            print(result.stderr, file=sys.stderr)
            for path in (base / "state/m2t/executions").glob("*/output.log"):
                print(path.read_text(), file=sys.stderr)
            raise AssertionError(f"exec expected {status}, got {result.returncode}")
        return result

    def runtime():
        paths = list(records.glob("*/php-runtimes/*.json"))
        paths = [p for p in paths if not p.name.endswith(".invocation.json")]
        assert len(paths) == 1
        return json.loads(read_private(paths[0]))

    try:
        before = host_tree()
        execute("""
if (file_get_contents('current.txt') !== 'first' || file_exists('.env')
    || file_exists('.git') || is_dir('/source') || is_dir('/src')
    || getenv('COMPOSER_AUTH') !== false || getenv('GIT_DIR') !== false) exit(11);
file_put_contents('current.txt', 'unapproved tool edit');
file_put_contents('tool-leftover', 'must disappear');
file_put_contents('/home/exec/authority-leftover', 'must disappear');
""")
        record = runtime()
        original = record["container_id"]
        assert (root / "current.txt").read_text() == "first"
        assert host_tree() == before, "default tool changed host bytes/permissions/Git"
        assert not (root / "tool-leftover").exists()
        assert shared.docker("inspect", "--format", "{{.State.Running}}", original) == "true"
        (root / "current.txt").write_text("uncommitted-second")
        before = host_tree()
        execute("""
if (file_get_contents('current.txt') !== 'uncommitted-second'
    || file_exists('tool-leftover') || file_exists('/home/exec/authority-leftover')) exit(12);
if (stream_get_contents(STDIN) !== "literal stdin\\n") exit(13);
""", stdin="literal stdin\n")
        assert host_tree() == before
        assert runtime()["container_id"] == original
        execute("exit(17);", status=17)
        assert shared.docker("inspect", "--format", "{{.State.Running}}", original) == "true"

        # Explicit authority remains in the disposable helper, never in the
        # persistent generation. Only this synthetic fixture's index is touched.
        alternate = root / ".git/fixture-index"
        authority_env = dict(env, GIT_INDEX_FILE=str(alternate))
        result = subprocess.run(
            [str(ROOT / "bin/m2t"), "--worktree", str(root), "exec", "--write", "--git", "--",
             "sh", "-c", "printf authorized > current.txt; git add current.txt"],
            env=authority_env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        assert (root / "current.txt").read_text() == "authorized"
        assert alternate.is_file() and not (root / ".git/index").exists()
        execute("""
if (getenv('GIT_DIR') !== false || file_exists('.git')
    || file_get_contents('current.txt') !== 'authorized') exit(15);
""")
        assert runtime()["container_id"] == original
        inspected = json.loads(shared.docker("inspect", original))[0]
        assert all(mount["Type"] != "bind" for mount in inspected["Mounts"])
        master, slave = pty.openpty()
        try:
            tty_process = subprocess.Popen(
                [*command, "php", "-r", "exit(stream_isatty(STDIN) ? 0 : 21);"],
                stdin=slave, stdout=slave, stderr=slave, env=env,
            )
            os.close(slave)
            slave = None
            assert tty_process.wait(timeout=30) == 0
        finally:
            if slave is not None:
                os.close(slave)
            os.close(master)
        assert runtime()["container_id"] == original
        coverage = subprocess.run(
            [str(ROOT / "bin/m2t"), "--worktree", str(root), "exec",
             "--require-coverage-driver", "--", "php", "-r", "exit(0);"],
            capture_output=True, text=True, env=env,
        )
        assert coverage.returncode == 78  # Stock candidate has no Xdebug/PCOV.

        # Catchable interruption stops only processes of this invocation.
        process = subprocess.Popen(
            [*command, "php", "-r", 'file_put_contents("started", "yes"); sleep(90);'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        )
        try:
            invocation_paths = []
            for _ in range(200):
                invocation_paths = list(records.glob("*/php-runtimes/*.invocation.json"))
                if invocation_paths:
                    token = json.loads(read_private(invocation_paths[0]))["token"]
                    if subprocess.run(["docker", "exec", original, "test", "-f", "/project/started"],
                                      capture_output=True).returncode == 0:
                        break
                time.sleep(0.05)
            else:
                raise AssertionError("fixture invocation did not start")
            process.send_signal(signal.SIGTERM)
            _, stderr = process.communicate(timeout=30)
            assert process.returncode == 130, stderr.decode()
            assert shared.docker("inspect", "--format", "{{.State.Running}}", original) == "true"
            execute('if (file_exists("started")) exit(14);')
            assert runtime()["container_id"] == original
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=10)

        # Abrupt loss frees host descriptors, not necessarily Docker exec
        # processes. Only the fixture's new host session is killed here.
        process = subprocess.Popen(
            [*command, "php", "-r", 'file_put_contents("crash-started", "yes"); sleep(90);'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True,
        )
        try:
            for _ in range(200):
                if subprocess.run(["docker", "exec", original, "test", "-f", "/project/crash-started"],
                                  capture_output=True).returncode == 0:
                    break
                time.sleep(0.05)
            else:
                raise AssertionError("abrupt-loss fixture did not start")
            assert os.getpgid(process.pid) == process.pid
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate(timeout=10)
            execute('if (file_exists("crash-started")) exit(16);')
            assert runtime()["container_id"] == original
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate(timeout=10)

        # An unattributed process is not silently killed or permission to clear
        # the workspace. The fixture itself later removes its exact container.
        shared.docker("exec", "-d", "-u", f"{os.getuid()}:{os.getgid()}",
                      original, "sleep", "60")
        execute("exit(0);", status=73)
        assert shared.docker("inspect", "--format", "{{.State.Running}}", original) == "true"
        print(json.dumps({"result": "PASS", "image": image, "container": original, "checks": [
            "first-warm-same-runtime", "current-uncommitted-source", "scratch-cleanup",
            "no-source-git-secret-mounts", "stdin", "native-failure-status",
            "explicit-write-git-alternate-index-helper", "authority-not-persistent",
            "interactive-TTY-helper", "coverage-preflight-not-bypassed",
            "TERM-attributed-process-only", "SIGKILL-attributed-orphan-reconciliation",
            "unknown-detached-process-blocks-reuse",
        ]}, sort_keys=True))
        failed = False
    finally:
        # Only full private intents plus matching ownership tokens authorize
        # fixture deletion; no broad label sweep, daemon prune or host mutation.
        for path in records.glob("*/php-runtimes/*.json"):
            if path.name.endswith(".invocation.json"):
                continue
            value = json.loads(read_private(path))
            container = value["container_id"] or value["name"]
            if container:
                actual = json.loads(shared.docker("inspect", container))[0]
                assert actual["Config"]["Labels"]["m2t.ownership"] == value["token"]
                shared.docker("rm", "-f", container)
            volume = json.loads(shared.docker("volume", "inspect", value["volume"]))[0]
            assert volume["Labels"]["m2t.ownership"] == value["token"]
            shared.docker("volume", "rm", value["volume"])
        print(("FAILED fixture retained at " if failed else "Fixture evidence retained at ") + str(base),
              file=sys.stderr)


if __name__ == "__main__":
    main()
