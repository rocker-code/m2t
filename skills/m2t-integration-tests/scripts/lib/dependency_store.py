"""Private immutable dependency publication; callers hold environment admission."""

import argparse
import base64
import codecs
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import quote

# This entry point is invoked with python -I; only installed, trusted helpers
# are added, never cwd/PYTHONPATH or the selected project's Python modules.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from composer_credentials import read_fixed
from database_provision import atomic_json, read_private
import dependency_revision as dependency
import project as magento
from environment import checked_record, digest, identity, private_directory, selection
import shared_database as shared


MARKER = ".m2t-complete-v2.json"


def secret_redactor(contents):
    secrets_to_hide = {contents}
    def collect(value):
        if isinstance(value, dict):
            username, password = value.get("username"), value.get("password")
            if isinstance(username, str) and isinstance(password, str):
                secrets_to_hide.add(base64.b64encode((username + ":" + password).encode()).decode())
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)
        elif isinstance(value, str) and value:
            secrets_to_hide.update((value, quote(value, safe=""),
                                    json.dumps(value)[1:-1], json.dumps(value, ensure_ascii=False)[1:-1]))
    collect(json.loads(contents))
    ordered = sorted((value for value in secrets_to_hide if value), key=len, reverse=True)
    def redact(line):
        for value in ordered:
            line = line.replace(value, "[REDACTED]")
        return line
    redact.tokens = ordered
    return redact


def stream_redacted(stream, emit, redact):
    """Bounded chunks with overlap: multiline/split credential values stay hidden."""
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    keep = max((len(value) for value in redact.tokens), default=1) - 1
    pending = ""
    while True:
        chunk = stream.read1(4096)
        pending += decoder.decode(chunk, final=not chunk)
        if not chunk:
            emit(redact(pending))
            return
        cut = max(0, len(pending) - keep)
        while True:
            previous = cut
            for token in redact.tokens:
                start = pending.find(token, max(0, cut - len(token) + 1))
                while 0 <= start < cut:
                    if start + len(token) > cut:
                        cut = start
                        break
                    start = pending.find(token, start + 1)
            if cut == previous:
                break
        if cut:
            emit(redact(pending[:cut]))
            pending = pending[cut:]


@contextmanager
def locked(path, shared_lock=False):
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid private dependency lock")
        fcntl.flock(stream, fcntl.LOCK_SH if shared_lock else fcntl.LOCK_EX)
        yield


def snapshot(root, composer, destination, config=None):
    """Copy source without opening excluded secrets or following external links."""
    destination.mkdir(mode=0o700)
    private = set()
    if config:
        private = {root / config["graphql"][field] for field in ("dump", "env_template")}
        private.add(root / ".m2t/e2e")

    def copy(source, output):
        try:
            children = sorted(source.iterdir())
        except OSError as error:
            raise dependency.input_error(root, error) from None
        for child in children:
            if child in private or dependency.excluded(root, composer, child):
                continue
            if (config and not child.is_symlink() and child.is_dir()
                    and child != composer and not composer.is_relative_to(child)
                    and (magento.metadata(child / ".git") or magento.application(child))):
                continue
            target = output / child.name
            if child.is_symlink():
                try:
                    resolved = child.resolve(strict=True)
                except (OSError, RuntimeError):
                    resolved = None
                if resolved is not None and resolved.is_relative_to(root):
                    if dependency.excluded(root, composer, resolved):
                        raise ValueError("source link exposes an excluded runtime input")
                    link = os.path.relpath(destination / resolved.relative_to(root), target.parent)
                else:
                    # Preserve inert non-input links as the existing snapshot API
                    # does; required local packages/classmap inputs were validated.
                    link = os.readlink(child)
                target.symlink_to(link)
            elif child.is_dir():
                target.mkdir(mode=0o755)
                copy(child, target)
                # The host coordinator deliberately runs with umask 077. Only
                # this sanitized, builder-owned tree needs cross-UID traversal.
                target.chmod(0o755)
            elif child.is_file():
                try:
                    shutil.copyfile(child, target)
                except OSError as error:
                    raise dependency.InputError(child.relative_to(root).as_posix()) from None
                target.chmod(0o755 if child.stat().st_mode & 0o111 else 0o644)
            else:
                raise ValueError("required source contains a special filesystem entry")
    copy(root, destination)
    destination.chmod(0o755)


