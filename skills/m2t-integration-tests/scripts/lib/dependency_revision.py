"""Versioned installed-dependency identity, independent of mutable test state."""

import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
from environment import digest
from project import application


FORMAT = 2
INSTALL_OPTIONS = ["install", "--no-interaction", "--no-progress"]
INSTALL_ENVIRONMENT = {"COMPOSER_MIRROR_PATH_REPOS": "1"}
RUNTIME_FILES = {
    "app/etc/env.php", "auth.json", ".env", "nginx.conf",
    "dev/tests/integration/etc/install-config-mysql.php",
    "dev/tests/api-functional/config/install-config-mysql.php",
}
SKIPPED_PARTS = {".git", "vendor", "generated", "var"}


class InputError(ValueError):
    def __init__(self, path):
        # Diagnostics contain only a bounded worktree-relative reference, never
        # native exceptions or file contents.
        self.path = repr(str(path))[:500]
        super().__init__("vendor build: cannot read/copy required input " + self.path)


def input_error(root, error):
    path = Path(error.filename) if error.filename else root
    try:
        return InputError(path.relative_to(root).as_posix())
    except ValueError:
        return InputError(".")


def sha256(path):
    with path.open("rb") as stream:
        result = hashlib.file_digest(stream, "sha256")
    return result.hexdigest()


def selected(root, directory):
    root = root.resolve(strict=True)
    relative = Path(directory)
    if relative.is_absolute() or not directory:
        raise ValueError("Composer directory must be project-relative")
    composer = (root / relative).resolve(strict=True)
    if not composer.is_relative_to(root) or not composer.is_dir():
        raise ValueError("Composer directory escapes the project")
    if not (composer / "composer.json").is_file():
        raise ValueError("selected Composer manifest is missing")
    return root, composer


def excluded(root, composer, path):
    relative = path.relative_to(root)
    if set(relative.parts) & SKIPPED_PARTS:
        return True
    if relative.as_posix() in (".env", "auth.json"):
        return True
    # Other Magento roots also have runtime files. Identically named files
    # inside ordinary Composer packages remain versioned inputs.
    for name in RUNTIME_FILES | {"dev/tests/integration/tmp"}:
        if relative.name == name.rsplit("/", 1)[-1] and relative.match(name):
            base = path.parents[len(Path(name).parts) - 1]
            if base == composer or application(base):
                return True
    return False


def safe_target(root, composer, path):
    if not path.is_relative_to(root) or excluded(root, composer, path):
        raise ValueError("install input escapes sanitized project")
    target = path.resolve(strict=True)
    if not target.is_relative_to(root) or excluded(root, composer, target):
        raise ValueError("install input symlink escapes sanitized project")
    return target


def file_identity(root, composer, path):
    target = safe_target(root, composer, path)
    info = target.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("install input is not a regular file")
    return {
        "path": path.relative_to(root).as_posix(),
        "target": target.relative_to(root).as_posix(),
        "executable": bool(info.st_mode & 0o111), "sha256": sha256(target),
    }


