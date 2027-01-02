"""Read a single private execution log without entering the execution lifecycle."""
from contextlib import contextmanager
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project


ID = re.compile(r"(run|unit|static|rest|soap|functional|exec)-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}")
BLOCK = 64 * 1024
MAX_METADATA = 2 * 1024 * 1024


def fail(message, status=1):
    print(f"m2t logs: {message}", file=sys.stderr)
    raise SystemExit(status)


def arguments(args):
    identifier = lines = None
    follow = False
    tokens = iter(args)
    for token in tokens:
        if token in ("-f", "--follow") and not follow:
            follow = True
        elif token == "--tail" and lines is None:
            value = next(tokens, "")
            if not re.fullmatch("[0-9]+", value):
                fail("--tail needs a nonnegative integer", 64)
            # A file cannot contain more lines than its size in bytes.
            digits = value.lstrip("0")
            lines = sys.maxsize if len(digits) > 19 else int(digits or "0")
        elif identifier is None and ID.fullmatch(token):
            identifier = token
        else:
            fail("expected [<id>] [--tail N] [-f|--follow]", 64)
    return identifier, 100 if lines is None else lines, follow


def worktree(state, start):
    try:
        root, configured = project.locate(start)
        if configured or project.metadata(root / ".git"):
            return root
        # Outside Git, match exec's standalone Composer layouts.
        for path in (root, *root.parents):
            if (path / "src/composer.json").is_file():
                break
            if (path / "composer.json").is_file():
                if path.name == "src":
                    path = path.parent
                break
        else:
            return root
    except (project.Problem, OSError, RuntimeError):
        fail("invalid worktree directory", 65)
    # A custom project may lack a root manifest or have lost its config.
    # Its published root takes precedence over an enclosing Composer tree.
    if path != root and any(owner == root for _, owner, _ in entries(state)):
        return root
    return path


