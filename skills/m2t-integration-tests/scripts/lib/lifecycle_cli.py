"""Lifecycle CLI boundary; no stored plan is execution authority by itself."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import database_provision as db
import environment
import environment_lifecycle as lifecycle


@contextmanager
def preview_locks(state, worktree, scope, job):
    """Read-only open/locking: preview never creates state or lock files."""
    catalog = environment.list_owned(state, worktree)
    names = [value["name"] for value in catalog["records"] if
             scope is None or (value["identity"]["scope"] == scope and value["identity"]["job"] == job)]
    paths = [state / "locks" / ("v2-admission-" + catalog["selected"]["worktree_id"] + ".lock")]
    paths += [state / "locks" / (name + ".lock") for name in sorted(names)]
    with existing_locks(paths, required=bool(names)):
        yield


@contextmanager
def existing_locks(paths, *, required=True, shared_first=False, inherited=None):
    fds = []
    try:
        for index, path in enumerate(paths):
            if not path.exists() and not path.is_symlink():
                if required:
                    raise BlockingIOError("environment lock provenance missing")
                continue
            fd = (os.dup(inherited[index]) if inherited is not None
                  else os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK))
            fds.append(fd)
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o002
                    or not os.path.samestat(info, path.lstat())):
                raise ValueError("lifecycle lock ownership mismatch")
            mode = fcntl.LOCK_SH if shared_first and index == 0 else fcntl.LOCK_EX
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
        yield fds
    finally:
        for fd in reversed(fds):
            os.close(fd)


def dispose_api(args, suite="rest"):
    if (args.scope != "graphql" or not re.fullmatch(suite + r"-[a-f0-9]{32}", args.job)
            or not re.fullmatch(suite + r"-\d{8}T\d{6}Z-[a-f0-9]{8}", args.execution or "")
            or args.plan_file or args.preview):
        raise ValueError("invalid API execution")
    directory = args.state / "executions" / args.execution
    environment.check_private_directory(directory)
    binding = json.loads(db.read_private(directory / f"{suite}-owner.json"))
    owner = binding["environment"]
    runtime = binding["runtime"]
    selected = environment.selection(args.worktree)
    identity = owner["identity"]
    expected = environment.record_for(identity)
    path = args.state / "environments-v2" / expected["name"]
    if (owner != {**expected, "path": str(path)} or identity["scope"] != "graphql"
            or identity["job"] != args.job or selected["worktree_id"] != expected["worktree_id"]
            or identity["generation"] != environment.digest(runtime)
            or db.read_private(directory / "job").strip() != args.job):
        raise ValueError("API execution ownership conflict")
    locks = args.state / "locks"
    paths = [locks / ("v2-admission-" + selected["worktree_id"] + ".lock"),
             locks / (expected["name"] + ".lock")]
    with existing_locks(paths, shared_first=True, inherited=args.lock_fds):
        captured = ()
        if suite == "functional":
            from image_catalog import BROWSER, BROWSER_CONFIG
            browser = runtime["images"]["browser"]
            if (binding.get("execution") != args.execution or binding.get("channels") != expected["name"] + "_channels"
                    or browser["ref"] != BROWSER or browser["id"] not in (BROWSER_CONFIG, BROWSER.split("@")[1])):
                raise ValueError("browser identity mismatch")
            if (directory / "resources.json").exists():
                captured = json.loads(db.read_private(directory / "resources.json"))
        lifecycle.dispose_api(args.state, selected, owner, runtime["images"], captured)
        with (directory / "disposed").open("x") as stream:
            stream.write(args.job + "\n")


def display(snapshot):
    print("worktree " + json.dumps(snapshot["selected"]["identity"]["worktree"]))
    for entry in snapshot["records"]:
        identity = entry["environment"]["identity"]
        print("environment " + entry["environment"]["name"] + " scope=" + identity["scope"]
              + (" job=" + identity["job"] if identity["job"] else ""))
        if entry["database"] is not None:
            print("  database " + entry["database"]["name"] + " account=" + entry["database"]["account"]
                  + " (server ownership revalidation required before deletion)")
    for entry in snapshot["legacy"]:
        print("legacy " + entry["project"] + " scope=" + entry["scope"])
    for item in snapshot["resources"]:
        print("  " + item["kind"] + " " + item["name"])
    print("keep: shared MariaDB/service/volume/network, dependency/download caches, run evidence and Git worktree")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("plan", "remove", "dispose-rest", "dispose-soap", "dispose-functional"))
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--scope", choices=("integration", "graphql"))
    parser.add_argument("--job", default="")
    parser.add_argument("--plan-file", type=Path)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--execution")
    parser.add_argument("--lock-fds", type=int, nargs=2)
    args = parser.parse_args()
    if args.job and (args.scope != "graphql" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", args.job)):
        parser.error("sandbox identity requires GraphQL and a valid token")
    try:
        if args.action.startswith("dispose-"):
            dispose_api(args, args.action.removeprefix("dispose-"))
        elif args.action == "plan":
            if args.preview:
                with preview_locks(args.state, args.worktree, args.scope, args.job):
                    snapshot = lifecycle.plan(args.state, args.worktree, args.scope, args.job)
                    display(snapshot)
            else:
                snapshot = lifecycle.plan(args.state, args.worktree, args.scope, args.job)
                if args.plan_file is None:
                    raise ValueError("private plan output required")
                db.atomic_json(args.plan_file, snapshot)
                display(snapshot)
        else:
            if args.plan_file is None or args.preview:
                raise ValueError("confirmed removal requires a private plan")
            snapshot = json.loads(db.read_private(args.plan_file))
            current = lifecycle.plan(args.state, args.worktree, args.scope, args.job)
            if snapshot != current:
                raise ValueError("lifecycle selection changed after preview")
            print(json.dumps(lifecycle.remove(args.state, current), sort_keys=True))
        return 0
    except BlockingIOError:
        print("m2t: lifecycle busy or process/reference unverifiable; no selected resource deletion admitted", file=sys.stderr)
        return 73
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError):
        print("m2t: lifecycle ownership/unavailable resource conflict; preserve pending records and retry exact selection", file=sys.stderr)
        return 78


if __name__ == "__main__":
    sys.exit(main())
