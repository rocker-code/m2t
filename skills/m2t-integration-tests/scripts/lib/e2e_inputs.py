"""Build the application and Composer inputs from the same tracked, clean bytes."""
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

import project

NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}")
REQUIRED = {*project.MARKERS, "composer.lock", "pub/index.php"}
PRIVATE = project.SKIP | project.PRIVATE | {".m2t"}
RUNTIME = ("pub/static/", "pub/media/", "dev/tests/integration/tmp/", "dev/tests/api-functional/")
INSTALL = {"dump": ".m2t/install/dump.sql", "template": ".m2t/install/env.php.template"}


class InvalidSelection(ValueError):
    pass


class SelectionChanged(ValueError):
    pass


def selection(root):
    """Select only within the Git owner. Never discover candidates or open suite files."""
    try:
        config = project.settings(root) if project.present(root, project.CONFIG) else project.DEFAULTS
        for suite in project.SUITES:
            project.input_paths(config, suite)
        selected = project.discover(root, config["magento_root"])
        if protected(Path(selected)):
            raise InvalidSelection
        return selected
    except (project.Problem, OSError) as error:
        raise InvalidSelection from error


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("duplicate field")
    return dict(items)


def manifest(raw):
    value = json.loads(raw, object_pairs_hook=unique)
    install, config, scenarios = (value[key] for key in ("install", "config", "scenarios"))
    if (set(value) != {"version", "install", "config", "scenarios"}
            or type(value["version"]) is not int or value["version"] != 1
            or set(config) != {"locale", "currency", "timezone"}
            or config["locale"] not in ("en_US", "pt_BR")
            or config["currency"] not in ("USD", "BRL")
            or config["timezone"] not in ("UTC", "America/Sao_Paulo", "America/New_York")
            or not isinstance(scenarios, dict) or not scenarios):
        raise ValueError("unsupported adapter")
    if install != {"mode": "fresh"}:
        if (set(install) != {"mode", "dump", "template"} or install["mode"] != "dump"
                or not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_-]+\.sql", install["dump"])
                or not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)+env\.php\.template", install["template"])):
            raise ValueError("invalid installation")
    for key, path in scenarios.items():
        if not NAME.fullmatch(key) or not re.fullmatch(r"scenarios/[a-z][a-z0-9_-]{0,63}\.php", path):
            raise ValueError("invalid scenario")
    return value


def tracked(root):
    result = subprocess.check_output(["git", "-C", root, "ls-tree", "-rz", "HEAD"])
    files = {}
    for item in result.split(b"\0")[:-1]:
        head, name = item.split(b"\t", 1)
        mode, _, blob = head.decode().split()
        files[os.fsdecode(name)] = mode, blob
    return files


def checked(root, files, name, destination=None):
    mode, blob = files[name]
    path = root / name
    if mode not in ("100644", "100755") or path.resolve(strict=True) != path:
        raise ValueError("unsafe source")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or bool(info.st_mode & 0o100) != (mode == "100755"):
            raise ValueError("unexpected input mode")
        data = stream.read()
    header = f"blob {len(data)}\0".encode()
    if hashlib.new("sha1" if len(blob) == 40 else "sha256", header + data).hexdigest() != blob:
        raise ValueError("uncommitted input")
    if destination:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(data)
        destination.chmod(int(mode[-3:], 8))
        if destination.read_bytes() != data:
            raise ValueError("copy mismatch")
    return data


def protected(path):
    return (any(part in PRIVATE or part.startswith(".env") or part.endswith((".pem", ".key"))
                for part in path.parts)
            or (str(path) + "/").startswith(RUNTIME))


def authorized(root, files, app, adapter):
    """Check boundaries using metadata only, including markers removed since HEAD."""
    @cache
    def boundary(directory):
        local = root / directory
        if local.is_symlink():
            raise ValueError("linked input directory")
        return (project.metadata(local / ".git") is not None
                or directory != app and (all(str(directory / marker) in files for marker in project.MARKERS)
                                         or project.application(local)))

    def crosses(path):
        return any(boundary(parent) for parent in reversed(path.parents) if parent.parts)

    prefix = Path(".m2t/e2e") / adapter
    path = prefix / "adapter.json"
    if crosses(path):
        raise ValueError("unsafe adapter directory")
    value = manifest(checked(root, files, str(path)))
    scripts = {prefix / name for name in value["scenarios"].values()}
    extra = {str(item): str(item) for item in {path, *scripts}}
    if value["install"]["mode"] == "dump":
        for field, target in INSTALL.items():
            item = Path(value["install"][field])
            if protected(item) or item.is_relative_to(app) and protected(item.relative_to(app)):
                raise ValueError("protected installation input")
            extra[str(item)] = target
    if any(crosses(Path(name)) for name in extra):
        raise ValueError("unsafe adapter input")

    sources = set()
    for name, (mode, _) in files.items():
        item = Path(name)
        if mode == "160000" or not item.is_relative_to(app):
            continue
        relative = item.relative_to(app)
        if protected(relative) or name.endswith((".sql", ".php.template")) or crosses(item):
            continue
        sources.add(name)
    return value, sources, extra


def snapshot(root, adapter, destination=None):
    app = Path(selection(root))
    files = tracked(root)
    value, sources, extra = authorized(root, files, app, adapter)
    required = {str(app / name) for name in REQUIRED}
    if not required <= sources:
        raise ValueError("missing committed entry point")
    digest = hashlib.sha256()
    for name in sorted(sources | extra.keys()):
        target = None
        if destination:
            target = destination / "runtime" / extra[name] if name in extra else destination / "project" / name
        data = checked(root, files, name, target)
        if name in required and not data:
            raise ValueError("empty entry point")
        digest.update(os.fsencode(name) + b"\0" + files[name][0].encode() + hashlib.sha256(data).digest())
    if selection(root) != str(app):
        raise SelectionChanged
    if files != tracked(root):
        raise ValueError("revision changed")
    return value, digest.hexdigest(), str(app)


def package(directory, selected):
    """Move only the verified application alongside the private runtime inputs."""
    runtime = directory / "runtime"
    if project.metadata(runtime / "src"):
        raise ValueError("conflicting runtime destination")
    (directory / "project" / selected).rename(runtime / "src")
    return runtime
