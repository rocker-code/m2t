"""Versioned environment identities and private, collision-checked ownership.

Discovery is read-only. Creation is explicit and serialized independently of
execution locks; records never adopt an existing directory without provenance.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def project_inputs(root, directory):
    files = [root / directory / name for name in ("composer.json", "composer.lock")]
    files.append(root / ".m2t/config.json")
    return digest([directory, *(hashlib.sha256(path.read_bytes()).hexdigest() for path in files)])


def selected_database(state, expected, directory):
    """SQL is read-only discovery: never prepare images or guess between generations."""
    owner = expected["identity"]
    matches = []
    current = None
    for stored in list_owned(state, owner["worktree"])["records"]:
        value = stored["identity"]
        if (value["scope"], value["job"]) != (owner["scope"], owner["job"]):
            continue
        if "generation" in value:
            if current is None:
                current = project_inputs(Path(owner["worktree"]), directory)
            if value["inputs"] == current:
                matches.append(record_for(value))
    if current is None:
        return expected
    if len(matches) != 1:
        raise ValueError("no unique compatible SQL selection")
    return matches[0]


def identity(worktree, scope, job, composer_dir=None):
    root = Path(worktree).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("environment root must be a directory")
    # Selection may use a custom Composer directory without a root/src manifest.
    # The canonical root owns every generation, including after a root switch.
    selected_manifest = None
    if composer_dir is not None:
        relative = Path(composer_dir)
        if not composer_dir or relative.is_absolute():
            raise ValueError("Composer directory must be project-relative")
        selected = (root / relative).resolve(strict=True)
        if not selected.is_relative_to(root) or not selected.is_dir():
            raise ValueError("Composer directory escapes the project")
        selected_manifest = selected / "composer.json"
        if not selected_manifest.is_file():
            raise ValueError("selected Composer directory requires a manifest")
    # Ignore ambient Git selection: a caller's --git-dir must not select another project.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True, env=env, check=False,
    )
    if result.returncode == 0:
        project = {"kind": "git", "path": str(Path(result.stdout.rstrip("\n")).resolve(strict=True))}
    else:
        if selected_manifest is None and not (root / "composer.json").is_file() and not (root / "src/composer.json").is_file():
            raise ValueError("non-Git environment requires a Composer project root")
        project = {"kind": "composer", "path": str(root)}
    value = {"version": 2, "project": project, "worktree": str(root), "scope": scope, "job": job}
    if scope in ("unit", "integration", "graphql") and "M2T_SUITE_RUNTIME" in os.environ:
        runtime = json.loads(os.environ["M2T_SUITE_RUNTIME"])
        value.update(generation=digest(runtime), inputs=project_inputs(root, composer_dir),
                     engine=runtime["images"].get("db", {}).get("id", ""))
    return record_for(value)


def record_for(value):
    fields = {"version", "project", "worktree", "scope", "job"}
    if "generation" in value:
        fields.update(("generation", "inputs", "engine"))
        if (value["scope"] not in ("unit", "integration", "graphql")
                or not all(re.fullmatch("[a-f0-9]{64}", value[key]) for key in ("generation", "inputs"))
                or not re.fullmatch("" if value["scope"] == "unit" else "sha256:[a-f0-9]{64}", value["engine"])):
            raise ValueError("invalid environment generation")
    if set(value) != fields:
        raise ValueError("invalid stored identity fields")
    scope = value["scope"]
    job = value["job"]
    root = value["worktree"]
    project = value["project"]
    if (
        not isinstance(root, str) or not os.path.isabs(root)
        or not isinstance(project, dict) or set(project) != {"kind", "path"}
        or project["kind"] not in ("git", "composer")
        or not isinstance(project["path"], str) or not os.path.isabs(project["path"])
    ):
        raise ValueError("invalid stored project identity")
    if type(value["version"]) is not int or value["version"] != 2 or scope not in ("tool", "unit", "integration", "graphql", "e2e"):
        raise ValueError("invalid stored environment identity")
    if (not isinstance(job, str) or (scope == "e2e" and not job)
            or job and (scope not in ("graphql", "e2e") or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", job))):
        raise ValueError("invalid stored job identity")
    full = digest(value)
    project_id = digest(project)
    worktree_id = digest({"project": project, "worktree": str(root), "version": 2})
    suffix = {"tool": "tool", "unit": "unit", "integration": "it", "graphql": "gql", "e2e": "e2e"}[scope]
    # These identifiers fit both MariaDB's database and account length limits.
    database = f"m2t_{project_id[:8]}_{worktree_id[:12]}_{suffix}"
    if job:
        database += "_" + digest(job)[:8]
    if "generation" in value:
        database += "_" + full[:16]
    return {
        "identity": value, "digest": full, "project_id": project_id,
        "worktree_id": worktree_id, "name": "m2t-v2-" + full[:24],
        "database": database, "account": "m2t_" + full[:28],
    }


def selection(worktree):
    """Read-only parent identity, also valid after a Composer manifest is removed."""
    root = Path(worktree).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("selected project root must be a directory")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True, env=env, check=False,
    )
    project = (
        {"kind": "git", "path": str(Path(result.stdout.rstrip("\n")).resolve(strict=True))}
        if result.returncode == 0 else {"kind": "composer", "path": str(root)}
    )
    return record_for({"version": 2, "project": project, "worktree": str(root), "scope": "tool", "job": ""})


def resolve_project(state, start, explicit=False):
    """Resolve lifecycle selectors as execution roots, never by recency/prefix.

    A custom non-Git Composer root has no mandatory manifest at its root. Its
    already validated full ancestor ownership is the only additional anchor.
    """
    selected = Path(start).resolve(strict=True)
    is_file = not selected.is_dir()
    directory = selected.parent if is_file else selected
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    git = subprocess.run(["git", "-C", str(directory), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, env=env, check=False)
    if git.returncode == 0:
        return Path(git.stdout.rstrip("\n")).resolve(strict=True)
    owned = set()
    for record in registry(state):
        root = Path(record["identity"]["worktree"])
        if directory.is_relative_to(root):
            current = selection(root)
            if (current["identity"]["project"] != record["identity"]["project"]
                    or current["worktree_id"] != record["worktree_id"]):
                raise ValueError("ancestor project ownership changed")
            owned.add(root)
    if directory in owned:
        return directory
    if len(owned) == 1:
        return owned.pop()
    if owned:
        raise ValueError("ambiguous owned project ancestors")
    for root in (directory, *directory.parents):
        if (root / "src/composer.json").is_file():
            return root
        if (root / "composer.json").is_file():
            return root.parent if root.name == "src" else root
    if explicit and not is_file:
        # Preserve explicit unprepared custom roots, not inferred descendants.
        return directory
    raise ValueError("no execution project root found")


def registry(state):
    """Validated private identities, including worktrees that no longer exist."""
    base = state / "environments-v2"
    records = []
    if not base.exists() and not base.is_symlink():
        return records
    info = base.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("invalid environment catalog")
    for path in sorted(base.iterdir()):
        if path.name.startswith("."):
            continue
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("unverifiable environment catalog entry")
        fd = os.open(path / "ownership.json", os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError("unverifiable environment ownership")
            actual = json.load(stream)
        expected = record_for(actual["identity"])
        if actual != expected or path.name != expected["name"]:
            raise ValueError("stored environment identity conflicts")
        records.append({**actual, "path": str(path)})
    return records


def list_owned(state, worktree):
    selected = selection(worktree)
    records = []
    for actual in registry(state):
        if actual["identity"]["worktree"] != selected["identity"]["worktree"]:
            continue
        if actual["identity"]["project"] != selected["identity"]["project"]:
            raise ValueError("selected project ownership changed")
        records.append(actual)
    return {"selected": selected, "records": records}


def private_directory(path):
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("environment storage must be an owned private directory")


def checked_record(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("ownership record must be an owned private regular file")
        actual = json.load(stream)
    if actual != expected:
        raise ValueError("environment ownership conflict (full identity mismatch)")
    return actual


def ensure(state, expected):
    # The existing state root may contain legacy public metadata. Only the new
    # versioned subtree carries private records; do not chmod user-owned parents.
    state.mkdir(parents=True, exist_ok=True)
    base = state / "environments-v2"
    private_directory(base)
    fd = os.open(base / ".catalog.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid ownership catalog lock")
        fcntl.flock(lock, fcntl.LOCK_EX)
        destination = base / expected["name"]
        if destination.exists() or destination.is_symlink():
            private_directory(destination)
            checked_record(destination / "ownership.json", expected)
            if (destination / "lifecycle-deletion.json").exists() or (destination / "lifecycle-deletion.json").is_symlink():
                raise ValueError("environment deletion pending; finish exact teardown before reuse")
            return destination
        # Publish directory and receipt together, never an empty ready directory.
        staging = Path(tempfile.mkdtemp(prefix=".provision-", dir=base))
        try:
            receipt = staging / "ownership.json"
            record_fd = os.open(receipt, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(record_fd, "w") as stream:
                json.dump(expected, stream, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.rename(staging, destination)
            directory_fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            if staging.exists():
                receipt.unlink(missing_ok=True)
                staging.rmdir()
        return destination


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("identity", "database", "ensure", "verify", "list", "resolve"))
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--scope")
    parser.add_argument("--job", default="")
    parser.add_argument("--state", required=True)
    parser.add_argument("--composer-dir")
    parser.add_argument("--explicit", action="store_true")
    args = parser.parse_args()
    try:
        if args.operation == "resolve":
            print(resolve_project(Path(args.state), args.worktree, args.explicit))
            return 0
        if args.operation == "list":
            print(json.dumps(list_owned(Path(args.state), args.worktree), sort_keys=True))
            return 0
        expected = identity(args.worktree, args.scope, args.job, args.composer_dir)
        if args.operation == "database":
            expected = selected_database(Path(args.state), expected, args.composer_dir)
        path = Path(args.state) / "environments-v2" / expected["name"]
        if args.operation == "ensure":
            path = ensure(Path(args.state), expected)
        elif args.operation == "verify":
            if (path / "lifecycle-deletion.json").exists() or (path / "lifecycle-deletion.json").is_symlink():
                raise ValueError("environment deletion pending; finish teardown before reuse")
            # Discovery must not create directories or repair ownership.
            for directory in (path.parent, path):
                info = directory.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                    raise ValueError("invalid private environment directory")
            checked_record(path / "ownership.json", expected)
        print(json.dumps({**expected, "path": str(path)}, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        # Never print record contents, ambient Git errors or secret-bearing paths.
        print("m2t: error: invalid or conflicting environment ownership; preserve state and inspect ownership", file=sys.stderr)
        return 78
    return 0


if __name__ == "__main__":
    sys.exit(main())