@contextmanager
def directory(state, store, identifier=None, *, sealed_state=False):
    """Walk from / without resolving links, including in the XDG prefix."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        path = state / "m2t" / store
        if identifier:
            path /= identifier
        for depth, component in enumerate(path.parts[1:], 1):
            # Legacy init can create m2t with the caller's group umask. It
            # remains inaccessible to that group inside an owner-only XDG root.
            private_parent = False
            if sealed_state and depth == len(state.parts):
                parent = os.fstat(fd)
                private_parent = parent.st_uid == os.getuid() and not parent.st_mode & 0o077
            previous, fd = fd, os.open(component, flags, dir_fd=fd)
            os.close(previous)
            if depth >= len(state.parts):
                info = os.fstat(fd)
                forbidden = 0o077 if component == identifier else 0o022
                if private_parent:
                    forbidden = 0o002
                if info.st_uid != os.getuid() or info.st_mode & forbidden or not info.st_mode & 0o100:
                    fail("unsafe storage directory")
        yield fd
    finally:
        os.close(fd)


def open_private(parent, name):
    fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or not info.st_mode & 0o400):
        os.close(fd)
        raise ValueError("unsafe or unreadable private file")
    return os.fdopen(fd, "rb")


def private_file(parent, name):
    try:
        return open_private(parent, name)
    except ValueError as error:
        fail(str(error))


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def run_start(data, identifier):
    record = json.loads(data, object_pairs_hook=unique_object)
    version = record["schema_version"]
    if (record["schema"] != "m2t.run" or type(version) is not int or version != 1
            or record["run_id"] != identifier):
        raise ValueError
    kind = {"integration": "test", "graphql": "graphql"}[record["kind"]]
    created = record["times"]["created_at"]
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", created):
        raise ValueError
    elapsed = datetime.strptime(created, "%Y-%m-%dT%H:%M:%S.%fZ") - datetime(1970, 1, 1)
    return kind, record["code"]["worktree"], elapsed // timedelta(milliseconds=1)


def association(parent, identifier):
    kind = identifier.split("-", 1)[0]
    try:
        with private_file(parent, "run.json" if kind == "run" else "selection") as source:
            data = source.read(MAX_METADATA + 1)
    except FileNotFoundError:
        if kind == "run":
            raise
        return kind, None, None  # Historical execution or project-free preflight.
    if len(data) > MAX_METADATA:
        fail("oversized execution metadata")
    try:
        if kind == "run":
            kind, root, started = run_start(data, identifier)
            if root is None:
                return kind, None, started
        else:
            saved_id, raw_root, clock, end = data.split(b"\0")
            if saved_id != identifier.encode() or end or (clock and not re.fullmatch(rb"[1-9][0-9]{3,14}", clock)):
                raise ValueError
            root = os.fsdecode(raw_root)
            started = int(clock) if clock else None
        path = Path(root)
        if "\0" in root or path.anchor != "/" or str(path) != root or ".." in path.parts:
            raise ValueError
        return kind, path, started
    except (ValueError, KeyError, TypeError, RecursionError):
        fail("invalid execution metadata")


def store_for(identifier):
    return "runs" if identifier.startswith("run-") else "executions"


def store_entries(state, store):
    try:
        with directory(state, store) as parent:
            names = os.listdir(parent)
    except FileNotFoundError:
        return
    for name in names:
        if not ID.fullmatch(name) or store_for(name) != store:
            continue
        try:
            with directory(state, store, name) as parent:
                _, owner, started = association(parent, name)
        except FileNotFoundError:
            continue  # Directory removed or first publication still pending.
        yield name, owner, started


def entries(state):
    yield from store_entries(state, "executions")
    yield from store_entries(state, "runs")


def latest(state, root):
    winner = None
    for name, owner, started in entries(state):
        if owner == root and started is not None and (winner is None or (started, name) > winner):
            winner = started, name
    if winner is None:
        fail("no execution found for this worktree")
    return winner


def tail_offset(fd, end, lines):
    if not lines or not end:
        return end
    # A terminal newline ends the last line, without starting another one.
    pos = end - 1 if os.pread(fd, 1, end - 1) == b"\n" else end
    while pos:
        size = min(BLOCK, pos)
        pos -= size
        data = os.pread(fd, size, pos)
        if len(data) != size:
            fail("log truncated while reading")
        count = data.count(b"\n")
        if count >= lines:
            return pos + len(data.rsplit(b"\n", lines)[0]) + 1
        lines -= count
    return 0


def stream(log, state, identifier, end, lines, follow):
    fd = log.fileno()
    pos = tail_offset(fd, end, lines)
    while True:
        if pos < end:
            chunk = os.pread(fd, min(BLOCK, end - pos), pos)
            if not chunk:
                fail("log truncated while reading")
            pos += os.write(sys.stdout.fileno(), chunk)
        elif not follow:
            return
        else:
            time.sleep(0.1)
        if follow:
            # Validate the name even at EOF. Only the pinned descriptor supplies bytes.
            with directory(state, store_for(identifier), identifier) as parent:
                with private_file(parent, "output.log") as current:
                    info = os.fstat(current.fileno())
                    if not os.path.samestat(info, os.fstat(fd)) or info.st_size < end:
                        fail("log replaced or truncated")
                    end = info.st_size


def display(path):
    text = str(path)
    return text if text.isprintable() else repr(text)


def main(explicit, start, *args):
    identifier, lines, follow = arguments(args)
    if follow:
        # This dedicated reader writes unbuffered bytes. Exit before descriptor
        # cleanup can mask Ctrl+C with an access error.
        signal.signal(signal.SIGINT, lambda signum, frame: os._exit(130))
    automatic = identifier is None
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    if not state.is_absolute() or ".." in state.parts:
        fail("invalid state directory")
    root = None
    if explicit == "1" or automatic:
        root = worktree(state, start if explicit == "1" else ".")
    selected_start = None
    if automatic:
        selected_start, identifier = latest(state, root)
    store = store_for(identifier)
    try:
        with directory(state, store, identifier) as parent:
            kind, owner, started = association(parent, identifier)
            if automatic and (owner != root or started != selected_start):
                fail("selection changed")
            if owner and root and owner != root:
                fail("execution belongs to a different worktree")
            log = private_file(parent, "output.log")
    except FileNotFoundError as error:
        if automatic or error.filename in ("output.log", "run.json"):
            fail("execution metadata or log missing")
        fail("execution not found", 64)
    with log:
        end = os.fstat(log.fileno()).st_size
        path = state / "m2t" / store / identifier / "output.log"
        detail = f" | worktree {display(root)}" if automatic else ""
        print(f"m2t logs: {identifier} | {kind} | {display(path)}{detail}", file=sys.stderr, flush=True)
        stream(log, state, identifier, end, lines, follow)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except KeyboardInterrupt:
        sys.exit(130)
    except OSError:
        fail("cannot access private execution log")
