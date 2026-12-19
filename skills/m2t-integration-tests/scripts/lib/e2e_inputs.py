"""Build the application and Composer inputs from the same tracked, clean bytes."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}")
REQUIRED = {"src/composer.json", "src/composer.lock", "src/app/bootstrap.php",
            "src/bin/magento", "src/pub/index.php"}
EXCLUDE = {"src/app/etc/env.php", "src/nginx.conf",
           "src/dev/tests/integration/etc/install-config-mysql.php",
           "src/dev/tests/api-functional/config/install-config-mysql.php"}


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
        copy = destination / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(data)
        copy.chmod(int(mode[-3:], 8))
        if copy.read_bytes() != data:
            raise ValueError("copy mismatch")
    return data


def source(name):
    parts = Path(name).parts
    return (name.startswith("src/") and name not in EXCLUDE
            and not name.startswith(("src/generated/", "src/var/", "src/pub/static/", "src/pub/media/"))
            and not {".git", "vendor", "auth.json", ".composer", "env.php"}.intersection(parts)
            and not any(p.startswith(".env") for p in parts)
            and not name.endswith((".pem", ".key", ".sql", "env.php.template")))


def snapshot(root, adapter, destination=None):
    files = tracked(root)
    prefix = f".m2t/e2e/{adapter}/"
    path = prefix + "adapter.json"
    value = manifest(checked(root, files, path))
    names = REQUIRED | {path} | {prefix + relative for relative in value["scenarios"].values()}
    if value["install"]["mode"] == "dump":
        names.update(value["install"][key] for key in ("dump", "template"))
    names.update(name for name in files if source(name))
    digest = hashlib.sha256()
    for name in sorted(names):
        data = checked(root, files, name, destination)
        if name in REQUIRED and not data:
            raise ValueError("empty entry point")
        digest.update(os.fsencode(name) + b"\0" + files[name][0].encode() + hashlib.sha256(data).digest())
    if files != tracked(root):
        raise ValueError("revision changed")
    return value, digest.hexdigest()