class Store:
    def __init__(self, state, daemon=None, reuse_legacy_cache=True, composer_home=None):
        self.state = state.resolve()
        self.reuse_legacy_cache = reuse_legacy_cache
        self.composer_home = composer_home
        daemon = daemon or shared.docker("info", "--format", "{{.ID}}")
        if not daemon:
            raise ValueError("Docker daemon identity unavailable")
        self.namespace = digest({"version": 2, "state": str(self.state), "daemon": daemon})
        self.state.mkdir(parents=True, exist_ok=True)
        base = self.state / "dependencies-v2"
        private_directory(base)
        self.path = base / self.namespace
        expected = {"version": 2, "namespace": self.namespace, "state": str(self.state), "daemon": daemon}
        with locked(base / ".catalog.lock"):
            if self.path.exists() or self.path.is_symlink():
                private_directory(self.path)
                checked_record(self.path / "ownership.json", expected)
            else:
                staging = Path(tempfile.mkdtemp(prefix=".initialize-", dir=base))
                try:
                    atomic_json(staging / "ownership.json", expected)
                    os.rename(staging, self.path)
                finally:
                    if staging.exists():
                        shutil.rmtree(staging)
        for directory in ("locks", "revisions", "intents", "worktrees", "snapshots"):
            private_directory(self.path / directory)

    def worktree(self, expected):
        path = self.path / "worktrees" / (expected["worktree_id"] + ".json")
        if path.exists() or path.is_symlink():
            value = json.loads(read_private(path))
            if (
                value.get("version") != 2 or value.get("worktree_id") != expected["worktree_id"]
                or type(value.get("generation")) is not int or value["generation"] < 0
                or not isinstance(value.get("references"), dict)
                or type(value.get("application_compatibility_pending", False)) is not bool
            ):
                raise ValueError("dependency worktree association conflicts")
            return value
        return {"version": 2, "worktree_id": expected["worktree_id"], "generation": 0, "references": {}}

    def revision(self, root, directory, image, expected, generation):
        value = dependency.revision(root, directory, image, expected["worktree_id"], generation)
        if self.composer_home is not None:
            settings = {}
            for name in ("config.json", "composer.json", "composer.lock"):
                # Composer home is a distinct trust boundary from project inputs.
                # Fingerprint settings without persisting their contents.
                try:
                    data = magento.read_input(self.composer_home, name, magento.MAX_INPUT)
                    settings[name] = hashlib.sha256(data).hexdigest()
                except FileNotFoundError:
                    settings[name] = None
            value["inputs"]["git_composer"] = {
                "settings": settings, "builder": dependency.sha256(Path(__file__)),
                "home": digest(str(self.composer_home)),
            }
            value["digest"] = digest(value["inputs"])
        return value

    def describe(self, root, directory, image, expected):
        if self.state.is_relative_to(root.resolve()):
            raise ValueError("executor state must stay outside source")
        with locked(self.path / "locks" / (expected["worktree_id"] + ".worktree")):
            generation = self.worktree(expected)["generation"]
        try:
            value = self.revision(root, directory, image, expected, generation)
        except PermissionError as error:
            raise dependency.input_error(root.resolve(), error) from None
        key = value["digest"]
        use_lock = self.path / "locks" / (key + ".use")
        with locked(use_lock, shared_lock=True):
            pass
        return {**value, "use_lock": str(use_lock), "generation": generation}

    def volume_labels(self, record):
        return {
            "m2t.kind": "dependency-v2", "m2t.namespace": self.namespace,
            "m2t.revision": record["digest"], "m2t.build": record["token"],
        }

    def verify_volume(self, record):
        existing = shared.docker("volume", "ls", "--format", "{{.Name}}").splitlines()
        if record["volume"] not in existing:
            return False
        inspected = json.loads(shared.docker("volume", "inspect", record["volume"]))[0]
        if not all(inspected.get("Labels", {}).get(key) == value
                   for key, value in self.volume_labels(record).items()):
            raise ValueError("dependency volume provenance mismatch")
        return True

    def marker(self, record):
        return {
            "format": 2, "digest": record["digest"], "token": record["token"],
            "namespace": self.namespace, "image": record["image"],
        }

    def cached(self, description, image):
        path = self.path / "revisions" / (description["digest"] + ".json")
        if not path.exists() and not path.is_symlink():
            return None
        record = json.loads(read_private(path))
        if (
            record.get("format") != 2 or record.get("namespace") != self.namespace
            or record.get("digest") != description["digest"]
            or record.get("inputs") != description["inputs"] or record.get("image") != image
            or not re.fullmatch(r"[a-f0-9]{32}", record.get("token", ""))
            or record.get("volume") != "m2t-vendor-v2-" + record["digest"] + "-" + record["token"]
        ):
            raise ValueError("dependency revision record conflicts")
        if not self.verify_volume(record):
            return None
        result = subprocess.run(
            ["docker", "run", "--rm", "--network", "none", "--read-only",
             "--mount", f"type=volume,src={record['volume']},dst=/vendor,readonly",
             "--entrypoint", "cat", image, "/vendor/" + MARKER],
            capture_output=True, text=True, check=False,
        )
        if result.returncode == 1:
            return None
        if result.returncode or json.loads(result.stdout) != self.marker(record):
            raise ValueError("dependency completion receipt conflicts")
        return record

    def cache_volume(self, image):
        """An executor-private writable download cache; legacy cache stays intact."""
        name = "m2t-composer-cache-v2-" + self.namespace[:24]
        path = self.path / "download-cache.json"
        labels = {"m2t.kind": "composer-cache-v2", "m2t.namespace": self.namespace}
        expected = {"version": 2, "volume": name, "namespace": self.namespace}
        with locked(self.path / "locks" / "download-cache"):
            existing = shared.docker("volume", "ls", "--format", "{{.Name}}").splitlines()
            if path.exists() or path.is_symlink():
                checked_record(path, expected)
            else:
                if name in existing:
                    raise ValueError("download cache lacks host provenance")
                atomic_json(path, expected)
            if name not in existing:
                args = ["volume", "create"]
                for key, value in labels.items():
                    args.extend(("--label", key + "=" + value))
                shared.docker(*args, name)
            inspected = json.loads(shared.docker("volume", "inspect", name))[0]
            if not all(inspected.get("Labels", {}).get(key) == value for key, value in labels.items()):
                raise ValueError("download cache provenance mismatch")
            if self.reuse_legacy_cache and name not in existing and "m2t-composer-cache" in existing:
                legacy = json.loads(shared.docker("volume", "inspect", "m2t-composer-cache"))[0]
                if legacy.get("Labels", {}).get("m2t.kind") != "composer-cache":
                    raise ValueError("legacy download cache provenance mismatch")
                # Reuse existing downloads without modifying installed/legacy
                # executor resources. Only this newly owned cache is writable.
                shared.docker(
                    "run", "--rm", "--network", "none", "-u", "root",
                    "--mount", "type=volume,src=m2t-composer-cache,dst=/legacy,readonly",
                    "--mount", f"type=volume,src={name},dst=/cache",
                    "--entrypoint", "bash", image, "-c",
                    "cp -a /legacy/. /cache/; chown -R 10001:10001 /cache",
                )
        return name

    def build(self, root, directory, image, expected, description, checkpoint):
        token = secrets.token_hex(16)
        record = {
            "format": 2, "namespace": self.namespace, "digest": description["digest"],
            "inputs": description["inputs"], "image": image, "token": token,
            "volume": "m2t-vendor-v2-" + description["digest"] + "-" + token,
        }
        intent_path = self.path / "intents" / (token + ".json")
        atomic_json(intent_path, {**record, "state": "pending"})
        checkpoint("intent")
        staging = Path(tempfile.mkdtemp(prefix=token + "-", dir=self.path / "snapshots"))
        try:
            canonical_root, composer = dependency.selected(root, directory)
            copied = staging / "source"
            config = None
            if expected["identity"]["scope"] in ("unit", "integration", "graphql") and magento.present(canonical_root, magento.CONFIG):
                config = magento.settings(canonical_root)
                if canonical_root / config["magento_root"] != composer:
                    raise ValueError("selected application changed")
            snapshot(canonical_root, composer, copied, config)
            copied_value = self.revision(copied, directory, image, expected, description["generation"])
            if copied_value["digest"] != description["digest"]:
                raise ValueError("dependency inputs changed during snapshot")
            if self.verify_volume(record):
                raise ValueError("new dependency generation already exists")
            args = ["volume", "create"]
            for key, value in self.volume_labels(record).items():
                args.extend(("--label", key + "=" + value))
            shared.docker(*args, record["volume"])
            if not self.verify_volume(record):
                raise ValueError("new dependency generation is missing")
            checkpoint("volume")
            builder = Path(__file__).with_name("dependency_build.sh")
            name = "m2t-v2-build-" + token
            cidfile = staging / "builder.cid"
            env = dict(os.environ)
            uid, gid = 10001, 10001
            if self.composer_home is None:
                cache = self.cache_volume(image)
                env["COMPOSER_AUTH"] = read_fixed()
                redact = secret_redactor(env["COMPOSER_AUTH"])
                composer_options = ["-e", "COMPOSER_HOME=/home/builder",
                            "-e", "COMPOSER_CACHE_DIR=/home/m2t/.composer/cache", "-e", "COMPOSER_AUTH",
                            "--mount", f"type=volume,src={cache},dst=/home/m2t/.composer/cache"]
            else:
                uid, gid = os.getuid(), os.getgid()
                env.pop("COMPOSER_AUTH", None)
                redact = None
                composer_options = ["-u", f"{uid}:{gid}", "-e", "COMPOSER_HOME=/m2t/composer",
                            "-e", "COMPOSER_CACHE_DIR=/home/builder/cache",
                            "--mount", f"type=bind,src={self.composer_home},dst=/m2t/composer,readonly"]
                if uid == 0:
                    composer_options.extend(("-e", "COMPOSER_ALLOW_SUPERUSER=1"))
            command = [
                "docker", "run", "--rm", "--name", name, "--cidfile", str(cidfile),
                "--log-driver", "none", "--label", "m2t.kind=dependency-builder",
                "--label", "m2t.namespace=" + self.namespace, "--label", "m2t.build=" + token,
                "--tmpfs", f"/build:rw,uid={uid},gid={gid},mode=0700",
                "--tmpfs", f"/home/builder:rw,uid={uid},gid={gid},mode=0700",
                "-e", "HOME=/home/builder", "-e", "COMPOSER_MIRROR_PATH_REPOS=1", *composer_options,
                "-e", "M2T_EXEC_COMPOSER_DIR=" + composer.relative_to(canonical_root).as_posix(),
                "--mount", f"type=bind,src={copied},dst=/project,readonly",
                "--mount", f"type=bind,src={builder},dst=/m2t/dependency-build.sh,readonly",
                "--mount", f"type=volume,src={record['volume']},dst=/m2t/vendor-out"
                + (",volume-nocopy" if self.composer_home is not None else ""),
                "--entrypoint", "bash", image, "/m2t/dependency-build.sh",
            ]
            # New empty volumes are initialized by a separate ephemeral root
            # helper; no chmod/chown targets the original source or another cache.
            shared.docker("run", "--rm", "--network", "none", "-u", "root",
                          "--mount", f"type=volume,src={record['volume']},dst=/vendor",
                          "--entrypoint", "chown", image, f"{uid}:{gid}", "/vendor")
            process = None
            try:
                process = subprocess.Popen(command, env=env,
                                           stdout=subprocess.PIPE if redact else subprocess.DEVNULL,
                                           stderr=subprocess.STDOUT)
                if redact:
                    with process.stdout:
                        stream_redacted(process.stdout, sys.stderr.write, redact)
                status = process.wait()
                if status:
                    if status == 76:
                        raise PlatformError()
                    if self.composer_home is not None:
                        print("m2t: git vendor: Composer install failed; check the project's lockfile "
                              "and the selected global Composer configuration.", file=sys.stderr)
                    raise RuntimeError("dependency build failed; incomplete generation retained")
            finally:
                env.pop("COMPOSER_AUTH", None)
                if cidfile.exists():
                    container = cidfile.read_text().strip()
                    if re.fullmatch(r"[a-f0-9]{64}", container):
                        listed = shared.docker("ps", "-aq", "--filter", "id=" + container).splitlines()
                        if container in listed or any(container.startswith(item) for item in listed):
                            inspected = json.loads(shared.docker("inspect", container))[0]
                            labels = inspected.get("Config", {}).get("Labels", {})
                            if labels.get("m2t.build") != token or labels.get("m2t.namespace") != self.namespace:
                                raise ValueError("builder identity changed; preserved")
                            shared.docker("rm", "-f", container)
                if process is not None and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
            checkpoint("built")
            current = self.revision(root, directory, image, expected, description["generation"])
            copied_current = self.revision(copied, directory, image, expected, description["generation"])
            if current["digest"] != description["digest"] or copied_current["digest"] != description["digest"]:
                raise ValueError("dependency inputs changed during build")
            checkpoint("inputs-checked")
            if not self.verify_volume(record):
                raise ValueError("dependency generation disappeared before publication")
            result = subprocess.run(
                ["docker", "run", "--rm", "-i", "--network", "none",
                 *(("-u", f"{uid}:{gid}") if self.composer_home is not None else ()),
                 "--mount", f"type=volume,src={record['volume']},dst=/vendor",
                 "--entrypoint", "sh", image, "-c",
                 "test ! -e /vendor/" + MARKER + " && test ! -L /vendor/" + MARKER
                 + " && set -C && cat > /vendor/" + MARKER + " && sync -f /vendor"],
                input=json.dumps(self.marker(record)), capture_output=True, text=True, check=False,
            )
            if result.returncode:
                raise RuntimeError("dependency marker publication failed")
            checkpoint("marker")
            atomic_json(self.path / "revisions" / (description["digest"] + ".json"), record)
            checkpoint("published")
            atomic_json(intent_path, {**record, "state": "complete"})
            return record
        finally:
            shutil.rmtree(staging)

    def prepare(self, root, directory, image, expected, expected_key, checkpoint=lambda stage: None):
        # Validation also applies to direct API callers/cache hits. Values are
        # forwarded to a container only in build(), never to marker consumers.
        if self.composer_home is None:
            read_fixed()
        checked_record(self.state / "environments-v2" / expected["name"] / "ownership.json", expected)
        description = self.describe(root, directory, image, expected)
        if description["digest"] != expected_key:
            raise ValueError("dependency inputs changed before use-lock acquisition")
        key = description["digest"]
        with locked(self.path / "locks" / (key + ".build")):
            record = self.cached(description, image)
            hit = record is not None
            if record is None:
                record = self.build(root, directory, image, expected, description, checkpoint)
            current = self.describe(root, directory, image, expected)
            if current["digest"] != key:
                raise ValueError("dependency inputs changed before association")
            with locked(self.path / "locks" / (expected["worktree_id"] + ".worktree")):
                association = self.worktree(expected)
                if association["generation"] != description["generation"]:
                    raise ValueError("dependency generation changed before association")
                association["references"][expected["digest"]] = {
                    "digest": key, "volume": record["volume"], "token": record["token"],
                }
                atomic_json(self.path / "worktrees" / (expected["worktree_id"] + ".json"), association)
            return {"digest": key, "volume": record["volume"], "cache_hit": hit, "use_lock": description["use_lock"]}

    def reset(self, expected):
        with locked(self.path / "locks" / (expected["worktree_id"] + ".worktree")):
            value = self.worktree(expected)
            value.update(generation=value["generation"] + 1, references={}, application_compatibility_pending=True)
            atomic_json(self.path / "worktrees" / (expected["worktree_id"] + ".json"), value)
            return {"generation": value["generation"], "worktree_id": expected["worktree_id"]}


