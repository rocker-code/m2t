"""Refuse foreign resources before Compose can adopt a v2 application project."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from environment import identity
from shared_database import docker
from integration_operation import ReadinessError


def service_versions(expected, database):
    runtime = json.loads(os.environ["M2T_SUITE_RUNTIME"])
    probes = {
        "db": ("mariadbd", "--version"),
        "amqp": ("rabbitmq-diagnostics", "-q", "server_version"),
        "cache": ("valkey-server", "--version"),
        "search": ("curl", "-fsS", "http://localhost:9200/"),
    }
    for role, image in runtime["images"].items():
        if role in ("runner", "browser"):
            continue
        service = "valkey" if role == "cache" else role
        container = database if role == "db" else docker(
            "ps", "-q", "--filter", "label=m2t.environment=" + expected["digest"],
            "--filter", "label=com.docker.compose.service=" + service)
        if not re.fullmatch("[a-f0-9]{12,64}", container):
            raise ValueError("missing selected service")
        if docker("inspect", "--format", "{{.Image}}", container) != image["id"]:
            raise ValueError("service image changed")
        result = subprocess.run(["docker", "exec", container, *probes[role]], capture_output=True,
                                check=True, timeout=15, text=True).stdout
        if role == "search":
            result = json.loads(result)["version"]["number"]
        version = re.search(r"\b\d+\.\d+(?:\.\d+)?\b", result)
        if not version or not (version[0] + ".").startswith(runtime["versions"][role] + "."):
            raise ValueError("service version changed")
        print(f"m2t: {role} {version[0]} {image['id']}", file=sys.stderr)


def verify(expected, *, fresh=False):
    project = expected["name"]
    scope = expected["identity"]["scope"]
    if scope == "integration":
        services = ("runner", "search", "amqp")
        volumes = ("app", "generated", "testmodules", "sandbox", "var", "state", "search")
    elif scope == "graphql":
        services = ("runner", "http", "search", "amqp", "valkey")
        volumes = ("app", "generated", "var", "state", "search")
        if "browser" in json.loads(os.environ.get("M2T_SUITE_RUNTIME", "{}")).get("images", {}):
            services += ("browser",)
            volumes += ("channels",)
    else:
        raise ValueError("unsupported application runtime")
    wanted = {
        "m2t.instance": project, "m2t.environment": expected["digest"],
        "m2t.worktree": expected["identity"]["worktree"],
        "com.docker.compose.project": project,
    }
    containers = set(docker("ps", "-aq", "--filter", "label=com.docker.compose.project=" + project).splitlines())
    for service in services:
        containers.update(docker("ps", "-aq", "--filter", "name=^/" + project + "-" + service + "-1$").splitlines())
    for container in containers:
        if fresh:
            raise ValueError("functional container already exists")
        inspected = json.loads(docker("inspect", container))[0]
        labels = inspected.get("Config", {}).get("Labels", {})
        if not all(labels.get(key) == value for key, value in wanted.items()):
            raise ValueError("application container ownership mismatch")
        service = labels.get("com.docker.compose.service")
        if service not in services:
            raise ValueError("unexpected application service")
        if "M2T_SUITE_RUNTIME" in os.environ:
            role = {"http": "runner", "valkey": "cache"}.get(service, service)
            images = json.loads(os.environ["M2T_SUITE_RUNTIME"])["images"]
            if inspected["Image"] != images[role]["id"]:
                raise ValueError("unexpected live service image")
            if service == "runner":
                mounts = {m["Destination"]: m for m in inspected["Mounts"]}
                if (mounts["/src"]["Source"] != expected["identity"]["worktree"]
                        or mounts["/src"]["RW"] or mounts["/app/src/vendor"]["RW"]
                        or mounts["/app"]["Name"] != project + "_app"):
                    raise ValueError("unexpected application mounts")
    all_volumes = set(docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    all_networks = set(docker("network", "ls", "--format", "{{.Name}}").splitlines())
    for kind, candidates, existing in (
        ("volume", (project + "_" + name for name in volumes), all_volumes),
        ("network", (project + "_default",), all_networks),
    ):
        for name in candidates:
            if name not in existing:
                continue
            if fresh:
                raise ValueError("functional storage already exists")
            inspected = json.loads(docker(kind, "inspect", name))[0]
            if not all(inspected.get("Labels", {}).get(key) == value for key, value in wanted.items()):
                raise ValueError("application storage ownership mismatch")


def assert_quiet(expected):
    # A session marker is not liveness proof: detached children can leave it.
    # Probe the actual existing image/immutable ID, not the replacement image.
    import integration_operation
    verify(expected)
    return integration_operation.selected_runtime(expected, allow_missing=True)


def capture(expected, directory):
    import database_provision as db
    import environment_lifecycle as lifecycle
    runtime = json.loads(os.environ["M2T_SUITE_RUNTIME"])
    resources = lifecycle.application(expected, api_images=runtime["images"])
    lifecycle.external_references(resources)
    path = directory / "resources.json"
    if path.exists():
        previous = json.loads(db.read_private(path))
        if any(item not in resources for item in previous):
            raise ValueError("Functional resource replaced")
    db.atomic_json(path, resources)
    ids = {item["role"]: item["id"] for item in resources if item["kind"] == "container"}
    print(ids.get("browser") or ids["runner"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--composer-dir")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--job", default="")
    parser.add_argument("--idle", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--verify-services", action="store_true")
    args = parser.parse_args()
    try:
        expected = identity(args.worktree, args.scope, args.job, args.composer_dir)
        if args.capture:
            capture(expected, args.capture)
        elif args.fresh:
            verify(expected, fresh=True)
        elif args.idle:
            assert_quiet(expected)
        else:
            verify(expected)
        if args.verify_services:
            record = json.load(sys.stdin)
            if not isinstance(record, dict) or not isinstance(record.get("container"), str):
                raise ValueError("invalid database service record")
            service_versions(expected, record["container"])
    except subprocess.SubprocessError:
        print("m2t: cannot verify service versions; check selected service health and retry", file=sys.stderr)
        return 69
    except ReadinessError:
        print("m2t: runner PHP/helper readiness failed or timed out; preserve runtime", file=sys.stderr)
        return 69
    except BlockingIOError:
        print("m2t: application runner active or liveness unverifiable; preserve it and refuse replacement/refresh", file=sys.stderr)
        return 73
    except (OSError, ValueError, KeyError, RuntimeError):
        print("m2t: error: application resource ownership mismatch; preserve resources and inspect provenance", file=sys.stderr)
        return 78
    return 0


if __name__ == "__main__":
    sys.exit(main())
