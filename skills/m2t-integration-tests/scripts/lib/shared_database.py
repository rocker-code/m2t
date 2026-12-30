"""Prepare separately owned shared MariaDB without adopting foreign resources."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from environment import checked_record, digest, private_directory


SERVER_ARGUMENTS = [
    "--max_allowed_packet=64M",
    "--optimizer_use_condition_selectivity=1",
    "--optimizer_switch=rowid_filter=off",
    "--log_bin_trust_function_creators=1",
    "--skip-log-bin",
    "--innodb_flush_log_at_trx_commit=1",
]


def docker(*args):
    result = subprocess.run(["docker", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError("Docker operation failed; shared state preserved")
    return result.stdout.strip()


def resolve_image(request):
    result = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", request],
        capture_output=True, text=True, check=False,
    )
    if result.returncode:
        docker("pull", "--quiet", request)
        image = docker("image", "inspect", "--format", "{{.Id}}", request)
    else:
        image = result.stdout.strip()
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("database image must resolve to an immutable ID")
    return image


def namespace_for(state, daemon, engine):
    owner = {"version": 2, "state": str(state.resolve()), "daemon": daemon}
    if engine:
        owner.update(engine=engine, arguments=SERVER_ARGUMENTS)
    return digest(owner)


def expected_record(state, daemon, image, engine=None):
    namespace = namespace_for(state, daemon, engine)
    configuration = {"version": 2, "image": image, "arguments": SERVER_ARGUMENTS}
    return {
        "version": 2, "namespace": namespace, "name": "m2t-shared-" + namespace[:24],
        "configuration": configuration, "config_digest": digest(configuration),
    }


def labels(record):
    return {
        "m2t.kind": "shared-database",
        "m2t.infrastructure": record["namespace"],
        "m2t.infrastructure-config": record["config_digest"],
    }


def resources(record):
    project = record["name"]
    volumes = docker("volume", "ls", "--format", "{{.Name}}").splitlines()
    networks = docker("network", "ls", "--format", "{{.Name}}").splitlines()
    containers = docker(
        "ps", "-aq", "--filter", "label=com.docker.compose.project=" + project,
    ).splitlines()
    return {
        "volume": [project + "-data"] if project + "-data" in volumes else [],
        "network": [project + "-network"] if project + "-network" in networks else [],
        "container": containers,
    }


def verify_resources(record):
    required = labels(record)
    found = resources(record)
    for kind, identifiers in found.items():
        if kind == "container" and len(identifiers) > 1:
            raise ValueError("ambiguous shared database service")
        for identifier in identifiers:
            args = (kind, "inspect", identifier) if kind != "container" else ("inspect", identifier)
            inspected = json.loads(docker(*args))
            if not isinstance(inspected, list) or len(inspected) != 1:
                raise ValueError("unverifiable infrastructure resource")
            item = inspected[0]
            actual = item.get("Config", {}).get("Labels", {}) if kind == "container" else item.get("Labels", {})
            if not all(actual.get(key) == value for key, value in required.items()):
                raise ValueError("shared resource ownership mismatch")
            if actual.get("m2t.instance"):
                raise ValueError("shared resource carries disposable instance ownership")
            if kind == "container":
                host = item.get("HostConfig", {})
                mounts = item.get("Mounts", [])
                data = [mount for mount in mounts if mount.get("Destination") == "/var/lib/mysql"]
                config = item.get("Config", {})
                if (
                    item.get("Image") != record["configuration"]["image"]
                    or config.get("Cmd") != SERVER_ARGUMENTS
                    or host.get("PortBindings")
                    or host.get("RestartPolicy", {}).get("Name") != "unless-stopped"
                    or len(data) != 1 or data[0].get("Type") != "volume"
                    or data[0].get("Name") != record["name"] + "-data"
                    or actual.get("com.docker.compose.project") != record["name"]
                    or actual.get("com.docker.compose.service") != "db"
                ):
                    raise ValueError("incompatible shared database container")
            elif kind == "network" and item.get("Internal") is not True:
                raise ValueError("shared database network is not internal")
    return found


def create_record(base, record):
    destination = base / record["name"]
    if destination.exists() or destination.is_symlink():
        private_directory(destination)
        checked_record(destination / "ownership.json", record)
        # Never regenerate a lost secret for an existing database.
        secret = destination / "root-password"
        fd = os.open(secret, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError("invalid database credential storage")
            if not re.fullmatch(r"[a-f0-9]{64}\n", stream.read()):
                raise ValueError("invalid database credential")
        return destination
    if any(resources(record).values()):
        raise ValueError("shared resources exist without matching host provenance")
    staging = Path(tempfile.mkdtemp(prefix=".initialize-", dir=base))
    try:
        for name, value in (
            ("ownership.json", json.dumps(record, sort_keys=True) + "\n"),
            ("root-password", secrets.token_hex(32) + "\n"),
        ):
            fd = os.open(staging / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())
        os.rename(staging, destination)
        fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if staging.exists():
            for name in ("ownership.json", "root-password"):
                (staging / name).unlink(missing_ok=True)
            staging.rmdir()
    return destination


def prepare(state, compose_file, image_request, timeout):
    daemon = docker("info", "--format", "{{.ID}}")
    if not daemon:
        raise ValueError("Docker daemon identity unavailable")
    image = resolve_image(image_request)
    state.mkdir(parents=True, exist_ok=True)
    base = state / "shared-infrastructure-v2"
    private_directory(base)
    lock_fd = os.open(base / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, "w") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid infrastructure lock")
        fcntl.flock(lock, fcntl.LOCK_EX)
        engine = None
        if "M2T_SUITE_RUNTIME" in os.environ:
            engine = json.loads(os.environ["M2T_SUITE_RUNTIME"])["images"]["db"]["id"]
            if engine != image:
                raise ValueError("selected database image changed")
        record = expected_record(state, daemon, image, engine)
        private = create_record(base, record)
        verify_resources(record)
        env = dict(os.environ)
        env.update({
            "M2T_SHARED_DB_ID": record["namespace"],
            "M2T_SHARED_DB_CONFIG": record["config_digest"],
            "M2T_SHARED_DB_IMAGE": image,
            "M2T_SHARED_DB_PROJECT": record["name"],
            "M2T_SHARED_DB_PASSWORD_FILE": str(private / "root-password"),
        })
        result = subprocess.run(
            ["docker", "compose", "-p", record["name"], "-f", str(compose_file),
             "up", "-d", "--wait", "--wait-timeout", str(timeout), "--quiet-pull"],
            env=env, capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise RuntimeError("shared database startup failed; owned state retained")
        found = verify_resources(record)
        if any(len(found[kind]) != 1 for kind in ("container", "volume", "network")):
            raise ValueError("incomplete shared infrastructure")
        health = json.loads(docker("inspect", found["container"][0]))[0]["State"]
        if health.get("Status") != "running" or health.get("Health", {}).get("Status") != "healthy":
            raise RuntimeError("shared database is not healthy")
        return {**record, "container": found["container"][0], "path": str(private)}


def existing(state, require_running=True, engine=None):
    """Read-only installed infrastructure selection: never pull/start/provision."""
    daemon = docker("info", "--format", "{{.ID}}")
    if not daemon:
        raise ValueError("Docker daemon identity unavailable")
    namespace = namespace_for(state, daemon, engine)
    base = state / "shared-infrastructure-v2"
    private = base / ("m2t-shared-" + namespace[:24])
    for path in (base, private):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid private infrastructure storage")
    fd = os.open(private / "ownership.json", os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("invalid private infrastructure record")
        record = json.load(stream)
    image = record["configuration"]["image"]
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("invalid installed database image identity")
    if engine and image != engine:
        raise ValueError("stored database engine mismatch")
    checked_record(private / "ownership.json", expected_record(state, daemon, image, engine))
    found = verify_resources(record)
    container = found["container"][0] if len(found["container"]) == 1 else None
    observed = json.loads(docker("inspect", container))[0]["State"] if container else {}
    if require_running and (
        any(len(found[kind]) != 1 for kind in ("container", "volume", "network"))
        or observed.get("Status") != "running" or observed.get("Health", {}).get("Status") != "healthy"
    ):
        raise RuntimeError("owned shared database stopped/unavailable; no automatic startup")
    return {**record, "container": container, "path": str(private),
            "resources": found, "observed_state": observed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--compose", type=Path)
    parser.add_argument("--existing", action="store_true")
    parser.add_argument("--image", default="mariadb:11.4")
    parser.add_argument("--timeout", default=180, type=int)
    args = parser.parse_args()
    try:
        if args.timeout <= 0:
            raise ValueError("invalid timeout")
        if args.existing:
            value = existing(args.state)
        else:
            if args.compose is None:
                raise ValueError("shared database preparation requires its Compose definition")
            value = prepare(args.state, args.compose, args.image, args.timeout)
        print(json.dumps(value, sort_keys=True))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print(
            "m2t: error: shared database unavailable or incompatible; preserve owned state, "
            "use its original image/configuration and inspect private ownership; no automatic upgrade",
            file=sys.stderr,
        )
        return 69
    return 0


if __name__ == "__main__":
    sys.exit(main())