class PlatformError(RuntimeError):
    pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("identity", "prepare", "verify", "reset"))
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--directory", default="src")
    parser.add_argument("--image")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--job", default="")
    parser.add_argument("--expected-key")
    parser.add_argument("--git-composer-home", type=Path)
    args = parser.parse_args()
    try:
        expected = (
            selection(args.root) if args.operation == "reset"
            else identity(args.root, args.scope, args.job, args.directory)
        )
        store = Store(args.state, composer_home=args.git_composer_home)
        if args.operation == "reset":
            value = store.reset(expected)
        elif args.operation == "identity":
            value = store.describe(args.root, args.directory, args.image, expected)
        elif args.operation == "verify":
            description = store.describe(args.root, args.directory, args.image, expected)
            if description["digest"] != args.expected_key:
                raise ValueError("installed dependency inputs changed")
            record = store.cached(description, args.image)
            if record is None:
                raise ValueError("installed dependency generation is unavailable")
            value = {"digest": record["digest"], "volume": record["volume"]}
        else:
            value = store.prepare(args.root, args.directory, args.image, expected, args.expected_key)
        print(json.dumps(value, sort_keys=True))
    except dependency.InputError as error:
        print("m2t: error: " + str(error), file=sys.stderr)
        return 70
    except PlatformError:
        if args.git_composer_home is not None:
            print("m2t: git vendor: the runner does not satisfy the platform requirements "
                  "in the selected composer.lock.", file=sys.stderr)
        return 76
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, magento.Problem, subprocess.SubprocessError):
        print("m2t: error: installed dependency preparation failed; incomplete/foreign generations preserved, no reuse success published", file=sys.stderr)
        return 70
    return 0


if __name__ == "__main__":
    sys.exit(main())
