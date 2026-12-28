"""Time-bounded subprocess fixtures; use only the isolated Bats execution."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import signal
import subprocess
import sys


cli, directory, competitor, logs_py = sys.argv[1:]
directory = Path(directory)
log = directory / "output.log"
assert directory.parent == Path(os.environ["BATS_TEST_TMPDIR"]) / "state/m2t/executions"


@contextmanager
def process(*command):
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, start_new_session=True, bufsize=0)
    try:
        yield child
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=3)


def receive(pipe):
    assert select.select([pipe], [], [], 3)[0], "fixture timed out"
    return os.read(pipe.fileno(), 4096)


def ready(reader):
    assert directory.name.encode() in receive(reader.stderr)


def follow(case, initial, flag, count, expected):
    log.write_bytes(initial)
    newer = directory.parent / competitor
    with process(sys.executable, "-IB", "-c", """
import sys
with open(sys.argv[1], 'ab', buffering=0) as dest:
    for line in sys.stdin.buffer:
        dest.write(line)
        print('written', flush=True)
""", str(log)) as producer, process(cli, "logs", flag, "--tail", count) as reader:
        ready(reader)
        newer.mkdir(mode=0o700)
        (newer / "selection").write_bytes(b"\0".join([
            competitor.encode(), os.getcwdb(), b"1767225600124", b""]))
        (newer / "output.log").write_bytes(b"wrong\n")
        if expected:
            assert receive(reader.stdout) == expected
        producer.stdin.write(b"new\n")
        assert receive(producer.stdout) == b"written\n"
        assert receive(reader.stdout) == b"new\n"
        reader.send_signal(signal.SIGINT)
        status = reader.wait(timeout=3)
        assert status == 130, f"{case}: expected 130, got {status}"
        assert reader.stdout.read() == reader.stderr.read() == b""
        producer.stdin.write(b"after\n")
        assert receive(producer.stdout) == b"written\n"
        producer.stdin.close()
        assert producer.wait(timeout=3) == 0
        assert log.read_bytes() == initial + b"new\nafter\n"
        (newer / "selection").unlink()
        (newer / "output.log").unlink()
        newer.rmdir()


# Interrupt the first directory handoff after forwarding the append.
log.write_bytes(b"")
with process(sys.executable, "-IB", "-c", """
import os, runpy, signal, stat, sys
from pathlib import Path

write, close = os.write, os.close

def interrupt(fd):
    os.close = close
    assert stat.S_ISDIR(os.fstat(fd).st_mode)
    close(fd)
    Path("closed").touch()
    signal.raise_signal(signal.SIGINT)

def forward(fd, data):
    size = write(fd, data)
    if fd == sys.stdout.fileno() and size:
        os.close = interrupt
    return size

os.write = forward
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
""", logs_py, "0", "", directory.name, "-f") as reader:
    ready(reader)
    with log.open("ab") as dest:
        dest.write(b"new\n")
    stdout, stderr = reader.communicate(timeout=3)
    assert stdout == b"new\n"
    assert Path("closed").exists(), "post-write directory close did not fire"
    assert reader.returncode == 130, f"post-write close: expected 130, got {reader.returncode}"
    assert stderr == b""

follow("empty", b"", "-f", "100", b"")
follow("zero-tail", b"old\n", "--follow", "0", b"")
follow("populated", b"old\nlast\n", "-f", "1", b"last\n")

# The stderr identification follows the initial EOF snapshot. Append while
# stdout is full and verify a finite request never consumes the new bytes.
initial = b"x" * (2 * 1024 * 1024)
log.write_bytes(initial)
with process(cli, "logs") as reader:
    ready(reader)
    with log.open("ab") as dest:
        dest.write(b"later\n")
    assert reader.communicate(timeout=4) == (initial, b"")
    assert reader.returncode == 0

for action in ("remove", "replace", "deny", "truncate"):
    log.write_bytes(b"old\n")
    with process(cli, "logs", directory.name, "--follow") as reader:
        ready(reader)
        assert receive(reader.stdout) == b"old\n"
        if action == "remove":
            log.unlink()
        elif action == "replace":
            replacement = directory / "replacement"
            replacement.write_bytes(b"SENTINEL\n")
            replacement.replace(log)
        elif action == "deny":
            log.chmod(0)
        else:
            log.write_bytes(b"")
        assert reader.wait(timeout=3) == 1
        assert reader.stdout.read() == b""
        error = reader.stderr.read()
        assert error.startswith(b"m2t logs: ") and error.count(b"\n") == 1
    if log.exists():
        log.chmod(0o600)
