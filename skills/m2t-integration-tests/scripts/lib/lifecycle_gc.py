"""Orphan/idle v2 cleanup through the same exact lifecycle coordinator."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import environment
import environment_lifecycle as lifecycle


@contextmanager
def locks(state, selected, records):
    base = state / "locks"
    environment.private_directory(base)
    names = ["v2-admission-" + selected["worktree_id"]] if selected else []
    names += sorted(record["name"] for record in records)
    fds = []
    try:
        for name in names:
            fd = os.open(base / (name + ".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            fds.append(fd)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError("GC lock ownership conflicts")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        for fd in reversed(fds):
            os.close(fd)


def source_selection(root):
    selected = environment.selection(root)
    marker = root / ".git"
    if (marker.exists() or marker.is_symlink()) and selected["identity"]["project"]["kind"] != "git":
        raise ValueError("unverifiable Git identity at selected worktree")
    return selected


def eligible(state, records, idle, now):
    root = Path(records[0]["identity"]["worktree"])
    if root.is_symlink():
        raise ValueError("worktree identity replaced")
    if not root.exists():
        return True
    selected = source_selection(root)
    if selected["identity"]["project"] != records[0]["identity"]["project"]:
        raise ValueError("worktree project identity replaced")
    if idle is None:
        return False
    latest = 0
    for record in records:
        base = Path(record["path"])
        for path in [base, *base.rglob("*"), state / "instances" / (record["name"] + ".last-run")]:
            if path.is_symlink():
                raise ValueError("GC activity provenance conflicts")
            if path.exists():
                latest = max(latest, path.stat().st_mtime)
    return now - latest >= idle


def collect(state, idle=None):
    groups = {}
    for record in environment.registry(state):
        groups.setdefault(record["identity"]["worktree"], []).append(record)
    result = {"removed_environments": 0, "kept_worktrees": 0, "failed_worktrees": 0,
              "shared_infrastructure": "preserved", "dependencies_and_evidence": "preserved"}
    for root, records in sorted(groups.items()):
        try:
            if any(record["identity"]["project"] != records[0]["identity"]["project"] for record in records):
                raise ValueError("multiple project owners for worktree path")
            if not eligible(state, records, idle, time.time()):
                result["kept_worktrees"] += 1
                continue
            selected = environment.record_for({**records[0]["identity"], "scope": "tool", "job": ""})
            with locks(state, selected, records):
                current = [record for record in environment.registry(state)
                           if record["identity"]["worktree"] == root]
                if current != records or not eligible(state, current, idle, time.time()):
                    raise BlockingIOError("GC selection/activity changed")
                snapshot = lifecycle.plan_catalog(state, {"selected": selected, "records": current})
                removed = lifecycle.remove(state, snapshot)
                result["removed_environments"] += removed["removed_environments"]
        except BlockingIOError:
            result["kept_worktrees"] += 1
            print("m2t: GC kept busy or unverifiable selected worktree " + json.dumps(root), file=sys.stderr)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            result["failed_worktrees"] += 1
            print("m2t: GC preserved conflicting/unavailable ownership and pending records for "
                  + json.dumps(root), file=sys.stderr)
    return result


def collect_legacy(state, instance, worktree):
    if not re.fullmatch(r"m2t-(?:gql-)?[a-z0-9-]+-[a-f0-9]{8,16}", instance) or len(instance) > 63:
        raise ValueError("invalid legacy project name")
    root = Path(worktree)
    if not root.is_absolute() or root.is_symlink() or str(root.resolve()) != worktree:
        raise ValueError("legacy worktree identity conflicts")
    # Private v2 provenance takes precedence over any legacy label selection.
    known = environment.registry(state)
    if any(record["identity"]["worktree"] == worktree for record in known):
        raise ValueError("legacy cleanup mixed with v2 ownership; use worktree-wide lifecycle")
    selected = source_selection(root) if root.exists() else None
    with locks(state, selected, [{"name": instance}]):
        groups = [group for group in lifecycle.legacy_resources(worktree, set())
                  if group["project"] == instance]
        resources = [item for group in groups for item in group["resources"]]
        lifecycle.external_references(resources)
        return lifecycle.remove(state, {"records": [], "legacy": groups, "resources": resources})


def main():
    if sys.argv[1:2] == ["selected"]:
        import selected_cleanup
        return selected_cleanup.main(source_selection, *sys.argv[2:])
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--idle", type=int)
    parser.add_argument("--legacy-instance")
    parser.add_argument("--worktree")
    args = parser.parse_args()
    if args.idle is not None and args.idle < 0:
        parser.error("idle must not be negative")
    try:
        if args.legacy_instance:
            if not args.worktree:
                raise ValueError("legacy cleanup needs exact recorded worktree")
            print(json.dumps(collect_legacy(args.state, args.legacy_instance, args.worktree), sort_keys=True))
            return 0
        result = collect(args.state, args.idle)
        print(json.dumps(result, sort_keys=True))
        return 78 if result["failed_worktrees"] else 0
    except BlockingIOError:
        print("m2t: GC kept busy or unverifiable legacy runtime", file=sys.stderr)
        return 73
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        print("m2t: GC private catalog unverifiable; nothing selected for removal", file=sys.stderr)
        return 78


if __name__ == "__main__":
    sys.exit(main())
