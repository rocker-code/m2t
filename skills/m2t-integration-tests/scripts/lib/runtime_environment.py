"""Refuse foreign resources before Compose can adopt a v2 application project."""

import argparse
import json
import sys

sys.dont_write_bytecode = True
from environment import identity
from shared_database import docker
from integration_operation import ReadinessError


def verify(expected):
    project = expected["name"]
    scope = expected["identity"]["scope"]
    if scope == "integration":
        services = ("runner", "search", "amqp")
        volumes = ("app", "generated", "testmodules", "sandbox", "var", "state", "search")
    elif scope == "graphql":
        services = ("runner", "http", "search", "amqp", "valkey")
        volumes = ("app", "generated", "var", "state", "search")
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
        inspected = json.loads(docker("inspect", container))[0]
        labels = inspected.get("Config", {}).get("Labels", {})
        if not all(labels.get(key) == value for key, value in wanted.items()):
            raise ValueError("application container ownership mismatch")
        if labels.get("com.docker.compose.service") not in services:
            raise ValueError("unexpected application service")
    all_volumes = set(docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    all_networks = set(docker("network", "ls", "--format", "{{.Name}}").splitlines())
    for kind, candidates, existing in (
        ("volume", (project + "_" + name for name in volumes), all_volumes),
        ("network", (project + "_default",), all_networks),
    ):
        for name in candidates:
            if name not in existing:
                continue
            inspected = json.loads(docker(kind, "inspect", name))[0]
            if not all(inspected.get("Labels", {}).get(key) == value for key, value in wanted.items()):
                raise ValueError("application storage ownership mismatch")


def assert_quiet(expected):
    # A session marker is not liveness proof: detached children can leave it.
    # Probe the actual existing image/immutable ID, not the replacement image.
    import integration_operation
    verify(expected)
    return integration_operation.selected_runtime(expected, allow_missing=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--composer-dir")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--job", default="")
    parser.add_argument("--idle", action="store_true")
    args = parser.parse_args()
    try:
        expected = identity(args.worktree, args.scope, args.job, args.composer_dir)
        assert_quiet(expected) if args.idle else verify(expected)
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