def document(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate Composer JSON key")
            result[key] = value
        return result
    value = json.loads(path.read_text(), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("Composer document must be an object")
    return value


def tree_inventory(root, composer, source, hash_files=True):
    """Follow only safe in-project links, retaining every logical/real target."""
    entries = []

    def visit(path, relative, ancestors):
        if excluded(root, composer, path):
            return
        target = safe_target(root, composer, path)
        info = target.stat()
        entry = {
            "path": relative, "target": target.relative_to(root).as_posix(),
            "link": path.is_symlink(),
        }
        if stat.S_ISDIR(info.st_mode):
            inode = (info.st_dev, info.st_ino)
            if inode in ancestors:
                raise ValueError("local package has a symlink cycle")
            entry["kind"] = "directory"
            entries.append(entry)
            for child in sorted(path.iterdir()):
                child_relative = (relative + "/" if relative else "") + child.name
                visit(child, child_relative, ancestors | {inode})
        elif stat.S_ISREG(info.st_mode):
            entry.update(kind="file", executable=bool(info.st_mode & 0o111))
            if hash_files:
                entry["sha256"] = sha256(target)
            entries.append(entry)
        else:
            raise ValueError("local package has a special filesystem entry")

    visit(source, "", set())
    return entries


def glob_paths(root, composer, pattern):
    """Expand local patterns without descending through an escaping symlink."""
    parts = Path(pattern).parts
    if Path(pattern).is_absolute():
        raise ValueError("absolute local input pattern")

    def expand(path, remaining, ancestors):
        if excluded(root, composer, path):
            return []
        if not path.exists() and not path.is_symlink():
            return []
        target = safe_target(root, composer, path)
        if not remaining:
            return [path]
        if not target.is_dir():
            return []
        component, *rest = remaining
        if component == "**":
            info = target.stat()
            inode = (info.st_dev, info.st_ino)
            if inode in ancestors:
                raise ValueError("cyclic local input glob")
            found = expand(path, rest, set())
            for child in sorted(path.iterdir()):
                if excluded(root, composer, child):
                    continue
                child_target = safe_target(root, composer, child)
                if child_target.is_dir():
                    found.extend(expand(child, remaining, ancestors | {inode}))
            return found
        if any(character in component for character in "*?["):
            found = []
            for child in sorted(path.iterdir()):
                if fnmatch.fnmatchcase(child.name, component):
                    found.extend(expand(child, rest, ancestors))
            return found
        return expand(path / component, rest, ancestors)

    return sorted(set(expand(composer, parts, set())))


def path_packages(root, composer, manifest):
    repositories = manifest.get("repositories", [])
    if isinstance(repositories, dict):
        repositories = list(repositories.values())
    if not isinstance(repositories, list):
        raise ValueError("invalid Composer repositories")
    packages = {}
    for repository in repositories:
        if repository is False:
            continue
        if not isinstance(repository, dict):
            raise ValueError("invalid Composer repository")
        if repository.get("type") != "path":
            continue
        pattern = repository.get("url")
        if not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() or "$" in pattern or "~" in pattern:
            raise ValueError("path repository must resolve inside sanitized source")
        matches = glob_paths(root, composer, pattern)
        if not matches:
            raise ValueError("path repository has no matching local package")
        for path in matches:
            target = safe_target(root, composer, path)
            if not target.is_dir():
                raise ValueError("path repository target is not a directory")
            package_manifest = target / "composer.json"
            file_identity(root, composer, package_manifest)
            package = document(package_manifest)
            if not isinstance(package.get("name"), str):
                raise ValueError("path package requires a name")
            key = path.relative_to(root).as_posix()
            packages[key] = {
                "repository": pattern, "target": target.relative_to(root).as_posix(),
                "inventory": tree_inventory(root, composer, path),
            }
    return dict(sorted(packages.items()))


def materialize_package(root, directory, source, destination):
    """Copy one local package into new builder-owned storage, dereferencing links.

    No completed revision is published here. Publication remains the installer's
    job after all input rechecks. An existing destination is never overwritten.
    """
    root, composer = selected(root, directory)
    original = tree_inventory(root, composer, source)
    if not original or original[0]["kind"] != "directory":
        raise ValueError("local package must be a directory")
    destination.mkdir(mode=0o700)
    try:
        for entry in original:
            if not entry["path"]:
                continue
            output = destination / entry["path"]
            if entry["kind"] == "directory":
                output.mkdir(mode=0o755)
                output.chmod(0o755)  # Do not inherit the private coordinator's umask.
            else:
                target = safe_target(root, composer, source / entry["path"])
                shutil.copyfile(target, output)
                if sha256(output) != entry["sha256"]:
                    raise ValueError("local package changed during materialization")
                output.chmod(0o755 if entry["executable"] else 0o644)
        if tree_inventory(root, composer, source) != original:
            raise ValueError("local package inventory changed during materialization")
        destination.chmod(0o755)
    except BaseException:
        # Only the directory this call exclusively created, never a revision or
        # a caller-supplied existing destination.
        shutil.rmtree(destination)
        raise
    return original


def classmap_inputs(root, composer, manifest):
    """Inventory classes, not method bodies, for generated root autoload maps."""
    config = manifest.get("config", {})
    optimized = bool(config.get("optimize-autoloader") or config.get("classmap-authoritative"))
    patterns = []
    exclusions = []
    for section in ("autoload", "autoload-dev"):
        autoload = manifest.get(section, {})
        patterns.extend(autoload.get("classmap", []))
        exclusions.extend(autoload.get("exclude-from-classmap", []))
        if optimized:
            for kind in ("psr-0", "psr-4"):
                for values in autoload.get(kind, {}).values():
                    patterns.extend([values] if isinstance(values, str) else values)
    paths = set()
    for pattern in patterns:
        if not isinstance(pattern, str) or Path(pattern).is_absolute():
            raise ValueError("invalid root classmap input")
        # Path.glob intentionally does not expand environment variables or '~'.
        for path in glob_paths(root, composer, pattern):
            if excluded(root, composer, path):
                continue
            target = safe_target(root, composer, path)
            files = (
                [path / entry["path"] for entry in tree_inventory(root, composer, path, hash_files=False)
                 if entry["kind"] == "file"]
                if target.is_dir() else [path]
            )
            for file in files:
                if excluded(root, composer, file) or file.suffix.lower() not in (".php", ".inc", ".hh"):
                    continue
                resolved = safe_target(root, composer, file)
                if not resolved.is_file():
                    continue
                relative = os.path.relpath(file, composer)
                if any(fnmatch.fnmatch("/" + relative, "/" + item.lstrip("/"))
                       for item in exclusions):
                    continue
                paths.add(file.relative_to(root).as_posix())
    return sorted(paths)


def classmap_inventory(root, image, paths):
    if not paths:
        return {}
    parser = Path(__file__).with_name("autoload_inventory.php")
    result = subprocess.run(
        ["docker", "run", "--rm", "-i", "--network", "none", "--read-only",
         "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
         "--mount", f"type=bind,src={root},dst=/project,readonly",
         "--mount", f"type=bind,src={parser},dst=/autoload_inventory.php,readonly",
         "--entrypoint", "php", image, "/autoload_inventory.php"],
        input=json.dumps(paths), capture_output=True, text=True, check=False,
    )
    if result.returncode:
        try:
            failed = json.loads(result.stderr).get("failed_path")
        except (ValueError, AttributeError):
            failed = None
        if failed in paths:
            raise InputError(failed)
        raise ValueError("root autoload inventory could not be parsed")
    inventory = json.loads(result.stdout)
    if not isinstance(inventory, dict) or sorted(inventory) != paths:
        raise ValueError("root autoload inventory is incomplete")
    return inventory


def script_inputs(root, composer, manifest):
    result = {}
    for commands in manifest.get("scripts", {}).values():
        for command in [commands] if isinstance(commands, str) else commands:
            if not isinstance(command, str):
                raise ValueError("invalid Composer script")
            args = shlex.split(command)
            # Recognize explicit PHP file inputs, not arbitrary shell semantics.
            if len(args) < 2 or args[0] not in ("@php", "php"):
                continue
            path = composer / args[1]
            if args[1].endswith(".php") and "$" not in args[1]:
                value = file_identity(root, composer, path)
                result[value["path"]] = value
    return result


def revision(root, directory, image, worktree_id, generation=0, inventory=classmap_inventory):
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("dependency identity needs an immutable runner")
    if not re.fullmatch(r"[a-f0-9]{64}", worktree_id):
        raise ValueError("dependency identity needs a complete worktree identity")
    if not isinstance(generation, int) or generation < 0:
        raise ValueError("invalid dependency refresh generation")
    root, composer = selected(root, directory)
    manifest_file = composer / "composer.json"
    manifest_identity = file_identity(root, composer, manifest_file)
    manifest = document(manifest_file)
    lock_file = composer / "composer.lock"
    lock_identity = file_identity(root, composer, lock_file) if lock_file.exists() or lock_file.is_symlink() else None
    lock = document(lock_file) if lock_identity else {}
    plugins = any(
        package.get("type") == "composer-plugin"
        for package in lock.get("packages", []) + lock.get("packages-dev", [])
    )
    allow_plugins = manifest.get("config", {}).get("allow-plugins", False)
    opaque = bool(manifest.get("scripts") or plugins or allow_plugins)
    inputs = {
        "format": FORMAT, "composer_directory": composer.relative_to(root).as_posix(),
        "preparation": {
            "identity": sha256(Path(__file__)),
            "autoload_parser": sha256(Path(__file__).with_name("autoload_inventory.php")),
            "builder": sha256(Path(__file__).with_name("dependency_build.sh")),
        },
        "manifest": manifest_identity, "lock": lock_identity, "runner": image,
        "install_options": INSTALL_OPTIONS, "install_environment": INSTALL_ENVIRONMENT,
        "recognized_scripts": script_inputs(root, composer, manifest),
        "autoload_inventory": inventory(root, image, classmap_inputs(root, composer, manifest)),
        "path_packages": path_packages(root, composer, manifest),
        "opaque_worktree": worktree_id if opaque else None,
        "refresh": {"worktree": worktree_id, "generation": generation} if generation else None,
    }
    return {"format": FORMAT, "digest": digest(inputs), "inputs": inputs, "opaque": opaque}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--worktree-id", required=True)
    parser.add_argument("--generation", default=0, type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(revision(args.root, args.directory, args.image, args.worktree_id, args.generation), sort_keys=True))
    except InputError as error:
        print("m2t: error: " + str(error), file=sys.stderr)
        return 70
    except PermissionError as error:
        print("m2t: error: " + str(input_error(args.root.resolve(), error)), file=sys.stderr)
        return 70
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        print("m2t: error: dependency input identity unavailable; preserve installed revisions and inspect sanitized inputs", file=sys.stderr)
        return 70
    return 0


if __name__ == "__main__":
    sys.exit(main())
